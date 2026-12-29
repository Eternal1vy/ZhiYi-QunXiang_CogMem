# 多智能体社会：构想、思路与当前进展

> 汇总日期：2026-12-27（2026-12-28 同步巩固批：§4.3 A/B 的 20-seed 臂）
> 依据：代码现状（`src/cogmem/social/`）、场景（`scenarios/smartwatch_privacy.json`）、实验脚本（`scripts/`）、产物（`runs/social_eval/`）与既有文档（`docs/`）。
> 口径提示：§4.3 的「真 seeds」数字是 seed 转发 bug 修复后的（seeds 0–4 各一条独立轨迹；§4.3-A/B 的 20-seed 臂与 §4.3-E 的 2×2 已扩到 seeds 0–19：seq_k6/k8/k10/k20、seq_cred90_k8/k10、alt_k6/k8/k10、samecred_k6/k8/k10）；§4.5 及更早的实验多为伪 seed（只有 seed 0 行有效）。细节见 §4.5 与 [SEED_BUG_NOTE.md](SEED_BUG_NOTE.md)。

---

## 0. 一页速览

| 问题 | 现状 |
|---|---|
| 建了什么 | 一个双层多智能体社会模拟器：微观每个 agent 一个认知 `Kernel`（记忆 / 情感 / 检索），宏观 `SocialKernel`（5 类群体、3 个媒体、组内/组间网络、群体规范、信任、媒体议程、公开表达 SDQC、私下转发、行为停用、快照回放） |
| 场景 | 智能手表隐私传闻（claim：「智能手表在监听用户，健康数据可能泄露个人身份。」）；13 个脚本化事件 e01–e13；4 种条件 none / debunk / prebunk / takedown |
| 规模 | 默认 25 agents（scale 1）；demo / 点火实验 50 agents（scale 2）；30 轮 |
| 核心判定 | `T50 .6`：全体中 belief ≥ .6 的占比首次过半的轮次；有 T50 即 cascade（同时记 T50 .4 / .5） |
| 最强正结果（真 seeds；20-seed 臂为 seeds 0–19） | B 组 6 人 @.85（demo treatment）：5 seeds **5/5**，final .771；同配置 20 seeds（2×2 的 (1,1) 格）：**20/20**，final .749 ± .061、T50 9.45；同一媒体故事连发（无种子，20 seeds）：k10 **19/20**（.645）、k20 **20/20**（.776 ± .005，追平对照）、k8 9/20（45%）；单来源把 e03 可信度提到 .90：k8 即 **20/20**（.719，T50 5.25）；多来源交替（第二来源 cred .90）：k8 20/20（.678，T50 6.30）、k6 17/20（.605）；同可信度第二来源（samecred）≈ 单来源（k8 11/20 vs 9/20）→ 多来源优势 = 可信度剂量效应；2×2：selective 开时 coupling 0/1 都 20/20（.775 / .749） |
| 最强负结果（真 seeds） | 单次外部事件（高可信媒体 / 低可信传言 / 公司 consent 警告）全部 **0/5**；**关掉 selective exposure 时 B×6 只有 9/40（22.5%）**（20 seeds 2×2，coupling 0/1 为 5/20、4/20，旧 5/5 声明作废）；demo 配置下无种子 seq_k6 **0/20**、k8 9/20 |
| 没做到的 | 参数多数是合成 / 代理校准（外部效度弱）；micro→macro 耦合是标量调制；LLM 尚未接管主循环（只做了离线决策回放 v5 + 文本层）；一批旧实验仍是伪 seed 未重跑 |

---

## 1. 构想

### 1.1 出发点

- 单 Agent `Kernel` 回答的是「一个人如何记、如何被情绪影响、如何检索、如何更新信念」；
- 但真正关心的舆论现象——爆发（cascade）、僵持、辟谣失败 / 反效果、停用功能后的行为粘性、群体间分化——都不发生在一个人身上，而是在**群体、信任关系、媒体与规范**里；
- 所以社会层不是「多开几个 agent 聊天」，而是把单体内核放进一个有结构的社会：**可运行、可消融、可复现、可回放的社会机制实验室**。
- 判断标准：每一个宏观模式（cascade、反效果、粘性）都要能指回一个具体机制（某个参数 / 规则），并且能被消融掉；不能只靠一个「配方」碰巧跑出结果。

### 1.2 三条设计原则

1. **双层且双向耦合**
   - 宏观 → 微观：消息进入每个 agent 的 Kernel（`Kernel.step(event, scene, observed_affect)`）；群体规范不一致会抬高 Kernel 的 uncertainty。
   - 微观 → 宏观：Kernel 的 arousal / uncertainty / 检索 priming 反过来调制社会层 belief 更新（`micro_macro_gain`）；Kernel 的 arousal 进行为风险、uncertainty 进公开表达 SDQC。
   - 目的：避免「macro 跑一套、kernel 跑另一套」的旁路结构。
2. **异质人群 + 角色画像（群体本身要有特征）**
   - 设计原则原话：「模型的状态、说的话、要做的事，应该不仅会互相影响，而且更应该保持这个群体本身对应的特征」。
   - 每个组有不同的 reach / credibility / voice / privacy_concern / 初始信念 / 初始情绪 / 初始信任矩阵；
   - 规则按角色门控：只有 heavy_user 会「停用功能」；journalist 的公开发言率最高；公司作为发送者时会影响接收者的 `trust_in_company`；公司消息的信任被 `trust_in_company` 封顶。
3. **固定主循环 + 固定场景**
   - 事实脚本化：事件文本、轮次、渠道固定（scenario 文件），不在 demo 里临时改；
   - 反应随机化：谁收到、收到后信多少、是否公开发言 / 转发 / 停用，全部由模型算；
   - 阶段顺序固定（见 §2.2），与单体内核「顺序固定」的约束一致。

### 1.3 场景与参考事件

- claim：`privacy_breach` ——「智能手表在监听用户，健康数据可能泄露个人身份。」
- truth：协议写明的匿名化数据上传用于算法优化；没有监听；没有个人身份泄露。
- 参考事件（组合参考，见 [REFERENCE_EVENT_ALIGNMENT.md](REFERENCE_EVENT_ALIGNMENT.md)）：
  - 主参考：Samsung Health AI training consent（2026-07：consent 提示、opt-out 警告、后续澄清）；
  - 技术参考：Interaxon / Muse EEG AI training（2026-11）；
  - 传闻参考：Oura / Palantir data-sharing rumor（2025-12）；
  - 去匿名化参考：Strava heatmap（2017–18）。
- 13 个脚本化事件（`scenarios/smartwatch_privacy.json`）：

| id | 轮 | 来源 / 渠道 | kind / stance / cred | SDQC | 生效条件 |
|---|---:|---|---|---|---|
| e01_prebunk | 1 | C-1 公开 | prebunk / 0.0 / .90 | Deny | 仅 prebunk |
| e02_engineer_leak | 1 | A-1 → B-1 私下 | rumor / .35 / .72 | Comment | 全部 |
| e03_media_story | 1 | tech_daily 媒体 | media / .80 / .55 | Support | 全部 |
| e04_journalist_question | 2 | B-1 → C-1 私下 | question / .50 / .55 | Query | 全部 |
| e05_company_clarify | 2 | C-1 公开 | comment / 0.0 / .90 | Deny | debunk、prebunk |
| e06_user_disables | 2 | D-1 公开 | action（behavior=disabled）/ .70 / .40 | Comment | 全部 |
| e07_analyst_audit | 3 | E-1 公开 | comment / 0.0 / .90 | Query | 全部 |
| e08_media_followup | 3 | B-1 公开 | comment / .60 / .55 | Comment | 全部 |
| e09_company_debunk | 4 | C-1 公开 | debunk / 0.0 / .95 | Deny | debunk、prebunk |
| e10_audit_result | 5 | E-1 公开 | announcement / 0.0 / .95 | Deny | debunk、prebunk |
| e11_user_residual | 6 | D-1 公开 | comment / .20 / .40 | Comment | debunk、prebunk |
| e12_final_announcement | 6 | C-1 公开 | announcement / 0.0 / .95 | Deny | debunk、prebunk |
| e13_platform_takedown | 4 | — | action（takedown） | — | 仅 takedown |

### 1.4 人口：5 类群体 × 3 个媒体

**群体**（`smartwatch_groups()`，scale 1 人数；scale 2 时除 reach/cred/voice 外的 count 翻倍 → 50 agents）

