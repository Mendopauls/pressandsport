import hashlib
import json
import pytest

from scripts.ninaart_editorial_gate import check_editorial_gate, require_pinned_images, make_gate

def fixture():
    raw=json.dumps({"instagram_account_id":"123","image_urls":[
        "https://raw.githubusercontent.com/owner/repo/"+"a"*40+"/a.jpg",
        "https://raw.githubusercontent.com/owner/repo/"+"a"*40+"/b.jpg"]}).encode()
    media={"slides":[{"slide":1,"reachable":True,"sha256":"b"*64},
                     {"slide":2,"reachable":True,"sha256":"c"*64}]}
    return raw,media

def test_gate_receives_exact_manifest_account_and_ordered_bytes():
    raw,media=fixture()
    seen=[]
    def gate(*args):
        seen.append(args)
        return {"editorial_ready":True,"blockers":[],"publication_performed":False}
    assert check_editorial_gate(raw,media,gate=gate)["editorial_ready"] is True
    assert seen==[(hashlib.sha256(raw).hexdigest(),"123",["b"*64,"c"*64])]

@pytest.mark.parametrize("response",[None,{},{"editorial_ready":True},
    {"editorial_ready":False,"blockers":[],"publication_performed":False},
    {"editorial_ready":True,"blockers":["stale"],"publication_performed":False},
    {"editorial_ready":True,"blockers":[],"publication_performed":True}])
def test_bad_gate_result_fails_closed(response):
    raw,media=fixture()
    with pytest.raises(PermissionError):
        check_editorial_gate(raw,media,gate=lambda *a:response)

def test_bad_media_fails_before_gate():
    raw,media=fixture()
    media["slides"].reverse()
    with pytest.raises(PermissionError):
        check_editorial_gate(raw,media,gate=lambda *a:pytest.fail("gate must not be called"))

@pytest.mark.parametrize("url",[
    "https://raw.githubusercontent.com/owner/repo/main/a.jpg",
    "https://raw.githubusercontent.com/owner/repo/"+"a"*40+"/../a.jpg",
    "https://raw.githubusercontent.com/owner/repo/"+"a"*40+"/%2e%2e/a.jpg",
    "https://raw.githubusercontent.com:443/owner/repo/"+"a"*40+"/a.jpg",
    "https://raw.githubusercontent.com/owner/repo/"+"a"*40+"/a.jpg?x=1",
])
def test_reject_mutable_or_ambiguous_urls(url):
    with pytest.raises(PermissionError):
        require_pinned_images([url])

def test_missing_server_config_fails_closed():
    with pytest.raises(PermissionError):
        make_gate(base_url="",publishable_key="",access_token="",external_key="")

def test_gate_transport_does_not_follow_redirect_or_log_error():
    raw,media=fixture()
    def transport(*a,**kw):
        raise RuntimeError("credential-like sentinel")
    gate=make_gate(base_url="https://"+"a"*20+".supabase.co",publishable_key="sb_publishable_dummy",access_token="a.b.c",external_key="test",opener=transport)
    with pytest.raises(PermissionError,match="^editorial gate unavailable$"):
        check_editorial_gate(raw,media,gate=gate)


def test_scoped_transport_uses_publishable_key_and_user_session():
    seen=[]
    class Response:
        status=200
        def __enter__(self): return self
        def __exit__(self,*args): return False
        def geturl(self): return "https://"+"a"*20+".supabase.co/functions/v1/client-review-publisher-gate"
        def read(self,n): return b'{"editorial_ready":false,"blockers":["client_not_designated"],"publication_performed":false}'
    def transport(req,timeout):
        seen.append((req.full_url,dict(req.header_items()),json.loads(req.data)))
        return Response()
    gate=make_gate(base_url="https://"+"a"*20+".supabase.co",publishable_key="sb_publishable_dummy",access_token="a.b.c",external_key="test",opener=transport)
    assert gate("f"*64,"123",["b"*64])["editorial_ready"] is False
    assert seen[0][0].endswith("/functions/v1/client-review-publisher-gate")
    assert seen[0][1]["Apikey"]=="sb_publishable_dummy"
    assert seen[0][1]["Authorization"]=="Bearer a.b.c"
    assert seen[0][2]["p_media_hashes"]==["b"*64]


def test_reject_service_key_as_publishable_key():
    with pytest.raises(PermissionError):
        make_gate(base_url="https://"+"a"*20+".supabase.co",publishable_key="sb_secret_dummy",access_token="a.b.c",external_key="test")
