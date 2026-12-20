"""CA12-B: read-only NinaArt editorial gate, no publication or reservation."""
import json
import re
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler

_SHA = re.compile(r"[0-9a-f]{64}")
_COMMIT = re.compile(r"[0-9a-f]{40}")

class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise PermissionError("editorial gate redirect rejected")

def require_pinned_images(urls):
    if not isinstance(urls, list) or not 1 <= len(urls) <= 10:
        raise PermissionError("invalid review media")
    for url in urls:
        if not isinstance(url, str):
            raise PermissionError("invalid review media URL")
        p = urlsplit(url)
        parts = p.path.split("/")
        if (p.scheme != "https" or p.netloc != "raw.githubusercontent.com"
                or p.query or p.fragment or len(parts) < 5
                or not _COMMIT.fullmatch(parts[3])
                or any(x in ("", ".", "..") or "%" in x for x in parts[1:])):
            raise PermissionError("immutable commit-pinned review media required")

def check_editorial_gate(manifest_bytes, media, *, gate):
    if not callable(gate):
        raise PermissionError("trusted client approval gate required")
    import hashlib
    manifest = json.loads(manifest_bytes)
    require_pinned_images(manifest.get("image_urls"))
    slides = media.get("slides")
    if not isinstance(slides, list) or len(slides) != len(manifest["image_urls"]):
        raise PermissionError("ordered media hash evidence required")
    hashes = []
    for i, slide in enumerate(slides, 1):
        if (not isinstance(slide, dict) or slide.get("slide") != i
                or slide.get("reachable") is not True
                or not isinstance(slide.get("sha256"), str)
                or not _SHA.fullmatch(slide["sha256"])):
            raise PermissionError("invalid media hash evidence")
        hashes.append(slide["sha256"])
    result = gate(hashlib.sha256(manifest_bytes).hexdigest(),
                  manifest["instagram_account_id"], hashes)
    if (not isinstance(result, dict) or result.get("editorial_ready") is not True
            or result.get("blockers") != [] or result.get("publication_performed") is not False):
        raise PermissionError("client approval gate blocked release")
    return result

def make_gate(*, base_url, publishable_key, access_token, external_key, opener=None):
    """Use a short-lived authenticated admin session, not a service-role key."""
    p = urlsplit(base_url or "")
    if (p.scheme != "https" or not re.fullmatch(r"[a-z0-9]{20}\.supabase\.co", p.netloc)
            or p.path not in ("", "/") or p.query or p.fragment
            or not isinstance(publishable_key, str) or not publishable_key.startswith("sb_publishable_")
            or not isinstance(access_token, str) or not re.fullmatch(r"[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+", access_token)
            or not isinstance(external_key, str) or not external_key):
        raise PermissionError("editorial gate server configuration missing")
    endpoint = "https://" + p.netloc + "/functions/v1/client-review-publisher-gate"
    transport = opener or build_opener(_NoRedirect()).open
    def gate(digest, account, hashes):
        body = json.dumps({"p_external_key": external_key,
                           "p_manifest_sha256": digest,
                           "p_account": account,
                           "p_media_hashes": hashes}).encode()
        request = Request(endpoint, data=body, method="POST",
                          headers={"apikey": publishable_key, "Authorization": "Bearer " + access_token,
                                   "Content-Type": "application/json", "Cache-Control": "no-store"})
        try:
            with transport(request, timeout=15) as response:
                if response.status != 200 or response.geturl() != endpoint:
                    raise PermissionError("editorial gate unavailable")
                data = response.read(65537)
                if len(data) > 65536:
                    raise PermissionError("editorial gate response too large")
                return json.loads(data)
        except Exception:
            raise PermissionError("editorial gate unavailable") from None
    return gate
