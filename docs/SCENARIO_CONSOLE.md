# 引擎场景观测台：事件序列成果接入日志驱动前端（2026-12-28）

> 目标：把真 seeds 巩固批（2026-12-28）的事件序列点火实验成果接进日志驱动前端，成为可切换多场景、可选人物、可逐轮观测的可运行程序。项目目录：`unity_viewer/`，可执行文件：`Build/SmartwatchLogDriven.exe`。

---

## 1. 一句话

`scenario_<id>.json`（8 个，每个一个引擎 seed 0 运行）+ `LogDrivenDemo.cs`（场景库 + 回放 + 观测台）：
顶部 8 个场景页签（键 1–8），`回放` 播该场景的导演规则影片，`观测` 可任选轮次（30 轮）与任一个体（50 人）查看状态、信念轨迹、最近公开发言、本轮收到的消息和发出的消息。所有数字、台词、镜头都从场景 JSON 读取，C# 中无硬编码数值。
2026-12-29 起第 9 个页签起是沙盒页签（`runs/sandbox/scenario_*.json`，存在即列出），顶部新增 `重跑` 按钮（键 F5）：对当前场景以后台进程调 `scripts/sandbox_runner.py` 以 seed+1 重跑（约 2.5–3 分钟，进度横幅），完成后自动刷新页签并切到新场景（§6 ②）。同日新增 `编辑` 模式（§6 ③）：同一页面三栏——改参数（种子/轮数/概率/人群构成）、编排干预时间表（媒体发布 / 个体发布 / 撤回）、点「运行此配置」后台引擎重跑——结果自动填入「结果对比」B 栏（A 基准 vs B 对照：信念轨迹双线 + 指标 Δ + 各组终值）。同日再完成 ④（§6 ④）：`scripts/realize_scenario_voice.py` 为任意沙盒/库场景生成 LLM 台词文本层并原位应用，观测台按 `F2` 重新读取沙盒页签即换上模型台词（证据行 `台词 模型`、来源行读 `meta.textNote`）。
2026-12-30 晚：新增第 5 模式「场景」（`LogDrivenStage.cs`，§9）——按角色身份把人物放进公司会议室 / 办公室 / 街道 / 住宅四个场馆，逐轮演出各场馆的行为、屏幕公告与台词气泡；同时把 8 个库场景的页签短名 / 标题 / 描述从「e03×8」这类内部代号改成反映真实效果的名称（§2 表、§7 注）。

## 2. 场景表（seed 0 快照 → 场景 JSON）

| # | id | 页签短名（2026-12-30 晚改名） | 配置（BASE + 下列键） | 多 seed 结果行（20 seeds；seq_k1 为 5 seeds） | 镜头 | 台词来源 |
|---:|---|---|---|---|---|---|
| 1 | `seed_b6` | `6人种子·全扩散` | `seed_group=B, seed_count=6, seed_belief=.85`（demo treatment） | 20/20 · final .749 · T50 9.45（`coupling_selective.json` (1,1)） | 20 / 102.0 s | DeepSeek 409 + 场景 5 |
| 2 | `seq_k1` | `单次·不扩散` | `media_repetition=1` | 0/5 · final .008 | 13 / 67.0 s | 模板 166 + 场景 5 |
| 3 | `seq_k8` | `8轮·约半数扩散` | `media_repetition=8` | 9/20 · final .499 · T50 8.33 | 16 / 82.0 s | 模板 375 + 场景 12 |
| 4 | `seq_k10` | `10轮·近乎全扩散` | `media_repetition=10` | 19/20 · final .645 · T50 8.89 | 16 / 82.0 s | 模板 385 + 场景 14 |
| 5 | `seq_k20` | `20轮·全部扩散` | `media_repetition=20` | 20/20 · final .776 · T50 8.95 | 17 / 87.0 s | 模板 375 + 场景 24 |
| 6 | `seq_cred90_k8` | `8轮·高可信全扩散` | `media_repetition=8, story_credibility=.90` | 20/20 · final .719 · T50 5.25 | 16 / 82.0 s | 模板 398 + 场景 12 |
| 7 | `alt_k8` | `双源·复核全扩散` | `multi_source_rounds=8` | 20/20 · final .678 · T50 6.30（`multisource_sequence.json`） | 18 / 92.0 s | 模板 377 + 场景 12 |
| 8 | `samecred_k8` | `双源·同可信半数扩散` | `multi_source_rounds=8, multi_source_credibility=.55` | 11/20 · final .553 · T50 9.27 | 17 / 87.0 s | 模板 376 + 场景 12 |

- 页签短名 / `meta.title` / `meta.desc` 于 2026-12-30 晚改名（用户要求去掉「e03×8」这类内部代号、改成反映真实效果的名称）：8 个库 JSON 只改了这 3 个 `meta` 名称键，`events / messages / shots / rounds / meta.config` 等其余字节与 HEAD 一致（已 diff 核对非名称改动 0 行），导出脚本 `scripts/export_scenarios.py` 里的 `short/title/desc` 同步更新；新标题 / 描述见各 JSON `meta`，如 `seq_k8`「同一故事重复 8 轮（单一来源，可信度 .55）」/「科技日报第 1–8 轮重复发布 · 20 seeds 9/20 扩散 · 临界」。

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
- 产物：`unity_viewer/Assets/StreamingAssets/scenarios/scenario_<id>.json`（紧凑 JSON，约 1.0–1.35 MB）：`meta` / `events`（每条送达一行 `ev_%05d`）/ `messages`（每条消息一行：有效台词、`text_source`、`template_text`、sdqc、stance、influence、recipients、max_delta、top delivery）/ `shots`（导演规则）/ `rounds`（30 轮 × 紧凑个体状态）。`meta.config`（`scenario_config`：BASE + 该臂键 + 五组人数/初值 + 空 `interventions`）是该场景的可编辑参数集，即沙盒 runner 的 base 配置（见 §6）；播放器 `JsonUtility` 忽略该字段。2026-12-30 起（§7）`meta` 另含 6 个剧本包键 `packId / labels / outlets / streams / knobs / eventIds`，场景的全部剧本数据（组 / 出口 / 流 / knob 标签 / 组名）都来自 `scenarios/packs/<pack>.json`。
- 镜头规则：沿用影片的 19 条规则菜单 + 收尾 summary；某臂日志中找不到对应消息的规则跳过（导出日志 `skipped=` 记录）；挑到已被前面规则选中的消息时记为 `<rule>:dup` 跳过；**按消息 kind 定版式**（`kind=media` → headline，其余 speech；重复发布的 e03 / independent_lab 复核会成为 Δ 类规则的最大值落点，此前固定 speech 导致校验报错，已修）。内容镜头按 `(round, trace index)` 排序，summary 收尾。
- 校验（任一失败退出非零）：event/message/shot id 唯一、meta 计数、轮数、event_id↔message_id↔round↔speaker 连接、top delivery、空文本、版式↔kind、内容镜头消息不重复、日志顺序、summary 收尾、`rounds` 与原始快照逐个体 1e-9 对齐、seed 0 final/T50 与多 seed 结果文件对齐、文本层覆盖/来源一致（仅 seed_b6）、`seed_b6` 与冻结 `log_driven.json` + `demo_data.json` 逐帧对等（`check_treatment_parity`）。
- 每个场景当前跳过的规则：seq_k1 `first_support_post, max_delta_delivery:dup, peak_round_voice, first_voice_A:dup, rumor_unease_max_net:dup`；seq_k8/k10 `first_deny_post, max_delta_delivery:dup, max_net_comment:dup`；seq_k20 / seq_cred90_k8 同 seq_k8；alt_k8 `first_deny_post`；samecred_k8 `first_deny_post, max_net_comment:dup`；seed_b6 无跳过。

## 4. Unity 运行时（`Assets/Scripts/LogDrivenDemo.cs`）

- 启动时读取 `StreamingAssets/scenarios/scenario_*.json`（`JsonUtility`，`LogData` = meta/events/messages/shots/rounds），按 `(meta.order, scenarioId)` 排序；若目录不存在则回退到旧单影片 `log_driven.json` + `demo_data.json`；`ActivateScenario` 里 `ApplyMetaLabels(meta)` 按 `meta.labels` 覆盖组 / 角色 / 行为名与指标名（旧 JSON 无 `labels` → 默认 = `smartwatch_privacy` 包，见 §7）。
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
- 2026-12-30 更新（§7 / §8 / §9）：顶部按钮 6 个（回放 1500 / 观测 1553.2 / 编辑 1606.4 / 剧本 1659.6 / 场景 1712.8 / 重跑 1766，各宽 49）；页签从 x=441 起、x 到 1496 为止，≥10 个时超长标签按宽截断加「…」（不再溢出到按钮下）；`Tab` 循环 回放 → 观测 → 编辑 → 剧本 → 场景；剧本模式下 `F5` = 试跑、徽章「剧本 · <id> [· 内置只读 / 未保存改动]」、顶部两行说明换成剧本模式提示（见 §8）；场景模式徽章 `场景 · Rk/n · 场馆 · K 条 [· 播放中]`，快捷键与布局见 §9。

## 5. 校验与捕获（2026-12-28）

- 导出：8 个场景全部通过校验写出（`seed_b6` 与冻结影片逐帧对等不变；其余 7 个 seed 0 final/T50 与多 seed 结果文件一致：.001/—、.628/8、.676/8、.781/8、.726/5、.685/6、.605/8）。
- 构建：`LogDrivenBuild.BuildPlayer` 通过（`Build/SmartwatchLogDriven.exe`，`Assembly-CSharp.dll` 2026-12-28 20:19；`Build/SmartwatchLogDriven_Data/StreamingAssets/scenarios/` 含 8 个场景 JSON）。
- 捕获：`--capture` 43 张全部生成（`Build/capture_logdriven/`，逐张目检后已清理，可随时重跑再生成）：`log_01…log_22`（seed_b6 影片 20 镜头 + 两张起始帧）、7 个场景各 `scn_<id>_speech/summary`、`obs_R01/R03/R06/R08/R30`、`obs_seq_k1_R1_D-1`、`obs_alt_k8_R6_A-1`；逐张目检：页签/描述/统计/徽章不越界，名册 50 格齐全，Detail 与动态行数值与 JSON 一致（例如 seed_b6 R3 顶部槽 45/84/34/40/41 与名册均值一致；alt_k8 R6 A-1 收到 independent_lab 复核 0.639→0.705 Δ+0.065）。
- 视频：`--video` 重渲 seed_b6 影片 3061 帧（帧目录 1.5 GB，编码后已删）并重编 `Build/SmartwatchLogDriven.mp4`（10.7 MB，102 s，新 chrome：页签 + 观测台标题；抽帧 3.0 s s01 / 92.0 s s19 核对内容与 chrome 一致；90.0 s 恰在 s18→s19 镜头边界，内容区为空属切换瞬间）。

