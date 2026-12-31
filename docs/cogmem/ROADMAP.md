# CogMem 研究路线复盘与下一步实验框架

## 0. 一页结论

当前项目已经是一个**可运行、可消融、可复现的单 Agent 认知机制实验室**，但还不是一个“社会舆论预测系统”。

- 工程与机制：完成度高；
- 单 Agent 内部效度：中等；
- 外部效度（人/自然语料）：弱；
- 多智能体：未开始；
- 当前最强结论：**“动机性检索（证实偏差）是排名的门控，痕迹/情感更多是调节器”**，而不是“三轨均衡地共同决定行为”。

因此下一阶段不应该继续加检索变体，而应该：

1. **冻结**当前检索/embedding 调参；
2. 用**独立场景 + 人类评分**验证单 Agent；
3. 把 **System 2 与 Track B 接回完整闭环**；
4. 再进入**多智能体社会舆论**，并且先把“社会耦合是否真的产生宏观模式”做成可证伪的 pilot。

---

## 1. 研究初衷：为什么从单 Agent 记忆/性格出发

最初的目标不是做一个“更会聊天的角色”，而是想回答：

> 个体的记忆、信念和情感，能否产生可测量的行为偏差；这些偏差在互动网络中，是否会放大成群体层面的舆论现象？

逻辑链是：

```text
事件 -> 个体 appraisal / PE
     -> 记忆编码（重要性、幂律痕迹、pulse）
     -> 信念更新（精度门控）
     -> 情感 SDE
     -> 动机性检索（情境、证实偏差、未完成）
     -> 生成/表达（opinion report）
     -> 与他者互动（暴露、说服、情感传染）
     -> 群体舆论分布（极化、回音室、共识/分裂）
```

单 Agent 是先决条件，不是最终产品：

- 如果个体记忆没有可测的遗忘/闪回曲线；
- 如果性格参数不能稳定地改变检索/情感；
- 如果信念更新没有可重复的路径依赖；

那么多 Agent 的极化就无法归因于“社会耦合”，可能只是随机噪声、LLM 文案或网络结构。

所以正确的顺序是：

```text
单 Agent 机制可识别 -> 单 Agent 外部效度 -> 双人/小组互动 -> 群体舆论
```

当前项目大致完成了第一步，第二步只做了很弱的版本。

---

## 2. 当前进展盘点

| 模块 | 已完成 | 证据强度 | 判断 |
|---|---|---|---|
| Track A 痕迹 | 幂律、pulse、峰终、spacing、dose | 中 | 机制清楚，但排名效应小 |
| Track B 图式 | 精度门控、accommodation、图拓扑 | 中 | 有 schema stress，但未接回主循环 |
| Track C 情感 | V-A-U SDE、状态依赖噪声、温度 | 中弱 | 能改 ΔV，几乎不改排名 |
| 统一检索 | 语义+痕迹+情境+证实+未完成 | 强（内部） | 证实偏差主导 |
| System 2 | 调度器、reflection memory | 很弱 | 默认从不触发，接近“装饰” |
| 人物校准 | Big-Five -> 参数 | 中弱 | 有差异，但未对人类校准 |
| 真实 LLM | DeepSeek pilot | 很弱 | 2 轮，未进 factorial |
| 真实 embedding | Qwen3.7 vs hash | 中 | 结论稳健，但只 2×2 |
| 多 Agent | 无 | 无 | 尚未开始 |
| 外部效度 | 无人类/自然语料 | 很弱 | 最大短板 |

现有实验量很大：数千次 run、43 个测试、多个 1k+ run 的格子。但独立性主要来自 **seed、条件和延迟**，不是来自**独立场景或人类样本**。这是典型的“run 很多，刺激很少”。

---

## 3. 目前真正站得住的发现

### 3.1 三轨分数相对 cosine RAG 的优势是稳健的

- 3 内容 × 3 延迟：full − baseline margin 9/9 cells；
- Qwen3.7 embedding 下 full − baseline = **+0.459**；
- hash 下 +0.386；换 embedding 不改变“full > baseline”。

这是当前最稳的结论。

### 3.2 证实偏差是排名的门控，不是痕迹

权重网格（Qwen）：