| 组 | 角色 | 人数 | reach | credibility | voice | privacy_concern | 初始 belief | 初始影响 (v, a, u) | 初始信任（对其它组） |
|---|---|---:|---:|---:|---:|---:|---:|---|---|
| A 初级工程师 | engineer | 3 | .20 | .85 | .40 | .45 | .20 | (−.1, .4, .4) | C .65 / B .45 / D .30 / E .55 |
| B 科技记者 | journalist | 3 | .85 | .55 | .90 | .30 | .25 | (−.2, .6, .35) | C .35 / A .70 / D .40 / E .60 |
| C 公关 / 法务 | company | 2 | .90 | .45 | .80 | .40 | .20 | (−.3, .5, .5) | A .50 / B .30 / D .35 / E .50 |
| D 重度用户 | heavy_user | 14 | .10 | .40 | .30 | .90 | .15 | (−.4, .7, .65) | A .45 / B .55 / C .25 / E .60 |
| E 行业分析师 | analyst | 3 | .40 | .85 | .50 | .40 | .20 | (0, .3, .3) | A .65 / B .55 / C .40 / D .55 |

个体差异：每个 agent 在组画像上加 jitter（belief_sd .08、affect_sd .08、trust_sd .06、privacy_sd .08）；influence = reach × credibility × voice。
D 组初始 `initial_behavior = feature_on`，`behavior_threshold` 在场景 runner 里默认取 **.45**（GroupSpec 缺省 .55）。

**媒体**（`smartwatch_outlets()`）

| outlet | 类型 | reach | credibility |
|---|---|---:|---:|
| tech_daily 科技日报 | media | .85 | .55 |
| company_blog 公司公告 | company | .90 | .35 |
| independent_lab 独立安全实验室 | independent | .50 | .90 |

**网络**：`SocialNetwork` 确定性构造——组内成环（within_degree=2），组间按最高组间信任 > .5 连边，不足时回退到最近邻居；不随 seed 随机变化。

**单体内核**：每个 agent 独立 `Kernel`（`make_profile("balanced")`、`CoreConfig`、内存 SQLite、`HashingEmbedder(64)`、`MockLLM`），agent_id 形如 `society-{seed}-{name}`。

---

## 2. 结构：代码里实际长什么样

### 2.1 文件地图

| 文件 | 职责 |
|---|---|
| `src/cogmem/social/society.py` | `GroupSpec`、`MediaOutlet`、`PublicRecord`、`ExpressionRecord`、`GroupSnapshot`、`SocialNetwork`、`SocialKernel`（阶段方法）、`smartwatch_groups()`、`smartwatch_outlets()` |
| `src/cogmem/social/world.py` | `SocialAgent`（influence / belief / `_micro_macro_gain` / `receive` / `maybe_forward`）；旧的脚本化 `MultiAgentWorld`（保留，共享 `SocialAgent`，当前主路径是 `SocialKernel`） |
| `src/cogmem/social/types.py` | `Message`、`SocialConfig`、`TraceRow`、`ClaimState`、`SocialSummary` |
| `src/cogmem/social/metrics.py` | 宏观指标 + SDQC 映射 + JS 散度（与具体场景无关） |
| `scenarios/smartwatch_privacy.json` | claim / truth / 13 个事件 |
| `scripts/run_smartwatch_p1.py` | 场景总入口 `run(condition, seed, **kwargs)` + 逐轮循环 + 指标汇总 |
| `scripts/run_event_sequence_ignition.py` | 事件序列点火 k1–k20 + seed_B6 对照 + 单来源高可信 seq_cred90_k8/k10（真 seeds；k6/k8/k10/k20 与 cred90 为 seeds 0–19，其余 0–4）；JSONL 断点续跑（`--fresh/--seeds/--out`） |
| `scripts/run_multisource_sequence.py` | 多来源交替序列 alt_k2–k10（k6/k8/k10 为 seeds 0–19）+ 同可信度第二来源对照 samecred_k6/k8/k10；复用同一套断点续跑 |
| `scripts/run_event_sequence_demo_eval.py` | 单臂 seed 0 快照评估（k10 demo 采纳评估用） |
| `scripts/run_external_ignition.py`、`run_media_repetition.py` 等 | 点火 / 机制对照实验（多数为伪 seed 遗留，见 §4.5） |
| `scripts/replay_policy.py` | Route B1：冻结状态离线回放对照（log / rules / llm，prompt v3/v4/v5） |
| `scripts/llm_voice.py`、`realize_llm_voice.py` | Route B1：414 条公开 / 转发文本的 LLM 文本层（prompt v2.1） |
| `scripts/export_log_driven.py`、`build_demo_data.py` | Route A：treatment 日志 → Unity 展示数据（`demo_data.json` 等） |

### 2.2 一轮的固定时序（`run_smartwatch_p1.run()` 实际循环）

```text
for round_no in 1..rounds:
  kernel.start_round()                        # round += 1，clock 前进
  deliver(上一轮 pending + public_pending)     # 上轮排队的私下转发 / 公开帖在本轮开头生效
  投递本轮事件：
    · scenario 事件（按 round / condition / order）
    · 点火 / 重复曝光：media_repetition / multi_source_rounds / ignition_mode
  apply_group_norms()                         # 组均值 + 邻居均值拉扯 belief；coupling>0 时 disagreement → kernel.uncertainty
  apply_behavior_policy()                     # 仅 heavy_user：risk ≥ threshold → disabled（粘性）
  if auto_forward: pending = _queue_forwards() # 私下转发，下一轮生效
  public_pending = apply_public_expressions()  # 公开 SDQC 帖，下一轮生效
  snapshot()
```

要点：
- 公开帖与私下转发都**延迟一轮生效**（`Message.round = round + 1`），下一轮开头统一 `deliver`；
- 新产生的公开帖 / 转发不会在当轮立刻被接收；
- `SocialKernel.run_round(messages, media)` 提供一个包装好的固定阶段版本（`start_round → deliver → publish → apply_group_norms → apply_behavior_policy → _queue_forwards → apply_public_expressions → snapshot`）；场景 runner 为了注入事件手写了同样的顺序。

### 2.3 状态对象

- `Message`：id、round、sender、recipients、text、claim_id、stance、credibility、kind、visibility（public / media / post / private）、channel、sdqc、sender_influence、sender_credibility、sender_role、variant、timestamp。
- `ClaimState`：claim_id、belief、confidence（初始 .4）、prior、source_trust（.5）、evidence（最近 50 条）、last_update_round。
- `SocialConfig` 默认值：rounds 10、seed 0、condition none、forward_threshold .55、auto_forward False、base_public_rate 0、confirmation_bias 0、selective_exposure 0、micro_macro_coupling 0、max_recipients 2、correction_round 5、belief_alpha .55、expression_threshold .55、rumor_credibility .65、correction_credibility .95、prebunk_credibility .9。
- `TraceRow`：每条接收一行（belief_before / after、confidence、trust、valence、arousal、forwarded、silent…）。
- 快照（`snapshot()` / `export_snapshot()`）字段：round、ts_virtual、claim_id、groups、agents（belief、behavior、trust_in_company、affect、micro、influence…）、public_records、expressions、media_agenda、network、pending_messages、pending_public、trace。Unity 与离线回放都读这套快照。

### 2.4 机制清单（公式与阈值）

**① 传播路由（`deliver`）与媒体发布（`publish`）**
- visibility = public → 全体（跳过自己与已见 `seen`）；media / post → 按 reach 抽样 `max(1, round(reach × N))` 人；private → 指定 recipients。
- 选择性接触（`selective_exposure > 0`）：belief ≥ .60 的 agent **跳过** stance < .50 的消息（即高信念者听不进反对消息）。
- 媒体发布的有效 reach = `clip(outlet.reach + 0.15 × agenda)`；每次发布后 `agenda += 0.2 × |stance|`（上限 1.0）。agenda 也写入 `PublicRecord.influence = effective_reach × credibility`。

**② 信念更新（`SocialAgent.receive`）**
- `trust = agent.trust.get(sender, .2)`；若 sender 是公司角色（role=company / 公司 outlet），以 `trust_in_company` 封顶。
- `weight = belief_alpha(.55) × trust × credibility`
  - prebunk 已触发（`prebunked`）且消息为 rumor / media / Support → **× 0.4**；
  - 可选 `confirmation_bias` 折扣（默认 0）；
  - `× micro_macro_gain`（见 ④）；
  - `× (1 ± .08)` 噪声。
- 仅当 `sdqc not in ("Comment", "Query")` 时更新 belief：
  `belief = clip(before + weight × (stance − before), 0, 1)`。
- `confidence += .02 × trust × credibility`。
- 公司作为发送者时改写接收者的 `trust_in_company`：debunk / announcement / comment → `+ .03 × credibility`；rumor → `− .02 × credibility`。
- 每条消息都进 Kernel：`kernel.step(..., observed_affect)`，observed_affect 按 kind 取：rumor `(−.55, .6, .45)` / debunk `(−.1, .3, .35)` / 其他 `(−.2, .4, .3)`（valence, arousal, uncertainty）。

