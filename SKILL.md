---
name: yt2douyin-info-gap
description: >-
  跨平台「YouTube/B站/抖音对标爆款离线扒稿与 0-100 评分 → 官方 douyin-open-cli v1.0.12
  信息差查重与多账号复盘 → VoxCPM2 真人原声克隆 + 30fps 实拍硬件/B-Roll 原创动效重制 + .SRT
  字幕 → 合规待发包 & 8-Tool MCP Server」全流程 Agent Skill。适配 Antigravity、Claude Code、
  Codex、Cursor，零逆向爬虫风险。
---

# yt2douyin-info-gap

将海外 YouTube 与全网高赞硬核技术拆解，经**信息差查重**、**多平台离线扒稿 + 0–100 评分**、**真人零样本原声克隆**与 **30fps 实拍硬件/动态 B-Roll 原创舞台** 转化为 100% 原创 9:16 抖音知识短片，并内置 **8-Tool 标准 MCP Server** 与 **账号为主 Web Studio**。

## 真实 CLI 能力边界（以 `douyin-open-cli v1.0.12` 实测为准）

- `auth login --begin` / `--complete` / `auth status` / `auth logout`（强制 `NO_PROXY=*` 国内直连，单次有效 24 小时，支持 `DOUYIN_OPEN_CLI_AUTH_DIR` 多账号隔离）
- `video list --count 30`（本人已发作品查询与趋势复盘）
- `video text --data @FILE`（官方 `v1.0.12` 仅限本人作品；他人公开视频会返回 `28001007`）
- `user favorites --count 20`（本人收藏夹对标分析）
- `self update --check`（检查官方更新）

> **合规补位机制**：当需要对标拆解**非本人公开视频**（YouTube / B站 / 抖音同步稿 / 本地 MP4）时，使用 `scripts/voice_cloner.py transcribe` 或 Web Studio「🔥 对标扒稿 & 六步拆片」自动走离线 ASR 出逐字稿 + `.srt` + 可选同步采集 9s 真人原声，同时输出 0–100 五维爆款潜力评分。

---

## 7 套 30fps / 24fps 视觉风格 (`spec.json` `"look"` 字段)

1. **`danche_tech`（单车酒吧搞机社风 · 30fps）**：纯黑底 + NVIDIA 绿标 + 微信实情对话气泡 + 真实双 GPU 裸板 PCB 拆解图 / AD102 红外晶圆 PiP + 30fps 显卡微距 & `nvidia-smi` 实时遥测 B-Roll + 侧链电子 BGM（模板：`templates/danche_hardware_explainer.html`，示例：`examples/qwen4-danche-real-broll/spec.json`）。
2. **`silicon_decode`（硅芯解骇冷月风 · 30fps）**：深灰蓝图暗房 + 拉丝金卡 TITAN RTX 棚拍 + 30fps AD102 红外晶圆变焦 B-Roll + `D = W × H + b` 4×4 张量矩阵演算 + 官网实录 B-Roll + 纪实配乐（模板：`templates/silicon_matrix_explainer.html`，示例：`examples/jev-westmere-silicon/spec.json`）。
3. **`cinema_poem`（暮色院线胶片风 · 30fps）**：Kodak 暖金胶片光晕 + 无框中英双语字幕 + 大提琴侧链配乐（模板：`templates/cinema_poem_explainer.html`，示例：`examples/jev-cinema-poem/spec.json`）。
4. **`tabletop` / `paper` / `ultramarine` / `dusk`（OneTake 瑞士编辑风 · 24fps）**：连续 2D 画布物理甩镜舞台（模板：`templates/vertical_explainer.html`）。

---

## 4 阶段标准作业流程（SOP）

### Stage 1 · 对标扒稿、0–100 爆款评分与真人声线采样
1. **离线扒稿 + 同期采声（绕过 `28001007`）**：
   ```bash
   python scripts/voice_cloner.py transcribe \
     --source "https://www.bilibili.com/video/BV1mikpzNER8/" \
     --max-sec 75 \
     --sample-voice-out output/active_voice/ref_voice.wav --sample-start 4
   ```
   （支持 YouTube、B站、本地 MP4 与国内直连路由；也可通过 `voice_cloner.py sample` 单独采 9s 真人原声。）
