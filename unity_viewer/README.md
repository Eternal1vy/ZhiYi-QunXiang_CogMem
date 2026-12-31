# 观测台（Unity 播放器）

多场景的日志驱动观测台：**回放**（导演剪辑）· **观测**（任意轮 × 任意人）· **编辑**（三栏沙盒编辑器 + A/B 对比）· **剧本**（剧本包 + 事实脚本 GUI：改包 / 另存为 / 体检 / 试跑）· **场景**（按身份把人物放进公司会议室 / 办公室 / 街道 / 住宅四场馆逐轮演出，2026-12-30 新增）· **导演**（八幕导演剪辑：从当前场景数据里挑桥段，金色阶段牌 + 场馆 + 气泡 + 出口卡 / 群体报告卡 + 右栏导演台，可选用户行为，2026-12-30 晚新增）· **重跑**（seed+1）。全部 UI 在运行时用代码搭建，没有预制体 / 额外资源依赖；界面文字全部中文可读，不显示内部 id（事件 / 出口 / 人物 / 枚举都转成名称）。

- 引擎：Unity **2022.3**（本项目用 2022.3.62f3c1 构建），目标平台 Windows x64
- 场景：`Assets/Scenes/LogDrivenDemo.unity`（只有一个挂了 `LogDrivenDemo` 的 GameObject）
- 脚本：`Assets/Scripts/LogDrivenDemo.cs`（回放 / 观测 / 重跑 / F2 / 验证模式）+ `Assets/Scripts/LogDrivenEdit.cs`（编辑器部分类）+ `Assets/Scripts/LogDrivenPack.cs`（剧本模式部分类）+ `Assets/Scripts/LogDrivenStage.cs`（场景模式部分类）+ `Assets/Scripts/LogDrivenDirector.cs`（导演模式部分类）+ `Assets/Scripts/DemoLogTypes.cs`（场景数据类：`DemoRound / DemoAgentState / DemoData / DemoArm`）+ `Assets/Editor/LogDrivenBuild.cs`（建场景 + 构建）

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
| 库场景 | `Assets/StreamingAssets/scenarios/scenario_*.json`（8 个，按 `meta.order` 排序；全部带 DeepSeek 台词） | 1–8 |
| 台词层（来源行 `meta.textLayer`） | `<仓库根>/runs/sandbox/voice_<scenarioId>.json`（7 个库场景的 DeepSeek 台词层，随仓库附带）；`seed_b6` 用冻结层 `runs/social_eval/llm_voice_text.json`；沙盒新场景跑过台词脚本后生成 `voice_<id>.json` | — |
| 沙盒场景 | `<仓库根>/runs/sandbox/scenario_*.json`（`order 99`，可多个；也包含用新剧本包 `sandbox_runner.py --base <pack_id>` 跑出的场景，见 docs/SCENARIO_PACK_GUIDE.md） | 9+ |
| 剧本包（「剧本」模式内部读取） | `<仓库根>/scenarios/packs/*.json` + 其 `script_file` 指向的 `<仓库根>/scenarios/<script>.json` | — |
| 兜底（仅当 `scenarios/` 为空） | `StreamingAssets/log_driven.json` + `demo_data.json` | 单影片 |

仓库根 `FindRepoRoot()`：从 `Application.dataPath` 和当前工作目录向上最多 7 层找 `scripts/sandbox_runner.py`。所以 exe 放在 `unity_viewer/Build/`（或在仓库内任意位置启动）时，重跑 / 运行此配置 / F2 都能找到引擎。

重跑 / 运行此配置 / 剧本试跑会启动子进程（工作目录 = 仓库根，`PYTHONPATH=<root>/src`、`PYTHONIOENCODING=utf-8`、`PYTHONUTF8=1`）：

```text
python -u scripts/sandbox_runner.py --config <场景源 JSON> --set seed=<seed+1> --progress-file runs/sandbox/jobs/player_job.json
python -u scripts/sandbox_runner.py --config runs/sandbox/jobs/player_edit.json --progress-file runs/sandbox/jobs/player_job.json
python -u scripts/sandbox_runner.py --base <packId> --set seed=N --set rounds=R [--set <knob>=<val>…] --progress-file runs/sandbox/jobs/player_job.json   # 剧本「试跑」
python -u scripts/sandbox_runner.py --base <packId> --print-config          # 剧本另存为 / 保存后的体检（同步，30 s 超时）
```

