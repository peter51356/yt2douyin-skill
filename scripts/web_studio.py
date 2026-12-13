#!/usr/bin/env python3
"""
Account-First Visual Web Studio for yt2douyin-skill (Python stdlib, zero framework deps).

Architecture:
- Primary entity: Douyin Multi-Account Hub (`DOUYIN_OPEN_CLI_AUTH_DIR`) + YouTube Channel
- Secondary scalable asset pool: Unlimited independent video projects under `output/video_projects/<id>/`
- Shared Real-Human Voice Library under `output/voice_library/` + `output/active_voice/`
- `onetake` Editorial Motion Rendering + 5-Platform Matrix Publishing
"""

from __future__ import annotations

import argparse
import base64
import importlib
import json
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

WIN_NO_WINDOW = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
REPO_ROOT = Path(__file__).resolve().parent.parent
LEGACY_SPEC_PATH = REPO_ROOT / "examples" / "qwen4-35b-a3b" / "spec.json"
OUT_ROOT = REPO_ROOT / "output"
LEGACY_OUT_DIR = OUT_ROOT / "qwen4-35b-a3b"
WEB_INDEX = REPO_ROOT / "web" / "index.html"
CONFIG_DIR = REPO_ROOT / "config"
CREATOR_DOUYIN_URL = "https://creator.douyin.com/creator-micro/content/upload"
YT_STUDIO_URL = "https://studio.youtube.com/"

sys.path.insert(0, str(REPO_ROOT / "scripts"))
import studio_addons  # type: ignore  # noqa: E402

_LOCK = threading.Lock()
_ACTIVE_ACC = "default"
_ACTIVE_PROJECT = "jev_307w_onetake"
_JOB_STATE: dict[str, Any] = {
    "running": False,
    "task": "idle",
    "message": "就绪",
    "last_error": None,
    "updated_at": time.time(),
}
_QR_STATE: dict[str, Any] = {
    "path": None,
    "expires_at": None,
    "status": "idle",
}
_AUTH_CACHE: dict[str, Any] = {
    "value": {"installed": True, "logged_in": False, "version": "检测中...", "status": "checking", "remaining_text": "24h 扫码授权"},
    "ts": 0.0,
    "refreshing": False,
}


def _configure_silent_stdio() -> None:
    if sys.stdout is None or sys.stderr is None:
        log_path = OUT_ROOT / "web_studio.log"
        log_path.parent.mkdir(parents=True, exist_ok=True)
        fh = open(log_path, "a", encoding="utf-8", buffering=1)  # noqa: SIM115
        if sys.stdout is None:
            sys.stdout = fh
        if sys.stderr is None:
            sys.stderr = fh


def _bootstrap_storage() -> None:
    global _ACTIVE_PROJECT
    studio_addons.ensure_shared_voices(OUT_ROOT, LEGACY_OUT_DIR)
    studio_addons.ensure_projects_migrated(OUT_ROOT, LEGACY_OUT_DIR, LEGACY_SPEC_PATH)
    projs = studio_addons.list_projects(OUT_ROOT)
    if projs:
        ids = [p["id"] for p in projs]
        if _ACTIVE_PROJECT not in ids:
            _ACTIVE_PROJECT = ids[0]


def _proj_dir(proj_id: str | None = None) -> Path:
    with _LOCK:
        pid = proj_id or _ACTIVE_PROJECT
    safe = re.sub(r"[^a-zA-Z0-9_-]", "", str(pid or "")) or "jev_307w_onetake"
    return OUT_ROOT / "video_projects" / safe


def _proj_spec(proj_id: str | None = None) -> Path:
    return _proj_dir(proj_id) / "spec.json"


def _active_voice_dir() -> Path:
    return OUT_ROOT / "active_voice"


def _find_douyin_cli() -> str | None:
    found = shutil.which("douyin-open-cli")
    if found:
        return found
    for cand in (
        Path(os.environ.get("LOCALAPPDATA", "")) / "douyin-open-cli" / "bin" / "douyin-open-cli.exe",
        Path.home() / ".local" / "bin" / "douyin-open-cli",
    ):
        if cand.is_file():
            return str(cand)
    return None


def _run_cmd(cmd: list[str], timeout: int = 180, env: dict[str, str] | None = None) -> tuple[int, str, str]:
    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        env=env,
        creationflags=WIN_NO_WINDOW,
    )
    return proc.returncode, proc.stdout.strip(), proc.stderr.strip()


def _douyin_env() -> dict[str, str]:
    with _LOCK:
        acc = _ACTIVE_ACC
    return studio_addons.get_douyin_env(CONFIG_DIR, acc)


def _parse_json_tail(text: str) -> dict[str, Any]:
    for line in reversed(text.splitlines()):
        line = line.strip()
        if line.startswith("{") and line.endswith("}"):
            try:
                return json.loads(line)
            except json.JSONDecodeError:
                pass
    try:
        return json.loads(text)
    except Exception:
        return {}


def _refresh_douyin_auth_sync() -> dict[str, Any]:
    val: dict[str, Any] | None = None
    try:
        cli = _find_douyin_cli()
        env = _douyin_env()
        if not cli:
            val = {"installed": False, "logged_in": False, "version": "未安装", "status": "cli_missing", "remaining_text": "未安装 CLI"}
        else:
            _, ver, _ = _run_cmd([cli, "--version"], timeout=25, env=env)
            code, out, _ = _run_cmd([cli, "auth", "status"], timeout=25, env=env)
            parsed = _parse_json_tail(out)
            data = parsed.get("data") if isinstance(parsed.get("data"), dict) else {}
            val = studio_addons.enrich_auth_countdown(
                {
                    "installed": True,
                    "version": ver.splitlines()[0] if ver else "installed",
                    "logged_in": bool(data.get("logged_in")),
                    "status": data.get("credential_status", "unknown" if code == 0 else "error"),
                    "expires_at": data.get("expires_at"),
                }
            )
    except Exception:
        val = None
    finally:
        with _LOCK:
            if val is not None:
                _AUTH_CACHE["value"] = val
                _AUTH_CACHE["ts"] = time.time()
            _AUTH_CACHE["refreshing"] = False
    return val or dict(_AUTH_CACHE["value"])