2. **去 AI 味口播红线**：
   - 严禁出现「炸翻了、王炸、黑科技、降维打击、史诗级、第一招/第二招、总而言之」等营销号八股词。
   - 坚持 **`narration`（画面字幕保留专业英文数字）与 `tts_text`（自然口语中文读音）分离**。
   - 单幕 1 个核心数字或反差，优先 20–45 秒强信息密度结构。

### Stage 2 · 抖音信息差查重与防自重（`scripts/check_gap.py`）
```bash
python scripts/check_gap.py \
  --topic "Qwen4-35B-A3B" \
  --keywords "Qwen4-35B" "千问4 35B" \
  --depth-terms "N-gram" "20.5B" "Strata" \
  --web-hits 0 \
  --out-dir output/qwen4-35b-a3b
```
判定 `VACUUM` / `SHALLOW_NEWS` / `SATURATED`。

### Stage 3 · 30fps 实拍 + 动态 B-Roll 原创渲染与 `.SRT` 导出（`scripts/render_short.py`）
```bash
python scripts/render_short.py \
  --spec examples/qwen4-danche-real-broll/spec.json \
  --out-dir output/video_projects/demo_run
```
- 首次运行 `danche_tech` / `silicon_decode` 时自动调用 `ensure_real_broll_frames()` 从 CC0/CC-BY 种子图生成 30fps B-Roll 帧缓存（零外部大文件依赖）。
- 同步产出：`video.mp4`（1080×1920 H.264/AAC 44.1kHz 侧链配乐）、`cover.png`（兼顾 3:4 主页安全区）、`storyboard_sheet.png`（6 帧实拍分镜图）、`subtitles.srt`（标准 SubRip 字幕，支持直接拖入剪映/达芬奇）。
- 如仅调视觉排版、保留原声克隆音频，可加 `--render-only` 秒级复渲染。
- **强制视觉自检**：每次成片必检查 `cover.png` 与 `storyboard_sheet.png`，确认零乱码、零遮挡、严格避开抖音右侧 148px 图标区与底部 315px 文案区。

### Stage 4 · 合规预检、Web Studio 对比与 MCP 调用
1. 合规规格质检与待发包生成：
   ```bash
   python scripts/publish_guard.py \
     --spec examples/qwen4-danche-real-broll/spec.json \
     --media-dir output/video_projects/demo_run
   ```
2. **本地可视化工作台（`http://127.0.0.1:8788`）**：
   - Windows 无黑框启动：`wscript.exe //B //Nologo scripts\START-WEB-STUDIO-SILENT.vbs`
   - 跨平台启动：`python scripts/web_studio.py --port 8788 --open`
   - 包含：多账号隔离中心、作品永久分析存档 + **多期 SVG 增长趋势曲线** + **0赞/低播健康预警**、对标离线扒稿+采声+评分、视频素材库双片同屏对比、`.SRT` 一键导出与抖音合规发布台。
3. **标准 8-Tool MCP Server**：
   - `python scripts/mcp_server.py`（自检：`python scripts/mcp_server.py --self-test`），向任意 MCP 客户端暴露状态检查、项目/声线检索、查重、离线扒稿评分、创建/渲染项目与账号复盘工具。

## 安全与合规红线
- **绝不提交凭据**：严禁在公开仓库包含 Token、Cookie、登录二维码或个人 `open_id`。
- **绝不分发闭源二进制**：通过 `scripts/setup_env.ps1` / `setup_env.sh` 从官方 CDN 安装 `douyin-open-cli`。
- **绝不盗搬原片**：画面基于代码渲染与 CC0/CC-BY 实拍原图合成，发布时按抖音社区规范勾选「AI 生成内容」标识。