- `λ_confirmation=0`：即使 `λ_trace=0.8`，top-1 share 仍只有 **0.50**，mean rank 1.5–2.0；
- `λ_confirmation=0.125`：全部 rank 1；
- `λ_trace` 主要把 margin 从 0.289 抬到 0.388。

因此当前系统更像：

> **动机性检索系统**：信念决定“愿意想起什么”，痕迹/情感决定“想起得多强”。

### 3.3 Pulse / spacing 主要改强度，不改排名

- dose 9 − 0：strength +0.131，margin +0.026；
- spaced − massed：strength +0.114~0.123，margin +0.023~0.025；
- dense vs sparse：strength +0.062，margin +0.004（p=.086）。

这三组结果互相印证：**提取练习是强度调节器**。

### 3.4 情感回路是“后果”，不是“选择器”

- affect − retrieval：ΔV **−0.26**；
- 但 target margin 只 +0.048，rank 不变；
- dose 9 − 0：ΔV 只多负 0.008。

### 3.5 Schema 突变：路径差异大，终点差异小

- abrupt vs gradual（总证据相同）：
  - max jump +0.287；
  - path length +0.222；
  - accommodation +1；
  - graph components +1；
  - 但 final trust 只差 +0.017。

这说明“突变”的主要签名在**轨迹**，不在最终信念。

---

## 4. 哪些做多了

### 4.1 检索打分的变体已经饱和

MVP、鲁棒性、dense/sparse、dose、spacing、embedding、weights、dose-affect 都在围绕同一个 `target_margin` 做排列组合。继续加：

- 更多 λ 组合；
- 更多 embedding；
- 更多延迟；
- 更多 dose；

边际科学收益已经很低。它们适合作为**鲁棒性附录**，不适合作为下一阶段主实验。

### 4.2 “数千次 run”带来了虚假的安全感

当前区间是**模拟 seed 的稳定性**，不是人群推断。相同 3 个模板重复 30 seeds 仍然是 3 个刺激，不是 30 个独立场景。统计上应把它当作**固定刺激的重复测量**，而不是外部效度证据。

### 4.3 工程/文档投入高于外部验证

SQLite、CLI、测试、文档、图表都很完整；但：

- 没有人类评分；
- 没有自然语料；
- 没有真实 LLM 的 factorial；
- 没有多 Agent。

对一个课程项目这是加分项；对“社会舆论预测”这个目标，这是明显的资源错配。

### 4.4 Track A/C 的机制复杂度可能超过证据需要

幂律、pulse、峰终、SDE 噪声、温度读出都实现了，但当前行为主要由 `λ_confirmation` 和语义竞争解释。继续加 Track A/C 细节，不会自动让它们变得重要。

---

## 5. 哪些做得不够

### 5.1 外部效度（最大短板）

- 所有场景是作者手写；
- appraisal 是人工标注；
- 没有人类对“这段记忆有多重要/多情绪化/会不会想起”的评分；
- 没有独立写作者/独立语料；
- 没有 held-out 场景。

### 5.2 System 2 接近“装饰”

- 默认阈值下普通场景不触发；
- 只有一个降低阈值的敏感性探针；
- 没有因果检验“反思到底改善还是恶化”；
- 没有把 reflection 的后果接回检索/情感/信念。

### 5.3 Track B 没有接回主循环

Schema stress 是纯 `BeliefUpdater` harness；它证明信念会变、图会断，但没有证明：

- 信念变化会改变下一轮检索；
- 信念变化会改变情感；
- System 2 的 reflection 会改变后续行为。

### 5.4 真实 LLM 只做了 pilot

- 2 轮对话；
- factorial 全是 Mock；
- 没有评估生成文本的人格一致性、情绪表达、说服力；
- 没有 LLM 作为“社会消息”的受控实验。

### 5.5 多智能体完全缺失

- 没有网络；
- 没有消息协议；
- 没有 opinion report；
- 没有宏观指标（方差、双峰、极化、回音室）；
- 没有社会基线（DeGroot、bounded confidence、Friedkin-Johnsen）。

### 5.6 统计与预测

- 没有混合效应/分层模型；
- 没有按 scenario/network 的 cluster 推断；
- 没有预注册；
- 没有 prediction task（预测 held-out 个体/群体舆论），只有机制对比。

---

## 6. 下一步实验大框架