## 6. 沙盒编辑器进度（①②③④ 已完成）

当前程序已能**在程序内设计并运行场景**（③）：`编辑` 模式三栏（参数 / 消息时间表 / 结果对比），改参数、按轮次编排发布/撤回、点「运行此配置」，后台以同一 runner 重跑引擎（约 1–3 分钟，进度横幅同 ②），完成后新场景入页签并自动填入对比 B（A 基准 vs B 对照）。`重跑`（②）保留：不改配置按 seed+1 重跑当前场景。用户提出的最终形态（类似「反叛公司」的沙盒：自选/新建场景，调人群比例与信念，在指定轮次发布/撤销消息，立即看后果）分四步，用户指示逐项做，**① 于 2026-12-28、② / ③ / ④ 于 2026-12-29 完成**：④ 新脚本 `scripts/realize_scenario_voice.py` 为任意沙盒/库场景生成 LLM 台词并原位应用（`runs/sandbox/` 下的场景），播放器 `F2` 重新读取沙盒页签即为当前场景换上模型台词；真实 DeepSeek 样例与批量需用户提供 key（`COGMEM_LLM_API_KEY` 仅环境变量），离线 mock 已验通全链路。2026-12-30 起（§7）编辑器里出口芯片 / 出口默认行 / 数据流与事件芯片 / knob 标签 / 对比表第 4 行指标名都读当前场景 `meta` 的剧本包字段（旧库 JSON 没有则回退默认 = `smartwatch_privacy` 包）。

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
- 应用：`runs/sandbox/` 下的场景默认原位改写（`--no-apply` 只写文本层）；库场景拒绝 `--apply`（exit 1，库 JSON 是冻结资产），必须 `--out-scenario runs/sandbox/scenario_<id>_voice.json` 另存为新场景（`scenarioId=<id>_voice`、短名 `<短名>·台词`、标题加「（LLM 台词）」、`order 99`，可用 `--scenario-id/--short/--title/--order` 覆盖）；任一目标行 lint 失败或缺失 → 写文本层但**不应用**（exit 2，`--only <id>` 单条重试）。**2026-12-31 追加**：`--apply-library` 显式允许原位改写 `unity_viewer/Assets/StreamingAssets/scenarios/` 下的库场景 JSON（同样走 `verify_applied` 自检，events / shots / rounds 逐字节未变、`template_text` 保留；见 §11），不带该开关时库场景仍被 `--apply` 拒绝。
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

---

## 7. 剧本包（Scenario Pack）解耦（2026-12-30）

内核 `cogmem.social` 与剧本完全脱离：群体、出口、行为规则、模板台词、事件流、点火预设、LLM prompt、UI 标签、可编辑参数全部来自 `scenarios/packs/<pack_id>.json`。现有 8 个库场景、冻结文本层、多 seed 实验数字逐位不变（都属于默认包 `smartwatch_privacy`，`DEFAULT_PACK`）。新增剧本 = 新写一个包 JSON，内核与 runner 不用动（见文末「新增剧本」）。

### 包文件 `scenarios/packs/smartwatch_privacy.json`

`script_file: "../smartwatch_privacy.json"` 指向冻结的事实脚本（`claim_id / claim_text / truth / events[13]`，未改），包内其余键：

| 键 | 内容 | 原位置 |
|---|---|---|
| `pack_id` / `pack_version` / `title` | `smartwatch_privacy` / 1 / 智能手表健康数据泄露传闻 | — |
| `groups[5]` | 五组 GroupSpec：`group_id, label, role, count, reach, credibility, voice, privacy_concern, initial_belief, initial_affect, trust, color`（+ 可选 sd / 阈值 / 网络度 / `institution`） | `society.smartwatch_groups()` |
| `outlets[3]` | `tech_daily` 科技日报 media .85/.55 · `company_blog` 公司公告 company .90/.35 · `independent_lab` 独立安全实验室 independent .50/.90（`outlet_id, label, kind, reach, credibility`） | `society.smartwatch_outlets()` |
| `behavior` | 关闭上传规则：`role=heavy_user, triggered=disabled, weights, trust_drift, blocks` | `society.watch_behavior_rule()` |
| `copy` | `templates`（公开帖 / 私下转述模板台词）、`forward_text`、`forward_credibility`、`role_gate`、`default_gate`、`sdqc{trust_low, belief_high, trust_high, belief_low, uncertainty_high}` | `society.smartwatch_copy()` |
| `streams[3]` | `e03_media_story`（`repeat`，`rounds_key=media_repetition` / `credibility_key=story_credibility`，`label` e03 重复轮数 / `cred_label` e03 可信度 / `note`）、`multi_source`（`alternate`，`members=[independent_lab, e03_media_story]`，`rounds_key=multi_source_rounds`）、`independent_lab`（`publish`，复核原文 / stance .8 / `credibility_default` .9 / `credibility_key=multi_source_credibility` / `cred_label` 第二来源可信度）；`label / cred_label / note` 只供编辑器显示 | 引擎循环 + 编辑器常量 |
| `knobs{4}` | `media_repetition`（int 1.."rounds" 默认 1）、`story_credibility`（float 0..1 默认 null）、`multi_source_rounds`（int 0.."rounds" 默认 0）、`multi_source_credibility`（float 0..1 默认 null），各带 `type / min / max / default / label` | `sandbox_runner` 常量 + 编辑器标签 |
| `ignition` | 点火预设 `credible_media` / `lowcred_rumor` / `consent_warning`（实验脚本用） | `run_smartwatch_p1` 分支 |
| `event_overrides` | `e03_media_story`（`stance_key=seed_stance`）、`e02_engineer_leak`（`ignition_skips`） | 同上 |
| `director` | `outlet_group, group_voice_order, featured_events` | `export_scenarios.build_shots` |
| `voice` | `prompt_version` v2.1、`system`（SYSTEM 全文）、`group_profiles`、`sdqc_desc`、`trust_subject / trust_gloss`、`behavior_lines`、`comment_hint / rumor_hint`、`max_chars 34 / max_cjk 28`、`lint`（词表） | `llm_voice.py` 常量 |
| `labels` | `groups / roles / behaviors`（id → 中文名）、`disabled_metric`「终局关闭上传人数」、`role_fallback`「媒体」 | Unity `GroupLabels` 等常量 |

### 代码

- `src/cogmem/social/pack.py`（新）：`load_pack(spec=None)`（包 id / JSON 路径 / `Pack`；`None` → `DEFAULT_PACK = "smartwatch_privacy"`，未知包报 `FileNotFoundError` 并列出现有包）、`pack_for_scenario(data)`（按场景 JSON 的 `meta.packId`，缺省默认包）、`Pack`（`stream() / event() / event_ids() / institution_group_id / cred_keys() / knob_defaults()`）、`StreamDef`（含 `label / cred_label / note`）、`VoiceSpec`。
- `scripts/scenario_runner.py`（新）：通用 runner `run(condition, seed, ..., pack=None, options=None, group_overrides=None, interventions=None, on_round=None)`；`options` 收任意 pack knob（`media_repetition / story_credibility / multi_source_rounds / multi_source_credibility / seed_stance` 仍是具名参数）。`scripts/run_smartwatch_p1.py` 收缩为 `from scenario_runner import run` 的薄封装（其他实验脚本与 `sandbox_runner` 调用不变）。
- 内核 `society.py / world.py / __init__.py`：删除智能手表字面量（群体 / 出口 / 文案 / 行为规则 / 事件流），只保留通用机制（`GroupSpec / MediaOutlet / BehaviorRule / CopyPack / SocialKernel`）。
- `scripts/export_scenarios.py`：`pack_of(scn)`（`SCENARIOS` 条目可带 `"pack"`）、`pack_meta(pack)`、`scenario_config` / `build_shots(scn, log, pack)` / `export_one` 全走 pack；`_run_arm` 把包 id 传给 runner。`meta.config`、镜头规则、校验不变。
- `scripts/sandbox_runner.py`：`editable_keys(pack) = BASE_KEYS + pack.knobs`；`base_config / normalize_config / run_config / export_scenario` 按 `_scenario(base)["pack"]` 取包（组 / 出口 / 流 / 事件 / knob 标签与范围校验全来自包）；`--help` 与报错文案不变；导出同样写 `pack_meta(pack)`。
- `scripts/llm_voice.py`：`system_prompt(pack=None) / prompt_version(pack=None) / group_label / role_label / trust_gloss / build_user_prompt(..., pack=None) / lint_line(..., pack=None)`；默认包时 `PROMPT_VERSION = "v2.1"`、SYSTEM 与旧常量逐字节一致。
- `scripts/realize_scenario_voice.py`：`pack = pack_for_scenario(data)`；claim / truth 读 `pack.script`，prompt / lint 用该包（库场景 `seed_b6` 409/409 digest 不变）。

### 场景 JSON 的包元数据（`meta` 新增键）

8 个冻结库 JSON 原本**未重写**（无 `meta.packId` → 默认包）；**2026-12-30 晚例外**：仅把 8 个库 JSON 的 `meta.shortName / meta.title / meta.desc` 三个名称键改成反映真实效果的名称（用户显式要求，见 §2 表），其余字段与字节与 HEAD 一致（`git diff` 核对非名称行 0 行）；新导出 / 沙盒场景的 `meta` 多 6 个包键（字符串化，JsonUtility 无 nullable / variant）：

- `packId`；`labels{groups{id→label}, roles[{id,label}], behaviors[{id,label}], disabledMetric, roleFallback}`；`outlets[{id,label,kind,reach,credibility}]`；`streams[{id,type,label,credLabel,note}]`；`knobs[{key,type,min,max,defaultValue,label}]`（`min / max / defaultValue` 全为字符串，`null → ""`）；`eventIds[13]`。

### Unity（`LogDrivenDemo.cs` / `LogDrivenEdit.cs`）

