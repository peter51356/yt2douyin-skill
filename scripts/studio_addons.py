#!/usr/bin/env python3
"""
Modular compliant creator workbench addons for yt2douyin-skill Web Studio.

Learns and distills the highest-value, 100%-compliant capabilities from:
- `alchaincyf/huashu-douyin-kit` (Douyin share-link resolver, works interaction review,
  daily snapshot diff, Excel CSV export, favorites mirror portrait, 6-step viral breakdown)
- `3441293738/creatorhub` (Multi-account official `DOUYIN_OPEN_CLI_AUTH_DIR` isolation,
  24h token countdown, custom real-human voice library, remix copy recipes, 5-platform matrix pack)

Zero reverse engineering, zero private credentials committed, pure Python stdlib.
"""

from __future__ import annotations

import csv
import datetime as dt
import io
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path
from typing import Any, Callable

WIN_NO_WINDOW = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
HASHTAG_RE = re.compile(r"#([^\s#@]{1,24})")
AI_CLICHE_WORDS = [
    "炸翻了",
    "王炸",
    "黑科技",
    "降维打击",
    "史诗级",
    "第一招",
    "第二招",
    "第三招",
    "最狠的是",
    "总而言之",
    "不仅如此",
    "让我们一起来看看",
    "颠覆认知",
    "一夜变天",
    "震撼发布",
]

# Verified real on-camera Chinese tech creators (studio mic talking-head presets)
VOICE_PRESETS: list[dict[str, Any]] = [
    {
        "id": "danche_shezhang",
        "label": "🔧 单车酒吧搞机社 · 社长原声",
        "uploader": "单车酒吧搞机社",
        "url": "https://www.youtube.com/watch?v=RVgx9Ys73w8",
        "start_sec": 46,
        "duration_sec": 9,
        "note": "硬核装机/本地大模型部署接地气实测口吻，无播音腔",
    },
    {
        "id": "westmere_lengyue",
        "label": "🔬 WestmereX丶冷月 · 硅芯解骇原声",
        "uploader": "WestmereX丶冷月",
        "url": "https://www.bilibili.com/video/BV1mikpzNER8/",
        "start_sec": 4,
        "duration_sec": 9,
        "note": "沉稳硬核芯片架构纪实解说，适合深度学习/算力演进",
    },
    {
        "id": "ak_studio",
        "label": "⚡ 电丸科技AK · 录音棚干音",
        "uploader": "电丸科技AK",
        "url": "https://www.youtube.com/watch?v=6gNFPUHdkOw",
        "start_sec": 90,
        "duration_sec": 9,
        "note": "真人出镜 + 悬臂电容麦直录，几乎零底噪无BGM",
    },
    {
        "id": "zhongwenze_talk",
        "label": "📱 钟文泽 · 数码口播",
        "uploader": "钟文泽",
        "url": "https://www.youtube.com/watch?v=kRK732DEQdg",
        "start_sec": 45,
        "duration_sec": 9,
        "note": "真人出镜单口评测，语速干脆明快",
    },
    {
        "id": "geekerwan_gpu",
        "label": "🎮 极客湾 · 硬核显卡评测",
        "uploader": "极客湾Geekerwan",
        "url": "https://www.youtube.com/watch?v=zsOCI4zEE-c",
        "start_sec": 55,
        "duration_sec": 9,
        "note": "真人硬件评测口吻，适合算力/显卡跑分选题",
    },
]

# Built-in minimalist Shorts copy recipes (creatorhub Remix Recipe style)
REMIX_RECIPES: list[dict[str, Any]] = [
    {
        "id": "v6_yt_4090_gap",
        "name": "🔥 新版 V6 · 反杀油管4090 + 560亿隐藏词表 (~25s)",
        "tag": "抖音零覆盖信息差 · 强剧情反杀",
        "scenes": [
            {
                "id": "hook",
                "type": "punch_split",
                "kicker": "01 · 油管 12 万播实测对比",
                "myth": "❌ 油管 RTX 4090 实测：仅 90 tok/s",
                "hero": "220 tok/s",
                "badge": "我外接老 3080 20G 直接反杀 2.4 倍",
                "narration": "油管刚火的实测看了吗？老外拿一万六的 4090 跑千问4，每秒才 90 个字。",
                "tts_text": "油管刚火的实测看了吗？老外拿一万六的四零九零跑千问四，每秒才九十个字。",
                "highlights": ["4090", "千问4", "90"],
            },
            {
                "id": "secret",
                "type": "versus_pill",
                "kicker": "02 · 全网没讲透的 560 亿秘密",
                "bad_title": "❌ 传统硬塞 560 亿总权重",
                "bad_note": "暗藏 205 亿死记硬背词表 · 挤爆显存",
                "good_title": "✅ Strata 冷热彻底分家",
                "good_note": "38 亿热脑锁显存 · 205 亿词表扔内存",
                "narration": "全网都没说透：它表面叫 35B，拆开其实是 560 亿，藏了 205 亿死记硬背词表，硬塞显存必卡。",
                "tts_text": "全网都没说透，它表面叫三十五B，拆开其实是五百六十亿，藏了两百零五亿死记硬背词表，硬塞显存必卡。",
                "highlights": ["35B", "560 亿", "205 亿"],
            },
            {
                "id": "speeds",
                "type": "speed_gauges",
                "kicker": "03 · 6.6G 小水管真机反杀",
                "gauges": [
                    {
                        "label": "PREFILL 吞字峰值 (tok/s)",
                        "value": 3712,
                        "suffix": "",
                        "sub": "8 万字仅 21 秒 · 显存命中 99.6%",
                    },
                    {
                        "label": "DECODE 吐字反杀 (tok/s)",
                        "value": 220,
                        "prefix": "90 → ",
                        "suffix": "",
                        "sub": "老 3080 日常中位 124.3 · 完胜 4090",
                        "green": True,
                    },
                ],
                "narration": "我用 Strata 把词表扔内存、只锁热脑进老 3080：小水管照样吃字 3712，吐字飙到 220，反杀 4090 两倍多。",
                "tts_text": "我用 Strata 把词表扔内存，只锁热脑进老三零八零，小水管照样吃字三千七，吐字飙到二百二十，反杀四零九零两倍多。",
                "highlights": ["Strata", "3712", "220", "两倍多"],
            },
            {
                "id": "cmd",
                "type": "clean_cmd",
                "kicker": "04 · 三千块旧卡白嫖满血",
                "terminal_title": "strata 0.1.75 · 56B split-memory",
                "command": "strata --serve --pack smx3_xl --kv int8 --mtp-q4 all --spec 5",
                "outputs": [
                    '<span class="ok">[YT-4090]</span> Unsloth 4-bit: ~90 tok/s',
                    '<span class="ok">[MY-3080]</span> Strata Split: 124~220 tok/s (99.6% Hit)',
                ],
                "cta": "三千块旧卡反杀 4090 · <span>完整参数在评论区</span>",
                "narration": "三千块旧卡直接白嫖满血编程模型，这套冷热分流命令放评论区了。",
                "tts_text": "三千块旧卡直接白嫖满血编程模型，这套冷热分流命令放评论区了。",
                "highlights": ["三千块", "评论区"],
            },
        ],
    },
    {
        "id": "yt_fireship_jev",
        "name": "🌍 油管307万播 · 前OpenAI研究员删掉LLM语言 (~22s)",
        "tag": "抖音0命中纯海外爆款信息差",
        "scenes": [
            {
                "id": "hook",
                "type": "punch_split",
                "kicker": "01 · 油管 307 万播 AI 爆款",
                "myth": "❌ 大模型必须一个字一个字吐？",
                "hero": "删掉语言",
                "badge": "前 OpenAI 研究员做了不会说话的 Jev",
                "narration": "油管三百万播放的新闻：前 OpenAI 研究员做了一个大模型，第一步竟然是把「说话」功能彻底删了。",
                "tts_text": "油管三百万播放的新闻，前 OpenAI 研究员做了一个大模型，第一步竟然是把说话功能彻底删了。",
                "highlights": ["三百万", "OpenAI", "删了"],
            },
            {
                "id": "secret",
                "type": "versus_pill",
                "kicker": "02 · 为什么不让它写废话？",
                "bad_title": "❌ 传统 LLM 写长文",
                "bad_note": "90% 算力浪费在客套废话与编造幻觉",
                "good_title": "✅ TypeSafe AI · Jev",
                "good_note": "只输出强类型决策：是/否/分类/置信度",
                "narration": "写代码跑自动化根本不需要 AI 陪你寒暄。Jev 不吐自然语言，只直接吐出强类型判断和置信度。",
                "tts_text": "写代码跑自动化根本不需要AI陪你寒暄。Jev不吐自然语言，只直接吐出强类型判断和置信度。",
                "highlights": ["Jev", "强类型", "置信度"],
            },
            {
                "id": "speeds",
                "type": "speed_gauges",
                "kicker": "03 · 系统1 直觉决策收益",
                "gauges": [
                    {
                        "label": "文本幻觉率",
                        "value": 0,
                        "suffix": "%",
                        "sub": "禁止自由文本生成 · 杜绝格式崩溃",
                    },
                    {
                        "label": "推理成本压低",
                        "value": 10,
                        "prefix": "提速 ",
                        "suffix": "×",
                        "sub": "毫秒级风控/路由/意图分类",
                        "green": True,
                    },
                ],
                "narration": "不生成自由文本，结构化幻觉直接归零，速度和成本比传统聊天模型省出一大截。",
                "tts_text": "不生成自由文本，结构化幻觉直接归零，速度和成本比传统聊天模型省出一大截。",
                "highlights": ["归零", "省出一大截"],
            },
            {
                "id": "cmd",
                "type": "clean_cmd",
                "kicker": "04 · Agent 路由新思路",
                "terminal_title": "typesafe-ai · jev system-1",
                "command": "decision = jev.classify(event, schema=RiskEnum)",
                "outputs": [
                    '<span class="ok">[OUT]</span> RiskEnum.BLOCK (confidence=0.984)',
                    '<span class="ok">[LAT]</span> 18ms · 0 free-form tokens generated',
                ],
                "cta": "以后做 Agent 路由，<span>你还会拿聊天模型硬扛吗？</span>",
                "narration": "以后写自动化工作流，拿这种无语言小脑做路由，大概率才是真正落地的方向。",
                "tts_text": "以后写自动化工作流，拿这种无语言小脑做路由，大概率才是真正落地的方向。",
                "highlights": ["路由", "真正落地"],
            },
        ],
    },
    {
        "id": "option_b",
        "name": "方案 B · 玩家吐槽流 (~22s)",
        "tag": "推荐 · 最像真人随口聊",
        "scenes": [
            {
                "id": "hook",
                "type": "punch_split",
                "kicker": "01 · 别瞎升级显卡",
                "myth": "❌ 瞎劝换 RTX 5090？",
                "hero": "3080 20G",
                "badge": "外接 PCIe 带宽仅 6.6 GB/s",
                "narration": "别再听人瞎劝换 5090 了。我桌上这台小主机外接 3080 20G，小水管带宽才 6.6G。",
                "tts_text": "别再听人瞎劝换五零九零了。我桌上这台小主机外接三零八零二十G，小水管带宽才六点六G。",
                "highlights": ["5090", "3080 20G", "6.6G"],
            },
            {
                "id": "speeds",
                "type": "speed_gauges",
                "kicker": "02 · Strata 跑千问4 35B 实测",
                "gauges": [
                    {
                        "label": "PREFILL 吃字峰值 (tok/s)",
                        "value": 3712,
                        "suffix": "",
                        "sub": "8 万 Token 仅 21 秒 · 显存命中 99.6%",
                    },
                    {
                        "label": "DECODE 吐字峰值 (tok/s)",
                        "value": 220,
                        "prefix": "124 → ",
                        "suffix": "",
                        "sub": "1,786 次真实请求中位数 124.3",
                        "green": True,
                    },
                ],
                "narration": "用 Strata 跑刚出的千问4 35B：吃字飙到 3700，吐字稳在 124、最高 220。",
                "tts_text": "用 Strata 跑刚出的千问四 三十五B，吃字飙到三千七，吐字稳在一百二十四，最高二百二十。",
                "highlights": ["Strata", "3700", "124", "220"],
            },
            {
                "id": "pitfall",
                "type": "versus_pill",
                "kicker": "03 · 唯一避坑点",
                "bad_title": "❌ 旧版 DFlash2",
                "bad_note": "形状未适配千问 4 · 启动报错",
                "good_title": "✅ 原生 MTP Q4",
                "good_note": "仅占 347M 显存 · --spec 5 直接飞",
                "narration": "唯一要注意：别开旧版 DFlash2，直接用自带 MTP 就行。",
                "tts_text": "唯一要注意，别开旧版 DFlash2，直接用自带的 MTP 就行。",
                "highlights": ["DFlash2", "MTP"],
            },
            {
                "id": "cmd",
                "type": "clean_cmd",
                "kicker": "04 · 参数自取",
                "terminal_title": "strata 0.1.75 · port 8084",
                "command": "strata --serve --pack smx3_xl --kv int8 --mtp-q4 all --spec 5",
                "outputs": [
                    '<span class="ok">[HIT]</span> VRAM Expert Cache 99.6% | KV 99.93%',
                    '<span class="ok">[SPD]</span> PP 3712 tok/s | TG 124~220 tok/s',
                ],
                "cta": "完整 <span>8084 JSON 参数</span> 已放简介和评论区，自取",
                "narration": "参数放评论区了，直接抄作业。",
                "tts_text": "参数放评论区了，直接抄作业。",
                "highlights": ["评论区", "抄作业"],
            },
        ],
    },
    {
        "id": "option_a",
        "name": "方案 A · 极简反差流 (~19s)",
        "tag": "强反差 · 完播高",
        "scenes": [
            {
                "id": "hook",
                "type": "punch_split",
                "kicker": "01 · 6.6G 小水管实测",
                "myth": "❌ 外接带宽小必卡成 PPT？",
                "hero": "3080 20G",
                "badge": "外接 PCIe 带宽仅 6.6 GB/s",
                "narration": "外接一张老 3080 20G，通道带宽只有 6.6G，按理跑千问4 35B 必卡成 PPT。",
                "tts_text": "外接一张老三零八零二十G，通道带宽只有六点六G，按理跑千问四三十五B必卡成PPT。",
                "highlights": ["3080 20G", "6.6G", "PPT"],
            },
            {
                "id": "speeds",
                "type": "speed_gauges",
                "kicker": "02 · Strata 热专家锁显存",
                "gauges": [
                    {
                        "label": "PREFILL 8万字吞吐 (tok/s)",
                        "value": 3712,
                        "suffix": "",
                        "sub": "热专家显存命中 99.6% · 21 秒读完",
                    },
                    {
                        "label": "DECODE 实时吐字 (tok/s)",
                        "value": 220,
                        "prefix": "124 → ",
                        "suffix": "",
                        "sub": "1,786 次真实请求中位数 124.3",
                        "green": True,
                    },
                ],
                "narration": "但换上 Strata 把热专家钉死显存，命中率 99.6%，8 万字 21 秒吞完，日常 124 最高飙 220。",
                "tts_text": "但换上 Strata 把热专家钉死显存，命中率百分之九十九点六，八万字二十一秒吞完，日常一百二十四最高飙二百二十。",
                "highlights": ["99.6%", "124", "220"],
            },
            {
                "id": "pitfall",
                "type": "versus_pill",
                "kicker": "03 · 实测避坑",
                "bad_title": "❌ 旧版 DFlash2",
                "bad_note": "形状未适配 · 无法启动",
                "good_title": "✅ 原生 MTP Q4",
                "good_note": "347M 显存 · 丝滑加速",
                "narration": "避个坑，别挂旧版 DFlash2，开自带的 MTP 就稳了。",
                "tts_text": "避个坑，别挂旧版 DFlash2，开自带的 MTP 就稳了。",
                "highlights": ["DFlash2", "MTP"],
            },
            {
                "id": "cmd",
                "type": "clean_cmd",
                "kicker": "04 · 老卡满血配置",
                "terminal_title": "strata 0.1.75 · port 8084",
                "command": "strata --serve --pack smx3_xl --kv int8 --mtp-q4 all --spec 5",
                "outputs": [
                    '<span class="ok">[HIT]</span> VRAM Expert Cache 99.6% | KV 99.93%',
                    '<span class="ok">[SPD]</span> PP 3712 tok/s | TG 124~220 tok/s',
                ],
                "cta": "完整 <span>8084 JSON 配置单</span> 已放评论区",
                "narration": "谁说老卡跑不动新模型？配置单放下面了。",
                "tts_text": "谁说老卡跑不动新模型？配置单放下面了。",
                "highlights": ["老卡", "配置单"],
            },
        ],
    },
    {
        "id": "option_c",
        "name": "方案 C · Fireship 闪电暴击 (~17s)",
        "tag": "零废话 · 最快节奏",
        "scenes": [
            {
                "id": "hook",
                "type": "punch_split",
                "kicker": "01 · 极客硬核实测",
                "myth": "❌ 350 亿参数必须顶级卡？",
                "hero": "6.6 GB/s",
                "badge": "外接老 3080 20G 硬扛 Qwen4-35B",
                "narration": "6.6G 的外接小水管，硬塞 350 亿参数的千问4。",
                "tts_text": "六点六G的外接小水管，硬塞三百五十亿参数的千问四。",
                "highlights": ["6.6G", "350 亿", "千问4"],
            },
            {
                "id": "speeds",
                "type": "speed_gauges",
                "kicker": "02 · 99.6% 命中绕开慢内存",
                "gauges": [
                    {
                        "label": "PREFILL 吃字峰值 (tok/s)",
                        "value": 3712,
                        "suffix": "",
                        "sub": "99.6% 显存专家命中",
                    },
                    {
                        "label": "DECODE 吐字峰值 (tok/s)",
                        "value": 220,
                        "prefix": "124 → ",
                        "suffix": "",
                        "sub": "比人眼阅读快 10 倍",
                        "green": True,
                    },
                ],
                "narration": "靠 Strata 锁住 99.6% 显存命中，吃字 3712，吐字最高 220，比人看字快十倍。",
                "tts_text": "靠 Strata 锁住百分之九十九点六显存命中，吃字三千七百一十二，吐字最高二百二十，比人看字快十倍。",
                "highlights": ["99.6%", "3712", "220"],
            },
            {
                "id": "pitfall",
                "type": "versus_pill",
                "kicker": "03 · 启动避坑",
                "bad_title": "❌ 旧版 DFlash2",
                "bad_note": "形状报错直接退",
                "good_title": "✅ 原生 --mtp-q4 all",
                "good_note": "347M 显存直接起飞",
                "narration": "跳过报错的 DFlash2，直接开原生 MTP。",
                "tts_text": "跳过报错的 DFlash2，直接开原生 MTP。",
                "highlights": ["DFlash2", "MTP"],
            },
            {
                "id": "cmd",
                "type": "clean_cmd",
                "kicker": "04 · 一行命令起飞",
                "terminal_title": "strata 0.1.75 · port 8084",
                "command": "strata --serve --pack smx3_xl --kv int8 --mtp-q4 all --spec 5",
                "outputs": [
                    '<span class="ok">[HIT]</span> VRAM Expert Cache 99.6% | KV 99.93%',
                    '<span class="ok">[SPD]</span> PP 3712 tok/s | TG 124~220 tok/s',
                ],
                "cta": "一张 <span>20G 老 3080</span> 就够了 · 命令在简介",
                "narration": "一张 20G 老 3080 就够了，启动命令在简介。",
                "tts_text": "一张二十G老三零八零就够了，启动命令在简介。",
                "highlights": ["3080", "启动命令"],
            },
        ],
    },
]


