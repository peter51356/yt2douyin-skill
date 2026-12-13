#!/usr/bin/env python3
"""
YouTube Shorts / Video Publisher & Staging Bundle Generator for yt2douyin-skill.

Supports two workflows:
1. Staging bundle (zero config): writes `youtube_bundle.json` and `youtube_bundle.md`
   with copy-ready `#Shorts` title, benchmark description, tags, and synthetic-media
   disclosure checklist, plus `--open-studio` to open YouTube Studio directly.
2. Official YouTube Data API v3 Resumable Upload (`--upload`):
   Reads a Google Cloud Desktop OAuth client secrets file (`config/youtube_client_secrets.json`,
   gitignored), completes loopback OAuth 2.0 on `127.0.0.1:8789` (caching token in
   `config/youtube_token.json`), and uploads `video.mp4` via resumable HTTP PUT to
   `https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status`.
"""

from __future__ import annotations

import argparse
import http.server
import json
import os
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path
from typing import Any

YT_STUDIO_URL = "https://studio.youtube.com/"
YT_SCOPE = "https://www.googleapis.com/auth/youtube.upload"
YT_TOKEN_URI = "https://oauth2.googleapis.com/token"
YT_UPLOAD_URI = "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status"


def build_opener() -> urllib.request.OpenerDirector:
    proxies = urllib.request.getproxies()
    for env_k, key in (("HTTPS_PROXY", "https"), ("HTTP_PROXY", "http")):
        if os.environ.get(env_k):
            proxies[key] = os.environ[env_k]
    return urllib.request.build_opener(urllib.request.ProxyHandler(proxies))


