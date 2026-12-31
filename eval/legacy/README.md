# 旧口径 / 遗留档案（eval/legacy/）

> 这里记录**不属于主结果**的旧口径材料，避免和主结果混引。

## 1. 25-agent PHEME 对齐校准（legacy）

- 文件：[`runs/social_eval/pheme_alignment.json`](../../runs/social_eval/pheme_alignment.json)（2026-12-16 08:25）。
- 性质：`scripts/run_pheme_sdqc_alignment_demo50.py` 的 docstring 称其为 **25-agent / 20-round calibration run**；它同时被 50-agent 脚本当作 PHEME 参考分布 + 旧结果读取（`pheme_reference` 字段）。
- 文件内数字（seed 0 / pooled）：

| 条件 | n（seed0） | n（pooled） | Support | Deny | Query | Comment | JS（overall） |
|---|---:|---:|---:|---:|---:|---:|---:|
| none | 41 | 205 | .0244 | .1707 | .0244 | .7805 | .086336 |
| debunk | 45 | 225 | .0222 | .1556 | .0222 | .8000 | .088009 |
| prebunk | 48 | 240 | .0208 | .1458 | .0208 | .8125 | .089476 |

- 口径提醒：
  - `docs/MULTIAGENT_SOCIETY_SUMMARY.md` §4.5 的同一行写的是另一批旧运行的数字（none .116 n=160 / debunk .084 n=215 / prebunk .092 n=235），与随仓库的 JSON 不一致；两者都是 legacy 校准，**只作背景，不用于任何结论**。主结果只看 50-agent 的 [`pheme_alignment_demo50.json`](../social/README.md)。
  - 该文件属于 seed 转发 bug 修复前 `run()` 多 seed 循环的遗留（`docs/MULTIAGENT_SOCIETY_SUMMARY.md` §4.5 注），按 `SEED_BUG_NOTE.md` 口径 **seed 0 行有效，多 seed 声明作废**。

## 2. 其它伪 seed / 早期实验

seed 转发 bug 修复前（2026-12-27 前）的伪 seed 多 seed 实验（`b_dose.json`、`ablation_50.json`、`micro_macro.json`、`factor_experiment.json`、`full_pipeline_20.json` 等）只保留在原工作区 `runs/social_eval/`，**未纳入本仓库**；说明见 [docs/SEED_BUG_NOTE.md](../../docs/SEED_BUG_NOTE.md)。仓库内 `runs/social_eval/` 只放修复后（真 seeds 0–19）的汇总 JSON、台词冻结层与两份 PHEME 对齐结果。