**③ 微观 → 宏观耦合（`micro_macro_gain`，`micro_macro_coupling ∈ [0, 1]`）**
- `affect = .5 × arousal + .5 × uncertainty`
- `direction = +1`（stance ≥ .5）否则 `−1`
- `affect_gain = 1 + coupling × direction × (affect − .5)`
- `memory_gain = 1 + .5 × coupling × (priming − .5)`，`priming` 来自 `kernel.recall(message.text, scene=channel)`
- `micro_macro_gain = clip(affect_gain × memory_gain, .5, 1.5)`
- 含义：高唤醒 / 高不确定时，更信 Support / 威胁类消息、更不信 Deny / 更正；高检索 priming 放大更新。是**标量调制**，不是完整 appraisal（见 §6）。

**④ 群体规范（`apply_group_norms`）**
- `target = 0.5 × 组均值 + 0.5 × 邻居均值`；`belief += peer_pressure × (target − belief)`；
- 若 coupling > 0：`kernel.uncertainty += 0.1 × coupling × |belief − target|`（与群体规范越不一致越不确定——第二条宏观→微观通道）。
- 注意：demo / 点火实验把 `peer_pressure` 设为 **0**（apex 由上文「组规范会压平信念」的诊断而来）。

**⑤ 行为策略（`apply_behavior_policy`，仅 heavy_user）**
- `risk = .45 × belief + .25 × (1 − trust_in_company) + .15 × arousal + .15 × peer_disabled`
- `risk ≥ behavior_threshold`（场景默认 .45）→ `behavior = disabled`；
- **粘性**：disabled 后不恢复，每轮 `trust_in_company − .005`；disabled 者不再公开发言、不再转发（但行为仍可被外部事件设定，如 e06）。

**⑥ 公开表达（`apply_public_expressions`，下一轮生效）**
- 关掉（takedown 后 `public_channel_closed`）或 `base_public_rate ≤ 0` 时直接不发。
- `p_post = base_public_rate × (0.5 + 0.5 × voice) × role_gate[role]`，role_gate：engineer .80 / journalist 1.00 / company .80 / heavy_user .50 / analyst .80。
- SDQC 是**硬规则**（`_public_sdqc`）：
  - `trust_in_company < .40` 且 `belief ≥ .55` → **Support**
  - `trust_in_company ≥ .55` 且 `belief ≤ .45` → **Deny**
  - `uncertainty ≥ .55` → **Query**
  - 否则 → **Comment**
- 4 句固定文本：Support「我也倾向于相信这个说法。」/ Deny「我认为这不是真的。」/ Query「有更多证据吗？」/ Comment「我还在观察。」
- stance：Support / Comment 取自身 belief，Deny = 0.0，Query = 0.5；audience 按 reach 抽样；kind=comment、visibility=post、channel=public。

**⑦ 私下转发（`_queue_forwards`，下一轮生效）**
- 条件：非 disabled；`belief ≥ forward_threshold (.55)`；冷却 2 轮；
- 目标：最信任的 ≤ `max_recipients(2)` 位邻居（trust ≥ .4）；
- 内容：固定句「我也听说了这件事，群里还在传。」kind=rumor、visibility=private、stance=自身 belief、credibility .55、sender_influence 取自身。

**⑧ 干预**
- prebunk（e01）：给接收者打 `prebunked` 标记 → 之后 rumor / media / Support 权重 ×0.4；
- debunk（e05 / e09 / e10 / e12）：普通高可信 Deny 消息 + trust_in_company 更新；
- takedown（e13）：`close_public_channel()`，仅关闭公开帖渠道，私人转发与媒体照常。

### 2.5 指标与 SDQC 对齐（`metrics.py`）

- `mean_belief`、`penetration(threshold=.6)`、`series_from_snapshots`、`t50(threshold=.5)`（cascade 用 penetration 序列的 T50 .6；另记 `t50_04` / `t50_05` / `t50_06`）、`peak`、`persistence`、`half_life`、`intervention_efficacy`。
- SDQC：`rumor` 且 stance ≥ .5 → Support；debunk / denial / refute → Deny；question / query → Query；其他 → Comment。
- `sdqc_distribution` + `js_divergence`（以 2 为底）。
- PHEME / RumourEval 2019 参考分布（train-key，Twitter 英文，n=4519）：Support .201 / Deny .076 / Query .079 / Comment .643。
- `run()` 返回的指标字段：mean_initial_belief、mean_final_belief、max_final_belief、p90_final_belief、mean_peak_belief、persistence、penetration_final、t50、t50_04/05/06、debunk_round、half_life、disabled_final、trust_company_final、public_records、expressions、public_expressions、trace。

### 2.6 参数与校准来源（哪些有依据、哪些是假设）

| 项 | 当前值 / 做法 | 依据 | 状态 |
|---|---|---|---|
| 5 组人数、角色、初始 belief、trust 矩阵、reach / cred / voice | 见 §1.4 | 角色合理性合成 | **unmeasured**（合成初始状态） |
| D 组 privacy_concern / trust_in_company | .90 / .25 等 | Pew 2023 通用隐私 / AI 公司信任 proxy | public_proxy_only（不是智能手表特定数据） |
| SDQC 表达分布参照 | PHEME 参考分布 | 真实公开数据（RumourEval） | 已测；仅表达分布，不用于初始 belief |
| 曝光节奏 | e03 重复 / 多来源交替 | Samsung 事件 4 天 ≥12 篇 12+ 来源的公开统计（`data/media_coverage_samsung.json`） | 只能校准「来源数 / 时间窗 / 顺序」；**不能**校准每次曝光次数 → k 只是机制代理 |
| 阈值（public_rate .20、expression_threshold .30、behavior_threshold .45、forward .55、selective .60 / .50、coupling 1.0、peer_pressure 0） | pilot 选定的场景配置 | 机制可运行性 + demo 配置冻结 | 不是拟合结果，未做外部验证 |
| 初始信念 / 行为 / 真实网络 | 未测量 | — | 见 [CALIBRATION_STATUS.md](CALIBRATION_STATUS.md) |

---

## 3. 思路：怎么做实验、怎么判断对错

### 3.1 校准立场

- 答辩 demo 的日志只是**现行规则引擎的一次实现 / 展示形式，不是标准答案**；LLM 与 log 不同不自动是错（log 本身有机制缺陷，例如 697 个候选 agent-round 里纯沉默率 49.9%、D 组 30 轮公开 5 条 / 转发 0 条、belief↔公开相关仅 .072）。
- 判断策略 / 机制看**机制合理性**：C1 状态一致性（信的人更会发声 / 转发、类型与状态对得上）、C2 触发与节律（沉默常态、不硬说、不机械节拍、不自我复读）、C3 对象逻辑（转发给信任的人、公开发言面向受众）、C4 群体分布（各组特征保持）。
- 对仿真机制同理：先回答「机制存在吗、方向合理吗、能被消融吗」，再谈「像不像真实世界」。所以全文用「机制存在性 / 初筛 / 代理」措辞，不宣称预测准确率。

### 3.2 实验阶梯（按时间）

1. **社会底座（P0）**：显式组内 / 组间网络、群体规范、媒体议程、behavior → trust、reach / credibility / voice / trust 解耦、组内 jitter、有限自动转发（默认关）。
2. **P1 宏观评估**：宏观指标 + `ExpressionRecord` + SDQC + JS；smartwatch 场景 none / debunk / prebunk；PHEME 对齐；阈值校准（expression_threshold / behavior_threshold / public_rate）；scale 25 → 50。
3. **自查修复**：修 prebunk 触发与对 media / Support 生效、公开帖按 reach 路由、efficacy 跨 seed 聚合、`run_round` media sdqc 透传 → 修完仍无 cascade（「弱传播 + 行为粘性」）。
4. **点火机制探索**（初筛，多数为伪 seed）：B 组高信念剂量 b_dose、trust / Tacitus、媒体重复、confirmation bias、selective exposure、micro–macro 耦合、leader / random 对照、消融 ablation_50、因子实验、full_pipeline_20。
5. **2026-12-27 真 seed 批次**：发现并修复 seed 转发 bug → 用真 seeds 0–4 重跑关键对照（external_ignition、media_repetition）→ 事件序列点火 k1–k20 → 多来源交替序列 alt_k2–k10 → k10 demo 评估 → coupling × selective 2×2（20 seeds）。
   **2026-12-28 巩固批**：seq_k6/k8/k10/k20、alt_k6/k8/k10 扩到 seeds 0–19；新增单来源高可信 seq_cred90_k8/k10 与同可信度第二来源 samecred_k6/k8/k10，做 k6/k8/k10 四路对照（可信度 vs 来源多样性）；两个实验脚本加 JSONL 断点续跑。
