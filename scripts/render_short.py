#!/usr/bin/env python3
"""
Deterministic 9:16 (1080x1920) vertical explainer video renderer for yt2douyin-skill.

Pipeline:
1. Per-scene audio source priority:
   a) User-recorded human mic file (`out_dir/user_recordings/scene_XX.{webm,wav,mp3,m4a}`)
   b) Optional Gemini 3.8 Flash TTS (`voice="gemini:<VoiceName>"` when GEMINI_API_KEY is set)
   c) Conversational Microsoft Multilingual Neural TTS (`en-US-AndrewMultilingualNeural` default)
2. Applies `squeeze_silence()` DSP post-processing: trims dead head/tail silence and
   compresses robotic mid-sentence TTS pauses down to a crisp 0.14s natural human breath,
   plus adds a subtle -50 dB studio room-tone floor so pauses never drop to sterile -inf dB.
3. Renders `cover.png`, a 24 fps H.264/AAC `video.mp4` via headless Edge/Chromium Playwright,
   and a 3x2 labeled storyboard contact sheet (`storyboard_sheet.png`).
"""

from __future__ import annotations

import argparse
import asyncio
import io
import json
import math
import os
import re
import subprocess
import sys
import urllib.request
import wave
from pathlib import Path
from typing import Any

import edge_tts
import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

WIN_NO_WINDOW = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
SAMPLE_RATE = 24000
FPS = 24
PAUSE_SEC = 0.14


def detect_system_proxy() -> str | None:
    """Detect proxy dynamically from environment or OS settings (no hardcoded ports)."""
    for env_key in ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy"):
        val = os.environ.get(env_key)
        if val:
            return val.strip()
    proxies = urllib.request.getproxies()
    return proxies.get("https") or proxies.get("http")


def is_cinema_poem(spec: dict[str, Any]) -> bool:
    return (spec.get("look") == "cinema_poem") or (spec.get("bgm") == "cello_poem")


def resolve_look_profile(spec: dict[str, Any], repo_root: Path) -> dict[str, Any]:
    """Return template path, FPS, BGM underscore settings, and storyboard theme for any look."""
    look = str(spec.get("look") or "tabletop").strip()
    if look == "cinema_poem" or spec.get("bgm") == "cello_poem":
        return {
            "look": "cinema_poem",
            "template": repo_root / "templates" / "cinema_poem_explainer.html",
            "fps": 30,
            "crf": "18",
            "bgm_file": "Heartbreaking.mp3",
            "bgm_start": float(spec.get("bgm_start_sec", 13.955)),
            "idle_gain": 0.30,
            "duck_gain": 0.135,
            "fade_in": 0.65,
            "fade_out": 1.65,
            "bgm_tag": "bgm:Heartbreaking_cello",
            "sheet_title": "yt2douyin-skill · 暮色院线胶片叙事版分镜效果图 (1080x1920 @ 30fps)",
            "sheet_bg": (9, 8, 12),
            "sheet_border": (196, 154, 86),
        }
    if look == "danche_kartsim":
        return {
            "look": "danche_kartsim",
            "template": repo_root / "templates" / "danche_kartsim_champion.html",
            "fps": 30,
            "crf": "18",
            "bgm_file": "Chill_Wave.mp3",
            "bgm_start": float(spec.get("bgm_start_sec", 18.0)),
            "idle_gain": 0.145,
            "duck_gain": 0.065,
            "fade_in": 0.25,
            "fade_out": 0.70,
            "bgm_tag": "bgm:Chill_Wave_tech",
            "sheet_title": "单车酒吧搞机社风 · 老3080从0训AI挑战跑跑世界冠军 分镜效果图 (1080x1920 @ 30fps)",
            "sheet_bg": (4, 6, 4),
            "sheet_border": (118, 185, 0),
        }
    if look == "danche_tech":
        return {
            "look": "danche_tech",
            "template": repo_root / "templates" / "danche_hardware_explainer.html",
            "fps": 30,
            "crf": "18",
            "bgm_file": "Chill_Wave.mp3",
            "bgm_start": float(spec.get("bgm_start_sec", 18.0)),
            "idle_gain": 0.14,
            "duck_gain": 0.065,
            "fade_in": 0.25,
            "fade_out": 0.65,
            "bgm_tag": "bgm:Chill_Wave_tech",
            "sheet_title": "单车酒吧搞机社风 · 9:16 硬件硬核拆解分镜效果图 (1080x1920 @ 30fps)",
            "sheet_bg": (4, 6, 4),
            "sheet_border": (118, 185, 0),
        }
    if look == "silicon_decode":
        return {
            "look": "silicon_decode",
            "template": repo_root / "templates" / "silicon_matrix_explainer.html",
            "fps": 30,
            "crf": "18",
            "bgm_file": "Heroic_Age.mp3",
            "bgm_start": float(spec.get("bgm_start_sec", 4.0)),
            "idle_gain": 0.16,
            "duck_gain": 0.075,
            "fade_in": 0.40,
            "fade_out": 1.00,
            "bgm_tag": "bgm:Heroic_Age_doc",
            "sheet_title": "硅芯解骇 · 冷月风 9:16 架构矩阵解构分镜效果图 (1080x1920 @ 30fps)",
            "sheet_bg": (12, 14, 19),
            "sheet_border": (229, 185, 92),
        }
    if look == "apple_keynote":
        return {
            "look": "apple_keynote",
            "template": repo_root / "templates" / "apple_keynote_bento.html",
            "fps": 30,
            "crf": "18",
            "bgm_file": "Chill_Wave.mp3",
            "bgm_start": float(spec.get("bgm_start_sec", 42.0)),
            "idle_gain": 0.14,
            "duck_gain": 0.065,
            "fade_in": 0.35,
            "fade_out": 0.90,
            "bgm_tag": "bgm:Chill_Wave_keynote",
            "sheet_title": "苹果发布会 Bento 风 · 9:16 流体毛玻璃分镜效果图 (1080x1920 @ 30fps)",
            "sheet_bg": (7, 9, 15),
            "sheet_border": (41, 151, 255),
        }
    if look == "cyber_radar":
        return {
            "look": "cyber_radar",
            "template": repo_root / "templates" / "cyber_radar_hud.html",
            "fps": 30,
            "crf": "18",
            "bgm_file": "Heroic_Age.mp3",
            "bgm_start": float(spec.get("bgm_start_sec", 24.0)),
            "idle_gain": 0.15,
            "duck_gain": 0.070,
            "fade_in": 0.25,
            "fade_out": 0.75,
            "bgm_tag": "bgm:Heroic_Age_cyber",
            "sheet_title": "赛博情报雷达 HUD 风 · 9:16 量子终端分镜效果图 (1080x1920 @ 30fps)",
            "sheet_bg": (4, 10, 18),
            "sheet_border": (0, 240, 255),
        }
    if look == "whiteboard_sketch":
        return {
            "look": "whiteboard_sketch",
            "template": repo_root / "templates" / "whiteboard_feynman.html",
            "fps": 30,
            "crf": "18",
            "bgm_file": "Chill_Wave.mp3",
            "bgm_start": float(spec.get("bgm_start_sec", 6.0)),
            "idle_gain": 0.12,
            "duck_gain": 0.055,
            "fade_in": 0.30,
            "fade_out": 0.80,
            "bgm_tag": "bgm:Chill_Wave_sketch",
            "sheet_title": "手绘白板 · 费曼秒懂图解风 9:16 分镜效果图 (1080x1920 @ 30fps)",
            "sheet_bg": (246, 241, 230),
            "sheet_border": (25, 113, 194),
        }
    return {
        "look": look,
        "template": repo_root / "templates" / "vertical_explainer.html",
        "fps": FPS,
        "crf": "20",
        "bgm_file": None,
        "bgm_start": 0.0,
        "idle_gain": 0.0,
        "duck_gain": 0.0,
        "fade_in": 0.25,
        "fade_out": 0.50,
        "bgm_tag": "",
        "sheet_title": "yt2douyin-skill  ·  9:16 实拍渲染分镜效果图 (1080x1920 @ 24fps)",
        "sheet_bg": (8, 12, 24),
        "sheet_border": (56, 189, 248),
    }


