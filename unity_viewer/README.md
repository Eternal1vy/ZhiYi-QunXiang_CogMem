# 观测台（Unity 播放器）

多场景的日志驱动观测台：**回放**（导演剪辑）· **观测**（任意轮 × 任意人）· **编辑**（三栏沙盒编辑器 + A/B 对比）· **重跑**（seed+1）。全部 UI 在运行时用代码搭建，没有预制体 / 额外资源依赖。

- 引擎：Unity **2022.3**（本项目用 2022.3.62f3c1 构建），目标平台 Windows x64
- 场景：`Assets/Scenes/LogDrivenDemo.unity`（只有一个挂了 `LogDrivenDemo` 的 GameObject）
- 脚本：`Assets/Scripts/LogDrivenDemo.cs`（回放 / 观测 / 重跑 / F2 / 验证模式）+ `Assets/Scripts/LogDrivenEdit.cs`（编辑器部分类）+ `Assets/Scripts/DemoLogTypes.cs`（场景数据类：`DemoRound / DemoAgentState / DemoData / DemoArm`）+ `Assets/Editor/LogDrivenBuild.cs`（建场景 + 构建）

## 运行

- **直接跑**：`unity_viewer/Build/SmartwatchLogDriven.exe`（Release zip 或本机构建产物；同目录需有 `SmartwatchLogDriven_Data/`）。
- **编辑器里跑**：Unity 打开 `unity_viewer/`，打开 `Assets/Scenes/LogDrivenDemo.unity`，点 Play。
- **重新构建**：菜单 `Tools → Smartwatch Demo → Build Log-Driven Player`（会先建场景），或命令行：

```bash
Unity -batchmode -quit -projectPath unity_viewer -executeMethod LogDrivenBuild.BuildPlayer -logFile unity_viewer/build.log
# → unity_viewer/Build/SmartwatchLogDriven.exe + SmartwatchLogDriven_Data/
```

## 数据从哪来

| 来源 | 位置 | 页签 |
|---|---|---|
| 库场景 | `Assets/StreamingAssets/scenarios/scenario_*.json`（8 个，按 `meta.order` 排序） | 1–8 |
| 沙盒场景 | `<仓库根>/runs/sandbox/scenario_*.json`（`order 99`，可多个） | 9+ |
| 兜底（仅当 `scenarios/` 为空） | `StreamingAssets/log_driven.json` + `demo_data.json` | 单影片 |

仓库根 `FindRepoRoot()`：从 `Application.dataPath` 和当前工作目录向上最多 7 层找 `scripts/sandbox_runner.py`。所以 exe 放在 `unity_viewer/Build/`（或在仓库内任意位置启动）时，重跑 / 运行此配置 / F2 都能找到引擎。

重跑 / 运行此配置会启动子进程（工作目录 = 仓库根，`PYTHONPATH=<root>/src`、`PYTHONIOENCODING=utf-8`、`PYTHONUTF8=1`）：

```text
python -u scripts/sandbox_runner.py --config <场景源 JSON> --set seed=<seed+1> --progress-file runs/sandbox/jobs/player_job.json
python -u scripts/sandbox_runner.py --config runs/sandbox/jobs/player_edit.json --progress-file runs/sandbox/jobs/player_job.json
```

`python` 取自 PATH（环境变量 `COGMEM_PYTHON` 可覆盖）；需要本机有 Python ≥ 3.11，并已安装仓库根 `requirements.txt` 的三个依赖（numpy / pydantic / networkx）。进度文件（原子写）由播放器每 0.25 s 轮询，横幅显示 `沙盒重跑中：… → seed N · Rk/30 · t s`；完成后自动扫描 `runs/sandbox/` 并切到新页签。一次 30 轮 50 人约 2–3 分钟（22 核本机实测 140–190 s），期间可浏览其他页签。

## 按键

```text
1–9 / 点击页签   切换场景（回放从镜头 1 开始；观测回到 R1；每个场景各自保留编辑草稿）
Tab              循环 回放 → 观测 → 编辑（或点顶部按钮）
F5 / 重跑        当前场景在 seed+1 后台重跑（约 1–3 分钟）
F2               刷新沙盒页签（重新读取 runs/sandbox/scenario_*.json，如刚跑过 LLM 台词脚本）
回放:  空格 暂停 · R 重播 · ←/→ 上一镜/下一镜 · 点击时间轴刻度跳到该轮镜头
观测:  ←/→ 翻轮 · 点击刻度 · 空格 自动步进 1.6 s/轮（到 R30 停）· W/S 或 ↑/↓ 换人 · 点击名册格 · 点击收到消息行选中发送者
编辑:  「运行此配置」用当前草稿重跑并自动填入对比 B；「恢复原配置」清空草稿
R                观测回到 R1（回放：重播）；Esc 退出
```

## 三种模式

