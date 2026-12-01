"""Generic manual-only Instagram carousel release for approved project profiles.

This reuses the proven Press & Sport executor, Meta transport and Supabase
publication ledger. It never schedules itself and never publishes without a
fresh authorization file matching the exact manifest SHA256.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath

from scripts.check_publication_authorization import validate
from scripts.presssport_executor_boundary import execute_authorized
from scripts.meta_identity_readonly import verify_identity
from scripts.presssport_media_preflight import verify_media
from scripts.presssport_meta_transport import MetaGraphTransport
from scripts.ninaart_editorial_gate import check_editorial_gate, require_pinned_images, make_gate

PROJECTS = {
    "presssport": {
        "account_id": "17841425937268080",
        "username": "pressandsport",
        "manifest_prefix": "publishing/",
        "media_host": "pressandsport.it",
    },
    "ninaart": {
        "account_id": "17841404394635616",
        "username": "nina_art_24",
        "manifest_prefix": "publishing/ninaart/",
        "media_host": "raw.githubusercontent.com",
    },
}

def _safe_manifest_path(project, value):
    if project not in PROJECTS:
        raise ValueError("unsupported project")
    if not isinstance(value, str) or not value.endswith(".json"):
        raise ValueError("manifest must be a JSON file")
    p = PurePosixPath(value)
    if p.is_absolute() or ".." in p.parts or "." in p.parts:
        raise ValueError("unsafe manifest path")
    path = p.as_posix()
    if not path.startswith(PROJECTS[project]["manifest_prefix"]):
        raise ValueError("manifest outside approved project directory")
    if path.endswith("-authorization.json"):
        raise ValueError("authorization file cannot be used as manifest")
    return path

def _authorization_path(manifest_path):
    return manifest_path[:-5] + "-authorization.json"

def run_release(manifest_bytes, authorization, *, project, manifest_path,
                publish_now, confirm_account, confirm_sha256, token, database_url,
                db_connect, media_check=verify_media, identity_check=verify_identity,
                meta_factory=MetaGraphTransport, now=None, editorial_gate=None):
    cfg = PROJECTS[project]
    if publish_now is not True:
        raise PermissionError("live publish disabled; explicit publish_now required")
    if not isinstance(authorization, dict) or authorization.get("action") != "publish_now":
        raise PermissionError("separate immediate publication approval required")
    manifest = json.loads(manifest_bytes)
    account = manifest.get("instagram_account_id")
    digest = hashlib.sha256(manifest_bytes).hexdigest()
    if account != cfg["account_id"]:
        raise PermissionError("manifest account does not match selected project")
    if confirm_account != account or confirm_sha256 != digest:
        raise PermissionError("release confirmation does not match exact account and manifest")
    blockers = validate(manifest_bytes, authorization, now=now, manifest_path=manifest_path)
    if blockers:
        raise PermissionError("; ".join(blockers))
    if not isinstance(token, str) or not token or not isinstance(database_url, str) or not database_url:
        raise ValueError("cloud credentials are required for authorized publishing")
    if db_connect is None:
        raise ValueError("server-side PostgreSQL connector required")

    if project == "ninaart":
        if not callable(editorial_gate):
            raise PermissionError("trusted client approval gate required")
        require_pinned_images(manifest.get("image_urls"))
    media_options = {"expected_host": cfg["media_host"]}
    if project == "ninaart":
        media_options["require_exact_url"] = True
    media = media_check(manifest_bytes, **media_options)
    if not isinstance(media, dict) or media.get("all_reachable") is not True or media.get("image_count") != len(manifest["image_urls"]):
        raise RuntimeError("public carousel images not verified; publication blocked")

    if project == "ninaart":
        check_editorial_gate(manifest_bytes, media, gate=editorial_gate)

    return execute_authorized(
        manifest_bytes, authorization,
        verify=lambda payload: identity_check(payload, token, expected_username=cfg["username"]),
        connect=lambda: db_connect(database_url, sslmode="require", connect_timeout=10),
        make_meta=lambda: meta_factory(token),
        now=now,
        manifest_path=manifest_path,
    )

def main(argv=None):
    parser=argparse.ArgumentParser(description="Explicitly authorized project Instagram carousel release")
    parser.add_argument("--project", choices=sorted(PROJECTS), required=True)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--publish-now", action="store_true", help="Required explicit release action")
    parser.add_argument("--confirm-account", required=True)
    parser.add_argument("--confirm-manifest-sha256", required=True)
    args=parser.parse_args(argv)
    if os.environ.get("PRESSSPORT_ENABLE_LIVE_PUBLISH") != "YES":
        raise PermissionError("live release disabled by server-side environment gate")

    manifest_path=_safe_manifest_path(args.project,args.manifest)
    authorization_path=_authorization_path(manifest_path)
    manifest_bytes=Path(manifest_path).read_bytes()
    auth=json.loads(Path(authorization_path).read_text(encoding="utf-8"))

    digest=hashlib.sha256(manifest_bytes).hexdigest()
    account=json.loads(manifest_bytes)["instagram_account_id"]
    if not args.publish_now or args.confirm_account != account or args.confirm_manifest_sha256 != digest:
        raise PermissionError("explicit account and exact manifest confirmation required")
    blockers=validate(manifest_bytes,auth,manifest_path=manifest_path)
    if blockers:
        raise PermissionError("; ".join(blockers))

    editorial_gate = None
    if args.project == "ninaart":
        editorial_gate = make_gate(
            base_url=os.environ.get("VIRALSTUDIO_REVIEW_URL", ""),
            publishable_key=os.environ.get("VIRALSTUDIO_REVIEW_PUBLISHABLE_KEY", ""),
            access_token=os.environ.get("VIRALSTUDIO_REVIEW_ACCESS_TOKEN", ""),
            external_key=os.environ.get("VIRALSTUDIO_REVIEW_EXTERNAL_KEY", ""),
        )
    import psycopg
    result=run_release(
        manifest_bytes,auth,project=args.project,manifest_path=manifest_path,publish_now=True,
        confirm_account=args.confirm_account,confirm_sha256=args.confirm_manifest_sha256,
        token=os.environ.get("META_INSTAGRAM_ACCESS_TOKEN",""),
        database_url=os.environ.get("PRESSSPORT_DATABASE_URL",""),
        db_connect=psycopg.connect,
        editorial_gate=editorial_gate,
    )
    print(json.dumps({"state":result["state"],"media_id":result["media_id"],"project":args.project},sort_keys=True))

if __name__=="__main__":
    main()