- `LogMeta` 读上述字段（`LogLabels / LogOutletInfo / LogStreamInfo / LogKnobInfo`）；旧 JSON（无这些键）为 null → 内置默认 = `smartwatch_privacy` 包。
- `LogDrivenDemo.cs`：`ActivateScenario` 调 `ApplyMetaLabels(log.meta)`（先重置默认，再按 `labels` 覆盖组名 / 角色名 / 行为名 / `DisabledMetricLabel` / `RoleFallbackLabel`）；`BehaviorLabel / RoleLabel` 查字典，未知角色回落 `RoleFallbackLabel`。
- `LogDrivenEdit.cs`：四行 knob 标签（`KnobLabel(key, fallback)`）；媒体发布面板的出口芯片 / 出口默认行 / info 行、`NoSel` 提示（"科技日报 / 公司公告 / 独立安全实验室"）、新发布默认出口与默认 cred、载入 `iv.outlet_id` 校验都读当前场景 `meta.outlets`；撤回面板的数据流芯片 / StreamN 说明（`meta.streams` 按 id 排序 `id = note` 以 `·` 连接）/ 场景事件芯片（`meta.eventIds` 去掉流 id）读 `meta.streams / eventIds`；出口芯片文字自适应字号 13→10（`FitChipFont`，「独立安全实验室 independent_lab」10pt 放进 168px 芯片）；对比表第 4 行指标名 = `DisabledMetricLabel`。
- 包内 3 条 `streams[].note` 缩短为编辑器原字面量（`e03 首发 + 媒体重复轮 + 多来源轮里的 e03` / `独立实验室复核` / `交替多来源整条流`）：动态 StreamN 与旧版逐字一致且两行内不溢出。

### 验证（2026-12-30）

- P0 快照 parity：`scenario_runner.run` vs 旧 `run_smartwatch_p1.run` 12 组配置（含点火 / 选项 / 干预）快照规范化逐位相同。
- P1 导出：8 臂重导出（`--fresh` 重跑引擎）对照 HEAD 冻结 JSON：`events / messages / shots` 与 `meta` 旧键逐项全等，唯一新增为 6 个 pack 键；`git checkout` 恢复冻结库后 sha1 8/8 不变。`seed_b6` 例外：`rounds[].agents[].memory` 旧冻结捕获全 0（旧 demo 捕获文件已不存在），新导出为真实计数（0→117、1492 个非零），`meta.source` 如实指向 `runs/social_eval/scenario_seed_b6_seed0_rounds.json`；数值（final / T50 / 镜头 / 消息）全等。
- P1/P2 CLI：`sandbox_runner --help` 与 14 条 CLI 对照（`--print-config` / 重跑 / 撤回 / 非法配置）逐字一致；`realize_scenario_voice --preview 6` 逐字一致（system_sha256 aad6d123dc22468d）；冻结层作缓存 409/409。
- P3 Unity：`LogDrivenBuild.BuildPlayer` 通过（`Assembly-CSharp.dll` 2026-12-30 11:22，0 编译错误）；`--capture` 43 帧生成并目检（9 页签，回放 / 观测数值与之前一致），已删；`--editor-smoke` 全流程通过（`run_state=done wall=30.2`、`final=0.771860 t50=4`、`diff_count=6`、`draft_roundtrip=True`、`err_banner=沙盒失败：编辑 → custom_seq_k8_s7 · iv01.text 不能为空`、9 页签）：ed_01 `NoSel` 动态出口名「科技日报 / 公司公告 / 独立安全实验室」；ed_02 出口芯片「独立安全实验室 independent_lab」10pt 自适应不溢出、info `company_blog · cred .35 · reach .90`、OutNote 动态两行完整；ed_04 撤回面板（库 JSON 无 `meta.streams` → 走默认回退）StreamN 两行与原字面量逐字一致；ed_07 对比 B（终局 0.628→0.772 Δ+0.144、T50 8→4、关闭上传 28→30）、ed_09 错误横幅如常。smoke 新写的 `runs/sandbox/scenario_custom_seq_k8_s7.json` 含 `packId / labels / outlets / streams（note 已缩短）/ knobs（min/max/defaultValue 全字符串）/ eventIds`。产物已清、tracked 沙盒场景已恢复。
- 示例包 + 新包直跑（2026-12-30 下午）：`sandbox_runner --base example_rumor --set rounds=12 --set news_repeat=6 --set second_source_rounds=6 --set seed=1` → `validate` 0 错误（26 人 / 12 轮 / 41 消息 / 10 镜头 / final .259 / T50 —，约 21 s）；`realize_scenario_voice --preview 2` 走 `meta.packId=example_rumor` 的 voice（28 条目标消息）；播放器（`--voice-smoke` 夹具换成该场景）回放 / 观测渲染出示例包组名（普通用户 / 科技媒体 / 厂商公关 / 评测博主 / 行业分析师）—— 顺手修了切场景后**顶部五格群体条不刷新组名**的 bug（`LogDrivenDemo.cs` 新增 `stripLabels`，`ActivateScenario` 里随 `ApplyMetaLabels` 重写文字），`Assembly-CSharp.dll` 2026-12-30 14:02 重建，`--capture` 43 帧 + `--editor-smoke`（final .771860 T50 4）回归通过，产物已清。

### 新增剧本（P4 起）

**完整逐步指南（字段表 + 最小示例 + 常见坑）见 [SCENARIO_PACK_GUIDE.md](SCENARIO_PACK_GUIDE.md) §4「新建一个剧本包」**；随仓库附带的最小示例包是 `scenarios/packs/example_rumor.json` + `scenarios/example_rumor.json`（充电宝自燃传闻，5 组 / 1 个重复流 + 1 个交替流（含 1 个出口发布）/ 4 个 knob / 完整 voice，未注册进 `SCENARIOS`）。要点：

1. 复制 `scenarios/packs/smartwatch_privacy.json` 为 `scenarios/packs/<new_id>.json`：改 `pack_id / title / groups / outlets / behavior / copy / streams / knobs / ignition / event_overrides / director / voice / labels` 与 `script_file`（新的事实脚本 JSON：`claim_id / claim_text / truth / events[]`，事件的 `conditions` 必须含 `"none"`）。
2. 不必改 `export_scenarios.py` 也能先跑：`sandbox_runner.py --base <pack_id>` 对未注册进 `SCENARIOS` 的包自动取「空臂默认配置」（`BASE` + 各 knob 默认值 + 各组 `count × scale`），`--set / --intervention / --config / --print-config` 全可用；导出的场景 JSON 带该包的 `meta.packId / labels / outlets / streams / knobs / eventIds`，播放器按 F2 即可看到页签（`F5 重跑` 读 `meta.config.base = <pack_id>` 同样成立）。示例：`PYTHONPATH=src python scripts/sandbox_runner.py --base example_rumor --set news_repeat=6 --set second_source_rounds=6`。
3. 要成为「库场景」（进 8 个内置页签、`--capture` 截图）才需要在 `scripts/export_scenarios.py` 的 `SCENARIOS` 加条目（带 `"pack": "<new_id>"`、`config` 与多 seed `stats` 文件）。
4. `realize_scenario_voice.py` 按场景 `meta.packId` 取包（包必须在 `scenarios/packs/<packId>.json`；`voice.group_profiles` 要覆盖每个组），`--preview` 可先看 prompt。
5. 已知限制（本包同构范围内可用）：Unity 播放器的五格群体条 / 名册 / 曲线 / 编辑器的 4 个参数行与五组 A–E 仍按组 id `A–E` 渲染并绑定 smartwatch 的 4 个 knob C# 字段——所以新包请用 `A–E` 五组、组名 / 角色名 / 行为名 / 出口 / 数据流 / 参数标签由 `labels / outlets / streams / knobs` 提供（不同组数 / 新 knob 的界面扩展仍未做，见 SCENARIO_PACK_GUIDE.md §5a；新包本身可用第 4 模式「剧本」编辑与试跑，见 §8）；场景事件芯片网格按 12 个以内布局。`sandbox_runner --base <pack_id>` 的合成 base 与组名刷新（`ActivateScenario` 同步 `stripLabels`）于 2026-12-30 加入。

---

## 8. 剧本模式 GUI（2026-12-30 完成）

对外说明见 [SCENARIO_PACK_GUIDE.md](SCENARIO_PACK_GUIDE.md) §5（根 README「六种模式」有摘要）；这里记实现与验证。观测台顶部新增第 4 个模式按钮「剧本」（`SetMode(3)`，Tab 四模式循环，F5 在剧本模式下 =「试跑此剧本包」），全部在 `unity_viewer/Assets/Scripts/LogDrivenPack.cs`（新增，~1,650 行，`LogDrivenDemo` 的第三个 partial 类），布局复用 `LogDrivenEdit.cs` 的运行时控件（`EInput` 新增 `charLimit` 参数；`ChipEx / ECard / MakeChip / EHitAdd / HandleEditorClick / CommitFocusedField / TypingInField`）。

### 数据层

