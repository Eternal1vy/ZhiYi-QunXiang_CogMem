# 评测结果总览（截至 2026-12-15）

> 对象：知忆 / CogMem（24 组）
> 打包日期：2026-12-17
> 主数据集：LongMemEval-s cleaned 分层 60 题（6 类 × 10，seed=13）
> 补充数据集：CloneMem 100k 英文 3 个 persona，186 题（试点）

---

## 0. 一页结论

1. **主表（LongMemEval 60）**
   - B1 完整：32/60（53.3%）
   - B2 BGE k=10：37/60（61.7%）；B2 BGE k=15：41/60（68.3%）
   - **B2 Qwen k=10：44/60（73.3%）**——目前最强的单条件
   - M1 BGE 旧版 k=10（时间口径已修）：39/60（65.0%）
   - M1 BGE + 英文词典：36/60（60.0%）；M1 + MR：34/60（56.7%）
   - M1 Qwen 默认：39/60（65.0%）；M1 Qwen + MR：38/60（63.3%）
   - **M1 Qwen 校准（`lambda_confirmation=0`）：41/60（68.3%）**
2. **与 B2 的关系**：M1 BGE k=10 与 B2 BGE k=10 同档（39 vs 37，p=0.727）；Qwen 下 B2 44 vs M1 校准 41（p=0.375），M1 **略微不如 B2，但不显著**。
3. **Qwen 下 M1 为什么没吃到红利**：主要负项是 **confirmation（B→R 信念一致性检索）**；只关掉它，preference 10 题从 1/10 回到 3/10；纯 relevance 为 4/10。全 60 题去掉 confirmation 后由 39→41。
4. **temporal 的时间过滤 bug 已修**：60 题里 9 题有 session 晚于 question_date，5 题 gold session 晚于 question_date；修后 M1 k=10 gold 命中 56→58，但准确率仍是 39（一题变对、一题变错）。最终结果均用 `m1_60_timefix.jsonl`。
5. **插件**：合成场景里 MR / SR / SI 都有可观察方向；在 LongMemEval 上 MR 有触发但无可测收益，SR/SI 因缺标签基本 no-op。
6. **外部数据集**：CloneMem 试点 B2 94.1%（175/186）vs M1 85.5%（159/186）；M1 在这批 3 persona 上**没有体现独特优势**，检索 gold 命中 75 vs 111。不能据此说 M1 机制无效，但这是目前最诚实的负结果。
7. **有一处已知选择偏差**：Qwen 的 `lambda_confirmation=0` 是在同一批 60 的 preference 10 题上定位的；它应视为 LongMemEval 校准结果，而不是已经外推的永久内核默认。

---

## 1. LongMemEval 60：主表

完整数字见 `RESULTS_TABLE.csv`；条件来源见 `manifest/RESULTS_INDEX.csv`。

| 条件 | 正确 | 准确率 | 95% CI | 平均 tokens | gold 命中 |
|---|---:|---:|---|---:|---:|
| B1 完整 | 32/60 | 53.3% | [40.9, 65.4] | 105,403 | 60/60 |
| B2 BGE k=10 | 37/60 | 61.7% | [49.0, 72.9] | 9,247 | 59/60 |
| B2 BGE k=15 | 41/60 | 68.3% | [55.8, 78.7] | 13,804 | 59/60 |
| **B2 Qwen k=10** | **44/60** | **73.3%** | [61.0, 82.9] | 8,932 | **60/60** |
| M1 BGE 旧版 k=6 | 34/60 | 56.7% | [44.1, 68.4] | 5,615 | 57/60 |
| M1 BGE 旧版 k=10 | 39/60 | 65.0% | [52.4, 75.8] | 9,424 | 58/60 |
| M1 BGE 旧版 k=15 | 37/60 | 61.7% | [49.0, 72.9] | 14,130 | 59/60 |
| M1 BGE + 英文词典 k=10 | 36/60 | 60.0% | [47.4, 71.4] | 9,677 | 57/60 |
| M1 BGE + 英文词典 + MR | 34/60 | 56.7% | [44.1, 68.4] | 9,681 | 57/60 |
| M1 Qwen k=10 | 39/60 | 65.0% | [52.4, 75.8] | 9,512 | 59/60 |
| M1 Qwen + MR k=10 | 38/60 | 63.3% | [50.7, 74.4] | 9,509 | 59/60 |
| **M1 Qwen 校准（λ_conf=0）** | **41/60** | **68.3%** | [55.8, 78.7] | 9,070 | 59/60 |

配对检验（McNemar，未做多重比较校正）：

