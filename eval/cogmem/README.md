# 知忆 / CogMem 评测结果包（2026-12-17）

> 组别：24 组｜角色：成员 4（评测口径负责人）
> 打包范围：截至 2026-12-15 的全部评测结果、报告、评测脚本与内核快照。
> 先看：**[MASTER_RESULTS.md](MASTER_RESULTS.md)**；要机器可读数据看 **[RESULTS_TABLE.csv](RESULTS_TABLE.csv)**。

---

## 1. 这个包是什么

这是一个**自包含的评测归档**，把目前做过的评测放在同一目录树里：

| 路径 | 内容 |
|---|---|
| `MASTER_RESULTS.md` | 一页式总览：主要结论、表格、限制、下一步 |
| `RESULTS_TABLE.csv` | 关键结果总表（含 Wilson 95% CI、gold hit、来源文件） |
| `manifest/RESULTS_INDEX.csv` | 逐个 JSONL 的结果索引（条件、行数、correct、accuracy） |
| `manifest/PLUGIN_RESULTS.csv` | 插件控制变量实验的关键指标 |
| `manifest/FILES.csv` | 原始评测包（2026-12-17 zip）的全部文件清单、大小、SHA256 |
| `manifest/SHA256SUMS.txt` | 原始评测包校验和（相对路径） |
| `reports/audit/` | 本次评测形成的全部审计/实验报告（按时间保留） |
| `reference/` | 评测卡、矩阵、案例卡、项目口径文档 |
| `results/m1_eval/` | LongMemEval 60 的 M1/M1+插件/Qwen/校准/偏好/时间诊断原始 JSONL 与 summary |
| `results/b1b2/` | B1/B2 原始结果：60 题最终 k 扫描、120 题确认、门控/held-out、早期 24/30 题 pilot、遥控遥测 |
| `results/plugin_ablation/` | 插件控制变量实验原始结果与 summary |
| `results/clonemem/` | CloneMem 100k 英文 3 个 persona 的 B2/M1 试点结果 |
| `scripts/` | 评测运行/分析脚本 |
| `repro/kernel/`（原包） | 被评测内核 `0.1.0-alpha` 的源码、测试、插件和 md 文档快照 —— **在本仓库中已并入根目录**，见 §1.1 |

### 1.1 在本仓库中的位置

本目录是 2026-12-17 评测结果包在「知忆与群像」仓库中的完整归档。原包的 `repro/kernel/` 与仓库主线代码合并，不再重复存放第二份：

| 评测包原路径 | 本仓库位置 |
|---|---|
| `repro/kernel/src/cogmem/` | [`src/cogmem/`](../../src/cogmem/)（唯一权威内核；含评测后的 session 追踪字段与英文解析层 `memory/peak_end.py`） |
| `repro/kernel/tests/` | [`tests/`](../../tests/)（含 `test_bilingual_parsing.py`） |
| `repro/kernel/plugins/` | [`plugins/`](../../plugins/)（`motivated_reasoning/`、`suppression_rebound/`、`social_influence/`，另有 `experimental/` 与 `plugin_template/`） |
| `repro/kernel/docs/` | [`docs/cogmem/`](../../docs/cogmem/) |
| `repro/kernel/configs/default.toml` | [`configs/default.toml`](../../configs/default.toml) |
| `repro/kernel/pyproject.toml` | [`pyproject.toml`](../../pyproject.toml) |

两处与原始 zip 的差异（2026-12-31 归档时）：

1. **遥测大文件未纳入**：`results/b1b2/telem_24.jsonl`、`telem_smoke.jsonl`、`telem_bge.jsonl`（各约 10 MB，共 30 MB，为早期检索遥测）不放进 git；`EXPERIMENT_LOG.md`、`manifest/RESULTS_INDEX.csv` 中对它们的引用保留为历史记录。
2. 因此 `manifest/FILES.csv`、`manifest/SHA256SUMS.txt` 对应的是**原始 2026-12-17 zip**（含 `repro/` 与上述遥测文件），与当前仓库文件不再逐一对应；`RESULTS_TABLE.csv` 中引用的 `results/...` 路径均在本目录内且有效。

---

## 2. 先看什么

1. **主要结论 / 表格**：`MASTER_RESULTS.md`
2. **偏好题的 confirmation 定位与校准结果**：
   `reports/audit/Qwen校准-M1检索权重-2026-12-15.md`
3. **Qwen 对比与 M1 为什么没吃到 Qwen 红利**：
   `reports/audit/Qwen嵌入复测-2026-12-15.md`
4. **temporal 的 gold miss 与检索项拆分**：
   `reports/audit/M1-temporal诊断-2026-12-15.md`
5. **英文解析层/插件触发**：
   `reports/audit/双语解析层与插件-2026-12-15.md`