- `PNode`：有序 JSON 树（obj 保 key 顺序、num 区分 int / float、`ToJson(pretty)` 2 空格缩进、标量数组单行；解析值复用 `LogDrivenEdit.MiniJson` 的 `ParseValue`），写回时**未编辑字段原样保留**（`voice / streams / ignition / behavior / event_overrides / groups 的 trust、initial_affect、color、privacy_concern…`）。
- 打开包：扫 `scenarios/packs/*.json`（芯片选择；默认 `example_rumor` → `smartwatch_privacy` → 首个）→ 解析包 + `script_file` 相对的脚本（`PkResolveRel` 规范化 `..`）；两份树的 `ToJson(true)` 存基线 → 改动即时显示「未保存改动」。内置只读：`IsBuiltinPack = {smartwatch_privacy, example_rumor}`。
- 另存为：`PWriteBoth(id, quiet, isSaveAs)` 改 `pack_id`、`script_file: "../<id>.json"`、脚本 `scenario`、`SyncPackLabels()`（`labels.groups[gid] = label`、`labels.roles[role] = label`），两文件 UTF-8 无 BOM + `
` 写出，然后 `PackCheck`：子进程 `python -u scripts/sandbox_runner.py --base <id> --print-config`（30 s 超时；exit 0 → `MiniJson.Parse` 求组人数和与 rounds → `体检通过 · N 人 · R 轮`；exit≠0 → 去掉 `config error: ` 前缀的最后非空行）。目标文件已存在 / 当前是内置包 / id 非法（`[A-Za-z0-9_-]+`）均在写盘前拒绝；体检失败仍写盘并红横幅。
- 事件编辑：出口发布 ↔ 个体消息切换 `PSetEventVia` 自动补默认字段（`outlet_id` / `sender` / `visibility` / `channel` / `kind` / `recipients`）；`PSetSdqc` 写 / 删 `sdqc`；`+ 事件` 添 `e<max+1>_new`（沿用末事件 round、order+1、首个 agent、public、comment、stance / cred 0.5、text 空、conditions `["none"]`）；`删除此事件` 从数组移除并重置选中。事件卡列表按文件顺序只画前 5 条，超出提示用 JSON。
- 试跑：`PStartRun` 逐项校验 seed（0–999999）/ rounds（1–60）/ 每个非空 knob（int / float + 边界，`"rounds"` 边界取当前输入），失败红横幅不启进程；有未保存改动时先静默 `PWriteBoth(packId)`；拼 `--base <id> --set seed=N --set rounds=R --set <k>=<v>…` 交 `StartSandboxProcessCore`（与 F5 / 编辑共用进度文件 `runs/sandbox/jobs/player_job.json` 与横幅）；完成后 `FinishSandboxSuccess` 扫描沙盒并入页签，剧本模式下提示「→ 已入页签（点「回放」或「观测」查看）」，`curScn` 切到新场景。
- 模式接入（`LogDrivenDemo.cs`）：`obsMode / editMode / packMode` 三布尔 + `CurrentViewMode()`（3 = 剧本）；`HandleInput` Tab `% 4`、F5 分支、`HandleClick` 先判 `packBtnRt` 再 `HandleEditorClick`；`SetMode` 离开剧本时 `CommitFocusedField()`；`UpdateModeVisibility` 切 `packRoot`；`PumpPack()`（0.08 s 去抖 + `TypingInField()` 保护）重建三栏；`RefreshPackStatus` 写徽章「剧本 · <id> · 内置只读 / 未保存改动」并在剧本模式下接管顶部两行说明（替换主场景 desc / stats，横幅可见时被横幅盖住）。
- 顺带修复：页签 ≥ 10 个时超长标签按宽度截断加「…」（`BuildTabs`），不再溢出到顶部模式按钮下方；左栏出口表 `kind` 列加宽（`independent` 不再被截断）；表头「组人数 N · 试跑 2N 人」写明人数 ×2（`export_scenarios.BASE["scale"]`）。

### 验证（2026-12-30，`--pack-smoke` 夹具）

- 构建：`LogDrivenBuild.BuildPlayer` → `Build Finished, Result: Success`，`Assembly-CSharp.dll` 2026-12-30 14:38（191,488 字节，0 编译错误）。
- `--pack-smoke`（自动清理产物）全流程：打开 `example_rumor`（内置只读，3 事件 4 knob）；直接试跑被拒 `内置包只读：请先在右栏「另存为新包」起一个新 id（如 example_rumor_v2），再试跑`；编辑标题 → 「充电宝自燃传闻（冒烟版）」、D 组人数 3→8、A 组初值 0.15→0.30、e02 stance 0.75→0.80 / cred 0.50→0.55、`+ 事件` 得 `e04_new` 并改为 R5 · A-2 · public · Support · stance 0.6；另存 `smoke_pack`（体检 1.6 s）→ 绿横幅 `已另存为 smoke_pack · 体检通过 · 36 人 · 30 轮`（13 + 5 = 18 组人数 ×2 = 36 运行人数），状态「自建包 · 可保存 · 与磁盘一致」，两份文件写出、`labels` 同步、未保存改动清零；试跑 seed 0 · 12 轮 · `news_repeat=6` · `second_source_rounds=6` → `run_state=done wall=15.2`、`custom_smoke_pack_s0` final 0.343616 · T50 —、横幅 `沙盒完成：custom_smoke_pack_s0 · final 0.344 · T50 — → 已入页签（点「回放」或「观测」查看）`；观测台（第 10 个页签）R1/12、36 人（A8 / B4 / C4 / D16 / E4）、示例包组名；knob `news_repeat=99` → 红横幅 `参数「e02 重复轮数」需在 1–12 之间（当前 99）`（不启进程）；另存 id 填 `example_rumor` → 红横幅 `已存在同名文件 …`（不覆盖内置包）；`smoke_pack` 两文件与 `runs/sandbox/scenario_custom_smoke_pack_s0.json` 自清理（`cleanup: packGone=True scriptGone=True sandboxGone=True`）。
- 截图目检 9 张（`pk_01_initial` 三栏完整 + 剧本模式顶部说明；`pk_02_readonly` 只读红横幅；`pk_03_edited` 编辑生效 + 未保存徽章；`pk_04_saved` 绿横幅 + 新包芯片；`pk_05_progress` 跑动横幅 R3/12；`pk_06_done` 完成后 10 页签 + 第 10 个页签省略号截断；`pk_07_observer` 观测新场景；`pk_08_error` knob 越界；`pk_09_conflict` 另存冲突），已删。
- 回归：`--capture` 43 帧（头部 5 按钮、9 页签、回放 / 观测数值不变）；`--editor-smoke` 全流程通过（`wall=33.9`、`final=0.771860 t50=4`、`diff_count=6`、`draft_roundtrip=True`、err 横幅如常、9 页签），tracked `runs/sandbox/scenario_custom_seq_k8_s7.json` 已 `git checkout` 恢复。

---

## 9. 场景模式（第 5 模式「场景」，2026-12-30 晚完成）

用户需求：把不同人物根据身份和行为放进对应场景（公司会议室、办公室、街道、住宅），逐轮演出人物在各场景的行为；素材不只背景，还要有与背景对应的交互道具（桌椅、电视屏等）。对外说明见根 README「六种模式」；这里记实现与验证。新增 `unity_viewer/Assets/Scripts/LogDrivenStage.cs`（~1,440 行，`LogDrivenDemo` 的第 4 个 partial 类），全部 UI 运行时生成，不改场景 JSON。顶部第 5 个模式按钮「场景」（1712.8，宽 49），`Tab` 循环 回放 → 观测 → 编辑 → 剧本 → 场景；`F5`（重跑）、`F2`（刷新页签）、`1–9`（切场景）在场景模式下照常可用。**全部数据来自场景 JSON**（`messages / rounds / meta.labels / meta.outlets / meta.packId / meta.title`），C# 无硬编码数值或角色 — 换包后组名、出口名、行为名、会议室标牌自动跟随。

### 布局（TL 坐标 1920×1080）

- 场馆画框 (105,204,1170×658)：`StK = 1170/1920`，场馆内部按 1920×1080 参考像素乘 `StK`。四场馆 `StMeet=0 公司会议室 / StOffice=1 办公室 / StStreet=2 街道 / StHome=3 住宅`，背景 `stage2_meeting_bg / stage2_workplace_bg / stage2_street_bg / stage2_home_bg`。
- 右栏 (1295,204,520×732)：标题「第 r / n 轮 · 本轮动态」+ `跟随焦点：开/关` 芯片；2×2 场馆卡（场馆名、`本轮 K 条`、`A 普通用户 8 · D 重度用户 28 …` 人群构成行、住宅卡加 `已关闭上传 k / 28 · 本轮 +n`）；行为行 `已关闭上传 21 / 28 · 本轮新增 D-1、D-3、D-8、D-14、D-26（+6）`（无行为切换时「本场景没有可切换行为的角色」）；`本轮消息 N 条` + `按重要度排序 · 点行切换场馆`；6 行消息（组色条 / `科技日报 · 媒体 · 媒体` `R1 · 送达 42` / 台词 / `影响 +0.130 · 最大Δ +0.130 → D-25（0.00→0.13）`），超出 `另有 K 条未列出`，空轮显示「本轮没有消息」。
- 徽章：`场景 · Rk/n · <场馆> · K 条 [· 播放中]`（无数据时 `场景 · 放置角色`）；提示行：`1–9 场景 · Tab 切换 回放/观测/编辑/剧本/场景 · ←/→ 轮次或镜头或步进 · W/S 换人或换场馆 · 空格 自动 · R 重置 · F5 重跑 / 试跑 · F2 刷新页签 · 点击页签 / 名册 / 时间轴 / 动态行`。

### 角色与场馆（`StageEnsurePrep`）

- **场馆映射**：个人消息按发送者角色定场馆 `company→会议室；engineer / analyst / scientist / expert→办公室；journalist / media / reviewer / blogger→街道；heavy_user / consumer / user→住宅`；角色不在表里按组回退 `A→办公室 B→街道 C→会议室 D→住宅 E→办公室`（默认办公室）。出口消息（`kind=media` 或 `sender_role=media`）按出口 `kind` 定场馆 `company→会议室 / independent→办公室 / 其余→街道`。出口 id↔中文名读 `meta.outlets`，旧库 JSON 缺省回退 `tech_daily 科技日报 / company_blog 公司公告 / independent_lab 独立安全实验室`。
- **槽位** `StSlots`：会议室 5 槽 = 站立主讲（桌后，scale 1.45）+ 桌后 2 坐席（`sit_0 / sit_2`，背向 `dir=2`，`prop_chair`）+ 桌前 2 坐席（`sit_1 / sit_4`，正面 `dir=0`，椅子画在身上）；摆 `prop_ring_table`（900×244）。办公室 8 站立、街道 4 站立、住宅 4 站立（`agent_<组>_front`，128×128，Scale 1.35–1.6）。
- **选人** `StagePickActors`：本轮本场馆气泡发言人优先 → 本轮新变成 `offKey` 的住户 → 其余按当轮信念从高到低（同值按 id 号码）。
- **行为键**：扫描全部轮次出现过的 `behavior`（≠`stay`）→ 不足 2 个时按 `meta.labels.behaviors` 声明的 id 顺序补齐 → 仍不足用 `BehaviorLabels`。`onKey` = R1 人数最多、`offKey` = 其余中最少；`offTotal` = R1 行为 ∈ {onKey, offKey} 的个体数（默认包 28 = D 组重度用户；`example_rumor` 等自定义包为 8）。`newlyOff[r]` = 第 r 轮为 `offKey` 且上一轮不是的个体，`offCount[r]` = 第 r 轮 `offKey` 总数。
- **消息重要度** `StagePriority`：`action 6 > media 5 > question / debunk / prebunk / announcement / takedown 4 > comment(private) 3 / rumor(private) 3 > comment(post) 2 / 其它 2 > rumor(network) 1`；同分按 `influence` 降序、再按日志顺序。每轮排第一的场馆即**焦点场馆** `focus[r]`；每轮每场馆：第一条 `kind=media` 的消息上墙屏（`board`），第一条非媒体消息给气泡（`bubble`）。

### 每轮演出（`StageRefresh` / `StageBuildActors` / `StageRefreshHome`）

