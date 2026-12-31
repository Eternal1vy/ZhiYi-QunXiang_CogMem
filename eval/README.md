# 外部评测归档（eval/）

> 本目录只放**外部基准的对照结果、脚本与口径说明**，共三条记录：
> 知忆的 LongMemEval / CloneMem 评测（[`cogmem/`](cogmem/README.md)）、
> 群像的 PHEME/RumourEval SDQC 分布对齐（[`social/`](social/README.md)）、
> 不作为结论的旧口径材料（[`legacy/`](legacy/README.md)）。

| 子目录 | 是什么 | 先看 |
|---|---|---|
| [`cogmem/`](cogmem/README.md) | 知忆 / CogMem 的完整评测归档（2026-12-17 评测包）：LongMemEval-s 60 与 CloneMem 100k 186 题的结果表、逐条件 JSONL 摘要、审计报告、评测脚本、原始 manifest | [cogmem/MASTER_RESULTS.md](cogmem/MASTER_RESULTS.md) |
| [`social/`](social/README.md) | 群像 50-agent / 30-round Demo 臂公开表达的 SDQC 分布与 PHEME/RumourEval 2019 参考分布的 JS 对齐 | [social/README.md](social/README.md) |
| [`legacy/`](legacy/README.md) | 25-agent PHEME 旧校准与伪 seed 时期说明 —— **只作背景，不用于任何结论** | [legacy/README.md](legacy/README.md) |

## 数字的最小正确集合

**知忆（LongMemEval-s 60，seed 13，6 类 × 10 题，DeepSeek judge v2）**

| 条件 | 正确 | 准确率 |
|---|---:|---:|
| B1 完整上下文 | 32/60 | 53.3% |
| B2 BGE k=10 | 37/60 | 61.7% |
| B2 Qwen k=10 | 44/60 | 73.3% |
| M1 BGE k=10 | 39/60 | 65.0% |
| M1 Qwen 校准（λ_conf=0） | 41/60 | 68.3% |

配对检验（McNemar）：M1 BGE k=10 vs B2 BGE k=10 39 vs 37，p=.727；M1 Qwen 校准 vs B2 Qwen k=10 41 vs 44，p=.375。
→ **M1 能与 B2 同档竞争，但尚未显著胜出；B2 Qwen 44/60 是本批最强单条件。**

**CloneMem 100k 英文 3 persona，186 题（试点）**

| 条件 | 正确 | 准确率 |
|---|---:|---:|
| B2 Qwen | 175/186 | 94.1% |
| M1 Qwen 默认 | 159/186 | 85.5% |

配对 3 vs 19，p ≈ 0.00086；gold@10 为 75 vs 111。
→ **在这批试点里 M1 暂时没有体现独特优势（负结果），不能写成「机制已获胜」。**

**群像（PHEME/RumourEval SDQC 分布对齐，50-agent / 30-round / seed 0）**

| 臂 | n | JS divergence |
|---|---:|---:|
| baseline | 169 | 0.1620 |
| treatment | 131 | 0.0442 |
| debunk | 129 | 0.0518 |
| prebunk | 165 | 0.1414 |

→ **只做 SDQC 分布对齐，不是分类准确率；treatment 仍有 Comment 偏高 +16.6 pp 的结构偏差。**

## 口径提醒

- LongMemEval 只有 60 题（1 题 = 1.67 pp），p 值未做多重比较校正；`λ_conf=0` 是在同批 60 的 preference 10 题上选出的，**有选择偏差，不是独立验证成绩**。
- CloneMem 只是 3/10 persona、186/1183 题的试点，M1 用默认检索（未跑 `m1_noconf`）。
- PHEME 只作标签分布参照，样本量小（每臂 129–169 条公开表达、单 seed），四臂不是单变量对照。
- 原始 LongMemEval / CloneMem / PHEME 数据**不在仓库内**（见 [DATA.md](../DATA.md)）；评测时的大文件（`telem_*.jsonl`、demo 臂逐轮快照）也未纳入，说明见各子目录 README。
- 群像 PHEME 的结果 JSON 与脚本存放在群像主线的固定位置：`runs/social_eval/pheme_alignment_demo50.json`、`runs/social_eval/pheme_alignment.json`（legacy）、`scripts/run_pheme_sdqc_alignment_demo50.py`。
- seed 转发 bug 修复（2026-12-27，见 [docs/SEED_BUG_NOTE.md](../docs/SEED_BUG_NOTE.md)）前的多 seed 结果一律不作结论；本仓库 `runs/social_eval/` 只放修复后的汇总 JSON。