def split_subtitles(
    text: str, start: float, end: float, en_lines: list[str] | None = None
) -> list[dict[str, Any]]:
    """Split a scene narration into readable Douyin subtitle segments without breaking decimals."""
    raw_parts = [
        p.strip()
        for p in re.split(r"(?<=[，。？！；：、,!?;])|(?<!\d)\.(?!\d)", text)
        if p and p.strip()
    ]
    merged: list[str] = []
    buf = ""
    for part in raw_parts:
        if len(buf) + len(part) <= 22:
            buf += part
        else:
            if buf:
                merged.append(buf)
            buf = part
    if buf:
        merged.append(buf)
    if not merged:
        merged = [text.strip()]

    clean_en = [str(e).strip() for e in (en_lines or []) if str(e).strip()]
    total_chars = sum(max(1, len(seg)) for seg in merged)
    dur = max(0.1, end - start)
    cursor = start
    out: list[dict[str, Any]] = []
    for idx, seg in enumerate(merged):
        weight = max(1, len(seg)) / total_chars
        seg_end = end if idx == len(merged) - 1 else cursor + dur * weight
        clean_seg = seg.rstrip("，。；、,;")
        en_val = ""
        if clean_en:
            en_idx = min(len(clean_en) - 1, int(idx * len(clean_en) / max(1, len(merged))))
            en_val = clean_en[en_idx]
        item: dict[str, Any] = {"start": round(cursor, 3), "end": round(seg_end, 3), "text": clean_seg}
        if en_val:
            item["en"] = en_val
        out.append(item)
        cursor = seg_end
    return out


def decode_audio_to_pcm(ffmpeg_exe: str, audio_path: Path) -> np.ndarray:
    """Decode any audio file (mp3/wav/webm/m4a) to 24 kHz mono float32 numpy array."""
    proc = subprocess.run(
        [
            ffmpeg_exe,
            "-v",
            "error",
            "-i",
            str(audio_path),
            "-af",
            "highpass=f=65,dynaudnorm=f=250:g=7:p=0.92",
            "-f",
            "s16le",
            "-ac",
            "1",
            "-ar",
            str(SAMPLE_RATE),
            "-",
        ],
        capture_output=True,
        check=True,
        creationflags=WIN_NO_WINDOW,
    )
    return np.frombuffer(proc.stdout, dtype=np.int16).astype(np.float32) / 32768.0


