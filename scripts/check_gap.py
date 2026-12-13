#!/usr/bin/env python3
"""
Douyin Info-Gap & Self-Account Deduplication Checker (douyin-open-cli v1.0.12-native).

Design:
- Dynamically probes installed `douyin-open-cli --version` and `--help` so it works
  honestly on v1.0.12 (where official CLI exposes `auth`, `video list`, `video text/parse`,
  `user favorites`, `self`) AND auto-detects `search` if ByteDance re-enables it in a
  future version.
- When authenticated:
  1. Calls `douyin-open-cli video list --count 30` to verify your own account has NOT
     already published an overlapping video on the same topic.
  2. For any candidate competitor Douyin video IDs (discovered by the AI Agent via public
     web search `site:douyin.com/video ...`), calls `douyin-open-cli video text --data @FILE`
     to retrieve ByteDance's official `high_quality_text` transcript and audit whether
     existing Douyin coverage is shallow news vs. deep architectural breakdown.
- Strips all personal identifiers (open_id, tokens, cookies) before saving reports.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

WIN_NO_WINDOW = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0


def find_douyin_cli() -> str | None:
    found = shutil.which("douyin-open-cli")
    if found:
        return found
    candidates = [
        Path(os.environ.get("LOCALAPPDATA", "")) / "douyin-open-cli" / "bin" / "douyin-open-cli.exe",
        Path.home() / ".local" / "bin" / "douyin-open-cli",
    ]
    for path in candidates:
        if path.is_file():
            return str(path)
    return None


def run_cli(cli_path: str, args: list[str], timeout: int = 30) -> tuple[int, str, str]:
    env = dict(os.environ)
    for k in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
        env.pop(k, None)
    env["NO_PROXY"] = "*"
    env["no_proxy"] = "*"
    proc = subprocess.run(
        [cli_path, *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        env=env,
        creationflags=WIN_NO_WINDOW,
    )
    return proc.returncode, proc.stdout.strip(), proc.stderr.strip()


def safe_json(text: str) -> dict[str, Any] | None:
    if not text:
        return None
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return None


def extract_video_id(raw: str) -> str | None:
    raw = raw.strip()
    if raw.isdigit():
        return raw
    m = re.search(r"/video/(\d+)", raw)
    return m.group(1) if m else None


def probe_capabilities(cli_path: str) -> dict[str, Any]:
    _, ver_out, _ = run_cli(cli_path, ["--version"])
    _, help_out, _ = run_cli(cli_path, ["--help"])
    has_search = bool(re.search(r"^\s+search\s+", help_out, re.MULTILINE))
    has_video = bool(re.search(r"^\s+video\s+", help_out, re.MULTILINE))
    has_user = bool(re.search(r"^\s+user\s+", help_out, re.MULTILINE))
    return {
        "version": ver_out.splitlines()[0] if ver_out else "unknown",
        "has_search": has_search,
        "has_video": has_video,
        "has_user": has_user,
    }


def check_auth_status(cli_path: str) -> dict[str, Any]:
    code, out, err = run_cli(cli_path, ["auth", "status"])
    parsed = safe_json(out) or {}
    data = parsed.get("data") if isinstance(parsed.get("data"), dict) else {}
    return {
        "exit_code": code,
        "logged_in": bool(data.get("logged_in")),
        "credential_status": data.get("credential_status", "unknown"),
        "expires_at": data.get("expires_at"),
        "error": err if code != 0 else None,
    }


def check_self_overlap(cli_path: str, keywords: list[str]) -> dict[str, Any]:
    """Query user's own recent 30 videos via official `video list` and check keyword overlap."""
    code, out, err = run_cli(cli_path, ["video", "list", "--count", "30"])
    parsed = safe_json(out) or {}
    if code != 0 or not parsed.get("ok", True):
        return {
            "checked": False,
            "reason": parsed.get("error", {}).get("message") or err or "video list unavailable",
            "total_scanned": 0,
            "matches": [],
        }

    d1 = parsed.get("data") if isinstance(parsed.get("data"), dict) else {}
    data = d1.get("data") if isinstance(d1.get("data"), dict) else d1
    raw_list = (
        data.get("AwemeList")
        or data.get("Items")
        or data.get("list")
        or data.get("videos")
        or data.get("item_list")
        or data.get("VideoList")
        or []
    )
    if not isinstance(raw_list, list):
        raw_list = []

    kw_lower = [k.lower() for k in keywords if k.strip()]
    matches: list[dict[str, Any]] = []
    for item in raw_list:
        if not isinstance(item, dict):
            continue
        info = item.get("ItemInfo") if isinstance(item.get("ItemInfo"), dict) else item
        base = info.get("BaseInfo") if isinstance(info.get("BaseInfo"), dict) else info
        title = str(base.get("Desc") or base.get("ItemTitle") or base.get("title") or base.get("desc") or base.get("Title") or "")
        hit_kws = [k for k in kw_lower if k in title.lower()]
        if hit_kws:
            matches.append({"title_preview": title[:60], "matched_keywords": hit_kws})

    return {
        "checked": True,
        "total_scanned": len(raw_list),
        "overlap_count": len(matches),
        "matches": matches,
    }


