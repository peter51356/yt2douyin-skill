#!/usr/bin/env python3
"""
Multi-Platform Real-Voice Sampler, Offline ASR Transcriber & Zero-Shot Full-Prosody Voice Cloner
for yt2douyin-skill.

Workflow:
1. `sample`: Uses `yt-dlp` (domestic direct IP for Bilibili/Douyin; dynamic proxy for YouTube)
   + bundled `imageio-ffmpeg` to fetch an 8-9s clean dry speech slice from a real on-camera
   creator, captures a visual verification frame (`ref_voice_frame.jpg`), applies transparent
   studio conditioning, and auto-transcribes `ref_text` into `ref_voice.json`.
2. `transcribe`: Offline / zero-key ASR transcription for YouTube, Bilibili, Douyin share links,
   or local `.mp4/.wav/.mp3` files (bypasses official `douyin-open-cli v1.0.12` `28001007` limit
   on non-owned videos), outputting full `transcript`, SubRip `srt_text`, and optional 9s voice
   profile extraction in a single pass.
3. `clone`: Synthesizes target Chinese/bilingual text preserving the speaker's natural rhythm
   and breathing using live open-source zero-shot Gradio backends:
   - Primary (`voxcpm`): `openbmb/VoxCPM-Demo` (VoxCPM2, zero ZeroGPU quota limit, ~4s/scene)
   - Fallback 1 (`qwen3_t4`): `Wordercom/Qwen3-TTS` (Dedicated T4 GPU, Qwen3-TTS 1.7B in-context)
   - Fallback 2 (`qwen3`): `Qwen/Qwen3-TTS` (1.7B)
   - Fallback 3 (`indextts`): `IndexTeam/IndexTTS`
   - Fallback 4 (`e2f5`): `mrfakename/E2-F5-TTS`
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
import time
import urllib.error
import urllib.request
import wave
from pathlib import Path
from typing import Any

import imageio_ffmpeg

WIN_NO_WINDOW = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
_DOMESTIC_DOMAINS = ("douyin.com", "iesdouyin.com", "bilibili.com", "b23.tv", "bilivideo.com")


def detect_system_proxy() -> str | None:
    for env_key in ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy"):
        val = os.environ.get(env_key)
        if val:
            return val.strip()
    proxies = urllib.request.getproxies()
    return proxies.get("https") or proxies.get("http")


def ensure_proxy_env() -> str | None:
    proxy = detect_system_proxy()
    if proxy:
        os.environ.setdefault("HTTPS_PROXY", proxy)
        os.environ.setdefault("HTTP_PROXY", proxy)
    return proxy


def _is_domestic_url(url: str) -> bool:
    low = (url or "").lower()
    return any(dom in low for dom in _DOMESTIC_DOMAINS)


def _extract_media_target(raw_source: str) -> str:
    """Extract clean URL from Douyin/Bilibili share text or preserve local path / ytsearch."""
    s = (raw_source or "").strip()
    if not s:
        return ""
    if Path(s).is_file():
        return str(Path(s).resolve())
    m = re.search(r"https?://[^\s，。！？\"'<>]+", s)
    if m:
        return m.group(0).rstrip(".,;!?）)】]")
    return s


def _build_dl_env(domestic: bool) -> tuple[dict[str, str], str | None]:
    """Return subprocess env and yt-dlp proxy arg (direct domestic IP vs system proxy)."""
    env = dict(os.environ)
    if domestic:
        for k in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
            env.pop(k, None)
        env["NO_PROXY"] = "*"
        env["no_proxy"] = "*"
        return env, ""
    proxy = ensure_proxy_env()
    if proxy:
        env["HTTPS_PROXY"] = proxy
        env["HTTP_PROXY"] = proxy
    return env, proxy


def _wav_duration(path: Path) -> float:
    with wave.open(str(path), "rb") as wf:
        return wf.getnframes() / float(wf.getframerate() or 24000)


def _format_ts(sec: int) -> str:
    m, s = divmod(max(0, int(sec)), 60)
    h, m = divmod(m, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


def _format_srt_ts(sec: float) -> str:
    ms_total = max(0, int(round(sec * 1000)))
    h, rem = divmod(ms_total, 3_600_000)
    m, rem = divmod(rem, 60_000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _unwrap_gradio_text(res: Any) -> str:
    if isinstance(res, dict):
        val = res.get("value")
        return str(val).strip() if val is not None else ""
    if isinstance(res, (list, tuple)) and res:
        return _unwrap_gradio_text(res[0])
    return str(res or "").strip()


def _transcribe_ref_voxcpm(ref_wav: Path, hf_token: str | None = None) -> str:
    ensure_proxy_env()
    try:
        from gradio_client import Client, handle_file  # type: ignore

        client = Client("openbmb/VoxCPM-Demo", token=hf_token, verbose=False, httpx_kwargs={"timeout": 45.0})
        res = client.predict(checked=True, audio_path=handle_file(str(ref_wav)), api_name="/_run_asr_if_needed")
        return _unwrap_gradio_text(res)
    except Exception:
        return ""


def _try_douyin_mobile_play_url(share_url: str) -> tuple[str | None, str]:
    """Best-effort compliant public share-page HTML resolver (domestic direct IP, no cookies)."""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
            "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
        )
    }
    try:
        req = urllib.request.Request(share_url, headers=headers)
        with opener.open(req, timeout=14) as resp:
            final_url = resp.geturl()
            html = resp.read().decode("utf-8", errors="replace")
    except Exception:
        return None, ""

    title = ""
    m_t = re.search(r'"desc"\s*:\s*"([^"]{2,120})"', html)
    if m_t:
        title = m_t.group(1).encode("utf-8", errors="ignore").decode("unicode_escape", errors="ignore").strip()

    for pat in (
        r'"play_addr"\s*:\s*\{[^}]*"url_list"\s*:\s*\[\s*"([^"]+)"',
        r'"playAddr"\s*:\s*\[\s*\{\s*"src"\s*:\s*"([^"]+)"',
        r'(https?:\\u002F\\u002F[^"\']+playwm[^"\']*)',
    ):
        m = re.search(pat, html)
        if m:
            raw_u = m.group(1).replace("\\u002F", "/").replace("\\/", "/").replace("playwm", "play")
            if raw_u.startswith("//"):
                raw_u = "https:" + raw_u
            if raw_u.startswith("http"):
                return raw_u, title
    # If redirected to douyin.com/video/<id>, return final_url for caller hint
    return None, title or final_url


def _save_as_target_audio(src: Path, out_audio: Path) -> None:
    """Ensure `.wav` outputs are always valid 24 kHz mono RIFF WAV regardless of Space format."""
    if out_audio.suffix.lower() == ".wav":
        ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
        subprocess.run(
            [
                ffmpeg_exe,
                "-y",
                "-v",
                "error",
                "-i",
                str(src),
                "-ac",
                "1",
                "-ar",
                "24000",
                str(out_audio),
            ],
            capture_output=True,
            check=True,
            creationflags=WIN_NO_WINDOW,
        )
    else:
        shutil.copyfile(src, out_audio)


def _condition_voice_slice(
    ffmpeg_exe: str, raw_media: Path, out_wav: Path, start_sec: float = 0.0, duration_sec: float = 9.0
) -> float:
    cmd = [ffmpeg_exe, "-y", "-v", "error"]
    if start_sec > 0:
        cmd += ["-ss", f"{start_sec:.2f}"]
    cmd += [
        "-i",
        str(raw_media),
        "-af",
        "highpass=f=65,dynaudnorm=f=250:g=7:p=0.92,silenceremove=start_periods=1:start_threshold=-45dB",
        "-ac",
        "1",
        "-ar",
        "24000",
        "-t",
        f"{duration_sec + 1.0:.2f}",
        str(out_wav),
    ]
    subprocess.run(cmd, capture_output=True, check=True, creationflags=WIN_NO_WINDOW)
    return _wav_duration(out_wav)


def _extract_video_frame(ffmpeg_exe: str, raw_media: Path, frame_jpg: Path, at_sec: float = 2.0) -> bool:
    try:
        fproc = subprocess.run(
            [
                ffmpeg_exe,
                "-y",
                "-v",
                "error",
                "-ss",
                f"{max(0.0, at_sec):.2f}",
                "-i",
                str(raw_media),
                "-frames:v",
                "1",
                "-q:v",
                "3",
                str(frame_jpg),
            ],
            capture_output=True,
            creationflags=WIN_NO_WINDOW,
        )
        return fproc.returncode == 0 and frame_jpg.is_file() and frame_jpg.stat().st_size > 2000
    except Exception:
        return False


def sample_youtube_voice(
    source: str,
    out_wav: Path,
    start_sec: int = 90,
    duration_sec: int = 9,
) -> dict[str, Any]:
    """Download a clean 8-9s studio speech snippet + frame from YouTube, Bilibili, Douyin, or local file."""
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    target = _extract_media_target(source)
    if not target:
        raise ValueError("Video URL, local path, or search query is required.")

    out_wav = out_wav.resolve()
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    frame_jpg = out_wav.with_name("ref_voice_frame.jpg")
    py_exe = sys.executable.replace("pythonw.exe", "python.exe")
    if not Path(py_exe).is_file():
        py_exe = sys.executable

    # Fast path: local media file
    if Path(target).is_file():
        local_p = Path(target)
        has_frame = _extract_video_frame(ffmpeg_exe, local_p, frame_jpg, at_sec=max(1.0, float(start_sec)))
        with tempfile.TemporaryDirectory(prefix="local_voice_") as tmpdir:
            clean_tmp = Path(tmpdir) / "clean.wav"
            dur = _condition_voice_slice(ffmpeg_exe, local_p, clean_tmp, start_sec=float(start_sec), duration_sec=float(duration_sec))
            if dur < 2.0 and start_sec > 0:
                dur = _condition_voice_slice(ffmpeg_exe, local_p, clean_tmp, start_sec=0.0, duration_sec=float(duration_sec))
            shutil.copyfile(clean_tmp, out_wav)
        hf_token = os.environ.get("HF_TOKEN") or os.environ.get("HUGGINGFACE_HUB_TOKEN") or None
        ref_text = _transcribe_ref_voxcpm(out_wav, hf_token=hf_token)
        meta = {
            "ok": True,
            "source": str(local_p),
            "uploader": local_p.stem,
            "title": local_p.name,
            "webpage_url": "",
            "start_sec": start_sec,
            "duration_sec": round(dur, 2),
            "ref_wav": str(out_wav),
            "has_frame": has_frame,
            "ref_text": ref_text,
            "size_kb": round(out_wav.stat().st_size / 1024, 1),
        }
        out_wav.with_suffix(".json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        return meta

    if not target.startswith("http://") and not target.startswith("https://") and not target.startswith("ytsearch"):
        target = f"ytsearch1:{target}"

    domestic = _is_domestic_url(target)
    dl_env, dl_proxy = _build_dl_env(domestic)

    # Fetch creator/title metadata quickly
    uploader, title, webpage_url = "", "", target
    meta_cmd = [
        py_exe,
        "-m",
        "yt_dlp",
        "--no-playlist",
        "--no-warnings",
        "--print",
        "%(uploader)s\t%(title)s\t%(webpage_url)s",
        "--no-download",
    ]
    if dl_proxy is not None:
        meta_cmd += ["--proxy", dl_proxy]
    meta_cmd.append(target)
    try:
        mproc = subprocess.run(
            meta_cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=35,
            env=dl_env,
            creationflags=WIN_NO_WINDOW,
        )
        if mproc.returncode == 0 and mproc.stdout.strip():
            parts = mproc.stdout.strip().splitlines()[0].split("\t")
            if len(parts) >= 1:
                uploader = parts[0].strip()
            if len(parts) >= 2:
                title = parts[1].strip()
            if len(parts) >= 3 and parts[2].startswith("http"):
                webpage_url = parts[2].strip()
    except Exception:
        pass

    last_err = ""
    attempts = (start_sec, max(0, start_sec - 20)) if start_sec > 20 else (start_sec, start_sec + 15)
    for attempt_start in attempts:
        with tempfile.TemporaryDirectory(prefix="yt_voice_") as tmpdir:
            tmp_mp4 = Path(tmpdir) / "raw.mp4"
            section = f"*{_format_ts(attempt_start)}-{_format_ts(attempt_start + duration_sec)}"
            dl_target = webpage_url if webpage_url.startswith("http") else target

            cmd_av = [
                py_exe,
                "-m",
                "yt_dlp",
                "--no-playlist",
                "--no-warnings",
                "--ffmpeg-location",
                ffmpeg_exe,
                "-f",
                "bv*[height<=480]+ba/b/best",
                "--merge-output-format",
                "mp4",
                "--download-sections",
                section,
                "-o",
                str(tmp_mp4),
            ]
            if dl_proxy is not None:
                cmd_av += ["--proxy", dl_proxy]
            cmd_av.append(dl_target)

            proc = subprocess.run(
                cmd_av,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=110,
                env=dl_env,
                creationflags=WIN_NO_WINDOW,
            )

            raw_media: Path | None = None
            has_video = False
            slice_offset = 0.0
            if proc.returncode == 0 and tmp_mp4.is_file() and tmp_mp4.stat().st_size > 10000:
                raw_media = tmp_mp4
                has_video = True
            else:
                # Fallback: audio-only (or full low-res for domestic platforms where --download-sections stalls)
                tmp_tmpl = str(Path(tmpdir) / "raw_aud.%(ext)s")
                cmd_aud = [
                    py_exe,
                    "-m",
                    "yt_dlp",
                    "--no-playlist",
                    "--no-warnings",
                    "--ffmpeg-location",
                    ffmpeg_exe,
                    "-f",
                    "bestaudio/best",
                    "-o",
                    tmp_tmpl,
                ]
                if not domestic:
                    cmd_aud += ["--download-sections", section, "--force-keyframes-at-cuts"]
                else:
                    slice_offset = float(attempt_start)
                if dl_proxy is not None:
                    cmd_aud += ["--proxy", dl_proxy]
                cmd_aud.append(dl_target)
                proc2 = subprocess.run(
                    cmd_aud,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=95,
                    env=dl_env,
                    creationflags=WIN_NO_WINDOW,
                )
                aud_files = list(Path(tmpdir).glob("raw_aud*.*"))
                if proc2.returncode == 0 and aud_files:
                    raw_media = aud_files[0]
                else:
                    last_err = (proc.stderr or proc2.stderr or proc.stdout)[-500:]
                    continue

            has_frame = False
            if has_video and raw_media is not None:
                has_frame = _extract_video_frame(ffmpeg_exe, raw_media, frame_jpg, at_sec=2.0)

            clean_tmp = Path(tmpdir) / "clean.wav"
            dur = _condition_voice_slice(
                ffmpeg_exe,
                raw_media,
                clean_tmp,
                start_sec=slice_offset,
                duration_sec=float(duration_sec),
            )
            if dur < 2.5 and slice_offset > 0:
                dur = _condition_voice_slice(ffmpeg_exe, raw_media, clean_tmp, start_sec=0.0, duration_sec=float(duration_sec))
            if dur >= 2.5:
                shutil.copyfile(clean_tmp, out_wav)
                hf_token = os.environ.get("HF_TOKEN") or os.environ.get("HUGGINGFACE_HUB_TOKEN") or None
                ref_text = _transcribe_ref_voxcpm(out_wav, hf_token=hf_token)
                meta = {
                    "ok": True,
                    "source": target,
                    "uploader": uploader,
                    "title": title,
                    "webpage_url": webpage_url,
                    "start_sec": attempt_start,
                    "duration_sec": round(dur, 2),
                    "ref_wav": str(out_wav),
                    "has_frame": has_frame,
                    "ref_text": ref_text,
                    "size_kb": round(out_wav.stat().st_size / 1024, 1),
                }
                meta_path = out_wav.with_suffix(".json")
                meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
                return meta
            last_err = f"Sampled clip too short ({dur:.2f}s) at start={attempt_start}s"

    raise RuntimeError(f"Failed to sample reference audio: {last_err}")


def transcribe_media_offline(
    source: str,
    max_duration_sec: int = 75,
    sample_voice_out: Path | None = None,
    sample_start_sec: int = 8,
    sample_dur_sec: int = 9,
) -> dict[str, Any]:
    """
    Download audio from YouTube / Bilibili / Douyin / local file and run free ASR transcription
    in <=22s chunks to return full transcript, SubRip `.srt`, and optional 9s voice reference.
    """
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    target = _extract_media_target(source)
    if not target:
        return {"ok": False, "error": "请输入 YouTube / B站 / 抖音链接或本地音视频文件路径"}

    py_exe = sys.executable.replace("pythonw.exe", "python.exe")
    if not Path(py_exe).is_file():
        py_exe = sys.executable

    platform = "local"
    if target.startswith("http://") or target.startswith("https://"):
        low = target.lower()
        if "bilibili.com" in low or "b23.tv" in low:
            platform = "bilibili"
        elif "douyin.com" in low or "iesdouyin.com" in low:
            platform = "douyin"
        elif "youtube.com" in low or "youtu.be" in low:
            platform = "youtube"
        else:
            platform = "web"

    domestic = _is_domestic_url(target)
    dl_env, dl_proxy = _build_dl_env(domestic)
    title, uploader = "", ""

    with tempfile.TemporaryDirectory(prefix="asr_media_") as tmpdir:
        tmp_dir = Path(tmpdir)
        media_file: Path | None = None
        has_video = False

        if Path(target).is_file():
            media_file = Path(target).resolve()
            title = media_file.stem
            uploader = "local"
            has_video = media_file.suffix.lower() in (".mp4", ".mov", ".mkv", ".webm")
        else:
            # 1) Metadata probe
            meta_cmd = [
                py_exe,
                "-m",
                "yt_dlp",
                "--no-playlist",
                "--no-warnings",
                "--print",
                "%(uploader)s\t%(title)s",
                "--no-download",
            ]
            if dl_proxy is not None:
                meta_cmd += ["--proxy", dl_proxy]
            meta_cmd.append(target)
            try:
                mp = subprocess.run(
                    meta_cmd,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=25,
                    env=dl_env,
                    creationflags=WIN_NO_WINDOW,
                )
                if mp.returncode == 0 and mp.stdout.strip():
                    parts = mp.stdout.strip().splitlines()[0].split("\t")
                    if len(parts) >= 1:
                        uploader = parts[0].strip()
                    if len(parts) >= 2:
                        title = parts[1].strip()
            except Exception:
                pass

            # 2) Download media slice (prefer small mp4 if voice frame needed, else bestaudio)
            dl_tmpl = str(tmp_dir / "src.%(ext)s")
            fmt = "bv*[height<=360]+ba/b[height<=480]/bestaudio/best" if sample_voice_out else "bestaudio/b[height<=480]/best"
            dl_cmd = [
                py_exe,
                "-m",
                "yt_dlp",
                "--no-playlist",
                "--no-warnings",
                "--ffmpeg-location",
                ffmpeg_exe,
                "-f",
                fmt,
                "-o",
                dl_tmpl,
            ]
            if not domestic and max_duration_sec > 0:
                dl_cmd += ["--download-sections", f"*00:00:00-{_format_ts(max_duration_sec)}"]
            if dl_proxy is not None:
                dl_cmd += ["--proxy", dl_proxy]
            dl_cmd.append(target)

            dp = subprocess.run(
                dl_cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=120,
                env=dl_env,
                creationflags=WIN_NO_WINDOW,
            )
            cands = sorted([p for p in tmp_dir.glob("src*.*") if p.stat().st_size > 2000])
            if dp.returncode == 0 and cands:
                media_file = cands[0]
                has_video = media_file.suffix.lower() in (".mp4", ".mkv", ".webm", ".mov")
            elif platform == "douyin":
                # Compliant best-effort mobile share page playAddr fallback (no cookies/reverse signing)
                play_url, parsed_title = _try_douyin_mobile_play_url(target)
                if parsed_title and not title:
                    title = parsed_title
                if play_url:
                    try:
                        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
                        req = urllib.request.Request(play_url, headers={"User-Agent": "Mozilla/5.0", "Referer": "https://www.douyin.com/"})
                        raw_p = tmp_dir / "dy_mobile.mp4"
                        with opener.open(req, timeout=25) as r:
                            raw_p.write_bytes(r.read())
                        if raw_p.stat().st_size > 5000:
                            media_file = raw_p
                            has_video = True
                    except Exception:
                        media_file = None
                if media_file is None:
                    return {
                        "ok": False,
                        "platform": platform,
                        "title": title,
                        "uploader": uploader,
                        "error": (
                            "抖音官方 CLI v1.0.12 已锁死非本人视频 video text（28001007），且该抖音短链需客户端验证。"
                            "请粘贴该博主同步发布的 B站 / YouTube 链接，或直接拖入/填本地 MP4 路径即可一键离线扒稿并采声！"
                        ),
                    }
            else:
                err_tail = (dp.stderr or dp.stdout or "yt-dlp failed")[-320:]
                return {"ok": False, "platform": platform, "title": title, "uploader": uploader, "error": f"拉流失败：{err_tail}"}

        # 3) Convert up to max_duration_sec to 24kHz mono WAV
        full_wav = tmp_dir / "full.wav"
        subprocess.run(
            [
                ffmpeg_exe,
                "-y",
                "-v",
                "error",
                "-i",
                str(media_file),
                "-vn",
                "-t",
                str(max(10, int(max_duration_sec))),
                "-ac",
                "1",
                "-ar",
                "24000",
                str(full_wav),
            ],
            capture_output=True,
            check=True,
            creationflags=WIN_NO_WINDOW,
        )
        total_dur = _wav_duration(full_wav)
        if total_dur < 1.0:
            return {"ok": False, "platform": platform, "error": "提取到的音轨时长不足 1 秒"}

        # 4) Split into <=22s chunks and transcribe via VoxCPM2 ASR (or local faster-whisper if present)
        hf_token = os.environ.get("HF_TOKEN") or os.environ.get("HUGGINGFACE_HUB_TOKEN") or None
        chunk_len = 22.0
        segments: list[dict[str, Any]] = []
        cursor = 0.0
        c_idx = 0
        while cursor < total_dur - 0.4:
            seg_dur = min(chunk_len, total_dur - cursor)
            c_wav = tmp_dir / f"chunk_{c_idx:02d}.wav"
            subprocess.run(
                [
                    ffmpeg_exe,
                    "-y",
                    "-v",
                    "error",
                    "-ss",
                    f"{cursor:.2f}",
                    "-t",
                    f"{seg_dur:.2f}",
                    "-i",
                    str(full_wav),
                    "-ac",
                    "1",
                    "-ar",
                    "24000",
                    str(c_wav),
                ],
                capture_output=True,
                check=True,
                creationflags=WIN_NO_WINDOW,
            )
            txt = _transcribe_ref_voxcpm(c_wav, hf_token=hf_token)
            if txt:
                segments.append({"start": round(cursor, 2), "end": round(cursor + seg_dur, 2), "text": txt})
            cursor += seg_dur
            c_idx += 1

        transcript = "".join(s["text"] for s in segments).strip()
        srt_lines: list[str] = []
        for idx_s, seg in enumerate(segments, 1):
            srt_lines.append(f"{idx_s}\n{_format_srt_ts(seg['start'])} --> {_format_srt_ts(seg['end'])}\n{seg['text']}\n")
        srt_text = "\n".join(srt_lines).strip()

        # 5) Optional simultaneous 9s clean voice reference extraction
        voice_meta: dict[str, Any] | None = None
        if sample_voice_out is not None:
            sample_voice_out = sample_voice_out.resolve()
            sample_voice_out.parent.mkdir(parents=True, exist_ok=True)
            eff_start = min(float(sample_start_sec), max(0.0, total_dur - float(sample_dur_sec) - 1.0))
            clean_v = tmp_dir / "voice_ref.wav"
            vdur = _condition_voice_slice(ffmpeg_exe, full_wav, clean_v, start_sec=eff_start, duration_sec=float(sample_dur_sec))
            if vdur >= 2.5:
                shutil.copyfile(clean_v, sample_voice_out)
                frame_jpg = sample_voice_out.with_name("ref_voice_frame.jpg")
                has_frame = _extract_video_frame(ffmpeg_exe, media_file, frame_jpg, at_sec=max(1.5, eff_start + 1.0)) if has_video else False
                v_ref_text = _transcribe_ref_voxcpm(sample_voice_out, hf_token=hf_token) or (segments[0]["text"][:80] if segments else "")
                voice_meta = {
                    "ok": True,
                    "source": target,
                    "uploader": uploader or platform,
                    "title": title or Path(target).stem,
                    "webpage_url": target if target.startswith("http") else "",
                    "start_sec": int(eff_start),
                    "duration_sec": round(vdur, 2),
                    "ref_wav": str(sample_voice_out),
                    "has_frame": has_frame,
                    "ref_text": v_ref_text,
                    "size_kb": round(sample_voice_out.stat().st_size / 1024, 1),
                }
                sample_voice_out.with_suffix(".json").write_text(json.dumps(voice_meta, ensure_ascii=False, indent=2), encoding="utf-8")

        return {
            "ok": bool(transcript),
            "platform": platform,
            "title": title or (Path(target).stem if Path(target).is_file() else target),
            "uploader": uploader,
            "duration_sec": round(total_dur, 2),
            "transcript": transcript,
            "srt_text": srt_text,
            "segments": segments,
            "voice_sampled": voice_meta,
            "error": None if transcript else "离线语音转写返回为空，请检查音频是否含清晰人声或网络能否访问 VoxCPM ASR",
        }


def _extract_audio_path(result: Any) -> Path | None:
    if isinstance(result, str) and os.path.isfile(result):
        return Path(result)
    if isinstance(result, dict):
        p = result.get("path") or result.get("value")
        if isinstance(p, str) and os.path.isfile(p):
            return Path(p)
        if isinstance(p, dict) and isinstance(p.get("path"), str) and os.path.isfile(p["path"]):
            return Path(p["path"])
    if isinstance(result, (list, tuple)):
        for item in result:
            found = _extract_audio_path(item)
            if found:
                return found
    return None


def clone_speech(
    ref_wav: Path,
    text: str,
    out_audio: Path,
    engine: str = "auto",
    ref_text: str = "",
) -> str:
    """Clone reference speaker voice & natural prosody via open-source non-ZeroGPU / ZeroGPU Spaces."""
    ensure_proxy_env()
    from gradio_client import Client, handle_file  # type: ignore

    ref_wav = ref_wav.resolve()
    out_audio = out_audio.resolve()
    out_audio.parent.mkdir(parents=True, exist_ok=True)
    if not ref_wav.is_file():
        raise FileNotFoundError(f"Reference voice WAV missing: {ref_wav}")

    meta_path = ref_wav.with_suffix(".json")
    meta_obj: dict[str, Any] = {}
    if meta_path.is_file():
        try:
            meta_obj = json.loads(meta_path.read_text(encoding="utf-8"))
        except Exception:
            meta_obj = {}
    if not ref_text.strip():
        ref_text = str(meta_obj.get("ref_text") or "").strip()

    eng = engine.lower().strip()
    if eng == "voxcpm":
        order = ["voxcpm", "qwen3_t4", "qwen3"]
    elif eng == "qwen3":
        order = ["qwen3_t4", "qwen3", "voxcpm"]
    elif eng == "indextts":
        order = ["indextts", "voxcpm", "qwen3_t4"]
    elif eng == "e2f5":
        order = ["e2f5", "voxcpm", "qwen3_t4"]
    else:
        order = ["voxcpm", "qwen3_t4", "qwen3", "indextts", "e2f5"]

    hf_token = os.environ.get("HF_TOKEN") or os.environ.get("HUGGINGFACE_HUB_TOKEN") or None
    errors: list[str] = []
    for cand in order:
        try:
            if cand == "voxcpm":
                last_vox_err: Exception | None = None
                for _attempt in range(2):
                    try:
                        client = Client("openbmb/VoxCPM-Demo", token=hf_token, verbose=False, httpx_kwargs={"timeout": 45.0})
                        if not ref_text.strip():
                            asr_res = client.predict(
                                checked=True, audio_path=handle_file(str(ref_wav)), api_name="/_run_asr_if_needed"
                            )
                            ref_text = _unwrap_gradio_text(asr_res)
                            if ref_text and meta_path.is_file():
                                meta_obj["ref_text"] = ref_text
                                meta_path.write_text(json.dumps(meta_obj, ensure_ascii=False, indent=2), encoding="utf-8")
                        res = client.predict(
                            text_input=text,
                            control_instruction="",
                            reference_wav_path_input=handle_file(str(ref_wav)),
                            use_prompt_text=bool(ref_text.strip()),
                            prompt_text_input=ref_text,
                            cfg_value_input=2.0,
                            do_normalize=True,
                            denoise=False,
                            api_name="/generate",
                        )
                        src = _extract_audio_path(res)
                        if src and src.stat().st_size > 2000:
                            _save_as_target_audio(src, out_audio)
                            return "clone:VoxCPM2"
                        raise RuntimeError(f"VoxCPM2 returned unexpected payload: {res}")
                    except Exception as exc:  # noqa: BLE001
                        last_vox_err = exc
                        if _attempt == 0:
                            time.sleep(1.5)
                if last_vox_err is not None:
                    raise last_vox_err

            if cand == "qwen3_t4":
                client = Client("Wordercom/Qwen3-TTS", token=hf_token, verbose=False)
                res = client.predict(
                    ref_audio=handle_file(str(ref_wav)),
                    ref_text=ref_text,
                    target_text=text,
                    language="Chinese",
                    use_xvector_only=(not bool(ref_text.strip())),
                    model_size="1.7B",
                    api_name="/generate_voice_clone",
                )
                src = _extract_audio_path(res)
                if src and src.stat().st_size > 2000:
                    _save_as_target_audio(src, out_audio)
                    return "clone:Qwen3-TTS-1.7B"
                raise RuntimeError(f"Wordercom/Qwen3-TTS returned unexpected payload: {res}")

            if cand == "qwen3":
                client = Client("Qwen/Qwen3-TTS", token=hf_token, verbose=False)
                res = client.predict(
                    ref_audio=handle_file(str(ref_wav)),
                    ref_text=ref_text,
                    target_text=text,
                    language="Chinese",
                    use_xvector_only=(not bool(ref_text.strip())),
                    model_size="1.7B",
                    api_name="/generate_voice_clone",
                )
                src = _extract_audio_path(res)
                if src and src.stat().st_size > 2000:
                    _save_as_target_audio(src, out_audio)
                    return "clone:Qwen3-TTS-1.7B"
                raise RuntimeError(f"Qwen3-TTS returned unexpected payload: {res}")

            if cand == "indextts":
                client = Client("IndexTeam/IndexTTS", token=hf_token, verbose=False)
                res = client.predict(
                    prompt=handle_file(str(ref_wav)),
                    text=text,
                    api_name="/gen_single",
                )
                src = _extract_audio_path(res)
                if src and src.stat().st_size > 2000:
                    _save_as_target_audio(src, out_audio)
                    return "clone:IndexTTS"
                raise RuntimeError(f"IndexTTS returned unexpected payload: {res}")

            if cand == "e2f5":
                client = Client("mrfakename/E2-F5-TTS", token=hf_token, verbose=False)
                res = client.predict(
                    ref_audio=handle_file(str(ref_wav)),
                    ref_text=ref_text,
                    gen_text=text,
                    remove_silence=True,
                    api_name="/predict",
                )
                src = _extract_audio_path(res)
                if src and src.stat().st_size > 2000:
                    _save_as_target_audio(src, out_audio)
                    return "clone:E2-F5-TTS"
                raise RuntimeError(f"E2-F5-TTS returned unexpected payload: {res}")
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{cand}: {exc}")

    raise RuntimeError("All zero-shot voice cloning backends failed: " + " | ".join(errors))


def main() -> None:
    parser = argparse.ArgumentParser(description="Multi-platform real voice sampler, offline ASR transcriber & zero-shot cloner.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_s = sub.add_parser("sample", help="Sample 8-9s clean studio speech + verification frame from YouTube/Bilibili/local")
    p_s.add_argument("--source", required=True, help="YouTube/Bilibili URL, local path, or search query")
    p_s.add_argument("--out", required=True, help="Output WAV path")
    p_s.add_argument("--start", type=int, default=90, help="Start second in video")
    p_s.add_argument("--duration", type=int, default=9, help="Clip length in seconds")

    p_t = sub.add_parser("transcribe", help="Offline ASR transcription + SRT export (and optional 9s voice sampling)")
    p_t.add_argument("--source", required=True, help="YouTube/Bilibili/Douyin URL or local MP4/WAV/MP3 path")
    p_t.add_argument("--max-sec", type=int, default=75, help="Max audio duration to transcribe")
    p_t.add_argument("--sample-voice-out", default="", help="Optional WAV path to simultaneously save 9s voice reference")
    p_t.add_argument("--sample-start", type=int, default=8, help="Start second for voice slice")

    p_c = sub.add_parser("clone", help="Synthesize target text with sampled reference voice")
    p_c.add_argument("--ref", required=True, help="Path to ref_voice.wav")
    p_c.add_argument("--text", required=True, help="Target text to speak")
    p_c.add_argument("--out", required=True, help="Output audio path")
    p_c.add_argument("--engine", default="auto", choices=["auto", "voxcpm", "qwen3", "indextts", "e2f5"])
    p_c.add_argument("--ref-text", default="", help="Optional reference transcript")

    args = parser.parse_args()
    if args.cmd == "sample":
        res = sample_youtube_voice(args.source, Path(args.out), start_sec=args.start, duration_sec=args.duration)
        print(json.dumps(res, ensure_ascii=False, indent=2))
    elif args.cmd == "transcribe":
        sv = Path(args.sample_voice_out) if args.sample_voice_out.strip() else None
        res = transcribe_media_offline(args.source, max_duration_sec=args.max_sec, sample_voice_out=sv, sample_start_sec=args.sample_start)
        print(json.dumps(res, ensure_ascii=False, indent=2))
    elif args.cmd == "clone":
        used = clone_speech(Path(args.ref), args.text, Path(args.out), engine=args.engine, ref_text=args.ref_text)
        print(json.dumps({"ok": True, "engine": used, "out": str(Path(args.out).resolve())}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