6. **Route B（LLM 化，进行中）**：Route A 日志驱动 Unity 展示 → 离线冻结状态回放对照（log / rules / llm；v3 → v4 → v5 定稿；697 个 agent-round）→ 414 条 LLM 文本层（prompt v2.1）。

### 3.3 点火问题的分解

核心问题：**没有人为高信念种子时，社会能不能被「报道」点燃？**
- 结构点火（合成 B 组种子）＝ 对照；
- 事件点火（无种子、媒体报道序列）＝ 被测；
- 外部单次事件（可信媒体 / 低可信传言 / consent 警告）＝ 基线；
- 多来源交替（tech_daily e03 + independent_lab 复核）= 更接近真实报道生态的序列。
- 统一口径：`cascade = T50 .6 有值`；同时报告 T50 .4 / .5、final / peak / p90 / max、disabled、public。

### 3.4 demo 配置（冻结） vs 研究配置

| 项 | demo / 点火 BASE | 说明 |
|---|---|---|
| rounds / scale | 30 / 2（50 agents） | |
| condition | none（demo 另有 debunk / prebunk / takedown） | |
| peer_pressure | 0.0 | 避免组规范压平信念 |
| base_public_rate | 0.20 | |
| micro_macro_coupling | 1.0 | demo treatment 起开启 |
| selective_exposure | 1.0（demo baseline 为 0） | belief ≥ .60 跳过 stance < .50 |
| auto_forward | True（默认） | |
| expression_threshold / behavior_threshold | .30 / .45（runner 默认） | |
| seed | 0（demo）或 0–4 / 0–19（实验；20-seed 臂见 §4.3 A/B/E） | |

### 3.5 口径诚实性：seed 转发 bug

- **bug**：`run()` 构造内核时写的是 `SocialKernel(groups, SocialConfig(seed=seed, …), outlets=[…])`，而 `SocialKernel` 的 `seed` 是独立关键字参数（默认 0），`SocialConfig.seed` 只被记录进结果、不参与随机流 → 所有经 `run()` 的多 seed 运行实际都是 **seed 0 的重复轨迹**。
- **修复**：`SocialKernel(..., seed=seed)`。seed 0 逐位不变（demo treatment 复现 final .767744 / T50 5 / expressions 415 / trace 4173）→ `demo_data.json`、`demo_*_rounds.json`、`log_driven.json` 等 seed 0 产物不受影响。
- **已用真 seed 重跑 / 新增**：event_sequence_ignition（160 runs = 8 arms × 5 seeds + 6 arms × 20 seeds）、multisource_sequence（130 runs = alt_k2/4 × 5 seeds + 6 arms × 20 seeds）、event_sequence_k10_seed0_demo_eval（1 run）、external_ignition（20 runs）、media_repetition（20 runs）、coupling_selective（80 runs，2×2，seeds 0–19）。
- **作废**：旧 JSON 中一切「n/n seeds、跨 seed 均值 / 方差、N seeds 稳定」声明（清单见 [SEED_BUG_NOTE.md](SEED_BUG_NOTE.md)）；`demo_data.json` 内 `replication` 表（baseline 0/20、treatment 20/20、debunk 5/5、prebunk 0/5、takedown 0/5）也源自伪 seed，**demo 资产冻结未改**，但不能把它当多 seed 复现率引用。
- 注：`scale_after_fix.json`、`scale_pilot.json`、`pheme_alignment.json`、`calibration_reduced.json` 未列在 SEED_BUG_NOTE 清单里，但也经由 `run()` 多 seed 循环，按同一口径处理（seed 0 数值有效）。

---

## 4. 当前进展

### 4.1 资产清单

- **代码**：`src/cogmem/social/` 4 个模块（§2.1）；`scripts/run_smartwatch_p1.py` 总入口；实验脚本 20+ 个；Route B 脚本 4 个（replay_policy、llm_voice、realize_llm_voice、export_log_driven）。
- **数据**：`runs/social_eval/*.json`（见 §4 各表）；`unity_viewer/Assets/StreamingAssets/demo_data.json` 及 `demo_*_rounds.json`（Unity 读，冻结）。
- **文档**：`docs/` 下 60+ 篇（索引见 §7）。

### 4.2 demo 五臂（seed 0，冻结；Unity 回放输入）

配置：50 agents / 30 rounds / base_public_rate .20 / coupling 1.0 / peer_pressure 0 / expression_threshold .30 / behavior_threshold .45；除 baseline 外均为 B×6@.85 + selective 1.0。

| arm | 设定 | final belief | peak | T50 .6 | disabled | 公开表达（public / media / post） |
|---|---|---:|---:|---:|---:|---:|
| baseline | 无种子，selective 0 | .001 | .236 | — | 4 | 169 |
| treatment | 无种子之外的 B×6@.85，selective 1 | .768 | .784 | **5** | 28 | 131 |
| debunk | treatment + debunk 事件 | .823 | .823 | 10 | 28 | 129 |
| prebunk | treatment + prebunk 事件 | .278 | .348 | — | 5 | 165 |
| takedown | treatment + 第 4 轮关闭公开渠道 | .567 | .567 | — | 28 | 22 |

- 这是 **seed 0 单条轨迹**（demo 用），不是多 seed 复现率；`replication` 表见 §3.5 的 caveat。
- 读法：baseline 不点火（final .001）；treatment 第 5 轮 T50，D 组 28 人全部停用；debunk 在 seed 0 下终值反而更高（.823）——现行 debunk 规则压不住；prebunk 明显压低（.278）且停用只有 5；takedown 把公开表达降到 22 条，但终值仍 .567、disabled 28（**行为粘性**）。

### 4.3 真 seeds 点火实验（核心）

文件：`runs/social_eval/event_sequence_ignition.json`（160 runs = 8 arms × 5 seeds + 6 arms × 20 seeds）、`multisource_sequence.json`（130 runs = alt_k2/4 × 5 seeds + 6 arms × 20 seeds）、`coupling_selective.json`（80 runs = 4 cells × 20 seeds）；文档：[EVENT_SEQUENCE_IGNITION.md](EVENT_SEQUENCE_IGNITION.md)、[MICRO_MACRO_COUPLING.md](MICRO_MACRO_COUPLING.md) §7。配置见 §3.4 BASE；A–D 中 20-seed 臂（seq_k6/k8/k10/k20、seq_cred90_k8/k10、alt_k6/k8/k10、samecred_k6/k8/k10）为 seeds 0–19（含 0–4，且 seeds 0–4 与旧 5-seed 版逐字段一致），其余臂为 seeds 0–4；E 的 2×2 为 seeds 0–19。

**A. 单一媒体故事重复（e03 第 1..k 轮连发，无种子） vs seed_B6 / seq_cred90**

20-seed 臂（真 seeds 0–19）：

| arm | final | sd | peak | p90 | max | cascade | Wilson 95% | T50 .6 均值（范围） | disabled | public |
|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|
| seq_k6 | .326 | .251 | .512 | .369 | .454 | 0/20 | 0–16.1% | — | 27.9 | 103.2 |
| seq_k8 | .499 | .209 | .583 | .545 | .598 | **9/20 = 45%** | 25.8–65.8% | 8.33（8–11） | 28.0 | 105.5 |
| seq_k10 | .645 | .028 | .647 | .662 | .669 | **19/20 = 95%** | 76.4–99.1% | 8.89（8–12） | 28.0 | 107.9 |
| seq_k20 | .776 | .005 | .776 | .779 | .780 | **20/20** | 83.9–100% | 8.95（8–11） | 28.0 | 119.1 |
| seq_cred90_k8 | .719 | .009 | .720 | .725 | .729 | **20/20** | 83.9–100% | 5.25（5–6） | 28.0 | 104.0 |
| seq_cred90_k10 | .756 | .005 | .757 | .760 | .762 | **20/20** | 83.9–100% | 5.25（5–6） | 28.0 | 105.8 |

5-seed 臂（seeds 0–4，未扩）：