`python` 取自 PATH（环境变量 `COGMEM_PYTHON` 可覆盖）；需要本机有 Python ≥ 3.11，并已安装仓库根 `requirements.txt` 的三个依赖（numpy / pydantic / networkx）。进度文件（原子写）由播放器每 0.25 s 轮询，横幅显示 `沙盒重跑中：… → seed N · Rk/30 · t s`；完成后自动扫描 `runs/sandbox/` 并切到新页签。一次 30 轮 50 人约 2–3 分钟（22 核本机实测 140–190 s），期间可浏览其他页签。

## 按键

```text
1–9 / 点击页签   切换场景（回放从镜头 1 开始；观测 / 场景回到 R1；每个场景各自保留编辑草稿）
Tab              循环 回放 → 观测 → 编辑 → 剧本 → 场景 → 导演（或点顶部按钮；Shift+Tab 反向）
F5 / 重跑        回放/观测/编辑/场景/导演：当前场景在 seed+1 后台重跑；剧本模式：试跑当前剧本包（约 1–3 分钟）
F2               刷新沙盒页签（重新读取 runs/sandbox/scenario_*.json，如刚跑过 LLM 台词脚本 / 剧本试跑）
回放:  空格 暂停 · R 重播 · ←/→ 上一镜/下一镜 · 点击时间轴刻度跳到该轮镜头
观测:  ←/→ 翻轮 · 点击刻度 · 空格 自动步进 1.6 s/轮（到 R30 停）· W/S 或 ↑/↓ 换人 · 点击名册格 · 点击收到消息行选中发送者
编辑:  「运行此配置」用当前草稿重跑并自动填入对比 B；「恢复原配置」清空草稿
剧本:  左栏改包（组 / 出口 / 模板台词 / 标题）；中栏「+ 事件」/ 点卡片改事件 /「删除此事件」；右栏「另存为新包」→「保存」「试跑」（内置包只读）
场景:  ←/→ 换轮（停播）· W/S 或 ↑/↓ 换场馆（关跟随焦点）· 空格 自动逐轮 3.8 s/轮（末轮停）· R 重置（回 R1 + 跟随开）· 点击右栏场馆卡 / 消息行 / 底部刻度 / 「跟随焦点」芯片
导演:  空格 自动逐幕 6.5 s/幕 · ←/→ 上一幕/下一幕 · W/S 或 ↑/↓ 换选项（第 3 幕：已关闭上传 / 仍开启上传 / 转告他人）· R 回第一幕 · 点击右栏幕芯片 / 选项 / 候选消息行（换代表）
R                观测 / 场景 / 导演回到开头（回放：重播）；Esc 退出
```

## 六种模式

- **回放**：每个场景 13–20 个镜头（19 条导演规则 + 终局汇总，规则找不到消息就跳过）。镜头内显示台词气泡、五组群体均值曲线、顶部指标条、证据行（`消息 · 事件 · 台词 模型|剧本原文|模板`）与底部轮次时间轴。8 个库场景全部是 DeepSeek 台词（`deepseek-chat` · prompt v2.1）：`seed_b6` 409 条 + 其余 7 个场景 2,452 条 = 2,861 条模型台词 + 96 条剧本原文，证据行统一标 `台词 模型`；每条目标消息保留 `template_text` 原句。沙盒重跑出的新场景默认是模板台词（`台词 模板`），给它们跑 `scripts/realize_scenario_voice.py` 后同样换成模型台词。
- **观测**：左栏 50 人群名册（组色、信念条、本轮发言人金边）；中栏 Detail（信念 % + 观点档位、行为 chip `保持默认 / 已关闭上传 / 仍开启上传`、trust / valence / arousal / uncertainty / retrieval / memory、R1–R30 信念柱 + 0.6 参考线、最近公开发言）；右栏「本轮动态」（本轮收到的前 5 条投递：谁 → 他 · 前后信念 Δ · 原话；以及他本轮发出的前 3 条）。
- **编辑**（`LogDrivenEdit.cs`）：
  - 参数：seed / rounds；公开发声率 / 同伴压力 / 微宏观耦合 / 选择性接触；种子组（白名单 A–E）、种子人数、种子信念；e03 重复轮数、e03 可信度、多来源轮数、第二来源可信度；五组人数（1–60）与初始信念；「相对 base 默认配置的改动」预览；输出 id `custom_<base>_s<seed>`。
  - 消息时间表：`+ 发布·媒体`（轮次、媒体 tech_daily / company_blog / independent_lab、SDQC、stance、cred、正文）、`+ 发布·个体`（kind、public/private、发送者、收件人网格、SDQC、stance、cred、正文）、`+ 撤回`（e03 流 / independent_lab / multi_source / 13 个场景事件 e01–e13 / 自己的发布 `iv:<id>`）。
  - 结果对比：A 基准 / B 对照 双线群体均值曲线 + 指标表（终局均值 / 峰值 / T50 / 终局关闭上传人数，含 Δ）+ 五组终局表 + 来源行。
  - 「运行此配置」走与重跑相同的 runner（`--config runs/sandbox/jobs/player_edit.json`），成功后留在编辑器并自动把结果设为对比 B。
