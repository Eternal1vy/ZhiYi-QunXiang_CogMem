> 对象：LongMemEval  
> 证据等级：A　来源类型：论文  
> 核实日期：2026-12-02

# EVAL_LONGTERM：LongMemEval

> 评测卡按《口径统一规范 v1.1》§3 的五段骨架；**矩阵行放在附录 B**（不计入五段）。

---

## 1. 任务是什么

**输入**：一段可扩展的 user-assistant 长期对话历史 + 一个针对该历史的问题。  
**输出**：助手对问题的回答。  
**怎么判对错**：用官方问题特定 prompt / 评测脚本，将回答与 golden answer 比较，主指标为 QA accuracy。

LongMemEval 把长期记忆拆成三阶段：

```text
Indexing：历史怎么写进记忆
Retrieval：怎么取相关记忆
Reading：怎么用取回内容回答
```

它测的是**记忆能力**，不是模型参数知识。

---

## 2. 数据规模与构造

| 项目 | 内容 |
|---|---|
| 问题数 | **500** 个手工构造的问题 |
| 历史长度 | LongMemEval-S 平均约 **115k tokens**/题；LongMemEval-M 为 500 sessions，约 **1.5M tokens**/题 |
| 语言 | 英文（以官方数据为准） |
| 构造 | 问题与证据由人类专家构造/改写；证据 session 由 LLM 模拟 + 人工编辑；测试时把证据 session 插入无关对话，拼成完整历史 |
| 问题类型 | single-session-user、single-session-assistant、single-session-preference、multi-session、knowledge-update、temporal-reasoning、abstention（30 个 false-premise） |
| 能力维度 | information extraction、multi-session reasoning、temporal reasoning、knowledge updates、abstention |

> 注意：Zep 论文的 LongMemEval 评测只用了其中六个非 abstention 类型；不能把 Zep 的六类结果当成“含拒答”的结果。

---

## 3. 指标

| 指标 | 测什么 | 量不到什么 |
|---|---|---|
| **QA accuracy** | 回答是否正确；总体 + 分能力/题型；官方用 GPT-4o-2024-08-06 评测，与人类专家约 97% 一致 | 情感、人格、关系质量 |
| **Recall@k / NDCG@k** | 正确证据是否被检索到；官方有答案位置标注 | 回答推理是否正确 |
| **abstention accuracy** | 30 个 false-premise 题上是否拒答 | 情绪上的“克制” |
| **context tokens** | 记忆注入成本 | 回答质量 |
| **latency** | 端到端响应时间 | 检索质量 |
| **95% CI** | 样本不确定性 | 数据污染/构造偏差 |

### 报告要求

- 总体 + 分能力/题型；
- 每类样本数；
- bootstrap 95% CI；
- 检索 recall@k；
- token / latency；
- 10 个失败案例（按能力分类）；
- 模型版本、prompt、judge 版本。

### 不能报

- 只报最好一类；
- 只报成功案例；
- 用不同模型/不同 budget 横比；
- 把 LongMemEval 分数说成“情感/人格有效”。

---

## 4. 成本 / 许可 / 复现

### 4.1 调用次数估算

最低配置：每题 **1 次回答调用 + 1 次 judge 调用 = 2 次 LLM 调用**；若用 CogMem/Mem0 式抽取，另加“每 session 1 次抽取调用”的 N 次（N 随历史 session 数变化）。

| 规模 | 问题数 | 最低 LLM 调用 | 约输入 tokens（仅上下文） | 两周内可行？ |
|---|---:|---:|---:|---|
| Pilot | 30 | 60 + 抽取 N | 约 3.45M | 可以，只验证管线 |
| 主实验 | 100 | 200 + 抽取 N | 约 11.5M | 可以，需固定预算 |
| 全量 | 500 | 1,000 + 抽取 N | 约 57.5M | 不建议本周期 |

> token 粗算按 **LongMemEval-S（115k/题）**：115k × 问题数；LongMemEval-M（1.5M/题）不在本周期预算内。实际以 tokenizer、judge 输入、重试为准。

### 4.2 许可与复现

| 项目 | 内容 |
|---|---|
| 代码许可 | 官方 repo 为 **MIT License**（GitHub API 核实，spdx_id = MIT） |
| 数据许可 | 数据随仓库分发，**未见单独的数据许可声明**（按仓库 MIT 计）；**论文本身为 CC BY 4.0** |
| 复现 | 官方代码 + 数据公开；属于“公开代码” |
| 获取方式 | GitHub `xiaowu0162/LongMemEval` |
| 数据污染 | 公开 benchmark，不能训练/调参；只做 eval |