| arm | final | peak | p90 | cascade | T50 .6 逐 seed | disabled | public |
|---|---:|---:|---:|---:|---|---:|---:|
| seed_B6 | .771 | .776 | .814 | **5/5** | 5, 12, 14, 10, 11 | 28.0 | 107.4 |
| seq_k1 | .008 | .239 | .023 | 0/5 | — | 4.8 | 149.8 |
| seq_k2 | .009 | .295 | .022 | 0/5 | — | 9.2 | 132.6 |
| seq_k3 | .011 | .345 | .029 | 0/5 | — | 15.8 | 125.2 |
| seq_k4 | .036 | .404 | .084 | 0/5 | — | 22.0 | 119.4 |
| seq_k12 | .692 | .692 | .703 | **5/5** | 8, 9, 9, 10, 9 | 28.0 | 118.2 |
| seq_k14 | .726 | .726 | .733 | **5/5** | 同 k10 | 28.0 | 121.4 |
| seq_k16 | .749 | .749 | .754 | **5/5** | 同 k10 | 28.0 | 126.0 |

要点：
- **20-seed 下的概率带**：seq_k6 0/20（Wilson 上限 16.1%；双峰 11 个 .42–.57 / 9 个 .008–.11）；seq_k8 9/20（45%，CI 25.8–65.8%，T50 8–11）；seq_k10 19/20（95%；唯一未中 seed 19 final .599，seed 18 跨过又回落 .592、T50 12）；seq_k20 20/20（.776 ± .005）。k≈10 是门槛，但是概率带不是开关。
- **单来源高可信（seq_cred90）**：e03 credibility .55→.90（其余不变）后 k8 即 20/20（.719，T50 5.25）；配对 seq_cred90_k8 − seq_k8 = +.219 ± .204（20/20 更高，Fisher p=.00015，双方都跨的 9 个 seed T50 −3.33）；k10 +.111（19/20→20/20，T50 −3.63）。可信度单独就能把 k8 从 45% 拉到 100%。
- 终值随 k 单调（k10 .645 → k20 .776），边际递减（+.047 / +.034 / +.023 / +.027）；k20 追平对照平台并收敛在 ≈ .78，且分布更窄（p90 .779 / max .780 vs seed_B6 .814 / .818）。
- k ≥ 10 后 T50 .6 基本不随 k 变（k10 8.89 → k20 8.95，8–12 轮内跨过）。
- `peak ≈ final`（k10–k20）：跨阈后不回落的**粘性**。
- 对照参考：seed_B6（5 seeds）T50 5–14、均值 10.4；coupling_selective (1,1)（同配置 B×6@.85，20 seeds）final .749 ± .061、20/20、T50 9.45（4–16）。
- 口径：20-seed 臂的 seeds 0–4 与旧 5-seed 版逐字段一致（核对 0 差异）。

**B. 多来源交替序列与可信度对照（k6/k8/k10 四路对照，真 seeds 0–19；无种子）**

设定：`alt_k*` 奇数轮 tech_daily e03（cred .55）、偶数轮 independent_lab 发布「独立实验室复核…」（stance .8、cred .90、reach .50、media、Support）；`samecred_k*` 同 alt 但 independent_lab cred .55（= tech_daily）；`seq_cred90_k*` 单来源 e03 cred .90；`seq_k*` 单来源 e03 cred .55（见 A）。

| 设定（20 seeds） | k6 | k8 | k10 |
|---|---|---|---|
| seq（1 来源，cred .55） | .326，0/20 | .499，9/20，T50 8.33 | .645，19/20，T50 8.89 |
| seq_cred90（1 来源，cred .90） | 未测 | .719，**20/20**，T50 5.25 | .756，**20/20**，T50 5.25 |
| samecred（2 来源交替，第二来源 cred .55） | .326，1/20 | .553，11/20，T50 9.27 | .642，18/20，T50 8.67 |
| alt（2 来源交替，第二来源 cred .90） | .605，17/20，T50 6.35 | .678，**20/20**，T50 6.30 | .721，**20/20**，T50 6.30 |

逐臂明细（`multisource_sequence.json`，130 runs）：

| arm | n | final | sd | peak | p90 | max | cascade | Wilson 95% | T50 .6 均值（范围） | disabled | public |
|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|
| alt_k2 | 5 | .022 | .015 | .333 | .062 | .124 | 0/5 | — | — | 15.0 | 121.4 |
| alt_k4 | 5 | .408 | .171 | .506 | .596 | .629 | 1/5 | — | 22（仅 seed 2） | 27.8 | 106.2 |
| alt_k6 | 20 | .605 | .052 | .615 | .654 | .670 | 17/20 = 85% | 64.0–94.8% | 6.35（6–9） | 28.0 | 106.3 |
| alt_k8 | 20 | .678 | .021 | .680 | .709 | .725 | 20/20 | 83.9–100% | 6.30（6–8） | 28.0 | 104.8 |
| alt_k10 | 20 | .721 | .015 | .724 | .743 | .752 | 20/20 | 83.9–100% | 6.30（6–8） | 28.0 | 111.2 |
| samecred_k6 | 20 | .326 | .226 | .515 | .449 | .598 | 1/20 = 5% | 0.9–23.6% | 12.0（仅 seed 11） | 27.3 | 105.9 |
| samecred_k8 | 20 | .553 | .141 | .588 | .612 | .646 | 11/20 = 55% | 34.2–74.2% | 9.27（7–17） | 27.9 | 105.0 |
| samecred_k10 | 20 | .642 | .030 | .644 | .671 | .689 | 18/20 = 90% | 69.9–97.2% | 8.67（7–10） | 28.0 | 107.7 |

配对对比（同 seed 配对，seeds 0–19；Fisher 为两组 cascade 计数的 2×2 双侧）：

| 对比 | Δfinal（均值 ± sd） | 更高 / 更低 | cascade 变化 | Fisher p | 双方都跨的 T50 差 |
|---|---:|---|---|---:|---:|
| samecred_k6 − seq_k6 | −.000 ± .299 | 10 / 10 | 0/20 → 1/20 | 1.0 | — |
| samecred_k8 − seq_k8 | +.054 ± .146 | 14 / 6 | 9/20 → 11/20 | .752 | +1.00（n=7） |
| samecred_k10 − seq_k10 | −.003 ± .022 | 11 / 9 | 19/20 → 18/20 | 1.0 | 0.00（n=17） |
| alt_k6 − samecred_k6 | +.279 ± .209 | 20 / 0 | 1/20 → 17/20 | 4.1e-7 | −6.00（n=1） |
| alt_k8 − samecred_k8 | +.125 ± .130 | 20 / 0 | 11/20 → 20/20 | .0012 | −3.18（n=11） |
| alt_k10 − samecred_k10 | +.078 ± .026 | 20 / 0 | 18/20 → 20/20 | .487 | −2.50（n=18） |
| alt_k6 − seq_k6 | +.279 ± .235 | 20 / 0 | 0/20 → 17/20 | 2.6e-8 | — |
| alt_k8 − seq_k8 | +.179 ± .201 | 20 / 0 | 9/20 → 20/20 | .00015 | −2.33（n=9） |
| alt_k10 − seq_k10 | +.075 ± .026 | 20 / 0 | 19/20 → 20/20 | 1.0 | −2.58（n=19） |
| seq_cred90_k8 − seq_k8 | +.219 ± .204 | 20 / 0 | 9/20 → 20/20 | .00015 | −3.33（n=9） |
| seq_cred90_k10 − seq_k10 | +.111 ± .026 | 20 / 0 | 19/20 → 20/20 | 1.0 | −3.63（n=19） |
| alt_k8 − seq_cred90_k8 | −.041 ± .019 | 0 / 20 | 20/20 → 20/20 | 1.0 | +1.05（n=20） |
| alt_k10 − seq_cred90_k10 | −.035 ± .015 | 0 / 20 | 20/20 → 20/20 | 1.0 | +1.05（n=20） |

要点：
- **「多来源效应」= 可信度剂量效应**：kernel 没有「来源身份 / 来源数量」变量——outlet 只经 reach（+.15×agenda）与 credibility 进入更新；alt 与 samecred 的唯一差别是 independent_lab 那几轮的 credibility（.90 vs .55），文案不进入数值（stance 两臂同为 .8、sdqc 同为 Support）。
- **同可信度第二来源无可分辨作用**：samecred ≈ seq，三档 final 配对差 ±.05 内，cascade 0→1/20、9→11/20、19→18/20（Fisher p = 1 / .75 / 1）。
- **可信度是主因**：alt − samecred（仅 credibility .90 vs .55）三档均 20/20 更高（k6 +.279、k8 +.125、k10 +.078）；单来源 seq_cred90 − seq 同样 k8 +.219（9/20→20/20，T50 −3.33）、k10 +.111。
- **可信度「剂量」决定档位**：k8 final 全 .55（seq）.499 < 隔轮 .90（alt）.678 < 全 .90（seq_cred90）.719；同 seed 配对 alt 比 seq_cred90 低 .041（20/20 更低）、T50 晚 1.05 轮；seq_cred90_k8（8 轮 .719，T50 5.25）≈ alt_k10（10 轮 .721，T50 6.30）。
- alt 20-seed 稳定性：alt_k6 17/20（85%，CI 64.0–94.8%；未中 seed 3 .567、14 .588、18 .410），alt_k8/k10 20/20；与旧 5-seed（4/5、5/5、5/5）一致。alt 的 T50 6.30（6–8）早于合成对照 (1,1) 的 9.45（4–16），但终值 .678/.721 低于 (1,1) .749 与 seq_cred90_k10 .756。
- alt_k4（5 seeds）1/5 不稳（4 个 seed 覆盖停止后回落，仅 seed 2 拖到第 22 轮过 .6）；alt_k12 未测。
- 口径细节：samecred vs seq 还改了偶数轮触达（independent_lab reach .50 vs tech_daily .85 + agenda 累积）→ 严格说 samecred 是「可信度相同、触达更低的隔轮第二来源」，与单来源无差异；干净的可信度对照是 alt vs samecred。详见 [EVENT_SEQUENCE_IGNITION.md](EVENT_SEQUENCE_IGNITION.md) §8。

