# 引擎场景观测台：事件序列成果接入日志驱动前端（2026-12-28）

> 目标：把真 seeds 巩固批（2026-12-28）的事件序列点火实验成果接进日志驱动前端，成为可切换多场景、可选人物、可逐轮观测的可运行程序。项目目录：`unity_viewer/`，可执行文件：`Build/SmartwatchLogDriven.exe`。

---

## 1. 一句话

`scenario_<id>.json`（8 个，每个一个引擎 seed 0 运行）+ `LogDrivenDemo.cs`（场景库 + 回放 + 观测台）：
顶部 8 个场景页签（键 1–8），`回放` 播该场景的导演规则影片，`观测` 可任选轮次（30 轮）与任一个体（50 人）查看状态、信念轨迹、最近公开发言、本轮收到的消息和发出的消息。所有数字、台词、镜头都从场景 JSON 读取，C# 中无硬编码数值。
2026-12-29 起第 9 个页签起是沙盒页签（`runs/sandbox/scenario_*.json`，存在即列出），顶部新增 `重跑` 按钮（键 F5）：对当前场景以后台进程调 `scripts/sandbox_runner.py` 以 seed+1 重跑（约 2.5–3 分钟，进度横幅），完成后自动刷新页签并切到新场景（§6 ②）。同日新增 `编辑` 模式（§6 ③）：同一页面三栏——改参数（种子/轮数/概率/人群构成）、编排干预时间表（媒体发布 / 个体发布 / 撤回）、点「运行此配置」后台引擎重跑——结果自动填入「结果对比」B 栏（A 基准 vs B 对照：信念轨迹双线 + 指标 Δ + 各组终值）。同日再完成 ④（§6 ④）：`scripts/realize_scenario_voice.py` 为任意沙盒/库场景生成 LLM 台词文本层并原位应用，观测台按 `F2` 重新读取沙盒页签即换上模型台词（证据行 `台词 模型`、来源行读 `meta.textNote`）。

## 2. 场景表（seed 0 快照 → 场景 JSON）

| # | id | 配置（BASE + 下列键） | 多 seed 结果行（20 seeds；seq_k1 为 5 seeds） | 镜头 | 台词来源 |
|---:|---|---|---|---|---|
| 1 | `seed_b6` | `seed_group=B, seed_count=6, seed_belief=.85`（demo treatment） | 20/20 · final .749 · T50 9.45（`coupling_selective.json` (1,1)） | 20 / 102.0 s | DeepSeek 409 + 场景 5 |
| 2 | `seq_k1` | `media_repetition=1` | 0/5 · final .008 | 13 / 67.0 s | 模板 166 + 场景 5 |
| 3 | `seq_k8` | `media_repetition=8` | 9/20 · final .499 · T50 8.33 | 16 / 82.0 s | 模板 375 + 场景 12 |
| 4 | `seq_k10` | `media_repetition=10` | 19/20 · final .645 · T50 8.89 | 16 / 82.0 s | 模板 385 + 场景 14 |
| 5 | `seq_k20` | `media_repetition=20` | 20/20 · final .776 · T50 8.95 | 17 / 87.0 s | 模板 375 + 场景 24 |
| 6 | `seq_cred90_k8` | `media_repetition=8, story_credibility=.90` | 20/20 · final .719 · T50 5.25 | 16 / 82.0 s | 模板 398 + 场景 12 |
| 7 | `alt_k8` | `multi_source_rounds=8` | 20/20 · final .678 · T50 6.30（`multisource_sequence.json`） | 18 / 92.0 s | 模板 377 + 场景 12 |
| 8 | `samecred_k8` | `multi_source_rounds=8, multi_source_credibility=.55` | 11/20 · final .553 · T50 9.27 | 17 / 87.0 s | 模板 376 + 场景 12 |

- BASE（与 `run_event_sequence_ignition.py` 一致）：50 agents、30 rounds、`base_public_rate=.20`、`peer_pressure=0`、`micro_macro_coupling=1`、`selective_exposure=1`、`condition=none`。
- `seed_b6` 仍是冻结的 treatment 运行（与 `log_driven.json` 同一份日志），也是唯一带已验收 LLM 文本层的场景；其余 7 个场景用模拟器模板台词 + 场景原文，`meta.textNote` 与底部来源行都写明，证据行标注 `台词 模型 | 场景 | 模板`。
- 每个场景的多 seed 结果行（`meta.stats`）实时读自 `runs/social_eval/event_sequence_ignition.json` / `multisource_sequence.json` / `coupling_selective.json`；seed 0 读数（`meta.displayNote`）由快照重算并与对应结果 JSON 的 seed 0 行逐项核对（1e-6）。

## 3. 导出管线（`scripts/export_scenarios.py`）

```bash
PYTHONPATH=src python scripts/export_scenarios.py               # 缺缓存则先跑引擎（--workers 7），再导出全部 8 个
PYTHONPATH=src python scripts/export_scenarios.py --export-only # 只用 runs/social_eval/scenario_<id>_seed0_rounds.json
PYTHONPATH=src python scripts/export_scenarios.py --only alt_k8 --export-only
```

- 快照缓存：`runs/social_eval/scenario_<id>_seed0_rounds.json`（30 轮完整快照，含 expressions，26–36 MB，不进构建产物）；`seed_b6` 直接读冻结的 `demo_treatment_rounds.json`。
- 产物：`unity_viewer/Assets/StreamingAssets/scenarios/scenario_<id>.json`（紧凑 JSON，约 1.0–1.35 MB）：`meta` / `events`（每条送达一行 `ev_%05d`）/ `messages`（每条消息一行：有效台词、`text_source`、`template_text`、sdqc、stance、influence、recipients、max_delta、top delivery）/ `shots`（导演规则）/ `rounds`（30 轮 × 紧凑个体状态）。`meta.config`（`scenario_config`：BASE + 该臂键 + 五组人数/初值 + 空 `interventions`）是该场景的可编辑参数集，即沙盒 runner 的 base 配置（见 §6）；播放器 `JsonUtility` 忽略该字段。
- 镜头规则：沿用影片的 19 条规则菜单 + 收尾 summary；某臂日志中找不到对应消息的规则跳过（导出日志 `skipped=` 记录）；挑到已被前面规则选中的消息时记为 `<rule>:dup` 跳过；**按消息 kind 定版式**（`kind=media` → headline，其余 speech；重复发布的 e03 / independent_lab 复核会成为 Δ 类规则的最大值落点，此前固定 speech 导致校验报错，已修）。内容镜头按 `(round, trace index)` 排序，summary 收尾。
- 校验（任一失败退出非零）：event/message/shot id 唯一、meta 计数、轮数、event_id↔message_id↔round↔speaker 连接、top delivery、空文本、版式↔kind、内容镜头消息不重复、日志顺序、summary 收尾、`rounds` 与原始快照逐个体 1e-9 对齐、seed 0 final/T50 与多 seed 结果文件对齐、文本层覆盖/来源一致（仅 seed_b6）、`seed_b6` 与冻结 `log_driven.json` + `demo_data.json` 逐帧对等（`check_treatment_parity`）。
- 每个场景当前跳过的规则：seq_k1 `first_support_post, max_delta_delivery:dup, peak_round_voice, first_voice_A:dup, rumor_unease_max_net:dup`；seq_k8/k10 `first_deny_post, max_delta_delivery:dup, max_net_comment:dup`；seq_k20 / seq_cred90_k8 同 seq_k8；alt_k8 `first_deny_post`；samecred_k8 `first_deny_post, max_net_comment:dup`；seed_b6 无跳过。