- **剧本**（`LogDrivenPack.cs`，2026-12-30 新增；docs/SCENARIO_PACK_GUIDE.md §5 有完整说明）：
  - 直接编辑 `scenarios/packs/<id>.json`（剧本包）+ 它 `script_file` 指向的 `scenarios/<script>.json`（事实脚本），三栏：**剧本包**（选包芯片、标题、五组画像表 组名/人数/初值/触达/可信/发声 + role、「组人数 N · 试跑 2N 人」、出口表 名称/kind/触达/可信、模板台词 Support/Deny/Query/Comment + 转发文本）+ **事实脚本**（事件卡前 5 条 + 详情：轮次/顺序/ID、出口发布或个体消息 发送者/可见性/收件人、类型、SDQC、stance、cred、正文；`+ 事件` / `删除此事件`）+ **保存与试跑**（状态、路径、另存为新包 / 保存、seed / rounds / knobs、试跑）。
  - 内置包（`smartwatch_privacy`、`example_rumor`）只读；改动须「另存为新包」（新 id，同时写包 + 脚本：`scenarios/packs/<id>.json` + `scenarios/<id>.json`，改 `pack_id / script_file / scenario` 并按组名同步 `labels`）。每次写盘后用 `--print-config` 体检（绿 `体检通过 · N 人 · R 轮` / 红 runner 报错）。
  - 「试跑此剧本包」→ `--base <packId> --set seed --set rounds --set <knob>…`，knob 越界 / 非数字当场红横幅拒绝；完成后 `runs/sandbox/scenario_custom_<packId>_s<seed>.json` 进沙盒页签，点「回放 / 观测」查看。人数 = 包内组人数 ×2（`export_scenarios.BASE["scale"]`）。
  - 界面上不编辑 `voice / streams / ignition / behavior / event_overrides` 等，写回时原样保留；事件 `conditions` 固定 `["none"]`、`channel` 随可见性。
