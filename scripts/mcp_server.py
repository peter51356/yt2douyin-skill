#!/usr/bin/env python3
"""
Zero-Dependency Standard MCP Server (JSON-RPC 2.0 over stdio) for yt2douyin-skill.

Exposes 8 compliant creator & video production tools to Antigravity, Claude Desktop,
Cursor, Windsurf, Codex, and any MCP client — pure Python stdlib, zero pip framework deps.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

WIN_NO_WINDOW = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
REPO_ROOT = Path(__file__).resolve().parent.parent
OUT_ROOT = REPO_ROOT / "output"
CONFIG_DIR = REPO_ROOT / "config"

sys.path.insert(0, str(REPO_ROOT / "scripts"))
import studio_addons  # type: ignore  # noqa: E402

SERVER_INFO = {"name": "yt2douyin-mcp", "version": "2.0.0"}
PROTOCOL_VERSION = "2024-11-05"


def _py_exe() -> str:
    py = sys.executable.replace("pythonw.exe", "python.exe")
    return py if Path(py).is_file() else sys.executable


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


TOOLS: list[dict[str, Any]] = [
    {
        "name": "yt2douyin_status",
        "description": "Check official douyin-open-cli version, active account auth status & 24h countdown, project count, available looks, and voice library.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "account_id": {"type": "string", "description": "Account slot id (default: 'default')"},
            },
        },
    },
    {
        "name": "yt2douyin_list_projects",
        "description": "List all local video projects in output/video_projects/ with status, visual look, duration, audio sources, mp4/cover/srt paths.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "yt2douyin_list_voices",
        "description": "List built-in on-camera creator voice presets and locally sampled voice_library profiles.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "yt2douyin_check_gap",
        "description": "Run Douyin info-gap check and self-dedup audit via scripts/check_gap.py.",
        "inputSchema": {
            "type": "object",
            "required": ["topic", "keywords"],
            "properties": {
                "topic": {"type": "string"},
                "keywords": {"type": "array", "items": {"type": "string"}},
                "depth_terms": {"type": "array", "items": {"type": "string"}},
                "web_hits": {"type": "integer", "default": 0},
                "out_dir": {"type": "string", "description": "Optional output directory"},
            },
        },
    },
    {
        "name": "yt2douyin_transcribe_and_breakdown",
        "description": "Offline-transcribe (YouTube/Bilibili/Douyin/local file) + 6-step viral breakdown + 0-100 5D score + optional 9s voice sampling into voice_library.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "source": {"type": "string", "description": "YouTube/Bilibili/Douyin URL or local media path"},
                "pasted_text": {"type": "string", "description": "Optional transcript text"},
                "target_look": {"type": "string", "default": "danche_tech"},
                "sample_voice": {"type": "boolean", "default": False},
                "sample_start_sec": {"type": "integer", "default": 12},
            },
        },
    },
    {
        "name": "yt2douyin_create_project",
        "description": "Create a new video project under output/video_projects/ with chosen 30fps look (danche_tech, silicon_decode, cinema_poem, tabletop, paper, ultramarine, dusk).",
        "inputSchema": {
            "type": "object",
            "required": ["title"],
            "properties": {
                "title": {"type": "string"},
                "look": {"type": "string", "default": "danche_tech"},
                "recipe_id": {"type": "string", "default": "v6_yt_4090_gap"},
                "brand_badge": {"type": "string", "default": ""},
                "scenes": {"type": "array", "items": {"type": "object"}},
            },
        },
    },
    {
        "name": "yt2douyin_render_project",
        "description": "Render 9:16 video.mp4, cover.png, storyboard_sheet.png, subtitles.srt, and publish_bundle.md for an existing project ID.",
        "inputSchema": {
            "type": "object",
            "required": ["project_id"],
            "properties": {
                "project_id": {"type": "string"},
                "render_only": {"type": "boolean", "default": False, "description": "Reuse existing voiceover.wav & timings.json"},
            },
        },
    },
    {
        "name": "yt2douyin_account_review",
        "description": "Pull official douyin-open-cli video list & favorites, diagnose works, build trend series & health alerts, and persist archive.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "account_id": {"type": "string", "default": "default"},
                "note": {"type": "string", "default": ""},
            },
        },
    },
]


def _call_tool(name: str, args: dict[str, Any]) -> dict[str, Any]:
    if name == "yt2douyin_status":
        acc = str(args.get("account_id") or "default")
        cli = _find_douyin_cli()
        auth: dict[str, Any] = {"installed": bool(cli), "logged_in": False, "version": "not_installed"}
        if cli:
            env = studio_addons.get_douyin_env(CONFIG_DIR, acc)
            _, ver, _ = _run_cmd([cli, "--version"], timeout=15, env=env)
            code, out, _ = _run_cmd([cli, "auth", "status"], timeout=15, env=env)
            parsed = _parse_json_tail(out)
            d = parsed.get("data") if isinstance(parsed.get("data"), dict) else {}
            auth = studio_addons.enrich_auth_countdown(
                {
                    "installed": True,
                    "version": ver.splitlines()[0] if ver else "installed",
                    "logged_in": bool(d.get("logged_in")),
                    "status": d.get("credential_status", "unknown" if code == 0 else "error"),
                    "expires_at": d.get("expires_at"),
                }
            )
        projs = studio_addons.list_projects(OUT_ROOT)
        voices = studio_addons.list_voice_profiles(OUT_ROOT)
        return {
            "ok": True,
            "account_id": acc,
            "douyin_auth": auth,
            "projects_count": len(projs),
            "voices_count": len(voices),
            "looks": [x["id"] for x in studio_addons.LOOK_OPTIONS],
        }

    if name == "yt2douyin_list_projects":
        return {"ok": True, "projects": studio_addons.list_projects(OUT_ROOT)}

    if name == "yt2douyin_list_voices":
        return {
            "ok": True,
            "presets": studio_addons.VOICE_PRESETS,
            "voice_library": studio_addons.list_voice_profiles(OUT_ROOT),
        }

    if name == "yt2douyin_check_gap":
        topic = str(args.get("topic") or "").strip()
        kws = [str(k) for k in (args.get("keywords") or []) if str(k).strip()]
        if not topic or not kws:
            return {"ok": False, "error": "topic and keywords are required"}
        out_dir = Path(str(args.get("out_dir") or (OUT_ROOT / "gap_checks")))
        out_dir.mkdir(parents=True, exist_ok=True)
        cmd = [_py_exe(), str(REPO_ROOT / "scripts" / "check_gap.py"), "--topic", topic, "--keywords", *kws, "--web-hits", str(int(args.get("web_hits") or 0)), "--out-dir", str(out_dir)]
        dterms = [str(t) for t in (args.get("depth_terms") or []) if str(t).strip()]
        if dterms:
            cmd += ["--depth-terms", *dterms]
        code, out, err = _run_cmd(cmd, timeout=60)
        return {"ok": code == 0, "result": _parse_json_tail(out) or out, "error": err if code != 0 else None}

    if name == "yt2douyin_transcribe_and_breakdown":
        import voice_cloner  # type: ignore

        src = str(args.get("source") or "").strip()
        pasted = str(args.get("pasted_text") or "").strip()
        look = str(args.get("target_look") or "danche_tech")
        sample_voice = bool(args.get("sample_voice", False))
        start_sec = int(args.get("sample_start_sec") or 12)

        def _offline_asr(u: str) -> dict[str, Any]:
            sv_out = (OUT_ROOT / "active_voice" / "ref_voice.wav") if sample_voice else None
            res = voice_cloner.transcribe_media_offline(u, max_duration_sec=75, sample_voice_out=sv_out, sample_start_sec=start_sec)
            if sample_voice and res.get("voice_sampled"):
                vm = res["voice_sampled"]
                slug = re.sub(r"[^a-zA-Z0-9_-]", "_", str(vm.get("uploader") or "competitor"))[:20] or "competitor"
                studio_addons.save_current_voice_to_library(OUT_ROOT / "active_voice", slug, label=str(vm.get("uploader") or slug))
                # Mirror into shared voice_library
                dest = OUT_ROOT / "voice_library" / slug
                dest.mkdir(parents=True, exist_ok=True)
                for fn in ("ref_voice.wav", "ref_voice_frame.jpg", "ref_voice.json"):
                    f = OUT_ROOT / "active_voice" / fn
                    if f.is_file():
                        shutil.copyfile(f, dest / fn)
            return res

        return studio_addons.breakdown_source(src, pasted, offline_asr_fn=_offline_asr, target_look=look)

    if name == "yt2douyin_create_project":
        return studio_addons.create_project(
            OUT_ROOT,
            title=str(args.get("title") or ""),
            recipe_id=str(args.get("recipe_id") or "v6_yt_4090_gap"),
            custom_scenes=args.get("scenes"),
            look=str(args.get("look") or "danche_tech"),
            brand_badge=str(args.get("brand_badge") or ""),
        )

    if name == "yt2douyin_render_project":
        pid = re.sub(r"[^a-zA-Z0-9_-]", "", str(args.get("project_id") or ""))
        pdir = OUT_ROOT / "video_projects" / pid
        pspec = pdir / "spec.json"
        if not pspec.is_file():
            return {"ok": False, "error": f"Project not found: {pid}"}
        cmd = [_py_exe(), str(REPO_ROOT / "scripts" / "render_short.py"), "--spec", str(pspec), "--out-dir", str(pdir)]
        if bool(args.get("render_only", False)):
            cmd.append("--render-only")
        else:
            studio_addons.sync_active_voice_to_project(OUT_ROOT, pdir)
        code, out, err = _run_cmd(cmd, timeout=360)
        if code != 0:
            return {"ok": False, "error": err or out}
        g_code, g_out, g_err = _run_cmd([_py_exe(), str(REPO_ROOT / "scripts" / "publish_guard.py"), "--spec", str(pspec), "--media-dir", str(pdir)], timeout=60)
        studio_addons.update_project_meta(OUT_ROOT, pid, status="ready")
        return {
            "ok": True,
            "render": _parse_json_tail(out),
            "guard": _parse_json_tail(g_out) if g_code == 0 else {"error": g_err},
        }

    if name == "yt2douyin_account_review":
        acc = str(args.get("account_id") or "default")
        note = str(args.get("note") or "")
        cli = _find_douyin_cli()
        if not cli:
            return {"ok": False, "error": "douyin-open-cli not installed"}
        env = studio_addons.get_douyin_env(CONFIG_DIR, acc)
        c1, o1, e1 = _run_cmd([cli, "video", "list", "--count", "30"], timeout=25, env=env)
        p1 = _parse_json_tail(o1)
        if c1 != 0 or not p1.get("ok"):
            return {"ok": False, "error": (p1.get("error") or {}).get("message") or e1 or "Not logged in"}
        vids = studio_addons.extract_douyin_items(p1)
        c2, o2, _ = _run_cmd([cli, "user", "favorites", "--count", "20"], timeout=25, env=env)
        p2 = _parse_json_tail(o2)
        favs = studio_addons.extract_douyin_items(p2) if (c2 == 0 and p2.get("ok")) else []
        t_cache = studio_addons.load_transcript_cache(OUT_ROOT)
        rec = studio_addons.build_and_save_account_analysis(vids, favs, t_cache, OUT_ROOT, acc_id=acc, acc_label=acc, note=note)
        return {"ok": True, "record_id": rec["id"], "total_works": rec["total_works"], "total_digg": rec["total_digg"], "health_alerts": rec.get("health_alerts", []), "trend_points": len(rec.get("trend_series", []))}

    return {"ok": False, "error": f"Unknown tool: {name}"}


def handle_rpc(msg: dict[str, Any]) -> dict[str, Any] | None:
    mid = msg.get("id")
    method = msg.get("method", "")
    params = msg.get("params") or {}

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": mid,
            "result": {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": SERVER_INFO,
            },
        }
    if method in ("notifications/initialized", "initialized"):
        return None
    if method == "ping":
        return {"jsonrpc": "2.0", "id": mid, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": mid, "result": {"tools": TOOLS}}
    if method == "tools/call":
        tname = str(params.get("name") or "")
        targs = params.get("arguments") if isinstance(params.get("arguments"), dict) else {}
        try:
            payload = _call_tool(tname, targs)
            is_err = not bool(payload.get("ok", True))
        except Exception as exc:  # noqa: BLE001
            payload = {"ok": False, "error": str(exc)}
            is_err = True
        return {
            "jsonrpc": "2.0",
            "id": mid,
            "result": {
                "content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False, indent=2)}],
                "isError": is_err,
            },
        }
    if mid is None:
        return None
    return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"Method not found: {method}"}}


def _read_message(stream: Any) -> tuple[dict[str, Any] | None, bool]:
    """Read either LSP-style Content-Length framed JSON or newline-delimited JSON-RPC."""
    first = stream.readline()
    if not first:
        return None, False
    text = first.decode("utf-8", errors="replace").strip()
    if not text:
        return {}, False
    if text.lower().startswith("content-length:"):
        length = int(text.split(":", 1)[1].strip())
        while True:
            hdr = stream.readline()
            if not hdr or hdr in (b"\r\n", b"\n"):
                break
        body = stream.read(length).decode("utf-8", errors="replace")
        return json.loads(body), True
    return json.loads(text), False


def _write_message(stream: Any, payload: dict[str, Any], framed: bool) -> None:
    raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    if framed:
        stream.write(f"Content-Length: {len(raw)}\r\n\r\n".encode("ascii") + raw)
    else:
        stream.write(raw + b"\n")
    stream.flush()


def run_self_test() -> None:
    r_init = handle_rpc({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    r_list = handle_rpc({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
    r_stat = handle_rpc({"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "yt2douyin_status", "arguments": {}}})
    r_proj = handle_rpc({"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "yt2douyin_list_projects", "arguments": {}}})
    r_bd = handle_rpc(
        {
            "jsonrpc": "2.0",
            "id": 5,
            "method": "tools/call",
            "params": {
                "name": "yt2douyin_transcribe_and_breakdown",
                "arguments": {
                    "pasted_text": "别再听人瞎劝换5090了。我外接老3080 20G跑千问4 35B，吐字220，反杀一万六的4090两倍多。完整命令放评论区。",
                    "target_look": "danche_tech",
                },
            },
        }
    )
    tools = (r_list or {}).get("result", {}).get("tools", [])
    stat_obj = json.loads((r_stat or {})["result"]["content"][0]["text"])
    proj_obj = json.loads((r_proj or {})["result"]["content"][0]["text"])
    bd_obj = json.loads((r_bd or {})["result"]["content"][0]["text"])
    print(
        json.dumps(
            {
                "ok": True,
                "server": (r_init or {}).get("result", {}).get("serverInfo"),
                "tools_count": len(tools),
                "tool_names": [t["name"] for t in tools],
                "status_ok": stat_obj.get("ok"),
                "projects_count": len(proj_obj.get("projects", [])),
                "breakdown_score": bd_obj.get("opportunity_score"),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="yt2douyin-skill stdlib MCP Server (stdio)")
    parser.add_argument("--self-test", action="store_true", help="Run deterministic MCP RPC self-test and exit")
    args = parser.parse_args()
    if args.self_test:
        run_self_test()
        return

    stdin = sys.stdin.buffer
    stdout = sys.stdout.buffer
    while True:
        try:
            msg, framed = _read_message(stdin)
        except Exception:
            break
        if msg is None:
            break
        if not msg:
            continue
        resp = handle_rpc(msg)
        if resp is not None:
            _write_message(stdout, resp, framed)


if __name__ == "__main__":
    main()