## 4. Unity 运行时（`Assets/Scripts/LogDrivenDemo.cs`）

- 启动时读取 `StreamingAssets/scenarios/scenario_*.json`（`JsonUtility`，`LogData` = meta/events/messages/shots/rounds），按 `(meta.order, scenarioId)` 排序；若目录不存在则回退到旧单影片 `log_driven.json` + `demo_data.json`。
- 顶部 chrome（TL 坐标，1920×1080）：标题牌「引擎场景 · 观测台」(105,82,330×64)；场景页签 (447…, 88, 高 52, `序号+短名`，当前页签深棕底金字；x 到 1490 为止，宽 ≤146，页签多时变窄、字号自动 16→13→11)；`回放`/`观测`/`编辑`/`重跑` 四按钮 (1500/1577/1654/1731, 88, 各 75×52，当前模式金色底)；描述行 (105,150) `title ｜ desc`；统计行 (105,177) `meta.stats ｜ meta.displayNote`；右侧徽章 (1315,152,500×44)（回放：`回放 · sNN/总数 · Rxx · rule`；观测：`观测 · Rxx/30 · agent [· 自动]`；编辑：`编辑 · 未修改` / `编辑 · K 处改动 [· 上次结果 <id> 已入对比 B]`）；沙盒任务横幅 (105,148,1200×54) 只在重跑中/刚完成/失败时出现，盖住描述行与统计行（§6 ②③）。
- 观测台三栏（y 204–936）：
  - **群体名册** (105,204,550×732)：A→E 分组，组色块 + 组均值 + 102×34 个体格（id、信念 %、信念条；本轮发过消息的个体顶部金条；选中格金色底 + 棕描边）。
  - **Detail** (667,204,480×732)：分组色带 + id + 角色、头像（closeup 缺失回退 portrait，D 组用 portrait_D）、大号信念 % + 档位文字、行为 chip（`stay` 保持默认 / `disabled` 已关闭上传 / `feature_on` 仍开启上传）、`触达 · 发声 · role`、6 格（信任/效价/唤醒/不确定/检索/记忆；效价为 0 中心双向条，记忆显示条数不显示条）、R1–R30 信念轨迹（当前轮金色、过去组色、未来灰色，0.6 参考线）、该个体最近一次 public/post/media 发言（≤当前轮）。
  - **本轮动态** (1159,204,656×732)：本轮收到的送达按 |Δ信念| 取前 5（行 = 发送者→接收者 · kind/visibility · b0→b1 (Δ) · 台词；点击行选中发送者）；本轮该个体发出的消息取前 3（kind/visibility · channel · sdqc · 送达人数 · max Δ · 台词）。
- 顶部五组槽与底部 30 刻度轨道跟随当前轮（观测轮 / 镜头所属轮）；影片镜头标记仍按当前场景的 `shots[].round_index` 重建。
- 回放：与旧单影片相同的版式与驱动动画（speech / headline / summary），切换场景后重建 `ShotsRoot`；`←/→` 跳镜头，点击轨道跳到该轮对应镜头。
- 观测：`←/→` 换轮、`空格` 自动步进 1.6 s/轮（到 R30 停）、`W/S/↑/↓` 顺序换人、点击名册或收到消息行选人、`R` 回 R1、`Tab` 循环 回放 → 观测 → 编辑。
- 重跑：`F5` 或点 `重跑` 按钮 = 当前场景 seed+1 后台重跑（§6 ②）；运行中按钮变金色「重跑中」，同一时间只跑一个任务，跑的时候可以继续看别的页签。
- 刷新页签：`F2` = 重新读取 `runs/sandbox/scenario_*.json` 并重建页签，按 scenarioId 留在当前场景重新激活（编辑模式下当前场景的草稿保留；沙盒任务运行中拒绝并提示）；绿色横幅 `已刷新沙盒页签 · K 个 · 当前 <id> · <textNote>` 停 6 s。外部脚本改了沙盒场景 JSON（如 §6 ④ 的 LLM 台词）后无需重启程序。
- 编辑：点 `编辑` 按钮或 `Tab` 进入（§6 ③）；`1–9` 换来源场景（各场景草稿独立保存），`←/→` 换对比对象，`×` 删除时间表条目。

## 5. 校验与捕获（2026-12-28）

- 导出：8 个场景全部通过校验写出（`seed_b6` 与冻结影片逐帧对等不变；其余 7 个 seed 0 final/T50 与多 seed 结果文件一致：.001/—、.628/8、.676/8、.781/8、.726/5、.685/6、.605/8）。
- 构建：`LogDrivenBuild.BuildPlayer` 通过（`Build/SmartwatchLogDriven.exe`，`Assembly-CSharp.dll` 2026-12-28 20:19；`Build/SmartwatchLogDriven_Data/StreamingAssets/scenarios/` 含 8 个场景 JSON）。
- 捕获：`--capture` 43 张全部生成（`Build/capture_logdriven/`，逐张目检后已清理，可随时重跑再生成）：`log_01…log_22`（seed_b6 影片 20 镜头 + 两张起始帧）、7 个场景各 `scn_<id>_speech/summary`、`obs_R01/R03/R06/R08/R30`、`obs_seq_k1_R1_D-1`、`obs_alt_k8_R6_A-1`；逐张目检：页签/描述/统计/徽章不越界，名册 50 格齐全，Detail 与动态行数值与 JSON 一致（例如 seed_b6 R3 顶部槽 45/84/34/40/41 与名册均值一致；alt_k8 R6 A-1 收到 independent_lab 复核 0.639→0.705 Δ+0.065）。
- 视频：`--video` 重渲 seed_b6 影片 3061 帧（帧目录 1.5 GB，编码后已删）并重编 `Build/SmartwatchLogDriven.mp4`（10.7 MB，102 s，新 chrome：页签 + 观测台标题；抽帧 3.0 s s01 / 92.0 s s19 核对内容与 chrome 一致；90.0 s 恰在 s18→s19 镜头边界，内容区为空属切换瞬间）。

## 6. 沙盒编辑器进度（①②③④ 已完成）

当前程序已能**在程序内设计并运行场景**（③）：`编辑` 模式三栏（参数 / 消息时间表 / 结果对比），改参数、按轮次编排发布/撤回、点「运行此配置」，后台以同一 runner 重跑引擎（约 1–3 分钟，进度横幅同 ②），完成后新场景入页签并自动填入对比 B（A 基准 vs B 对照）。`重跑`（②）保留：不改配置按 seed+1 重跑当前场景。用户提出的最终形态（类似「反叛公司」的沙盒：自选/新建场景，调人群比例与信念，在指定轮次发布/撤销消息，立即看后果）分四步，用户指示逐项做，**① 于 2026-12-28、② / ③ / ④ 于 2026-12-29 完成**：④ 新脚本 `scripts/realize_scenario_voice.py` 为任意沙盒/库场景生成 LLM 台词并原位应用（`runs/sandbox/` 下的场景），播放器 `F2` 重新读取沙盒页签即为当前场景换上模型台词；真实 DeepSeek 样例与批量需用户提供 key（`COGMEM_LLM_API_KEY` 仅环境变量），离线 mock 已验通全链路。