6. **CloneMem 外部数据集试点**：
   `reports/audit/CloneMem试点-2026-12-15.md`
7. **插件合成场景控制变量**：
   `reports/audit/插件控制变量实验-2026-12-14.md`

---

## 3. 口径与重要说明

- **LongMemEval 60**：从 `longmemeval_s_cleaned.json` 分层抽样，6 类 × 10 题，seed=13；B1/B2/M1 共用同一 answer prompt 与同一个 DeepSeek judge（LLM judge v2）。
- **B1** = 完整上下文；**B2** = 纯 embedding 检索 top-k；**M1** = 内核记忆/情绪/信念/检索系统。
- **时间口径**：M1 检索的 `now = max(question_date, 该题最晚 session 时间)`；如不修，`valid_at` 会把 gold 当未来记忆过滤。最终 M1 结果使用 `m1_60_timefix.jsonl`。
- **M1 旧版 vs 英文解析版**：
  - `m1_60_timefix.jsonl` = 时间修正、未加英文词典（旧版）；
  - `m1_en_60.jsonl` = 加入英文词典后的裸核；
  - 两者不能混着引用，详见报告。
- **Qwen 校准**：`lambda_confirmation=0` 是在同批 preference 10 题上定位出来的，随后在 60 题上验证；**有选择偏差**，优先看作“Qwen + LongMemEval 的评估 override”，不是永久内核默认。
- **B2 Qwen 是最强单条件**：44/60（73.3%）；M1 Qwen 校准后 41/60（68.3%），比 B2 低 3 题、p=0.375，属于“略微不如、不显著”。
- **CloneMem 是试点，不是完整基准**：只跑了 100k 版英文 3 个 persona、186 题；M1 只用默认检索，尚未跑 `m1_noconf`；结果里 M1 没有体现优势，详见报告。
- **插件**：MR 在 LongMemEval 上有触发、但无可测收益；SR/SI 因缺标签在 LongMemEval 上是 no-op；三者在各自合成场景下有效。详见插件控制变量报告。
- **未包含**：LongMemEval/CloneMem 原始数据集、embedding 缓存、API key、内核 `runs/`（大型实验产物）和图片文件。数据集获取方式见 `reference/datasets.md`（包内也放了评测卡）。
- **已知报告更正**：`Qwen嵌入复测` 中“权重是在 BGE 384 下捏出来的”已更正为“手调默认值；早期权重敏感性实验用 Qwen3.7 1024 和合成任务”。本包保留更正后的版本。

---

## 4. 复现提示

脚本都在 `scripts/` 下；原始路径按项目根目录写成为绝对路径，复用时改环境。评测时使用的内核即本仓库根目录的 [`src/cogmem/`](../../src/cogmem/)（安装：`pip install -e .` 或 `PYTHONPATH=src`）：

- **LongMemEval B1/B2**：`scripts/b1b2/`
  - 输入数据原在 `nlp-cogmem/code/b1b2/data/longmemeval_s_cleaned.json`（266 MB，未放进本包）；
  - 早期门控/120 题脚本：`run_gate.py`、`confirm120.py`、`heldout.py`；
  - 60 题 B2 k 扫描：`ksweep.py`、`ksweep2.py`（`outputs/ksweep*/`）。
- **M1 / Qwen / 校准 / 临时诊断**：`scripts/m1_eval/`
  - `run_m1_en60.py`、`run_m1_plugins.py`、`run_b2_qwen.py`、`run_m1_qwen_calib.py`、`compare_qwen.py`、`qwen_pref_components.py`；
  - 环境变量：`COGMEM_EMBED_BASE`、`COGMEM_EMBED_MODEL`、`COGMEM_EMBED_KEY`、`M1_EMBED`、`M1_RETRIEVAL_UPDATES`。
- **CloneMem**：`scripts/clonemem_pilot/run_clonemem.py`
  - 需要 CloneMem 数据在 `external/CloneMemBench-main/data/releases/100k/`；
  - `CLONEMEM_CONDITIONS=b2,m1`，`CLONEMEM_LIMIT=0`。
- **插件控制变量**：`scripts/plugin_ablation/run_ablation.py`。

原始结果文件的行数、条件、accuracy 已写入 `manifest/RESULTS_INDEX.csv`；全包文件哈希见 `manifest/FILES.csv` 与 `manifest/SHA256SUMS.txt`。

---

## 5. 现阶段一句话结论

> **M1 已完整接入 B1/B2 评测链路，能与 B2 同档竞争，但还没有显著赢过 B2；Qwen 下最强的是 B2（73.3%），M1 校准后 68.3%。** 机制侧真正需要继续做的是：把检索打分校准到别的 embedding/任务、给 MR/SR/SI 找到能触发的评测、以及对 CloneMem 这类“情绪/观点随时间变化”的数据做更完整的对照。
