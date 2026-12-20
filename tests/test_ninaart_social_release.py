import hashlib
import json
from datetime import datetime, timezone

import pytest

from scripts.check_publication_authorization import validate
from scripts.meta_identity_readonly import verify_identity
from scripts.presssport_media_preflight import verify_media
from scripts.social_live_release import _safe_manifest_path, PROJECTS


def test_ninaart_profile_is_exact_and_isolated():
    cfg=PROJECTS["ninaart"]
    assert cfg["account_id"]=="17841404394635616"
    assert cfg["username"]=="nina_art_24"
    assert cfg["manifest_prefix"]=="publishing/ninaart/"
    assert cfg["media_host"]=="raw.githubusercontent.com"


def test_manifest_path_cannot_escape_ninaart_directory():
    assert _safe_manifest_path("ninaart","publishing/ninaart/test.json")=="publishing/ninaart/test.json"
    for bad in ("publishing/presssport.json","../publishing/ninaart/test.json","/tmp/test.json","publishing/ninaart/test-authorization.json"):
        with pytest.raises(ValueError):
            _safe_manifest_path("ninaart",bad)


def test_authorization_can_bind_ninaart_manifest_path():
    manifest={"instagram_account_id":"17841404394635616","status":"approved","caption":"x","image_urls":["https://raw.githubusercontent.com/a/b/1.jpg","https://raw.githubusercontent.com/a/b/2.jpg"]}
    raw=json.dumps(manifest,separators=(",",":")).encode()
    now=datetime(2026,11,30,12,0,tzinfo=timezone.utc)
    auth={
        "instagram_account_id":"17841404394635616",
        "manifest_path":"publishing/ninaart/test.json",
        "publish_authorized":True,
        "approved_by":"Paolo Savio",
        "authorized_at":"2026-11-30T12:00:00Z",
        "action":"publish_now",
        "scheduled_at":None,
        "manifest_sha256":hashlib.sha256(raw).hexdigest(),
    }
    assert validate(raw,auth,now=now,manifest_path="publishing/ninaart/test.json")==[]


def test_identity_expected_username_is_configurable():
    class Response:
        def __enter__(self): return self
        def __exit__(self,*args): return False
        def read(self): return json.dumps({"id":"17841404394635616","username":"nina_art_24"}).encode()
    manifest=json.dumps({"instagram_account_id":"17841404394635616"}).encode()
    out=verify_identity(manifest,"token",opener=lambda req,timeout:Response(),expected_username="nina_art_24")
    assert out["verified"] is True


def test_media_host_is_project_specific():
    jpeg=bytes.fromhex("ffd8ff")+b"x"+bytes.fromhex("ffd9")
    class Headers:
        def get(self,key,default=""):
            return "image/jpeg" if key.lower()=="content-type" else default
    class Response:
        status=200
        headers=Headers()
        def __enter__(self): return self
        def __exit__(self,*args): return False
        def geturl(self): return "https://raw.githubusercontent.com/a/b/1.jpg"
        def read(self,n): return jpeg
    manifest=json.dumps({
        "instagram_account_id":"17841404394635616","status":"approved","caption":"x",
        "image_urls":["https://raw.githubusercontent.com/a/b/1.jpg","https://raw.githubusercontent.com/a/b/2.jpg"]
    }).encode()
    out=verify_media(manifest,opener=lambda req,timeout:Response(),expected_host="raw.githubusercontent.com")
    assert out["image_count"]==2


@pytest.mark.parametrize("project,path,account", [
    ("ninaart", "publishing/ninaart/test.json", "17841404394635616"),
    ("presssport", "publishing/presssport-2026-10-28.json", "17841425937268080"),
])
def test_full_release_with_mocked_database_and_meta(project,path,account):
    from scripts.social_live_release import run_release
    from scripts.publication_reservation import INSERT_RESERVATION
    from scripts.publication_state_db import UPDATE_STATE
    now=datetime(2026,11,30,12,0,tzinfo=timezone.utc)
    host=PROJECTS[project]["media_host"]
    raw=json.dumps({"instagram_account_id":account,"status":"approved","caption":"test only",
        "image_urls":[f"https://{host}/owner/repo/{'a'*40}/{i}.jpg" for i in range(5)]}).encode()
    digest=hashlib.sha256(raw).hexdigest()
    auth={"instagram_account_id":account,"manifest_path":path,"publish_authorized":True,
        "approved_by":"Paolo Savio","authorized_at":now.isoformat(),
        "action":"publish_now","scheduled_at":None,"manifest_sha256":digest}
    events=[]
    class Cursor:
        def __enter__(self): return self
        def __exit__(self,*args): return False
        def execute(self,sql,params):
            if sql==INSERT_RESERVATION:
                assert not any(e=="reserve" for e in events)
                events.append("reserve")
                self.row=(params[0],)
            elif sql==UPDATE_STATE:
                events.append(params[0])
                self.row=(params[3],)
            else: raise AssertionError("unexpected SQL")
        def fetchone(self): return self.row
    class DB:
        def cursor(self): return Cursor()
        def commit(self): events.append("commit")
        def rollback(self): events.append("rollback")
        def close(self): events.append("close")
    class Meta:
        def post(self,req):
            assert events[:4]==["reserve","commit","publishing","commit"]
            assert req["path"].startswith("/"+account+"/")
            events.append("publish" if req["path"].endswith("/media_publish") else "container")
            return str(100+len(events))
        def status(self,cid): return {"id":cid,"status_code":"FINISHED"}
    def invoke(authorization, gate=lambda *a: {"editorial_ready":True,"blockers":[],"publication_performed":False}):
        return run_release(raw,authorization,project=project,manifest_path=path,
            publish_now=True,confirm_account=account,confirm_sha256=digest,
            token="dummy",database_url="dummy",db_connect=lambda *a,**kw:DB(),
            media_check=lambda *a,**kw:{"all_reachable":True,"image_count":5,"slides":[{"slide":i+1,"reachable":True,"sha256":"b"*64} for i in range(5)]},
            identity_check=lambda *a,**kw:{"verified":True,"account_id":account},
            meta_factory=lambda token:Meta(),now=now,editorial_gate=gate)
    with pytest.raises(PermissionError):
        invoke({**auth,"manifest_path":"publishing/wrong.json"})
    assert events==[]
    with pytest.raises(PermissionError):
        invoke({**auth,"publish_authorized":False})
    assert events==[]
    if project=="ninaart":
        with pytest.raises(PermissionError):
            invoke(auth,gate=None)
        with pytest.raises(PermissionError):
            invoke(auth,gate=lambda *a: {"editorial_ready":False,"blockers":["client_approval_missing"],"publication_performed":False})
        assert events==[]
    result=invoke(auth)
    assert result["state"]=="published"
    assert events.count("container")==6
    assert events.count("publish")==1
    assert events[-3:]==["published","commit","close"]
