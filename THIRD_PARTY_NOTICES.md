# 第三方素材与许可说明

本仓库的代码与数据以 MIT 许可发布（见 `LICENSE`）。以下第三方素材另有许可：

## 1. Noto Sans SC（字体）

- 文件：`unity_viewer/Assets/Resources/Demo/NotoSansSC-VF.ttf`
- 版权：© 2014–2025 Adobe (http://www.adobe.com/) / Google LLC
- 许可：SIL Open Font License 1.1（https://openfontlicense.org）
- 用途：播放器运行时通过 `Resources.Load<Font>("Demo/NotoSansSC-VF")` 加载，用于中文界面渲染。

## 2. LPC 角色精灵（群体头像）

- 文件：`unity_viewer/Assets/Resources/Demo/closeup_A.png … closeup_E.png`、`portrait_A.png … portrait_E.png`、
  `agent_A_front.png … agent_E_front.png`（场景模式站在场馆里的全身小人）
  （由 LPC 角色精灵裁切 / 放大而来；缺少 `closeup_D.png` 时播放器自动回退到 `portrait_D.png`）
- 来源：Liberated Pixel Cup 素材包（OpenGameArt）
  - https://opengameart.org/content/lpc-revised-character-basics
  - https://opengameart.org/content/lpc-base-assets
  - https://opengameart.org/content/lpc-revised-the-office
- 许可：**不是 CC0** —— OGA-BY 3.0 / CC-BY-SA 3.0 / GPL 3.0（逐项作者与许可见 `unity_viewer/LPC_CREDITS/*.txt`，
  原样保留自 LPC 素材包的 credits 文件）。

## 3. LLM 台词文本层

- `runs/social_eval/llm_voice_text.json` 与 `unity_viewer/Assets/StreamingAssets/scenarios/scenario_seed_b6.json`
  中的 409 条模型台词由 `deepseek-chat` 依 `scripts/llm_voice.py`（prompt v2.1）离线生成，仅作演示数据。

## 4. 场景模式素材（第 5 模式「场景」，`LogDrivenStage.cs` 运行时从 `Resources/Demo/` 加载）

| 文件 | 内容 | 来源 | 许可 |
| --- | --- | --- | --- |
| `stage2_meeting_bg.png`、`stage2_home_bg.png` | 公司会议室、住宅客厅背景（1920×1080） | 本项目用 PIL 脚本重绘，文字用 Noto Sans SC | 自制，随本仓库 MIT |
| `stage2_street_bg.png` | 街道背景 | Kenney **Tiny City**（https://kenney.nl/assets/tiny-city） | CC0（原素材包自带 LICENSE.txt） |
| `stage2_workplace_bg.png` | 办公室背景（顶视角） | LPC **Revised: The Office**（https://opengameart.org/content/lpc-revised-the-office）+ Kenney 户外树作盆栽 | OGA-BY 3.0（`unity_viewer/LPC_CREDITS/LPC_Office_Credits.txt`） |
| `sit_0.png … sit_5.png` | 会议室坐姿角色（四行四向，64×256） | LPC **Be Seated!**（https://opengameart.org/content/lpc-be-seated）— Bases, clothes by Eliza Wyatt；Buzzcut, Curly Short, Parted Short hairstyles by Eliza Wyatt；Original LPC character design by Redshrike | **CC-BY-SA 3.0** |
| `agent_A_front.png … agent_E_front.png` | 办公室 / 街道 / 住宅站立角色（128×128） | LPC Revised Character Basics（同第 2 节） | OGA-BY 3.0 / CC-BY-SA 3.0 / GPL 3.0 |
| `prop_ring_table.png`、`prop_chair.png` | 会议圆桌（6 色）、椅子（8 色） | 本项目脚本程序绘制 | 自制，随本仓库 MIT |
| `prop_thin_monitor.png` | 住宅客厅的电视 / 家庭终端屏 | 沿用原 Storyboard 工程的 `modern_thin_monitor` 素材（原工作区 `assets/modern_thin_monitor.png` 裁切），原始出处未在工作区文档中记录 | 原工程内部沿用素材，仅作演示 |

场景模式**未使用** CraftPix 或其他需付费 / 禁止再分发的素材库。