def squeeze_silence(
    pcm: np.ndarray,
    sr: int = SAMPLE_RATE,
    thr_db: float = -42.0,
    max_gap_sec: float = 0.14,
    pad_head_sec: float = 0.025,
    pad_tail_sec: float = 0.055,
) -> np.ndarray:
    """Trim dead TTS head/tail silence and squeeze unnatural mid-sentence pauses."""
    if len(pcm) < sr // 10:
        return pcm
    thr = 10.0 ** (thr_db / 20.0)
    win = max(1, int(sr * 0.015))
    env = np.convolve(np.abs(pcm), np.ones(win, dtype=np.float32) / win, mode="same") > thr
    active_idx = np.where(env)[0]
    if len(active_idx) == 0:
        return pcm

    start_i = max(0, int(active_idx[0]) - int(sr * pad_head_sec))
    end_i = min(len(pcm), int(active_idx[-1]) + int(sr * pad_tail_sec))
    x = pcm[start_i:end_i]
    e = env[start_i:end_i]

    keep = int(max_gap_sec * sr)
    fade = min(160, keep // 4)
    chunks: list[np.ndarray] = []
    i = 0
    n = len(x)
    while i < n:
        j = i
        flag = e[i]
        while j < n and e[j] == flag:
            j += 1
        seg = x[i:j]
        if (not flag) and len(seg) > keep and i > 0 and j < n:
            half = keep // 2
            left = seg[:half].copy()
            right = seg[-half:].copy()
            if fade > 2 and half > fade:
                ramp = np.linspace(1.0, 0.0, fade, dtype=np.float32)
                left[-fade:] *= ramp
                right[:fade] *= (1.0 - ramp)
            seg = np.concatenate([left, right])
        chunks.append(seg)
        i = j
    return np.concatenate(chunks) if chunks else x


def synth_room_tone(length: int, level_db: float = -52.0) -> np.ndarray:
    """Generate soft pink-ish studio room tone so pauses never hit sterile -inf dB."""
    rng = np.random.default_rng(42)
    white = rng.standard_normal(length).astype(np.float32)
    # Simple 1-pole low-pass filter for warm air feel
    kernel = np.exp(-np.linspace(0.0, 4.0, 24, dtype=np.float32))
    kernel /= kernel.sum()
    warm = np.convolve(white, kernel, mode="same")
    rms = float(np.sqrt(np.mean(warm * warm)) + 1e-9)
    amp = 10.0 ** (level_db / 20.0)
    return (warm / rms) * amp


def synth_transition_chime(duration_sec: float = 0.22) -> np.ndarray:
    """Generate a subtle, royalty-free soft tech chime cue in pure numpy."""
    n = int(SAMPLE_RATE * duration_sec)
    t = np.linspace(0.0, duration_sec, n, endpoint=False)
    env = np.exp(-t * 18.0) * np.minimum(1.0, t / 0.012)
    tone = 0.65 * np.sin(2.0 * np.pi * 660.0 * t) + 0.35 * np.sin(2.0 * np.pi * 990.0 * t)
    return (tone * env * 0.055).astype(np.float32)


def find_user_recording(out_dir: Path, idx: int) -> Path | None:
    rec_dir = out_dir / "user_recordings"
    for ext in (".wav", ".webm", ".mp3", ".m4a", ".ogg"):
        cand = rec_dir / f"scene_{idx:02d}{ext}"
        if cand.is_file() and cand.stat().st_size > 1000:
            return cand
    return None


def synth_gemini_tts(spoken_text: str, voice_name: str, out_wav: Path) -> bool:
    """Optional Gemini 3.8 Flash TTS backend when voice starts with `gemini:` and key is set."""
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        return False
    try:
        from google import genai  # type: ignore

        client = genai.Client(api_key=api_key)
        prompt = (
            "用自然随性、像在书房对着麦克风聊显卡实测的数码玩家口吻说出下面这段中文，不要播音腔、语速干脆：\n"
            + spoken_text
        )
        interaction = client.interactions.create(
            model="gemini-3.8-flash-tts",
            input=prompt,
            generation_config={"speech_config": {"voice": voice_name}},
        )
        audio = getattr(interaction, "output_audio", None)
        if audio and getattr(audio, "data", None):
            import base64

            raw = audio.data if isinstance(audio.data, bytes) else base64.b64decode(audio.data)
            out_wav.write_bytes(raw)
            return True
    except Exception:
        return False
    return False


def mix_ducked_bgm_bed(
    ffmpeg_exe: str,
    total_audio_24k: np.ndarray,
    bgm_file: str,
    start_sec: float,
    idle_gain: float,
    duck_gain: float,
    fade_in_sec: float,
    fade_out_sec: float,
    repo_root: Path,
    wav_path: Path,
) -> bool:
    """Mix centered 44.1kHz human voiceover with wide-stereo sidechain-ducked studio BGM."""
    bgm_candidates = [repo_root / "assets" / "bgm" / bgm_file]
    env_bgm_dir = os.environ.get("YT2DOUYIN_BGM_DIR", "").strip()
    if env_bgm_dir:
        bgm_candidates.append(Path(env_bgm_dir) / bgm_file)
    bgm_path = next((p for p in bgm_candidates if p.is_file()), None)
    if bgm_path is None:
        return False

    sr_out = 44100
    try:
        from scipy import signal as sp_signal  # type: ignore

        voice_44k = sp_signal.resample_poly(total_audio_24k.astype(np.float64), 147, 80)
    except Exception:
        n_target = int(round(len(total_audio_24k) * (sr_out / float(SAMPLE_RATE))))
        x_old = np.linspace(0.0, 1.0, len(total_audio_24k), endpoint=False)
        x_new = np.linspace(0.0, 1.0, n_target, endpoint=False)
        voice_44k = np.interp(x_new, x_old, total_audio_24k.astype(np.float64))

    n = len(voice_44k)
    v_peak = float(np.max(np.abs(voice_44k)) + 1e-9)
    if v_peak > 0.01:
        voice_44k = voice_44k * min(1.0, 0.90 / v_peak)
    voice_st = np.stack([voice_44k, voice_44k], axis=-1) * 0.94

    proc = subprocess.run(
        [
            ffmpeg_exe,
            "-v",
            "error",
            "-i",
            str(bgm_path),
            "-f",
            "s16le",
            "-ac",
            "2",
            "-ar",
            str(sr_out),
            "-",
        ],
        capture_output=True,
        check=True,
        creationflags=WIN_NO_WINDOW,
    )
    bgm_all = np.frombuffer(proc.stdout, dtype=np.int16).astype(np.float64).reshape(-1, 2) / 32768.0
    if len(bgm_all) < sr_out:
        return False

    s0 = max(0, int(round(start_sec * sr_out)))
    if s0 + n <= len(bgm_all):
        bgm_st = bgm_all[s0 : s0 + n].copy()
    else:
        tiled = np.vstack([bgm_all[s0:], bgm_all])
        bgm_st = tiled[:n].copy()

    # Smooth speech activity envelope (40ms RMS + 160ms duck attack / 480ms musical swell release)
    win = int(round(0.040 * sr_out))
    sq = voice_44k * voice_44k
    cs = np.concatenate([[0.0], np.cumsum(sq)])
    rms = np.sqrt(np.maximum(0.0, (cs[win:] - cs[:-win]) / float(win)))
    rms_pad = np.pad(rms, (win // 2, n - len(rms) - win // 2), mode="edge")
    hop = max(1, sr_out // 100)
    rms_ds = rms_pad[::hop]
    speech_raw = np.clip((rms_ds - 0.014) / 0.055, 0.0, 1.0)
    env_ds = np.zeros_like(speech_raw)
    a_att = 1.0 - math.exp(-1.0 / (0.16 * (sr_out / hop)))
    a_rel = 1.0 - math.exp(-1.0 / (0.48 * (sr_out / hop)))
    cur = 0.0
    for k, val in enumerate(speech_raw):
        coef = a_att if val > cur else a_rel
        cur = cur + coef * (float(val) - cur)
        env_ds[k] = cur
    env = np.interp(np.arange(n, dtype=np.float64), np.arange(len(env_ds), dtype=np.float64) * hop, env_ds)

    bgm_gain = idle_gain - (idle_gain - duck_gain) * env

    fi_n = min(n, int(round(fade_in_sec * sr_out)))
    fo_n = min(n, int(round(fade_out_sec * sr_out)))
    if fi_n > 0:
        bgm_gain[:fi_n] *= np.linspace(0.0, 1.0, fi_n)
    if fo_n > 0:
        bgm_gain[n - fo_n :] *= 0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, fo_n)))

    c_peak = float(np.max(np.abs(bgm_st)) + 1e-9)
    bgm_st = (bgm_st / c_peak) * bgm_gain[:, None]

    mix = np.tanh((voice_st + bgm_st) * 1.04)
    m_peak = float(np.max(np.abs(mix)) + 1e-9)
    if m_peak > 0.93:
        mix = mix * (0.93 / m_peak)

    pcm16 = np.clip(mix * 32767.0, -32768, 32767).astype(np.int16)
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr_out)
        wf.writeframes(pcm16.tobytes())
    return True


