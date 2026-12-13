# yt2douyin-skill

<div align="center">

### 抖音官方 `douyin-open-cli` 可视化多账号工作台 · AI 信息差短视频工厂 · 8-Tool MCP Server

> **YouTube / B站 / 抖音对标离线扒稿 & 0–100 爆款评分 → `douyin-open-cli v1.0.12` 多账号合规运营与防自重 → `VoxCPM2` 真人原声零样本克隆 + 实拍硬件 & 30fps 动态 B-Roll 动效成片 + 侧链闪避配乐 + `.srt` 字幕 → 抖音创作者合规待发包 & 8-Tool 标准 MCP Server**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Douyin Open CLI](https://img.shields.io/badge/douyin--open--cli-v1.0.12_Native-10B981)](#为什么做这个项目适配-douyin-open-cli-v1012-真实接口边界)
[![MCP Server](https://img.shields.io/badge/MCP_Server-8_Tools_Zero_Deps-8B5CF6)](#原生-mcp-server8-个标准工具零额外依赖)
[![Render Engine](https://img.shields.io/badge/9:16_30fps-Real_Photo_+_B--Roll_+_SRT-0ea5e9)](#7-套-30fps-专业视觉风格与实拍-b-roll-引擎)

</div>

一套面向 **Antigravity、Claude Code、Codex、Cursor、Claude Desktop** 的跨平台开源 Skill 与本地可视化工厂。不碰网页逆向爬虫、不绑定高价付费视频理解 Key、不盗用海外原片画面，用 **官方合规 CLI + 多平台离线扒稿与真人原声克隆 + 本地 30fps 实拍大图/动态 B-Roll 确定性渲染 + 标准 MCP Server** 打通高质量 AI 信息差短视频全流程。

![yt2douyin Web Studio v2 账号主控、对标离线扒稿与五维评分工作台](assets/web_studio_v2_preview.png)

---

## 7 套 30fps 专业视觉风格与实拍 B-Roll 引擎

告别千篇一律的暗蓝渐变 PPT 模板，内置 **3 套高辨识度 30fps 旗舰实拍/院线模板** + **4 套 `onetake` 瑞士画报风主题**，并支持**真实摄影原图 + 确定性 30fps 帧序列 B-Roll（零 `<video>` 异步黑帧）+ 44.1kHz 立体声侧链闪避 BGM + 自动导出 `.srt` 字幕**：

| 风格 ID (`look`) | 视觉定位 | 核心视听特性 |
| :--- | :--- | :--- |
| **`danche_tech`** | **单车酒吧搞机社风**（硬件硬核拆解） | 纯黑抖音原生底 + NVIDIA 绿标 + 微信实情气泡 + 真实双 GPU 裸板 PCB 拆解图/AD102 红外晶圆 PiP + 30fps 显卡微距 & 本机 `nvidia-smi` 实录 B-Roll + 侧链电子配乐 |
| **`silicon_decode`** | **硅芯解骇 · 冷月风**（芯片架构纪实） | 深灰蓝图暗房 + 拉丝金卡 TITAN RTX 棚拍 + 30fps AD102 5nm 红外晶圆变焦 B-Roll + `D = W × H + b` 4×4 张量矩阵演算 + 实录官网动态视窗 + 史诗纪实配乐 |
| **`cinema_poem`** | **暮色院线胶片风**（深度叙事诗） | Kodak 暖金光晕与胶片暗角 + 无框中英双语字幕 + 大提琴弦乐呼吸式侧链闪避 |
| **`tabletop` / `paper` / `ultramarine` / `dusk`** | **OneTake 瑞士编辑风**（4 套杂志画报） | 连续 2D 建筑画布 + 物理甩镜摄影机 (`expoInOut`) + 向量引导线 + 抖音右侧/底部安全区 |

> **开箱即用瘦身设计**：本仓仅收录 CC0 / CC-BY 实拍原图与种子图（详见 [`assets/real_media/credits.json`](assets/real_media/credits.json)），首次渲染 `danche_tech` / `silicon_decode` 时，`render_short.py` 会自动从种子图离线生成 4 组 30fps 动态 B-Roll 序列帧（无需下载数百 MB 视频素材）。

### 实拍渲染分镜效果图

| 单车酒吧搞机社风 (`danche_tech` · 30fps 实拍硬件 + 本机遥测) | 硅芯解骇冷月风 (`silicon_decode` · 30fps 实拍金卡 + 晶圆变焦) |
| :---: | :---: |
| ![单车酒吧搞机社风实拍分镜](assets/danche_real_broll_sheet.png) | ![硅芯解骇冷月风实拍分镜](assets/westmere_real_broll_sheet.png) |

---

## 为什么做这个项目？（适配 `douyin-open-cli v1.0.12` 真实接口边界）

抖音开放平台在 2026 年 12 月发布官方 `douyin-open-cli` 后，现行 **`v1.0.12`** 已将开放能力收窄为纯合规个人只读接口（`auth login/status/logout`、`video list`、本人 `video text`、`user favorites`），对非本人视频调用 `video text` 会返回 `err_no=28001007`（只能查自己的视频）。

**`yt2douyin-skill` 从底层就围绕 `v1.0.12` 真实边界设计补位闭环**：

| 能力维度 | 裸用官方 CLI / 过时封装 | **`yt2douyin-skill` v2（本项目）** |
| :--- | :--- | :--- |
| **账号安全与国内直连** | 代理环境下扫码/接口易异常 | **100% 官方 OAuth + 强制 `NO_PROXY` 国内直连** + `DOUYIN_OPEN_CLI_AUTH_DIR` 多账号隔离与 24h 倒计时 |
| **他人对标爆款扒稿** | `v1.0.12` 报 `28001007` 拒绝查询 | **内置多平台离线 ASR 补位**（支持 B站 / YouTube / 抖音 / 本地 MP4），自动出逐字稿 + `.srt` + **0–100 五维爆款潜力评分** |
| **配音自然度** | 机械 AI 朗读腔 | **9 秒真人出镜采样 + `VoxCPM2` / `Qwen3-TTS 1.7B` 全韵律零样本克隆** + 共享声线库 + 逐句麦克风录真声 |
| **成片防搬运与精修** | 简单 FFmpeg 切片易判同质化 | **7 套 1080×1920 原创代码舞台 + 实拍图片/30fps B-Roll + 侧链配乐 + 一键导出 `.srt` 进剪映/达芬奇** |
| **账号复盘与健康诊断** | 原始 JSON 输出，无历史留存 | **永久本地分析存档 + 多期快照 SVG 增长曲线 + 0赞/低播健康预警 + UTF-8-BOM Excel CSV / Markdown 导出** |
| **AI Agent 生态** | 需手工拼命令行 | **跨平台 `SKILL.md` + 零依赖 8-Tool 标准 MCP Server (`scripts/mcp_server.py`)** |

---

## 工作流架构

```mermaid
flowchart LR
    A["对标爆款 / 海外选题<br/>(YouTube / B站 / 抖音 / 本地MP4)"] --> B["离线扒稿 + 0-100 爆款评分<br/>voice_cloner.py + studio_addons.py"]
    B --> C["抖音信息差查重与防自重<br/>check_gap.py + douyin-open-cli v1.0.12"]
    C --> D["9s 真人原声采样入库<br/>VoxCPM2 / Qwen3-TTS 1.7B"]
    D --> E["30fps 实拍 + B-Roll 动效合成<br/>render_short.py + 侧链BGM + .SRT"]
    E --> F["Web Studio (127.0.0.1:8788) & 8-Tool MCP<br/>双片同屏对比 / 趋势曲线 / 合规待发包"]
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

打开 `http://127.0.0.1:8788` 即可使用四大工作区：
1. **📊 账号主控与百宝箱**：左侧多账号隔离槽位 + 高清扫码弹窗 + `NO_PROXY` 国内直连；作品深度分析持久化存档、**多期快照 SVG 增长趋势曲线**、**0赞/低播健康收口预警**；**🔥 对标扒稿 & 六步拆片**（支持 B站/油管/抖音/本地 MP4 离线扒稿、同步偷 9s 真人声线、0–100 五维评分并一键按所选风格创建项目）。
2. **🎞️ 视频素材库**：`output/video_projects/` 无限扩展归档、关键词/状态筛选、本地 `.mp4` 导入、**任意双片同屏 A/B 对比播放**。
3. **🎬 创作与真声工坊**：切换 7 套视觉风格、支持 **YouTube / B站** 一键采声入共享声线库、单句试听、麦克风逐句直录、**一键导出 `.SRT` 字幕**。
4. **🚀 抖音发布台**：合规发布包一键复制标题/话题/置顶评论 + 导出 `.SRT` + 素材目录定位与创作者中心直达。

### 3. 命令行一键渲染内置实拍示例

仓库内置 5 套完整示例分镜：
- [`examples/qwen4-danche-real-broll/spec.json`](examples/qwen4-danche-real-broll/spec.json)（单车酒吧搞机社风 · 30fps 实拍硬件 + 本机遥测）
- [`examples/jev-westmere-silicon/spec.json`](examples/jev-westmere-silicon/spec.json)（硅芯解骇冷月风 · 30fps 金卡实拍 + 硅芯变焦 + 官网实录）
- [`examples/jev-cinema-poem/spec.json`](examples/jev-cinema-poem/spec.json)（暮色院线胶片风 · 30fps 暖金双语 + 大提琴侧链配乐）
- [`examples/jev-307w-onetake/spec.json`](examples/jev-307w-onetake/spec.json)（OneTake 瑞士画报风）
- [`examples/qwen4-35b-a3b/spec.json`](examples/qwen4-35b-a3b/spec.json)（Qwen4 极简对比示例 + 脱敏查重报告）

```bash
# 1) 从 YouTube 或 B站采集 9 秒真人参考声线（支持直接填 B站 BV 链接或油管链接）
python scripts/voice_cloner.py sample \
  --source "https://www.bilibili.com/video/BV1mikpzNER8/" \
  --out output/demo/ref_voice.wav --start 4 --duration 9

# 2) 渲染 1080x1920 @ 30fps 成片 + 封面 + 6 帧效果图 + subtitles.srt
python scripts/render_short.py \
  --spec examples/jev-westmere-silicon/spec.json \
  --out-dir output/demo

# 3) 合规规格校验并生成创作者中心待发包
python scripts/publish_guard.py \
  --spec examples/jev-westmere-silicon/spec.json \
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

暴露的 8 个工具：
- `yt2douyin_status`：检测官方 `douyin-open-cli` 登录态、24h 倒计时、素材数与声线库
- `yt2douyin_list_projects` / `yt2douyin_list_voices`：检索本地全部视频项目与真人声线库
- `yt2douyin_check_gap`：运行抖音信息差查重与防自重报告
- `yt2douyin_transcribe_and_breakdown`：对标视频多平台离线扒稿 + 0–100 五维评分 + 可选同步采 9s 声线
- `yt2douyin_create_project` / `yt2douyin_render_project`：按 7 套风格创建并渲染 `mp4` + `cover.png` + `subtitles.srt`
- `yt2douyin_account_review`：拉取本人作品与收藏夹生成深度诊断、增长曲线与低播健康预警

本地自检：`python scripts/mcp_server.py --self-test`

---

## 接入 AI Agent Skill

将本仓库复制到对应 Agent 的 Skill 目录即可自动发现 [`SKILL.md`](SKILL.md)：
- **Antigravity**: `~/.gemini/config/skills/yt2douyin-info-gap/`
- **Claude Code**: `~/.claude/skills/yt2douyin-info-gap/`
- **Codex**: `~/.codex/skills/yt2douyin-info-gap/`

---

## 目录结构

```text
yt2douyin-skill/
├── SKILL.md                              # 跨 Agent 通用技能说明书
├── README.md                             # 项目文档
├── requirements.txt                      # Python 依赖（自动内置 FFmpeg）
├── templates/
│   ├── danche_hardware_explainer.html    # 单车酒吧搞机社风（30fps 实拍硬件 + PCB + 实时遥测 B-Roll）
│   ├── silicon_matrix_explainer.html     # 硅芯解骇冷月风（30fps 金卡实拍 + 硅芯变焦 + 4x4 矩阵）
│   ├── cinema_poem_explainer.html        # 暮色院线胶片风（30fps 暖金双语 + 呼吸字幕）
│   └── vertical_explainer.html           # OneTake 瑞士编辑风 4 套连续 2D 镜运舞台
├── web/
│   └── index.html                        # 账号为主 · 多视频素材库 Web Studio 前端
├── scripts/
│   ├── mcp_server.py                     # 零依赖 8-Tool 标准 MCP Server (stdio JSON-RPC 2.0)
│   ├── web_studio.py                     # Python 标准库网页后台服务 (127.0.0.1:8788)
│   ├── studio_addons.py                  # 多账号隔离、离线扒稿评分、趋势曲线、健康预警、SRT 导出
│   ├── voice_cloner.py                   # YouTube/B站/抖音/本地 采样 + 离线 ASR + VoxCPM2/Qwen3-TTS 克隆
│   ├── render_short.py                   # 30fps 实拍混合渲染 + 侧链 BGM + 自动 B-Roll 补全 + .SRT 导出
│   ├── check_gap.py                      # 抖音信息差查重与官方 CLI 防自重
│   ├── publish_guard.py                  # 抖音成片规格质检与创作者中心待发包
│   ├── publish_youtube.py                # YouTube Shorts 待发包与 Data API v3 上传
│   ├── setup_env.ps1 / .sh               # 官方 douyin-open-cli 与 Python 环境引导
│   └── START-WEB-STUDIO-SILENT.vbs       # Windows 静默无黑框后台启动脚本
├── examples/                             # 5 套完整实测分镜示例（含 3 套 30fps 实拍/院线范本）
└── assets/
    ├── real_media/                       # CC0 / CC-BY 硬件/晶圆实拍原图与 credits.json 归属清单
    ├── bgm/                              # Kevin MacLeod (CC BY 4.0) 轻量化立体声配乐底轨
    └── *.png                             # Web Studio 与分镜实拍效果图
```

## 合规与版权归属声明
- 本项目与字节跳动 / 抖音官方无隶属关系，仅调用公开的官方 `douyin-open-cli` 命令行工具，**不包含任何逆向签名或风控绕过代码**。
- `assets/real_media/` 中的实拍硬件/硅芯摄影图片与 `assets/bgm/` 配乐均采用 CC0 / CC BY 3.0 / CC BY-SA 4.0 / CC BY 4.0 开源许可，完整来源与作者署名见 [`assets/real_media/credits.json`](assets/real_media/credits.json)。
- 使用真人音色克隆请仅用于经授权或合规学习演示场景；发布含 AI 配音或代码渲染画面的内容时，请按平台规范勾选「AI 生成内容」声明。
- `.gitignore` 已默认排除 `output/`、`config/` 及所有凭据、二维码和个人数据，二次开发切勿提交任何 Token 或 `open_id`。

## License
[MIT](LICENSE)