- **场景**（`LogDrivenStage.cs`，2026-12-30 新增；根 README「六种模式」有摘要，docs/SCENARIO_CONSOLE.md §9 有实现与验证）：
  - 左 1170×658 画框 + 右 520×732「本轮动态」栏。按发送者角色 / 组把 50 人分进四个场馆：`company → 公司会议室；engineer / analyst / scientist / expert → 办公室；journalist / media / reviewer / blogger → 街道；heavy_user / consumer / user → 住宅`（角色缺省按组 `A→办公室 B→街道 C→会议室 D→住宅 E→办公室`）；出口消息按出口 `kind`（`company→会议室 / independent→办公室 / 其它→街道`）。会议室 5 槽（1 主讲 + 4 坐席 `sit_*` + 圆桌 + 椅子）、办公室 8 站、街道 4 站、住宅 4 站（`agent_<组>_front`）。
  - 每轮消息按重要度排序（`action 6 > media 5 > 追问/辟谣/公告/撤下 4 > 私聊/评论 3 > 公开发言 2 > 转发 1`，同分按影响、日志序），排第一的场馆 = 本轮「焦点」；`跟随焦点：开` 时自动跳过去，关掉后可点场馆卡 / 消息行 / `W S` 固定观看某场馆。
  - 场馆内：出口消息上墙屏（会议室 `公司公告 · 公告栏`、办公室 `独立安全实验室 · 复核公告`、街道 `科技日报 · 快讯`，抬头读 `meta.outlets`，空轮显示「本轮没有新的…」，副行 `Rk · 消息 id · 送达 N 人 / 最大Δ +0.130 → D-25 (0.00→0.13)`）；住宅电视屏（`prop_thin_monitor`）显示`家庭终端 · 设备状态`：`已关闭上传 k / 仍开启上传 N−k` + 进度条 + `本轮新增：D-1、D-3…（+6）` / `本轮无新增`；行为已切到 `offKey` 的人头顶绿 chip `已关闭上传`（本轮新变加 `· 本轮` 金边）；本场馆第一条非媒体消息给发言人头顶打字机气泡（标签 + 发送者 + 角色 + 态度 + 台词，逐字 0.035 s/字，底边让开行为 chip）；画框左下字幕 chip `公司会议室 · 本轮 K 条 · 屏幕：公司公告`。自定义剧本包（`meta.packId ≠ smartwatch_privacy`）时会议室在墙牌位置盖一块 `内部沟通会 · 内部资料` + `meta.title` 的金边标牌。
  - 右栏：`第 r / n 轮 · 本轮动态` + `跟随焦点` 芯片；2×2 场馆卡（场馆名、本轮条数、人群构成、住宅加行为计数）；行为汇总行 `已关闭上传 21 / 28 · 本轮新增 D-1、D-3…（+6）`；本轮消息列表（前 6 条，组色条 + 发送者 · 角色 · 类型 / `Rk · 送达 N` / 台词 / `影响 · 最大Δ → 接收者（前→后）`）。
  - 组名 / 出口名 / 行为名（如 `已关闭上传 / 仍开启上传`，示例包 `已停用 / 仍在使用`）全部读 `meta.labels` / `meta.outlets`；行为键从数据里出现过的 `behavior` 取，不足才用 `meta.labels.behaviors` 声明的顺序，再回落内置默认。切换场景时全部重建（`StageOnScenarioActivated`）。
- **导演**（`LogDrivenDirector.cs`，2026-12-30 晚新增；与监修的 Storyboard 展示 demo 同一套视觉语言：金色阶段牌、场馆背景、LPC 角色、带黄菱形的打字机气泡、出口卡 / 五群体报告卡、顶部五群体条）：
  - 左 1240×728 舞台 + 右 520×732「导演台」：八幕芯片（`01 引子 / 02 发酵 / 03 用户选择 / 04 应对 · 追问 / 05 应对 · 回应 / 06 应对 · 核查 / 07 扩散 / 08 余波`）、当前幕说明、选项区、候选消息行（最多 3 行，点一行换代表）；自动逐幕 6.5 s/幕。
  - 八幕全部从当前场景 JSON 的 `events / messages / rounds` 里挑出来，不是写死的台词：01 第一条出口消息（媒体报道 / 公司公告 / 独立复核，没有出口就退到第一条消息）；02 私下转述里传播最广的一条（`私下转述扩散 / 私下转发扩散 / 私下追问 / 个体发声`）；03 **用户选择**「关掉，还是继续用？」——固定三个可选行为，数字来自数据：`已关闭上传`（该轮实际切换行为的人）、`仍开启上传`（仍开着的人）、`转告他人`（转述 / 转发该传闻的人），`W/S` 或点选项切换，画面上的人物与气泡跟着换；04 记者追问 / 公开求证；05 公司公告 / 辟谣 / 声明；06 独立实验室复核 / 分析师求证；07 全体信念首次跨过 0.6 的那一轮（没跨过就看峰值轮），用五群体报告卡展示；08 末轮终局报告卡。
  - 舞台画面：阶段牌 `01 引子` + 副行（`标题 · 第 r 轮 · 场馆`）；场馆背景按当前幕消息的发送者角色 / 出口类别取（与场景模式同一套四场馆素材与分组规则）；发言人 LPC 角色 + 星露谷式气泡（名字 + 角色（与名字重复时省略）+ 态度 + 打字机台词）；出口消息给出口卡（抬头 `报告机构 · 快讯/公告栏/复核公告 · 第 r 轮`，读 `meta.outlets`），扩散与余波给五群体报告卡（`五个群体 · 此刻的信念` / `余波 · 终局`，五组均值条 + 数值 + 百分比 + 观点档位，红 ≥0.6 / 蓝 <0.4 / 米色观望）；顶部五群体条与底部时间轴（共享 `RefreshStrip / RefreshRail`）跟着当前幕轮次走，左下字幕 chip `第 r / R 轮 · 场馆`。
  - 数据驱动：切换场景全部重建（`DirectorOnScenarioActivated`），某幕找不到对应消息时显示空位卡（「这个环节在本场景里没有发生 / 数据里找不到对应的消息或出口」）且芯片副行写 `本场景无此环节`，不编造；`seq_k20` 这种长场景会挑出更多候选行。`--director-smoke` 见下表。