**C. 旧配置（selective 0 / coupling 0）真 seeds 重跑：外部单次事件与 B 组对照**

文件：`runs/social_eval/external_ignition.json`（20 runs = 4 modes × 5 seeds）；文档：[EXTERNAL_IGNITION.md](EXTERNAL_IGNITION.md)。

| 模式 | final | peak | cascade | disabled |
|---|---:|---:|---:|---:|
| credible_media（tech_daily 单次，cred .90，stance .70） | .027 | .290 | 0/5 | 8.2 |
| lowcred_rumor（tech_daily 单次，cred .20，stance .80） | .014 | .200 | 0/5 | 3.4 |
| consent_warning（C-1 consent 警告，cred .90，stance .65） | .012 | .240 | 0/5 | 1.8 |
| B_group_no_selective（B×6@.85，selective 0，coupling 0） | .394 | .592 | **2/5** | 28.0 |

- **更正**：旧文「B 组高信念 + selective_exposure=0 → 5/5」是伪 seed 结果；真 seeds 下只有 2/5（seed 0 / 2 成功，seed 1 到 .544，seed 3 / 4 未扩散到 .019 / .021）。
- 所以「B 组点火不依赖 selective exposure」不成立；selective × coupling 2×2 已做，见下方 **E**：起作用的主要是 selective exposure。
- 单次外部事件（无论可信度）全部 0/5 → 点火更像是**持续事件序列**而非单次曝光。

**D. 旧配置（selective 0 / coupling 0）同一故事重复真 seeds 重跑**

文件：`runs/social_eval/media_repetition.json`（20 runs = 4 repeats × 5 seeds）。

| repeats | final | peak | cascade | T50 .6 逐 seed | disabled |
|---:|---:|---:|---:|---|---:|
| k1 | .014 | .256 | 0/5 | — | 5.6 |
| k2 | .028 | .324 | 0/5 | — | 10.0 |
| k4 | .047 | .446 | 0/5 | — | 26.2 |
| k8 | .635 | — | **5/5** | 7, 7, 8, 10, 8 | 28.0 |

- 旧配置下 k8 仍然 5/5（final .635）；而 demo 配置（selective 1 / coupling 1）下同故事 k8 只有 2/5、需 k≥10。**两种配置不可直接对比**；差异来自 selective / coupling 组合，不是 seed 问题。

**E. selective × coupling 2×2（真 seeds 0–19，80 runs）**

文件：`runs/social_eval/coupling_selective.json`（80 runs = 4 cells × 20 seeds；先 seeds 0–4，同日扩到 0–19，seeds 0–4 与 5-seed 版逐字段一致）；脚本：`scripts/run_coupling_selective.py --workers 10`；文档：[MICRO_MACRO_COUPLING.md](MICRO_MACRO_COUPLING.md) §7。4 格都是 demo treatment 底配置 + B×6@.85 种子，只改 coupling 与 selective_exposure。

| coupling | selective | final (mean ± sd) | peak | p90 | max | cascade (T50 .6) | Wilson 95% CI | T50 .6 均值（cascade seeds） | T50 .4 / .5 / .6 触达 | disabled | public |
|---:|---:|---:|---:|---:|---:|---:|---|---:|---|---:|---:|
| 0 | 0 | .293 ± .290 | .536 | .351 | .398 | **5/20**（25%） | 11.2–46.9% | 8.0（5–11） | 16 / 11 / 5 | 25.6 | 102.45 |
| 0 | 1 | .775 ± .039 | .779 | .810 | .812 | **20/20**（100%） | 91.2–100% | 8.1（3–15） | 20 / 20 / 20 | 28.0 | 99.65 |
| 1 | 0 | .126 ± .243 | .474 | .165 | .222 | **4/20**（20%） | 8.1–41.6% | 8.25（6–14） | 12 / 6 / 4 | 21.85 | 114.80 |
| 1 | 1 | .749 ± .061 | .757 | .814 | .818 | **20/20**（100%） | 91.2–100% | 9.45（4–16） | 20 / 20 / 20 | 28.0 | 99.10 |

逐 seed final（0→19）：

| coupling | selective | final by seed |
|---:|---:|---|
| 0 | 0 | .691 .544 .693 .019 .021 .577 .057 .041 .723 .624 .478 .030 .219 .122 .186 .047 .689 .002 .013 .075 |
| 0 | 1 | .796 .777 .770 .813 .809 .730 .802 .769 .793 .749 .821 .716 .778 .810 .773 .807 .760 .666 .809 .754 |
| 1 | 0 | .021 .015 .701 .648 .003 .015 .014 .003 .033 .066 .211 .005 .030 .007 .000 .050 .689 .004 .001 .014 |
| 1 | 1 | .768 .767 .759 .821 .741 .715 .803 .784 .809 .786 .781 .676 .755 .747 .755 .783 .713 .535 .764 .725 |

- **主因是 selective exposure**：selective=1 两格合计 40/40 cascade（各 20/20，.775 / .749）；selective=0 两格合计 9/40 = 22.5%（Wilson 95% CI 12.3–37.5%；(0,0) 5/20、(1,0) 4/20）；Fisher 精确检验 40/40 vs 9/40 p ≈ 3.8e-14。
- **selective=0 时 cascade 概率约 1/4，与 coupling 无关**：(0,0) 5/20（25%）vs (1,0) 4/20（20%），Fisher p = 1.0、配对 McNemar p = 1.0（discordant 3 vs 2）。5-seed 版的「两格都 2/5」是 n=5 的涨落，不是精确值。
- **旧文「coupling=1、selective=0 时 cascade 消失（0/5）」作废**：那是伪 seed + 旧代码轨迹（旧 seed 0 final .004989，当前 .021308）。
- **selective=0 是双峰且 T50 跨阈不等于稳**：final 从 .0001 到 .723；成功 seed (0,0) {0,2,8,9,16}、(1,0) {2,3,5,16}，交集 {2,16}，20 个 seed 里 7 个至少成功一次；9 次 T50 .6 里 1 次是瞬态（(1,0) seed 5 第 7 轮跨 .6、peak .602，终值 .015）。selective=1 下 40/40 跨阈、39/40 终值 ≥ .6（唯一例外 (1,1) seed 17：T50 8，终值 .535；(0,1) 最低终值也是 seed 17 的 .666）。
- **coupling 是二阶效应**：selective=1 时 final 均值 −.026（.775 → .749，配对 −.0257 ± .0365，15/20 seeds 更低）、T50 .6 均值 8.10 → 9.45（配对 +1.35 ± 1.95 轮，更晚 14 / 相同 5 / 更早 1）；selective=0 时 cascade 率无差别，但 final 均值 .293 → .126、peak .536 → .474、非级联 seed 终值 .162 → .030（失败崩得更深）。
- 对照核验：(0,0) seeds 0–4 逐 seed = `external_ignition.json` 的 `B_group_no_selective`；(1,1) seeds 0–4 逐 seed = `event_sequence_ignition.json` 的 `seed_B6`（seed 0 = demo treatment .767744 / T50 5 / expressions 415）；seeds 0–4 与 5-seed 版逐字段一致。
- 口径：只覆盖当前配置（50 agents / 30 rounds / peer_pressure 0 / public_rate .20 / B×6@.85 种子 / 该网络）；20 seeds 下 5/20 的 95% CI 仍为 11–47%，未外推。

### 4.4 k10 臂能否进 demo（seed 0 对比，结论：暂不替换）