- **三面墙屏** `StMakeScreen`（社区公告板样式：米色底 + 深色描边 + 彩色抬头条）：会议室 (40,30,560×200) 蓝条 `公司公告 · 公告栏`（空时「本轮没有新的对外公告」）；办公室 (410,6,630×170) 青条 `独立安全实验室 · 复核公告`（空时「本轮没有新的独立复核」）；街道 (336,26,360×252) 蓝条 `科技日报 · 快讯`（空时「本轮没有新的媒体报道」）。抬头 = `meta.outlets` 该出口 label + 后缀；正文 = 消息台词；副行两行 `R1 · media_0002 · 送达 42 人` / `最大Δ +0.130 → D-25 (0.00→0.13)`（`recipients>1` 才显示第二行）。
- **会议室标牌**：默认包保留背景画好的墙牌；`meta.packId` 非 `smartwatch_privacy` 时在 (1340,96 ×`StK`, 365×106 ×`StK`) 盖一块金边深色牌 `内部沟通会 · 内部资料` + `meta.title`（FitText 206px），避免自定义剧本出现智能手表字面量。
- **住宅电视屏**：`prop_thin_monitor`（780×456）内嵌 654×263 面板 `家庭终端 · 设备状态 · Rr/n`；两列大数字 `<offCount> <offKey 标签>`（绿） / `<offTotal−offCount> <onKey 标签>`（蓝）、372px 进度条（缓动 0.55 s）、`本轮新增：D-1、D-3、D-8、D-14、D-26、D-27（+6）` 或 `本轮无新增`。两组标签读 `meta.labels.behaviors`（默认包「已关闭上传 / 仍开启上传」，`example_rumor`「已停用 / 仍在使用」）。
- **行为 chip**：场馆里行为 = `offKey` 的个体头顶上方挂绿 chip `已关闭上传`（本轮新变者加 `· 本轮` + 金描边；其余深绿描边）。
- **台词气泡**：本场馆本轮第一条非媒体消息 → `MakeSpeech`（标签 `行动/媒体/追问/私聊/辟谣/公告/撤下/公开` + 发送者 + 角色 + 态度 `支持/否认/求证/评论` + 正文），浮在发言人头顶右上方、底边让开行为 chip（`hy = sy + box*0.2656 + 30 + bh/2`，水平越界翻到左侧并夹在画框内）；发言人轻微上下浮动 1.2 px；正文从 0.30 s 起逐字打字（0.035 s/字）；出口消息（无发言人）气泡置顶居中。
- **场馆字幕 chip**（画框左下）：`公司会议室 · 本轮 K 条 · 屏幕：公司公告` / `· 屏幕空`；住宅 `住宅 · 本轮 K 条 · 已关闭上传 k/28`。
- **顶部群体条与底部 30 刻度轨道**共用 `RefreshStrip(r)` / `RefreshRail(r)`，与观测台一致；场景模式的底部轨道点击可跳轮（等价观测台行为）。

### 交互

- 键盘：`←/→` 换轮（停止自动播放）；`W/S`（或 `↑/↓`）换场馆（关闭跟随焦点）；`空格` 自动逐轮（`StStepSeconds = 3.8 s`/轮，到末轮停）；`R` 重置（回 R1、跟随焦点开、停播）；`F5` 重跑 / `F2` 刷新页签 / `1–9` 切场景 / `Tab` 切模式。
- 鼠标：点右栏场馆卡 → 固定该场馆（关闭跟随）；点消息行 → 切到该行所属场馆；点 `跟随焦点` 芯片 → 开/关（开着时每轮自动跳到 `focus[r]`）；点底部轨道 → 跳到该轮。
- 切场景 / 进模式：`StageOnScenarioActivated`（回 R1、`stageFollow=true`、默认场馆街道、停播、清 prep 缓存）与 `OnEnterStageMode`（`stageDirty=true`）；`PumpStage` 在 `--capture` 之外驱动动画（`stageAnimT`）和自动播放。

### 素材（`Resources/Demo/`，许可见 [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md) §4）

运行时按名加载 18 张：4 背景 `stage2_meeting_bg / stage2_workplace_bg / stage2_street_bg / stage2_home_bg`；站位 5 `agent_A_front … agent_E_front`（LPC，OGA-BY / CC-BY-SA）；坐姿 6 `sit_0 … sit_5`（LPC Be Seated!，64×256 四行四向，第 `3 − dir` 行取 64×64，CC-BY-SA 3.0）；道具 `prop_ring_table`（自制圆形会议桌 6 色）、`prop_chair`（自制椅子 8 色）、`prop_thin_monitor`（本项目 PIL 脚本自绘的住宅电视：深色边框 + 浅蓝屏 + 木柜，与运行时面板对齐，2026-12-31 替换）。街道背景 = Kenney Tiny City（CC0），办公室背景 = LPC Revised: The Office + Kenney 盆栽树（OGA-BY 3.0），会议室 / 住宅背景 = 本项目 PIL 重绘。**未用 CraftPix**。开发中生成但未被引用的候选素材（walk 帧、咖啡机、键盘、电视柜等 24 张 png + .meta）已删除，只保留上述 18 张。

### 验证（2026-12-30，`--stage-smoke` 夹具 + 回归）

- 构建：`LogDrivenBuild.BuildPlayer` 通过（`Assembly-CSharp.dll` 2026-12-30 17:31，225,792 字节，0 编译错误；素材清理后再次构建 `Build Finished, Result: Success`、0 error CS）。
- `--stage-smoke`（约 3 s，写 `Build/capture_stage/` 后目检删）：默认 9 页签下 8 帧 + 有自定义包沙盒场景时 10 帧 + `st_summary.txt`。`seed_b6`：R1 焦点 = 街道（`A-1` 私下透露 `e02_engineer_leak` → 气泡「工程师说你们确实上传数据？…」）；R1 办公室 8 人站、屏空；R2 住宅电视屏 `7 已关闭上传 / 21 仍开启上传`、`本轮新增 D-1、D-3、D-8、D-14、D-26、D-27（+6）`、4 个住户头顶 `已关闭上传 · 本轮` chip、气泡「我先关闭健康数据上传。」让开 chip；R2 会议室 4 人坐（1 把空椅）+ 公告板 + 天际线牌；R3 办公室 E-1 求证气泡；`seq_k8` R6 街道快讯两行副行 `R6 · media_00xx · 送达 … / 最大Δ +… → …`、办公室复核板位于两窗之间。自定义包（夹具 `example_rumor_s1`，12 轮 29 人）：`offKey=stopped onKey=using offTotal=8`（行为键修复前误取默认包 `disabled`，已改：数据不足 2 键时优先读 `meta.labels.behaviors`），住宅屏 `已停用 0 / 仍在使用 8`；R1 街道快讯「网传某品牌充电宝充电时自燃，厂商暂未回应。」、R2 办公室复核「第三方检测：抽检样品未发现自燃，网帖说法存疑。」；顶部五格与名册显示示例包组名（A 普通用户 … E 行业分析师），会议室显示 `沙盒派生` 标牌。`st_summary.txt`：`rounds=30 agents=50 offKey=disabled onKey=feature_on offTotal=28`；四场馆人群（按角色）会议室 = C-1..C-4（公关），办公室 = A（工程师）+ E（分析师）共 12 人，街道 = B-1..B-6（记者），住宅 = D-1..D-28（重度用户）。
- 回归：`--capture` 43 帧（页签显示新短名、6 按钮、回放 / 观测内容数值不变）；`--editor-smoke` 通过（`wall=39.1`、`final=0.771860 t50=4`、`diff_count=6`、`draft_roundtrip=True`、错误横幅如常；页签 `99 custom_seq_k8_s7 short=8轮·约半数扩散·s7 [sandbox]`）；`--voice-smoke` `pickup_ok=True`（横幅 `已刷新沙盒页签 · 2 个 · 当前 voice_smoke · 台词 = LLM 台词层（26 条）+ 场景原文（3 条）`）；`--pack-smoke` 通过（`wall=21.9`、`final=0.343616`、11 页签、knob 越界拒、另存冲突拒、自清理全 True）。各夹具产物、`capture_*`、`runs/sandbox/jobs/` 已清，tracked 沙盒场景已恢复。

### 本轮改动清单

- 新增：`unity_viewer/Assets/Scripts/LogDrivenStage.cs`（+`.meta`）；`unity_viewer/Assets/Resources/Demo/` 18 张素材（`stage2_*_bg.png` ×4、`agent_A..E_front.png` ×5、`sit_0..5.png` ×6、`prop_ring_table.png`、`prop_chair.png`、`prop_thin_monitor.png`）及 `.meta`。
- 修改：`unity_viewer/Assets/Scripts/LogDrivenDemo.cs`（第 5 按钮 `MakeModeButton("ModeStage", "场景", 1712.8…)`、6 按钮 `bw=49`、页签 `x0=441 / xEnd=1496`、`Tab % 5`、`CurrentViewMode 4`、`stageMode` 输入 / 点击 / `PumpStage`、`--stage-smoke`、`ReloadSandboxFromDisk` 保持场景模式（`StageOnScenarioActivated`）、徽章 `RefreshStageBadge`）；`LogDrivenEdit.cs`（`EInput` 加 `charLimit`，供剧本模式用）；8 个库场景 JSON（仅 `meta.shortName / title / desc`）；`scripts/export_scenarios.py`（`SCENARIOS` 新 short / title / desc）。
- 文档：`README.md`（§3 场景 bullet、新页签名表、按键、§7 结构树、§9 许可）、`unity_viewer/README.md`（五模式、`--stage-smoke`、素材）、`docs/SCENARIO_CONSOLE.md`（§1 / §2 页签短名列 / §4 六按钮 / §7 注 / 本节）、`THIRD_PARTY_NOTICES.md`（§4 场景素材 + §2 加 `agent_*_front`）。
- 未改：`scripts/export_log_driven.py`、`Assets/StreamingAssets/log_driven.json`、`runs/social_eval/llm_voice_text.json`、`scripts/llm_voice.py`、`scripts/sandbox_runner.py`、`scripts/scenario_runner.py`、`src/cogmem/social/*`、`scenarios/packs/*`、`scenarios/*.json`（剧本包）、8 个库 JSON 除 3 个 `meta` 名称键外的所有字节、原工作区导演剪辑工程（`StoryboardDemo.cs` / `StoryboardBuild.cs` / `StoryboardDemo.unity` / `Build/SmartwatchStoryboard.*` / `docs/*.pptx` / `demo_data.json`）。

---

## 10. 导演模式（第 6 模式「导演」）与界面去代码化（2026-12-30 晚）