### 4.3 两周内能不能跑通

- **30 题 pilot**：可以；
- **100 题主实验**：可以，但需先确认预算和 judge；
- **500 题全量**：不建议本周期，先证明管线稳定。

---

## 5. 对 CogMem 的定位

**定位：主指标（仅记忆层 M）。**

- 作为 CogMem 的**外部记忆锚点**，测“记没记住、能不能跨 session、时间/更新/拒答”；
- **不是**整体项目的主指标，**不覆盖** P（性格与信念）、E（情绪连续）、R*（反思）；
- 最终是否被 `BENCHMARK_MATRIX.md` 采用，由成员 4 的四行汇总表决定；本卡只给“它在记忆层的定位”。

### 不覆盖什么

- 情感 V-A-U；
- 人格连续性；
- 关系质量；
- 反思是否改善后续行为；
- 中文/产品体验。

> 一句话：它是 CogMem 的“外部记忆体检”，不是“情感/人格体检”。

> **交接去向**：实验范围、预算与需要拍板的事，见 `audit/BENCHMARK_VALIDITY.md` §5（成本估算）与 §8（待批预算）。本卡只负责“这张卷子能不能用”，不重复项目层决定。

---

## 附录 A：最小实验方案（建议下一周期）

### 阶段 0：可行性（1–2 天）

- 读官方 repo 的 README、数据格式、评测脚本；
- 确认数据许可、模型调用方式、tokenizer；
- 选 **30 题分层 pilot**（覆盖五类能力/题型）；
- 估算 30/100/500 题的 token 与费用；
- 只验证“能 ingest、能 retrieve、能 judge”，不调参。

### 阶段 0.1：抽样配额（可复现，必须先定）

不写清每类抽多少，100 题的结果不可复现，abstention 还可能被抽得过少或过多。

```text
30 题 pilot：7 类各 4 题 + 额外 2 题 abstention = 30
100 题主实验：按官方类型比例分层；abstention 至少 10 题；固定 seed 与题号清单
100 题与 30 题不重叠；100 题不用于调参
```

配套产出 `sample_ids.json`：题号 / 类型 / 是否 abstention。抽样脚本一并提交。

### 阶段 1：主实验（100 题）

- 分层抽样 100 题，固定 seed；
- 三个条件，同模型、同 budget、同 prompt：

| 条件 | 记忆 |
|---|---|
| **B1 full-context** | 整段历史塞进上下文 |
| **B2 RAG** | 语义 top-k |
| **M1 CogMem** | episode + fact + 时间/重要性检索 |

- 指标：accuracy 总体 + 分能力；retrieval recall；context tokens；latency；
- 报告：mean + 95% CI；10 个失败案例；
- **不要在 100 题上反复调参**；调参只用 30 题 pilot。

### 阶段 2：全量（可选）

- 100 题稳定后，再跑 500 题；
- 全量只用于最终报告，不用于选型；
- 全量前冻结 prompt、检索参数、模型版本。

---

## 附录 B：矩阵行（交成员 4 合并进 `BENCHMARK_MATRIX.md`）

| benchmark | 任务 | 数据规模 | 语言 | 合成 or 自然 | 指标 | 基线 | 成本 | 许可 | 复现 | 覆盖：记忆/人格/情感/反思 | 不覆盖什么 | 定位 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| LongMemEval | 长期记忆 QA：抽取 / 跨 session / 时间 / 更新 / 拒答 | 500 题；LME-S 约 115k tokens/题 | 英文 | 人工构造问题 + LLM 模拟并人工编辑证据 session（**混合**） | QA accuracy；Recall@k / NDCG@k；tokens / latency | full-context、RAG、商用助手 | 100 题约 200 次调用 + 抽取 N；约 11.5M tokens | 代码 MIT；数据许可待核实 | 公开代码 + 官方脚本 | M ✅ / P ✗ / E ✗ / R\* ✗ | 情感、人格、关系质量、反思、中文 | 主指标（仅记忆层） |

---

### 来源与证据

- [LongMemEval 论文 (ICLR 2025)](https://arxiv.org/abs/2410.10813)
- 本地证据：`evidence/2410.10813v2.pdf`
- [LongMemEval 代码 (MIT)](https://github.com/xiaowu0162/LongMemEval)
- [ICLR 2025 页面](https://proceedings.iclr.cc/paper_files/paper/2025/hash/d813d324dbf0598bbdc9c8e79740ed01-Abstract-Conference.html)
- [Zep 论文中的 LongMemEval 结果](https://arxiv.org/abs/2501.13956)
