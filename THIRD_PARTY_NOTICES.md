# 第三方素材、数据与许可说明

本仓库的代码与数据以 MIT 许可发布（见 `LICENSE`）。以下第三方素材、数据集与服务各有许可 / 使用条款：

## 1. Noto Sans SC（字体）

- 文件：`unity_viewer/Assets/Resources/Demo/NotoSansSC-VF.ttf`
- 版权：© 2014–2025 Adobe (http://www.adobe.com/) / Google LLC
- 许可：SIL Open Font License 1.1（https://openfontlicense.org）
- 用途：播放器运行时通过 `Resources.Load<Font>("Demo/NotoSansSC-VF")` 加载，用于中文界面渲染；部分自绘素材（会议室 / 住宅背景等）的文字也用该字体绘制。

## 2. LPC 角色精灵（群体头像 / 场景站立与坐姿角色）

- 文件：`unity_viewer/Assets/Resources/Demo/closeup_A.png … closeup_E.png`、`portrait_A.png … portrait_E.png`、
  `agent_A_front.png … agent_E_front.png`（场景模式站在场馆里的全身小人）、`sit_0.png … sit_5.png`（会议室坐姿，LPC **Be Seated!**）
  （由 LPC 角色精灵裁切 / 放大而来；缺少 `closeup_D.png` 时播放器自动回退到 `portrait_D.png`）
- 来源：Liberated Pixel Cup 素材包（OpenGameArt）
  - https://opengameart.org/content/lpc-revised-character-basics
  - https://opengameart.org/content/lpc-base-assets
  - https://opengameart.org/content/lpc-revised-the-office
  - https://opengameart.org/content/lpc-be-seated
- 许可：**不是 CC0** —— OGA-BY 3.0 / CC-BY-SA 3.0 / GPL 3.0（逐项作者与许可见 `unity_viewer/LPC_CREDITS/*.txt`，
  原样保留自 LPC 素材包的 credits 文件）。其中 `sit_0…5.png` 来自 Be Seated!（Bases, clothes by Eliza Wyatt；Buzzcut, Curly Short,
  Parted Short hairstyles by Eliza Wyatt；Original LPC character design by Redshrike），**CC-BY-SA 3.0**。

## 3. LLM 台词文本层（演示数据）

- 文件：
  - `runs/social_eval/llm_voice_text.json`（冻结层，`seed_b6` 的 409 条，2026-12-26 生成）；
  - `runs/sandbox/voice_<scenarioId>.json`（7 个库场景的台词层，共 2,452 条，2026-12-31 生成）；
  - `unity_viewer/Assets/StreamingAssets/scenarios/*.json` 中 `text_source = "llm"` 的消息（即上述两层应用到库场景的结果）。
- 来源：由 `deepseek-chat`（DeepSeek 开放平台 API）依 `scripts/llm_voice.py`（prompt v2.1）离线生成；其余 `text_source = "scenario"`
  的消息（96 条）为剧本原文。
- 性质：**仅作演示数据**；由规则模板 + 当轮状态构造 prompt 生成，不含任何真实用户数据，也不代表模型对社会传播的预测。
  台词只接管离线文本层，不改变任何模拟数值（见根 `README.md`「群像」节）。

## 4. 场景模式素材（第 5 模式「场景」/ 第 6 模式「导演」运行时从 `Resources/Demo/` 加载）

| 文件 | 内容 | 来源 | 许可 |
| --- | --- | --- | --- |
| `stage2_meeting_bg.png`、`stage2_home_bg.png` | 公司会议室、住宅客厅背景（1920×1080） | 本项目用 PIL 脚本重绘，文字用 Noto Sans SC | 自制，随本仓库 MIT |
| `stage2_street_bg.png` | 街道背景 | Kenney **Tiny City**（https://kenney.nl/assets/tiny-city） | CC0（原素材包自带 LICENSE.txt） |
| `stage2_workplace_bg.png` | 办公室背景（顶视角） | LPC **Revised: The Office**（https://opengameart.org/content/lpc-revised-the-office）+ Kenney 户外树作盆栽 | OGA-BY 3.0（`unity_viewer/LPC_CREDITS/LPC_Office_Credits.txt`） |
| `sit_0.png … sit_5.png` | 会议室坐姿角色（四行四向，64×256） | LPC **Be Seated!**（见第 2 节） | **CC-BY-SA 3.0** |
| `agent_A_front.png … agent_E_front.png` | 办公室 / 街道 / 住宅站立角色（128×128） | LPC Revised Character Basics（同第 2 节） | OGA-BY 3.0 / CC-BY-SA 3.0 / GPL 3.0 |
| `prop_ring_table.png`、`prop_chair.png` | 会议圆桌（6 色）、椅子（8 色） | 本项目脚本程序绘制 | 自制，随本仓库 MIT |
| `prop_thin_monitor.png` | 住宅客厅的电视 / 家庭终端屏（892×522） | 本项目用 PIL 脚本自绘（深色边框 + 浅蓝屏 + 木柜，与运行时「家庭终端」面板对齐；2026-12-31 替换原 Storyboard 沿用素材，原素材出处未记录，已不再使用） | 自制，随本仓库 MIT |

场景模式**未使用** CraftPix 或其他需付费 / 禁止再分发的素材库。

## 5. 外部数据集（不随本仓库分发）

本仓库的 `eval/` 只包含从下列公开数据集生成的**评测结果、统计与脚本**，**不重新分发原始语料**；获取方式与许可见 [`DATA.md`](DATA.md)。

| 数据集 | 用途 | 许可 / 获取 |
|---|---|---|
| **LongMemEval**（`longmemeval_s_cleaned`） | 知忆主评测（60 题） | 按 LongMemEval 官方仓库（`xiaowu0162/LongMemEval`）说明获取；原始数据不在本仓库 |
| **CloneMem**（ACL 2026 Main） | 知忆外部试点（100k 英文 3 persona，186 题） | Apache-2.0；https://github.com/AvatarMemory/CloneMemBench |
| **PHEME / RumourEval 2019**（SemEval-2019 Task 7，Gorrell et al.） | 群像 SDQC 参考分布（仅统计数字，n=4519） | 按 RumourEval 2019 数据集发布渠道获取；原始推文不在本仓库 |

评测中调用的模型 / 服务（结果文件已归档，代码不含任何 key）：

- answer / judge：`deepseek-chat`（DeepSeek 开放平台；运行时实际版本 `deepseek-flash`）；
- embedding：本地 **BGE-small-en-v1.5**（384 维，BAAI）与阿里云 DashScope **`text-embedding-v4`**（1024 维，即文中「Qwen」）；
- 插件合成场景：`HashingEmbedder` + `MockLLM`（离线、确定性，无外部调用）。

## 6. Python 依赖

`requirements.txt`：`numpy`（BSD-3-Clause）、`pydantic`（MIT）、`networkx`（BSD-3-Clause）。可选：`httpx`（BSD-3-Clause，真实 LLM 台词）、`pytest`（MIT，测试）、`matplotlib`（PSF-based，画图）。各包版权归其作者所有。
