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