### ① 引擎 runner：可编辑配置 + 定时发布/撤回 + 导出（2026-12-28 完成）

**可编辑参数**（`meta.config` = `sandbox_runner.base_config(id)`）：`seed`、`rounds`、`base_public_rate`、`peer_pressure`、`micro_macro_coupling`、`selective_exposure`、`seed_group` / `seed_count` / `seed_belief`、`media_repetition`、`story_credibility`、`multi_source_rounds`、`multi_source_credibility`、`groups.{A..E}.count` / `groups.{A..E}.initial_belief`、`interventions`。默认值 = 该 base 场景配置（BASE：30 轮 / scale 2 / peer_pressure 0 / base_public_rate .20 / coupling 1 / selective 1；五组 6/6/4/28/6、初值 .20/.25/.20/.15/.20）。

**引擎接口**（`scripts/run_smartwatch_p1.py` 两个可选参数，默认行为不变，不改内核/网络数学）：
- `group_overrides`：`{组: {"count", "initial_belief"}}`，建组时覆写人数与初始信念（人数变则整组重建，如 D 28→14 后只有 D-1..D-14）。
- `interventions`：定时干预，在主循环每轮「场景事件 → media_repetition → multi_source」之后、`apply_group_norms` 之前执行：
  - `publish` via `media` → `kernel.publish(outlet_id, text, stance, credibility, kind, sdqc)`：受众 = 媒体触达 `round(reach×N)`，媒体议程照常累积；`credibility` 缺省用媒体自身；消息 id `media_XXXX`。
  - `publish` via `agent` → `kernel.deliver(Message(id=干预 id, …))`：`public` 发全体但受选择性接触过滤（信念 ≥.60 且 stance <.50 的收不到）；`private` 只发 `recipients`（必填非空、不能只含发送者）；`credibility` 为接收者采用的发送者可信度，缺省用发送者群体可信度；消息 id = 干预 id（`iv01`…）。
  - `retract` → 从该轮起截断目标流：`e03_media_story`（R1 报道 + 所有重复/奇数轮 e03）、`independent_lab`（偶数轮复核）、`multi_source`（整个交替流）、任意场景事件 id（如 `e06_user_disables`）、`iv:<id>`（同配置里的发布；撤回轮 ≤ 发布轮则发布不生效）。

**`scripts/sandbox_runner.py`**：`base_config(id)` / `load_config_file(path)`（沙盒配置 JSON 或场景 JSON 的 `meta.config`）/ `normalize_config(cfg)`（补默认、类型范围校验，中文错误一次性抛 `ConfigError`）/ `run_config(cfg)` / `export_scenario(cfg, result, …) -> (data, errors, skipped)`（与 `export_scenarios.py` 共用 `build_log` / `build_shots` / `validate`，模板台词，`generatedBy=scripts/sandbox_runner.py`）/ `run_and_export(cfg, out, …)` 默认写 `runs/sandbox/scenario_<id>.json`。`meta.desc` = 「基于 <base> · 改动列表」，`meta.stats` = 「沙盒运行 · seed N · K 处差异」。

```bash
PYTHONPATH=src python scripts/sandbox_runner.py --base seq_k8 --print-config
PYTHONPATH=src python scripts/sandbox_runner.py --base seq_k8 --set media_repetition=12 --set groups.D.count=20 --id k12_d20
PYTHONPATH=src python scripts/sandbox_runner.py --config runs/sandbox/scenario_k12_d20.json --set media_repetition=8
PYTHONPATH=src python scripts/sandbox_runner.py --base seq_k8 --intervention '{"action":"retract","round":9,"target":"e03_media_story"}'
```

`--set KEY=VALUE` 按 JSON 解析；`--intervention` 收 JSON 对象或数组；`--print-config` 只打印归一化配置不跑引擎；`--id/--short/--title/--desc/--order/--out` 透传。

**校验（自测脚本运行后已删）**：
- 基座 parity：`seq_k1/k8/k10/k20`、`seq_cred90_k8`、`alt_k8`、`samecred_k8` 的 base 配置重跑快照与缓存 JSON 规范化后逐位一致；`seed_b6` 为冻结旧快照（缺 `public_channel_closed`、`micro.memory_count` 全 0），忽略这两处后 30 轮逐位一致，final .767744 / T50 5 = `coupling_selective.json` (1,1) seed 0。注意 `snapshot()["media_agenda"]` 与最终值同引用（每轮快照序列化后都是最终议程），跨运行比较快照须忽略该键。
- 参数编辑复现已知臂：seq_k8 `media_repetition` 8→12 == seq_k12（.712232 / 8）；seq_k8 `story_credibility=.90` == seq_cred90_k8（.725663 / 5）；alt_k8 `multi_source_credibility=.55` == samecred_k8（.604562 / 8）；seq_k1 + `seed_group=B, seed_count=6, seed_belief=.85` == seed_b6（.767744 / 5）；seq_k1 + `multi_source_rounds=8` 快照 == alt_k8（.685025 / 6）。
- 撤回：seq_k8 + retract `e03_media_story`@5 快照 == `media_repetition=4`（摘要 10c0272a6c72b7b3，.066663 / — == seq_k4 行）；alt_k8 + retract `independent_lab`@6（rounds=8）→ R1–R5 与 base alt_k8 逐位一致（忽略 media_agenda）、R6–R8 不同，终局议程 independent_lab .64→.32，终值 .613 / T50 7；seq_k8 + retract `e06_user_disables`@2 → 无 e06 消息，终值 .015 / —；seq_k8 + retract `e03_media_story`@1 → 无 tech_daily 送达，终值 .0013 / —。
- 发布：media（independent_lab R3，cred .90，stance .8）→ 1 条 expression、25 人送达、influence .45，终值 .667 > base .628；agent（C-1 public debunk R6，cred .95）→ `iv01` kind debunk / sdqc Deny，46 人送达（<49，选择性接触跳过），终值 .200 < .628；private（A-1→B-1 R4）→ 仅 (B-1, R4) 一条送达，终值 .625 / T50 8；同配置 `retract iv:<id>` 同轮 → 发布不生效（== base .62794 / 8），下一轮 → 生效（.317555 / —）。
- 群组编辑：seq_k8 D 28→14、D 初值 .15→.40、A 初值 .20→.60 → 36 人、D-1..D-14、无 D-15，`mean_initial_belief` .352778 = 12.7/36，终值 .636 / T50 7。
- 校验：17 类非法配置全部 `ConfigError`（未知键、越界、seed 无组、seed_count 超组人数、未知发送者/媒体/撤回目标、重复 id、private 无收件人 / `"all"` / 只发自己 / 含未知个体、round 越界、坏 sdqc）；合法配置（private 显式收件人 / public / media）接受。
- 导出：`run_and_export` 写 `runs/sandbox/scenario_selftest_k8.json`（`validate` 0 错误；2839 events / 128 messages / 16 shots；读回 `meta.config` 重跑计数一致）；CLI 冒烟（`--set` + `--intervention` 导出 17 镜头 / 339 模板 + 17 场景台词；`--config scenario_alt_k8.json --print-config` == alt_k8 base；非法配置 exit 1）。
- 构建：`LogDrivenBuild.BuildPlayer` 通过（Build StreamingAssets 8 个场景 JSON 已含 `meta.config`；C# 未改，`Assembly-CSharp.dll` 20:19 不变），`--capture` 43 帧 OK 后已删。

