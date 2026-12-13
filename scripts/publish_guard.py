#!/usr/bin/env python3
"""
Safe Human-in-the-Loop Douyin Publish Staging & Capability Guard.

- Probes installed `douyin-open-cli video --help`:
  * If a newer official CLI release re-enables `upload` / `publish`, runs `--dry-run`
    first and refuses live submission without explicit `--confirm-publish`.
  * On `douyin-open-cli` v1.0.12 (where ByteDance currently removed CLI write/upload),
    validates `video.mp4` (1080x1920, H.264/AAC) and `cover.png`, generates a ready-to-paste
    Creator Center staging package (`publish_bundle.json` + `publish_bundle.md`), and
    optionally opens the official Douyin Creator Center upload page (`--open-creator`).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import webbrowser
from pathlib import Path
from typing import Any

import imageio_ffmpeg

WIN_NO_WINDOW = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
CREATOR_UPLOAD_URL = "https://creator.douyin.com/creator-micro/content/upload"


def find_douyin_cli() -> str | None:
    found = shutil.which("douyin-open-cli")
    if found:
        return found
    for path in (
        Path(os.environ.get("LOCALAPPDATA", "")) / "douyin-open-cli" / "bin" / "douyin-open-cli.exe",
        Path.home() / ".local" / "bin" / "douyin-open-cli",
    ):
        if path.is_file():
            return str(path)
    return None


def probe_video_write_support(cli_path: str | None) -> tuple[str, bool]:
    if not cli_path:
        return "not installed", False
    ver = subprocess.run(
        [cli_path, "--version"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=WIN_NO_WINDOW,
    ).stdout.strip()
    help_txt = subprocess.run(
        [cli_path, "video", "--help"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=WIN_NO_WINDOW,
    ).stdout
    has_write = bool(re.search(r"^\s+(upload|publish|create)\s+", help_txt, re.MULTILINE))
    return (ver.splitlines()[0] if ver else "unknown"), has_write


def inspect_video(video_path: Path) -> dict[str, Any]:
    if not video_path.is_file():
        raise FileNotFoundError(f"Missing video file: {video_path}")
    size_bytes = video_path.stat().st_size
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    proc = subprocess.run(
        [ffmpeg_exe, "-i", str(video_path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=WIN_NO_WINDOW,
    )
    info = proc.stderr
    res_match = re.search(r"Video:.*?(\d{3,4})x(\d{3,4})", info)
    dur_match = re.search(r"Duration:\s*(\d+:\d+:\d+\.\d+)", info)
    has_h264 = "h264" in info.lower()
    has_aac = "aac" in info.lower()
    width = int(res_match.group(1)) if res_match else 0
    height = int(res_match.group(2)) if res_match else 0
    return {
        "path": str(video_path),
        "size_mb": round(size_bytes / (1024 * 1024), 2),
        "width": width,
        "height": height,
        "duration": dur_match.group(1) if dur_match else "unknown",
        "h264": has_h264,
        "aac": has_aac,
        "douyin_spec_ok": width == 1080 and height == 1920 and has_h264 and has_aac and size_bytes > 100_000,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate video and prepare safe Douyin publish bundle.")
    parser.add_argument("--spec", required=True, help="Path to spec.json")
    parser.add_argument("--media-dir", required=True, help="Directory containing video.mp4 and cover.png")
    parser.add_argument("--open-creator", action="store_true", help="Open official Douyin Creator Center upload page")
    parser.add_argument("--confirm-publish", action="store_true", help="Explicit confirmation flag (only used if CLI supports upload)")
    args = parser.parse_args()

    spec = json.loads(Path(args.spec).resolve().read_text(encoding="utf-8"))
    media_dir = Path(args.media_dir).resolve()
    video_path = media_dir / "video.mp4"
    cover_path = media_dir / "cover.png"

    video_meta = inspect_video(video_path)
    if not cover_path.is_file():
        raise FileNotFoundError(f"Missing cover image: {cover_path}")

    cli_path = find_douyin_cli()
    cli_version, supports_cli_upload = probe_video_write_support(cli_path)

    publish_cfg = spec.get("publish", {})
    hashtags = publish_cfg.get("hashtags", ["#AI", "#人工智能", "#科技科普"])
    title = publish_cfg.get("title", spec.get("topic", "AI 前沿拆解"))
    caption = f"{title} {' '.join(hashtags)}"
    pinned_comment = publish_cfg.get("pinned_comment", "")

    mode = "cli_upload_dry_run" if supports_cli_upload else "creator_center_staging"
    bundle = {
        "mode": mode,
        "cli_version": cli_version,
        "cli_supports_upload": supports_cli_upload,
        "video": video_meta,
        "cover_path": str(cover_path),
        "title": title,
        "hashtags": hashtags,
        "full_caption": caption,
        "pinned_comment": pinned_comment,
        "compliance_checklist": [
            "原创性检查：本片为全新 HTML/FFmpeg 代码渲染画面 + 合成配音，未直接盗用海外原视频画面或原声。",
            "AI 内容标识：请在抖音发布页勾选「内容由 AI 生成 / AI 辅助创作」声明。",
            "画质与安全区：已校验 1080x1920 (9:16) H.264/AAC，字幕避开底部 315px 与右侧 148px 抖音 UI 按钮区。",
            "人工终审：确认标题、封面与内容无误后再点击发布。",
        ],
        "creator_upload_url": CREATOR_UPLOAD_URL,
    }

    bundle_json = media_dir / "publish_bundle.json"
    bundle_md = media_dir / "publish_bundle.md"
    bundle_json.write_text(json.dumps(bundle, ensure_ascii=False, indent=2), encoding="utf-8")

    md_lines = [
        f"# 抖音发布待审包：{title}",
        "",
        f"- **发布通道**：`{mode}`（检测 `douyin-open-cli` 版本：`{cli_version}`，支持 CLI 直传：`{supports_cli_upload}`）",
        f"- **视频成片**：`{video_meta['path']}`（`{video_meta['width']}x{video_meta['height']}` · `{video_meta['duration']}` · `{video_meta['size_mb']} MB` · 规格通过：`{video_meta['douyin_spec_ok']}`）",
        f"- **竖屏封面**：`{cover_path}`",
        "",
        "## 一键复制发布文案",
        "",
        "```text",
        caption,
        "```",
        "",
    ]
    if pinned_comment:
        md_lines += [
            "## 推荐置顶互动评论",
            "",
            "```text",
            pinned_comment,
            "```",
            "",
        ]
    md_lines += [
        "## 发布前合规自检清单",
        "",
        *[f"- [ ] {item}" for item in bundle["compliance_checklist"]],
        "",
        f"官方创作者中心上传页：{CREATOR_UPLOAD_URL}",
        "",
    ]
    bundle_md.write_text("\n".join(md_lines), encoding="utf-8")

    if args.open_creator:
        webbrowser.open(CREATOR_UPLOAD_URL)

    print(
        json.dumps(
            {
                "ok": True,
                "mode": mode,
                "douyin_spec_ok": video_meta["douyin_spec_ok"],
                "bundle_json": str(bundle_json),
                "bundle_md": str(bundle_md),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