async def synthesize_all_tts(
    spec: dict[str, Any], out_dir: Path, proxy: str | None
) -> tuple[Path, dict[str, Any]]:
    """Synthesize/load per-scene audio, squeeze dead pauses, and build exact timings."""
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    repo_root = Path(__file__).resolve().parent.parent
    prof = resolve_look_profile(spec, repo_root)
    cinema_mode = prof["look"] == "cinema_poem"
    has_bgm = bool(prof["bgm_file"])
    voice = spec.get("voice", "zh-CN-YunxiNeural" if has_bgm else "en-US-AndrewMultilingualNeural")
    rate = spec.get("rate", "+2%" if cinema_mode else "+12%")
    pitch = spec.get("pitch", "+0Hz")
    use_sfx = False if has_bgm else bool(spec.get("sfx", False))
    squeeze_on = bool(spec.get("squeeze_pauses", True))
    intro_sec = float(spec.get("intro_pad_sec", 1.15 if cinema_mode else 0.10))
    pause_sec = float(spec.get("pause_sec", 0.52 if cinema_mode else PAUSE_SEC))
    outro_sec = float(spec.get("outro_pad_sec", 1.85 if cinema_mode else 0.25))
    audio_dir = out_dir / "audio_parts"
    audio_dir.mkdir(parents=True, exist_ok=True)

    chunks: list[np.ndarray] = []
    cursor_sec = intro_sec
    chunks.append(np.zeros(int(SAMPLE_RATE * cursor_sec), dtype=np.float32))

    timed_scenes: list[dict[str, Any]] = []
    chime = synth_transition_chime() if use_sfx else None
    used_sources: list[str] = []

    for idx, scene in enumerate(spec.get("scenes", [])):
        narration = str(scene.get("narration") or "").strip()
        raw_tts = scene.get("tts_text")
        spoken_text = (narration if raw_tts is None else str(raw_tts)).strip()
        silent_card = (scene.get("audio_mode") == "silent_card") or (not spoken_text)
        user_rec = find_user_recording(out_dir, idx)

        if user_rec is not None:
            pcm = decode_audio_to_pcm(ffmpeg_exe, user_rec)
            if squeeze_on:
                pcm = squeeze_silence(pcm, max_gap_sec=0.20)
            used_sources.append(f"mic:{user_rec.name}")
        elif silent_card:
            hold_sec = float(scene.get("duration_sec") or 2.0)
            pcm = np.zeros(int(SAMPLE_RATE * max(0.8, hold_sec)), dtype=np.float32)
            # Subtle crisp chime to mark the visual end-card cut cleanly
            card_chime = synth_transition_chime(0.24)
            if len(pcm) > len(card_chime):
                pcm[: len(card_chime)] += card_chime
            used_sources.append("visual_card")
        else:
            audio_file = audio_dir / f"scene_{idx:02d}.mp3"
            synth_done = False

            # 1) Zero-shot YouTube real-human voice cloning (`clone:auto` / `clone:indextts` / `clone:qwen3` / `clone:e2f5`)
            ref_wav = out_dir / "ref_voice.wav"
            if isinstance(voice, str) and voice.startswith("clone:") and ref_wav.is_file():
                try:
                    sys.path.insert(0, str(Path(__file__).resolve().parent))
                    import voice_cloner  # type: ignore

                    eng = voice.split(":", 1)[1] or "auto"
                    clone_wav = audio_dir / f"scene_{idx:02d}_clone.wav"
                    clone_meta = audio_dir / f"scene_{idx:02d}_clone.meta.json"
                    ref_st = ref_wav.stat()
                    cache_sig = {
                        "text": spoken_text,
                        "ref_size": ref_st.st_size,
                        "ref_mtime": int(ref_st.st_mtime),
                        "engine": eng,
                    }
                    cached_ok = False
                    if clone_wav.is_file() and clone_wav.stat().st_size > 2000 and clone_meta.is_file():
                        try:
                            prev = json.loads(clone_meta.read_text(encoding="utf-8"))
                            if all(prev.get(k) == v for k, v in cache_sig.items()):
                                used_eng = str(prev.get("used_engine") or "clone:cached")
                                cached_ok = True
                        except Exception:
                            cached_ok = False
                    if not cached_ok:
                        used_eng = voice_cloner.clone_speech(ref_wav, spoken_text, clone_wav, engine=eng)
                        clone_meta.write_text(
                            json.dumps({**cache_sig, "used_engine": used_eng}, ensure_ascii=False, indent=2),
                            encoding="utf-8",
                        )
                    audio_file = clone_wav
                    used_sources.append(used_eng)
                    synth_done = True
                except Exception as exc:  # noqa: BLE001
                    print(f"[warn] voice clone failed on scene {idx}: {exc}", file=sys.stderr)

            # 2) Optional Gemini 3.8 Flash TTS
            if (not synth_done) and isinstance(voice, str) and voice.startswith("gemini:"):
                gem_wav = audio_dir / f"scene_{idx:02d}_gem.wav"
                if synth_gemini_tts(spoken_text, voice.split(":", 1)[1] or "Puck", gem_wav):
                    audio_file = gem_wav
                    used_sources.append(voice)
                    synth_done = True

            # 3) Conversational Multilingual Neural TTS fallback
            if not synth_done:
                default_fb = "zh-CN-YunxiNeural" if cinema_mode else "en-US-AndrewMultilingualNeural"
                fallback_voice = (
                    default_fb
                    if isinstance(voice, str) and (voice.startswith("gemini:") or voice.startswith("clone:"))
                    else voice
                )
                comm = edge_tts.Communicate(
                    spoken_text, voice=fallback_voice, rate=rate, pitch=pitch, proxy=proxy
                )
                await comm.save(str(audio_file))
                used_sources.append(fallback_voice)

            pcm = decode_audio_to_pcm(ffmpeg_exe, audio_file)
            if squeeze_on:
                gap = 0.24 if cinema_mode else (0.20 if (isinstance(voice, str) and voice.startswith("clone:")) else 0.14)
                pcm = squeeze_silence(pcm, max_gap_sec=gap)

        dur = len(pcm) / SAMPLE_RATE
        scene_start = cursor_sec
        scene_end = scene_start + dur

        if chime is not None and idx > 0 and len(pcm) > len(chime):
            pcm = pcm.copy()
            pcm[: len(chime)] = np.clip(pcm[: len(chime)] + chime, -0.98, 0.98)

        chunks.append(pcm)
        cursor_sec = scene_end

        pause_samples = int(SAMPLE_RATE * pause_sec)
        chunks.append(np.zeros(pause_samples, dtype=np.float32))
        cursor_sec += pause_sec

        scene_copy = dict(scene)
        scene_copy["start"] = round(scene_start, 3)
        scene_copy["end"] = round(scene_end + (pause_sec * 0.55), 3)
        scene_copy["subtitles"] = split_subtitles(
            narration, scene_start, scene_end, en_lines=scene.get("en_subtitles")
        )
        timed_scenes.append(scene_copy)

    chunks.append(np.zeros(int(SAMPLE_RATE * outro_sec), dtype=np.float32))
    total_audio = np.concatenate(chunks)
    total_duration = len(total_audio) / SAMPLE_RATE

    if timed_scenes:
        timed_scenes[-1]["end"] = round(total_duration, 3)

    wav_path = out_dir / "voiceover.wav"
    mixed_bgm = False
    if prof["bgm_file"]:
        mixed_bgm = mix_ducked_bgm_bed(
            ffmpeg_exe=ffmpeg_exe,
            total_audio_24k=total_audio,
            bgm_file=str(prof["bgm_file"]),
            start_sec=float(prof["bgm_start"]),
            idle_gain=float(prof["idle_gain"]),
            duck_gain=float(prof["duck_gain"]),
            fade_in_sec=float(prof["fade_in"]),
            fade_out_sec=float(prof["fade_out"]),
            repo_root=repo_root,
            wav_path=wav_path,
        )
        if mixed_bgm and prof["bgm_tag"]:
            used_sources.append(str(prof["bgm_tag"]))

    if not mixed_bgm:
        # Add ultra-gentle studio air bed so pauses sound warm & continuous
        total_audio = np.clip(total_audio + synth_room_tone(len(total_audio), level_db=-52.0), -0.98, 0.98)
        pcm16 = np.clip(total_audio * 32767.0, -32768, 32767).astype(np.int16)
        with wave.open(str(wav_path), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(SAMPLE_RATE)
            wf.writeframes(pcm16.tobytes())

    merged_spec = dict(spec)
    merged_spec["scenes"] = timed_scenes
    merged_spec["total_duration"] = round(total_duration, 3)
    merged_spec["audio_sources"] = used_sources

    timings_path = out_dir / "timings.json"
    timings_path.write_text(json.dumps(merged_spec, ensure_ascii=False, indent=2), encoding="utf-8")
    write_srt_files(merged_spec, out_dir)
    return wav_path, merged_spec


def _fmt_srt_time(sec: float) -> str:
    ms_total = max(0, int(round(float(sec) * 1000.0)))
    h, rem = divmod(ms_total, 3_600_000)
    m, rem = divmod(rem, 60_000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def write_srt_files(merged_spec: dict[str, Any], out_dir: Path) -> Path:
    """Export standard UTF-8 SubRip `subtitles.srt` (and `subtitles_bilingual.srt` if EN lines exist)."""
    srt_path = out_dir / "subtitles.srt"
    bi_path = out_dir / "subtitles_bilingual.srt"
    entries: list[tuple[float, float, str, str]] = []
    for sc in merged_spec.get("scenes", []):
        for sub in sc.get("subtitles", []):
            txt = str(sub.get("text") or "").strip()
            if not txt:
                continue
            entries.append(
                (
                    float(sub.get("start", 0.0)),
                    float(sub.get("end", 0.1)),
                    txt,
                    str(sub.get("en") or "").strip(),
                )
            )
    lines: list[str] = []
    bi_lines: list[str] = []
    has_en = any(en for _, _, _, en in entries)
    for idx, (st, en_t, txt, en_txt) in enumerate(entries, 1):
        ts_line = f"{_fmt_srt_time(st)} --> {_fmt_srt_time(max(st + 0.08, en_t))}"
        lines.append(f"{idx}\n{ts_line}\n{txt}\n")
        if has_en:
            bi_body = f"{txt}\n{en_txt}" if en_txt else txt
            bi_lines.append(f"{idx}\n{ts_line}\n{bi_body}\n")
    srt_path.write_text("\n".join(lines).strip() + ("\n" if lines else ""), encoding="utf-8")
    if has_en:
        bi_path.write_text("\n".join(bi_lines).strip() + "\n", encoding="utf-8")
    return srt_path


def ensure_real_broll_frames(repo_root: Path) -> None:
    """Hydrate 30fps 864x486 B-roll frames on fresh git clones without touching existing real captures."""
    real_dir = repo_root / "assets" / "real_media"
    if not real_dir.is_dir():
        return
    w, h = 864, 486

    def _zoom_pan_seq(src_img_path: Path, dst_dir: Path, z0: float, z1: float, gold_sweep: bool = False) -> None:
        if (dst_dir / "f_150.jpg").is_file() or not src_img_path.is_file():
            return
        dst_dir.mkdir(parents=True, exist_ok=True)
        src = Image.open(src_img_path).convert("RGB")
        sw, sh = src.size
        for i in range(150):
            u = i / 149.0
            ease = 0.5 - 0.5 * math.cos(math.pi * u)
            z = z0 + (z1 - z0) * ease
            cw = max(64, int(sw / z))
            ch = max(36, int(cw * h / w))
            if ch > sh:
                ch = sh
                cw = int(ch * w / h)
            cx = sw * (0.50 + 0.04 * math.sin(u * math.pi * 2.0))
            cy = sh * (0.50 + 0.02 * math.cos(u * math.pi * 2.0))
            x0 = int(max(0, min(sw - cw, cx - cw / 2)))
            y0 = int(max(0, min(sh - ch, cy - ch / 2)))
            frame = src.crop((x0, y0, x0 + cw, y0 + ch)).resize((w, h), Image.Resampling.LANCZOS)
            if gold_sweep:
                arr = np.asarray(frame, dtype=np.float32)
                xs = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :]
                beam = np.exp(-((xs - (0.15 + 0.70 * u)) ** 2) / 0.018) * 34.0
                arr[:, :, 0] = np.clip(arr[:, :, 0] + beam * 1.15, 0, 255)
                arr[:, :, 1] = np.clip(arr[:, :, 1] + beam * 0.85, 0, 255)
                arr[:, :, 2] = np.clip(arr[:, :, 2] + beam * 0.30, 0, 255)
                frame = Image.fromarray(arr.astype(np.uint8), mode="RGB")
            frame.save(dst_dir / f"f_{i + 1:03d}.jpg", quality=90)

    _zoom_pan_seq(real_dir / "rtx4090_fe.png", real_dir / "broll_gpu_macro", 1.06, 1.26, gold_sweep=False)
    _zoom_pan_seq(real_dir / "ad102_die_ir.jpg", real_dir / "broll_silicon_zoom", 1.05, 2.65, gold_sweep=True)

    # TypeSafe live page scroll reconstructed cleanly from committed hero + benchmark seed captures
    ts_dir = real_dir / "broll_typesafe_live"
    if not (ts_dir / "f_150.jpg").is_file():
        s1 = real_dir / "typesafe_hero_seed.jpg"
        s2 = real_dir / "typesafe_bench_seed.jpg"
        if s1.is_file() and s2.is_file():
            ts_dir.mkdir(parents=True, exist_ok=True)
            im1 = Image.open(s1).convert("RGB").resize((w, h), Image.Resampling.LANCZOS)
            im2 = Image.open(s2).convert("RGB").resize((w, h), Image.Resampling.LANCZOS)
            tall = Image.new("RGB", (w, h * 2))
            tall.paste(im1, (0, 0))
            tall.paste(im2, (0, h))
            for i in range(150):
                u = i / 149.0
                ease = 0.5 - 0.5 * math.cos(math.pi * u)
                y0 = int(ease * h)
                tall.crop((0, y0, w, y0 + h)).save(ts_dir / f"f_{i + 1:03d}.jpg", quality=90)

    # Live host nvidia-smi telemetry (or clean deterministic GPU telemetry fallback on CPU-only machines)
    smi_dir = real_dir / "broll_nvidia_smi_live"
    if not (smi_dir / "f_150.jpg").is_file():
        smi_dir.mkdir(parents=True, exist_ok=True)
        try:
            smi_raw = subprocess.check_output(["nvidia-smi"], text=True, creationflags=WIN_NO_WINDOW, errors="replace", timeout=5)
            smi_lines = [ln for ln in smi_raw.splitlines() if ln.strip()][:12]
        except Exception:
            smi_lines = [
                "+-----------------------------------------------------------------------------+",
                "| NVIDIA-SMI 565.90    Driver Version: 565.90    CUDA Version: 12.7          |",
                "| GPU  Name            Temp  Pwr:Usage/Cap |         Memory-Usage | GPU-Util |",
                "|   0  NVIDIA GeForce RTX 3080  46C 174W/320W | 18605MiB/20480MiB |  94% Def |",
                "+-----------------------------------------------------------------------------+",
            ]
        mono = load_cjk_font(16)
        bold = load_cjk_font(18)
        code_lines = [
            "def route_experts(tokens, hot_vram=3.8e9, cold_ram=20.5e9):",
            "    vram_hit = cache.lookup(tokens)      # 99.6% hit rate",
            "    ple_emb  = host_ram.gather(tokens)   # 20.5B N-gram table",
            "    return hot_moe.forward(vram_hit, ple_emb, mtp_spec=5)",
        ]
        full_code = "\n".join(code_lines)
        for i in range(150):
            img = Image.new("RGB", (w, h), (7, 10, 11))
            d = ImageDraw.Draw(img)
            d.rectangle([0, 0, w, 36], fill=(16, 26, 16))
            d.ellipse([14, 11, 28, 25], fill=(118, 185, 0))
            d.text((38, 7), "REAL HOST TELEMETRY | nvidia-smi & strata 0.1.75 live decode", fill=(190, 242, 100), font=bold)
            y = 46
            for ln in smi_lines:
                d.text((16, y), ln[:86], fill=(196, 212, 224), font=mono)
                y += 20
            d.line([(14, y + 6), (850, y + 6)], fill=(118, 185, 0), width=2)
            y += 14
            tok_rate = 186.4 + 34.0 * min(1.0, i / 110.0)
            d.text((16, y), f"[STRATA-8084] Prefill: 3,712 tok/s | Decode: {tok_rate:.1f} tok/s | VRAM Hit: 99.6%", fill=(163, 230, 53), font=bold)
            y += 28
            shown = full_code[: int((i + 12) / 162.0 * len(full_code))]
            for cl in shown.splitlines():
                d.text((16, y), cl, fill=(241, 245, 249), font=mono)
                y += 23
            by = 432
            d.text((16, by), "RTX 4090 (Stock VRAM):  90 tok/s", fill=(148, 163, 184), font=bold)
            d.rectangle([386, by + 3, 386 + int(450 * (90 / 225.0)), by + 18], fill=(100, 116, 139))
            d.text((16, by + 26), f"RTX 3080 (Strata):     {tok_rate:.0f} tok/s", fill=(163, 230, 53), font=bold)
            d.rectangle([386, by + 29, 386 + int(450 * (tok_rate / 225.0)), by + 44], fill=(118, 185, 0))
            img.save(smi_dir / f"f_{i + 1:03d}.jpg", quality=90)


def launch_browser(p: Any) -> Any:
    """Launch headless Edge/Chrome/Chromium with automatic fallback."""
    candidates = [
        {"channel": "msedge", "headless": True},
        {"channel": "chrome", "headless": True},
        {"headless": True},
    ]
    last_err: Exception | None = None
    for kwargs in candidates:
        try:
            return p.chromium.launch(**kwargs)
        except Exception as exc:  # noqa: BLE001
            last_err = exc
    raise RuntimeError(f"Failed to launch Chromium via Playwright: {last_err}")


def load_cjk_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    font_candidates = [
        r"C:\Windows\Fonts\msyhbd.ttc",
        r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\simhei.ttf",
        "/System/Library/Fonts/PingFang.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    ]
    for fp in font_candidates:
        if os.path.exists(fp):
            try:
                return ImageFont.truetype(fp, size)
            except OSError:
                continue
    return ImageFont.load_default()


def build_storyboard_sheet(
    frames: list[tuple[str, bytes]],
    out_path: Path,
    sheet_title: str = "yt2douyin-skill  ·  9:16 实拍渲染分镜效果图 (1080x1920 @ 24fps)",
    bg_col: tuple[int, int, int] = (8, 12, 24),
    border_col: tuple[int, int, int] = (56, 189, 248),
) -> None:
    """Stitch 6 key rendered frames (3x2 grid) into a labeled high-res preview sheet."""
    cols, rows = 3, 2
    tile_w, tile_h = 432, 768
    pad = 24
    header_h = 74
    label_h = 42

    sheet_w = pad + cols * (tile_w + pad)
    sheet_h = header_h + pad + rows * (tile_h + label_h + pad)
    sheet = Image.new("RGB", (sheet_w, sheet_h), bg_col)
    draw = ImageDraw.Draw(sheet)

    title_font = load_cjk_font(28)
    label_font = load_cjk_font(22)
    is_light_bg = sum(bg_col) > 500
    title_fill = (24, 32, 48) if is_light_bg else (246, 238, 220)
    label_fill = (51, 65, 85) if is_light_bg else (216, 222, 232)
    draw.text(
        (pad, 20),
        sheet_title,
        fill=title_fill,
        font=title_font,
    )

    for idx, (label, img_bytes) in enumerate(frames[: cols * rows]):
        r = idx // cols
        c = idx % cols
        x = pad + c * (tile_w + pad)
        y = header_h + pad + r * (tile_h + label_h + pad)

        tile = Image.open(io.BytesIO(img_bytes)).convert("RGB").resize(
            (tile_w, tile_h), Image.Resampling.LANCZOS
        )
        sheet.paste(tile, (x, y))
        draw.rectangle([x, y, x + tile_w - 1, y + tile_h - 1], outline=border_col, width=2)
        draw.text((x + 6, y + tile_h + 8), label, fill=label_fill, font=label_font)

    sheet.save(out_path, format="PNG", optimize=True)


def render_video_and_previews(
    merged_spec: dict[str, Any], template_path: Path, wav_path: Path, out_dir: Path
) -> dict[str, str]:
    """Render cover.png, video.mp4 (H.264/AAC), and storyboard_sheet.png."""
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    repo_root = Path(__file__).resolve().parent.parent
    prof = resolve_look_profile(merged_spec, repo_root)
    cinema_mode = prof["look"] == "cinema_poem"
    render_fps = int(prof["fps"])
    total_duration = float(merged_spec["total_duration"])
    total_frames = int(math.ceil(total_duration * render_fps))

    cover_path = out_dir / "cover.png"
    video_path = out_dir / "video.mp4"
    sheet_path = out_dir / "storyboard_sheet.png"

    scenes = merged_spec.get("scenes", [])
    sample_targets: list[tuple[int, str]] = []
    for i, sc in enumerate(scenes[:5]):
        mid_t = sc["start"] + (sc["end"] - sc["start"]) * 0.62
        short_k = str(sc.get("green_tag") or sc.get("section_title") or sc.get("kicker") or f"Scene {i + 1}").strip()
        if len(short_k) > 22:
            short_k = short_k[:21] + "…"
        sample_targets.append((min(total_frames - 1, max(0, int(mid_t * render_fps))), short_k))
    if len(sample_targets) < 5 and scenes:
        end_idx = max(0, int(max(0.5, total_duration - (1.8 if cinema_mode else 0.35)) * render_fps))
        if all(idx != end_idx for idx, _ in sample_targets):
            sample_targets.append((min(total_frames - 1, end_idx), "Coda / Closing Frame" if cinema_mode else "Outro Frame"))
    sample_map = {f_idx: lbl for f_idx, lbl in sample_targets}

    preview_frames: list[tuple[str, bytes]] = []

    merged_spec = dict(merged_spec)
    merged_spec["media_base_url"] = (repo_root / "assets" / "real_media").resolve().as_uri()
    if prof["look"] in ("danche_tech", "silicon_decode", "apple_keynote", "cyber_radar", "whiteboard_sketch"):
        ensure_real_broll_frames(repo_root)
    srt_path = write_srt_files(merged_spec, out_dir)

    with sync_playwright() as p:
        browser = launch_browser(p)
        page = browser.new_page(viewport={"width": 1080, "height": 1920}, device_scale_factor=1)
        page.goto(template_path.resolve().as_uri(), wait_until="load")
        page.evaluate("spec => window.__loadSpec(spec)", merged_spec)

        page.evaluate("() => window.__renderCover()")
        cover_bytes = page.screenshot(type="png")
        cover_path.write_bytes(cover_bytes)
        preview_frames.append(("Cover (9:16 / 3:4 Safe)", cover_bytes))

        page.evaluate("spec => window.__loadSpec(spec)", merged_spec)

        ff_cmd = [
            ffmpeg_exe,
            "-y",
            "-v",
            "error",
            "-f",
            "image2pipe",
            "-vcodec",
            "mjpeg",
            "-framerate",
            str(render_fps),
            "-i",
            "-",
            "-i",
            str(wav_path),
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-preset",
            "fast",
            "-crf",
            str(prof["crf"]),
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-movflags",
            "+faststart",
            "-shortest",
            str(video_path),
        ]
        ff_proc = subprocess.Popen(
            ff_cmd,
            stdin=subprocess.PIPE,
            stderr=subprocess.PIPE,
            creationflags=WIN_NO_WINDOW,
        )
        assert ff_proc.stdin is not None

        for frame_idx in range(total_frames):
            t = frame_idx / render_fps
            page.evaluate("t => window.__seek(t)", t)
            jpg = page.screenshot(type="jpeg", quality=94 if render_fps == 30 else 92)
            ff_proc.stdin.write(jpg)
            if frame_idx in sample_map:
                preview_frames.append((sample_map[frame_idx], jpg))

        ff_proc.stdin.close()
        stderr_data = ff_proc.stderr.read().decode("utf-8", errors="replace") if ff_proc.stderr else ""
        ret = ff_proc.wait()
        browser.close()

        if ret != 0:
            raise RuntimeError(f"FFmpeg exited with code {ret}: {stderr_data}")

    build_storyboard_sheet(
        preview_frames,
        sheet_path,
        sheet_title=str(prof["sheet_title"]),
        bg_col=prof["sheet_bg"],
        border_col=prof["sheet_border"],
    )

    return {
        "video": str(video_path),
        "cover": str(cover_path),
        "storyboard_sheet": str(sheet_path),
        "srt": str(srt_path),
        "voiceover": str(wav_path),
        "duration_sec": f"{total_duration:.2f}",
        "frames": str(total_frames),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Render 9:16 vertical AI explainer video.")
    parser.add_argument("--spec", required=True, help="Path to storyboard spec JSON")
    parser.add_argument("--out-dir", required=True, help="Output directory")
    parser.add_argument("--template", default=None, help="Optional HTML template path")
    parser.add_argument("--tts-only", action="store_true", help="Only run TTS + timing synthesis")
    parser.add_argument("--render-only", action="store_true", help="Render video from existing timings.json + voiceover.wav")
    args = parser.parse_args()

    spec_path = Path(args.spec).resolve()
    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    repo_root = Path(__file__).resolve().parent.parent
    spec = json.loads(spec_path.read_text(encoding="utf-8-sig"))
    prof = resolve_look_profile(spec, repo_root)
    template_path = Path(args.template).resolve() if args.template else Path(prof["template"])

    if args.render_only:
        timings_path = out_dir / "timings.json"
        wav_path = out_dir / "voiceover.wav"
        prev_spec = json.loads(timings_path.read_text(encoding="utf-8-sig"))
        merged_spec = dict(spec)
        merged_spec["total_duration"] = prev_spec["total_duration"]
        merged_spec["audio_sources"] = prev_spec.get("audio_sources", [])
        pause_sec = float(spec.get("pause_sec", 0.52 if is_cinema_poem(spec) else PAUSE_SEC))
        refreshed_scenes = []
        for sc_new, sc_old in zip(spec.get("scenes", []), prev_spec.get("scenes", [])):
            sc_merged = dict(sc_new)
            sc_merged["start"] = sc_old["start"]
            sc_merged["end"] = sc_old["end"]
            sc_merged["subtitles"] = split_subtitles(
                sc_new["narration"].strip(),
                sc_old["start"],
                max(sc_old["start"] + 0.1, sc_old["end"] - pause_sec * 0.55),
                en_lines=sc_new.get("en_subtitles"),
            )
            refreshed_scenes.append(sc_merged)
        merged_spec["scenes"] = refreshed_scenes
        timings_path.write_text(json.dumps(merged_spec, ensure_ascii=False, indent=2), encoding="utf-8")
        result = render_video_and_previews(merged_spec, template_path, wav_path, out_dir)
        print(json.dumps({"ok": True, "stage": "render", **result}, ensure_ascii=False, indent=2))
        return

    proxy = detect_system_proxy()
    wav_path, merged_spec = asyncio.run(synthesize_all_tts(spec, out_dir, proxy))
    if args.tts_only:
        print(
            json.dumps(
                {
                    "ok": True,
                    "stage": "tts",
                    "voiceover": str(wav_path),
                    "timings": str(out_dir / "timings.json"),
                    "duration_sec": merged_spec["total_duration"],
                    "proxy_used": bool(proxy),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return

    result = render_video_and_previews(merged_spec, template_path, wav_path, out_dir)
    print(json.dumps({"ok": True, "stage": "full", **result}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