### ② 运行时重跑接入程序（2026-12-29 完成）

程序内 `重跑` 按钮（或 `F5`）：对**当前场景**以后台进程调用 `scripts/sandbox_runner.py`，以 seed+1 重跑引擎（同一配置、同一个 base），完成后新场景作为新页签出现并自动切过去。

**引擎与 runner 的小改动**（不改内核/网络数学，默认行为不变）：
- `run_smartwatch_p1.run(..., on_round=None)`：每轮快照之后回调 `on_round(round_no, rounds)`（只用于进度上报，不影响随机数/状态）。
- `sandbox_runner.py`：`run_config(cfg, collect_snapshots=True, on_round=None)`、`run_and_export(cfg, out_path=None, on_round=None, ...)` 透传回调；CLI 新增 `--progress-file PATH`，tmp + `os.replace` 原子写状态 JSON：
  - `{"stage":"run","scenarioId":..,"round":k,"rounds":n,"elapsed":s}`（开始一次 + 每轮一次）
  - `{"stage":"done","scenarioId":..,"path":"runs/sandbox/scenario_<id>.json","title":..,"stats":..,"final":..,"t50":..,"shots":..,"messages":..,"elapsed":s}`
  - `{"stage":"error","error":"..."}`（含 ConfigError；退出码仍非零）
- 默认身份改为 `scenarioId = custom_<base>_s<seed>`、短名 `<base 短名>·s<seed>`、标题 `沙盒派生：基于「<base 短名>」（<base 标题>）· seed <seed>`（同 base 不同 seed 不再互相覆盖；`--id/--short/--title` 仍可覆盖）。

**Unity（`LogDrivenDemo.cs`）**：
- 启动时从 `Application.dataPath` / cwd 向上找 `scripts/sandbox_runner.py` 得仓库根（编辑器 2 级、Build 3 级）；扫描 `<repo>/runs/sandbox/scenario_*.json` 并入场景列表（排序 `(order, scenarioId)`，沙盒页签 order 99）；`--capture` 的 43 帧循环跳过沙盒场景。
- `重跑`/`F5` → 库场景传 `--config unity_viewer/Assets/StreamingAssets/scenarios/scenario_<id>.json`，沙盒场景传 `--config runs/sandbox/scenario_<id>.json`（其 `meta.config.base` 仍是原库 base，所以沙盒页签再重跑 = seed 1→2→3 链），加 `--set seed=<seed+1> --progress-file runs/sandbox/jobs/player_job.json`；工作目录 = 仓库根；子进程环境 `PYTHONPATH=<repo>/src`、`PYTHONIOENCODING=utf-8`、`PYTHONUTF8=1`；`python` 取 PATH（可用 `COGMEM_PYTHON` 覆盖）；stdout/stderr 异步收集作错误兜底；退出时杀子进程；同一时间只跑一个任务。
- 轮询 `player_job.json`（0.25 s）：横幅 (105,148,1200×54) 深色 `沙盒重跑中：<短名> → seed N · Rk/30 · t s（引擎约 3 分钟，可先看其他页签）`，按钮变金色「重跑中」；失败（暗红）`沙盒失败：<label> · <runner 中文错误>` 停 16 s；完成（暗绿）`沙盒完成：<id> · final 0.xxx · T50 n → 已切到新页签` 停 9 s。跑的时候可继续浏览其他页签（轮询在 Update）。
- 完成：重扫 `runs/sandbox`、重建页签行（页签可重建；x 到 1570，宽 ≤146、随数量变窄、字号 16→13→11）、按 scenarioId 激活新场景（回放/观测均按新 JSON 重算）；来源行读 `沙盒场景 custom_<base>_s<seed>（… · seed N）· runs/sandbox/scenario_<id>.json · 台词 = 模拟器模板… · 已校验`。沙盒页签跨会话保留（文件在 `runs/sandbox/`，删除文件即移除页签）。
- 顶部 chrome：页签区收窄到 x 1570，按钮 `回放` 1580 / `观测` 1660 / `重跑` 1740（各 75×52）；提示行加 `F5 重跑下一 seed`。

**验证（2026-12-29）**：
- runner 冒烟：`--set media_repetition=99` → exit 1、进度文件 `{"stage":"error","error":"media_repetition 超出范围 [1, 30]（当前 99）"}`；`--base seq_k1 --set rounds=3` → `run` 阶段 → `done`（final .221975 / t50 -1 / 21 messages / 12 shots）。
- 构建：`LogDrivenBuild.BuildPlayer` 通过（`Assembly-CSharp.dll` 2026-12-29 13:07）；`--capture` 43 帧重生成并目检（8 页签 + 三按钮不越界，观测/回放内容不变），已删。
- `--sandbox-smoke`（构建后的 exe 实跑整条链路）：① 非法覆盖 → 横幅「沙盒失败：种子B6 → seed 1 · media_repetition 超出范围 [1, 30]（当前 99）」；② `重跑` → 「启动引擎…」→ 进度（R4/30 · 1 s，按钮「重跑中」）→ 141.6 s 完成 → 横幅「沙盒完成：custom_seed_b6_s1 · final 0.767 · T50 12 → 已切到新页签」，9 个页签、`种子B6·s1` 激活，来源行 `沙盒场景 custom_seed_b6_s1（custom_seed_b6_s1 · seed 1）· runs/sandbox/scenario_custom_seed_b6_s1.json · 台词 = 模拟器模板（337 条）+ 场景原文（5 条）· 已校验`。新场景 JSON：seed 1、19 镜头 / 342 消息 / 97.0 s / config 与 base seed_b6 仅 seed 不同；帧上数字与 JSON 逐项一致（R1 组均值 A 17% B 84% C 27% D 24% E 27%、D-1 21%；R6 A 37% B 84% C 30% D 43% E 46%、D-1 36%；final 0.766744、过线轮 12 = T50 12）；新场景回放 s02/19 正常、证据行台词标注「模板」。捕获 6 帧 + `sbx_summary.txt` 目检后已删，`runs/sandbox/` 已清。
- 链式：新场景 `meta.config` 读回 + `--set seed=2 --print-config` → base seed_b6 / seed 2 / seed_group B / seed_count 6 / seed_belief .85（再重跑即 seed 2）。
- 单次 30 轮 run：本轮实测 141.6 s（空闲单跑；此前 188 s）。

### ③ 场景编辑 UI（2026-12-29 完成）

`编辑` 模式（顶部第四个按钮 `编辑` 1654，或 `Tab` 循环 回放 → 观测 → 编辑）。新代码在 `unity_viewer/Assets/Scripts/LogDrivenEdit.cs`（`LogDrivenDemo` 的 partial 类，约 2000 行；UI 全部运行时由代码生成，不改场景文件）。进入后三栏（y 204–1004）：