def _get_douyin_auth_status() -> dict[str, Any]:
    now = time.time()
    with _LOCK:
        stale = (now - _AUTH_CACHE["ts"]) > 60.0
        if stale and not _AUTH_CACHE["refreshing"]:
            _AUTH_CACHE["refreshing"] = True
            threading.Thread(target=_refresh_douyin_auth_sync, daemon=True).start()
        return dict(_AUTH_CACHE["value"])


def _list_mic_recordings(pdir: Path) -> dict[str, str]:
    rec_dir = pdir / "user_recordings"
    found: dict[str, str] = {}
    if not rec_dir.is_dir():
        return found
    for f in rec_dir.iterdir():
        m = re.match(r"scene_(\d+)\.(webm|wav|mp3|m4a|ogg)$", f.name)
        if m and f.stat().st_size > 500:
            found[str(int(m.group(1)))] = f.name
    return found


def _build_state() -> dict[str, Any]:
    global _ACTIVE_PROJECT
    projects = studio_addons.list_projects(OUT_ROOT)
    with _LOCK:
        if projects and _ACTIVE_PROJECT not in [p["id"] for p in projects]:
            _ACTIVE_PROJECT = projects[0]["id"]
        active_pid = _ACTIVE_PROJECT
        active_acc = _ACTIVE_ACC
        job = dict(_JOB_STATE)
        qr = {
            "has_qr": bool(_QR_STATE["path"] and Path(_QR_STATE["path"]).is_file()),
            "expires_at": _QR_STATE["expires_at"],
            "status": _QR_STATE["status"],
        }

    pdir = _proj_dir(active_pid)
    pspec = _proj_spec(active_pid)
    spec = json.loads(pspec.read_text(encoding="utf-8")) if pspec.is_file() else {}
    timings = json.loads((pdir / "timings.json").read_text(encoding="utf-8")) if (pdir / "timings.json").is_file() else {}
    dy_bundle = json.loads((pdir / "publish_bundle.json").read_text(encoding="utf-8")) if (pdir / "publish_bundle.json").is_file() else {}
    yt_bundle = json.loads((pdir / "youtube_bundle.json").read_text(encoding="utf-8")) if (pdir / "youtube_bundle.json").is_file() else {}
    gap_report = (
        json.loads((LEGACY_SPEC_PATH.parent / "gap_report.json").read_text(encoding="utf-8"))
        if (LEGACY_SPEC_PATH.parent / "gap_report.json").is_file()
        else {}
    )

    video_file = pdir / "video.mp4"
    video_mtime = int(video_file.stat().st_mtime) if video_file.is_file() else 0

    av_dir = _active_voice_dir()
    ref_voice = av_dir / "ref_voice.wav"
    ref_meta = json.loads((av_dir / "ref_voice.json").read_text(encoding="utf-8")) if (av_dir / "ref_voice.json").is_file() else {}

    summary = {
        "total_projects": len(projects),
        "ready_projects": sum(1 for p in projects if p["status"] == "ready"),
        "draft_projects": sum(1 for p in projects if p["status"] == "draft"),
        "published_projects": sum(1 for p in projects if p["status"] == "published"),
    }

    return {
        "account_summary": summary,
        "douyin_accounts": studio_addons.list_douyin_accounts(CONFIG_DIR),
        "active_douyin_account": active_acc,
        "douyin_auth": _get_douyin_auth_status(),
        "douyin_qr": qr,
        "analysis_records": studio_addons.list_analysis_records(OUT_ROOT),
        "latest_analysis": studio_addons.get_latest_analysis_record(OUT_ROOT, active_acc),
        "youtube_has_secrets": (CONFIG_DIR / "youtube_client_secrets.json").is_file(),
        "youtube_has_token": (CONFIG_DIR / "youtube_token.json").is_file(),
        "projects": projects,
        "active_project_id": active_pid,
        "spec": spec,
        "duration_sec": timings.get("total_duration"),
        "audio_sources": timings.get("audio_sources", []),
        "video_exists": video_file.is_file(),
        "video_mtime": video_mtime,
        "video_meta": dy_bundle.get("video", {}),
        "douyin_bundle": dy_bundle,
        "youtube_bundle": yt_bundle,
        "gap_report": gap_report,
        "has_ref_voice": ref_voice.is_file(),
        "has_ref_frame": (av_dir / "ref_voice_frame.jpg").is_file(),
        "ref_voice_mtime": int(ref_voice.stat().st_mtime) if ref_voice.is_file() else 0,
        "ref_voice_meta": ref_meta,
        "voice_presets": studio_addons.VOICE_PRESETS,
        "voice_library": studio_addons.list_voice_profiles(OUT_ROOT),
        "look_options": studio_addons.LOOK_OPTIONS,
        "remix_recipes": [{"id": r["id"], "name": r["name"], "tag": r["tag"]} for r in studio_addons.REMIX_RECIPES],
        "matrix_pack": studio_addons.build_matrix_pack(spec),
        "mic_recordings": _list_mic_recordings(pdir),
        "job": job,
    }


def _set_job(running: bool, task: str, message: str, error: str | None = None) -> None:
    with _LOCK:
        _JOB_STATE["running"] = running
        _JOB_STATE["task"] = task
        _JOB_STATE["message"] = message
        _JOB_STATE["last_error"] = error
        _JOB_STATE["updated_at"] = time.time()