| 对比 | A 胜 / B 胜 | p |
|---|---:|---:|
| M1 BGE 旧版 k=10 vs B2 BGE k=10 | 5 / 3 | 0.727 |
| M1 BGE 英文 k=10 vs B2 BGE k=10 | 4 / 5 | 1.000 |
| M1 BGE + MR vs M1 BGE 英文 | 3 / 1 | 0.625 |
| B2 Qwen k=10 vs B2 BGE k=10 | 9 / 2 | 0.065 |
| M1 Qwen k=10 vs M1 BGE 英文 | 7 / 4 | 0.549 |
| M1 Qwen k=10 vs B2 Qwen k=10 | 3 / 8 | 0.227 |
| M1 Qwen + MR vs M1 Qwen k=10 | 1 / 0 | 1.000 |
| M1 Qwen 校准 vs B2 Qwen k=10 | 1 / 4 | 0.375 |

读法：
- B2 Qwen 44/60 是本批最高；B2 Qwen 相对 B2 BGE 9 胜 2 负（p=0.065，方向强但未到 0.05）。
- M1 Qwen 默认低于 B2 Qwen（39 vs 44）；校准后只差 3 题（41 vs 44），p=0.375。
- M1 Qwen 校准比默认多 2 题；但 60 题下 1 题 = 1.67 点，不能把 +2 当成稳定胜率。

---

## 2. 分题型（LongMemEval 60）

| 题型 | B1 | B2 BGE k10 | B2 Qwen | M1 BGE 旧 k10 | M1 BGE 英文 | M1 Qwen | M1 Qwen 校准 |
|---|---:|---:|---:|---:|---:|---:|---:|
| knowledge-update | 8/10 | 9/10 | **10/10** | 8/10 | 9/10 | 9/10 | **10/10** |
| multi-session | 3/10 | 4/10 | 5/10 | **6/10** | 4/10 | 5/10 | 5/10 |
| single-session-assistant | 10/10 | 10/10 | 10/10 | 10/10 | 9/10 | 10/10 | 10/10 |
| single-session-preference | 0/10 | 3/10 | **4/10** | **4/10** | 3/10 | **1/10** | 3/10 |
| single-session-user | 7/10 | 9/10 | **10/10** | 9/10 | 9/10 | 9/10 | **10/10** |
| temporal-reasoning | 4/10 | 2/10 | **5/10** | 2/10 | 2/10 | **5/10** | 3/10 |

要点：
- M1 BGE 旧版的两个相对亮点是 multi-session（6/10）和 preference（4/10），但 temporal 只有 2/10。
- Qwen 把 M1 的 temporal 从 2/10 提到 5/10，知识更新/用户各差 1 题；但 preference 从 BGE 的 4/10 掉到 1/10。
- 关掉 confirmation 后 preference 3/10、knowledge 10/10、user 10/10，但 temporal 掉回 3/10；净收益 +2。

---

## 3. Qwen 校准与偏好题拆分

### 3.1 偏好 10 题逐项关闭（Qwen）

| 配置 | preference 正确 | 说明 |
|---|---:|---|
| default | 1/10 | 默认检索 |
| no_mmr | 1/10 | 关 MMR |
| no_trace | 1/10 | 关 trace |
| no_context | 1/10 | 关 affect/scene |
| **no_confirmation** | **3/10** | 关 B→R 信念一致性 |
| no_unfinished | 1/10 | 关 unfinished |
| relevance_only | **4/10** | 与 B2 Qwen 相同 |

结论：**confirmation 是主要负项**；去掉它后偏好题明显恢复，但仍比纯 relevance 少 1 题。

### 3.2 校准后 60 题

- `lambda_confirmation=0`（ingestion 和 recall 两边都生效），其他权重保持默认。
- 结果：41/60（68.3%），gold 59/60，均 tokens 9,070。
- 相对默认：6 胜 4 负，p=0.754；相对 B2 Qwen：1 胜 4 负，p=0.375。
- 选择偏差：`λ_conf=0` 是在同一批 60 的 preference 10 上找出来的；**不能把 68.3% 当作独立验证成绩**。后续应在 120 题或 CloneMem 上复核。

完整报告：`reports/audit/Qwen校准-M1检索权重-2026-12-15.md`。

---

## 4. temporal 诊断（BGE + 旧版 M1）

### 4.1 时间过滤 bug

- 60 题里 **9 题**存在 session 时间晚于 `question_date`；
- 其中 **5 题**的 gold session 晚于 `question_date`，全部是 temporal；
- 用 `question_date` 当 `now` 时，`valid_at` 把未来记忆过滤，导致 4 个 gold miss；
- 修成 `now = max(question_date, 最晚 session 时间)` 后 gold hit 56→58；准确率仍 39→39（一题变对，一题变错）。
- 最终所有 M1 60 题使用 `m1_60_timefix.jsonl`；`m1_60.jsonl` 是修正前版本，仅留作对照。

### 4.2 剩余 gold miss