- **参数** (105,204,672×800)：
  - 第 1 列：`种子 seed` 输入框（0–999999）+ `随机` 按钮；`轮数 rounds`（1–60）；`公开发声率`、`同伴压力`、`微观·宏观耦合`、`选择性接触`（0–1 滑块）；`种子组` 芯片 无/A/B/C/D/E，选组后 `种子人数`（1–组人数）与 `种子信念`（0–1）滑块生效，无组时置灰。改动即写入草稿（参数面板的滑块/输入在 `UpdateEditorInput` 里即时更新草稿、diff 与输出 id，不整栏重建）。
  - 第 2 列：`e03 重复轮数 media_rep`（1–rounds）、`e03 可信度`（默认/自定义 + 滑块，默认 .55）、`多来源轮数`（0–rounds）、`第二来源可信度`（默认/自定义，默认 .90）；`人群构成 · 人数 / 初始信念（每组 1–60 · 总人数 ≤ 200）`：五组各一行 组色条 + 名称 + `−`/输入框/`＋`（1–60）+ 初值滑块；下方 `总人数 N / 200`（超 200 红字「超限：运行会报错」）与说明「改人数会重排个体 id（如 A-1…）；个体消息的发送者 / 收件人按新人群自动校正」。
  - 底部：「相对 base 默认配置的改动（运行前预览）」逐行列出差异（最多 6 行，超出显示「… 共 K 处改动」；无改动时写「与 base 默认配置一致」）；输出 id 行 `输出 custom_<base>_s<seed> → runs/sandbox/scenario_<id>.json`；`恢复原配置` + `运行此配置（约 3 分钟 · 后台执行 · 完成后自动进入对比 B）` 按钮；小字「「运行此配置」把上方草稿写到 runs/sandbox/jobs/player_edit.json，由 scripts/sandbox_runner.py 重算引擎…」。
- **消息时间表 · 干预** (790,204,560×800)：顶行 `+ 发布 · 媒体` / `+ 发布 · 个体` / `+ 撤回` 三按钮与 `共 K 条 · 到轮次执行 · 点卡片编辑`；列表卡按轮次升序显示前 3 条（`R3 · 个体发布 · 私密 · iv02` + 预览行，选中金色底），点卡选中、`×` 删除（含 `删除此条` 按钮）；下方详情区按类型切换：
  - 媒体发布：轮次滑块（1–rounds）、出口 3 芯片（`科技日报 tech_daily` / `公司公告 company_blog` / `独立实验室 independent_lab`）、SDQC 5 芯片（无/Support/Deny/Query/Comment）、立场 stance（0–1，0=辟谣 · 1=传谣）、可信度 cred（默认/自定义 + 滑块）、正文 text（必填）、出口默认行（`科技日报 .55 / .85 · 公司公告 .35 / .90 · 独立实验室 .90 / .50；可信度留空=出口默认；出口决定触达`）、`iv` 引擎行（引擎在 round 轮按出口触达投递给个体；kind 固定 media，sdqc 只是标签）。
  - 个体发布：类型 comment/debunk/rumor、可见性 public/private、发送者 `◀ id ▶`（50 人循环，含 `CycleSender`）、SDQC、立场 stance、可信度 cred（默认/自定义；留空=发送者默认）、正文 text（必填）；`私密 private` 时显示 `收件人 recipients（必选 · 不能只发给自己）`：`已选 K 人`、五组各一行 组色条 + `X 全选`/取消 + 每人一格（选中=组色底白字，发送者=棕色底）；`公开 public` 时显示说明行（投递给全体、受选择性接触影响、无需选收件人）；底部单行引擎提示「公开 / 私密都在 round 轮发出；可信度留空取发送者默认；channel 随可见性。」
  - 撤回：轮次滑块；`数据流 stream（引擎内置的重复发布流）` 3 芯片：`e03_media_story`（R1 报道 + 所有重复/奇数轮 e03）、`independent_lab`（偶数轮复核）、`multi_source`（整个交替流）；`场景事件 event（该事件从 round 起不再发生）` 13 芯片（e01_prebunk … e13_platform_takedown）；`本配置的发布 iv:*（撤回后该条发布不再生效）` 列出本配置的 publish 条目；底部说明「撤回在 round 轮生效：该数据流 / 事件从该轮起停止（round 之前照常）。撤回 iv:* 时，若发布轮次 ≥ 撤回轮次则该条发布被跳过。」
- **结果对比** (1363,204,452×800)：`A 基准` / `B 对照` 两行选择器（`◀ ▶` 循环全部场景，B 可为「无（请选择或运行）」）；`群体平均信念轨迹（每轮）` 双线折线图（A 棕 `0.32,0.22,0.12`、B 蓝 `0.22,0.42,0.66`、0.6 参考线、横轴按对比两者最长轮数）；指标表 `终局均值 / 峰值均值 / 过线轮次 T50 / 终局关闭上传人数`（A 基准 ｜ B 对照 ｜ Δ = B−A；B 空显示 —；每场景按自身轮数算，T50 取 `meta.t50`，关闭上传 = 最后一轮 `behavior=="disabled"` 人数）；`终局各组均值（A ｜ B ｜ Δ B−A）` 五组表；A / B 两行说明（同族 stats / seed 0 displayNote / desc）；底部提示「◀ ▶ 切换 A（基准）与 B（对照，可为空）；运行完成后 B 自动指向新结果。切页签不丢草稿。」

**草稿与基准**：草稿按来源场景分开保存（`editDrafts[srcId]`）；进入编辑时按该场景 JSON 的 `meta.config` 重建 `editorBase`（diff 基准）并载入草稿（无草稿则载入 base 的克隆）；每次重建 `RebuildEditor` 会重新校验时间表（轮次夹到 1–rounds、发送者/收件人不在新名单则重置/剔除、无选中项时自动选中第一条）；`恢复原配置` 清空草稿回到 base。切场景或切去回放/观测再回来草稿仍在（不丢）。

**运行流程**：`运行此配置` → 前端校验（任一 iv 正文为空 / private 收件人空或仅发送者 → 红字提示，不启动；`StartEditorRun`）→ 写 `runs/sandbox/jobs/player_edit.json`（归一化后的完整 config：base + 编辑键 + groups + interventions，id 自动 `iv01…`）→ `StartSandboxProcess("编辑 → custom_<base>_s<seed>", "runs/sandbox/jobs/player_edit.json", "", true)` → 子进程与 ② 相同 `python -u scripts/sandbox_runner.py --config runs/sandbox/jobs/player_edit.json --progress-file runs/sandbox/jobs/player_job.json`，同一进度横幅与轮询（`沙盒重跑中：编辑 → custom_seq_k8_s7 · R3/12 · 5 s（引擎约 3 分钟，可先看其他页签）`，徽章 `编辑 · 编辑 → custom_seq_k8_s7 · 运行中`，运行按钮变金「运行中… 完成后自动填入右侧对比 B」；另一任务在跑时按钮写「沙盒忙：请等当前任务结束」）。完成后（`sandboxFromEditor=true`）：**留在编辑模式**，重扫沙盒页签（新场景加入页签行），横幅 `沙盒完成：<id> · final 0.772 · T50 4 → 对比 B 已更新` 停 9 s，`lastEditorResultId` = `cmpBId` = 新 id，徽章 `编辑 · K 处改动 · 上次结果 <id> 已入对比 B`；失败时暗红横幅（如 `沙盒失败：编辑 → custom_seq_k8_s7 · iv01.text 不能为空`）并留在编辑模式（若当前不在编辑模式，完成/失败仍按 ② 的默认逻辑切新页签或只显示横幅）。运行期间可切去别的页签（轮询在 `Update`），回编辑模式时对比 B 仍指向上次结果。