文件：`runs/social_eval/event_sequence_k10_seed0_demo_eval.json`（`scripts/run_event_sequence_demo_eval.py`，可复现）；见 [EVENT_SEQUENCE_IGNITION.md](EVENT_SEQUENCE_IGNITION.md) §7。

| 指标 | demo treatment（B×6@.85，seed 0） | seq_k10（无种子，e03 连发 10 轮，seed 0） |
|---|---:|---:|
| mean final belief | .768 | .676 |
| max / p90 final | .829 / .811 | .690 / .683 |
| T50 .4 / .5 / .6 | 3 / 4 / 5 | 4 / 6 / 8 |
| disabled final | 28（D 全部） | 28（D 全部） |
| trust_company final | .452 | .420 |
| trust 分组 A/B/C/D/E | .817 / .503 / .487 / .323 / .614 | .786 / .503 / .437 / .287 / .580 |
| public expressions | 131 | 130 |
| 组终值 A/B/C/D/E | .758 / .818 / .666 / .771 / .777 | .680 / .682 / .662 / .675 / .682 |

- 轨迹差异：treatment 的 B 组从 R1 就是 .844；seq_k10 无人起步高（R1 五组 .21–.29，均值 .236），全群体同步爬坡（R2 .305 → R5 .487 → R8 .622 → R10 .675 后走平）。
- 结论：k10 机制更干净（纯外部事件序列），但换它需要重导出轨迹 + 重生成文本层 + 重编 Unity，且终值 .645（真 seeds）低于 .768、T50 更晚（8 vs 5）。**demo 资产保持冻结不改**；k10 作为研究 / 报告里的「无种子事件序列」口径；若要演示，另建独立 arm 而非替换。

### 4.5 旧实验（伪 seed 遗留，seed 0 行有效）

以下数字来自 seed 转发 bug 修复前的 `run()` 多 seed 循环，**只读 seed 0 行，多 seed 声明作废**；详细表见对应文档：

| 实验（文件） | 关键结果（初筛 / seed 0 口径） |
|---|---|
| P1 pilot（`smartwatch_metrics` 等） | 25 agents / 10 轮：none final .298 > debunk .181 ≈ prebunk .177；T50 全 None；「弱传播 + 行为粘性」 |
| 自查修复后（`scale_after_fix.json`） | 25 agents / 20 轮：none .321 / debunk .184 / prebunk .164；50 agents / 20 轮：.310 / .172 / .152；仍无 T50；prebunk 开始起作用且有区分（disabled 12/28 vs 7/28 vs 1/28） |
| PHEME 对齐（`pheme_alignment.json`） | 25 agents（修复后）：none JS .116（n=160）/ debunk .084（215）/ prebunk .092（235）；小样本偏差大 |
| B 剂量（`b_dose.json`） | B 高信念 1/2/3 人 0/5；4 人起 5/5（T50 .6 = 5），6 人更高（final .796）→ 非线性阈值 |
| Trust（`trust_experiment.json`） | company_trust .1 / .3 → cascade 5/5、debunk 压不住；.6 → 无 cascade（final .106）但 B 组仍高（p90 .842）→「高信任抑制 Support 表达」，不是完整 Tacitus |
| 媒体重复（`media_repetition.json` 旧版） | k1 / k2 / k4 0/5，k8 5/5（见 §4.3-D 真 seed 版） |
| 耦合（`micro_macro.json`） | coupling 0 / .5 / 1.0：cascade 5/5，final .796 / .805 / .772，高尾上升、T50 .6 5 → 6（会改变动力学） |
| coupling × selective（`coupling_selective.json`） | 已用真 seeds 0–19 重跑，见 §4.3-E：selective 1 两格 20/20、selective 0 两格 5/20 与 4/20（合计 9/40 = 22.5%）；旧伪 seed 的「coupling 1 / selective 0 → 0/5」作废 |
| 消融（`ablation_50.json`） | baseline / no_peer / no_public / no_auto / no_events_after_4 / no_public_no_peer × none/debunk 全部 T50 None；「peer_pressure 压平」与「T50 阈值太高」两个诊断不足以解释无 cascade |
| 因子（`factor_experiment.json`）、leader / random 对照、full_pipeline_20 | 初筛结果，未用真 seed 重跑 |
| demo PHEME（`pheme_alignment_demo50.json`，seed 0，有效） | baseline JS .162 / treatment .044 / debunk .052 / prebunk .141；treatment 最接近 PHEME 分布 |

### 4.6 Route B（LLM 化）进展

- **Route A（日志驱动展示）已完成**：treatment seed 0 的 30 轮快照 → `export_log_driven.py` → Unity 分镜回放；资产冻结。
- **B1a 离线回放对照**（`scripts/replay_policy.py`，`runs/social_eval/replay_report.md`）：冻结 treatment 30 轮快照，697 个候选 agent-round，三个策略：
  - `log`：现行日志（基线，不是标准答案）；
  - `rules`：现行硬编码规则在冻结状态上复算（与 log 逐条一致，自检通过）；
  - `llm`：DeepSeek 自主决策（`replay-v5` 定稿：v4 的「用自己的历史 + 连续发言沉默门」+ v5「转发必须有 belief 或具体角色理由，焦虑本身不是理由」）。
  - 主评估是 §2 机制合理性（C1–C4），与 log 的对位只作基线对照；默认 `--prompt-version` 仍为 v3，v4/v5 产物保留。
- **B1b 文本层**（`scripts/realize_llm_voice.py`，`runs/social_eval/llm_voice_text.json`）：treatment 日志中 414 条消息（公开评论 127 + 私下转发 282 + 5 条 scenario 原文保留）→ 409 条由 DeepSeek 生成（prompt v2.1，条件 = 发送者组画像 + 当轮状态 + 最近收到的消息），失败 0；被 Unity 文本层读取。
- **未做（B2）**：LLM 接管**主循环**（在线决策 / 在线发言影响下一步传播）。目前 LLM 只在冻结状态上做决策回放、以及为已有表达式配文，不改变社会层的 belief / 网络动力学。

### 4.7 关键结论一览（按证据强度）

1. **demo 配置下，无种子靠事件序列能点燃 cascade**（真 seeds，20-seed 臂）：e03 连发（cred .55）k10 19/20、k20 20/20（.776）；k8 9/20（45%）；多来源交替 alt k8/k10 20/20；单来源可信度提到 .90 后 k8 即 20/20。之前「cascade 必须靠 B 组种子」的说法要修正为「靠种子或持续事件序列」。
2. **单次曝光 / 几次曝光不够**（真 seeds）：单次外部事件 0/5；seq_k1–k4 0/5、seq_k6 0/20；k8 9/20（45%，不是稳定开关）。
3. **点火是剂量-反应 + 阈值现象**（真 seeds）：k ≈ 10 是概率带（k8 45% → k10 95% → k20 100%）；终值随 k 增长到 ≈ .78（k≈20 追平合成种子，20-seed .776 ± .005）。
4. **结构点火 B×6 的稳健性依赖 selective exposure**（真 seeds 0–19 2×2，§4.3-E）：selective 1 时 coupling 0/1 都 20/20（.775 / .749）；selective 0 时 coupling 0/1 为 5/20、4/20（.293 / .126，合计 9/40 = 22.5%，与 coupling 无关，双峰）。旧文「coupling 1 / selective 0 → 0/5」作废（伪 seed + 旧代码）。coupling 只是二阶效应（终值略低、T50 略晚、失败 seed 崩得更深）。
5. **跨阈后粘性**：peak ≈ final（k6–k20）；disabled 一旦发生不恢复（takedown / debunk 后仍 28 人停用）。
6. **「多来源」的优势不是来源多样性，而是可信度剂量**（20 seeds 四路对照）：alt_k8 20/20（.678，T50 6.30）快于 seq，但同可信度第二来源 samecred_k8 11/20（.553）≈ seq_k8 9/20（.499）；alt − samecred 唯一差别是 independent_lab 的 credibility（.90 vs .55，配对三档 20/20 更高）；单来源 cred .90（seq_cred90_k8 .719 / T50 5.25，seq_cred90_k10 .756）反超 alt。
7. **行为与公开表达并不总跟信念同步**：公开表达由硬规则（trust_in_company / belief / uncertainty）决定，与信念更新的方向可以脱节（例如 seed 0 treatment 公开 Support 仅 20 条 vs 私下转发 282 条；replay 里 log 的状态一致性也弱，这正是打算用 LLM 替换规则的原因）。

---

## 5. 与最初设想的差距

### 5.1 站得住的

