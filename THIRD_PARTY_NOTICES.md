# 第三方素材与许可说明

本仓库的代码与数据以 MIT 许可发布（见 `LICENSE`）。以下第三方素材另有许可：

## 1. Noto Sans SC（字体）

- 文件：`unity_viewer/Assets/Resources/Demo/NotoSansSC-VF.ttf`
- 版权：© 2014–2025 Adobe (http://www.adobe.com/) / Google LLC
- 许可：SIL Open Font License 1.1（https://openfontlicense.org）
- 用途：播放器运行时通过 `Resources.Load<Font>("Demo/NotoSansSC-VF")` 加载，用于中文界面渲染。

## 2. LPC 角色精灵（群体头像）

- 文件：`unity_viewer/Assets/Resources/Demo/closeup_A.png … closeup_E.png`、`portrait_A.png … portrait_E.png`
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
