# 实验记录（评测侧）

> 目的：让读者知道每个阶段产出了什么、哪些是主结果、哪些是过渡实验。详细数字见 `MASTER_RESULTS.md`。

| 时间（约） | 阶段 | 产出 / 文件 |
|---|---|---|
| 2026-12-02 — 12-13 | 评测口径、证据审计、早期 B1/B2 pilot、k/截断/门控探索 | `audit/` 早期文档；`results/b1b2/qa_*`、`r*`、`s_*`、`real_*`、`gate_tau*`、`heldout/`、`confirm120/`、`telem_*` |
| 2026-12-14 | 插件合成场景控制变量；M1 首次接入 LongMemEval 60 | `reports/audit/插件控制变量实验-2026-12-14.md`；`reports/audit/M1接入-60题结果-2026-12-14.md`；`results/m1_eval/m1_60.jsonl`、`b1_full_60.jsonl` |
| 2026-12-15（上午） | M1 temporal gold miss 诊断；时间口径修复 | `reports/audit/M1-temporal诊断-2026-12-15.md`；`results/m1_eval/m1_60_timefix.jsonl`、`temporal_10.jsonl` |
| 2026-12-15（上午） | 双语解析层（英文词典 + user 轮解析）；插件复测 | `reports/audit/双语解析层与插件-2026-12-15.md`；`results/m1_eval/m1_en_60.jsonl`、`m1_mr_60.jsonl` |
| 2026-12-15（下午） | Qwen `text-embedding-v4` 复测；偏好题 relevance-only；MR | `reports/audit/Qwen嵌入复测-2026-12-15.md`；`results/m1_eval/b2_qwen_k10.jsonl`、`m1_en_60_qwen.jsonl`、`m1_mr_60_qwen.jsonl`、`m1_qwen_pref_relevance.jsonl` |
| 2026-12-15（下午） | Qwen 偏好题逐项关闭；`λ_confirmation=0` 校准，全 60 题验证 | `reports/audit/Qwen校准-M1检索权重-2026-12-15.md`；`results/m1_eval/m1_qwen_pref_components.jsonl`、`m1_en_60_qwen_noconf.jsonl` |
| 2026-12-15（傍晚） | 外部数据集检索与 CloneMem 100k 试点 | `reports/audit/CloneMem试点-2026-12-15.md`；`results/clonemem/`；`external/CloneMemBench-main/` |
| 2026-12-17 | 本结果包整合 | `README.md`、`MASTER_RESULTS.md`、`RESULTS_TABLE.csv`、`manifest/`、zip |

## 实验之间的关系（避免误读）

- **主表是 60 题**；120 题确认集、30/30 held-out、24 题 gate pilot 是历史/补充实验，未并入主表结论。
- **M1 旧版、英文词典版、Qwen 版、校准版是四个不同阶段**，比较时只和同阶段/同 embedding 的 B2 比。
- **`m1_60.jsonl` 是时间修正前版本**，最终版看 `m1_60_timefix.jsonl`；`m1_en_60*` 是在时间修正之后、加了英文词典的版本。
- **插件控制变量（合成）**和 **LongMemEval 上插件（MR/SR/SI）**是两套实验；前者的“有效”不能直接搬到后者。
- **CloneMem 是独立试点**，使用 M1 默认检索，不代表 LongMemEval 的校准配置已经迁移。