**引擎与 runner 的小修（不改内核/网络数学）**：
- `scripts/sandbox_runner.py`：新增 `_atomic_write_text(p, text)`（tmp + `os.replace`；Windows 上读取方持有文件句柄且未共享删除时 `os.replace` 抛 `PermissionError` → 退避重试 12 次再回退直接写），`_write_progress` 与 `export_scenario` 的最终 JSON 都改用它；C# `ReadSandboxProgress` 以 `FileShare.ReadWrite | FileShare.Delete` 打开进度文件，互不锁死。
- `scripts/run_smartwatch_p1.py` agent 发布分支：`credibility` 显式为 `null`（归一化后的配置里 agent 发布就带 `credibility: null`）时按缺省 0.5 占位、`sender_credibility` 仍为 None，kernel 用发送者自身可信度（`society.py:316-317`）——与键缺省时语义完全一致；修 `float(None)` 的 `TypeError`。
- 行为备注：`society.deliver` 的选择性接触对**所有**投递生效（`selective_exposure > 0` 且收件人信念 ≥ .60 且消息 `stance < .50` → 跳过），public 与 private 一样；导出只列实际送达过的 `messages`，所以低 stance 的干预在后期轮次可能只送达少数人甚至 0 人（不是 bug）。

**`--editor-smoke`（验证模式，约 45–70 s，不属 `--capture`）**：真实驱动一遍编辑器 → 运行 → 对比 → 错误路径 → 切模式草稿保持，写 9 帧 + `ed_summary.txt` 到 `Build/capture_editor/`。脚本（`EditorSmokeRoutine`）：选 seq_k8 → 进编辑 → rounds 12、seed 7（输入框）、D 组 30 人 / 0.30、multi_source_rounds 10 → 加媒体发布（R4 company_blog Deny stance .85 cred .45 + 正文）→ 加个体发布（R3 私密 debunk Comment stance .2，收件人 D-2、D-3 + 正文）→ 加撤回（multi_source R9）→ `ed_01…ed_05` → 点运行 → 轮询到 R≥3 截 `ed_06` → 完成截 `ed_07`（对比 B 已填）→ 切回放再切回编辑截 `ed_08`（草稿往返）→ 清空 iv01 正文再运行 → 红横幅截 `ed_09` → 列出页签写 summary（UIText/输入框用旧 `InputField` + `EventSystem`/`StandaloneInputModule`，点击用 `eChipImgs` 名称定位）。

**验证（2026-12-29）**：
- 构建 `LogDrivenBuild.BuildPlayer` 通过；`--editor-smoke` 全流程通过（`ed_summary.txt`）：`run_state=done wall=42.9`、`progress: stage=done id=custom_seq_k8_s7 … final=0.771860 t50=4 path=runs/sandbox/scenario_custom_seq_k8_s7.json`、`done_banner=沙盒完成：custom_seq_k8_s7 · final 0.772 · T50 4 → 对比 B 已更新`、`after_run: cur=seq_k8 edit=True curScn=2 scenarios=9 lastResult=custom_seq_k8_s7 cmpB=custom_seq_k8_s7`、`draft_roundtrip=True editMode=True`、`err_state=error err_banner=沙盒失败：编辑 → custom_seq_k8_s7 · iv01.text 不能为空`、页签表 1–8 + `99 custom_seq_k8_s7 short=e03×8·s7 [sandbox]`、`diff_count=6`（seed 0→7 | 总轮数 30→12 | 多来源轮数 0→10 | D组人数 28→30 | D组初值 0.15→0.3 | 干预 3 条（发布 2 / 撤回 1））。
- 引擎产物核对（`runs/sandbox/scenario_custom_seq_k8_s7.json`，校验 0 错误）：id/seed 7/rounds 12/agents 52/order 99/short `e03×8·s7`；meta.config 含 iv01（media R4 company_blog Deny stance .85 cred .45）→ 消息 `media_0040` R4 company_blog media 47 收件人 / 47 事件；iv02（R3 A-1 private debunk Comment stance .2 cred null → 用发送者默认可信度）→ 仅送达 D-2 1 条事件（D-3 在 R3 事件后已 ≥ .60，被选择性接触跳过）；iv03 retract multi_source@9 → independent_lab 仅 R2/4/6/8、tech_daily R1…R8、R9 起 multi_source 停止；18 镜头 / 163 消息 / 2434 事件。
- 目检 9 帧（已删）：ed_01 初始（徽章「编辑 · 未修改」、diff 框「与 base 默认配置一致」、A=seq_k8 曲线到 .628）；ed_02 媒体发布（company_blog / Deny active、cred 0.45 自定义 active、出口默认行、diff 6 条、输出 id）；ed_03 个体发布（私密、收件人网格 D 30 格 D-2/D-3 选中「已选 2 人」、底部引擎提示单行完整不裁切）；ed_04 撤回（3 卡 R3/R4/R9、multi_source active、13 事件 + iv:iv01/iv:iv02 chips）；ed_05 运行前（3 卡 + 撤回详情 + diff 6 条）；ed_06 运行中（深色横幅「沙盒重跑中：编辑 → custom_seq_k8_s7 · R3/12 · 5 s（引擎约 3 分钟，可先看其他页签）」、徽章「编辑 · 编辑 → custom_seq_k8_s7 · 运行中」、重跑中金色、运行按钮「运行中… 完成后自动填入右侧对比 B」）；ed_07 完成（绿横幅、第 9 页签、B = custom_seq_k8_s7·e03×8·s7、蓝线 12 轮 vs 棕线 30 轮、终局 0.628→0.772 Δ+0.144、峰值 0.629/0.772/+0.143、T50 8/4/−4、关闭上传 28/30/+2、五组终局 Δ +0.135…+0.149、A/B 说明行、徽章「编辑 · 6 处改动 · 上次结果 custom_seq_k8_s7 已入对比 B」）；ed_08 草稿往返（切回放再回编辑：草稿 6 处改动、绿色横幅、对比 B、9 页签都在）；ed_09 错误路径（清空 iv01 正文再运行 → 红横幅「沙盒失败：编辑 → custom_seq_k8_s7 · iv01.text 不能为空」、正文框上方「正文 text（必填）」）。
- `--capture` 43 帧重跑通过（页签 447…1490 + 四按钮不越界），已删。

### ④ 新场景的 LLM 台词（2026-12-29 完成）

新脚本 `scripts/realize_scenario_voice.py`：给任意场景 JSON（`runs/sandbox/scenario_*.json` 沙盒场景或库场景）的每条「模型台词位」生成 LLM 台词并写文本层，再把台词原位应用到场景 JSON。不需要快照文件——只用场景 JSON 的 `events / messages / rounds` 即可重建冻结管线的 prompt：`scripts/llm_voice.py`（`PROMPT_VERSION v2.1` 的 SYSTEM / `build_user_prompt` / `lint_line` / `recent_received` 原样复用）对 `is_llm_target` 的消息（`kind=rumor` 的私下转述 + `kind=comment && visibility=post` 的公开评论）逐条出题：群体画像 + 发送者当轮状态（`rounds[round][sender]`）+ 最近 3 条收到的消息（引擎模板文本）+ 标签类型红线；其余消息（媒体、`e_*` 场景事件、发布/撤回干预原文）不进模型，保留为 `source=scenario`。核验：用该脚本从库场景 `scenario_seed_b6.json` 重建的 409 条 prompt，`prompt_sha256` 与冻结 `runs/social_eval/llm_voice_text.json` 409/409 一致；冻结层作缓存 409/409 命中；冻结层应用回场景后与库内 `seed_b6` 消息逐条无差异。

