# 数据集与评测口径

> 本文件说明本包中结果的来源、抽样和未打包的数据；原始数据不随结果包分发。

## 1. LongMemEval-s cleaned（主评测）

- 文件：`longmemeval_s_cleaned.json`（原路径 `code/b1b2/data/`；约 266 MB，**未打包**）。
- 规模：500 题；本题批做过六类（无 abstention）的分层抽样。
- 主样本：`6 类 × 10 = 60 题`，seed=13；六类分别为 knowledge-update、multi-session、single-session-assistant、single-session-preference、single-session-user、temporal-reasoning。
- 120 题确认集：`6 类 × 20 = 120 题`（`outputs/confirm120/`）。
- 早期 pilot：24 题 / 30 题若干组（`outputs/qa_*`、`s_*`、`r*`、`real_*`），仅保留。
- B1 = 完整历史；B2 = embedding 检索 top-k；M1 = 内核记忆/情绪/信念/检索。
- 时间口径：最终 M1 使用 `now = max(question_date, 最晚 session 时间)`；`m1_60.jsonl` 是修正前版本。
- 参考：`reference/evals/EVAL_LONGTERM.md`、`reports/audit/LongMemEval_pilot执行计划.md`。

## 2. CloneMem（2026-12-15 试点）

- 论文：*CloneMem: Benchmarking Long-Term Memory for AI Clones*（ACL 2026 Main）。
- 数据：非对话数字痕迹（日记、邮件、社媒等），跨 1–3 年；10 个 persona、1,183 题；100k 3 个 persona、500k 7 个 persona；英/中双语。
- 许可：仓库标注 Apache-2.0。
- 本包试点：`data/releases/100k/` 的 3 个英文 persona，共 **186 题**（32 + 76 + 78）。
- 题目：multiple choice A–E，按 `correct_choice_id` 精确判分；8 类 reasoning，维度为 experience / emotion / opinion。
- 设置：B2 Qwen top10；M1 Qwen 默认检索；同一 DeepSeek answer；按 question_time 只使用之前的 trace。
- 未跑：B1 完整上下文、M1 `λ_confirmation=0`、M1 relevance_only、500k 子集、中文子集。
- 数据路径（原项目）：`external/CloneMemBench-main/data/releases/100k/`；**未打包**。
- 仓库：<https://github.com/AvatarMemory/CloneMemBench>

## 3. 插件控制变量（合成场景）

- 不依赖外部数据集；脚本：`scripts/plugin_ablation/run_ablation.py`；数据：`results/plugin_ablation/ablation.jsonl`。
- MR：20 seeds，信念冲突/支持交替文本；
- SR：10 seeds，`topic:project` 目标 + 干扰记忆，带 suppress 指令；
- SI：10 seeds，10 个发送者的 majority/split/disabled 立场。
- 使用 HashingEmbedder + MockLLM（离线、确定性），只隔离插件层。

## 4. 早期门控 / held-out / 120 题（历史实验）

- `results/b1b2/gate_tau*.jsonl`：24 题 gate pilot；
- `results/b1b2/heldout/`：30 题 calibration + 30 题 test；
- `results/b1b2/confirm120/`：120 题 B2 k=5/10/15 与 τ=0.65 配置；
- 这些结果没有作为主结论，只保留供后续复核；详见 `MASTER_RESULTS.md` §7。

## 5. 考虑过但没有跑的外部候选

| 数据集 | 原因 |
|---|---|
| LoCoMo（2024） | 长程对话记忆基准，但没有情绪/信念状态演化；已有 `reference/evals/EVAL_LOCOMO.md` |
| REMP | Relationship–Emotion–Memory–Persona，最贴近“独特优势”；但仓库 data/ 只有 4 个角色文件（论文称 80 个），且需要角色对话评测流程，未在时限内接入 |
| PerLTQA | 个人信息与 memory 分类/检索/融合，偏静态 memory QA，没有情绪状态演化；数据已下载到 external/PerLTQA-main，未跑 |
| H2HTalk | 情感陪伴基准，但数据文件主要是参考回复，评测是生成相似度，不是我们当前的静态 QA harness；未接入 |
| REALTALK | 21 天真实对话，含 memory probing 和 persona simulation；仓库较大，memory probing 与当前 M1 的 affect/belief 优势不直接对齐；未跑 |

## 6. 许可与可复现性提醒

- LongMemEval、CloneMem 等数据的原始许可以各自仓库/论文为准；本包只含从这些数据生成的评测结果，不重新分发原始语料。
- 报告中所有 API 调用均通过环境变量注入 key，包内不包含 key；如看到任何外部脚本含默认 key，请视为不应提交。
- 调用的模型版本：answer/judge `deepseek-chat`（运行时实际 `deepseek-flash`）；embedding 为本地 BGE-small-en-v1.5（384）和 DashScope `text-embedding-v4`（1024）。
