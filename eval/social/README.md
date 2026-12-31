# 群像外部测评：PHEME / RumourEval SDQC 分布对齐

> 归档日期：2026-12-31。
> 结果文件：[`runs/social_eval/pheme_alignment_demo50.json`](../../runs/social_eval/pheme_alignment_demo50.json)（50-agent，主口径）；
> [`runs/social_eval/pheme_alignment.json`](../../runs/social_eval/pheme_alignment.json)（25-agent 旧校准，legacy，见 [eval/legacy/README.md](../legacy/README.md)）。
> 脚本：[`scripts/run_pheme_sdqc_alignment_demo50.py`](../../scripts/run_pheme_sdqc_alignment_demo50.py)。

## 1. 做了什么

把 50-agent / 30-round 的 Unity 演示臂（seed 0）里**公开发言**（`visibility ∈ {public, media, post}`）的 SDQC 表达标签分布，和真实谣言推文数据集 PHEME/RumourEval 2019 的 SDQC 标签分布做对照，用 JS divergence（越低越接近）衡量。

- **参考分布**：RumourEval 2019 train-key subtask A（english，twitter-english only），n = 4519（Support 910 / Deny 344 / Query 358 / Comment 2907）。
- **群像四臂**（Unity demo 臂，seed 0，50 agents，30 轮）：
  - `baseline`：无 B 组种子，`selective_exposure=0`；
  - `treatment`：B 组合成点火 + `selective_exposure=1`；
  - `debunk`（`measures_debunk`）：事后澄清条件；
  - `prebunk`（`measures_prebunk`）：事前接种条件。
- SDQC 标签由 `SocialKernel` 的公开表达规则按 agent 状态给出（`copy.sdqc` 阈值），文本为模板台词。

## 2. 结果（`pheme_alignment_demo50.json`）

| 臂 | n（公开发言） | Support | Deny | Query | Comment | JS divergence |
|---|---:|---:|---:|---:|---:|---:|
| **PHEME 参考** | 4519 | .2014 | .0761 | .0792 | .6433 | — |
| baseline | 169 | .0059 | .2959 | .0059 | .6923 | .16199 |
| **treatment** | 131 | .1603 | .0229 | .0076 | .8092 | **.044195** |
| debunk | 129 | .3101 | .1705 | .0078 | .5116 | .051829 |
| prebunk | 165 | .2242 | .4000 | .0061 | .3697 | .14142 |

分阶段 JS（early 1–2 轮 / mid 3–4 轮 / late 5+ 轮）：

| 臂 | early | mid | late |
|---|---:|---:|---:|
| baseline | .0899 | .1080 | .2128 |
| treatment | .0731 | .0467 | .0689 |
| debunk | .0381 | .0525 | .0750 |
| prebunk | .0632 | .0980 | .1715 |

## 3. 怎么读（口径与限制）

- **只做 SDQC 分布对齐，不是分类准确率**：PHEME 在这里只提供标签分布的参照，没有拿推文做逐条分类，也没有人类评分或真实事件轨迹对照，**不能**据此说「群像模型判断谣言准确」。
- **treatment 的 JS 0.0442 是四臂最低**，但仍有明显结构差异：Comment 偏高（80.9% vs 64.3%，**+16.6 pp**），Support 略低（.160 vs .201），Query 明显偏低（.008 vs .079），Deny 偏低（.023 vs .076）。
- **四臂不是单一变量对照**：baseline 与其余三臂在种子 / 选择性接触上不同（见 §1），所以 JS 的差别说明「这组演示配置下表达分布更接近 PHEME」，不能直接归因于某个机制。
- **标签是指标构造的一部分**：SDQC 标签由规则阈值给出、文本为模板，分布对齐程度部分反映的是规则设计；真实 LLM 台词（2026-12-31 落地）**不改变** SDQC 标签与任何数值。
- 样本量小（每臂 129–169 条公开表达，单 seed），分阶段数字波动大，仅作参考。

## 4. 重跑说明

```bash
PYTHONPATH=src python scripts/run_pheme_sdqc_alignment_demo50.py
# 读取 runs/social_eval/pheme_alignment.json（参考分布）
# 读取 unity_viewer/Assets/StreamingAssets/demo_{baseline,treatment,measures_debunk,measures_prebunk}_rounds.json
# 写出 runs/social_eval/pheme_alignment_demo50.json
```

四个演示臂的逐轮快照每个 **39–43 MB**（另有 takedown 臂 17 MB），**未纳入仓库**；重跑前需把它们放回 `unity_viewer/Assets/StreamingAssets/`（原工作区 `runs/social_eval/demo_*_rounds.json`）。仓库只附带脚本、结果 JSON 与 8 个库场景快照（`unity_viewer/Assets/StreamingAssets/scenarios/`）。