### Phase 0：冻结与重定义（1 周）

**停止**新增检索项、embedding、dose、λ 变体。

冻结一个版本 `v0.9`，明确论文主张：

> 一个具有痕迹记忆、精度门控信念和 V-A-U 情感的单 Agent，能否在 held-out 场景中预测个体的回忆/情感/信念变化；当多个这样的 Agent 通过有限网络互动时，能否产生并预测群体舆论分布？

**不再**把“三轨均衡”作为默认叙事；当前证据支持的是“动机性检索门控 + 痕迹/情感调节”。

### Phase 1：单 Agent 外部验证（3 周）

#### E1.1 Held-out Scenario Corpus

**v1 已产出（2026-11）**：`data/scenario_corpus/`，10 个 domain 各 1 个，`deepseek-flash` 生成 + 标注，Qwen3.7 审计，`review.csv`/`review.md` 留出人工复核列。详见 `docs/CORPUS.md`。

下一步扩到 20–30 个并完成人工复核：

- 20–30 个独立场景，覆盖职场、亲密关系、学术、家庭、公共事件；
- 每个场景包含事件序列、弱/强 cue、control；
- 由独立写作者或 LLM 生成 + 人工筛选；
- 按**场景**划分 train/val/test，而不是按 seed；
- 每个场景采集人类评分：
  - 事件重要性、情绪效价/唤醒、会不会想起、信念变化；
  - N≈30–50，重复测量；
- 指标：
  - 预测重要性/情感的相关；
  - 目标记忆排名/边际与人类回忆概率的关系；
  - 跨场景泛化（leave-one-scenario-out）。

**通过标准**：模型在 held-out 场景上的主要指标显著优于 ablated 版本，且方向一致；否则回到机制简化，不进入多 Agent。

#### E1.2 System 2 因果实验

- 操纵触发阈值（低/中/高）与 reflection 开关；
- 事件序列包含高冲突/高不确定；
- 结果指标：
  - 信念校准（与证据的一致性）；
  - 情感恢复速度；
  - 后续检索偏差（更好还是更顽固）；
  - reflection memory 是否造成“反刍”；
- 关键问题：**System 2 是调节器还是放大器？**

#### E1.3 Track B 接回完整闭环

- 事件先改变信念；
- 信念改变下一轮检索的 confirmation 项；
- 检索结果改变 SDE；
- SDE 改变温度/生成；
- 观察跨轨耦合的路径系数与消融。

这是“三轨统一”真正需要证明的地方；当前的 schema stress 只是组件测试。

#### E1.4 真实 LLM 子集

- 100–200 次 run，DeepSeek/Qwen 生成；
- 人类或 LLM judge 评人格一致性、情绪表达、记忆引用；
- 与 Mock 对比，检查生成是否放大/修复偏差；
- 不追求全 factorial，先证明“语言层不破坏机制结论”。

### Phase 2：多智能体 pilot（2 周）

**目标不是预测真实舆论，而是证明“社会耦合”有可识别的宏观签名。**

- N=24 agents；
- 3 种网络：complete、small-world、echo-chamber；
- 10 轮互动；
- 2 个事件（一个共识型、一个分裂型）；
- 10 seeds；
- 每个 Agent 复用单 Agent 的 M/b/z，但消息生成用确定性策略（避免 24×10 次 LLM 调用）；
- 消息：`(opinion, affect, confidence, memory_reference)`；
- 更新：
  - 社会证据进入 belief update；
  - 负面互动进入 memory（pulse）；
  - 情感传染进入 SDE；
  - 选择性暴露由 confirmation 项控制。

**基线**：

- independent CogMem agents（无耦合）；
- DeGroot；
- Friedkin-Johnsen；
- bounded confidence；
- LLM-only persona ensemble；
- random/shuffled network。

**指标**：

- micro：opinion、certainty、affect、recall；
- macro：mean/variance、bimodality（dip test）、polarization、echo-chamber index、consensus time；
- 预测：用前 5 轮预测第 10 轮分布（MAE / Wasserstein）。

**Kill criterion**：如果 independent baseline 与耦合网络在宏观指标上无差异，说明“社会耦合”没有产生可识别信号，不能进入大规模实验。

### Phase 3：多智能体主实验（4 周）

