# 知忆插件（plugins/）

> **Kernel 式开发**：主循环固定（事件 → 评价 → 检索 → 生成 → 回写），现象插件不修改内核文件，只通过 6 个 stage hook 接入：
> `pre_appraisal` · `post_retrieval` · `pre_encode` · `pre_belief` · `post_turn` · `post_episode`。
> 空 hook 不改变 snapshot hash；`plugin_state` 进入 snapshot；插件不能直接改 kernel state / personality / store；每个插件独立开关、可做对照消融。
> 设计约定与开发步骤见 [docs/cogmem/PLUGIN_DEVELOPER_GUIDE.md](../docs/cogmem/PLUGIN_DEVELOPER_GUIDE.md) 与 [docs/cogmem/KERNEL.md](../docs/cogmem/KERNEL.md)。

## 三个核心插件

| 插件 | 目录 | 现象（认知心理学） | 接入 stage | 合成 / 控制场景结果 | 限制 |
|---|---|---|---|---|---|
| **MR · 动机性推理** | [`motivated_reasoning/`](motivated_reasoning/README.md) | 反向证据被折扣；冲突累积；过阈值后 reconsider；可选 EventMidpoint 情绪积分 | `pre_belief` + `post_turn`（+ 命题层 `motivated_reasoning.claims`） | 完整扩展：β 差值 −0.030041（阈值 −0.03）、顺应差 +2.333、20/20 seed 末轮信念更低 | β 仅超阈值约 **0.000041**，效果来自数值积分改动，**不能单独归因于「推理」**；未用独立人类数据验证；见 [CLAIM_ONLY.md](motivated_reasoning/CLAIM_ONLY.md)、[expected_signature.md](motivated_reasoning/expected_signature.md) |
| **SR · 压抑反弹** | [`suppression_rebound/`](suppression_rebound/README.md) | 「别想白熊」：被抑制的念头在之后更容易被想起，随负荷增强、随时间衰减 | `post_retrieval` + `post_turn` | 反跳率 off 0.188 → `on_dose1` 0.413 → `on_dose3` 0.600 → `on_load` 0.500；10/10 seed 正；`control` 0.163 无提升（特异性） | 基线本身不干净（需配对差）；`ablate_noload` 回到基线（当前参数下负荷项是必要条件，不能推广）；`on_lowload` 7/3/0 |
| **SI · 社会影响** | [`social_influence/`](social_influence/README.md) | 看到一批人对同一命题表态后，个体立场向群体多数移动（从众） | `post_turn`（只写 `plugin_state["social_influence"]`） | 初始立场 −0.4，8 人赞成 → 末轮 **+0.1189**；6 人赞成 −0.2793；5 人赞成 / 关闭敏感性 −0.4000；30/30 seed 内核 V/A 与五维信念不变 | 只看比例（1 人与 10 人一致压力相同）；强烈少数派无法说服多数；虚拟群体由脚本提供，未实现网络 / 转发 / 自然语言立场抽取 |

**共同口径**：三个插件的结果**只在合成 / 控制场景**下验证（内存 SQLite + 本地 MockLLM / 脚本化虚拟群体），用于机制回归与边界检查，**不是人类外部效度，也不是「插件已被外部验证」**。

在外部基准上（详见 [eval/cogmem/MASTER_RESULTS.md](../eval/cogmem/MASTER_RESULTS.md) §5、[双语解析层与插件报告](../eval/cogmem/reports/audit/双语解析层与插件-2026-12-15.md)）：

- **MR**：加入英文解析层后有触发（能改信念），但 LongMemEval 60 题上无可测收益 —— BGE 36 → 34（3 胜 / 1 负，p=.625），Qwen 39 → 38（1 胜 / 0 负，p=1.0），均不显著；
- **SR / SI**：LongMemEval 缺 `suppress:` 与 `si:v1` 标签，在这套基准上是 **no-op**（不是插件坏了，是触发条件不存在）；
- 英文解析层第一版偏宽：有证据 5,589/7,873 chunk（71.0%）、非零 valence 4,840/7,873（61.5%），`_looks_unfinished` 仍以裸 `?` 触发（86.2% chunk）。

## 其它

| 目录 | 说明 |
|---|---|
| [`plugin_template/`](plugin_template/README.md) | 新插件模板（`manifest.json` / `plugin.py` / `expected_signature.md` / `scenario.yaml` / `results.csv`），复制改名即可起一个新现象插件 |
| [`experimental/cross_session_reasoning/`](experimental/cross_session_reasoning/README.md) | 根目录原有的「跨会话推理」实验插件（`context.py` 的 `for_mode` + `plugin.py` 的 `register`，`tests/test_cross_session_plugin.py` 覆盖）。**不属于最终 PPT 的三个核心插件**，放在 `experimental/` 仅作存档；目录内 README 与交接说明的模块路径已改为 `plugins.experimental.cross_session_reasoning` |

## 怎么跑

在仓库根目录（同时包含 `src/` 与 `scripts/` 的那一层）：

```bash
pip install -r requirements.txt pytest
# 三插件测试（连同内核 tests 一起跑）
python -B -m pytest -p no:cacheprovider -q plugins
# 单独跑某个插件
python -B -m pytest -p no:cacheprovider -q plugins/motivated_reasoning/tests
python -B -m pytest -p no:cacheprovider -q plugins/suppression_rebound/tests
python -B -m pytest -p no:cacheprovider -q plugins/social_influence/tests

# 各插件自带演示 / 实验（离线；会重写各自 results.csv，MR 的 smoke 会重写 smoke.csv）
python -B -m plugins.motivated_reasoning
python -B -m plugins.motivated_reasoning.smoke .        # 参数为内核根目录（含 src/ 与 scripts/）
python -m plugins.suppression_rebound.run_experiment --seeds 10
python -B -m plugins.social_influence
python -B -m plugins.social_influence.run_experiment
```

- MR 的 `smoke.py` 动态加载 [`scripts/kernel_optional_mechanisms.py`](../scripts/kernel_optional_mechanisms.py)（即组员原来的 optional 机制实验脚本），保留其输入、种子与计数逻辑；原始 `results.csv` 保留不动，smoke 结果写 `smoke.csv`。
- 插件 README 里的 `$env:PYTHONPATH = 'D:\你的路径\...\src'` 是交接时的写法；本仓库里把 `PYTHONPATH` 指向仓库的 `src`（或直接 `pip install -e .`）即可，并在仓库根目录运行 `plugins.*` 模块。
- 依赖：Python 3.11+、numpy、pydantic、networkx；测试另需 pytest。