- 双层结构（Kernel + SocialKernel）已落地且双向连通（消息进 Kernel；Kernel 的 arousal / uncertainty / priming 回写社会层）。
- 5 类群体 + 3 媒体 + 13 事件的智能手表场景稳定可运行，条件（none / debunk / prebunk / takedown）可区分。
- 宏观指标与 SDQC 表达分布可计算、可对照 PHEME。
- 点火机制对比（结构种子 / 单次外部 / 事件序列 / 多来源）在真 seeds 下清楚、可复现、有单调性。
- demo 五臂与 Unity 回放（Route A）、离线回放 v5、414 条文本层都已完成并冻结可用。

### 5.2 仍然不能说

- 不能说「模型能预测真实舆论」——参数未对真实事件做过初始状态 / 行为 / 网络测量。
- 不能说「单次报道就能 cascade」「k=10 是普适门槛」「k=20 是精确上限」——都依赖当前配置（网络、cred、reach、coupling、selective）。
- 不能说「多来源比单一来源有效」——20 seeds 四路对照显示同可信度第二来源 samecred ≈ 单来源 seq（k8 11/20 vs 9/20）；优势来自 credibility .90，单来源 cred .90 反超 alt。
- 不能说「k8 稳定、k10 必中」——seq_k8 9/20（45%，Wilson 25.8–65.8%）、seq_k10 19/20（seed 19 final .599、seed 18 跨过又回落 .592）。
- 不能说「B 组级联在任何配置下都需要 selective exposure」——2×2（§4.3-E）只覆盖当前配置与 20 seeds：selective 1 → 40/40、selective 0 → 9/40 = 22.5%（Wilson 95% CI 12.3–37.5%），B×6 种子 / 该网络下成立，未外推。
- 不能说「micro–macro 耦合提升真实感」——它只是会改变动力学的标量调制，且只在 B 组场景测过。
- 不能说「旧的 5/5、n seeds 稳定」——除已重跑 / 新增的真 seed 文件外，多 seed 声明作废。

### 5.3 结构上的简化 / 缺口

| 层面 | 现状 | 缺口 |
|---|---|---|
| micro → macro | arousal / uncertainty / priming 的标量增益 | 不是 appraisal；检索到的记忆内容不逐条进入 belief；group norm 不进 Kernel 记忆；动态 trust 不进 Kernel |
| macro 网络 | 确定性环 + 组间 trust 连边 | 非真实社会网络；未做度分布 / 社区发现校准 |
| 媒体 | 3 个固定 outlet + agenda 累加 reach | 媒体无自主选题 / 立场判断；无算法分发 / impression 概念 |
| 表达 | 4 句硬编码、SDQC 硬规则、`base_public_rate` 均匀 | 无文本多样性（除文本层外）；公开表达与信念可脱节；LLM 未进主循环 |
| 行为 | 仅 heavy_user 停用，粘性 | 其他群体无行为后果；无恢复机制 |
| 参数 | 合成 / 代理 | 初始信念、行为阈值、网络均 unmeasured |
| 校验 | PHEME SDQC 仅构念对齐 + 小样本 JS | 无人类评分、无真实事件轨迹对照 |

### 5.4 两条路线（A / B）的状态

- **A：日志驱动展示**——已交付（Unity 分镜回放，demo 资产冻结）。
- **B：LLM 接管角色层**——B1（离线决策回放 v5 + 文本层 v2.1）已完成；B2（在线主循环：LLM 的发言 / 转发直接进入下一轮）未做；从 B1 到 B2 的难点在于：LLM 的「沉默 / 节律」与硬规则统计口径不同（llm 转发率 15.3% vs log 40.5%），直接替换会改变宏观节奏，需要重新标定阈值或把 LLM 作为「表达 / 转发决策层」而保留社会层的标量动力学。

---

## 6. 待选下一步（按优先级，供整体分析取舍）

1. ~~selective × coupling 2×2（真 seeds），并扩到 20 seeds 估计 selective 0 时的级联概率~~ 已做（§4.3-E，真 seeds 0–19，80 runs）：selective 1 两格 20/20、selective 0 两格 5/20 与 4/20（合计 9/40 = 22.5%），主因是 selective exposure，coupling 仅二阶。
2. ~~同可信度第二来源对照（真 seeds）~~ 已做（§4.3-B，真 seeds 0–19）：samecred_k6/8/10 ≈ seq（k8 11/20 vs 9/20，p=.75）；alt − samecred 仅差 credibility .90 vs .55；seq_cred90_k8 20/20（.719）反超 alt → 可信度剂量效应，不是来源多样性。
3. **alt_k12（真 seeds）**：看多来源序列能否追平合成种子平台（现 alt_k10 .721 < (1,1) 20-seed .749 < seq_cred90_k10 .756）；以及 k12/k14/k16 扩到 20 seeds（现 5 seeds）；seq_cred90 是否继续加 k 到 .78 平台。
4. **按需重跑旧关键对照（真 seeds）**：b_dose、ablation_50、trust_experiment，以及 P1（none / debunk / prebunk）与 PHEME 对齐的真 seed 版本。
5. **B2 设计**：确定 LLM 接管范围（只接管公开评论类型 / 语气？还是连转发与否一起），以及替换后保持宏观节律的校准方案。
6. **参数外部效度**：至少对 D 组与初始信念做一次可说明来源的校准（问卷 / 公开调查），或明确写清「机制存在性模型，非预测模型」的边界。
7. 若要换 demo 口径：另建独立 arm（k10 或多来源），不走替换冻结资产的路径。

---

## 7. 文件索引

| 主题 | 文档 / 数据 |
|---|---|
| 社会内核设计 | `docs/SOCIAL_KERNEL.md`、`SOCIAL_KERNEL_P0.md`、`MULTI_AGENT_ARCHITECTURE_V2.md`、`MULTI_AGENT_PHASE1_PLAN.md`、`MULTI_AGENT_MVP.md` |
| 评估计划与 P1 | `docs/SOCIAL_EVALUATION_PLAN.md`、`SOCIAL_EVALUATION_P1.md`、`POST_FIX_RESULTS.md` |
| 校准 | `CALIBRATION_STATUS.md`（公开数据阶段）、`INITIAL_STATE_CALIBRATION.md`、`REFERENCE_EVENT_ALIGNMENT.md`、`EXPOSURE_CALIBRATION.md`、`data/media_coverage_samsung.json` |
| 机制初筛（伪 seed） | `MECHANISM_RESULTS.md`、`CASCADE_REPRODUCIBLE.md`、`IGNITION_50.md`、`MICRO_MACRO_COUPLING.md`、`ABLATION_50.md`、`FACTOR_EXPERIMENT.md`、`FULL_PIPELINE.md`、`ROBUSTNESS.md` |
| 真 seed 点火实验 | `EVENT_SEQUENCE_IGNITION.md`（含 §7 k10 eval、§8 四路可信度对照）、`EXTERNAL_IGNITION.md`、`MICRO_MACRO_COUPLING.md` §7（2×2）、`EXPOSURE_CALIBRATION.md` §7、`SEED_BUG_NOTE.md`；`runs/social_eval/event_sequence_ignition.json`、`multisource_sequence.json`、`event_sequence_k10_seed0_demo_eval.json`、`external_ignition.json`、`media_repetition.json`、`coupling_selective.json` |
| Route B | `scripts/replay_policy.py`、`runs/social_eval/replay_report.md`、`scripts/llm_voice.py`、`scripts/realize_llm_voice.py`、`runs/social_eval/llm_voice_text.json` |
| Route A / demo | `DEMO_STORYBOARD.md`、`UNITY_SMARTWATCH_DESIGN.md`、`unity_viewer/Assets/StreamingAssets/demo_data.json`、`runs/social_eval/demo_*_rounds.json` |
| 交接 / 总览 | `HANDOFF.md`、`docs/CURRENT_MODEL_SUMMARY.md`、`docs/MODEL_OVERVIEW.md` |

### 复现命令（PowerShell / bash 均可，工作目录为仓库根）

```bash
# 场景单臂（修改参数见 scripts/run_smartwatch_p1.py:run）
PYTHONPATH=src python scripts/run_smartwatch_p1.py

# 真 seeds 点火实验（--arms 可只重跑指定臂；每条 (arm, seed) 完成即写 <out>.partial.jsonl，中断重跑自动续跑，--fresh 忽略检查点）
PYTHONPATH=src python scripts/run_event_sequence_ignition.py --workers 10
PYTHONPATH=src python scripts/run_multisource_sequence.py --workers 10
PYTHONPATH=src python scripts/run_event_sequence_demo_eval.py --arm seq_k10 --seed 0
PYTHONPATH=src python scripts/run_coupling_selective.py --workers 8

# 离线回放对照（需 Key 时仅通过同一条命令的环境变量传入）
PYTHONPATH=src python scripts/replay_policy.py --policy rules
```