- N=100–200；
- 网络：complete / small-world / scale-free / homophilic；
- persona 混合：optimistic/neurotic 比例；
- 事件：共识、分裂、重复曝光、修正信息；
- 干预：bridge agent、fact-check、去极化消息、断边；
- 预测任务：早期轮次 -> 最终分布；
- 统计：按 network 为 cluster 的混合效应/置换检验；
- 预注册主指标（polarization、bimodality、forecast error）。

### Phase 4：论文拆分

- **Paper 1（单 Agent）**：机制实验室 + held-out/human validation；主张“动机性检索门控”。
- **Paper 2（多 Agent）**：社会耦合的宏观签名与预测；主张“记忆/性格/情感机制对极化的必要性”。

---

## 7. 多智能体架构草案

```text
Agent i:
  M_i: trace memory
  b_i: belief graph / precision
  z_i: V-A-U affect

Network A:
  neighbor set N(i)

Round t:
  exposure = sample(N(i), feed)
  for message j in exposure:
      encode interaction memory
      update affect via contagion
      update belief via precision-weighted social evidence
  retrieve memories (confirmation/context/trace)
  form opinion o_i(t)
  emit (o_i, z_i, confidence, cited memory)
```

关键原则：

- **LLM 不是每个 agent 每轮的必需组件**；先用确定性消息策略保证可识别性；
- 真实 LLM 只用于“语言层”子实验；
- 社会耦合必须是显式、可消融的项，而不是 prompt 里写“你要受群体影响”；
- 宏观指标必须与 independent/null 模型比较。

---

## 8. 评价指标与基线

### 8.1 单 Agent

- 记忆：importance/affect/recall 的人类评分相关；
- 检索：target rank/margin vs 人类回忆概率；
- 信念：轨迹、max jump、path length、accommodation；
- 情感：ΔV/ΔA、恢复时间、跨 seed 方差；
- 语言：人格一致性、记忆引用准确性、情绪表达（人类/LLM judge）。

### 8.2 多 Agent

- 个体：opinion trajectory、certainty、affect、memory recall；
- 群体：mean、variance、bimodality、polarization、echo chamber、consensus time、hysteresis；
- 预测：final distribution 的 MAE / Wasserstein / KL；
- 干预：bridge/fact-check 的因果效应。

### 8.3 基线

- Independent CogMem（无社会耦合）；
- DeGroot / Friedkin-Johnsen；
- bounded confidence；
- noisy voter；
- LLM-only persona ensemble；
- RAG-only ensemble；
- 消融：no memory、no affect、no schema、no confirmation、no System 2。

---

## 9. 风险与“停止条件”

1. **单 Agent held-out 失败** -> 不进入多 Agent，先简化机制。
2. **独立 Agent 基线已产生相同宏观模式** -> 所谓极化不是社会耦合，停止。
3. **LLM-only 基线更好** -> 认知机制没有增量价值，重新定位为“可解释模拟”而非预测。
4. **人类评分与模型指标不相关** -> 构念效度失败，不能把 target margin 当“回忆”。
5. **图拓扑只是参数选择** -> 不能称相变；改称 topology proxy 或做有限尺度分析。

---

## 10. 8 周时间表（建议）

| 周 | 任务 | 产出 |
|---|---|---|
| 1 | 冻结 v0.9、预注册指标、整理数据 | 研究方案 |
| 2–3 | Held-out 场景 + 人类评分 | 数据与效度报告 |
| 4 | System 2 因果实验 | 单 Agent 论文核心图 |
| 5 | Track B 闭环 + 真实 LLM 子集 | 跨轨耦合结果 |
| 6 | 多 Agent pilot（N=24） | 社会耦合是否存在的判断 |
| 7–8 | 多 Agent 主实验/写作 | 第二篇论文草稿 |

---

## 11. 一句话总结

**当前项目已经把“单 Agent 认知机制”做成了一个可靠的实验台，但还没有证明它能够预测社会舆论。** 下一步的重点不是继续调检索分数，而是：

1. 用 held-out 场景和人类评分证明构念效度；
2. 让 System 2/Track B 真正进入闭环；
3. 用独立基线证明社会耦合产生了不可替代的宏观模式；
4. 最后才把“多智能体舆论预测”作为主张，而不是作为叙事。