用户需求（原文）：「现在还是有代码在里面，把每个环节都改好，添加一个能让用户看到和我监修的那一版展示 demo 一样的导演系统，展示这个事是怎么具体演变的。你可以预先设置几个固定可选的桥段，以及可选的用户行为」。对应两项改动：**10.1 导演模式**（新的第 6 模式）+ **10.2 界面去代码化**（所有模式里残留的内部代号改成中文可读文案）。另：用户当时运行的是原工作区 `unity_viewer/Build/SmartwatchLogDriven.exe`（旧产物），本次重建后已把 `Build/SmartwatchLogDriven.*` 与 8 个场景 JSON 同步过去；正确启动路径是 `smartwatch-society/unity_viewer/Build/SmartwatchLogDriven.exe`（或同步后的原工作区同名文件）。

> §9 里的示例文案（`R1 · media_0002 · 送达 …`、`D-1、D-3…（+6）`、徽章 `场景 · Rk/n`）是去代码化之前的写法；当前界面写 `第 r 轮 · 送达 …`、`重度用户1号…（+6）`、`场景 · 第 r/n 轮 · 场馆 · K 条`。§9 的结构、规则与素材说明不变。

### 10.1 导演模式（`unity_viewer/Assets/Scripts/LogDrivenDirector.cs`，~1,195 行，`LogDrivenDemo` 的第 5 个 partial 类）

- **入口**：顶部第 6 个模式按钮「导演」（`MakeModeButton("ModeDirector", "导演", 1723.5f)`，`SetMode(5)`，`CurrentViewMode 5`）；顶栏 7 个按钮：回放 1497 / 观测 1542.3 / 编辑 1587.6 / 剧本 1632.9 / 场景 1678.2 / 导演 1723.5 / 重跑 1768.8（各 45.3×52）；页签区 x 到 1490；`Tab` 循环 `% 6`（Shift+Tab 反向）。提示行：`1–9 场景 · Tab 切换 回放/观测/编辑/剧本/场景/导演 · ←/→ 轮次或镜头或幕 · W/S 换人/场馆/选项 · 空格 自动 · R 重置 · F5 重跑 / 试跑 · F2 刷新页签 · 点击页签 / 名册 / 时间轴 / 动态行`。导演模式下 `F5` = 当前场景 seed+1 重跑、`F2` 刷新页签、`1–9` 换场景（全部重建八幕）。
- **视觉**：沿用监修的 Storyboard 展示 demo —— 金色阶段牌（`01 引子` + 副行 `标题 · 第 r 轮 · 场馆`）、四场馆背景（`stage2_*_bg`，与场景模式同一套）、LPC 站位角色（`agent_A..E_front`）、带黄菱形的打字机气泡（`MakeSpeech`）、出口卡 / 五群体报告卡、顶部五群体条（`RefreshStrip`）、底部时间轴（`RefreshRail`，点刻度跳轮）、左下字幕 chip `第 r / R 轮 · 场馆`（空位时 `本场景没有这一环节`）。舞台 (105,204,1240×728) + 右栏导演台 (StPanelX,204,520×732)；舞台内 `StClear(drActors / drOverlay)` 每幕重建。
- **八幕固定桥段**（`DirectorEnsurePrep` → `DrBeat{num, act, kind, title, present, msgs, pick, roundIdx, venue}`；`DrFilter(all, pred, byRound)`：`byRound=true` 按轮次早→晚（同轮按影响），`false` 按影响大→小（同值按轮次）；`DrSetMsgs` 最多留 12 条候选）：

| 幕 | 选材 | 标题（随数据变） |
|---|---|---|
| 01 引子 | 第一条出口消息（`IsOutletMsg`，出口类别读 `meta.outlets`：媒体报道 / 公司公告 / 独立复核）；没有出口退到第一条消息 | `<媒体出口 label>首发报道` / `公司发布公告` / `独立复核公布`（退路：`第一条消息` / `首条私下转述` / `首条私下追问`） |
| 02 发酵 | 私下转述里传播最广的一条：`rumor` + `private`；没有就 `rumor` → `question` → 任意非 action | `私下转述扩散` / `私下转发扩散` / `私下追问` / `个体发声` |
| 03 用户选择 | 固定三选项（见下） | `关掉，还是继续用？` |
| 04 应对 · 追问 | 最早的 `question`（或 sdqc=Query） | 记者 / B 组 → `记者追问`，否则 `公开求证` |
| 05 应对 · 回应 | 最早的公司出口消息（`company`）；没有则公司角色辟谣 / 公告 / 表态 / 内部议论 | `公司声明` / `公司公告` / `公司回应` / `公司公开表态` / `公司内部议论` |
| 06 应对 · 核查 | 最早的独立出口消息（`independent`）；没有则 analyst / scientist / expert 的公开发言 | `<独立出口 label>复核` / `分析师追问` / `分析师释疑` / `分析师私下议论` / `分析师表态` |
| 07 扩散 | `t50 > 0` 取第 t50 轮（首次跨 0.6），否则峰值轮；五群体报告卡 | `全体跨过 0.6 门槛` / `峰值在第 k 轮` |
| 08 余波 | 末轮；五群体报告卡 | `终局 · 第 R 轮` |

- **可选用户行为（第 3 幕）**：`p.options` 固定顺序生成 —— `off` = `BehaviorLabel(offKey)`（默认包「已关闭上传」：该轮 `kind=action` 的个体消息，或该轮行为 = offKey 的人的消息）；`on` = `BehaviorLabel(onKey)`（「仍开启上传」：该轮行为 = onKey 且非 action 的消息）；`relay` = 「转告他人」（`rumor` 私聊，没有就任意 `rumor`）。没有双行为的包（`DrTwoBehavior` 假）只生成 `relay`。舞台上的行为计数 chip：`已关闭上传 k / 28 人 · 本轮 +n`（或 `本场景没有可切换行为的角色`）；右栏选项芯片横排三个，`W/S` / `↑/↓` 循环切换（`DirectorCycleOption`，切选项时候选行回到第 0 条），画面上的人物、气泡与候选行跟着换。**选项的数字全来自数据**（如 `seed_b6`：`off:已关闭上传(1)` / `on:仍开启上传(2)` / `relay:转告他人(282)` 为各选项下的候选消息条数）。
- **出口卡**（`outlet` 幕：01 / 05 / 06 的出口消息）：按出口 kind 放 `agent_C / agent_E / agent_B` 站位图；卡片抬头 `<出口名> · 快讯|公告栏|复核公告 · 第 r 轮`（色条 = 出口色），正文 = 台词，副行 = 送达人数与最大变化落在谁身上。
- **气泡**（`speech / choice` 幕）：场馆按 `StageVenueOfMessage`（与场景模式同一套映射）；发言人站位图 + `MakeSpeech`（标签 + `StSenderName` + `RoleUnlessInName(名字, 角色)` + 态度 `支持/否认/求证/评论` + 台词），黄菱形在气泡口，`DirectorDrive` 负责打字机、弹出缓动与 1.5px 浮动（`--director-smoke` 下 `drAnimT=4` 直接到位）。
- **五群体报告卡**（`spread / aftermath`）：标题 `五个群体 · 此刻的信念` / `余波 · 终局`，副行 `第 r 轮 / 共 R 轮`；五组均值条 + `0.63 · 63%` + 观点档位（`多数已认定属实 / 倾向相信传闻 / 观望 · 两说并存 / 半信半疑 / 基本不采信`），颜色 红 ≥0.6 / 蓝 <0.4 / 米色观望；脚注 全体平均 + 跨线情况 + `红色 = 已过线（≥ 0.6） · 蓝色 = 仍不信（< 0.4） · 米色 = 观望`（余波：`已关闭上传 k / 28 人 · 第 t50 轮跨过 0.6 门槛` + `故事到这里结束 · 想看其他桥段，点右边导演台`）。
- **空位卡**：某幕找不到对应消息时 `present=false` → `这个环节在本场景里没有发生` / `数据里找不到对应的消息或出口。点右边其他幕继续看，或用上方页签换个场景。`；导演台该幕芯片副行写 `本场景无此环节`。不编造任何内容。八幕在同一条场景里不严格按轮次先后排列（如 04 追问可能早于 03 的用户选择），每幕副行与右栏说明都写清轮次。
- **右栏导演台**：标题 `导演台 · 第 i / 8 幕` + `自动播放：开/关` 芯片（`DrBeatSeconds = 6.5` s/幕，末幕停）；2 列 8 个幕芯片（`01 引子` + 副行标题）；说明 `DirectorDesc`（出口幕：`「科技日报」第 1 轮发出报道，送达 42 人；最大变化 +0.130 落在 科技记者1号（信念 0.00 → 0.13）。点下方候选行可换一条。`；气泡幕：`第 2 轮 · 街道：科技记者1号（科技记者）支持：「…」。点下方候选行可换一位代表。`；扩散幕：`第 9 轮全体平均信念 0.61，第 9 轮首次跨过 0.6 门槛（超过一半的人开始相信）。左边是五个群体此刻各自的均值。`；余波幕终局概述）；第 3 幕 `用户可以选择 · 按 W/S 换一种反应` + 选项芯片；候选行最多 3 行（组色条 + 第 r 轮 · 发送者 · 类型 / 台词 / 补充行），点行换代表（`DirectorPickRow`）；底部提示 `空格 自动 · ←/→ 换幕 · W/S 换选项 · R 回第一幕 · 点芯片或行跳转`。
- **交互**：`空格` 自动逐幕 / 暂停；`←/→` 上一幕 / 下一幕（停播）；`W/S` 或 `↑/↓` 换选项；`R`（`DirectorReset`）回第 1 幕；点击幕芯片 → `DirectorSetBeat(i)`、点击选项芯片 → `DirectorSelectOption(i)`、点击候选行 → `DirectorPickRow(i)`（`HandleDirectorClick`）。切场景 `DirectorOnScenarioActivated`（清 `drPrep`、回第 1 幕）；进模式 `OnEnterDirectorMode`。徽章 `导演 · 第 i/8 幕 · <act> · <title> [· 播放中]`。
- **`--director-smoke`**（`DirectorSmokeRoutine`）：在启动场景（`seed_b6`）切导演 → 八幕逐幕截 `dr_01_outlet_tech_daily.png` … `dr_08_aftermath.png`；第 3 幕再切 `on / relay` 截 `dr_03_option_on.png / dr_03_option_relay.png`；切到 `seq_k20`（`k20_index=4`）八幕 `dr_k20_01…08`；写 `dr_summary.txt`（每幕 `present / kind / lead 消息 id + 轮 + 候选数 / title`、`options=…`、每幕 `shot` 调试状态与右栏说明、`wall`），共 18 PNG + 1 txt，约 9 s。

