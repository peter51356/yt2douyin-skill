---
name: yt2douyin-info-gap
description: >-
  跨平台「YouTube/B站/抖音对标爆款离线扒稿与 0-100 评分 → 官方 douyin-open-cli v1.0.12
  信息差查重与多账号复盘 → VoxCPM2 真人原声克隆 + 10 大风格 30fps 实拍硬件/B-Roll/手绘/雷达/Bento
  原创动效重制 + .SRT 字幕 & 动态 .GIF 导出 → 合规待发包 & 8-Tool MCP Server」全流程 Agent Skill。
  适配 Antigravity、Claude Code、Codex、Cursor，零逆向爬虫风险。
---

# yt2douyin-info-gap

将海外 YouTube 与全网高赞硬核技术拆解，经**信息差查重**、**多平台离线扒稿 + 0–100 评分**、**真人零样本原声克隆**与 **10 大 30fps/24fps 原创视觉舞台** 转化为 100% 原创 9:16 抖音知识短片，并内置 **8-Tool 标准 MCP Server**、**动态 GIF 预览墙**与 **账号为主 Web Studio**。

## 真实 CLI 能力边界（以 `douyin-open-cli v1.0.12` 实测为准）

- `auth login --begin` / `--complete` / `auth status` / `auth logout`（强制 `NO_PROXY=*` 国内直连，单次有效 24 小时，支持 `DOUYIN_OPEN_CLI_AUTH_DIR` 多账号隔离）
- `video list --count 30`（本人已发作品查询与趋势复盘）
- `video text --data @FILE`（官方 `v1.0.12` 仅限本人作品；他人公开视频返回 `28001007`）
- `user favorites --count 20`（本人收藏夹对标分析）
- `self update --check`（检查官方更新）

> **合规补位机制**：当需要对标拆解**非本人公开视频**（YouTube / B站 / 抖音同步稿 / 本地 MP4）时，使用 `scripts/voice_cloner.py transcribe` 或 Web Studio「🔥 对标扒稿 & 六步拆片」自动走离线 ASR 出逐字稿 + `.srt` + 可选同步采集 9s 真人原声，同时输出 0–100 五维爆款潜力评分。

---

## 10 大视觉风格 (`spec.json` `"look"` 字段，支持一键无损切换)

1. **`danche_tech`（🔧 单车酒吧搞机社风 · 30fps）**：纯黑底 + NVIDIA 绿标 + 微信气泡 + 真实双 PCB 拆解图 / AD102 红外晶圆 PiP + 30fps 显卡微距 & `nvidia-smi` 实时遥测 B-Roll + 侧链电子 BGM（`templates/danche_hardware_explainer.html`）。
2. **`silicon_decode`（🔬 硅芯解骇冷月风 · 30fps）**：深灰蓝图暗房 + 拉丝金卡 TITAN RTX 棚拍 + 30fps AD102 红外晶圆变焦 B-Roll + `D = W × H + b` 4×4 张量矩阵演算 + 官网实录 B-Roll + 纪实配乐（`templates/silicon_matrix_explainer.html`）。
3. **`apple_keynote`（🍎 苹果发布会 Bento 风 · 30fps）**：WWDC 暗黑流体极光 Canvas + 毛玻璃 Bento 网格卡片 + 弹性跑分胶囊条与进度环 + 实拍玻璃视窗 + macOS 终端（`templates/apple_keynote_bento.html`）。
4. **`cyber_radar`（⚡ 赛博情报雷达 HUD 风 · 30fps）**：暗夜战术栅格 + 360° 旋转雷达锁定 Canvas + 激光扫描线实拍框 + 实时双通道示波器 + 战术命令上行（`templates/cyber_radar_hud.html`）。
5. **`whiteboard_sketch`（✏️ 手绘白板·费曼笔记风 · 30fps）**：暖白点阵笔记本 + 30fps 自绘制红蓝绿手绘 SVG 墨迹箭头/勾选圈与黄色荧光笔 + 胶带贴纸拍立得实拍 + 高对比浅色字幕条（`templates/whiteboard_feynman.html`）。
6. **`cinema_poem`（🎞️ 暮色院线胶片风 · 30fps）**：Kodak 暖金胶片光晕 + 无框中英双语字幕 + 大提琴侧链配乐（`templates/cinema_poem_explainer.html`）。
7. **`tabletop` / `paper` / `ultramarine` / `dusk`（📰 OneTake 瑞士编辑风 · 4 套 24fps）**：连续 2D 画布物理甩镜舞台（`templates/vertical_explainer.html`）。

---

## 4 阶段标准作业流程（SOP）

### Stage 1 · 对标扒稿、0–100 爆款评分与真人声线采样
```bash
python scripts/voice_cloner.py transcribe \
  --source "https://www.bilibili.com/video/BV1mikpzNER8/" \
  --max-sec 75 \
  --sample-voice-out output/active_voice/ref_voice.wav --sample-start 4
```
- 严禁营销号八股词（「炸翻了、王炸、黑科技、降维打击、史诗级、第一招/第二招、总而言之」）。
- 坚持 `narration`（画面字幕保留英文数字）与 `tts_text`（自然中文口语读音）分离。

### Stage 2 · 抖音信息差查重与防自重（`scripts/check_gap.py`）
```bash
python scripts/check_gap.py \
  --topic "Qwen4-35B-A3B" \
  --keywords "Qwen4-35B" "千问4 35B" \
  --depth-terms "N-gram" "20.5B" "Strata" \
  --web-hits 0 \
  --out-dir output/qwen4-35b-a3b
```

### Stage 3 · 30fps 实拍/动效渲染、`.SRT` 字幕与动态 `.GIF` 导出
```bash
python scripts/render_short.py \
  --spec examples/jev-apple-keynote/spec.json \
  --out-dir output/video_projects/demo_run
```
- 首次渲染实拍风格自动调用 `ensure_real_broll_frames()` 从 CC0/CC-BY 种子图生成 30fps B-Roll 缓存。
- 同步产出：`video.mp4`、`cover.png`、`storyboard_sheet.png`、`subtitles.srt`；在 Web Studio 可一键导出 `12fps` 多幕循环动态 `.GIF`（`GET /api/projects/export.gif`）。
- 每次成片必做视觉自检，确认无乱码、无重叠、严格避开抖音右侧 148px 与底部 315px 安全区。

### Stage 4 · 合规预检、Web Studio 动图墙与 8-Tool MCP Server
- 合规质检：`python scripts/publish_guard.py --spec <spec.json> --media-dir <out_dir>`
- 本地可视化工作台（`http://127.0.0.1:8788`）：`wscript.exe //B //Nologo scripts\START-WEB-STUDIO-SILENT.vbs` 或 `python scripts/web_studio.py --port 8788 --open`
- 标准 8-Tool MCP Server：`python scripts/mcp_server.py`（自检：`python scripts/mcp_server.py --self-test`）

## 安全与合规红线
- **绝不提交凭据**：严禁包含 Token、Cookie、登录二维码或个人 `open_id`。
- **绝不分发闭源二进制**：通过 `scripts/setup_env.ps1` / `setup_env.sh` 从官方 CDN 安装 `douyin-open-cli`。
- **绝不盗搬原片**：画面基于代码与 CC0/CC-BY 实拍原图合成，发布时按规范勾选「AI 生成内容」标识。