- 修后剩 2 个 gold miss：`4dfccbf8`（纯 BGE 也排 50+，B1/B2 都错）和 `a3045048`（时间/trace 排序敏感；temporal 10 题去掉 trace 可恢复）。
- 在 temporal 10 题上，M1 默认 gold 8/10，纯 BGE 9/10；`no_trace` 恢复 1 个 gold，`no_mmr`/`no_context`/`no_confirmation`/`no_unfinished` 都无影响。
- prompt 加 `Current date` 没有提升：M1 base/date 都是 2/10，BGE base/date 是 3/10→2/10。
- 也就是说，temporal 低分不只是检索问题；B1 也只有 4/10，题目本身有较多日期算术。

---

## 5. 插件

### 5.1 合成场景控制变量（HashingEmbedder + MockLLM）

| 插件 | 裸核 | +插件 | 结论 |
|---|---|---|---|
| MR（动机性推理） | 第 2 轮 people_trustworthy +0.0767；第 4 轮 +0.2819 | 第 2 轮 −0.0147；第 4 轮 +0.0438 | 20/20 seed 末轮更低；反向证据被折扣/累积张力过阈 |
| SR（压抑/反弹） | intrusion rate 0.1875 | 0.4125 | 10/10 seed 正；检索层生效 |
| SI（社会影响） | 内核 V/A + 五维信念 | 与裸核 30/30 完全一致 | 只改插件自己的 `closure` 立场（+0.1189, majority）；不碰内核状态 |

### 5.2 LongMemEval 上

- 英文词典前：MR 无触发（没有信念证据）；SR/SI 缺标签；三者对 LongMemEval 基本 no-op。
- 英文词典后：MR 有触发（能改信念），但 60 题 M1 vs M1+MR：
  - BGE：36 → 34（3 胜 / 1 负，p=0.625，不显著）；
  - Qwen：39 → 38（1 胜 / 0 负，p=1.0，不显著）；
  - Qwen 下检索集合只在 4 题不同，判定只差 1 题；
- SR/SI 仍因缺标签在 LongMemEval 上 no-op；不是插件坏了，是触发条件不存在。
- 英文解析层触发率：有证据 5,589/7,873 chunk（71.0%）；非零 valence 4,840/7,873（61.5%）；但 `_looks_unfinished` 仍以裸 `?` 触发（86.2% chunk），这会继续给 unfinished 项一个近似常数，后续需要单独修。

完整报告：
- `reports/audit/插件控制变量实验-2026-12-14.md`
- `reports/audit/双语解析层与插件-2026-12-15.md`

---

## 6. CloneMem 试点（外部可信数据集）

### 6.1 数据与设置

- **CloneMem**（ACL 2026 Main，Apache-2.0）：日记、邮件、社媒等非对话数字痕迹，跨 1–3 年；
- 任务维度：experience / emotion / opinion；8 类题（single-point factual 在本 100k 子集没有出现，实际包含 causal/comparison/counterfactual/inference/pattern/trajectory/unanswerable）；
- 本次只取 100k 英文 3 个 persona，共 **186 题**；
- B2 与 M1 都使用 Qwen text-embedding-v4，top10；按 question_time 只放入之前 trace；
- 选择题按 `correct_choice_id` 精确判分，不用 LLM judge；
- M1 使用**默认检索**（未使用 λ_conf=0 校准）；`m1_noconf` 因时段/首轮运行中断未纳入。 

### 6.2 结果

| 条件 | 正确 | 准确率 | 95% CI | gold@10 |
|---|---:|---:|---|---:|
| **B2 Qwen** | **175/186** | **94.1%** | [89.7, 96.7] | 111/186 |
| M1 Qwen 默认 | 159/186 | **85.5%** | [79.7, 89.8] | 75/186 |

- 同题配对：只有 M1 对 3，只有 B2 对 19，McNemar p≈0.00086；B2 显著更强。
- gold@10：M1 75 vs B2 111；gold 检索本身明显更弱。

分维度：

| 维度 | B2 | M1 |
|---|---:|---:|
| experience | 36/38 | 33/38 |
| emotion | 44/47 | 43/47 |
| opinion | 95/101 | 83/101 |

结论：**CloneMem 上当前 M1 没有体现独特优势**，opinion 维度差距最大（95 vs 83）。不能把 LongMemEval 的“同档”外推到“在任何任务上 M1 都有认知优势”。下一步应补 `m1_noconf` / `relevance_only`，定位是 confirmation、MMR 还是 trace/context 在 CloneMem 上拖累检索。

完整报告：`reports/audit/CloneMem试点-2026-12-15.md`。

---

## 7. 历史 / 探索性实验（未作为主结论）

### 7.1 120 题确认集（B2 BGE）

来源：`results/b1b2/confirm120/`