- **回放**：每个场景 13–20 个镜头（19 条导演规则 + 终局汇总，规则找不到消息就跳过）。镜头内显示台词气泡、五组群体均值曲线、顶部指标条、证据行（`消息 · 事件 · 台词 模型|场景|模板`）与底部轮次时间轴。`seed_b6` 带 409 条 DeepSeek 台词 + 5 条场景原文；其余 7 个库场景为模板台词 + 场景原文。
- **观测**：左栏 50 人群名册（组色、信念条、本轮发言人金边）；中栏 Detail（信念 % + 观点档位、行为 chip `保持默认 / 已关闭上传 / 仍开启上传`、trust / valence / arousal / uncertainty / retrieval / memory、R1–R30 信念柱 + 0.6 参考线、最近公开发言）；右栏「本轮动态」（本轮收到的前 5 条投递：谁 → 他 · 前后信念 Δ · 原话；以及他本轮发出的前 3 条）。
- **编辑**（`LogDrivenEdit.cs`）：
  - 参数：seed / rounds；公开发声率 / 同伴压力 / 微宏观耦合 / 选择性接触；种子组（白名单 A–E）、种子人数、种子信念；e03 重复轮数、e03 可信度、多来源轮数、第二来源可信度；五组人数（1–60）与初始信念；「相对 base 默认配置的改动」预览；输出 id `custom_<base>_s<seed>`。
  - 消息时间表：`+ 发布·媒体`（轮次、媒体 tech_daily / company_blog / independent_lab、SDQC、stance、cred、正文）、`+ 发布·个体`（kind、public/private、发送者、收件人网格、SDQC、stance、cred、正文）、`+ 撤回`（e03 流 / independent_lab / multi_source / 13 个场景事件 e01–e13 / 自己的发布 `iv:<id>`）。
  - 结果对比：A 基准 / B 对照 双线群体均值曲线 + 指标表（终局均值 / 峰值 / T50 / 终局关闭上传人数，含 Δ）+ 五组终局表 + 来源行。
  - 「运行此配置」走与重跑相同的 runner（`--config runs/sandbox/jobs/player_edit.json`），成功后留在编辑器并自动把结果设为对比 B。

## 场景 JSON 结构（`scenario_*.json`）

```jsonc
{
  "meta": { "scenarioId", "order", "shortName", "title", "desc", "source", "arm", "condition", "seed",
            "rounds", "agents", "eventCount", "messageCount", "expressionCount", "shotCount", "total", "t50",
            "validated", "generatedBy", "stats", "displayNote", "textNote", "textLayer",
            "config": { "base", "seed", "rounds", "base_public_rate", "peer_pressure", "micro_macro_coupling",
                        "selective_exposure", "seed_group", "seed_count", "seed_belief",
                        "media_repetition", "story_credibility", "multi_source_rounds", "multi_source_credibility",
                        "groups": { "A": {"count", "initial_belief"}, … }, "interventions": [ … ] } },
  "events":   [ { "event_id", "round", "message_id", "sender", "recipient", "belief_before", "belief_after", "trust", "confidence" } ],
  "messages": [ { "message_id", "expression_id", "round", "sender", "sender_role", "kind", "visibility", "channel",
                  "text", "sdqc", "stance", "influence", "recipients", "max_delta",
                  "top_event_id", "top_recipient", "top_belief_before", "top_belief_after",
                  "text_source", "template_text" } ],
  "shots":    [ { "shot_id", "rule", "layout", "round_index", "t0", "dur", "speaker", "message_id", … } ],
  "rounds":   [ { "round", "agents": [ { "id", "group_id", "role", "reach", "voice", "belief", "trust",
                                          "behavior", "valence", "arousal", "uncertainty", "retrieval", "memory" } ] } ]
}
```

`meta.config` 就是编辑器 / `sandbox_runner.py` 的基准配置（`base` 指向派生自哪个库场景）；重跑时 runner 会用 `meta.config` 作为 `--config` 输入。

## 验证 / 截图模式（命令行参数）

| 参数 | 作用 | 产物 |
|---|---|---|
| `--capture` | 截 43 张：库场景 1 的 22 个回放时刻、场景 2–8 的 `speech` / `summary`、观测台 R01/R03/R06/R08/R30 以及 `seq_k1 R1 D-1`、`alt_k8 R6 A-1` | `Build/capture_logdriven/` |
| `--editor-smoke` | 打开编辑器在 `seq_k8` 上做一整套编辑（rounds 12、seed 7、D 30、双源 10；R4 company_blog 辟谣；R3 A-1 → D-2/D-3 私密辟谣；R9 撤回 multi_source）→ 运行 → 剧本往返 → 触发错误横幅，约 45–90 s | `Build/capture_editor/`（9 张 + `ed_summary.txt`），并写 `runs/sandbox/scenario_custom_seq_k8_s7.json` |
| `--sandbox-smoke` | 驱动一次真实重跑管线（非法参数错误横幅 + 场景 1 在 seed 1 重跑），约 3.5 分钟 | `Build/capture_sandbox/`（6 张 + `sbx_summary.txt`） |
| `--voice-smoke` | 需要预置夹具 `runs/sandbox/scenario_voice_smoke.json` 与 `runs/sandbox/jobs/voice_smoke_applied.json`：验证 F2 刷新拾取 LLM 台词层 | `Build/capture_voice/`（3 张 + `vs_summary.txt`） |
| `--video` | 场景 1 回放的 30 fps 确定性逐帧渲染（3061 帧，102.03 s） | `Build/capture_logdriven_video/`（再用 ffmpeg 合成 mp4） |

所有截图模式在完成或失败后自动退出，可脚本化（`SmartwatchLogDriven.exe --capture`，工作目录随意）。

## 素材与许可

- 字体 `Assets/Resources/Demo/NotoSansSC-VF.ttf`（`Resources.Load<Font>("Demo/NotoSansSC-VF")`，失败回退 `LegacyRuntime.ttf`）：Noto Sans SC，SIL OFL 1.1。
- 群体头像 `Assets/Resources/Demo/closeup_A/B/C/E.png`、`portrait_A..E.png`（由 LPC 角色精灵裁切放大；`closeup_D` 缺失时自动回退 `portrait_D`）：LPC 素材包，OGA-BY 3.0 / CC-BY-SA 3.0 / GPL 3.0，逐项作者见 `LPC_CREDITS/*.txt`。
- 完整说明见仓库根 `THIRD_PARTY_NOTICES.md`。