### 10.2 界面去代码化（全模式）

原则：**数据文件里的 id 不动（除展示字段），界面文字里不出现**。公共辅助函数在 `LogDrivenDemo.cs`（其余 partial 类共用）：

| 函数 | 作用 / 映射 |
|---|---|
| `AgentName(id)` / `PersonShort(id)` | 出口 id → `meta.outlets[].label`（`tech_daily` → `科技日报`）；人物 → 组中文名 + 编号 + `号`（`A-1` → `工程师1号`，`D-25` → `重度用户25号`） |
| `SeatLabel(id)` | 窄处只留编号 `1号`（同组列内省略组名） |
| `RoleUnlessInName(name, role)` | 名字已以角色开头时省略角色（`科技记者1号` + `科技记者` → 只留 `科技记者1号`） |
| `EventLabel(id)` | `meta.labels.events`（`e03_media_story` → `科技日报首发报道`、`e06_user_disables` → `用户关闭上传` …）；找不到且无 fallback 时返回空串，**不回退原始 id** |
| `KindLabel(k)` | media→公开报道、speech→公开发言、rumor→私下转述、question→私下请教、comment→公开评论、debunk→辟谣说明、announcement→正式公告、action→个人行为、report→调查报道、takedown→平台处理、post→公开帖子、news→新闻报道、prebunk→预先辟谣 |
| `VisibilityLabel(v)` | public/post→公开、private→私下、media→媒体 |
| `ChannelLabel(c)` | media→媒体发布、company→公司公告、independent→独立机构发布、public→公开动态、private/dm→私聊、network→私下群聊、feed→信息流、broadcast→群发 |
| `SdqcLabel(q)` | Support→支持、Deny→否认、Query→求证、Comment→评论 |
| `BehaviorLabel(b)` / `RoleLabel(r)` | 读 `meta.labels.behaviors / roles`（stay→保持默认、feature_on→仍开启上传、disabled→已关闭上传；示例包 using→仍在使用、stopped→已停用） |
| `OpinionLine(mean)` | ≥0.75 多数已认定属实 / ≥0.6 倾向相信传闻 / ≥0.45 观望 · 两说并存 / ≥0.3 半信半疑 / 其余 基本不采信 |

各模式改到的位置与前后对照：

- **回放**：证据卡标题 `依据 <事件中文名> · <类型> · 台词 模型/剧本原文/模板`（原来会出现 `ev_xxxx`、`kind=`、`text_source=`；`EventLabel` 空回退导致 `ev_` 残留的 bug 已修，`BuildEvidencePanel` 改为 `EventLabels.TryGetValue`）；证据行 `工程师1号 → 科技记者1号 · 第 2 轮 · 送达 42 人 · 公开报道 / 公开 / 公开动态`；终局卡 `模拟规模 4173 条事件 · 414 条消息 · 415 条表达 · 30 轮 · 50 人`、`口径：群体均值取示例运行第 30 轮（随机种子 0）；规模为整场模拟的统计`；统计行 `20 次随机重复：19/20 扩散 · 终局 0.645 · 平均第 8.89 轮跨线 ｜ 示例运行（随机种子 0）：终局 0.628 · 第 8 轮跨线`（原 `20 seeds: … final … T50 均值 … ｜ seed 0: final 0.676 · T50 8（已跨 0.6）`）；底部时间轴 `RailX0()` 按场景轮数动态铺开（原来固定 30 格）。
- **观测**：名册 / Detail / 本轮动态统一 `AgentName`、`SeatLabel`、`KindLabel`、`BehaviorLabel`；轮次 `第 r / N 轮`；不再出现 `D-25`、`cred`、`seed`、`R1–R30`。
- **编辑 / 剧本 / 场景**：出口芯片、数据流芯片、事件芯片、knob 标签、撤回目标、对比指标名全部读 `meta` 或辅助函数（`e03_media_story` → `科技日报重复轮数` / `科技日报首发报道`，`iv:iv01` → `第 1 条干预`，截断处的 `FitChipFont 13→10`）；编辑失败横幅 `沙盒失败：编辑 · 8轮·约半数扩散 · 种子 7 · 第 1 条干预的正文不能为空`（原带 `base seq_k8` / `·s7`）；对比标题 `沙盒派生：基于「8轮·约半数扩散」（同一篇报道连续发 8 轮（单一来源，可信度 .55）） · 随机种子 7`、说明 `基于「8轮·约半数扩散」· 随机种子 0→7 · 总轮数 30→12 · 多来源交替轮数 0→10 · 重度用户人数 28→30 · 重度用户初始信念 0.15→0.3 · 手动干预 3 条（发布 2 / 撤回 1）`；`--editor-smoke` 沙盒页签短名 `8轮·约半数扩散·种子7`。
- **场景**：墙屏 / 电视屏 / 气泡 / 右栏消息行改 `JoinIds`（`PersonShort` + 超出加 `…`，删去「 等 N 人」）与 `第 r 轮 · 送达 N`；住宅屏 `本轮新增：重度用户1号、重度用户3号、…（+6）`；右栏行为行按 `TextWidth(line, 15) > 470` 自动减少成员数加省略号（`已关闭上传 7 / 28 · 本轮新增 重度用户1号…（+6）`，原来溢出被裁切）；徽章 `场景 · 第 2/30 轮 · 住宅 · 5 条 · 播放中`。
- **气泡**：`MakeSpeech` 名字宽度 `Mathf.Max(150f, TextWidth(name, 26f) + 14f)`——「行业分析师3号」（7 字 ≈170px）不再折成两行（`--voice-smoke` 示例包长名验证）。
- **导演**：气泡角色用 `RoleUnlessInName` 去重（`科技记者1号 支持`，不再 `科技记者1号 科技记者 支持`）。
- **新台词状态行**（`meta.textNote`）：`台词：模型按人物设定与当轮状态撰写（N 条）+ 剧本原文（M 条）` / `台词：模拟器模板（N 条）+ 剧本原文（M 条）`（原「LLM 台词层（N 条）+ 场景原文（M 条）」）。
- **数据文件（只改展示字段）**：8 个库场景 JSON 的 `meta.shortName / title / desc / stats / displayNote / textNote` + 剧本包注入的 `packId / packTitle / labels / outlets / streams / knobs / eventIds`；`shots[].rule_title / rule_note / attitude_rule` 改中文文案；**`events / messages / rounds` 与 HEAD 深度比对 8/8 完全一致**（本次脚本验证：`events/messages/rounds identical: True`）。`scripts/export_scenarios.py`（stats / displayNote / textNote / shots 文案）、`scripts/sandbox_runner.py`（沙盒场景 title / desc / textNote / stats / displayNote 新格式）、`scripts/realize_scenario_voice.py`（textNote 新格式）、`scenarios/packs/smartwatch_privacy.json`（`labels.events`、`streams[].label / credLabel / note`、`knobs[].label`）、`runs/sandbox/scenario_custom_seq_k8_s7.json`（`--editor-smoke` 重新生成）。

### 10.3 验证（2026-12-30 晚，最终构建 + 全夹具）

- 构建：`LogDrivenBuild.BuildPlayer` 通过，`Assembly-CSharp.dll` 2026-12-30 20:49:16，261,632 字节，`Build Finished, Result: Success`，0 error CS；`Assets/Scenes/LogDrivenDemo.unity` 已 `git checkout` 还原。
- `--director-smoke`（约 9 s，`wall=4.4`）：18 PNG + `dr_summary.txt`。`seed_b6`：01 引子 `media_0002` r1「科技日报首发报道」；02 发酵 `fwd_0003` r2「私下转发扩散」；03 用户选择 `e06_user_disables` r2「关掉，还是继续用？」；04 应对 · 追问 `e04_journalist_question` r2「记者追问」；05 应对 · 回应 `pub_0017` r3「公司公开表态」；06 应对 · 核查 `pub_0012` r2「分析师表态」；07 扩散「全体跨过 0.6 门槛」；08 余波「终局 · 第 30 轮」；`options=3 off:已关闭上传(1) | on:仍开启上传(2) | relay:转告他人(282)`；`choice_on` 代表 `pub_0010` r3 重度用户21号「公开发言」气泡。`seq_k20`（`k20_index=4`）：02 `e02_engineer_leak`「私下转述扩散」、05 `fwd_0049` r7「公司内部议论」、`k20options off(1) / on(2) / relay(1)`。目检 dr_01 / 02 / 03 / 05 / 07 / 08 / k20_02 / k20_05：阶段牌、气泡头（`科技记者1号 支持` / `公司公关3号 支持` / `工程师1号 评论` 不重复角色）、出口卡、报告卡、导演台布局与高亮正常。
- `--voice-smoke`（需临时夹具，跑完已删）：示例包场景 `示例·s1`，`pickup_ok=True`，横幅 `已刷新沙盒页签 · 2 个 · 当前「示例·s1」 · 台词：模型按人物设定与当轮状态撰写（27 条）+ 剧本原文（3 条）`；气泡「行业分析师3号」单行（`MakeSpeech` 宽度修复）；示例包组名（A 普通用户 … E 行业分析师）、行为名（仍在使用 / 已停用）显示正确。
- 回归（无夹具干净状态、最终 DLL）：`--capture` 43 帧（9 页签、7 按钮；log_02 `依据 公开报道 · 台词 剧本原文`、log_04 `依据 私下转述 · 台词 模型`、log_22 终局卡「模拟规模 …」）；`--stage-smoke` 9 帧（`r2 home note=本轮新增：重度用户1号、…、重度用户27号（+6）`，`custom_pack=none (skipped)`）；`--editor-smoke` 通过（`wall=93.7`、`final=0.771860 t50=4`、`diff_count=6`、`draft_roundtrip=True`、错误横幅如常、9 页签）；`--pack-smoke` 通过（体检 `已另存为新包「smoke_pack」 · 体检通过 · 36 人 · 30 轮`、`wall=52.3`、`final=0.343616 t50=-1`、knob 越界与另存冲突横幅如常、自清理全 True）。
- 截图（`docs/screenshots/`）：01–08 用最终 DLL 重新截取；新增 `09_director_beat.png`（第 2 幕「发酵」气泡 + 出口卡）与 `10_director_choice.png`（第 3 幕「用户选择」切换行为选项）。

### 10.4 本轮改动清单

