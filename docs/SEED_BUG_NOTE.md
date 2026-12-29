# Seed 转发 bug 与旧多 seed 实验说明（2026-12-27）

## 问题

`scripts/run_smartwatch_p1.py` 的 `run()` 构造内核时：

```python
kernel = SocialKernel(groups, SocialConfig(seed=seed, ...), outlets=[...])
```

`SocialConfig.seed` 只被记录进结果行，不参与随机性；`SocialKernel` 自身还有一个独立的关键字参数 `seed`（默认 0），控制 `_rng`、初始 agent 状态与网络。漏传 `seed=seed` 导致无论外层 seed 是什么，模拟都按 seed 0 的随机流运行 → 同一配置下的 5 / 10 / 20 个 seed 产出完全相同的轨迹。

## 修复

`scripts/run_smartwatch_p1.py`: `SocialKernel(..., seed=seed)`。

- seed 0 逐位不变：demo treatment 复现 final .767744 / T50 5 / expressions 415 / trace 4173 → `demo_data.json`、`demo_*_rounds.json`、`log_driven.json` 等 seed 0 产物不受影响。
- 修复后 seeds 0/1/2 产生不同轨迹（2 轮验证 final .35120 / .34383 / .35263，expressions 15 / 16 / 13，trace 190 / 186 / 168）。
- 对照 B×6@.85 在真 seeds 0–4 下仍 5/5 cascade（final .741–.821，T50 .6 = 5 / 12 / 14 / 10 / 11）。

## 受影响的旧数据（修复前经 `run()` 生成，每个配置行跨 seed 数值完全相同）

`runs/social_eval/`：`ablation_50`、`b_dose`、`b_validation_20`、`coupling_selective`、`external_ignition`、`factor_experiment`、`full_pipeline_20`、`group_ignition_50`、`group_interventions`、`ignition`、`ignition_50`、`leader_control`、`media_repetition`、`micro_macro`、`peer_pressure_test`、`smartwatch_metrics`、`trust_experiment`（均为 `.json`）。

- 这些文件里每个配置的 seed 行除 `seed` 字段外指标全同 → 标称的「N seeds」实为 1 条 seed 0 轨迹。
- `random_control.json`、`random_validation_20.json` 例外：`seed_random_count` 用外层 seed 选随机成员，轨迹有差异，但内核随机流仍是 seed 0。
- **仍有效**：所有 seed 0 数值（demo 用的就是 seed 0）；只依赖 seed 0 的结论方向。
- **作废**：任何「n/n seeds」「跨 seed 均值 / 方差」「N seeds 稳定」声明。
- **未受影响**：`replay_*`（离线回放基于冻结快照，不经 `run()` 随机流）；`demo_*`（seed 0）；`llm_voice_text.json`；kernel 侧 `python -m cogmem exp ...` 实验（不走本脚本）。

## 已用真 seeds 重跑 / 新增（2026-12-27，2026-12-28 巩固批扩到 20 seeds）

| 文件 | 内容 | 说明 |
|---|---|---|
| `event_sequence_ignition.json` | 160 runs（8 arms × 5 seeds + 6 arms × 20 seeds） | 新：事件序列点火 k1–k20 + seed_B6 对照 + seq_cred90_k8/k10 单来源高可信对照（见 `EVENT_SEQUENCE_IGNITION.md`）；2026-12-28 巩固批：seq_k6/k8/k10/k20 与 seq_cred90_k8/k10 扩到 seeds 0–19，seeds 0–4 与 5-seed 版逐字段一致 |
| `multisource_sequence.json` | 130 runs（alt_k2/4 × 5 seeds + 6 arms × 20 seeds） | 新：多来源交替覆盖序列 alt_k2–k10 与同可信度对照 samecred_k6/k8/k10（见 `EVENT_SEQUENCE_IGNITION.md` §8）；2026-12-28 巩固批：alt_k6/k8/k10、samecred_k6/k8/k10 扩到 seeds 0–19，seeds 0–4 与 5-seed 版逐字段一致 |
| `event_sequence_k10_seed0_demo_eval.json` | 1 run（seq_k10 seed 0，带快照） | 新：k10 demo 采纳评估（见 `EVENT_SEQUENCE_IGNITION.md` §7） |
| `external_ignition.json` | 20 runs（4 modes × 5 seeds） | 重跑（修 bug 后） |
| `media_repetition.json` | 20 runs（4 repeats × 5 seeds） | 重跑（修 bug 后，selective 0 / coupling 0 旧配置） |
| `coupling_selective.json` | 80 runs（4 cells × 20 seeds） | 重跑（修 bug 后）：coupling × selective 2×2，B×6@.85 在 4 格都有（2026-12-27 先 seeds 0–4，同日扩到 seeds 0–19；seeds 0–4 与 5-seed 版逐字段一致；见 `MICRO_MACRO_COUPLING.md` §7） |

未重跑：`ablation_50`、`b_dose`、`b_validation_20`、`factor_experiment`、`full_pipeline_20`、`group_*`、`ignition`、`ignition_50`、`leader_control`、`micro_macro`、`peer_pressure_test`、`trust_experiment`、`smartwatch_metrics`。对应脚本已可（修 bug 后）重跑，输出会覆盖旧 JSON；在重跑前它们的多 seed 数字按上面口径处理。

## 相关 docs

受影响并已加注的旧 docs：`ABLATION_50.md`、`CASCADE_REPRODUCIBLE.md`、`EXPOSURE_CALIBRATION.md`、`EXTERNAL_IGNITION.md`、`FACTOR_EXPERIMENT.md`、`FULL_PIPELINE.md`、`IGNITION_50.md`、`MECHANISM_RESULTS.md`、`MICRO_MACRO_COUPLING.md`、`POST_FIX_RESULTS.md`、`SOCIAL_EVALUATION_P1.md`。
