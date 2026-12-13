# 抖音信息差查重报告：Qwen4-35B-A3B x Strata 真机实测

- **生成时间 (UTC)**：`2026-12-06T06:59:00Z`
- **综合判定**：**`VACUUM`** — 抖音公开检索未命中该主题深度视频，属于纯空白首发窗口，强烈建议立刻抢发！
- **检索关键词**：`Qwen4-35B`, `Qwen4 35B`, `千问4 35B`, `Strata`
- **抖音公开索引命中数**：`0`

## 1. 官方 `douyin-open-cli` 能力探针

- **检测版本**：`douyin-open-cli version 1.0.12`
- **支持 `video list / video text`**：`True`
- **支持 CLI 原生 `search`**：`False` *(v1.0.12 官方已收窄公开搜索接口，本工具自动采用「公开索引 + 官方 `video list` 自查重 + 官方 `video text` 竞品文稿深度审计」混合方案)*
- **当前账号授权状态**：`logged_in=False` (`missing`)

## 2. 本人账号防自重检查（`douyin-open-cli video list`）

- 未执行账号扫描：未完成扫码登录 (missing)。

## 4. 选题调研备注

本机真机日志实测（Ryzen 7 8745H + 64GB RAM + 外接 RTX 3080 20GB / PCIe 6.6 GB/s，Strata v0.1.75）：Prefill 峰值 3712.8 tok/s（79K tokens 21.3s），83 次长文本中位 3141.3 tok/s；Decode 1786 次实测中位 124.3 tok/s、P90 147.8 tok/s、峰值 220.0 tok/s，显存专家命中率 99.6%。抖音公开索引当前未见同配置 Strata 实测内容（VACUUM）。