- 新增：`unity_viewer/Assets/Scripts/LogDrivenDirector.cs`（+`.meta`）；`docs/screenshots/09_director_beat.png`、`10_director_choice.png`。
- 修改（C#）：`LogDrivenDemo.cs`（去代码化辅助函数 + 证据卡 / 统计行 / 时间轴 / 名字宽度；`ModeDirector` 按钮、`Tab % 6`、7 按钮 / 页签 xEnd 1490、导演键位与点击、`DirectorSmokeRoutine` 入口、`RefreshDirectorBadge`、提示行）；`LogDrivenEdit.cs` / `LogDrivenPack.cs` 的可见文案改读 `meta` 与辅助函数；`LogDrivenStage.cs`（`JoinIds` / `stBehLine` 自适应）。
- 修改（Python / 数据）：`scripts/export_scenarios.py`、`scripts/sandbox_runner.py`、`scripts/realize_scenario_voice.py`；8 个库场景 JSON（仅展示字段；`events / messages / rounds` 不变）；`runs/sandbox/scenario_custom_seq_k8_s7.json`（重新生成）；`scenarios/packs/smartwatch_privacy.json`（label 文案）。
- 文档：`README.md`（§1 / §3 导演 bullet + 界面文案 / 按键 / §4.6 / §7 / §9）、`unity_viewer/README.md`（六种模式 + 导演 + `--director-smoke`）、`docs/SCENARIO_CONSOLE.md`（本节）；`docs/screenshots/` 01–08 刷新 + 09 / 10 新增。
- 未改：`scripts/export_log_driven.py`、`log_driven.json`、`runs/social_eval/llm_voice_text.json`；内核 `src/cogmem/social/*` 的数学；原工作区导演剪辑工程（仅把 repo 的 `Build/SmartwatchLogDriven.*` 与 8 个场景 JSON 同步到原工作区同名位置）；`events / messages / rounds` 的数值。


---

## 11. 真实 DeepSeek 台词生成与库场景落地（2026-12-31）

用户提供 DeepSeek API key，仅在同一 bash 命令里内联为 `COGMEM_LLM_API_KEY` 传给 `scripts/realize_scenario_voice.py`（不写入仓库任何文件 / 日志 / 文档）。目标：把其余 7 个库场景的台词也换成真实模型台词，与 `seed_b6`（2026-12-26 冻结层，未动）一起做到「8 个内置场景全部 `台词 模型`」。

### 脚本改动：`--apply-library`

- `scripts/realize_scenario_voice.py` 新增 `--apply-library`：显式允许原位改写 `unity_viewer/Assets/StreamingAssets/scenarios/` 下的库场景 JSON；不带它时 `--apply` 仍拒绝库场景（exit 1），默认 `--apply` / `--out-scenario` 行为不变。
- 应用段：`want_apply = args.apply or args.apply_library or (not args.no_apply and is_under(scn_path, SANDBOX_DIR))`；库场景走 `--apply-library` 时同样先 `apply_layer` → `verify_applied`（events / shots / rounds 逐字节未变、`template_text` 保留、目标行 = 层文本且重新 lint 通过、非目标行 `text_source=scenario`）→ `_atomic_write_text`。
- docstring 与示例更新（默认行为 / `--apply-library` 示例）。

### 生成结果（7 个库场景，2026-12-31 05:21–05:24 UTC）

参数：`deepseek-chat` · prompt v2.1（`system_sha256 aad6d123dc22468d`）· temperature 0.9 · max_tokens 80 · `--workers 8` · `--retries 2`；层文件 `runs/sandbox/voice_<scenarioId>.json`。

| 场景 | 消息 | 模型台词 | 剧本原文 | 去重 | 2try | 3try | 生成时间 (UTC) |
|---|---:|---:|---:|---:|---:|---:|---|
| `seed_b6`（2026-12-26，未动） | 414 | 409 | 5 | 399 | 14 | 0 | 03:48:07 |
| `seq_k1` | 171 | 166 | 5 | 162 | 9 | 0 | 05:22:01 |
| `seq_k8` | 387 | 375 | 12 | 369 | 23 | 1 | 05:21:28 |
| `seq_k10` | 399 | 385 | 14 | 372 | 20 | 1 | 05:22:30 |
| `seq_k20` | 399 | 375 | 24 | 366 | 16 | 0 | 05:22:58 |
| `seq_cred90_k8` | 410 | 398 | 12 | 395 | 14 | 1 | 05:23:26 |
| `alt_k8` | 389 | 377 | 12 | 368 | 16 | 2 | 05:23:55 |
| `samecred_k8` | 388 | 376 | 12 | 361 | 19 | 0 | 05:24:22 |
| 7 场景合计 | 2,543 | 2,452 | 91 | 2,393 | 117 | 5 | |
| 8 场景总计 | 2,957 | 2,861 | 96 | 2,792 | 131 | 5 | |

- 7 场景 `llm_ok = N/N · failed = 0 · llm_failed = 0`；122 条首稿被 lint 打回后重写通过（117 条 2try，5 条 3try）；单条 15–33 字符（含标点），均值约 23；lint 红线 CJK ≤ 28。
- 耗时（`voice_run_*.log`，6 个场景）：seq_k1 14 s、seq_k10 30 s、seq_k20 27 s、seq_cred90_k8 29 s、alt_k8 28 s、samecred_k8 28 s（8 并发）。
- 标签构成例：`seq_k1` Rumor 1 / Comment 115 / Deny 50；`seq_k8` Rumor 268 / Comment 91 / Support 16；`seq_k20` Rumor 268 / Comment 98 / Support 9。

### 应用与核验

- 每个场景应用后：`meta.textLayer = {source: "runs/sandbox/voice_<id>.json", promptVersion: "v2.1", model: "deepseek-chat", temperature: 0.9, generatedAt, llm, scenario, template: 0}`；`meta.textNote = 台词：模型按人物设定与当轮状态撰写（N 条）+ 剧本原文（M 条）`。
- 全量比对（相对 git HEAD，7 场景 + seed_b6）：
  - `events`、`rounds` 8/8 与 HEAD 完全一致；`seed_b6` 整份 `messages` 未动。
  - 7 场景 `messages` 条数不变；改动键仅目标消息的 `text / text_source`（166 / 375 / 385 / 375 / 398 / 377 / 376 条）；非目标消息仅 `text_source: scenario` 且 `text == template_text`；目标行 `template_text` 保留原句、`text == 层文本`、重新 lint 0 错；`meta.textLayer` 计数与 `source` 正确、`textNote` 格式正确。
  - `shots` 相对 HEAD 的差异来自 2026-12-30 未提交的界面去代码化展示字段（§10.2），不是本轮引入；应用时对 pre-apply 快照的 shots / rounds / events 自检通过。
- 冻结资产未动：`runs/social_eval/llm_voice_text.json`、`scripts/llm_voice.py`、内核 `src/cogmem/social/*`；8 个库场景的数值（`events / rounds`）未变。

### 随仓库附带

- `.gitignore`：`runs/sandbox/*` 下显式放行 7 个 `voice_<id>.json`（不用通配，避免把自定义沙盒场景的临时台词层纳入版本管理）；`runs/sandbox/voice_run_*.log` 已删。
- `runs/sandbox/` 现仅：`scenario_custom_seq_k8_s7.json`（tracked）+ 7 个 `voice_*.json`。
- Build 同步：7 个库场景复制到 `unity_viewer/Build/SmartwatchLogDriven_Data/StreamingAssets/scenarios/`（Assets 与 Build 8/8 sha1 一致）。本轮无 C# 改动，沿用 2026-12-30 20:49:16 的 `Assembly-CSharp.dll`（261,632 B）。

### 回归与截图（2026-12-31）

- `--capture`：43 帧（9 页签），目检 `scn_seq_k8_speech`（R1 工程师1号私下转述「你留意下，别急着信，链路层面哪来的监听？」，证据 `台词 模型`，底栏 375 / 12）、`obs_alt_k8_R6_A-1`（右栏 5 条模型台词，底栏 377 / 12）、`scn_alt_k8_speech`、`obs_seq_k1_R1_D-1`。刷新 `docs/screenshots/05_scn_seq_k8.png`、`06_observer_alt_k8.png`。
- `--editor-smoke`：通过（`wall=45.2`、`final=0.771860`、`t50=4`、`diff_count=6`、`draft_roundtrip=True`、错误横幅如常、9 页签）；底栏显示 `台词：模型按人物设定与当轮状态撰写（375 条）+ 剧本原文（12 条）`。刷新 `03_editor_compare.png`（ed_07_done_compare）、`04_editor_timetable.png`（ed_05_before_run）。`runs/sandbox/scenario_custom_seq_k8_s7.json` 重新生成为模板台词（tracked）；`capture_logdriven/`、`capture_editor/`、`runs/sandbox/jobs/` 已清。
- 01 / 02 / 07–10 为 `seed_b6`（模型台词自 2026-12-26 已有），未变。

### 文档与发布（同轮）

- 新增 `docs/SCENARIO_PACK_GUIDE.md`（旧 README §4「新建一个剧本包」+ §5「剧本模式」迁出）；根 `README.md` 重写为 GitHub 落地页（亮点 / 界面一览 / 真实台词表 / 快速开始 / 六种模式 / 实验表 / 新建剧本包 / 结构 / 文档索引 / 许可）。
- `unity_viewer/README.md`：数据源表加台词层行、回放 bullet 更新为 8 场景全模型台词（2,861 + 96）；§6 ④ 应用条补 `--apply-library`。
- 发布：`git commit`（不 push，仓库无 remote）；`dist/SmartwatchSociety-win64.zip` 重建（不入 git，上传 GitHub Releases）。

### 本轮改动清单

- 修改（Python）：`scripts/realize_scenario_voice.py`（`--apply-library` + docstring）。
- 修改（数据）：7 个库场景 JSON（目标消息 `text / text_source=llm` + `meta.textLayer / textNote`）；`runs/sandbox/scenario_custom_seq_k8_s7.json`（editor-smoke 重新生成）；新增 `runs/sandbox/voice_<7 个 id>.json`；`.gitignore`。
- 修改（截图）：`docs/screenshots/03–06` 刷新。
- 文档：`README.md`（重写）、`docs/SCENARIO_PACK_GUIDE.md`（新增）、`unity_viewer/README.md`、`docs/SCENARIO_CONSOLE.md`（§6 注 + 本节）。
- 未改：`runs/social_eval/llm_voice_text.json`、`scripts/llm_voice.py`、`scripts/export_log_driven.py`、`log_driven.json`、C# 源码、原工作区导演剪辑工程、内核数学与一切实验数字。
