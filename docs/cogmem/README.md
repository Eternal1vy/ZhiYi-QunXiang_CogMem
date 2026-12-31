# 知忆 / CogMem 文档索引

> 知忆是「知忆与群像」的**个体侧**：一个可运行、可消融、可复现的单 Agent 认知记忆内核。
> 三条轨道（记忆痕迹 / 精度门控信念 / V-A-U 情绪）耦合在一个固定主循环里，插件通过 stage hook 接入。
> 评测结果与限制见 [`eval/cogmem/MASTER_RESULTS.md`](../../eval/cogmem/MASTER_RESULTS.md)；仓库总入口见 [根 README](../../README.md)。

## 1. 一句话

> **三轨认知内核**：记忆以幂律变淡并随提取/反思重新激活（轨道 A）；信念是精度门控的贝叶斯式更新（轨道 B）；情绪是 V-A-U 随机微分（轨道 S）。检索把三轨接起来，插件只改「显式允许的 stage」。

代码在 [`src/cogmem/`](../../src/cogmem/)（唯一权威包，同时服务群像 `social/`）；测试在 [`tests/`](../../tests/)（22 个文件）；核心插件在 [`plugins/`](../../plugins/)。

## 2. 核心文档

| 文档 | 讲什么 |
|---|---|
| [KERNEL.md](KERNEL.md) | Kernel 主循环：与 `CoreAgent` 的区别、固定顺序（事件 → 评价 → 检索 → 生成 → 回写）、6 个 stage hook（`pre_appraisal / post_retrieval / pre_encode / pre_belief / post_turn / post_episode`）、`plugin_state`、空 hook 不改 snapshot hash、最小用法（文档写于 2026-12-10；`pre_belief` 等后续补入的 hook 以 `src/cogmem/kernel/types.py` 为准） |
| [KERNEL_MASTER_REPORT.md](KERNEL_MASTER_REPORT.md) | 知忆 Kernel 整体实验报告（内部机制验证 K1–K6 + P2，数据 `runs/kernel_causal/master.csv`，未随仓库） |
| [KERNEL_CAUSAL_RESULTS.md](KERNEL_CAUSAL_RESULTS.md) | Kernel 内部因果验证：K1、K2、K4、K5a、K6 通过；K3 部分通过；K5b 证明 R→B 只能靠插件。**仍无外部效度** |
| [KERNEL_FINAL_AUDIT.md](KERNEL_FINAL_AUDIT.md) | Kernel 最终审查：「可作为 alpha 研究内核交给组员；还不能作为稳定插件平台或已验证模型上线」 |
| [PLUGIN_DEVELOPER_GUIDE.md](PLUGIN_DEVELOPER_GUIDE.md) | 插件开发者指南：主循环固定、变更显式、执行可复现；`manifest.json` / hooks / `plugin_state` / 快照约定 |
| [MODEL_OVERVIEW.md](MODEL_OVERVIEW.md) | 模型总览：三个时间尺度、一个闭环（含图 `模型图_CogMem_记忆情感.png`；排版版 [MODEL_OVERVIEW_TYPESET.pdf](MODEL_OVERVIEW_TYPESET.pdf)） |
| [MODEL_PLAIN.md](MODEL_PLAIN.md) | 写给没接触过项目的人：谁影响谁的因果回路图（`模型图_机制耦合.png`），不是「像人」的证明 |
| [CURRENT_MODEL_SUMMARY.md](CURRENT_MODEL_SUMMARY.md) | 当前实现的一页总览 + 详细边界（2026-12-03 评估稿） |

配套（较早的设计与规划，保留原文）：

| 文档 | 讲什么 |
|---|---|
| [DESIGN.md](DESIGN.md) | 三轨统一架构的设计立场：时间尺度分离的耦合随机系统 |
| [ROADMAP.md](ROADMAP.md) | 研究路线复盘与下一步实验框架：可运行的机制实验室，不是舆论预测系统 |

## 3. 怎么跑

```bash
pip install -r requirements.txt          # numpy / pydantic / networkx（Python ≥ 3.11）
pip install pytest                       # 跑测试需要
PYTHONPATH=src python -m pytest -q       # 全量：tests/ + plugins/（pyproject 已配 pythonpath 与 testpaths）
PYTHONPATH=src python -m unittest discover -s tests -q   # 不用 pytest 时的等价入口
PYTHONPATH=src python -m cogmem doctor   # 环境自检
PYTHONPATH=src python -m cogmem demo     # 最小演示（会写 runs/cogmem.db）
```

- `cogmem exp --help` 列出 `src/cogmem/experiments/` 里的内部机制实验；这些实验的原始 CSV/JSON 面板（`runs/kernel_causal/`、`runs/experiments/` 等）**未随仓库**，需要时自行重跑生成。
- 三个核心插件与 `experimental/cross_session_reasoning` 的运行方式见 [`plugins/README.md`](../../plugins/README.md)。
- 旧文档中出现的 `tests/` 计数（如「110 passed」）是 2026-12-10 快照时的数字；合并评测包的 `test_bilingual_parsing.py` 与群像测试后，当前 `tests/` 为 116 个 unittest。

## 4. 外部评测（结果在 `eval/cogmem/`）

| 基准 | 关键数字 | 口径 |
|---|---|---|
| LongMemEval-s 60（seed 13） | B1 32/60 · B2 BGE k=10 37/60 · **B2 Qwen k=10 44/60** · M1 BGE k=10 39/60 · **M1 Qwen 校准 41/60** | M1 与 B2 同档（39 vs 37 p=.727；41 vs 44 p=.375），**尚未显著胜出** |
| CloneMem 100k 英文 3 persona 186 题 | **B2 Qwen 175/186（94.1%）** vs M1 Qwen 159/186（85.5%），p ≈ 0.00086 | 试点；**M1 暂时落后**，负结果 |
| 插件 | 只在合成 / 控制场景验证 | 不是人类外部效度；LongMemEval 上 MR 有触发无收益，SR/SI 缺标签 no-op |

完整表格、分题型、McNemar 检验与全部限制见 [eval/cogmem/MASTER_RESULTS.md](../../eval/cogmem/MASTER_RESULTS.md) 与 [eval/cogmem/README.md](../../eval/cogmem/README.md)；审计报告在 [`eval/cogmem/reports/audit/`](../../eval/cogmem/reports/audit/)。

## 5. 与群像的关系

- 群像的 `src/cogmem/social/` 复用本内核的信念 / 情绪 / 记忆原语，并共享同一个包 `cogmem`；群像文档见 [docs/social/README.md](../social/README.md)。
- 个体机制（MR / SR / SI）在群像主循环里**未启用**：群像的数值演化由 `social/` 自身规则 + 剧本包参数 + 随机种子决定，LLM 只接管离线台词文本层（见根 README「群像」节）。
- KERNEL 文档中「R→B 只能靠插件」（K5b）是两条线的接口假设：群像里个体信念对公开表达的反馈由社会层规则承担，不是插件。

## 6. 说明

- 本目录文档沿用原工作区时间与写法；其中引用的 `runs/...`、`data/...`、`nlp-cogmem/...` 等路径若在仓库内不存在，即表示该产物未纳入 git（大文件 / 原始数据 / 私有语料）。
- 若文档与 [eval/cogmem/MASTER_RESULTS.md](../../eval/cogmem/MASTER_RESULTS.md) 有出入，以 `MASTER_RESULTS.md` 与 `RESULTS_TABLE.csv` 的最终口径为准。