def _bg_render(proj_id: str) -> None:
    try:
        pdir = _proj_dir(proj_id)
        pspec = _proj_spec(proj_id)
        studio_addons.sync_active_voice_to_project(OUT_ROOT, pdir)
        _set_job(True, "render", f"正在用真人声线 + onetake 动效合成「{proj_id}」...")
        py = sys.executable.replace("pythonw.exe", "python.exe")
        if not Path(py).is_file():
            py = "python"
        code, out, err = _run_cmd(
            [py, str(REPO_ROOT / "scripts" / "render_short.py"), "--spec", str(pspec), "--out-dir", str(pdir)],
            timeout=360,
        )
        if code != 0:
            raise RuntimeError(err or out or f"render_short exited {code}")

        _set_job(True, "bundle", "正在校验抖音规格并生成五平台待发包...")
        _run_cmd([py, str(REPO_ROOT / "scripts" / "publish_guard.py"), "--spec", str(pspec), "--media-dir", str(pdir)], timeout=60)
        _run_cmd([py, str(REPO_ROOT / "scripts" / "publish_youtube.py"), "--spec", str(pspec), "--media-dir", str(pdir)], timeout=60)
        studio_addons.update_project_meta(OUT_ROOT, proj_id, status="ready")
        _set_job(False, "idle", f"素材「{proj_id}」已合成完毕并更新至视频素材库！")
    except Exception as exc:  # noqa: BLE001
        _set_job(False, "error", "渲染失败", str(exc))


def _bg_youtube_upload(proj_id: str, privacy: str) -> None:
    try:
        pdir = _proj_dir(proj_id)
        pspec = _proj_spec(proj_id)
        _set_job(True, "yt_upload", "正在通过 YouTube Data API v3 上传（首次会弹出 Google 授权页）...")
        py = sys.executable.replace("pythonw.exe", "python.exe")
        if not Path(py).is_file():
            py = "python"
        code, out, err = _run_cmd(
            [py, str(REPO_ROOT / "scripts" / "publish_youtube.py"), "--spec", str(pspec), "--media-dir", str(pdir), "--privacy", privacy, "--upload"],
            timeout=360,
        )
        if code != 0:
            raise RuntimeError(err or out or f"YouTube upload exited {code}")
        res = _parse_json_tail(out)
        url = res.get("shorts_url") or res.get("watch_url") or "已上传"
        _set_job(False, "idle", f"YouTube Shorts 上传成功：{url}")
    except Exception as exc:  # noqa: BLE001
        _set_job(False, "error", "YouTube 上传失败", str(exc))