| 条件 | 正确 | 准确率 |
|---|---:|---:|
| B2 BGE k=5 | 64/120 | 53.3% |
| B2 BGE k=10 | 72/120 | 60.0% |
| B2 BGE k=15 | 77/120 | 64.2% |
| B2 BGE tau=0.65（门控） | 45/120 | 37.5% |

注：`tau065` 是门控配置（τ=0.65, kmax=10），不是纯 k 扫描；与 k 行不能直接当同一条件。该组没有单独成文，原始 JSONL 在包内。

### 7.2 门控阈值 / held-out（30/30）

来源：`results/b1b2/heldout/`

| 条件 | 正确 | 准确率 |
|---|---:|---:|
| test tau=0.00 | 19/30 | 63.3% |
| test tau=0.45 | 21/30 | 70.0% |

calib 30 题上 tau 0.45 为 18/30；但该组阈值研究没有形成最终书面报告，仅保留原始结果。包内另有 24 题 gate pilot（tau=0.00/0.55/0.60/0.65/0.70）。

### 7.3 早期 24/30 题 pilot

`results/b1b2/` 下保留了 2026-12-09 前后的早期输出（`qa_*`、`r*`、`s_*`、`real_*`、`dryrun`、`smoke`、`trunc_test` 等）。这些是流程打通、截断/read-only/小样本 sweep 的探索结果，样本和协议与最终 60/120 不完全相同；**不要和主表混在一起引用**。全部原始文件及逐文件索引在 `manifest/RESULTS_INDEX.csv`。

---

## 8. 限制与需要补的

1. **样本量**：LongMemEval 只看 60 题（1 题=1.67 点）；所有 p 值未做多重比较校正。M1 与 B2 的差异不能写成定论。
2. **answer/judge 噪声**：同一检索上下文下，不同 run 也会出现判定翻转；MR 的 4 道差异就全部来自同上下文。建议给 answer/judge 加 prompt 级缓存。
3. **M1 校准选择偏差**：`λ_conf=0` 在 60 的 preference 10 上选出；后续应在 120 题或 CloneMem 上复核；目前不改内核全局默认。
4. **英文词典第一版偏宽**：71% chunk 有证据、61.5% 有非零 valence；未做人工 precision/recall 抽检；`_looks_unfinished` 还没修。
5. **CloneMem 只是试点**：3/10 persona、186/1183 题、M1 默认检索、无 B1；结论是“在这批试点里没有优势”，不是“机制无效”。
6. **插件/SR/SI**：LongMemEval 缺触发标签；要证明它们的工作，需要专门的现象场景数据或前端标签。
7. **Qwen v4 与原权重**：内核权重是手调默认，早期敏感性实验用的是 Qwen3.7 1024 和合成任务，并非在 BGE 或 Qwen v4 + LongMemEval 上拟合；`λ_conf=0` 是这个错配暴露后的第一个修正。
8. **原始数据未放入本包**：LongMemEval / CloneMem 数据受各自许可约束；复现时请按 `reference/datasets.md` 获取。数据文件没有 API key 或凭证。

---

## 9. 下一步优先级

1. **在 120 题上复核 Qwen 的 `λ_confirmation=0`**；如果有余力，做 30/30 校准/验证切分。
2. **CloneMem 补 `m1_noconf` 与 relevance_only**，先定位检索层哪一项在拖累；再考虑是否用 M1 做生成。
3. **修 `_looks_unfinished`**（目前 86.2% chunk 被标 unfinished），重新看 unfinished 项。
4. **给插件设计能触发的评测**：MR 用冲突信念/反向证据场景，SR 需要 suppress 标签，SI 需要群体立场任务；不要再拿 LongMemEval 证明它们。
5. **answer/judge 缓存**，减少同上下文判定噪声；再考虑把 60 扩到 120/更多。
6. 若要主打“独特优势”，优先找**明确测情绪/信念变化或关系状态**的公开基准；CloneMem 已经覆盖 emotion/opinion，但当前 M1 检索层先要修好。

---

## 10. 主要文件入口

- 主表：`RESULTS_TABLE.csv`
- 全部原始结果索引：`manifest/RESULTS_INDEX.csv`
- M1 / Qwen / 校准：`results/m1_eval/`
- B1/B2 / 历史：`results/b1b2/`
- 插件控制变量：`results/plugin_ablation/`
- CloneMem：`results/clonemem/`
- 报告：`reports/audit/`
- 脚本：`scripts/`
- 内核：本仓库 [`src/cogmem/`](../../src/cogmem/)（原评测包中的 `repro/kernel/` 快照已并入仓库）

> 本包中的历史报告按原日期保留；如果报告与 `MASTER_RESULTS.md` 不一致，以本页和 `RESULTS_TABLE.csv` 的“最终口径”说明为准，并请在原报告上标注更正。