**模式**（`COGMEM_LLM_API_KEY` 只从环境变量读、不落盘；未设 key 时只允许 `--preview`）：
- `--preview N` / `--preview-ids a,b`：打印表头（场景、目标数按标签、场景原文数、prompt 版本、system sha、模型、文本层缓存数）+ SYSTEM 全文 + 每条样例的模板原文与完整 user prompt；不调接口、不写盘。`--preview N` 按标签轮转取样（Support → Deny → Query → Comment → Rumor 各一条再下一轮）。
- `--limit N`：冒烟——只生成前 N 条待生成行（按 `(round, 首次事件 index)` 顺序），打印进度与 `模板「…」→ 模型「…」` 对照，文本层与场景 JSON 都不写。
- 批量（无 `--limit`）：并发生成全部待生成行（`--workers` 默认 8、`--temperature` 0.9、`--max-tokens` 80、`--retries` 2 次重写；lint 不过把错误拼进 `【重写】` 反馈重试，保留错误最少的一稿），打印每行 ok/FAIL、`llm ok / failed lint / missing / scenario`、按标签字数、重复文本、每标签样例；写文本层 `runs/sandbox/voice_<scenarioId>.json`（`--layer` 可改；**禁止**指向冻结的 `runs/social_eval/llm_voice_text.json`），随后**应用**到场景 JSON。
- 应用：`runs/sandbox/` 下的场景默认原位改写（`--no-apply` 只写文本层）；库场景拒绝 `--apply`（exit 1，库 JSON 是冻结资产），必须 `--out-scenario runs/sandbox/scenario_<id>_voice.json` 另存为新场景（`scenarioId=<id>_voice`、短名 `<短名>·台词`、标题加「（LLM 台词）」、`order 99`，可用 `--scenario-id/--short/--title/--order` 覆盖）；任一目标行 lint 失败或缺失 → 写文本层但**不应用**（exit 2，`--only <id>` 单条重试）。
- 文本层条目：llm 行 `text / source=llm / label / template_text / prompt_sha256 / model / temperature / chars / cjk / attempts / lint / round / sender / group / kind / visibility / state{belief,trust,valence,arousal,uncertainty,behavior} / received`（`--store-prompts` 另存 `user_prompt`）；scenario 行 `text / source=scenario / label=scenario / kind / visibility / round / sender / group / template_text / note`；meta `prompt_version / system_sha256 / model / base_url / temperature / max_tokens / generated_at / updated_at / source_scenario / scenario_id / message_count / llm_count / llm_ok / llm_failed / scenario_count / counts_by_label / note / generatedBy`（键序按消息顺序，同 `llm_voice_text.json` 的 `meta + texts` 结构）。
- 缓存：文本层即缓存——旧条目 `source=llm`、`prompt_sha256`（`sha256(SYSTEM + "\n\n" + user)` 前 16 位）与当前消息一致、`model` 相同、`temperature` 相同且 lint 通过则不再请求（seed / 参数 / 干预 / 发送者状态 / 收到的消息任一变化 → digest 变 → 自动重生成）；`--refresh` 忽略缓存全量重生成，`--only a,b` 只重生成指定 id（场景原文 id 提示后跳过，未知 id 报错）；只有新生成时才更新 `generated_at`，`updated_at` 每次批量写更新。
- 应用后场景 JSON：目标行 `text = 模型台词`、`text_source = "llm"`（`template_text` 保留引擎原句）；非目标行 `text_source = "scenario"`；`meta.textLayer = {source, promptVersion, model, temperature, generatedAt, llm, scenario, template: 0}`；`meta.textNote = 台词 = <model> 依群体画像 + 当轮状态实现（N 条）+ 场景原文（M 条）`（与库内 `seed_b6` 同格式）。应用前自检（`verify_applied`）：id 唯一、meta 计数、文本层覆盖全部消息、目标行 `text_source=llm` 且 `text == layer.text` 且重新 lint 通过且 `template_text` 在、非目标行 `text_source=scenario` 且 `text == template_text`、`events / shots / rounds` 逐字节未变。播放器渲染不用改：证据行读 `text_source` 显示 `台词 模型 | 场景 | 模板`，底部来源行读 `meta.textNote`；只有 `F2` 刷新页签是新加的。

**Unity（`LogDrivenDemo.cs`）**：
- `F2`（`ReloadSandboxFromDisk`）：重扫 `runs/sandbox/scenario_*.json`、`BuildTabs()`、按 scenarioId 重新 `ActivateScenario`（编辑模式下当前场景草稿因 `LoadEditorForCurrent` 早退保留；沙盒任务运行中提示 `沙盒运行中…等任务结束后再按 F2`）；绿色横幅 `已刷新沙盒页签 · K 个 · 当前 <id> · <textNote>` 停 6 s；提示行 `… F5 重跑下一 seed · F2 刷新页签 · 点击页签 …`。
- `--voice-smoke`（验证模式，不属 `--capture`）：期望 `runs/sandbox/scenario_voice_smoke.json`（模板版）与 `runs/sandbox/jobs/voice_smoke_applied.json`（LLM 版）；选 `voice_smoke` 页签第一条模型台词位镜头（模板版 → `vs_01_template.png`）→ 把 LLM 版覆盖 live 文件 → 调 `ReloadSandboxFromDisk()` → 同镜头 `vs_02_llm.png` → 观测台该镜头所属轮与发言人 `vs_03_obs.png`，写 `vs_summary.txt`（before/after 台词、`text_source`、`textNote`、`textLayer`、来源行、横幅、`pickup_ok`）。

```bash
PYTHONPATH=src python scripts/realize_scenario_voice.py runs/sandbox/scenario_custom_seq_k8_s7.json --preview 6          # 无需 key：prompt 预览
COGMEM_LLM_API_KEY=... python scripts/realize_scenario_voice.py runs/sandbox/scenario_custom_seq_k8_s7.json --limit 8  # 样例（先审后批量）
COGMEM_LLM_API_KEY=... python scripts/realize_scenario_voice.py runs/sandbox/scenario_custom_seq_k8_s7.json            # 批量 + 应用；之后在观测台按 F2
COGMEM_LLM_API_KEY=... python scripts/realize_scenario_voice.py unity_viewer/Assets/StreamingAssets/scenarios/scenario_seq_k8.json \
    --out-scenario runs/sandbox/scenario_seq_k8_voice.json                                                            # 库场景 → 新沙盒场景（不改库 JSON）
```