class StudioHandler(BaseHTTPRequestHandler):
    def _send_json(self, obj: Any, status: int = 200) -> None:
        raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def _read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            return {}
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def _serve_file_range(self, file_path: Path) -> None:
        if not file_path.is_file():
            self.send_error(404, "File not found")
            return
        file_size = file_path.stat().st_size
        ctype, _ = mimetypes.guess_type(str(file_path))
        ctype = ctype or "application/octet-stream"
        range_hdr = self.headers.get("Range")
        if range_hdr:
            m = re.match(r"bytes=(\d*)-(\d*)", range_hdr)
            if m:
                start = int(m.group(1)) if m.group(1) else 0
                end = int(m.group(2)) if m.group(2) else file_size - 1
                end = min(end, file_size - 1)
                length = max(0, end - start + 1)
                self.send_response(206)
                self.send_header("Content-Type", ctype)
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Range", f"bytes {start}-{end}/{file_size}")
                self.send_header("Content-Length", str(length))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                with open(file_path, "rb") as f:
                    f.seek(start)
                    remaining = length
                    while remaining > 0:
                        chunk = f.read(min(65536, remaining))
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                        remaining -= len(chunk)
                return

        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(file_size))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        with open(file_path, "rb") as f:
            shutil.copyfileobj(f, self.wfile)

    def do_GET(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path in ("/", "/index.html"):
            self._serve_file_range(WEB_INDEX)
            return
        if path == "/favicon.ico":
            svg = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><rect width="32" height="32" rx="8" fill="#0f172a"/><circle cx="16" cy="16" r="9" fill="#22d3ee"/></svg>'
            self.send_response(200)
            self.send_header("Content-Type", "image/svg+xml")
            self.send_header("Content-Length", str(len(svg)))
            self.send_header("Cache-Control", "public, max-age=86400")
            self.end_headers()
            self.wfile.write(svg)
            return
        if path == "/api/projects/export.srt":
            qs = urllib.parse.parse_qs(parsed.query)
            req_pid = (qs.get("id") or [""])[0]
            pdir = _proj_dir(req_pid or None)
            raw_srt = studio_addons.export_project_srt_bytes(pdir)
            self.send_response(200)
            self.send_header("Content-Type", "application/x-subrip; charset=utf-8")
            self.send_header("Content-Disposition", f'attachment; filename="{pdir.name}.srt"')
            self.send_header("Content-Length", str(len(raw_srt)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw_srt)
            return
        if path == "/api/projects/export.gif":
            qs = urllib.parse.parse_qs(parsed.query)
            req_pid = (qs.get("id") or [""])[0]
            pdir = _proj_dir(req_pid or None)
            try:
                gif_p = studio_addons.export_project_gif(pdir, width=320, fps=12)
                raw_gif = gif_p.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "image/gif")
                self.send_header("Content-Disposition", f'attachment; filename="{pdir.name}.gif"')
                self.send_header("Content-Length", str(len(raw_gif)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(raw_gif)
            except Exception as exc:  # noqa: BLE001
                self._send_json({"ok": False, "error": str(exc)}, status=400)
            return
        if path.startswith("/assets/"):
            rel = path[len("/assets/") :]
            if ".." in rel or "\\" in rel or rel.startswith("/"):
                self.send_error(403, "Forbidden")
                return
            self._serve_file_range(REPO_ROOT / "assets" / rel)
            return
        if path == "/api/state":
            self._send_json(_build_state())
            return
        if path == "/api/douyin/qr.png":
            with _LOCK:
                qr_p = _QR_STATE.get("path")
            if qr_p and Path(qr_p).is_file():
                self._serve_file_range(Path(qr_p))
            else:
                self.send_error(404, "No active QR image")
            return
        if path == "/api/douyin/export-works.csv":
            with _LOCK:
                acc = _ACTIVE_ACC
            raw_csv = studio_addons.export_works_csv_bytes(OUT_ROOT, acc)
            self.send_response(200)
            self.send_header("Content-Type", "text/csv; charset=utf-8")
            self.send_header("Content-Disposition", f'attachment; filename="douyin-works-{acc}.csv"')
            self.send_header("Content-Length", str(len(raw_csv)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw_csv)
            return
        if path == "/api/douyin/export-analysis.md":
            qs = urllib.parse.parse_qs(parsed.query)
            req_id = (qs.get("id") or [""])[0]
            with _LOCK:
                acc = _ACTIVE_ACC
            rec_id, raw_md = studio_addons.export_analysis_md_bytes(OUT_ROOT, record_id=req_id, acc_id=acc)
            self.send_response(200)
            self.send_header("Content-Type", "text/markdown; charset=utf-8")
            self.send_header("Content-Disposition", f'attachment; filename="douyin-analysis-{rec_id}.md"')
            self.send_header("Content-Length", str(len(raw_md)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw_md)
            return
        if path.startswith("/media/projects/"):
            rest = path[len("/media/projects/") :]
            parts = rest.split("/")
            if len(parts) != 2 or not re.fullmatch(r"[a-zA-Z0-9_-]+", parts[0]) or ".." in parts[1] or "\\" in parts[1]:
                self.send_error(403, "Forbidden")
                return
            self._serve_file_range(OUT_ROOT / "video_projects" / parts[0] / parts[1])
            return
        if path.startswith("/media/voice/"):
            rel = path[len("/media/voice/") :]
            if ".." in rel or "/" in rel or "\\" in rel:
                self.send_error(403, "Forbidden")
                return
            self._serve_file_range(_active_voice_dir() / rel)
            return
        if path.startswith("/media/"):
            rel = path[len("/media/") :]
            if ".." in rel or "/" in rel or "\\" in rel:
                self.send_error(403, "Forbidden")
                return
            cand = _proj_dir() / rel
            if not cand.is_file():
                cand = _active_voice_dir() / rel
            self._serve_file_range(cand)
            return

        self.send_error(404, "Not found")

    def do_POST(self) -> None:  # noqa: N802
        global _ACTIVE_ACC, _ACTIVE_PROJECT
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        try:
            # ─── Multi-Video Asset Project APIs ───
            if path == "/api/projects/select":
                data = self._read_json()
                pid = re.sub(r"[^a-zA-Z0-9_-]", "", str(data.get("id") or data.get("project_id") or ""))
                if not (OUT_ROOT / "video_projects" / pid).is_dir():
                    self._send_json({"ok": False, "error": f"项目不存在: {pid}"}, status=404)
                    return
                with _LOCK:
                    _ACTIVE_PROJECT = pid
                self._send_json({"ok": True, "active_project_id": pid})
                return

            if path == "/api/projects/create":
                data = self._read_json()
                res = studio_addons.create_project(
                    OUT_ROOT,
                    title=str(data.get("title") or ""),
                    recipe_id=str(data.get("recipe_id") or "v6_yt_4090_gap"),
                    custom_scenes=data.get("scenes"),
                    look=str(data.get("look") or "tabletop"),
                    brand_badge=str(data.get("brand_badge") or ""),
                )
                with _LOCK:
                    _ACTIVE_PROJECT = res["project"]["id"]
                self._send_json(res)
                return

            if path == "/api/projects/upload-mp4":
                data = self._read_json()
                title = str(data.get("title") or "本地导入视频")
                raw_mp4 = base64.b64decode(str(data.get("mp4_b64") or ""))
                if len(raw_mp4) < 1024:
                    self._send_json({"ok": False, "error": "MP4 文件为空或无效"}, status=400)
                    return
                res = studio_addons.import_local_mp4_project(OUT_ROOT, title, raw_mp4)
                with _LOCK:
                    _ACTIVE_PROJECT = res["project"]["id"]
                self._send_json(res)
                return

            if path == "/api/projects/update":
                data = self._read_json()
                res = studio_addons.update_project_meta(
                    OUT_ROOT,
                    str(data.get("id") or _ACTIVE_PROJECT),
                    status=data.get("status"),
                    title=data.get("title"),
                )
                self._send_json(res)
                return

            if path == "/api/projects/delete":
                data = self._read_json()
                pid = str(data.get("id") or "")
                res = studio_addons.delete_project(OUT_ROOT, pid)
                projs = studio_addons.list_projects(OUT_ROOT)
                with _LOCK:
                    if _ACTIVE_PROJECT == pid and projs:
                        _ACTIVE_PROJECT = projs[0]["id"]
                self._send_json(res)
                return

            # ─── Active Project Script, Render & Mic ───
            if path == "/api/save-spec":
                data = self._read_json()
                pdir = _proj_dir()
                pspec = _proj_spec()
                pspec.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
                if data.get("topic"):
                    studio_addons.update_project_meta(OUT_ROOT, pdir.name, title=str(data["topic"]))
                py = sys.executable.replace("pythonw.exe", "python.exe")
                if not Path(py).is_file():
                    py = "python"
                if (pdir / "video.mp4").is_file():
                    _run_cmd([py, str(REPO_ROOT / "scripts" / "publish_guard.py"), "--spec", str(pspec), "--media-dir", str(pdir)], timeout=30)
                    _run_cmd([py, str(REPO_ROOT / "scripts" / "publish_youtube.py"), "--spec", str(pspec), "--media-dir", str(pdir)], timeout=30)
                self._send_json({"ok": True})
                return

            if path == "/api/render":
                with _LOCK:
                    if _JOB_STATE["running"]:
                        self._send_json({"ok": False, "error": "已有渲染或上传任务正在运行"}, status=409)
                        return
                    pid = _ACTIVE_PROJECT
                threading.Thread(target=_bg_render, args=(pid,), daemon=True).start()
                self._send_json({"ok": True, "started": True, "project_id": pid})
                return

            if path == "/api/upload-scene-audio":
                data = self._read_json()
                idx = int(data["scene_idx"])
                rec_dir = _proj_dir() / "user_recordings"
                rec_dir.mkdir(parents=True, exist_ok=True)
                for old in rec_dir.glob(f"scene_{idx:02d}.*"):
                    old.unlink(missing_ok=True)
                if data.get("clear"):
                    self._send_json({"ok": True, "cleared": True})
                    return
                ext = re.sub(r"[^a-z0-9]", "", str(data.get("ext", "webm")).lower()) or "webm"
                raw_bytes = base64.b64decode(data["audio_b64"])
                out_file = rec_dir / f"scene_{idx:02d}.{ext}"
                out_file.write_bytes(raw_bytes)
                self._send_json({"ok": True, "file": out_file.name, "bytes": len(raw_bytes)})
                return

            if path == "/api/apply-recipe":
                data = self._read_json()
                recipe_id = str(data.get("recipe_id") or "").strip()
                brand_badge = data.get("brand_badge")
                look = data.get("look")
                pspec = _proj_spec()
                spec = json.loads(pspec.read_text(encoding="utf-8"))
                if brand_badge is not None and str(brand_badge).strip():
                    spec["brand_badge"] = str(brand_badge).strip()
                valid_looks = {x["id"] for x in studio_addons.LOOK_OPTIONS}
                if look in valid_looks:
                    spec["look"] = look
                if recipe_id:
                    found = next((r for r in studio_addons.REMIX_RECIPES if r["id"] == recipe_id), None)
                    if not found:
                        self._send_json({"ok": False, "error": f"未找到配方 {recipe_id}"}, status=404)
                        return
                    spec["scenes"] = json.loads(json.dumps(found["scenes"]))
                pspec.write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf-8")
                self._send_json({"ok": True, "spec": spec})
                return

            # ─── Shared Voice Library & Preview ───
            if path == "/api/clone/sample-youtube":
                data = self._read_json()
                source = str(data.get("source") or "").strip()
                start_sec = int(data.get("start_sec") or 90)
                duration_sec = int(data.get("duration_sec") or 9)
                profile_slug = str(data.get("profile_id") or "").strip()
                profile_label = str(data.get("profile_label") or "").strip()
                import voice_cloner  # type: ignore

                importlib.reload(voice_cloner)
                av_dir = _active_voice_dir()
                av_dir.mkdir(parents=True, exist_ok=True)
                res = voice_cloner.sample_youtube_voice(source, av_dir / "ref_voice.wav", start_sec=start_sec, duration_sec=duration_sec)
                slug = profile_slug or re.sub(r"[^a-zA-Z0-9_-]", "_", str(res.get("uploader") or "custom"))[:20] or f"yt_{int(time.time()) % 10000}"
                # Save into shared voice_library
                dest = OUT_ROOT / "voice_library" / slug
                dest.mkdir(parents=True, exist_ok=True)
                for fn in ("ref_voice.wav", "ref_voice_frame.jpg", "ref_voice.json"):
                    if (av_dir / fn).is_file():
                        shutil.copyfile(av_dir / fn, dest / fn)
                res["profile_id"] = slug
                res["profile_label"] = profile_label or str(res.get("uploader") or slug)
                (dest / "ref_voice.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
                (av_dir / "ref_voice.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
                studio_addons.sync_active_voice_to_project(OUT_ROOT, _proj_dir())
                self._send_json(res)
                return

            if path == "/api/voices/activate":
                data = self._read_json()
                slug = re.sub(r"[^a-zA-Z0-9_-]", "_", str(data.get("id") or "").strip())
                src = OUT_ROOT / "voice_library" / slug
                if not (src / "ref_voice.wav").is_file():
                    self._send_json({"ok": False, "error": f"未找到声线 {slug}"}, status=404)
                    return
                av_dir = _active_voice_dir()
                av_dir.mkdir(parents=True, exist_ok=True)
                for fn in ("ref_voice.wav", "ref_voice_frame.jpg", "ref_voice.json"):
                    if (src / fn).is_file():
                        shutil.copyfile(src / fn, av_dir / fn)
                studio_addons.sync_active_voice_to_project(OUT_ROOT, _proj_dir())
                self._send_json({"ok": True, "profile": slug})
                return

            if path == "/api/clone/preview":
                data = self._read_json()
                text = str(data.get("text") or "").strip()
                voice = str(data.get("voice") or "clone:auto").strip()
                ref_wav = _active_voice_dir() / "ref_voice.wav"
                if not text or not ref_wav.is_file():
                    self._send_json({"ok": False, "error": "文本或参考声纹为空"}, status=400)
                    return
                import voice_cloner  # type: ignore

                importlib.reload(voice_cloner)
                eng = voice.split(":", 1)[1] if voice.startswith("clone:") else "auto"
                preview_wav = _active_voice_dir() / "preview_line.wav"
                used = voice_cloner.clone_speech(ref_wav, text, preview_wav, engine=eng)
                self._send_json({"ok": True, "engine": used, "url": f"/media/voice/preview_line.wav?t={int(time.time())}"})
                return

            # ─── Douyin Official CLI Multi-Account Hub & Huashu Toolbox ───
            if path == "/api/douyin/accounts":
                data = self._read_json()
                action = str(data.get("action") or "switch")
                if action == "create":
                    entry = studio_addons.create_douyin_account(CONFIG_DIR, str(data.get("label") or ""))
                    with _LOCK:
                        _ACTIVE_ACC = entry["id"]
                        _AUTH_CACHE["ts"] = 0.0
                        _QR_STATE["path"] = None
                        _QR_STATE["status"] = "idle"
                    threading.Thread(target=_refresh_douyin_auth_sync, daemon=True).start()
                    self._send_json({"ok": True, "account": entry, "accounts": studio_addons.list_douyin_accounts(CONFIG_DIR)})
                    return
                target_id = str(data.get("id") or "default")
                with _LOCK:
                    _ACTIVE_ACC = target_id
                    _AUTH_CACHE["ts"] = 0.0
                    _QR_STATE["path"] = None
                    _QR_STATE["status"] = "idle"
                threading.Thread(target=_refresh_douyin_auth_sync, daemon=True).start()
                self._send_json({"ok": True, "active": target_id})
                return

            if path == "/api/douyin/login-begin":
                data = self._read_json()
                cli = _find_douyin_cli()
                if not cli:
                    self._send_json({"ok": False, "error": "未找到 douyin-open-cli"}, status=400)
                    return
                cmd = [cli, "auth", "login", "--begin"]
                if bool(data.get("force")):
                    cmd.append("--force")
                code, out, err = _run_cmd(cmd, timeout=25, env=_douyin_env())
                parsed_out = _parse_json_tail(out)
                d = parsed_out.get("data") if isinstance(parsed_out.get("data"), dict) else {}
                qr_path = d.get("qr_image_path")
                st = d.get("status", "pending" if qr_path else "error")
                with _LOCK:
                    _QR_STATE["path"] = qr_path
                    _QR_STATE["expires_at"] = d.get("expires_at")
                    _QR_STATE["status"] = st
                    if st == "success":
                        _AUTH_CACHE["ts"] = 0.0
                if st == "success":
                    threading.Thread(target=_refresh_douyin_auth_sync, daemon=True).start()
                self._send_json({"ok": bool(qr_path) or st == "success", "status": st, "expires_at": d.get("expires_at"), "error": None if (qr_path or st == "success") else (err or out)})
                return

            if path == "/api/douyin/login-complete":
                cli = _find_douyin_cli()
                if not cli:
                    self._send_json({"ok": False, "error": "未找到 douyin-open-cli"}, status=400)
                    return
                code, out, err = _run_cmd([cli, "auth", "login", "--complete"], timeout=20, env=_douyin_env())
                parsed_out = _parse_json_tail(out)
                d = parsed_out.get("data") if isinstance(parsed_out.get("data"), dict) else {}
                ok = code == 0 and d.get("status") in ("success", "authorized", "logged_in", None) and parsed_out.get("ok", False)
                if ok:
                    with _LOCK:
                        _QR_STATE["status"] = "success"
                        _AUTH_CACHE["ts"] = 0.0
                    threading.Thread(target=_refresh_douyin_auth_sync, daemon=True).start()
                self._send_json({"ok": ok, "data": d, "raw_error": err if not ok else None})
                return

            if path == "/api/douyin/logout":
                cli = _find_douyin_cli()
                if not cli:
                    self._send_json({"ok": False, "error": "未找到 douyin-open-cli"}, status=400)
                    return
                code, out, err = _run_cmd([cli, "auth", "logout"], timeout=15, env=_douyin_env())
                with _LOCK:
                    _AUTH_CACHE["ts"] = 0.0
                    _QR_STATE["path"] = None
                    _QR_STATE["status"] = "idle"
                threading.Thread(target=_refresh_douyin_auth_sync, daemon=True).start()
                self._send_json({"ok": code == 0, "error": err if code != 0 else None})
                return

            if path == "/api/douyin/cli-update-check":
                cli = _find_douyin_cli()
                if not cli:
                    self._send_json({"ok": False, "error": "未找到 douyin-open-cli"}, status=400)
                    return
                code, out, err = _run_cmd([cli, "self", "update", "--check"], timeout=20, env=_douyin_env())
                self._send_json({"ok": code == 0, "output": out or err})
                return

            if path == "/api/douyin/my-videos":
                data = self._read_json()
                cli = _find_douyin_cli()
                if not cli:
                    self._send_json({"ok": False, "error": "未找到 douyin-open-cli"}, status=400)
                    return
                count = max(1, min(30, int(data.get("count") or 15)))
                code, out, err = _run_cmd([cli, "video", "list", "--count", str(count)], timeout=25, env=_douyin_env())
                parsed_out = _parse_json_tail(out)
                raw_items = studio_addons.extract_douyin_items(parsed_out)
                items = [studio_addons.normalize_douyin_item(x) for x in raw_items]
                self._send_json({"ok": code == 0 and bool(parsed_out.get("ok", False)), "items": items, "data": parsed_out.get("data"), "error": (parsed_out.get("error") or {}).get("message") or err or None})
                return

            if path == "/api/douyin/my-favorites":
                data = self._read_json()
                cli = _find_douyin_cli()
                if not cli:
                    self._send_json({"ok": False, "error": "未找到 douyin-open-cli"}, status=400)
                    return
                count = max(1, min(30, int(data.get("count") or 15)))
                code, out, err = _run_cmd([cli, "user", "favorites", "--count", str(count)], timeout=25, env=_douyin_env())
                parsed_out = _parse_json_tail(out)
                raw_items = studio_addons.extract_douyin_items(parsed_out)
                items = [studio_addons.normalize_douyin_item(x) for x in raw_items]
                self._send_json({"ok": code == 0 and bool(parsed_out.get("ok", False)), "items": items, "data": parsed_out.get("data"), "error": (parsed_out.get("error") or {}).get("message") or err or None})
                return

            if path == "/api/douyin/review":
                data = self._read_json()
                note = str(data.get("note") or "").strip()
                cli = _find_douyin_cli()
                if not cli:
                    self._send_json({"ok": False, "error": "未找到 douyin-open-cli"}, status=400)
                    return
                env = _douyin_env()
                c1, o1, e1 = _run_cmd([cli, "video", "list", "--count", "30"], timeout=25, env=env)
                p1 = _parse_json_tail(o1)
                if c1 != 0 or not p1.get("ok"):
                    self._send_json({"ok": False, "error": (p1.get("error") or {}).get("message") or e1 or "请先在左侧扫码登录抖音账号"})
                    return
                d1 = studio_addons.unwrap_douyin_payload(p1)
                vids = list(studio_addons.extract_douyin_items(p1))
                # Paginate once more if Cursor & HasMore present (up to 60 works)
                cursor = d1.get("cursor") or d1.get("Cursor") or 0
                has_more = bool(d1.get("has_more") or d1.get("HasMore"))
                if has_more and isinstance(cursor, (int, float)) and int(cursor) > 0:
                    c1b, o1b, _ = _run_cmd([cli, "video", "list", "--count", "30", "--max-time", str(int(cursor))], timeout=25, env=env)
                    p1b = _parse_json_tail(o1b)
                    if c1b == 0 and p1b.get("ok"):
                        more = studio_addons.extract_douyin_items(p1b)
                        seen_ids = {studio_addons.normalize_douyin_item(v)["id"] for v in vids}
                        for mv in more:
                            mid = studio_addons.normalize_douyin_item(mv)["id"]
                            if mid and mid not in seen_ids:
                                vids.append(mv)
                                seen_ids.add(mid)

                c2, o2, _ = _run_cmd([cli, "user", "favorites", "--count", "20"], timeout=25, env=env)
                p2 = _parse_json_tail(o2)
                favs = studio_addons.extract_douyin_items(p2) if (c2 == 0 and p2.get("ok")) else []

                # Pull official high_quality_text for up to 6 representative video items (preferring non-slides videos)
                t_cache = studio_addons.load_transcript_cache(OUT_ROOT)
                norm_vids = [studio_addons.normalize_douyin_item(v) for v in vids]
                only_videos = [nv for nv in norm_vids if not nv["is_slides"]]
                pool = only_videos if only_videos else norm_vids
                sorted_v = sorted(pool, key=lambda nv: nv["digg"], reverse=True)
                cand_v = sorted_v[:3] + (sorted_v[-3:] if len(sorted_v) > 3 else [])
                cand_ids: list[str] = []
                for cv in cand_v:
                    cid = cv["id"].strip()
                    if cid and cid not in cand_ids:
                        cand_ids.append(cid)
                cache_dirty = False
                for cid in cand_ids[:6]:
                    if cid in t_cache and t_cache[cid]:
                        continue
                    req_f = OUT_ROOT / f"tmp_vt_{cid[-6:]}.json"
                    req_f.write_text(json.dumps({"item_id": cid}, ensure_ascii=False), encoding="utf-8")
                    try:
                        ct, ot, _ = _run_cmd([cli, "video", "text", "--data", f"@{req_f}"], timeout=18, env=env)
                        pt = _parse_json_tail(ot)
                        txt = studio_addons.extract_douyin_text(pt)
                        if ct == 0 and txt:
                            t_cache[cid] = txt
                            cache_dirty = True
                    finally:
                        req_f.unlink(missing_ok=True)
                if cache_dirty:
                    studio_addons.save_transcript_cache(OUT_ROOT, t_cache)

                with _LOCK:
                    acc = _ACTIVE_ACC
                accs = studio_addons.list_douyin_accounts(CONFIG_DIR)
                acc_label = next((a["label"] for a in accs if a["id"] == acc), acc)
                rec = studio_addons.build_and_save_account_analysis(
                    vids, favs, t_cache, OUT_ROOT, acc_id=acc, acc_label=acc_label, note=note
                )
                self._send_json({"ok": True, "record": rec, "records": studio_addons.list_analysis_records(OUT_ROOT)})
                return

            if path == "/api/douyin/analysis-records":
                data = self._read_json()
                action = str(data.get("action") or "get").strip()
                rid = str(data.get("id") or "").strip()
                if action == "get":
                    rec = studio_addons.get_analysis_record(OUT_ROOT, rid)
                    self._send_json({"ok": bool(rec), "record": rec, "error": None if rec else "未找到该分析存档"})
                    return
                if action == "note":
                    rec = studio_addons.update_analysis_note(OUT_ROOT, rid, str(data.get("note") or ""))
                    self._send_json({"ok": bool(rec), "record": rec, "records": studio_addons.list_analysis_records(OUT_ROOT)})
                    return
                if action == "delete":
                    ok = studio_addons.delete_analysis_record(OUT_ROOT, rid)
                    with _LOCK:
                        acc = _ACTIVE_ACC
                    self._send_json({
                        "ok": ok,
                        "records": studio_addons.list_analysis_records(OUT_ROOT),
                        "latest": studio_addons.get_latest_analysis_record(OUT_ROOT, acc),
                    })
                    return
                self._send_json({"ok": False, "error": f"不支持的 action: {action}"}, status=400)
                return

            if path == "/api/douyin/video-text":
                data = self._read_json()
                item_id = studio_addons.resolve_douyin_item_id(str(data.get("item_id") or ""))
                if not item_id:
                    self._send_json({"ok": False, "error": "未能解析作品 ID，请粘贴抖音口令、v.douyin.com 短链或数字 ID"}, status=400)
                    return
                cli = _find_douyin_cli()
                if not cli:
                    self._send_json({"ok": False, "error": "未找到 douyin-open-cli"}, status=400)
                    return
                req_file = OUT_ROOT / "tmp_video_text_req.json"
                req_file.write_text(json.dumps({"item_id": item_id}, ensure_ascii=False), encoding="utf-8")
                try:
                    code, out, err = _run_cmd([cli, "video", "text", "--data", f"@{req_file}"], timeout=25, env=_douyin_env())
                finally:
                    req_file.unlink(missing_ok=True)
                parsed_out = _parse_json_tail(out)
                d = studio_addons.unwrap_douyin_payload(parsed_out)
                txt = studio_addons.extract_douyin_text(parsed_out)
                self._send_json({"ok": code == 0 and bool(parsed_out.get("ok", False)), "item_id": item_id, "high_quality_text": txt, "data": d, "error": (parsed_out.get("error") or {}).get("message") or err or None})
                return

            if path in ("/api/breakdown", "/api/competitor/clone-pipeline"):
                data = self._read_json()
                source = str(data.get("source") or "").strip()
                pasted = str(data.get("pasted_text") or "").strip()
                target_look = str(data.get("look") or "danche_tech").strip()
                sample_voice = bool(data.get("sample_voice", False))
                sample_start = int(data.get("start_sec") or 12)
                use_offline = bool(data.get("use_offline_asr", path == "/api/competitor/clone-pipeline"))

                def _fetch_dy_text(item_id: str) -> tuple[bool, str]:
                    cli = _find_douyin_cli()
                    if not cli:
                        return False, "未找到 douyin-open-cli"
                    req_f = OUT_ROOT / "tmp_bd_text.json"
                    req_f.write_text(json.dumps({"item_id": item_id}, ensure_ascii=False), encoding="utf-8")
                    try:
                        c, o, e = _run_cmd([cli, "video", "text", "--data", f"@{req_f}"], timeout=25, env=_douyin_env())
                    finally:
                        req_f.unlink(missing_ok=True)
                    po = _parse_json_tail(o)
                    txt = studio_addons.extract_douyin_text(po)
                    return (True, txt) if (c == 0 and po.get("ok") and txt) else (False, str((po.get("error") or {}).get("message") or e or ""))

                def _offline_asr(src_url: str) -> dict[str, Any]:
                    import voice_cloner  # type: ignore

                    importlib.reload(voice_cloner)
                    av_dir = _active_voice_dir()
                    av_dir.mkdir(parents=True, exist_ok=True)
                    sv_out = (av_dir / "ref_voice.wav") if sample_voice else None
                    asr_res = voice_cloner.transcribe_media_offline(
                        src_url,
                        max_duration_sec=75,
                        sample_voice_out=sv_out,
                        sample_start_sec=sample_start,
                        sample_dur_sec=9,
                    )
                    if sample_voice and asr_res.get("voice_sampled"):
                        vm = asr_res["voice_sampled"]
                        slug = re.sub(r"[^a-zA-Z0-9_-]", "_", str(vm.get("uploader") or "competitor"))[:20] or f"comp_{int(time.time()) % 10000}"
                        dest = OUT_ROOT / "voice_library" / slug
                        dest.mkdir(parents=True, exist_ok=True)
                        for fn in ("ref_voice.wav", "ref_voice_frame.jpg", "ref_voice.json"):
                            if (av_dir / fn).is_file():
                                shutil.copyfile(av_dir / fn, dest / fn)
                        vm["profile_id"] = slug
                        vm["profile_label"] = f"🎙️ {vm.get('uploader') or slug} · 对标采集"
                        (dest / "ref_voice.json").write_text(json.dumps(vm, ensure_ascii=False, indent=2), encoding="utf-8")
                        (av_dir / "ref_voice.json").write_text(json.dumps(vm, ensure_ascii=False, indent=2), encoding="utf-8")
                        studio_addons.sync_active_voice_to_project(OUT_ROOT, _proj_dir())
                    return asr_res

                self._send_json(
                    studio_addons.breakdown_source(
                        source,
                        pasted,
                        run_dy_text_fn=_fetch_dy_text,
                        offline_asr_fn=_offline_asr if use_offline else None,
                        target_look=target_look,
                    )
                )
                return

            if path == "/api/douyin/open-creator":
                webbrowser.open(CREATOR_DOUYIN_URL)
                self._send_json({"ok": True})
                return

            if path == "/api/open-folder":
                pdir = _proj_dir()
                vid = pdir / "video.mp4"
                if sys.platform == "win32":
                    subprocess.Popen(["explorer.exe", f"/select,{vid}" if vid.is_file() else str(pdir)], creationflags=WIN_NO_WINDOW)
                self._send_json({"ok": True})
                return

            if path == "/api/youtube/save-secrets":
                data = self._read_json()
                parsed_sec = json.loads(str(data.get("json_text", "")).strip())
                if "installed" not in parsed_sec and "web" not in parsed_sec and "client_id" not in parsed_sec:
                    raise ValueError("JSON 缺少 installed / client_id 字段")
                CONFIG_DIR.mkdir(parents=True, exist_ok=True)
                (CONFIG_DIR / "youtube_client_secrets.json").write_text(json.dumps(parsed_sec, ensure_ascii=False, indent=2), encoding="utf-8")
                self._send_json({"ok": True})
                return

            if path == "/api/youtube/upload":
                data = self._read_json()
                privacy = str(data.get("privacy", "unlisted"))
                if not (CONFIG_DIR / "youtube_client_secrets.json").is_file():
                    self._send_json({"ok": False, "error": "请先配置本地 client_secrets.json 或点「打开 YT Studio」手动上传"}, status=400)
                    return
                with _LOCK:
                    if _JOB_STATE["running"]:
                        self._send_json({"ok": False, "error": "已有后台任务运行中"}, status=409)
                        return
                    pid = _ACTIVE_PROJECT
                threading.Thread(target=_bg_youtube_upload, args=(pid, privacy), daemon=True).start()
                self._send_json({"ok": True, "started": True})
                return

            if path == "/api/youtube/open-studio":
                webbrowser.open(YT_STUDIO_URL)
                self._send_json({"ok": True})
                return

            self.send_error(404, "Unknown endpoint")
        except Exception as exc:  # noqa: BLE001
            self._send_json({"ok": False, "error": str(exc)}, status=500)

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return


def main() -> None:
    _configure_silent_stdio()
    _bootstrap_storage()
    parser = argparse.ArgumentParser(description="Start yt2douyin-skill Account-First Web Studio.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8788)
    parser.add_argument("--open", action="store_true", help="Open browser on start")
    args = parser.parse_args()

    server = ThreadingHTTPServer((args.host, args.port), StudioHandler)
    url = f"http://{args.host}:{args.port}"
    print(f"[yt2douyin-studio] Serving Account-First Studio at {url}", flush=True)
    if args.open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
