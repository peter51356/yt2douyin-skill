# yt2douyin-skill

<div align="center">

### 抖音官方 `douyin-open-cli` 可视化多账号工作台 · 10 大风格 AI 短视频工厂 · 8-Tool MCP Server

> **YouTube / B站 / 抖音对标离线扒稿 & 0–100 爆款评分 → `douyin-open-cli v1.0.12` 多账号合规运营与防自重 → `VoxCPM2` 真人原声零样本克隆 + 10 大 30fps 实拍/动效/手绘/雷达视觉风格 + 侧链配乐 + `.SRT` / `.GIF` 导出 → 抖音合规待发包 & 8-Tool MCP Server**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Douyin Open CLI](https://img.shields.io/badge/douyin--open--cli-v1.0.12_Native-10B981)](#为什么做这个项目适配-douyin-open-cli-v1012-真实接口边界)
[![Visual Styles](https://img.shields.io/badge/Visual_Styles-10_Engines_30fps-ff6b35)](#10-大-30fps-视觉风格与实时动态预览)
[![MCP Server](https://img.shields.io/badge/MCP_Server-8_Tools_Zero_Deps-8B5CF6)](#原生-mcp-server8-个标准工具零额外依赖)

</div>

一套面向 **Antigravity、Claude Code、Codex、Cursor、Claude Desktop** 的跨平台开源 Skill 与本地可视化工厂。不碰网页逆向爬虫、不绑定高价付费视频理解 Key、不盗用海外原片画面，用 **官方合规 CLI + 多平台离线扒稿与真人原声克隆 + 10 大 30fps 实拍/动效渲染引擎 + 标准 MCP Server** 一键打通高完播短视频全流程。

---

## 10 大 30fps 视觉风格与实时动态预览

![6 大 30fps 实拍与动效风格实时动态预览墙](assets/styles_wall_anim.gif)

### 6 大 30fps 旗舰风格实机动态 GIF（全部内含实拍大图、动态 B-Roll、Canvas/SVG 动效与侧链配乐）

| 🔧 单车酒吧搞机社风 (`danche_tech`) | 🔬 硅芯解骇冷月风 (`silicon_decode`) | 🍎 苹果发布会 Bento 风 (`apple_keynote`) |
| :---: | :---: | :---: |
| ![danche_tech 动图](assets/style_gifs/danche_tech.gif) | ![silicon_decode 动图](assets/style_gifs/silicon_decode.gif) | ![apple_keynote 动图](assets/style_gifs/apple_keynote.gif) |
| 纯黑原生底 + 微信气泡 + 真实双 PCB 拆解 + 本机 `nvidia-smi` 实录 | 蓝图暗房 + 拉丝金卡 TITAN 棚拍 + 红外晶圆变焦 + 4×4 矩阵 | WWDC 流体极光 Canvas + 毛玻璃 Bento 网格 + 弹性跑分环 |

| ⚡ 赛博情报雷达 HUD 风 (`cyber_radar`) | ✏️ 手绘白板费曼笔记风 (`whiteboard_sketch`) | 🎞️ 暮色院线胶片风 (`cinema_poem`) |
| :---: | :---: | :---: |
| ![cyber_radar 动图](assets/style_gifs/cyber_radar.gif) | ![whiteboard_sketch 动图](assets/style_gifs/whiteboard_sketch.gif) | ![cinema_poem 动图](assets/style_gifs/cinema_poem.gif) |
| 360° 旋转雷达锁定 + 激光扫描线 + 实时双通道示波器 | 暖白点阵笔记 + 30fps 自绘制红蓝墨迹箭头 + 拍立得贴纸实拍 | Kodak 暖金胶片光晕 + 无框中英双语字幕 + 大提琴呼吸配乐 |

此外还内置 **4 套 `onetake` 瑞士编辑风连续 2D 镜运主题**（`tabletop` 暖白画报 / `paper` 极简白纸 / `ultramarine` 克莱因蓝 / `dusk` 暗夜紫胶片），**全套共 10 种视觉风格**，且所有 30fps 模板均兼容通用 4 拍脚本，在网页工坊里点击动图即可一键无损换肤！

> **开箱即用瘦身设计**：仓库仅收录 CC0 / CC-BY 实拍原图与种子图（详见 [`assets/real_media/credits.json`](assets/real_media/credits.json)），首次渲染任意实拍风格时，`render_short.py` 会自动离线生成 30fps 动态 B-Roll 序列帧（无需另下数百 MB 素材）。

---

## Web Studio v3：账号为主 + 10 大风格动态预览墙 + 对标离线扒稿

![yt2douyin Web Studio v3 10大风格动态预览墙与创作工坊](assets/web_studio_v3_anim_gallery.png)

![yt2douyin Web Studio v2 账号主控、对标离线扒稿与五维评分工作台](assets/web_studio_v2_preview.png)

打开 `http://127.0.0.1:8788` 即可使用四大主工作区：
1. **📊 账号主控与百宝箱**：左侧多账号隔离槽位（`DOUYIN_OPEN_CLI_AUTH_DIR`）+ 高清扫码弹窗 + `NO_PROXY` 国内直连；作品深度分析持久化存档、**多期快照 SVG 增长趋势曲线**、**0赞/低播健康收口预警**；**🔥 对标扒稿 & 六步拆片**（支持 B站/油管/抖音/本地 MP4 离线扒稿、同步偷 9s 真人声线、0–100 五维评分并按所选风格一键建项）。
2. **🎞️ 视频素材库**：`output/video_projects/` 无限归档、状态筛选、本地 `.mp4` 导入、**任意双片同屏 A/B 对比播放**。
3. **🎬 创作与真声工坊**：**10 大视觉风格动态 GIF 预览墙（点击即切换）**、支持 **YouTube / B站** 一键采声入共享声线库、单句试听、麦克风逐句直录、一键导出 **`.SRT` 字幕** 与 **12fps 高清多幕动态 `.GIF`**。
4. **🚀 抖音发布台**：一键复制标题/话题/置顶评论、导出 `.SRT` 与动态 `.GIF`、定位素材目录并直达创作者中心。

---

## 为什么做这个项目？（适配 `douyin-open-cli v1.0.12` 真实接口边界）

抖音开放平台现行 **`douyin-open-cli v1.0.12`** 仅开放纯合规个人只读接口（`auth login/status/logout`、`video list`、本人 `video text`、`user favorites`），查询非本人视频逐字稿会返回 `err_no=28001007`。

| 能力维度 | 裸用官方 CLI / 过时封装 | **`yt2douyin-skill`（本项目）** |
| :--- | :--- | :--- |
| **账号安全与国内直连** | 代理环境下扫码易失败 | **100% 官方 OAuth + 强制 `NO_PROXY` 国内直连** + 多账号凭据隔离与 24h 倒计时 |
| **他人对标爆款扒稿** | `v1.0.12` 报 `28001007` 拒查 | **多平台离线 ASR 补位**（B站 / YouTube / 抖音 / 本地 MP4）→ 自动出逐字稿 + `.srt` + **0–100 五维评分** |
| **配音自然度** | 机械 AI 朗读腔 | **9 秒真人出镜采样 + `VoxCPM2` / `Qwen3-TTS 1.7B` 全韵律零样本克隆** + 共享声线库 + 逐句录真声 |
| **成片辨识度与精修** | 单一黑底 PPT / 简单切片 | **10 大风格（含实拍硬件、30fps B-Roll、雷达HUD、手绘白板、苹果Bento）+ 侧链 BGM + `.SRT` & `.GIF` 导出** |
| **账号复盘与健康诊断** | 原始 JSON 无留存 | **本地永久分析存档 + 多期 SVG 增长趋势曲线 + 低播/0赞预警 + CSV / Markdown 导出** |
| **AI Agent 生态** | 需手拼命令行 | **跨平台 `SKILL.md` + 零依赖 8-Tool 标准 MCP Server (`scripts/mcp_server.py`)** |

---

## 工作流架构

```mermaid
flowchart LR
    A["对标爆款 / 海外选题<br/>(YouTube / B站 / 抖音 / 本地MP4)"] --> B["离线扒稿 + 0-100 五维评分<br/>voice_cloner.py + studio_addons.py"]
    B --> C["抖音信息差查重与防自重<br/>check_gap.py + douyin-open-cli v1.0.12"]
    C --> D["9s 真人原声采样入库<br/>VoxCPM2 / Qwen3-TTS 1.7B"]
    D --> E["10 大风格 30fps 实拍/动效渲染<br/>render_short.py + 侧链BGM + .SRT + .GIF"]
    E --> F["Web Studio (127.0.0.1:8788) & 8-Tool MCP<br/>动态预览墙 / 趋势曲线 / 合规待发包"]
```

---

## 快速开始

### 1. 一键安装依赖与官方 `douyin-open-cli`

> 遵循合规原则，本仓**不打包字节闭源二进制文件**，引导脚本直接从抖音官方 CDN 安装。

**Windows (PowerShell):**
```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/setup_env.ps1
```

**macOS / Linux:**
```sh
sh scripts/setup_env.sh
```

### 2. 启动本地 Web Studio 工作台

```bash
python scripts/web_studio.py --port 8788 --open
# Windows 静默无黑框后台启动：
# wscript.exe //B //Nologo scripts/START-WEB-STUDIO-SILENT.vbs
```

### 3. 命令行一键渲染内置 8 套示例分镜

- [`examples/qwen4-danche-real-broll/spec.json`](examples/qwen4-danche-real-broll/spec.json) — `danche_tech` 单车酒吧搞机社风
- [`examples/jev-westmere-silicon/spec.json`](examples/jev-westmere-silicon/spec.json) — `silicon_decode` 硅芯解骇冷月风
- [`examples/jev-apple-keynote/spec.json`](examples/jev-apple-keynote/spec.json) — `apple_keynote` 苹果发布会 Bento 风
- [`examples/qwen4-cyber-radar/spec.json`](examples/qwen4-cyber-radar/spec.json) — `cyber_radar` 赛博情报雷达 HUD 风
- [`examples/qwen4-whiteboard-sketch/spec.json`](examples/qwen4-whiteboard-sketch/spec.json) — `whiteboard_sketch` 手绘白板费曼笔记风
- [`examples/jev-cinema-poem/spec.json`](examples/jev-cinema-poem/spec.json) — `cinema_poem` 暮色院线胶片风
- [`examples/jev-307w-onetake/spec.json`](examples/jev-307w-onetake/spec.json) — `tabletop` OneTake 瑞士画报风
- [`examples/qwen4-35b-a3b/spec.json`](examples/qwen4-35b-a3b/spec.json) — Qwen4 极简对比 + 脱敏查重报告

```bash
# 1) 从 YouTube 或 B站采集 9 秒真人参考声线
python scripts/voice_cloner.py sample \
  --source "https://www.bilibili.com/video/BV1mikpzNER8/" \
  --out output/demo/ref_voice.wav --start 4 --duration 9

# 2) 渲染 1080x1920 @ 30fps 成片 + 封面 + 6 帧效果图 + subtitles.srt
python scripts/render_short.py \
  --spec examples/jev-apple-keynote/spec.json \
  --out-dir output/demo

# 3) 合规规格校验并生成创作者中心待发包
python scripts/publish_guard.py \
  --spec examples/jev-apple-keynote/spec.json \
  --media-dir output/demo
```

---

## 原生 MCP Server（8 个标准工具，零额外依赖）

`scripts/mcp_server.py` 基于纯 Python 标准库实现标准 JSON-RPC 2.0 `stdio` MCP 协议，可直接接入 **Antigravity、Claude Desktop、Cursor、Windsurf**：

```json
{
  "mcpServers": {
    "yt2douyin": {
      "command": "python",
      "args": ["/path/to/yt2douyin-skill/scripts/mcp_server.py"]
    }
  }
}
```

暴露的 8 个工具：`yt2douyin_status` · `yt2douyin_list_projects` · `yt2douyin_list_voices` · `yt2douyin_check_gap` · `yt2douyin_transcribe_and_breakdown` · `yt2douyin_create_project` · `yt2douyin_render_project` · `yt2douyin_account_review`。本地自检：`python scripts/mcp_server.py --self-test`。

---

## 目录结构

```text
yt2douyin-skill/
├── SKILL.md                              # 跨 Agent 通用技能说明书
├── README.md                             # 项目文档（含动态 GIF 联播墙）
├── requirements.txt                      # Python 依赖（自动内置 FFmpeg）
├── templates/
│   ├── danche_hardware_explainer.html    # 🔧 单车酒吧搞机社风（30fps 实拍硬件 + PCB + 遥测）
│   ├── silicon_matrix_explainer.html     # 🔬 硅芯解骇冷月风（30fps 金卡实拍 + 硅芯变焦 + 矩阵）
│   ├── apple_keynote_bento.html          # 🍎 苹果发布会 Bento 风（30fps 极光 Canvas + 毛玻璃网格）
│   ├── cyber_radar_hud.html              # ⚡ 赛博情报雷达 HUD 风（30fps 旋转雷达 + 示波器）
│   ├── whiteboard_feynman.html           # ✏️ 手绘白板费曼笔记风（30fps 自绘制墨迹 + 拍立得实拍）
│   ├── cinema_poem_explainer.html        # 🎞️ 暮色院线胶片风（30fps 暖金双语 + 大提琴侧链）
│   └── vertical_explainer.html           # 📰 OneTake 瑞士编辑风（4 套 24fps 连续 2D 镜运主题）
├── web/
│   └── index.html                        # 账号为主 · 10大风格动图墙 · Web Studio 前端
├── scripts/
│   ├── mcp_server.py                     # 零依赖 8-Tool 标准 MCP Server
│   ├── web_studio.py                     # 本地网页后台 (127.0.0.1:8788，含 .SRT / .GIF 导出)
│   ├── studio_addons.py                  # 多账号隔离、离线扒稿评分、趋势曲线、健康预警、GIF/SRT 导出
│   ├── voice_cloner.py                   # YouTube/B站/抖音/本地 采样 + 离线 ASR + VoxCPM2/Qwen3-TTS 克隆
│   ├── render_short.py                   # 30fps 实拍混合渲染 + 侧链 BGM + 自动 B-Roll 补全 + .SRT
│   ├── check_gap.py / publish_guard.py / publish_youtube.py
│   └── setup_env.ps1 / .sh / START-WEB-STUDIO-SILENT.vbs
├── examples/                             # 8 套完整实测分镜示例
└── assets/
    ├── styles_wall_anim.gif              # 6 大 30fps 风格实时联播动画墙
    ├── style_gifs/*.gif                  # 7 套风格独立循环动态预览 GIF
    ├── real_media/                       # CC0 / CC-BY 实拍原图与 credits.json 归属清单
    ├── bgm/                              # Kevin MacLeod (CC BY 4.0) 立体声配乐底轨
    └── *.png                             # Web Studio 与高分辨率分镜实拍效果图
```

## 合规与版权归属声明
- 本项目与字节跳动 / 抖音官方无隶属关系，仅调用公开的官方 `douyin-open-cli` 命令行工具，**不包含任何逆向签名或风控绕过代码**。
- `assets/real_media/` 实拍图片与 `assets/bgm/` 配乐均采用 CC0 / CC BY 3.0 / CC BY-SA 4.0 / CC BY 4.0 许可，完整归属见 [`assets/real_media/credits.json`](assets/real_media/credits.json)。
- 发布含 AI 配音或代码渲染画面的内容时，请按抖音社区规范勾选「AI 生成内容」声明；`.gitignore` 默认排除 `output/`、`config/` 及所有个人凭据。

## License
[MIT](LICENSE)