**验证（2026-12-29；离线 = 本地 mock OpenAI 兼容服务 + 真实 `--preview`。真实 DeepSeek 样例/批量因本机未设 `COGMEM_LLM_API_KEY` 未跑，命令同上）**：
- prompt 预览：`scenario_seq_k8.json --preview 6` → 30 轮 / 50 人 / 387 条 = LLM 目标 375（Support 16 · Comment 91 · Rumor 268）+ 场景原文 12，prompt v2.1 · system_sha256 aad6d123dc22468d；6 条样例按标签轮转（Support pub_0037 R6 B-3、Comment pub_0003 R2 B-1、Rumor e02_engineer_leak R1 A-1、Support pub_0055 R7 B-6、Comment pub_0004 R2 B-2、Rumor fwd_0020 R5 A-3），user prompt 含群体画像 / 当轮状态 / 最近收到的消息（模板文本）；`--preview-ids media_0002,pub_0057,nope` 跳过场景原文与未知 id。
- 沙盒 `custom_seq_k8_s21`（`sandbox_runner --base seq_k8 --set seed=21 --set rounds=8`，77 s，58 消息 = 目标 46（Support 1 · Deny 4 · Comment 24 · Rumor 17）+ 场景原文 12）对 mock 服务（校验 Bearer、model `deepseek-chat`、temperature 0.9、max_tokens 80、system sha `aad6d123dc22468d`）：`--limit 6` → 7 次请求（B-2 的 Comment 首稿坏句触发 `【重写】` 重试 → `2try ok`）、未写任何文件；批量 → 46/46 ok、写 `voice_custom_seq_k8_s21.json`（58 条）并原位应用；核对：events / shots / rounds 逐字节未变，58 条消息只有 46 条目标改了 `text` + `text_source=llm`，12 条非目标未动（`text_source=scenario`），meta 仅 `textLayer / textNote` 变化（`台词 = deepseek-chat 依群体画像 + 当轮状态实现（46 条）+ 场景原文（12 条）`），全量重新 lint 通过。
- 缓存与增量：原地再跑 → `cached 46 · to generate 0`、mock 请求数不变（54→54）、`generated_at` 保留、`updated_at` 更新；`--only fwd_0041` → 只 1 条请求并重新应用；`--refresh --limit 3` → 3 条冒烟不写盘；`--no-apply` → 只写文本层、场景 mtime 不变；`--only media_0002` → 提示「场景 / 干预原文（不走模型），已跳过」；未知 id → 报错。
- 失败路径：mock 对 E-6 的 Comment 永远返回坏稿 → `--only pub_0038` 3 次尝试均 FAIL（`写成了多句；Comment 对真假下了结论「是真的」；Comment 写成了问句`）→ 写文本层（llm_ok 45 / llm_failed 1）、**不应用**、exit 2、场景文件哈希不变；换回好 mock 再 `--only pub_0038` → ok 并应用。
- 库场景：`scenario_seq_k8.json --out-scenario runs/sandbox/scenario_seq_k8_voice.json` → 375 条生成、库文件哈希不变；新场景 `scenarioId=seq_k8_voice` / 短名 `e03×8·台词` / order 99 / `textLayer.source=runs/sandbox/voice_seq_k8.json`。库场景加 `--apply` → 拒绝（exit 1，库文件不变）；`--layer runs/social_eval/llm_voice_text.json` → 拒绝写冻结层（exit 1，哈希不变）；把冻结层复制到 `runs/sandbox/_tmp/layer_b6.json` 作缓存对 `scenario_seed_b6.json` 跑 → 409/409 命中、0 请求，产出的 `seed_b6_voice` 消息与库内 `seed_b6` 逐条相同。
- 播放器：重建 `Build/SmartwatchLogDriven.exe`（`Assembly-CSharp.dll` 2026-12-29 14:31，0 编译错误）；`--voice-smoke`（`voice_smoke` = seq_k8 seed 22 · 8 轮 · 53 消息 = 41 目标 + 12 原文）：`vs_01_template.png` 气泡为模板原句、证据行 `台词 模板`、来源行 `台词 = 模拟器模板（41 条）+ 场景原文（12 条）`、9 页签 `9 台词·冒烟`；覆盖 live 后 `ReloadSandboxFromDisk()` → 绿横幅 `已刷新沙盒页签 · 1 个 · 当前 voice_smoke · 台词 = deepseek-chat 依群体画像 + 当轮状态实现（41 条）+ 场景原文（12 条）`、`vs_02_llm.png` 气泡换成模型台词、证据行 `台词 模型`、来源行与 `textLayer`（`deepseek-chat/v2.1/llm=41/scen=12/tmpl=0`）正确、`pickup_ok=True`；`vs_03_obs.png` 观测台 R1 A-1「发出消息」为模型台词；提示行含 `F2 刷新页签` 且不越界。`--capture` 43 帧、`--editor-smoke`（`run_state=done wall=87.1`、`draft_roundtrip=True`、错误路径如常，9→10 页签）回归通过；捕获与 `runs/sandbox/` 目检后已清理。

④ 轮改动：新增 `scripts/realize_scenario_voice.py`；`unity_viewer/Assets/Scripts/LogDrivenDemo.cs`（`F2` → `ReloadSandboxFromDisk` / 提示行 `F2 刷新页签` / `--voice-smoke` + `VoiceSmokeRoutine` + `LayerDigest`）；重建 `Build/SmartwatchLogDriven.exe`；文档 `docs/SCENARIO_CONSOLE.md`、`unity_viewer/README.md`；未改 `scripts/llm_voice.py`、`scripts/realize_llm_voice.py`、`scripts/sandbox_runner.py`、`scripts/export_scenarios.py`、`StoryboardDemo.cs` / `StoryboardBuild.cs` / `StoryboardDemo.unity` / `Build/SmartwatchStoryboard.*` / 导演版视频与答辩材料 / `scripts/export_log_driven.py` / `Assets/StreamingAssets/log_driven.json` / 8 个库场景 JSON / `runs/social_eval/llm_voice_text.json`。

③ 轮改动：新增 `unity_viewer/Assets/Scripts/LogDrivenEdit.cs`；`unity_viewer/Assets/Scripts/LogDrivenDemo.cs`（四按钮 / Tab 三态 / `--editor-smoke` / `FileShare.Delete` 读进度 / `sandboxFromEditor` 与编辑结果落位）；`scripts/sandbox_runner.py`（`_atomic_write_text`）；`scripts/run_smartwatch_p1.py`（agent 发布 `credibility: null` 兼容）；重建 `Build/SmartwatchLogDriven.exe`；未改 `StoryboardDemo.cs` / `StoryboardBuild.cs` / `StoryboardDemo.unity` / `Build/SmartwatchStoryboard.*` / 导演版视频与答辩材料 / `scripts/export_log_driven.py` / `Assets/StreamingAssets/log_driven.json` / 8 个库场景 JSON。

② 轮改动：`scripts/run_smartwatch_p1.py`（`on_round` 回调）、`scripts/sandbox_runner.py`（`--progress-file` + 默认身份）、`unity_viewer/Assets/Scripts/LogDrivenDemo.cs`（重跑/横幅/页签重建）及重建的 `Build/SmartwatchLogDriven.exe`；未改 `StoryboardDemo.cs` / `StoryboardBuild.cs` / `StoryboardDemo.unity` / `Build/SmartwatchStoryboard.*` / 导演版视频与答辩材料 / `scripts/export_log_driven.py` / `Assets/StreamingAssets/log_driven.json` / 8 个库场景 JSON。