def http_json(opener: urllib.request.OpenerDirector, req: urllib.request.Request) -> dict[str, Any]:
    with opener.open(req, timeout=45) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def run_oauth_loopback(secrets_path: Path, token_path: Path) -> str:
    """Obtain or refresh a YouTube OAuth2 access token using Desktop loopback flow."""
    opener = build_opener()
    raw = json.loads(secrets_path.read_text(encoding="utf-8"))
    cfg = raw.get("installed") or raw.get("web") or raw
    client_id = cfg["client_id"]
    client_secret = cfg["client_secret"]
    auth_uri = cfg.get("auth_uri", "https://accounts.google.com/o/oauth2/v2/auth")
    token_uri = cfg.get("token_uri", YT_TOKEN_URI)

    # Try cached token first
    if token_path.is_file():
        tok = json.loads(token_path.read_text(encoding="utf-8"))
        if tok.get("access_token") and float(tok.get("expires_at", 0)) > time.time() + 60:
            return str(tok["access_token"])
        if tok.get("refresh_token"):
            body = urllib.parse.urlencode(
                {
                    "client_id": client_id,
                    "client_secret": client_secret,
                    "refresh_token": tok["refresh_token"],
                    "grant_type": "refresh_token",
                }
            ).encode("utf-8")
            req = urllib.request.Request(token_uri, data=body, method="POST")
            refreshed = http_json(opener, req)
            tok["access_token"] = refreshed["access_token"]
            tok["expires_at"] = time.time() + int(refreshed.get("expires_in", 3600))
            token_path.write_text(json.dumps(tok, indent=2), encoding="utf-8")
            return str(tok["access_token"])

    # Interactive Desktop loopback OAuth on localhost:8789
    state = secrets.token_urlsafe(16)
    result: dict[str, Any] = {}
    done = threading.Event()

    class CallbackHandler(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            parsed = urllib.parse.urlparse(self.path)
            qs = urllib.parse.parse_qs(parsed.query)
            result["code"] = (qs.get("code") or [None])[0]
            result["state"] = (qs.get("state") or [None])[0]
            result["error"] = (qs.get("error") or [None])[0]
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(
                "<html><body style='font-family:sans-serif;background:#0b1120;color:#e2e8f0;padding:40px'>"
                "<h2>YouTube 授权完成</h2><p>可以关闭此标签页，返回 yt2douyin 网页后台查看上传进度。</p></body></html>".encode("utf-8")
            )
            done.set()

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

    server = http.server.HTTPServer(("127.0.0.1", 8789), CallbackHandler)
    redirect_uri = "http://127.0.0.1:8789/oauth2callback"
    t = threading.Thread(target=server.handle_request, daemon=True)
    t.start()

    auth_url = auth_uri + "?" + urllib.parse.urlencode(
        {
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": YT_SCOPE,
            "access_type": "offline",
            "prompt": "consent",
            "state": state,
        }
    )
    webbrowser.open(auth_url)

    if not done.wait(timeout=180):
        server.server_close()
        raise TimeoutError("Timed out waiting for Google OAuth authorization in browser (180s).")
    server.server_close()

    if result.get("error") or not result.get("code"):
        raise RuntimeError(f"YouTube OAuth failed: {result.get('error') or 'missing code'}")
    if result.get("state") != state:
        raise RuntimeError("OAuth state mismatch.")

    token_body = urllib.parse.urlencode(
        {
            "code": result["code"],
            "client_id": client_id,
            "client_secret": client_secret,
            "redirect_uri": redirect_uri,
            "grant_type": "authorization_code",
        }
    ).encode("utf-8")
    req = urllib.request.Request(token_uri, data=token_body, method="POST")
    tok = http_json(opener, req)
    tok["expires_at"] = time.time() + int(tok.get("expires_in", 3600))
    token_path.parent.mkdir(parents=True, exist_ok=True)
    token_path.write_text(json.dumps(tok, indent=2), encoding="utf-8")
    return str(tok["access_token"])


def upload_to_youtube(
    video_path: Path,
    meta: dict[str, Any],
    secrets_path: Path,
    token_path: Path,
) -> dict[str, Any]:
    """Perform YouTube Data API v3 resumable video upload."""
    access_token = run_oauth_loopback(secrets_path, token_path)
    opener = build_opener()

    video_bytes = video_path.read_bytes()
    payload = {
        "snippet": {
            "title": str(meta["title"])[:100],
            "description": str(meta["description"])[:5000],
            "tags": list(meta.get("tags") or []),
            "categoryId": "28",  # Science & Technology
        },
        "status": {
            "privacyStatus": str(meta.get("privacy", "unlisted")),
            "selfDeclaredMadeForKids": False,
            "containsSyntheticMedia": True,
        },
    }
    init_body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    init_req = urllib.request.Request(
        YT_UPLOAD_URI,
        data=init_body,
        method="POST",
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Length": str(len(video_bytes)),
            "X-Upload-Content-Type": "video/mp4",
        },
    )
    with opener.open(init_req, timeout=45) as init_resp:
        upload_url = init_resp.headers.get("Location")
    if not upload_url:
        raise RuntimeError("YouTube API did not return resumable upload Location header.")

    put_req = urllib.request.Request(
        upload_url,
        data=video_bytes,
        method="PUT",
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "video/mp4",
            "Content-Length": str(len(video_bytes)),
        },
    )
    with opener.open(put_req, timeout=300) as up_resp:
        created = json.loads(up_resp.read().decode("utf-8", errors="replace"))

    vid_id = created.get("id", "")
    return {
        "ok": True,
        "video_id": vid_id,
        "shorts_url": f"https://youtube.com/shorts/{vid_id}" if vid_id else "",
        "watch_url": f"https://www.youtube.com/watch?v={vid_id}" if vid_id else "",
        "studio_url": f"https://studio.youtube.com/video/{vid_id}/edit" if vid_id else YT_STUDIO_URL,
        "privacy": payload["status"]["privacyStatus"],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate YouTube Shorts bundle or upload via YouTube Data API v3.")
    parser.add_argument("--spec", required=True, help="Path to spec.json")
    parser.add_argument("--media-dir", required=True, help="Directory containing video.mp4")
    parser.add_argument("--client-secrets", default=None, help="Path to Google OAuth client_secrets.json")
    parser.add_argument("--privacy", default=None, choices=["public", "unlisted", "private"], help="Override privacy status")
    parser.add_argument("--upload", action="store_true", help="Upload directly to YouTube via Data API v3")
    parser.add_argument("--open-studio", action="store_true", help="Open YouTube Studio in browser")
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parent.parent
    spec = json.loads(Path(args.spec).resolve().read_text(encoding="utf-8"))
    media_dir = Path(args.media_dir).resolve()
    video_path = media_dir / "video.mp4"

    yt_cfg = dict(spec.get("youtube") or {})
    if not yt_cfg.get("title"):
        base_title = spec.get("publish", {}).get("title") or spec.get("topic") or "AI Benchmark"
        yt_cfg["title"] = f"{base_title[:85]} #Shorts"
    if not yt_cfg.get("description"):
        yt_cfg["description"] = yt_cfg["title"]
    if args.privacy:
        yt_cfg["privacy"] = args.privacy
    yt_cfg.setdefault("privacy", "unlisted")
    yt_cfg.setdefault("tags", ["AI", "Shorts"])

    secrets_path = (
        Path(args.client_secrets).resolve()
        if args.client_secrets
        else (repo_root / "config" / "youtube_client_secrets.json")
    )
    token_path = repo_root / "config" / "youtube_token.json"

    bundle = {
        "video_path": str(video_path),
        "title": yt_cfg["title"],
        "description": yt_cfg["description"],
        "tags": yt_cfg["tags"],
        "privacy": yt_cfg["privacy"],
        "has_client_secrets": secrets_path.is_file(),
        "studio_url": YT_STUDIO_URL,
        "synthetic_media_note": "上传时勾选 Altered or synthetic content（含 AI 配音或合成画面）以符合 YouTube Shorts 规范。",
    }

    json_path = media_dir / "youtube_bundle.json"
    md_path = media_dir / "youtube_bundle.md"
    json_path.write_text(json.dumps(bundle, ensure_ascii=False, indent=2), encoding="utf-8")

    md_lines = [
        f"# YouTube Shorts 待发包：{bundle['title']}",
        "",
        f"- **成片文件**：`{video_path}`",
        f"- **可见范围**：`{bundle['privacy']}`",
        f"- **API OAuth 配置就绪**：`{bundle['has_client_secrets']}`",
        "",
        "## 标题（Title）",
        "```text",
        bundle["title"],
        "```",
        "",
        "## 简介（Description）",
        "```text",
        bundle["description"],
        "```",
        "",
        "## 标签（Tags）",
        "```text",
        ", ".join(bundle["tags"]),
        "```",
        "",
        f"YouTube Studio 上传入口：{YT_STUDIO_URL}",
        "",
    ]
    md_path.write_text("\n".join(md_lines), encoding="utf-8")

    if args.open_studio:
        webbrowser.open(YT_STUDIO_URL)

    if args.upload:
        if not video_path.is_file():
            raise FileNotFoundError(f"Video not found: {video_path}")
        if not secrets_path.is_file():
            raise FileNotFoundError(
                f"Missing Google OAuth client_secrets.json at {secrets_path}. "
                "Upload it in Web Studio or pass --client-secrets."
            )
        up_res = upload_to_youtube(video_path, bundle, secrets_path, token_path)
        print(json.dumps(up_res, ensure_ascii=False, indent=2))
        return

    print(
        json.dumps(
            {
                "ok": True,
                "mode": "youtube_staging",
                "bundle_json": str(json_path),
                "bundle_md": str(md_path),
                "has_client_secrets": bundle["has_client_secrets"],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