def audit_competitor_texts(
    cli_path: str, competitor_ids: list[str], depth_terms: list[str]
) -> list[dict[str, Any]]:
    """Fetch official high_quality_text via `douyin-open-cli video text --data @FILE`."""
    audits: list[dict[str, Any]] = []
    terms_lower = [t.lower() for t in depth_terms if t.strip()]

    for vid in competitor_ids:
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", encoding="utf-8", delete=False
        ) as tf:
            json.dump({"item_id": vid}, tf, ensure_ascii=False)
            req_path = tf.name
        try:
            code, out, err = run_cli(cli_path, ["video", "text", "--data", f"@{req_path}"])
        finally:
            try:
                os.remove(req_path)
            except OSError:
                pass

        parsed = safe_json(out) or {}
        d1 = parsed.get("data") if isinstance(parsed.get("data"), dict) else {}
        data = d1.get("data") if isinstance(d1.get("data"), dict) else d1
        text = str(data.get("high_quality_text") or d1.get("high_quality_text") or "")
        covered_terms = [t for t in terms_lower if t in text.lower()]
        audits.append(
            {
                "video_id": vid,
                "ok": code == 0 and bool(text),
                "char_count": len(text),
                "covered_depth_terms": covered_terms,
                "is_shallow": len(text) < 250 or len(covered_terms) < max(1, len(terms_lower) // 2),
                "note": None if text else (err or "no high_quality_text returned"),
            }
        )
    return audits


def classify_verdict(web_hits: int, audits: list[dict[str, Any]]) -> tuple[str, str]:
    if web_hits == 0 and not audits:
        return (
            "VACUUM",
            "抖音公开检索未命中该主题深度视频，属于纯空白首发窗口，强烈建议立刻抢发！",
        )
    if audits and all(a.get("is_shallow") for a in audits):
        return (
            "SHALLOW_NEWS",
            "抖音虽有少量相关快讯，但现有口播稿缺少核心架构/实测细节，适合用硬核可视化拆解降维打击！",
        )
    if web_hits <= 3:
        return (
            "SHALLOW_NEWS",
            "抖音仅有极少量早期搬运或简讯，仍处明显信息差红利期，建议主打「原理可视化 + 一键上手」切入。",
        )
    return (
        "SATURATED",
        "抖音已有较多深度覆盖，建议换更细分角度（如实测避坑、硬件对照或本地实战）再切入。",
    )


def render_markdown(report: dict[str, Any]) -> str:
    cli = report["cli"]
    auth = report["auth"]
    self_ov = report["self_account_dedup"]
    lines = [
        f"# 抖音信息差查重报告：{report['topic']}",
        "",
        f"- **生成时间 (UTC)**：`{report['generated_at']}`",
        f"- **综合判定**：**`{report['verdict']}`** — {report['verdict_reason']}",
        f"- **检索关键词**：{', '.join(f'`{k}`' for k in report['keywords'])}",
        f"- **抖音公开索引命中数**：`{report['web_hits']}`",
        "",
        "## 1. 官方 `douyin-open-cli` 能力探针",
        "",
        f"- **检测版本**：`{cli.get('version', 'not installed')}`",
        f"- **支持 `video list / video text`**：`{cli.get('has_video', False)}`",
        f"- **支持 CLI 原生 `search`**：`{cli.get('has_search', False)}` *(v1.0.12 官方已收窄公开搜索接口，本工具自动采用「公开索引 + 官方 `video list` 自查重 + 官方 `video text` 竞品文稿深度审计」混合方案)*",
        f"- **当前账号授权状态**：`logged_in={auth.get('logged_in', False)}` (`{auth.get('credential_status', 'unknown')}`)",
        "",
        "## 2. 本人账号防自重检查（`douyin-open-cli video list`）",
        "",
    ]
    if self_ov.get("checked"):
        lines.append(
            f"- 已扫描本人最近 **`{self_ov['total_scanned']}`** 条已发布作品，关键词重叠数：**`{self_ov['overlap_count']}`**。"
        )
        for m in self_ov.get("matches", []):
            lines.append(f"  - 重叠作品：`{m['title_preview']}`（命中：{', '.join(m['matched_keywords'])}）")
    else:
        lines.append(f"- 未执行账号扫描：{self_ov.get('reason', '未登录')}。")

    if report.get("competitor_audits"):
        lines += ["", "## 3. 竞品官方逐字稿深度审计（`douyin-open-cli video text`）", ""]
        for a in report["competitor_audits"]:
            lines.append(
                f"- 作品 `{a['video_id']}`：字数 `{a['char_count']}`，命中硬核词 `{len(a['covered_depth_terms'])}` 个，判定浅层：`{a['is_shallow']}`"
            )

    if report.get("notes"):
        lines += ["", "## 4. 选题调研备注", "", report["notes"]]

    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Check Douyin info-gap & self-account overlap.")
    parser.add_argument("--topic", required=True, help="Topic name (e.g. Qwen4-35B-A3B)")
    parser.add_argument("--keywords", nargs="+", required=True, help="Bilingual query keywords")
    parser.add_argument("--depth-terms", nargs="*", default=[], help="Technical depth keywords to audit")
    parser.add_argument("--competitor-ids", nargs="*", default=[], help="Optional Douyin video URLs or IDs")
    parser.add_argument("--web-hits", type=int, default=0, help="Count of matching Douyin videos found via web index")
    parser.add_argument("--notes", default="", help="Optional YouTube source / gap notes")
    parser.add_argument("--out-dir", required=True, help="Directory to save gap_report.json and gap_report.md")
    args = parser.parse_args()

    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    cli_path = find_douyin_cli()
    if not cli_path:
        cli_info = {"installed": False, "version": "not installed", "has_search": False, "has_video": False}
        auth_info = {"logged_in": False, "credential_status": "cli_missing"}
        self_ov = {"checked": False, "reason": "douyin-open-cli 未安装", "total_scanned": 0, "matches": []}
        audits: list[dict[str, Any]] = []
    else:
        cli_info = {"installed": True, **probe_capabilities(cli_path)}
        auth_info = check_auth_status(cli_path)
        if auth_info.get("logged_in"):
            self_ov = check_self_overlap(cli_path, args.keywords)
            vid_ids = [v for raw in args.competitor_ids if (v := extract_video_id(raw))]
            audits = audit_competitor_texts(cli_path, vid_ids, args.depth_terms) if vid_ids else []
        else:
            self_ov = {
                "checked": False,
                "reason": f"未完成扫码登录 ({auth_info.get('credential_status')})",
                "total_scanned": 0,
                "matches": [],
            }
            audits = []

    verdict, verdict_reason = classify_verdict(args.web_hits, audits)

    # Privacy-clean report (strictly NO open_id, token, or cookies)
    report: dict[str, Any] = {
        "topic": args.topic,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "keywords": args.keywords,
        "web_hits": args.web_hits,
        "verdict": verdict,
        "verdict_reason": verdict_reason,
        "cli": cli_info,
        "auth": {
            "logged_in": auth_info.get("logged_in", False),
            "credential_status": auth_info.get("credential_status", "unknown"),
        },
        "self_account_dedup": self_ov,
        "competitor_audits": audits,
        "notes": args.notes,
    }

    json_path = out_dir / "gap_report.json"
    md_path = out_dir / "gap_report.md"
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    md_path.write_text(render_markdown(report), encoding="utf-8")

    print(json.dumps({"ok": True, "verdict": verdict, "json": str(json_path), "md": str(md_path)}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