def _detect_proxy() -> str | None:
    for env_key in ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy"):
        val = os.environ.get(env_key)
        if val:
            return val.strip()
    proxies = urllib.request.getproxies()
    return proxies.get("https") or proxies.get("http")


# ─── 1. Multi-Account Official CLI Isolation (creatorhub pattern) ───

def list_douyin_accounts(config_dir: Path) -> list[dict[str, Any]]:
    cfg_file = config_dir / "douyin_accounts.json"
    default_entry = {"id": "default", "label": "默认主号 (系统凭据)", "isolated": False}
    if not cfg_file.is_file():
        return [default_entry]
    try:
        items = json.loads(cfg_file.read_text(encoding="utf-8"))
        if not isinstance(items, list):
            return [default_entry]
        if not any(it.get("id") == "default" for it in items):
            items.insert(0, default_entry)
        return items
    except Exception:
        return [default_entry]


def create_douyin_account(config_dir: Path, label: str) -> dict[str, Any]:
    config_dir.mkdir(parents=True, exist_ok=True)
    accounts = list_douyin_accounts(config_dir)
    clean_label = label.strip()[:24] or f"矩阵号 #{len(accounts)}"
    slug = f"acc_{len(accounts)}_{int(dt.datetime.now().timestamp()) % 10000}"
    acc_dir = (config_dir / "douyin_accounts" / slug).resolve()
    acc_dir.mkdir(parents=True, exist_ok=True)
    entry = {"id": slug, "label": clean_label, "isolated": True}
    accounts.append(entry)
    (config_dir / "douyin_accounts.json").write_text(
        json.dumps(accounts, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return entry


def get_douyin_env(config_dir: Path, acc_id: str) -> dict[str, str]:
    env = dict(os.environ)
    # Force direct domestic IP for Douyin Open CLI (never route Douyin auth/API through overseas proxy)
    for k in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
        env.pop(k, None)
    env["NO_PROXY"] = "*"
    env["no_proxy"] = "*"
    if acc_id and acc_id != "default":
        acc_dir = (config_dir / "douyin_accounts" / re.sub(r"[^a-zA-Z0-9_-]", "", acc_id)).resolve()
        acc_dir.mkdir(parents=True, exist_ok=True)
        env["DOUYIN_OPEN_CLI_AUTH_DIR"] = str(acc_dir)
    else:
        env.pop("DOUYIN_OPEN_CLI_AUTH_DIR", None)
    return env


def enrich_auth_countdown(auth: dict[str, Any]) -> dict[str, Any]:
    out = dict(auth)
    exp = str(out.get("expires_at") or "").strip()
    if not exp or not out.get("logged_in"):
        out["remaining_text"] = "24h 扫码授权" if not out.get("logged_in") else "有效期内"
        return out
    try:
        iso = exp.replace("Z", "+00:00")
        target = dt.datetime.fromisoformat(iso)
        now = dt.datetime.now(target.tzinfo) if target.tzinfo else dt.datetime.now()
        delta_sec = int((target - now).total_seconds())
        if delta_sec <= 0:
            out["remaining_text"] = "已过期，请重扫"
        else:
            hrs, rem = divmod(delta_sec, 3600)
            mins = rem // 60
            out["remaining_text"] = f"剩余 {hrs}h {mins:02d}m"
    except Exception:
        out["remaining_text"] = "有效期内"
    return out


# ─── 2. Douyin Share Command & v.douyin.com Short-Link Resolver (huashu pattern) ───

def resolve_douyin_item_id(raw_input: str) -> str:
    """Resolve raw ID, web URL, or Douyin share text (`https://v.douyin.com/...`) to numeric item_id."""
    s = (raw_input or "").strip()
    if not s:
        return ""
    if re.fullmatch(r"\d{15,20}", s):
        return s

    patterns = (
        r"/(?:video|note|share/video|share/note)/(\d{15,20})",
        r"modal_id=(\d{15,20})",
        r"item_ids?=(\d{15,20})",
        r"\b(\d{18,20})\b",
    )
    for pat in patterns:
        m = re.search(pat, s)
        if m:
            return m.group(1)

    m_url = re.search(r"https?://[^\s，。！？\"'<>]+", s)
    if not m_url:
        return re.sub(r"\D", "", s) if len(re.sub(r"\D", "", s)) >= 15 else ""
    url = m_url.group(0)

    class _NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: ANN001
            return None

    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())
    for method in ("HEAD", "GET"):
        req = urllib.request.Request(url, method=method, headers={"User-Agent": "Mozilla/5.0"})
        loc = ""
        try:
            resp = opener.open(req, timeout=12)
            loc = resp.headers.get("Location", "") or resp.geturl()
        except urllib.error.HTTPError as exc:
            loc = exc.headers.get("Location", "") if exc.headers else ""
        except Exception:
            loc = ""
        if loc:
            for pat in patterns:
                m = re.search(pat, loc)
                if m:
                    return m.group(1)
    return ""


# ─── 3. Works Review, Snapshot Diff, CSV Export & Favorites Mirror (huashu works.py + mirror) ───

def unwrap_douyin_payload(parsed_out: dict[str, Any]) -> dict[str, Any]:
    """Unwrap official douyin-open-cli v1.0.12 double-nested `data.data` envelope."""
    d1 = parsed_out.get("data") if isinstance(parsed_out.get("data"), dict) else {}
    d2 = d1.get("data") if isinstance(d1.get("data"), dict) else d1
    return d2


def extract_douyin_items(parsed_out: dict[str, Any]) -> list[dict[str, Any]]:
    d = unwrap_douyin_payload(parsed_out)
    raw = (
        d.get("AwemeList")
        or d.get("Items")
        or d.get("list")
        or d.get("videos")
        or d.get("item_list")
        or d.get("VideoList")
        or []
    )
    return list(raw) if isinstance(raw, list) else []


def extract_douyin_text(parsed_out: dict[str, Any]) -> str:
    d1 = parsed_out.get("data") if isinstance(parsed_out.get("data"), dict) else {}
    d2 = unwrap_douyin_payload(parsed_out)
    return str(d2.get("high_quality_text") or d2.get("text") or d1.get("high_quality_text") or "").strip()


def normalize_douyin_item(w: dict[str, Any]) -> dict[str, Any]:
    """Normalize both douyin-open-cli v1.0.12 (`ItemInfo.{BaseInfo,StatisticsInfo,Images}`) and flat dicts."""
    info = w.get("ItemInfo") if isinstance(w.get("ItemInfo"), dict) else w
    base = info.get("BaseInfo") if isinstance(info.get("BaseInfo"), dict) else info
    stats = (
        info.get("StatisticsInfo")
        if isinstance(info.get("StatisticsInfo"), dict)
        else (info.get("statistics") if isinstance(info.get("statistics"), dict) else {})
    )
    wid = str(
        base.get("Id")
        or base.get("item_id")
        or base.get("aweme_id")
        or base.get("video_id")
        or base.get("id")
        or ""
    )
    item_title = str(base.get("ItemTitle") or base.get("title") or base.get("Title") or "").strip()
    desc = str(base.get("Desc") or base.get("desc") or item_title or "").strip()
    caption = str(base.get("Caption") or "").strip()
    full_desc = f"{desc} {caption}".strip()
    title = (item_title or desc.split("#")[0].strip() or desc or "(无标题)").replace("\n", " ")[:64]

    def _pick_int(*vals: Any) -> int:
        for v in vals:
            if v is not None:
                try:
                    return int(v)
                except (TypeError, ValueError):
                    pass
        return 0

    digg = _pick_int(stats.get("DiggCountI64"), stats.get("digg_count"), stats.get("DiggCount"), w.get("digg_count"), w.get("like_count"))
    comment = _pick_int(stats.get("CommentCountI64"), stats.get("comment_count"), stats.get("CommentCount"), w.get("comment_count"))
    share = _pick_int(stats.get("ShareCountI64"), stats.get("share_count"), stats.get("ShareCount"), w.get("share_count"))
    collect = _pick_int(stats.get("CollectCount"), stats.get("CollectCountI64"), stats.get("collect_count"), w.get("collect_count"))
    ct = _pick_int(base.get("CreateTime"), base.get("create_time"), w.get("create_time"))
    is_slides = bool(info.get("Images"))
    return {
        "id": wid,
        "title": title,
        "desc": desc,
        "full_desc": full_desc,
        "create_time": ct,
        "digg": digg,
        "comment": comment,
        "share": share,
        "collect": collect,
        "is_slides": is_slides,
        "media_type": "图文" if is_slides else "视频",
    }


def _extract_num(item: dict[str, Any], *keys: str) -> int:
    stats = item.get("statistics") if isinstance(item.get("statistics"), dict) else {}
    for k in keys:
        v = item.get(k)
        if v is None:
            v = stats.get(k)
        if v is not None:
            try:
                return int(v)
            except (TypeError, ValueError):
                pass
    return 0


def _classify_work(digg: int, comment: int, share: int, collect: int) -> str:
    if digg <= 0:
        return "冷启动期"
    if collect / digg >= 0.40:
        return "资料干货型"
    if comment / digg >= 0.06:
        return "争议讨论型"
    if share / digg >= 0.15:
        return "社交转发型"
    return "情绪共鸣型"


def analyze_works_and_mirror(
    videos: list[dict[str, Any]],
    favorites: list[dict[str, Any]],
    out_dir: Path,
    acc_id: str = "default",
) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    hour_counter: Counter[int] = Counter()
    tag_counter: Counter[str] = Counter()
    kind_counter: Counter[str] = Counter()

    for w in videos or []:
        nw = normalize_douyin_item(w)
        wid = nw["id"]
        desc = nw["full_desc"]
        title = nw["title"]
        digg = nw["digg"]
        comment = nw["comment"]
        share = nw["share"]
        collect = nw["collect"]
        ct = nw["create_time"]
        t_obj = dt.datetime.fromtimestamp(ct) if ct > 1_000_000_000 else None
        if t_obj:
            hour_counter[t_obj.hour] += 1
        tags = list(dict.fromkeys(HASHTAG_RE.findall(desc)))
        for tg in tags:
            tag_counter[tg] += 1
        k_label = _classify_work(digg, comment, share, collect)
        kind_counter[k_label] += 1
        rows.append(
            {
                "id": wid,
                "发布日期": t_obj.strftime("%Y-%m-%d") if t_obj else "",
                "发布时段": f"{t_obj.hour:02d}:00" if t_obj else "",
                "形态": nw["media_type"],
                "标题": title,
                "点赞": digg,
                "评论": comment,
                "分享": share,
                "收藏": collect,
                "藏赞比": round(collect / digg, 3) if digg else 0.0,
                "评赞比": round(comment / digg, 3) if digg else 0.0,
                "转赞比": round(share / digg, 3) if digg else 0.0,
                "内容分型": k_label,
                "话题": " ".join(f"#{tg}" for tg in tags[:6]),
            }
        )

    rows.sort(key=lambda r: (r["发布日期"], r["点赞"]), reverse=True)
    diggs = [r["点赞"] for r in rows]
    total_digg = sum(diggs)
    total_collect = sum(r["收藏"] for r in rows)

    # Snapshot diff (huashu works.py diff_snapshots)
    snap_dir = out_dir / "snapshots"
    snap_dir.mkdir(parents=True, exist_ok=True)
    safe_acc = re.sub(r"[^a-zA-Z0-9_-]", "", acc_id) or "default"
    latest_snap = snap_dir / f"{safe_acc}_latest.json"
    diff_info: dict[str, Any] = {"has_prev": False, "digg_delta": 0, "collect_delta": 0, "prev_date": None}
    if latest_snap.is_file():
        try:
            prev = json.loads(latest_snap.read_text(encoding="utf-8"))
            diff_info = {
                "has_prev": True,
                "prev_date": prev.get("date"),
                "digg_delta": total_digg - int(prev.get("total_digg", 0)),
                "collect_delta": total_collect - int(prev.get("total_collect", 0)),
            }
        except Exception:
            pass
    today_str = dt.date.today().isoformat()
    snap_payload = {
        "date": today_str,
        "count": len(rows),
        "total_digg": total_digg,
        "total_collect": total_collect,
        "rows": rows,
    }
    (snap_dir / f"{safe_acc}_{today_str}.json").write_text(
        json.dumps(snap_payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    latest_snap.write_text(json.dumps(snap_payload, ensure_ascii=False, indent=2), encoding="utf-8")

    # Favorites mirror portrait (huashu 照妖镜合规版 — based on user favorites)
    fav_tags: Counter[str] = Counter()
    fav_authors: Counter[str] = Counter()
    fav_titles: list[str] = []
    for fav in favorites or []:
        nf = normalize_douyin_item(fav)
        if nf["title"] and nf["title"] != "(无标题)":
            fav_titles.append(nf["title"])
        for tg in list(dict.fromkeys(HASHTAG_RE.findall(nf["full_desc"]))):
            fav_tags[tg] += 1
        auth = fav.get("author") if isinstance(fav.get("author"), dict) else {}
        nick = str(auth.get("nickname") or fav.get("author_name") or "").strip()
        if nick:
            fav_authors[nick] += 1

    top_works = sorted(rows, key=lambda r: r["点赞"], reverse=True)[:3]
    best_hour = f"{hour_counter.most_common(1)[0][0]:02d}:00" if hour_counter else "--"

    # Multi-snapshot historical trend series (up to last 12 daily snapshots)
    trend_series: list[dict[str, Any]] = []
    for sp in sorted(snap_dir.glob(f"{safe_acc}_20*.json"))[-12:]:
        try:
            sd = json.loads(sp.read_text(encoding="utf-8"))
            trend_series.append(
                {
                    "date": str(sd.get("date") or sp.stem.split("_")[-1]),
                    "total_digg": int(sd.get("total_digg", 0)),
                    "total_collect": int(sd.get("total_collect", 0)),
                    "count": int(sd.get("count", 0)),
                }
            )
        except Exception:
            continue

    # Works health alerts (0-digg cold works or <25% median works)
    med_digg = int(statistics.median(diggs)) if diggs else 0
    health_alerts: list[dict[str, Any]] = []
    for r in rows:
        d_val = int(r.get("点赞", 0))
        if d_val == 0:
            health_alerts.append(
                {
                    "id": str(r.get("id") or ""),
                    "title": str(r.get("标题") or ""),
                    "digg": d_val,
                    "level": "zero",
                    "reason": "0 赞冷启动预警 · 建议检查前 3 秒画面抓力并用实拍 B-Roll + 强反差钩子重制",
                }
            )
        elif len(rows) >= 3 and med_digg >= 4 and d_val < max(2, int(med_digg * 0.25)):
            health_alerts.append(
                {
                    "id": str(r.get("id") or ""),
                    "title": str(r.get("标题") or ""),
                    "digg": d_val,
                    "level": "low",
                    "reason": f"点赞明显低于账号中位值 ({med_digg}) · 建议删减前戏并强化数字对比",
                }
            )

    return {
        "ok": True,
        "date": today_str,
        "total_works": len(rows),
        "total_digg": total_digg,
        "total_collect": total_collect,
        "median_digg": med_digg,
        "mean_digg": round(statistics.mean(diggs), 1) if diggs else 0.0,
        "best_hour": best_hour,
        "kind_dist": dict(kind_counter),
        "top_tags": [f"#{k}({v})" for k, v in tag_counter.most_common(8)],
        "top_works": top_works,
        "snapshot_diff": diff_info,
        "trend_series": trend_series,
        "health_alerts": health_alerts[:8],
        "mirror": {
            "favorites_count": len(favorites or []),
            "interest_tags": [f"#{k}({v})" for k, v in fav_tags.most_common(8)],
            "top_creators": [f"{k}({v})" for k, v in fav_authors.most_common(5)],
            "sample_titles": fav_titles[:6],
        },
        "rows": rows,
    }


def export_works_csv_bytes(out_dir: Path, acc_id: str = "default") -> bytes:
    safe_acc = re.sub(r"[^a-zA-Z0-9_-]", "", acc_id) or "default"
    latest_snap = out_dir / "snapshots" / f"{safe_acc}_latest.json"
    rows: list[dict[str, Any]] = []
    if latest_snap.is_file():
        try:
            rows = json.loads(latest_snap.read_text(encoding="utf-8")).get("rows", [])
        except Exception:
            rows = []
    buf = io.StringIO()
    fields = ["id", "发布日期", "发布时段", "形态", "标题", "点赞", "评论", "分享", "收藏", "藏赞比", "评赞比", "转赞比", "内容分型", "话题"]
    writer = csv.DictWriter(buf, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    for r in rows:
        writer.writerow(r)
    return buf.getvalue().encode("utf-8-sig")


# ─── 4. 6-Step Viral Breakdown, 5D 0-100 Score & 1-Click Remix Compiler ───


def score_viral_opportunity(
    transcript: str,
    first_3s: str,
    anchors: list[str],
    cliches_hit: list[str],
    char_count: int,
) -> dict[str, Any]:
    """Compute a deterministic 0-100 5-dimension short-video opportunity & script score."""
    if re.search(r"别再|不要|千万别|居然|居然能|错|坑|骗|反杀|删掉|撑死|饿死", first_3s):
        hook_power = 20
    elif re.search(r"\d+", first_3s):
        hook_power = 18
    elif re.search(r"为什么|怎么|吗|？|\?", first_3s):
        hook_power = 15
    else:
        hook_power = 10

    info_density = min(20, 6 + len(anchors) * 2)
    if 75 <= char_count <= 170:
        pace_fit = 20
    elif 45 <= char_count <= 260:
        pace_fit = 16
    else:
        pace_fit = 11

    human_tone = max(6, 20 - len(cliches_hit) * 4)
    has_save_cue = bool(re.search(r"参数|命令|避坑|配置|对比|实测|架构|延迟|显存|代码|工具|链接|评论区", transcript))
    save_value = 19 if has_save_cue else 12

    total = max(0, min(100, hook_power + info_density + pace_fit + human_tone + save_value))
    if total >= 80:
        grade = "🟢 高潜爆款胚子（可直接冲）"
    elif total >= 65:
        grade = "🟡 潜力良好（强化前3秒反差即可）"
    else:
        grade = "🟠 建议重写前3秒与数据锚点"
    return {
        "total": total,
        "grade": grade,
        "dimensions": {
            "hook_power": hook_power,
            "info_density": info_density,
            "pace_fit": pace_fit,
            "human_tone": human_tone,
            "save_value": save_value,
        },
    }


def breakdown_source(
    source: str,
    pasted_text: str = "",
    run_dy_text_fn: Callable[[str], tuple[bool, str]] | None = None,
    offline_asr_fn: Callable[[str], dict[str, Any]] | None = None,
    target_look: str = "danche_tech",
) -> dict[str, Any]:
    src = (source or "").strip()
    transcript = (pasted_text or "").strip()
    srt_text = ""
    voice_sampled: dict[str, Any] | None = None
    meta: dict[str, Any] = {"platform": "text", "title": "粘贴口播稿拆解", "uploader": "", "duration_sec": 0}

    is_yt = bool(src and ("youtube.com" in src or "youtu.be" in src))
    is_bili = bool(src and ("bilibili.com" in src or "b23.tv" in src))
    is_dy = bool(src and ("douyin.com" in src or "iesdouyin.com" in src or re.search(r"\d{15,20}", src)))
    is_local = bool(src and Path(src).is_file())

    if is_yt:
        meta["platform"] = "youtube"
        proxy = _detect_proxy()
        py_exe = sys.executable.replace("pythonw.exe", "python.exe")
        if not Path(py_exe).is_file():
            py_exe = sys.executable
        cmd = [py_exe, "-m", "yt_dlp", "--no-playlist", "--no-warnings", "--dump-single-json", "--no-download"]
        if proxy:
            cmd += ["--proxy", proxy]
        cmd.append(src)
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=35,
                creationflags=WIN_NO_WINDOW,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                info = json.loads(proc.stdout)
                meta["title"] = info.get("title") or ""
                meta["uploader"] = info.get("uploader") or ""
                meta["duration_sec"] = int(info.get("duration") or 0)
                meta["views"] = int(info.get("view_count") or 0)
        except Exception as exc:
            meta["fetch_note"] = f"YouTube 元数据拉取异常: {exc}"
    elif is_bili:
        meta["platform"] = "bilibili"
        meta["title"] = "B站对标视频"
    elif is_local:
        meta["platform"] = "local"
        meta["title"] = Path(src).stem
    elif is_dy:
        meta["platform"] = "douyin"
        item_id = resolve_douyin_item_id(src)
        meta["item_id"] = item_id
        meta["title"] = f"抖音作品 {item_id or '(未识别 ID)'}"
        if item_id and not transcript and run_dy_text_fn is not None:
            ok, txt = run_dy_text_fn(item_id)
            if ok and txt:
                transcript = txt
                meta["transcript_source"] = "douyin_open_cli"
            else:
                meta["fetch_note"] = txt or "官方 CLI video text 仅支持提取已授权本人作品"

    # Automatic offline ASR fallback for Bilibili / YouTube / local file / non-owned Douyin videos (28001007)
    if src and not transcript and offline_asr_fn is not None and (is_yt or is_bili or is_dy or is_local):
        asr_res = offline_asr_fn(src)
        if asr_res.get("title"):
            meta["title"] = str(asr_res["title"])
        if asr_res.get("uploader"):
            meta["uploader"] = str(asr_res["uploader"])
        if asr_res.get("duration_sec"):
            meta["duration_sec"] = asr_res["duration_sec"]
        if asr_res.get("voice_sampled"):
            voice_sampled = asr_res["voice_sampled"]
        if asr_res.get("ok") and asr_res.get("transcript"):
            transcript = str(asr_res["transcript"]).strip()
            srt_text = str(asr_res.get("srt_text") or "")
            meta["transcript_source"] = "offline_asr"
        elif asr_res.get("error"):
            meta["fetch_note"] = str(asr_res["error"])

    if not transcript:
        return {
            "ok": False,
            "meta": meta,
            "error": meta.get("fetch_note") or "请输入 YouTube / B站 / 抖音链接、本地视频路径，或直接粘贴一段对标口播文案。",
        }

    # Split into clauses/sentences
    clauses = [c.strip() for c in re.split(r"[。！？!?;\n]+", transcript) if c.strip()]
    first_3s = clauses[0][:42] if clauses else transcript[:42]
    char_count = len(re.sub(r"\s+", "", transcript))
    est_sec = round(max(4.0, char_count / 4.8), 1)
    avg_clause = round(char_count / max(1, len(clauses)), 1)

    if re.search(r"别再|不要|千万别|居然|居然能|错|坑|骗|反杀|删掉|撑死|饿死", first_3s):
        hook_type = "反常识否定 / 避坑暴击（高完播）"
    elif re.search(r"\d+", first_3s):
        hook_type = "硬核数字冲击（极客/评测首选）"
    elif re.search(r"为什么|怎么|吗|？|\?", first_3s):
        hook_type = "痛点悬念发问"
    else:
        hook_type = "平铺直叙（建议改写为数字反差或否定句开头）"

    anchors = re.findall(
        r"\b\d+(?:\.\d+)?(?:\s*(?:GB/s|GB|TB|G|B|K|M|W|万|亿|%|倍|秒|s|ms|tok/s|FPS|Hz|元|美元|\$))?\b|[A-Z][A-Za-z0-9._-]{2,16}",
        transcript,
    )
    uniq_anchors: list[str] = []
    for a in anchors:
        if a not in uniq_anchors:
            uniq_anchors.append(a)
        if len(uniq_anchors) >= 10:
            break

    cliches_hit = [w for w in AI_CLICHE_WORDS if w in transcript]
    cta_line = clauses[-1][:42] if len(clauses) >= 2 else "完整参数和命令已放评论区，自取。"
    pace_verdict = (
        "节奏极佳（适合 18-35s 黄金完播）"
        if char_count <= 165
        else ("中等偏长（建议精简至 120 字以内打 4 拍快节奏）" if char_count <= 280 else "偏冗长（建议只留 1 个核心数字+1 个避坑重写）")
    )
    opp_score = score_viral_opportunity(transcript, first_3s, uniq_anchors, cliches_hit, char_count)

    # Compile a 4-beat remix draft tailored to target_look
    s0 = clauses[0][:44] if len(clauses) > 0 else first_3s
    s1 = clauses[1][:46] if len(clauses) > 1 else "核心架构拆开看，底层瓶瓶颈并不在传统堆料上。"
    s2 = clauses[2][:44] if len(clauses) > 2 else "真机实测数据直接拉开数量级差距，省下大笔算力预算。"
    s3 = cta_line if len(cta_line) <= 36 else "完整配置和实测命令我放评论区了，直接抄作业。"
    eff_look = target_look if target_look in {x["id"] for x in LOOK_OPTIONS} else "danche_tech"

    if eff_look == "danche_tech":
        remix_scenes = [
            {
                "id": "wechat",
                "type": "wechat_hook",
                "green_tag": "装机群实情",
                "right_note": (meta.get("title") or "硬核实测避坑")[:18],
                "bubbles": [s0[:20], "传统方案真的非堆顶级旗舰不可吗？", "实测完这组数据直接打破滤镜"],
                "reply": f"实测反杀！{uniq_anchors[0] if uniq_anchors else '真机实测'}直接拉满",
                "verdict": "先看架构拆解，别再盲目交智商税",
                "narration": s0,
                "tts_text": s0,
            },
            {
                "id": "pcb",
                "type": "pcb_anatomy",
                "green_tag": "架构拆解",
                "right_note": "冷热分流 · 核心瓶颈",
                "good_title": "高频核心锁显存",
                "hot_badge": "VRAM 显存锁死",
                "good_note": s1[:30],
                "bad_title": "冷权重卸载内存",
                "cold_badge": "DDR5 内存卸载",
                "bad_note": "避开显存墙与带宽瓶颈，老卡也能满血",
                "big_formula": f"{uniq_anchors[0] if uniq_anchors else '3.8B'} <span>+ SPLIT</span>",
                "formula_sub": "拆透底层结构 · 必须冷热分流",
                "narration": s1,
                "tts_text": s1,
            },
            {
                "id": "pk",
                "type": "gpu_pk",
                "green_tag": "真机实测PK",
                "right_note": "同模型真机实测对照",
                "left_gpu": "传统常规方案",
                "right_gpu": "优化架构方案",
                "left_arch": "传统全塞显存",
                "right_arch": "冷热分层加速",
                "left_price": "高门槛",
                "right_price": "低成本",
                "left_val": 90,
                "right_val": 220,
                "speed_unit": "tok/s",
                "banner_text": s2[:32],
                "banner_pill": "+144% 反杀",
                "narration": s2,
                "tts_text": s2,
            },
            {
                "id": "cta",
                "type": "checklist_cta",
                "green_tag": "避坑三条铁律",
                "right_note": "该省省 · 该花花",
                "terminal_title": "yt2douyin · remix cli",
                "command": "strata --serve --pack smx3_xl --kv int8 --mtp-q4 all --spec 5",
                "rules": [s0[:24], s1[:24], s2[:24]],
                "cta": "搞技术实测，<span>撑死懂架构的，饿死只会堆料的</span>",
                "narration": s3,
                "tts_text": s3,
            },
        ]
    elif eff_look == "silicon_decode":
        remix_scenes = [
            {
                "id": "chronicle",
                "type": "chronicle_3d",
                "section_title": "架构原点",
                "year": "2026",
                "hero": (uniq_anchors[0] if uniq_anchors else "底层重构")[:8],
                "badge": (meta.get("uploader") or "硅芯解骇 · ARCHITECTURE DECODE")[:26],
                "myth": s0,
                "narration": s0,
                "tts_text": s0,
            },
            {
                "id": "duel",
                "type": "hardware_duel",
                "section_title": "双范式架构对照",
                "bad_title": "传统串行范式",
                "left_metric": "高延迟",
                "bad_note": "算力浪费在冗余步骤与脆弱拼接",
                "good_title": "新代并行架构",
                "right_metric": uniq_anchors[0] if uniq_anchors else "100×",
                "good_note": s1[:34],
                "narration": s1,
                "tts_text": s1,
            },
            {
                "id": "matrix",
                "type": "matrix_mac",
                "section_title": "单次矩阵前向演算",
                "gauges": [
                    {"label": "CORE METRIC A", "value": 70, "suffix": " ms", "sub": s2[:22]},
                    {"label": "ERROR RATE", "value": 0, "suffix": ".0%", "sub": "底层架构强约束"},
                ],
                "narration": s2,
                "tts_text": s2,
            },
            {
                "id": "die",
                "type": "die_anatomy",
                "section_title": "核心结论 · 架构终局",
                "command": "res = model.run(context, strict=True)",
                "outputs": [
                    '<span class="ok">[VERIFIED]</span> Real benchmark & transcript breakdown ready',
                    '<span class="ok">[SILICON] </span> Zero bloat · deterministic output',
                ],
                "cta": f"看透底层算力演进 · <span>{s3[:18]}</span>",
                "narration": s3,
                "tts_text": s3,
            },
        ]
    else:
        remix_scenes = [
            {
                "id": "hook",
                "type": "punch_split",
                "kicker": "01 · 黄金前3秒反差",
                "myth": "传统误区 / 盲目堆料",
                "hero": uniq_anchors[0] if uniq_anchors else "硬核实测",
                "badge": (meta.get("title") or "真机实测破题")[:22],
                "narration": s0,
                "tts_text": s0,
                "highlights": uniq_anchors[:3] or ["实测"],
            },
            {
                "id": "speeds",
                "type": "speed_gauges",
                "kicker": "02 · 核心数据锚点",
                "gauges": [
                    {"label": "核心指标 A", "value": 3712, "suffix": "", "sub": s1[:24]},
                    {"label": "核心指标 B", "value": 220, "prefix": "峰值 ", "suffix": "", "sub": "真机实测核验", "green": True},
                ],
                "narration": s1,
                "tts_text": s1,
                "highlights": uniq_anchors[1:4] or ["实测"],
            },
            {
                "id": "pitfall",
                "type": "versus_pill",
                "kicker": "03 · 实测避坑对比",
                "bad_title": "常见踩坑做法",
                "bad_note": "直接照搬容易报错或掉速",
                "good_title": "推荐原生方案",
                "good_note": s2[:24],
                "narration": s2,
                "tts_text": s2,
                "highlights": uniq_anchors[2:4] or ["避坑"],
            },
            {
                "id": "cmd",
                "type": "clean_cmd",
                "kicker": "04 · 参数与结论自取",
                "terminal_title": "yt2douyin · remix draft",
                "command": "strata --serve --pack smx3_xl --kv int8 --mtp-q4 all --spec 5",
                "outputs": [
                    '<span class="ok">[OK]</span> 已提炼核心数据与避坑结论',
                    '<span class="ok">[CTA]</span> 完整参数放简介与评论区自取',
                ],
                "cta": "完整参数已放简介和评论区，自取",
                "narration": s3,
                "tts_text": s3,
                "highlights": ["评论区", "自取"],
            },
        ]

    return {
        "ok": True,
        "meta": meta,
        "transcript": transcript,
        "srt_text": srt_text,
        "voice_sampled": voice_sampled,
        "opportunity_score": opp_score,
        "target_look": eff_look,
        "steps": {
            "1_hook": {"type": hook_type, "first_3s": first_3s},
            "2_pace": {
                "char_count": char_count,
                "est_sec": est_sec,
                "avg_clause_chars": avg_clause,
                "verdict": pace_verdict,
                "ai_cliches": cliches_hit,
            },
            "3_anchors": uniq_anchors,
            "4_contrast": f"前3秒抛反差「{first_3s[:20]}」，中段用实测数据锚定可信度，后段给单一避坑点",
            "5_cta": cta_line,
            "6_advice": (
                "检测到营销号 AI 味词汇：" + "、".join(cliches_hit) + "，建议全部删掉改口语。"
                if cliches_hit
                else "无明显 AI 营销词，可直接按所选视觉风格一键生成新视频素材。"
            ),
        },
        "remix_scenes": remix_scenes,
    }


# ─── 5. Voice Library & 5-Platform Matrix Copy Pack (creatorhub remix + matrix) ───

def list_voice_profiles(out_dir: Path) -> list[dict[str, Any]]:
    lib = out_dir / "voice_library"
    if not lib.is_dir():
        return []
    out: list[dict[str, Any]] = []
    for folder in sorted(lib.iterdir()):
        if not folder.is_dir():
            continue
        wav = folder / "ref_voice.wav"
        meta_p = folder / "ref_voice.json"
        if not wav.is_file():
            continue
        meta: dict[str, Any] = {}
        if meta_p.is_file():
            try:
                meta = json.loads(meta_p.read_text(encoding="utf-8"))
            except Exception:
                meta = {}
        out.append(
            {
                "id": folder.name,
                "label": meta.get("profile_label") or meta.get("uploader") or folder.name,
                "uploader": meta.get("uploader") or "",
                "title": meta.get("title") or "",
                "duration_sec": meta.get("duration_sec") or 0,
                "has_frame": (folder / "ref_voice_frame.jpg").is_file(),
                "ref_text": meta.get("ref_text") or "",
            }
        )
    return out


def save_current_voice_to_library(out_dir: Path, slug: str, label: str = "") -> dict[str, Any]:
    ref_wav = out_dir / "ref_voice.wav"
    if not ref_wav.is_file():
        raise FileNotFoundError("当前还没有采集 ref_voice.wav")
    safe_slug = re.sub(r"[^a-zA-Z0-9_-]", "_", slug.strip()).strip("_") or f"voice_{int(dt.datetime.now().timestamp()) % 10000}"
    dest = out_dir / "voice_library" / safe_slug
    dest.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ref_wav, dest / "ref_voice.wav")
    frame = out_dir / "ref_voice_frame.jpg"
    if frame.is_file():
        shutil.copyfile(frame, dest / "ref_voice_frame.jpg")
    meta_p = out_dir / "ref_voice.json"
    meta: dict[str, Any] = {}
    if meta_p.is_file():
        try:
            meta = json.loads(meta_p.read_text(encoding="utf-8"))
        except Exception:
            meta = {}
    meta["profile_id"] = safe_slug
    meta["profile_label"] = label.strip() or meta.get("uploader") or safe_slug
    (dest / "ref_voice.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    meta_p.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return meta


def activate_voice_profile(out_dir: Path, slug: str) -> dict[str, Any]:
    safe_slug = re.sub(r"[^a-zA-Z0-9_-]", "_", slug.strip())
    src = out_dir / "voice_library" / safe_slug
    if not (src / "ref_voice.wav").is_file():
        raise FileNotFoundError(f"声线库中未找到: {safe_slug}")
    shutil.copyfile(src / "ref_voice.wav", out_dir / "ref_voice.wav")
    if (src / "ref_voice_frame.jpg").is_file():
        shutil.copyfile(src / "ref_voice_frame.jpg", out_dir / "ref_voice_frame.jpg")
    elif (out_dir / "ref_voice_frame.jpg").is_file():
        (out_dir / "ref_voice_frame.jpg").unlink(missing_ok=True)
    meta: dict[str, Any] = {}
    if (src / "ref_voice.json").is_file():
        shutil.copyfile(src / "ref_voice.json", out_dir / "ref_voice.json")
        meta = json.loads((src / "ref_voice.json").read_text(encoding="utf-8"))
    for old_meta in (out_dir / "audio_parts").glob("scene_*_clone.meta.json"):
        old_meta.unlink(missing_ok=True)
    return {"ok": True, "profile": safe_slug, "meta": meta}


def build_matrix_pack(spec: dict[str, Any]) -> list[dict[str, Any]]:
    pub = spec.get("publish") or {}
    yt = spec.get("youtube") or {}
    dy_title = str(pub.get("title") or spec.get("topic") or "").strip()
    dy_tags = " ".join(pub.get("hashtags") or [])
    comment = str(pub.get("pinned_comment") or "").strip()
    yt_title = str(yt.get("title") or f"{dy_title[:68]} #Shorts").strip()
    yt_desc = str(yt.get("description") or "").strip()
    xhs_tags = " ".join((pub.get("hashtags") or [])[:5] + ["#数码好物", "#AI本地部署"])
    return [
        {
            "platform": "抖音",
            "badge": "9:16 竖屏 · 创作者中心",
            "title": f"{dy_title} {dy_tags}".strip(),
            "body": f"置顶评论：{comment}",
            "url": "https://creator.douyin.com/creator-micro/content/upload",
        },
        {
            "platform": "YouTube Shorts",
            "badge": "9:16 ≤60s · API/Studio",
            "title": yt_title,
            "body": yt_desc,
            "url": "https://studio.youtube.com/",
        },
        {
            "platform": "微信视频号",
            "badge": "9:16 竖屏 · 科技实测",
            "title": dy_title[:60],
            "body": f"{dy_title}\n{dy_tags}\n\n{comment}",
            "url": "https://channels.weixin.qq.com/platform/post/create",
        },
        {
            "platform": "哔哩哔哩 (B站竖屏)",
            "badge": "科技-计算机技术分区",
            "title": f"【真机实测】{dy_title[:58]}",
            "body": f"测试平台：{spec.get('brand_badge', '')}\n{comment}\n标签：{dy_tags}",
            "url": "https://member.bilibili.com/platform/upload/video/frame",
        },
        {
            "platform": "小红书",
            "badge": "3:4 封面安全区已适配",
            "title": dy_title[:20],
            "body": f"{dy_title}\n\n{comment}\n\n{xhs_tags}",
            "url": "https://creator.xiaohongshu.com/publish/publish",
        },
    ]


# ─── 6. Multi-Version Video Archive & Side-by-Side A/B Comparison ───

_VERSION_FILES = (
    "video.mp4",
    "cover.png",
    "storyboard_sheet.png",
    "timings.json",
    "publish_bundle.json",
    "youtube_bundle.json",
)


def save_video_version(
    out_dir: Path,
    spec_path: Path,
    ver_id: str,
    label: str,
    note: str = "",
) -> dict[str, Any]:
    """Snapshot the current rendered video + spec into gitignored `out_dir/versions/<ver_id>/`."""
    safe_id = re.sub(r"[^a-zA-Z0-9_-]", "_", ver_id.strip()).strip("_") or f"v_{int(dt.datetime.now().timestamp())}"
    dest = out_dir / "versions" / safe_id
    dest.mkdir(parents=True, exist_ok=True)
    for fname in _VERSION_FILES:
        src = out_dir / fname
        if src.is_file():
            shutil.copyfile(src, dest / fname)
    spec_obj: dict[str, Any] = {}
    if spec_path.is_file():
        shutil.copyfile(spec_path, dest / "spec.json")
        try:
            spec_obj = json.loads(spec_path.read_text(encoding="utf-8"))
        except Exception:
            spec_obj = {}

    timings: dict[str, Any] = {}
    if (dest / "timings.json").is_file():
        try:
            timings = json.loads((dest / "timings.json").read_text(encoding="utf-8"))
        except Exception:
            timings = {}

    vid_p = dest / "video.mp4"
    size_mb = round(vid_p.stat().st_size / (1024 * 1024), 2) if vid_p.is_file() else 0.0
    scenes = spec_obj.get("scenes") or []
    script_lines = [str(s.get("narration") or "").strip() for s in scenes if str(s.get("narration") or "").strip()]
    cover_title = re.sub(r"<[^>]+>", "", str((spec_obj.get("cover") or {}).get("headline_html") or ""))
    meta = {
        "id": safe_id,
        "label": label.strip() or safe_id,
        "note": note.strip() or " / ".join(script_lines[:2])[:72],
        "created_at": dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "ts": int(dt.datetime.now().timestamp()),
        "duration_sec": round(float(timings.get("total_duration") or 0.0), 2),
        "size_mb": size_mb,
        "audio_sources": list(dict.fromkeys(timings.get("audio_sources") or [])),
        "script_lines": script_lines,
        "cover_headline": cover_title,
        "video_url": f"/media/versions/{safe_id}/video.mp4",
        "cover_url": f"/media/versions/{safe_id}/cover.png",
        "sheet_url": f"/media/versions/{safe_id}/storyboard_sheet.png",
    }
    (dest / "version_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return meta


def list_video_versions(out_dir: Path) -> list[dict[str, Any]]:
    vroot = out_dir / "versions"
    if not vroot.is_dir():
        return []
    out: list[dict[str, Any]] = []
    for folder in vroot.iterdir():
        if not folder.is_dir():
            continue
        meta_p = folder / "version_meta.json"
        vid_p = folder / "video.mp4"
        if not vid_p.is_file():
            continue
        if meta_p.is_file():
            try:
                m = json.loads(meta_p.read_text(encoding="utf-8"))
                out.append(m)
                continue
            except Exception:
                pass
        out.append(
            {
                "id": folder.name,
                "label": folder.name,
                "note": "",
                "created_at": "",
                "ts": int(vid_p.stat().st_mtime),
                "duration_sec": 0.0,
                "size_mb": round(vid_p.stat().st_size / (1024 * 1024), 2),
                "audio_sources": [],
                "script_lines": [],
                "video_url": f"/media/versions/{folder.name}/video.mp4",
                "cover_url": f"/media/versions/{folder.name}/cover.png",
                "sheet_url": f"/media/versions/{folder.name}/storyboard_sheet.png",
            }
        )
    out.sort(key=lambda x: int(x.get("ts") or 0), reverse=True)
    return out


def activate_video_version(out_dir: Path, spec_path: Path, ver_id: str) -> dict[str, Any]:
    safe_id = re.sub(r"[^a-zA-Z0-9_-]", "", ver_id.strip())
    src = out_dir / "versions" / safe_id
    if not (src / "video.mp4").is_file():
        raise FileNotFoundError(f"未找到历史成片版本：{safe_id}")
    for fname in _VERSION_FILES:
        f = src / fname
        if f.is_file():
            shutil.copyfile(f, out_dir / fname)
    if (src / "spec.json").is_file():
        shutil.copyfile(src / "spec.json", spec_path)
    meta = json.loads((src / "version_meta.json").read_text(encoding="utf-8")) if (src / "version_meta.json").is_file() else {"id": safe_id}
    return {"ok": True, "activated": meta}


# ─── 7. Account-First Multi-Video Asset Registry & Shared Voice Pool ───

LOOK_OPTIONS: list[dict[str, str]] = [
    {"id": "danche_tech", "name": "🔧 单车酒吧搞机社风 (纯黑底 + 绿标微信气泡 + PCB硬核PK)", "desc": "纯黑抖音原生底 + NVIDIA绿标 + 微信对话气泡 + 双面PCB拆解与实时遥测", "gif": "/assets/style_gifs/danche_tech.gif", "badge": "30fps 实拍+遥测"},
    {"id": "silicon_decode", "name": "🔬 硅芯解骇·冷月风 (深灰暗房 + 钛金架构 + 矩阵可视化)", "desc": "深灰线框暗房 + 钛金硬件棚拍 + AD102红外变焦 + 4x4张量矩阵", "gif": "/assets/style_gifs/silicon_decode.gif", "badge": "30fps 实拍+矩阵"},
    {"id": "apple_keynote", "name": "🍎 苹果发布会 Bento 风 (流体极光 + 毛玻璃网格 + 动态波形)", "desc": "WWDC 暗黑流体极光 + Specular毛玻璃 Bento 卡片 + 弹性跑分胶囊条与进度环", "gif": "/assets/style_gifs/apple_keynote.gif", "badge": "30fps 流体毛玻璃"},
    {"id": "cyber_radar", "name": "⚡ 赛博情报雷达 HUD 风 (实时声呐雷达 + 激光扫描 + 示波器)", "desc": "暗夜战术栅格 + 360°旋转雷达锁定 + 实时双通道示波器 + 实拍扫描框", "gif": "/assets/style_gifs/cyber_radar.gif", "badge": "30fps 雷达HUD"},
    {"id": "whiteboard_sketch", "name": "✏️ 手绘白板·费曼笔记风 (点阵纸 + 实时手绘墨迹 + 拍立得实拍)", "desc": "暖白点阵笔记本 + 30fps自绘制红蓝手绘箭头与荧光笔 + 胶带贴纸拍立得实拍", "gif": "/assets/style_gifs/whiteboard_sketch.gif", "badge": "30fps 手绘干货"},
    {"id": "cinema_poem", "name": "🎞️ 暮色院线诗篇 (Kodak暖金胶片 + 大提琴弦乐)", "desc": "暗调暖金光晕 + 无框中英双语字幕 + 大提琴侧链呼吸配乐", "gif": "/assets/style_gifs/cinema_poem.gif", "badge": "30fps 胶片叙事"},
    {"id": "tabletop", "name": "📰 瑞士暖白画报 (onetake Tabletop)", "desc": "暖纸白底 + 墨黑大字 + 朱红强调 + 运镜连拍", "gif": "/assets/style_gifs/tabletop.gif", "badge": "24fps 杂志镜运"},
    {"id": "paper", "name": "📄 极简纯白科技 (onetake Paper)", "desc": "纯白留白 + 翡翠绿数据信号", "gif": "/assets/style_gifs/tabletop.gif", "badge": "24fps 杂志镜运"},
    {"id": "ultramarine", "name": "🟦 克莱因海报蓝 (onetake Ultramarine)", "desc": "高饱和电光蓝 + 亮黄视觉冲击", "gif": "/assets/style_gifs/tabletop.gif", "badge": "24fps 杂志镜运"},
    {"id": "dusk", "name": "🌃 暗夜紫胶片 (onetake Dusk)", "desc": "暗夜黑紫 + 暖米白排版 + 电影微光", "gif": "/assets/style_gifs/cinema_poem.gif", "badge": "24fps 杂志镜运"},
]


def build_jev_307w_spec() -> dict[str, Any]:
    """Brand-new YouTube 3.07M-view (Fireship TbkUKCm3CHQ), Douyin 0-hit AI info-gap spec."""
    return {
        "topic": "前 OpenAI 核心研究员删掉大模型语言 (TypeSafe Jev)",
        "brand_badge": "YOUTUBE 307万播 · 抖音0覆盖信息差",
        "look": "tabletop",
        "voice": "clone:auto",
        "rate": "+14%",
        "pitch": "+0Hz",
        "sfx": False,
        "squeeze_pauses": True,
        "cover": {
            "tag": "油管 307 万播 · 抖音 0 覆盖",
            "kicker_num": "70 ms",
            "headline_html": "把大模型<br/><span>「语言」</span>删了",
            "subtitle": "前 OpenAI 核心研究员的反常识新物种",
            "pills": ["快 100 倍", "输出 0 费用", "0% 格式崩坏"],
            "footer": "TYPESAFE AI · JEV · SYSTEM-1",
        },
        "publish": {
            "title": "油管307万播猛料！当年教ChatGPT说话的前OpenAI大神，新做模型第一步竟把「语言」删了",
            "hashtags": ["#AI前沿", "#OpenAI", "#Agent", "#TypeSafeAI", "#Jev", "#AI信息差"],
            "pinned_comment": "主角是前 OpenAI 研究员、RLHF/InstructGPT 共同作者 Diogo Almeida 做的 TypeSafe AI Jev：禁止输出自由文本，只并行输出是/否/分类/置信度，Vals AI 实测快 100 倍、70ms 延迟、输出 Token 免费且 0% JSON 格式崩坏。",
        },
        "youtube": {
            "title": "Ex-OpenAI RLHF Creator Deleted Language From LLMs: 70ms, 100x Faster (Jev) #Shorts",
            "description": "Diogo Almeida (ex-OpenAI researcher, co-creator of RLHF & InstructGPT) launched TypeSafe AI's Jev — a System-1 AI model with prose/text generation completely removed.\n\nInstead of generating tokens one by one, Jev outputs strictly typed choices, scores, and calibrated probabilities in a single forward pass:\n- Latency: ~70ms (up to 100x faster than token-by-token frontier LLMs on multi-question routing, Vals AI)\n- Cost: ~$0.042/1M input tokens, $0 output tokens\n- Schema / JSON Error Rate: 0.0% by construction\n\n#AI #OpenAI #Agent #TypeSafeAI #Jev #Shorts",
            "tags": ["TypeSafe AI", "Jev", "OpenAI", "RLHF", "AI Agent", "LLM", "Shorts"],
            "privacy": "unlisted",
        },
        "scenes": [
            {
                "id": "hook",
                "type": "punch_split",
                "kicker": "01 / YOUTUBE 3.07M VIRAL",
                "myth": "大模型必须一个字一个字吐人话",
                "hero": "删掉语言",
                "badge": "前 OpenAI 核心研究员 · TypeSafe Jev",
                "narration": "油管刚破三百万播放的猛料：当年教 ChatGPT 说话的前 OpenAI 大神，新做了一个模型，第一步居然是把语言功能彻底删了。",
                "tts_text": "油管刚破三百万播放的猛料，当年教 ChatGPT 说话的前 OpenAI 大神，新做了一个模型，第一步居然是把语言功能彻底删了。",
                "highlights": ["三百万", "OpenAI", "彻底删了"],
            },
            {
                "id": "why",
                "type": "versus_pill",
                "kicker": "02 / WHY DELETE LANGUAGE",
                "bad_title": "传统聊天大模型",
                "bad_note": "逐字寒暄吐废话 · 强套 JSON 经常崩格式",
                "good_title": "TypeSafe · JEV 无语言小脑",
                "good_note": "一个字都不聊 · 只吐是与否、分类和概率",
                "narration": "他的逻辑特别狠：写程序跑自动化，要 AI 客套干嘛？Jev 一个字都不会聊，只直接吐出是或否、分类和置信度。",
                "tts_text": "他的逻辑特别狠，写程序跑自动化，要AI客套干嘛？Jev一个字都不会聊，只直接吐出是或否、分类和置信度。",
                "highlights": ["客套", "Jev", "置信度"],
            },
            {
                "id": "bench",
                "type": "speed_gauges",
                "kicker": "03 / VALS AI BENCHMARK",
                "gauges": [
                    {
                        "label": "END-TO-END 决策延迟 (ms)",
                        "value": 70,
                        "suffix": " ms",
                        "sub": "单次并行前向 · 比逐字生成快 100 倍",
                    },
                    {
                        "label": "SCHEMA 格式崩溃率",
                        "value": 0,
                        "prefix": "",
                        "suffix": ".0%",
                        "sub": "强类型物理锁死 · 输出 Token 免费",
                        "green": True,
                    },
                ],
                "narration": "砍掉废话之后，一次判断只要七十毫秒，比传统模型快出一百倍，输出还不收钱，格式报错率直接归零。",
                "tts_text": "砍掉废话之后，一次判断只要七十毫秒，比传统模型快出一百倍，输出还不收钱，格式报错率直接归零。",
                "highlights": ["七十毫秒", "一百倍", "归零"],
            },
            {
                "id": "router",
                "type": "clean_cmd",
                "kicker": "04 / SYSTEM-1 AGENT ROUTER",
                "terminal_title": "typesafe-ai · jev decision api",
                "command": "res = jev.decide(trace, schema=RouteAction)",
                "outputs": [
                    '<span class="ok">[DECISION]</span> RouteAction.APPROVE  (p = 0.994)',
                    '<span class="ok">[LATENCY]</span>  72 ms · $0.00 output · 0 prose tokens',
                ],
                "cta": "<span>聊天归聊天，干活归干活</span> · 这才是 Agent 该有的小脑",
                "narration": "聊天归聊天，干活归干活。以后做智能体路由，这种不会说话的哑巴模型可能才是真方向。",
                "tts_text": "聊天归聊天，干活归干活。以后做智能体路由，这种不会说话的哑巴模型可能才是真方向。",
                "highlights": ["聊天归聊天", "真方向"],
            },
        ],
    }


def ensure_shared_voices(out_root: Path, legacy_out_dir: Path) -> Path:
    """Ensure a shared voice library and active voice live under `out_root/` for all projects."""
    shared_active = out_root / "active_voice"
    shared_lib = out_root / "voice_library"
    shared_active.mkdir(parents=True, exist_ok=True)
    shared_lib.mkdir(parents=True, exist_ok=True)

    # Copy legacy voice_library profiles if missing in shared_lib
    legacy_lib = legacy_out_dir / "voice_library"
    if legacy_lib.is_dir():
        for prof in legacy_lib.iterdir():
            if prof.is_dir() and not (shared_lib / prof.name).exists():
                shutil.copytree(prof, shared_lib / prof.name)

    # Copy legacy active ref_voice.* if shared_active has no ref_voice.wav
    if not (shared_active / "ref_voice.wav").is_file() and (legacy_out_dir / "ref_voice.wav").is_file():
        for fname in ("ref_voice.wav", "ref_voice.json", "ref_voice_frame.jpg"):
            src = legacy_out_dir / fname
            if src.is_file():
                shutil.copyfile(src, shared_active / fname)
    return shared_active


def sync_active_voice_to_project(out_root: Path, proj_dir: Path) -> None:
    shared_active = out_root / "active_voice"
    if not (shared_active / "ref_voice.wav").is_file():
        return
    proj_dir.mkdir(parents=True, exist_ok=True)
    for fname in ("ref_voice.wav", "ref_voice.json", "ref_voice_frame.jpg"):
        src = shared_active / fname
        if src.is_file():
            shutil.copyfile(src, proj_dir / fname)


def _write_project_meta(proj_dir: Path, meta: dict[str, Any]) -> dict[str, Any]:
    meta["updated_at"] = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    meta["ts"] = int(dt.datetime.now().timestamp())
    (proj_dir / "project_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return meta


def ensure_projects_migrated(out_root: Path, legacy_out_dir: Path, example_spec_path: Path) -> Path:
    """Seed `output/video_projects/` from existing V5 & V6 videos without touching legacy paths."""
    proj_root = out_root / "video_projects"
    proj_root.mkdir(parents=True, exist_ok=True)

    def _copy_if_missing(pid: str, src_dir: Path, title: str, tag: str, ts_offset: int) -> None:
        dst = proj_root / pid
        if dst.exists() and (dst / "spec.json").is_file():
            return
        if not src_dir.is_dir():
            return
        dst.mkdir(parents=True, exist_ok=True)
        for fname in ("video.mp4", "cover.png", "storyboard_sheet.png", "timings.json", "publish_bundle.json", "youtube_bundle.json", "spec.json"):
            s = src_dir / fname
            if s.is_file():
                shutil.copyfile(s, dst / fname)
        if not (dst / "spec.json").is_file() and example_spec_path.is_file():
            shutil.copyfile(example_spec_path, dst / "spec.json")
        meta = {
            "id": pid,
            "title": title,
            "tag": tag,
            "status": "ready" if (dst / "video.mp4").is_file() else "draft",
            "source_type": "ai_short",
            "created_at": dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
            "updated_at": dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
            "ts": int(dt.datetime.now().timestamp()) - ts_offset,
        }
        (dst / "project_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    v6_src = legacy_out_dir / "versions" / "v6_yt_gap"
    if not v6_src.is_dir():
        v6_src = legacy_out_dir
    _copy_if_missing("qwen4_v6_4090", v6_src, "老 3080 反杀油管 4090 · 揭秘千问4 隐藏 560 亿词表", "V6 · 抖音信息差", 120)

    v5_src = legacy_out_dir / "versions" / "v5_prev"
    if v5_src.is_dir():
        _copy_if_missing("qwen4_v5_ak", v5_src, "别瞎劝换 5090 · 6.6G 小水管跑千问4 玩家吐槽版", "V5 · 旧版对照", 240)

    # Seed new 3.07M-view YouTube Jev project if missing
    jev_dir = proj_root / "jev_307w_onetake"
    if not (jev_dir / "spec.json").is_file():
        jev_dir.mkdir(parents=True, exist_ok=True)
        (jev_dir / "spec.json").write_text(json.dumps(build_jev_307w_spec(), ensure_ascii=False, indent=2), encoding="utf-8")
        meta = {
            "id": "jev_307w_onetake",
            "title": "油管 307 万播 · 前 OpenAI 大神把「语言」从大模型删了 (TypeSafe Jev)",
            "tag": "onetake 暖白画报 · 抖音0覆盖",
            "status": "ready" if (jev_dir / "video.mp4").is_file() else "draft",
            "source_type": "ai_short",
            "created_at": dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
            "updated_at": dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
            "ts": int(dt.datetime.now().timestamp()),
        }
        (jev_dir / "project_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return proj_root


def list_projects(out_root: Path) -> list[dict[str, Any]]:
    proj_root = out_root / "video_projects"
    if not proj_root.is_dir():
        return []
    items: list[dict[str, Any]] = []
    for folder in proj_root.iterdir():
        if not folder.is_dir():
            continue
        pid = folder.name
        meta: dict[str, Any] = {}
        if (folder / "project_meta.json").is_file():
            try:
                meta = json.loads((folder / "project_meta.json").read_text(encoding="utf-8"))
            except Exception:
                meta = {}
        spec: dict[str, Any] = {}
        if (folder / "spec.json").is_file():
            try:
                spec = json.loads((folder / "spec.json").read_text(encoding="utf-8"))
            except Exception:
                spec = {}
        timings: dict[str, Any] = {}
        if (folder / "timings.json").is_file():
            try:
                timings = json.loads((folder / "timings.json").read_text(encoding="utf-8"))
            except Exception:
                timings = {}

        vid_p = folder / "video.mp4"
        cov_p = folder / "cover.png"
        vid_exists = vid_p.is_file()
        size_mb = round(vid_p.stat().st_size / (1024 * 1024), 2) if vid_exists else 0.0
        dur = round(float(timings.get("total_duration") or meta.get("duration_sec") or 0.0), 2)
        scenes = spec.get("scenes") or []
        script_lines = [str(s.get("narration") or "").strip() for s in scenes if str(s.get("narration") or "").strip()]
        status = meta.get("status") or ("ready" if vid_exists else "draft")
        if status == "draft" and vid_exists and meta.get("source_type") == "imported_mp4":
            status = "ready"
        ts_val = int(meta.get("ts") or (vid_p.stat().st_mtime if vid_exists else folder.stat().st_mtime))
        items.append(
            {
                "id": pid,
                "title": meta.get("title") or spec.get("topic") or pid,
                "tag": meta.get("tag") or spec.get("look") or "tabletop",
                "look": spec.get("look") or "tabletop",
                "status": status,
                "source_type": meta.get("source_type") or "ai_short",
                "created_at": meta.get("created_at") or "",
                "updated_at": meta.get("updated_at") or "",
                "ts": ts_val,
                "video_exists": vid_exists,
                "cover_exists": cov_p.is_file(),
                "srt_exists": (folder / "subtitles.srt").is_file() or (folder / "timings.json").is_file(),
                "duration_sec": dur,
                "size_mb": size_mb,
                "audio_sources": list(dict.fromkeys(timings.get("audio_sources") or [])),
                "script_lines": script_lines,
                "hashtags": (spec.get("publish") or {}).get("hashtags") or [],
                "video_url": f"/media/projects/{pid}/video.mp4" if vid_exists else "",
                "cover_url": f"/media/projects/{pid}/cover.png" if cov_p.is_file() else "",
                "sheet_url": f"/media/projects/{pid}/storyboard_sheet.png" if (folder / "storyboard_sheet.png").is_file() else "",
            }
        )
    items.sort(key=lambda x: int(x.get("ts") or 0), reverse=True)
    return items


def create_project(
    out_root: Path,
    title: str,
    recipe_id: str = "v6_yt_4090_gap",
    custom_scenes: list[dict[str, Any]] | None = None,
    look: str = "tabletop",
    brand_badge: str = "",
) -> dict[str, Any]:
    clean_title = (title or "").strip() or f"新建 AI 短片 {dt.datetime.now().strftime('%m%d-%H%M')}"
    slug = f"proj_{int(dt.datetime.now().timestamp()) % 1000000}"
    proj_dir = out_root / "video_projects" / slug
    proj_dir.mkdir(parents=True, exist_ok=True)

    if recipe_id == "yt_fireship_jev" and not custom_scenes:
        spec = build_jev_307w_spec()
        spec["topic"] = clean_title
    else:
        found = next((r for r in REMIX_RECIPES if r["id"] == recipe_id), REMIX_RECIPES[0])
        scenes = custom_scenes if custom_scenes else json.loads(json.dumps(found["scenes"]))
        spec = {
            "topic": clean_title,
            "brand_badge": brand_badge.strip() or "YT2DOUYIN · AI 信息差实测",
            "look": look or "tabletop",
            "voice": "clone:auto",
            "rate": "+14%",
            "pitch": "+0Hz",
            "sfx": False,
            "squeeze_pauses": True,
            "cover": {
                "tag": "AI 前沿信息差",
                "kicker_num": "NEW",
                "headline_html": clean_title[:16],
                "subtitle": "YouTube 爆款拆解 · 原创动效重制",
                "pills": ["真机核验", "真人克隆", "9:16 竖屏"],
                "footer": "YT2DOUYIN STUDIO · 2026",
            },
            "publish": {
                "title": clean_title,
                "hashtags": ["#AI前沿", "#大模型", "#科技实测", "#AI信息差"],
                "pinned_comment": f"关于「{clean_title}」的完整参考与参数留在这里，欢迎交流。",
            },
            "youtube": {
                "title": f"{clean_title[:75]} #Shorts",
                "description": f"{clean_title}\n\n#AI #Tech #Shorts",
                "tags": ["AI", "Tech", "Shorts"],
                "privacy": "unlisted",
            },
            "scenes": scenes,
        }
    spec["look"] = look or spec.get("look") or "tabletop"
    (proj_dir / "spec.json").write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf-8")
    sync_active_voice_to_project(out_root, proj_dir)
    meta = _write_project_meta(
        proj_dir,
        {
            "id": slug,
            "title": clean_title,
            "tag": f"onetake {spec['look']}",
            "status": "draft",
            "source_type": "ai_short",
            "created_at": dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
        },
    )
    return {"ok": True, "project": meta, "spec": spec}


def import_local_mp4_project(out_root: Path, title: str, raw_mp4: bytes) -> dict[str, Any]:
    import imageio_ffmpeg

    clean_title = (title or "").strip() or f"导入成品视频 {dt.datetime.now().strftime('%m%d-%H%M')}"
    slug = f"mp4_{int(dt.datetime.now().timestamp()) % 1000000}"
    proj_dir = out_root / "video_projects" / slug
    proj_dir.mkdir(parents=True, exist_ok=True)
    vid_path = proj_dir / "video.mp4"
    vid_path.write_bytes(raw_mp4)

    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    # Extract cover frame at 0.5s
    subprocess.run(
        [ffmpeg_exe, "-y", "-v", "error", "-ss", "0.5", "-i", str(vid_path), "-frames:v", "1", str(proj_dir / "cover.png")],
        capture_output=True,
        creationflags=WIN_NO_WINDOW,
    )
    # Probe duration from ffmpeg -i stderr
    probe = subprocess.run(
        [ffmpeg_exe, "-i", str(vid_path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=WIN_NO_WINDOW,
    )
    dur_sec = 0.0
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", probe.stderr or "")
    if m:
        dur_sec = round(int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)), 2)

    spec = {
        "topic": clean_title,
        "brand_badge": "本地导入成品",
        "look": "tabletop",
        "voice": "imported",
        "publish": {
            "title": clean_title,
            "hashtags": ["#AI", "#数码科技"],
            "pinned_comment": "",
        },
        "youtube": {
            "title": f"{clean_title[:75]} #Shorts",
            "description": f"{clean_title}\n\n#Shorts",
            "tags": ["AI", "Shorts"],
            "privacy": "unlisted",
        },
        "scenes": [],
    }
    (proj_dir / "spec.json").write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf-8")
    meta = _write_project_meta(
        proj_dir,
        {
            "id": slug,
            "title": clean_title,
            "tag": "本地导入 MP4",
            "status": "ready",
            "source_type": "imported_mp4",
            "duration_sec": dur_sec,
            "created_at": dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
        },
    )
    return {"ok": True, "project": meta}


def update_project_meta(out_root: Path, proj_id: str, status: str | None = None, title: str | None = None) -> dict[str, Any]:
    safe_id = re.sub(r"[^a-zA-Z0-9_-]", "", proj_id.strip())
    proj_dir = out_root / "video_projects" / safe_id
    if not proj_dir.is_dir():
        raise FileNotFoundError(f"未找到视频项目: {safe_id}")
    meta = json.loads((proj_dir / "project_meta.json").read_text(encoding="utf-8")) if (proj_dir / "project_meta.json").is_file() else {"id": safe_id}
    if status in ("draft", "ready", "published", "archived"):
        meta["status"] = status
    if title and title.strip():
        meta["title"] = title.strip()
    _write_project_meta(proj_dir, meta)
    return {"ok": True, "project": meta}


def delete_project(out_root: Path, proj_id: str) -> dict[str, Any]:
    safe_id = re.sub(r"[^a-zA-Z0-9_-]", "", proj_id.strip())
    proj_dir = out_root / "video_projects" / safe_id
    if proj_dir.is_dir():
        shutil.rmtree(proj_dir, ignore_errors=True)
    return {"ok": True, "deleted": safe_id}


# ─── 8. Persistent Account Works Analysis & History Archive (output/analysis_records/) ───

def _analysis_dir(out_dir: Path) -> Path:
    d = out_dir / "analysis_records"
    d.mkdir(parents=True, exist_ok=True)
    return d


def load_transcript_cache(out_dir: Path) -> dict[str, str]:
    p = _analysis_dir(out_dir) / "transcripts_cache.json"
    if not p.is_file():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_transcript_cache(out_dir: Path, cache: dict[str, str]) -> None:
    p = _analysis_dir(out_dir) / "transcripts_cache.json"
    p.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")


def _diagnose_single_work(row: dict[str, Any], transcript: str, role: str, median_digg: int) -> dict[str, Any]:
    raw_txt = (transcript or "").strip() or str(row.get("标题") or "").strip()
    has_transcript = bool((transcript or "").strip())
    clauses = [c.strip() for c in re.split(r"[。！？!?;\n]+", raw_txt) if c.strip()]
    first_3s = clauses[0][:44] if clauses else raw_txt[:44]
    char_count = len(re.sub(r"\s+", "", raw_txt))
    est_sec = round(max(4.0, char_count / 4.8), 1)

    if re.search(r"别再|不要|千万别|居然|居然能|错|坑|骗|删掉|反杀", first_3s):
        hook_type = "反常识否定 / 痛点暴击"
    elif re.search(r"\d+", first_3s):
        hook_type = "硬核数字冲击"
    elif re.search(r"为什么|怎么|吗|？|\?", first_3s):
        hook_type = "悬念发问"
    else:
        hook_type = "平铺直叙（前 3 秒偏平）"

    cliches = [w for w in AI_CLICHE_WORDS if w in raw_txt]
    digg = int(row.get("点赞", 0))
    c_ratio = float(row.get("藏赞比", 0.0))
    m_ratio = float(row.get("评赞比", 0.0))

    tips: list[str] = []
    if role == "高赞代表":
        if c_ratio >= 0.25:
            tips.append("高藏赞比说明干货密度很强，可把同系列拆成 20-30s 连载")
        if m_ratio >= 0.10:
            tips.append("评论互动活跃，适合把置顶评论做成投票或参数清单承接讨论")
        if not tips:
            tips.append("选题切口和前 3 秒抓手有效，下期可复用相同开场结构")
    else:
        if "平铺直叙" in hook_type:
            tips.append("开头缺少数字或反常识否定，建议把最炸的结论提前到第 1 句")
        if char_count > 180:
            tips.append(f"口播约 {char_count} 字偏啰嗦，压到 90-130 字（20-28s）完播率会明显抬头")
        if cliches:
            tips.append(f"命中 AI 味词（{'、'.join(cliches[:3])}），改口语实测说法更自然")
        if digg < max(1, median_digg):
            tips.append("低于账号点赞中位数，建议复盘封面大字是否太碎或信息差不够强")

    return {
        "id": str(row.get("id") or ""),
        "role": role,
        "title": str(row.get("标题") or ""),
        "date": str(row.get("发布日期") or ""),
        "digg": digg,
        "collect": int(row.get("收藏", 0)),
        "comment": int(row.get("评论", 0)),
        "share": int(row.get("分享", 0)),
        "collect_ratio": c_ratio,
        "comment_ratio": m_ratio,
        "kind": str(row.get("内容分型") or ""),
        "has_transcript": has_transcript,
        "char_count": char_count,
        "est_sec": est_sec,
        "hook_type": hook_type,
        "first_3s": first_3s,
        "cliches_hit": cliches,
        "excerpt": raw_txt[:180] + ("..." if len(raw_txt) > 180 else ""),
        "advice": "；".join(tips[:2]) if tips else "结构平稳，可进一步强化核心数据对比。",
    }


def _format_analysis_markdown(rec: dict[str, Any]) -> str:
    diff = rec.get("snapshot_diff") or {}
    diff_str = (
        f"较 {diff.get('prev_date')}：点赞 {int(diff.get('digg_delta', 0)):+d} / 收藏 {int(diff.get('collect_delta', 0)):+d}"
        if diff.get("has_prev")
        else "首次基准快照"
    )
    kinds = " · ".join(f"{k} {v}条" for k, v in (rec.get("kind_dist") or {}).items()) or "暂无"
    diag = rec.get("diagnosis_summary") or {}
    mirror = rec.get("mirror") or {}

    lines = [
        f"# 抖音账号作品深度分析存档 ({rec.get('acc_label', '默认主号')})",
        "",
        f"- **存档编号**：`{rec.get('id')}`",
        f"- **分析时间**：{rec.get('created_at')}",
        f"- **作品总数**：{rec.get('total_works', 0)} 条 ｜ **总点赞**：{rec.get('total_digg', 0)} ｜ **点赞中位数**：{rec.get('median_digg', 0)} ｜ **总收藏**：{rec.get('total_collect', 0)}",
        f"- **快照增长**：{diff_str}",
        f"- **最佳发布时段**：{rec.get('best_hour', '--')} ｜ **内容四分型**：{kinds}",
    ]
    if rec.get("note"):
        lines.append(f"- **运营备注**：{rec.get('note')}")
    lines += [
        "",
        "## 一、账号总诊断与下期处方",
        f"- **高赞基因**：{diag.get('winning_gene', '')}",
        f"- **主要短板**：{diag.get('bottleneck', '')}",
        f"- **收藏夹对标画像 ({mirror.get('favorites_count', 0)} 条)**：{' '.join(mirror.get('interest_tags') or []) or '暂无'}",
        "",
        "### 下一步实操建议",
    ]
    for i, act in enumerate(diag.get("action_plan") or [], 1):
        lines.append(f"{i}. {act}")

    samples = rec.get("sample_diagnoses") or []
    if samples:
        lines += ["", "## 二、代表作品逐字稿对比拆解（高赞 vs 低播）"]
        for s in samples:
            lines += [
                f"### [{s.get('role')}] {s.get('title')}（👍 {s.get('digg')} / ⭐ {s.get('collect')} / 💬 {s.get('comment')}）",
                f"- **分型与节奏**：{s.get('kind')} · {s.get('hook_type')} · 约 {s.get('char_count')} 字（~{s.get('est_sec')}s）",
                f"- **前 3 秒钩子**：「{s.get('first_3s')}」",
                f"- **文本摘要**：{s.get('excerpt')}",
                f"- **单条诊断**：{s.get('advice')}",
                "",
            ]

    rows = rec.get("rows") or []
    if rows:
        lines += [
            "## 三、全量作品数据明细",
            "| 发布日期 | 标题 | 点赞 | 收藏 | 评论 | 分享 | 藏赞比 | 内容分型 |",
            "| :--- | :--- | ---: | ---: | ---: | ---: | ---: | :--- |",
        ]
        for r in rows:
            t_clean = str(r.get("标题") or "").replace("|", " ").replace("\n", " ")[:40]
            lines.append(
                f"| {r.get('发布日期','')} | {t_clean} | {r.get('点赞',0)} | {r.get('收藏',0)} | {r.get('评论',0)} | {r.get('分享',0)} | {r.get('藏赞比',0)} | {r.get('内容分型','')} |"
            )
    return "\n".join(lines) + "\n"


def build_and_save_account_analysis(
    videos: list[dict[str, Any]],
    favorites: list[dict[str, Any]],
    transcripts_map: dict[str, str],
    out_dir: Path,
    acc_id: str = "default",
    acc_label: str = "默认主号",
    note: str = "",
) -> dict[str, Any]:
    base = analyze_works_and_mirror(videos, favorites, out_dir, acc_id=acc_id)
    rows: list[dict[str, Any]] = base.get("rows") or []
    median_digg = int(base.get("median_digg") or 0)
    total_comment = sum(int(r.get("评论", 0)) for r in rows)
    total_share = sum(int(r.get("分享", 0)) for r in rows)

    by_digg = sorted(rows, key=lambda r: int(r.get("点赞", 0)), reverse=True)
    video_rows = [r for r in by_digg if r.get("形态") != "图文"]
    sample_pool = video_rows if len(video_rows) >= 2 else by_digg
    picked_ids: set[str] = set()
    samples: list[dict[str, Any]] = []
    for r in sample_pool[:2]:
        rid = str(r.get("id") or "")
        picked_ids.add(rid)
        samples.append(_diagnose_single_work(r, transcripts_map.get(rid, ""), "高赞代表", median_digg))
    for r in reversed(sample_pool[-2:] if len(sample_pool) > 2 else []):
        rid = str(r.get("id") or "")
        if rid in picked_ids:
            continue
        picked_ids.add(rid)
        samples.append(_diagnose_single_work(r, transcripts_map.get(rid, ""), "低播对照", median_digg))

    vid_cnt = sum(1 for r in rows if r.get("形态") != "图文")
    slide_cnt = sum(1 for r in rows if r.get("形态") == "图文")

    kind_dist = base.get("kind_dist") or {}
    top_kind = max(kind_dist.items(), key=lambda kv: kv[1])[0] if kind_dist else "暂无"
    avg_c_ratio = round(sum(float(r.get("藏赞比", 0.0)) for r in rows) / max(1, len(rows)), 3) if rows else 0.0
    low_hook_cnt = sum(1 for s in samples if "平铺直叙" in str(s.get("hook_type") or ""))
    long_cnt = sum(1 for s in samples if int(s.get("char_count") or 0) > 180)
    fav_tags = (base.get("mirror") or {}).get("interest_tags") or []

    if not rows:
        winning_gene = "当前账号暂无已发布作品，属于全新冷启动期，可直接用右侧素材池发布首条抢占海外 AI 信息差首发。"
        bottleneck = "暂无历史数据样本，首 3 条作品决定系统初始打标人群。"
        action_plan = [
            "首条优先发布「油管 307 万播 · TypeSafe Jev」或「老 3080 反杀 4090」这类自带反常识数字的 20-32 秒短片。",
            "固定在晚间 19:00-22:00 科技人群活跃时段连发 3 条同垂类，帮算法快速锁死极客/程序员标签。",
            "发完 24 小时后回到本页再点一次「一键深度分析并存档」，开始积累涨赞快照曲线。",
        ]
    else:
        top_title = by_digg[0].get("标题", "")[:26] if by_digg else ""
        mix_txt = f"（视频 {vid_cnt} 条 / 图文 {slide_cnt} 条）" if slide_cnt else f"（视频 {vid_cnt} 条）"
        winning_gene = f"主力内容为「{top_kind}」{mix_txt}，平均藏赞比 {avg_c_ratio:.2f}；最高赞作品《{top_title}》（👍 {by_digg[0].get('点赞', 0)}），最佳发布窗口在 {base.get('best_hour', '--')}。"
        weak_parts: list[str] = []
        if low_hook_cnt > 0:
            weak_parts.append("部分作品前 3 秒偏平铺直叙，缺少反常识否定或直接抛数字")
        if long_cnt > 0:
            weak_parts.append("低播对照稿偏长（>180 字），容易在中段掉完播")
        if avg_c_ratio < 0.15:
            weak_parts.append("平均藏赞比偏低（<0.15），建议多给可收藏的实测参数表、命令或结论清单")
        bottleneck = "；".join(weak_parts) if weak_parts else "整体互动结构健康，下一阶段重点提升爆款选题的海外信息差稀缺度。"
        action_plan = [
            f"继续放大「{top_kind}」优势，把每条口播严控在 90-130 字（20-30 秒），第一句话必须带反差数字或否定句。",
            f"围绕你收藏夹高频偏好（{' '.join(fav_tags[:4]) or '海外 AI 工具与硬核实测'}），优先挑油管百万播但抖音 0 覆盖的题材切入。",
            "在低播对照作品里挑一条高潜选题，点下方「提词二创」直接用 OneTake 瑞士画册动效 + AK 真人声线重做对比测试。",
        ]

    now = dt.datetime.now()
    safe_acc = re.sub(r"[^a-zA-Z0-9_-]", "", acc_id) or "default"
    record_id = f"{safe_acc}_{now.strftime('%Y%m%d_%H%M%S')}"
    record: dict[str, Any] = {
        "id": record_id,
        "acc_id": safe_acc,
        "acc_label": acc_label or safe_acc,
        "created_at": now.strftime("%Y-%m-%d %H:%M:%S"),
        "note": note.strip(),
        "total_works": int(base.get("total_works", 0)),
        "total_digg": int(base.get("total_digg", 0)),
        "total_collect": int(base.get("total_collect", 0)),
        "total_comment": total_comment,
        "total_share": total_share,
        "median_digg": median_digg,
        "mean_digg": float(base.get("mean_digg", 0.0)),
        "best_hour": str(base.get("best_hour", "--")),
        "kind_dist": kind_dist,
        "top_tags": base.get("top_tags") or [],
        "snapshot_diff": base.get("snapshot_diff") or {},
        "trend_series": base.get("trend_series") or [],
        "health_alerts": base.get("health_alerts") or [],
        "mirror": base.get("mirror") or {},
        "diagnosis_summary": {
            "winning_gene": winning_gene,
            "bottleneck": bottleneck,
            "action_plan": action_plan,
        },
        "sample_diagnoses": samples,
        "rows": rows,
    }

    adir = _analysis_dir(out_dir)
    (adir / f"{record_id}.json").write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    (adir / f"{record_id}.md").write_text(_format_analysis_markdown(record), encoding="utf-8")
    return record


def list_analysis_records(out_dir: Path, acc_id: str | None = None) -> list[dict[str, Any]]:
    adir = _analysis_dir(out_dir)
    out: list[dict[str, Any]] = []
    for p in sorted(adir.glob("*.json"), reverse=True):
        if p.name == "transcripts_cache.json":
            continue
        try:
            rec = json.loads(p.read_text(encoding="utf-8"))
            if not isinstance(rec, dict) or not rec.get("id"):
                continue
            if acc_id and rec.get("acc_id") != acc_id:
                continue
            diff = rec.get("snapshot_diff") or {}
            out.append(
                {
                    "id": rec["id"],
                    "acc_id": rec.get("acc_id", "default"),
                    "acc_label": rec.get("acc_label", "默认主号"),
                    "created_at": rec.get("created_at", ""),
                    "total_works": int(rec.get("total_works", 0)),
                    "total_digg": int(rec.get("total_digg", 0)),
                    "total_collect": int(rec.get("total_collect", 0)),
                    "median_digg": int(rec.get("median_digg", 0)),
                    "best_hour": rec.get("best_hour", "--"),
                    "digg_delta": int(diff.get("digg_delta", 0)) if diff.get("has_prev") else None,
                    "note": rec.get("note", ""),
                }
            )
        except Exception:
            continue
    out.sort(key=lambda x: x.get("created_at", ""), reverse=True)
    return out


def get_analysis_record(out_dir: Path, record_id: str) -> dict[str, Any] | None:
    safe_id = re.sub(r"[^a-zA-Z0-9_-]", "", (record_id or "").strip())
    if not safe_id:
        return None
    p = _analysis_dir(out_dir) / f"{safe_id}.json"
    if not p.is_file():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


def get_latest_analysis_record(out_dir: Path, acc_id: str = "default") -> dict[str, Any] | None:
    recs = list_analysis_records(out_dir, acc_id=acc_id)
    if not recs:
        recs = list_analysis_records(out_dir, acc_id=None)
    if not recs:
        return None
    return get_analysis_record(out_dir, recs[0]["id"])


def update_analysis_note(out_dir: Path, record_id: str, note: str) -> dict[str, Any] | None:
    rec = get_analysis_record(out_dir, record_id)
    if not rec:
        return None
    rec["note"] = (note or "").strip()
    adir = _analysis_dir(out_dir)
    (adir / f"{rec['id']}.json").write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
    (adir / f"{rec['id']}.md").write_text(_format_analysis_markdown(rec), encoding="utf-8")
    return rec


def delete_analysis_record(out_dir: Path, record_id: str) -> bool:
    safe_id = re.sub(r"[^a-zA-Z0-9_-]", "", (record_id or "").strip())
    if not safe_id:
        return False
    adir = _analysis_dir(out_dir)
    removed = False
    for ext in (".json", ".md"):
        f = adir / f"{safe_id}{ext}"
        if f.is_file():
            f.unlink(missing_ok=True)
            removed = True
    return removed


def export_analysis_md_bytes(out_dir: Path, record_id: str = "", acc_id: str = "default") -> tuple[str, bytes]:
    rec = get_analysis_record(out_dir, record_id) if record_id else get_latest_analysis_record(out_dir, acc_id=acc_id)
    if not rec:
        return "empty", "# 暂无抖音作品分析存档\n\n请先扫码登录并在后台点击「一键深度分析并存档」。\n".encode("utf-8")
    return rec["id"], _format_analysis_markdown(rec).encode("utf-8")


def _fmt_srt_ts(sec: float) -> str:
    ms_total = max(0, int(round(float(sec) * 1000.0)))
    h, rem = divmod(ms_total, 3_600_000)
    m, rem = divmod(rem, 60_000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def export_project_srt_bytes(proj_dir: Path) -> bytes:
    """Return existing `subtitles.srt` or build it on-the-fly from `timings.json` / `spec.json`."""
    srt_p = proj_dir / "subtitles.srt"
    if srt_p.is_file() and srt_p.stat().st_size > 10:
        return srt_p.read_bytes()

    entries: list[tuple[float, float, str]] = []
    timings_p = proj_dir / "timings.json"
    if timings_p.is_file():
        try:
            td = json.loads(timings_p.read_text(encoding="utf-8"))
            for sc in td.get("scenes", []):
                subs = sc.get("subtitles") or []
                if subs:
                    for sub in subs:
                        txt = str(sub.get("text") or "").strip()
                        if txt:
                            entries.append((float(sub.get("start", 0.0)), float(sub.get("end", 0.5)), txt))
                elif sc.get("narration"):
                    entries.append((float(sc.get("start", 0.0)), float(sc.get("end", 2.0)), str(sc["narration"]).strip()))
        except Exception:
            entries = []

    if not entries and (proj_dir / "spec.json").is_file():
        try:
            sp = json.loads((proj_dir / "spec.json").read_text(encoding="utf-8"))
            cur = 0.2
            for sc in sp.get("scenes", []):
                txt = str(sc.get("narration") or "").strip()
                if txt:
                    dur = max(2.0, round(len(txt) / 4.5, 2))
                    entries.append((cur, cur + dur, txt))
                    cur += dur + 0.2
        except Exception:
            entries = []

    lines: list[str] = []
    for i, (st, en, txt) in enumerate(entries, 1):
        lines.append(f"{i}\n{_fmt_srt_ts(st)} --> {_fmt_srt_ts(max(st + 0.1, en))}\n{txt}\n")
    raw = ("\n".join(lines).strip() + ("\n" if lines else "")).encode("utf-8")
    if lines:
        srt_p.write_bytes(raw)
    return raw


def export_project_gif(
    proj_dir: Path,
    out_gif: Path | None = None,
    width: int = 300,
    fps: int = 12,
    max_colors: int = 112,
    force: bool = False,
) -> Path:
    """Build a crisp 2-pass palette-quantized multi-beat animated GIF highlight from `video.mp4`."""
    import imageio_ffmpeg

    vid = proj_dir / "video.mp4"
    if not vid.is_file():
        raise FileNotFoundError(f"未找到成片 video.mp4: {proj_dir}")
    target_gif = out_gif if out_gif is not None else (proj_dir / "preview.gif")
    if (not force) and target_gif.is_file() and target_gif.stat().st_mtime >= vid.stat().st_mtime and target_gif.stat().st_size > 8000:
        return target_gif

    ff = imageio_ffmpeg.get_ffmpeg_exe()
    # Read duration from timings.json or ffmpeg probe
    dur = 30.0
    tp = proj_dir / "timings.json"
    if tp.is_file():
        try:
            dur = float(json.loads(tp.read_text(encoding="utf-8")).get("total_duration") or 30.0)
        except Exception:
            dur = 30.0
    if dur < 4.0:
        dur = 12.0

    # Sample 3 crisp motion windows across Beat 1, Beat 2, and Beat 3 (0.95s each = 2.85s seamless loop)
    t1 = round(max(1.2, dur * 0.14), 2)
    t2 = round(max(t1 + 1.5, dur * 0.42), 2)
    t3 = round(max(t2 + 1.5, dur * 0.68), 2)
    seg_len = 0.95
    if dur < 8.0:
        fc = f"[0:v]trim=start=0.5:duration={min(2.8, dur - 0.5):.2f},setpts=PTS-STARTPTS,fps={fps},scale={width}:-2:flags=lanczos,split[s0][s1];[s0]palettegen=max_colors={max_colors}:stats_mode=diff[p];[s1][p]paletteuse=dither=bayer:bayer_scale=3"
    else:
        fc = (
            f"[0:v]trim=start={t1}:duration={seg_len},setpts=PTS-STARTPTS[v0];"
            f"[0:v]trim=start={t2}:duration={seg_len},setpts=PTS-STARTPTS[v1];"
            f"[0:v]trim=start={t3}:duration={seg_len},setpts=PTS-STARTPTS[v2];"
            f"[v0][v1][v2]concat=n=3:v=1:a=0,fps={fps},scale={width}:-2:flags=lanczos,split[s0][s1];"
            f"[s0]palettegen=max_colors={max_colors}:stats_mode=diff[p];"
            f"[s1][p]paletteuse=dither=bayer:bayer_scale=3"
        )
    target_gif.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [ff, "-y", "-v", "error", "-i", str(vid), "-filter_complex", fc, "-loop", "0", str(target_gif)],
        check=True,
        creationflags=WIN_NO_WINDOW,
    )
    return target_gif