## 场景 JSON 结构（`scenario_*.json`）

```jsonc
{
  "meta": { "scenarioId", "order", "shortName", "title", "desc", "source", "arm", "condition", "seed",
            "rounds", "agents", "eventCount", "messageCount", "expressionCount", "shotCount", "total", "t50",
            "validated", "generatedBy", "stats", "displayNote", "textNote", "textLayer",
            "packId", "labels": { "groups", "roles", "behaviors", "disabledMetric", "roleFallback" },
            "outlets": [ { "id", "label", "kind", "reach", "credibility" } ],
            "streams": [ { "id", "type", "label", "credLabel", "note" } ],
            "knobs":   [ { "key", "type", "min", "max", "defaultValue", "label" } ],
            "eventIds",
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

`packId / labels / outlets / streams / knobs / eventIds`（2026-12-30 起，见 `docs/SCENARIO_CONSOLE.md` §7）是导出时从剧本包 `scenarios/packs/<pack>.json` 注入的剧本元数据：播放器与编辑器的组名 / 角色名 / 行为名、出口芯片与默认行、数据流与场景事件芯片、四行可编辑参数标签、对比表「终局关闭上传人数」都读它。旧库 JSON 没有这些键时回退到内置默认（= `smartwatch_privacy` 包）。切换场景时顶部五格群体条、名册、Detail 的组名都会按 `meta.labels.groups` 重写（2026-12-30 修复，任何 5 组 A–E 的剧本包都能正确显示）。`knobs[].min / max / defaultValue` 一律是字符串（`defaultValue: ""` 表示可空，JsonUtility 没有 nullable / variant）。注意 UI 形状仍按 5 组 A–E 与 4 个可编辑参数行固定（新包参见 docs/SCENARIO_PACK_GUIDE.md §4.6）。「剧本」模式不走场景 JSON：它直接读写 `scenarios/packs/<pack_id>.json` 与 `scenarios/<script>.json`（`LogDrivenPack.cs` 自带保留未知字段的有序 JSON 树 `PNode`，写回时只替换被编辑的键）。

## 验证 / 截图模式（命令行参数）

| 参数 | 作用 | 产物 |
|---|---|---|
| `--capture` | 截 43 张：库场景 1 的 22 个回放时刻、场景 2–8 的 `speech` / `summary`、观测台 R01/R03/R06/R08/R30 以及 `seq_k1 R1 D-1`、`alt_k8 R6 A-1` | `Build/capture_logdriven/` |
| `--editor-smoke` | 打开编辑器在 `seq_k8` 上做一整套编辑（rounds 12、seed 7、D 30、双源 10；R4 company_blog 辟谣；R3 A-1 → D-2/D-3 私密辟谣；R9 撤回 multi_source）→ 运行 → 剧本往返 → 触发错误横幅，约 45–90 s | `Build/capture_editor/`（9 张 + `ed_summary.txt`），并写 `runs/sandbox/scenario_custom_seq_k8_s7.json` |
| `--sandbox-smoke` | 驱动一次真实重跑管线（非法参数错误横幅 + 场景 1 在 seed 1 重跑），约 3.5 分钟 | `Build/capture_sandbox/`（6 张 + `sbx_summary.txt`） |
| `--voice-smoke` | 需要预置夹具 `runs/sandbox/scenario_voice_smoke.json` 与 `runs/sandbox/jobs/voice_smoke_applied.json`：验证 F2 刷新拾取 LLM 台词层 | `Build/capture_voice/`（3 张 + `vs_summary.txt`） |
| `--pack-smoke` | 剧本模式全流程冒烟（约 1 分钟）：打开 `example_rumor` → 内置只读被拒 → 改标题 / D 人数 / A 初值 / e02 stance·cred → `+ 事件 e04_new` → 另存 `smoke_pack`（体检 `36 人 · 30 轮`）→ 试跑 seed 0 · 12 轮 · knob 6/6（约 15–20 s）→ 新页签进观测台 → knob 99 报错 → 另存冲突报错 → 自清理 | `Build/capture_pack/`（9 张 + `pk_summary.txt`）；临时包 / 沙盒场景自动删除 |
| `--stage-smoke` | 场景模式冒烟（约 3 s）：切到「场景」模式，`seed_b6` R1 跟随焦点 / R1 办公室 / R2 住宅 / R2 会议室 / R2 街道 / R3 办公室 → `seq_k8` R6 街道 / 办公室 → 若 `runs/sandbox/` 里有非默认剧本包场景（如 `example_rumor`）再截其 R1 / R2 两帧；写每帧的场馆、演员、气泡、屏幕文字 | `Build/capture_stage/`（8 或 10 张 + `st_summary.txt`） |
| `--director-smoke` | 导演模式冒烟（约 9 s）：在启动时的首个场景（`seed_b6`）切到「导演」逐幕截八幕（第 3 幕默认 `已关闭上传` 截一帧，再切 `仍开启上传` / `转告他人` 各截一帧）；随后切到 `seq_k20` 逐幕再截八幕（长场景变体）；写每幕的 kind / 主消息 / 候选数 / 标题 / 右栏说明 | `Build/capture_director/`（18 张 `dr_01_outlet_tech_daily.png` … `dr_k20_08_*.png` + `dr_summary.txt`：`options=3 off:已关闭上传(1) \| on:仍开启上传(2) \| relay:转告他人(282)`、`k20_index=4`、`wall=4.4`；后缀数字是该选项下的候选消息条数） |
| `--video` | 场景 1 回放的 30 fps 确定性逐帧渲染（3061 帧，102.03 s） | `Build/capture_logdriven_video/`（再用 ffmpeg 合成 mp4） |

所有截图模式在完成或失败后自动退出，可脚本化（`SmartwatchLogDriven.exe --capture`，工作目录随意）。

## 素材与许可

- 字体 `Assets/Resources/Demo/NotoSansSC-VF.ttf`（`Resources.Load<Font>("Demo/NotoSansSC-VF")`，失败回退 `LegacyRuntime.ttf`）：Noto Sans SC，SIL OFL 1.1。
- 群体头像 `Assets/Resources/Demo/closeup_A/B/C/E.png`、`portrait_A..E.png`（由 LPC 角色精灵裁切放大；`closeup_D` 缺失时自动回退 `portrait_D`）：LPC 素材包，OGA-BY 3.0 / CC-BY-SA 3.0 / GPL 3.0，逐项作者见 `LPC_CREDITS/*.txt`。
- 场景模式素材（`LogDrivenStage.cs` 运行时按名加载）：`stage2_meeting_bg.png`、`stage2_home_bg.png`（本项目 PIL 重绘）；`stage2_street_bg.png`（Kenney Tiny City，CC0）；`stage2_workplace_bg.png`（LPC Revised: The Office + Kenney 盆栽，OGA-BY 3.0）；`agent_A..E_front.png`（LPC 角色，同上）；`sit_0..5.png`（LPC Be Seated!，**CC-BY-SA 3.0**，Eliza Wyatt / Redshrike）；`prop_ring_table.png`、`prop_chair.png`（程序绘制）；`prop_thin_monitor.png`（沿用原 Storyboard 工程的显示器素材）。
- 完整说明见仓库根 `THIRD_PARTY_NOTICES.md`（场景素材在第 4 节）。
