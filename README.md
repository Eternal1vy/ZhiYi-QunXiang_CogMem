# 知忆与群像 · CogMem 认知内核与 50 智能体社会模拟

> **个体认知记忆内核 × 50 智能体社会模拟 × Unity 观测台 × 外部基准评测**
>
> 知忆 / CogMem：三轨认知记忆内核（记忆痕迹 · 精度门控信念 · V-A-U 情绪）、Kernel 式插件开发、MR / SR / SI 三个插件、LongMemEval / CloneMem 外部评测。
> 群像 / Smartwatch Society：50 个智能体 · 5 类群体 · 3 家媒体 · 8 个内置场景 · Unity 回放 / 观测 / 编辑 / 剧本 / 场景 / 导演六模式 · PHEME/RumourEval SDQC 对齐。

**当前定位：机制平台 + 可复现实验 + 可解释可视化** —— 个体机制有所得也有边界，群像模型能做传播但外部效度仍有限。M1 与 B2 同档、尚未显著胜出；CloneMem 试点上 M1 暂时落后；三个插件只在合成 / 控制场景验证；PHEME 只做 SDQC 分布对齐，不是分类准确率。详见 [局限与未完成](#局限与未完成)。

![回放：第 1 镜 · 私下转述（DeepSeek 台词）](docs/screenshots/01_film_llm.png)

仓库名沿用 `smartwatch-society`（最初为群像草案建仓），内容已扩充为**双主线 monorepo**：只有一份权威 `src/cogmem/`，同时服务知忆内核与群像社会层；群像长 README 迁到 [docs/social/README.md](docs/social/README.md)。

---

## 当前状态（2026-12-31）

| 线 | 状态 |
|---|---|
| **群像引擎** | `src/cogmem/social/` + `scripts/scenario_runner.py`：50 agents / 5 组 / 3 出口 / 30 轮固定主循环；与剧情完全解耦（剧本包 `scenarios/packs/*.json` + 事实脚本 `scenarios/*.json`；内置 `smartwatch_privacy` 与最小示例 `example_rumor`） |
| **群像台词** | 8 个内置场景全部真实 DeepSeek 台词：**2,861 条模型台词 + 96 条剧本原文，0 失败**（2026-12-31）。台词只接管离线文本层，不改变任何数值（`events / shots / rounds` 与模板版逐字节一致） |
| **Unity 观测台** | 六模式：回放 / 观测 / 编辑（沙盒 A/B）/ 剧本 / 场景 / 导演；后台重跑 + F2 刷新；`--capture` 43 帧与 6 个 smoke 夹具为验收手段。Windows 包 `dist/SmartwatchSociety-win64.zip` 随 [Releases v0.1.0](https://github.com/Eternal1vy/ZhiYi-QunXiang_CogMem/releases/tag/v0.1.0) 发布（`dist/` 不入 git） |
| **群像实验** | 修复 seed 转发 bug（2026-12-27）后的真 seeds 汇总在 `runs/social_eval/*.json`；PHEME/RumourEval 50-agent 对齐在 `runs/social_eval/pheme_alignment_demo50.json` |
| **知忆内核** | `src/cogmem/`：core / kernel / memory / retrieval / affect / agent / schema（Kernel 主循环 + 6 个 stage hook + `plugin_state` + registry + snapshot/restore）+ `corpus/` + `experiments/`；`configs/default.toml`；`python -m cogmem doctor / demo / exp` |
| **知忆插件** | 三个核心插件 `plugins/{motivated_reasoning,suppression_rebound,social_influence}/`（代码 + README + 测试 + 结果）；`plugin_template/`；`experimental/cross_session_reasoning/`（非核心） |
| **知忆评测** | LongMemEval-s 60 与 CloneMem 100k 186 题（试点）结果、逐条件 JSONL、审计报告与脚本归档在 [`eval/cogmem/`](eval/cogmem/README.md)；权威总表 [MASTER_RESULTS.md](eval/cogmem/MASTER_RESULTS.md) |
| **测试** | `tests/` 23 个文件（116 个 unittest）+ `plugins/` 50 项，`pytest` 共 166 项通过；CI `.github/workflows/ci.yml`（Python 3.11） |

---

## 快速开始

引擎需要 **Python ≥ 3.11**，运行时只依赖三个包（`pip install -r requirements.txt`：`numpy / pydantic / networkx`；跑测试另需 `pytest`；只有重新生成真实 LLM 台词时才需要 `httpx` 与 `COGMEM_LLM_API_KEY`）。

```bash
pip install -r requirements.txt pytest

# 测试：知忆内核 + 插件 + 群像社会层
PYTHONPATH=src python -m pytest -q
PYTHONPATH=src python -m unittest discover -s tests -q   # 不用 pytest 时的等价入口（116 项）

# 知忆内核自检 / 最小演示
PYTHONPATH=src python -m cogmem doctor
PYTHONPATH=src python -m cogmem demo
PYTHONPATH=src python -m cogmem exp --help            # 内部机制实验列表

# 群像：沙盒 runner 冒烟（只打印配置，不跑模拟）
PYTHONPATH=src python scripts/sandbox_runner.py --base seq_k8 --print-config

# 群像：一次真实重跑（默认 30 轮 × 50 人，约 2–3 分钟）→ runs/sandbox/scenario_custom_seq_k8_s12.json
PYTHONPATH=src python scripts/sandbox_runner.py --base seq_k8 \
    --set media_repetition=12 --set groups.D.count=20 --set groups.D.initial_belief=0.35

# 最小示例剧本包（未注册的 example_rumor：12 轮约 20 秒）
PYTHONPATH=src python scripts/sandbox_runner.py --base example_rumor --print-config
PYTHONPATH=src python scripts/sandbox_runner.py --base example_rumor \
    --set rounds=12 --set news_repeat=6 --set second_source_rounds=6 --set seed=1 --id example_rumor_s1
```

Windows PowerShell 把 `PYTHONPATH=src` 写成 `$env:PYTHONPATH = "src"`。也可以 `pip install -e .` 安装 `cogmem` 包。

**观测台（Windows）**：到 Releases 下载 `SmartwatchSociety-win64.zip` 解压后双击 `启动.bat`（浏览 8 个场景、六种模式、回放 / 观测不需要 Python；只有「重跑 / 运行此配置 / 试跑」才调用本地 Python 引擎）。从源码构建（Unity 2022.3.62f3c1）：

```bash
Unity -batchmode -quit -projectPath unity_viewer -executeMethod LogDrivenBuild.BuildPlayer -logFile unity_viewer/build.log
# 产物：unity_viewer/Build/SmartwatchLogDriven.exe；验收夹具见 unity_viewer/README.md
```

> `runs/cogmem.db`、`runs/sandbox/*`（除随仓库的示例与台词层）等是本地产物，已被 `.gitignore` 忽略。

---

## 群像 / Smartwatch Society

> 完整说明（三层架构、50 人大纲、六模式细节、8 场景页签、按键、台词生成、剧本包新建六步、全部实验口径）见 **[docs/social/README.md](docs/social/README.md)**；本仓库另有 [SCENARIO_PACK_GUIDE.md](docs/SCENARIO_PACK_GUIDE.md)（新建剧本包）、[SCENARIO_CONSOLE.md](docs/SCENARIO_CONSOLE.md)（观测台实现与验证）、[MULTIAGENT_SOCIETY_SUMMARY.md](docs/MULTIAGENT_SOCIETY_SUMMARY.md)（总汇总）。

### 是什么

默认剧本是「智能手表隐私传闻」（claim：「智能手表在监听用户，健康数据可能泄露个人身份。」）。引擎与剧情完全解耦，分三层：

| 层 | 位置 | 内容 |
|---|---|---|
| 引擎 | `src/cogmem/social/` + `scripts/scenario_runner.py` | 通用推演：个体信念 / 信任 / 情绪更新、群体规范、媒体议程、选择性接触、行为开关，**不含任何剧情字面量** |
| 剧本包 + 事实脚本 | `scenarios/packs/<pack_id>.json` + `scenarios/<script>.json` | 一个故事的设定 + 固定事件流；内置 `smartwatch_privacy` 与示例 `example_rumor` |
| 观测台 | `unity_viewer/`（C#，Unity 2022.3） | 回放 / 观测 / 编辑（沙盒）/ 剧本 / 场景 / 导演六模式 + 后台重跑 |

- **50 agents / 5 groups**：A 工程师 ×6（可信 .85 / 触达 .20 / 发言 .40）、B 科技记者 ×6（.55 / .85 / .90）、C 公司公关 ×4（.45 / .90 / .80）、D 重度用户 ×28（.40 / .10 / .30，只有他们会「关闭健康数据上传」）、E 行业分析师 ×6（.85 / .40 / .50）。
- **3 家媒体出口**：科技日报 `tech_daily` / 公司公告 `company_blog` / 独立实验室 `independent_lab`；组内 / 组间信任网络、群体规范、媒体议程、公开表达类型（SDQC：Support / Deny / Query / Comment）、私下转发、**选择性接触**与**微观·宏观耦合**。
- **固定主循环**（每轮顺序不变，随机只来自种子）：消息投递 → 场景事件 → 媒体重复 / 多来源报道 → 沙盒干预 → 群体规范 → 行为策略 → 私下转发排队 → 公开表达 → 快照。**台词文本不影响任何数值。**
- **判定**：T50 .6 = 全体中 `belief ≥ 0.6` 的占比首次过半的轮次；有 T50 即「扩散级联」。

### 六种 Unity 模式

**回放**（导演规则挑 13–20 个镜头）· **观测**（任选一轮 × 任选一人：50 人名册 / Detail / 本轮动态）· **编辑（沙盒）**（参数 + 消息时间表发布 / 撤回干预 + A/B 结果对比，「运行此配置」真实重跑）· **剧本**（编辑剧本包本体 + 事实脚本，另存为新包前自动 `--print-config` 体检，试跑）· **场景**（四场馆按身份演出：会议室 / 办公室 / 街道 / 住宅）· **导演**（八幕固定桥段，第 3 幕三选项数据驱动）。界面文案去代码化、标签跟着场景 JSON 的 `meta` 走。截图见 [docs/screenshots/](docs/screenshots/)；按键、场景 JSON 结构与夹具见 [unity_viewer/README.md](unity_viewer/README.md)。

### 8 个内置场景（键 1–8；全部真实 DeepSeek 台词）

| # | id | 页签 | 配置（seed 0，30 轮，50 人） | 20-seed 结果 |
|---:|---|---|---|---|
| 1 | `seed_b6` | 6名记者·全扩散 | B 组 6 人 @ 0.85（demo treatment），409 条模型台词 + 5 条原文 | 5/5 · .771 · 20-seed 20/20 · .749 |
| 2 | `seq_k1` | 单次·不扩散 | e03 只在 R1 发布 | 0/5 · .008 |
| 3 | `seq_k8` | 8轮·约半数扩散 | e03 重复 R1–R8 | 9/20 · .499 · T50 8.33 |
| 4 | `seq_k10` | 10轮·近乎全扩散 | e03 重复 R1–R10 | 19/20 · .645 · T50 8.89 |
| 5 | `seq_k20` | 20轮·全部扩散 | e03 重复 R1–R20 | 20/20 · .776 · T50 8.95 |
| 6 | `seq_cred90_k8` | 8轮·高可信全扩散 | e03（cred .90）重复 R1–R8 | 20/20 · .719 · T50 5.25 |
| 7 | `alt_k8` | 双源·复核全扩散 | 奇轮 e03 + 偶轮 `independent_lab`（.90） | 20/20 · .678 · T50 6.30 |
| 8 | `samecred_k8` | 双源·同可信半数扩散 | 同上，第二来源 cred .55 | 11/20 · .553 · T50 9.27 |

### 真实 DeepSeek 台词（只接管离线文本层）

`scripts/realize_scenario_voice.py` 给任意场景生成台词文本层：prompt v2.1（`system_sha256 aad6d123dc22468d`），只改目标消息的 `text` / `text_source = "llm"`；**机制、轨迹、实验数字与模板版完全一致**。`seed_b6` 的 409 条在冻结层 `runs/social_eval/llm_voice_text.json`，其余 7 个场景 2,452 条原位应用到库场景，层文件 `runs/sandbox/voice_<scenarioId>.json` 随仓库附带。沙盒重跑出的新场景默认是模板台词，跑一遍脚本（需 `httpx` 与 `COGMEM_LLM_API_KEY`，key 只从环境变量读取）即可换成模型台词。

### 群像实验（真 seeds；`runs/social_eval/*.json`）

**① 点火剂量**（同一篇报道 e03 连续发 k 轮；20 seeds，k1–k4 为 5 seeds）

| 场景 | 扩散率 | 终局信念 | T50 .6 |
|---|---|---:|---:|
| `seq_k1` | 0/5 | .008 | — |
| `seq_k6` | 0/20 | .326（双峰） | — |
| `seq_k8` | 9/20 | .499 | 8.33 |
| `seq_k10` | 19/20 | .645 | 8.89 |
| `seq_k20` | 20/20 | .776 | 8.95 |

→ 传闻不是一次就信：同一故事重复到临界轮数才跨越群体阈值，过线后 T50 稳定在 8–9 轮。

**② 可信度与第二来源**（20 seeds）：`seq_k8` 9/20 .499 → `seq_cred90_k8`（e03 cred .90）**20/20** .719 T50 5.25 → `alt_k8` 20/20 .678 T50 6.30 → `samecred_k8`（第二来源 .55）11/20 .553 T50 9.27。
→ 多来源的优势**等于可信度剂量效应**（.90 的第二来源把 k8 拉到 20/20，换成 .55 就回到 ≈ 单来源）。

**③ 机制 2×2：选择性接触 × 微观·宏观耦合**（B×6 种子，20 seeds / 格）

| | selective 0 | selective 1 |
|---|---|---|
| **coupling 0** | 5/20（25%）· .293 | **20/20** · .775 |
| **coupling 1** | 4/20（20%）· .126 | **20/20** · .749 |

→ 选择性接触是主因（开 → 40/40；关 → 9/40 = 22.5%），耦合是二阶效应。

**④ 单次外部事件**（5 seeds）：高可信媒体 / 低可信传言 / 公司 consent 警告 → 全部 0/5（终局 .012–.027）。

> 口径：以上均为修复 seed 转发 bug（2026-12-27，见 [docs/SEED_BUG_NOTE.md](docs/SEED_BUG_NOTE.md)）后的结果；早期伪 seed 实验（`b_dose`、`ablation_50` 等）未纳入仓库、不作结论。参数多为合成 / 代理校准，外部效度有限。PHEME 对齐见[外部评测结果](#外部评测结果)。

---

## 知忆 / CogMem

> 文档索引：[docs/cogmem/README.md](docs/cogmem/README.md)；结果总表：[eval/cogmem/MASTER_RESULTS.md](eval/cogmem/MASTER_RESULTS.md)；插件：[plugins/README.md](plugins/README.md)。

### 三轨内核（`src/cogmem/`）

| 层 | 模块 | 讲什么 |
|---|---|---|
| 轨道 A · 慢 / 离散 | `memory/` | 记忆痕迹幂律衰减，被提取 / 反思脉冲重新激活；峰终编码；`SQLiteStore` |
| 轨道 B · 更慢 / 参数化 | `schema/` | 信念是精度门控的贝叶斯式更新（五维信念图式、冲突敏化、consolidation） |
| 轨道 S · 连续 | `affect/` | V-A-U 情绪随机微分（valence / arousal / uncertainty），情绪调制检索与信念 |
| 检索 | `retrieval/` | 语义 + 痕迹 + 心境 + 确认偏差（B→R）+ 未完成项 + MMR；`recall_policy` |
| 编排 | `agent/` `kernel/` | `CoreAgent`（组件替换）与 **Kernel**（独立主循环、6 个 stage hook、`plugin_state`、registry、snapshot/restore） |
| 内置实验 | `experiments/` `corpus/` | 内部机制实验与语料工具（`python -m cogmem exp --help`）；原始面板 `runs/kernel_causal/` 等未随仓库 |

```python
from cogmem.kernel import Kernel
from cogmem.memory.store import SQLiteStore
from cogmem.personas import make_profile

store = SQLiteStore(":memory:")
agent = Kernel(make_profile("balanced").personality, store=store)
agent.step("你被最信任的人背叛了。")
print(agent.personality.belief_values())   # 五维信念
store.close()
```

核心设计文档：[KERNEL.md](docs/cogmem/KERNEL.md)（主循环与 hooks）、[MODEL_OVERVIEW.md](docs/cogmem/MODEL_OVERVIEW.md) / [MODEL_PLAIN.md](docs/cogmem/MODEL_PLAIN.md)（三轨与因果回路）、[KERNEL_MASTER_REPORT.md](docs/cogmem/KERNEL_MASTER_REPORT.md) / [KERNEL_CAUSAL_RESULTS.md](docs/cogmem/KERNEL_CAUSAL_RESULTS.md) / [KERNEL_FINAL_AUDIT.md](docs/cogmem/KERNEL_FINAL_AUDIT.md)（内部因果验证 K1–K6 + P2 与审查结论）。

### 内部机制验证（合成场景；非外部效度）

K1（B→R）、K2（R→Z）、K4（Z→R）、K5a、K6（Hook）通过；K3 部分通过；K5b 证明 R→B 只能靠插件。审查结论：**可作为 alpha 研究内核交给组员，还不能作为已验证模型上线**。详见 [KERNEL_CAUSAL_RESULTS.md](docs/cogmem/KERNEL_CAUSAL_RESULTS.md)。

---

## Kernel 式开发与三个插件

主循环固定（事件 → 评价 → 检索 → 生成 → 回写），现象插件不修改内核文件，只通过 6 个 stage hook 接入：`pre_appraisal` · `post_retrieval` · `pre_encode` · `pre_belief` · `post_turn` · `post_episode`。**空 hook 不改变 snapshot hash；`plugin_state` 进入 snapshot；插件不能直接改 kernel state / personality / store；每个插件独立开关、可消融。** 开发约定见 [PLUGIN_DEVELOPER_GUIDE.md](docs/cogmem/PLUGIN_DEVELOPER_GUIDE.md)。

| 插件 | 目录 | 现象 | 合成 / 控制场景结果 | 边界 |
|---|---|---|---|---|
| **MR 动机性推理** | [`plugins/motivated_reasoning/`](plugins/motivated_reasoning/README.md) | 反向证据折扣；冲突累积；过阈值 reconsider | 完整扩展 β 差值 −0.030041、顺应差 +2.333；合成场景 20/20 seed 末轮信念更低 | β 仅超阈值约 **0.000041**，效果来自数值积分改动，**不能归因于「推理」** |
| **SR 压抑反弹** | [`plugins/suppression_rebound/`](plugins/suppression_rebound/README.md) | 「别想白熊」：抑制后被抑制内容更易被想起，随负荷增强、随时间衰减 | 反跳率 off 0.188 → dose1 0.413 → dose3 0.600 → load 0.500；10/10 seed 正；`control` 0.163（特异性） | 基线不干净（用配对差）；`ablate_noload` 回基线；`on_lowload` 7/3/0 |
| **SI 社会影响** | [`plugins/social_influence/`](plugins/social_influence/README.md) | 看到一批表态后立场向多数移动（从众），只写 `plugin_state` | 初始 −0.4，8 人赞成 → 末轮 +0.1189；6 人 −0.2793；5 人 / 关敏感性 −0.4000；30/30 内核状态不变 | 只看比例；强烈少数派无法说服多数；虚拟群体由脚本提供 |

**口径**：三个插件的结果**只在合成 / 控制场景**验证，用于机制回归与边界检查，**不是人类外部效度**。在 LongMemEval 上：MR 加入英文解析层后有触发但无可测收益（BGE 36 → 34，p=.625；Qwen 39 → 38，p=1.0）；SR / SI 因缺标签是 no-op。

其它：`plugins/plugin_template/`（新插件模板）；`plugins/experimental/cross_session_reasoning/`（根目录原有实验插件，**不属于三个核心插件**，仅存档）。运行与测试见 [plugins/README.md](plugins/README.md)。

---

## 外部评测结果

> 索引：[eval/README.md](eval/README.md)；知忆完整表格（含 95% CI、tokens、gold 命中、分题型、McNemar）见 [eval/cogmem/MASTER_RESULTS.md](eval/cogmem/MASTER_RESULTS.md)；群像口径见 [eval/social/README.md](eval/social/README.md)；旧口径见 [eval/legacy/README.md](eval/legacy/README.md)。

### 知忆 · LongMemEval-s 60（seed 13，6 类 × 10 题，DeepSeek judge v2）

| 条件 | 正确 | 准确率 | 备注 |
|---|---:|---:|---|
| B1 完整上下文 | 32/60 | 53.3% | gold 60/60 |
| B2 BGE k=10 | 37/60 | 61.7% | |
| B2 BGE k=15 | 41/60 | 68.3% | |
| **B2 Qwen k=10** | **44/60** | **73.3%** | 本批最强单条件 |
| M1 BGE k=10 | 39/60 | 65.0% | 时间口径修正后 |
| M1 BGE + 英文词典 k=10 | 36/60 | 60.0% | |
| M1 Qwen k=10（默认） | 39/60 | 65.0% | |
| M1 Qwen 校准（λ_conf=0） | 41/60 | 68.3% | 有选择偏差（见 §8） |

配对检验（McNemar，未做多重比较校正）：M1 BGE k=10 vs B2 BGE k=10 **39 vs 37，p=.727**；M1 Qwen 校准 vs B2 Qwen k=10 **41 vs 44，p=.375**。
→ **M1 能与 B2 同档竞争，尚未显著胜出。**

### 知忆 · CloneMem 100k 英文 3 persona，186 题（试点）

| 条件 | 正确 | 准确率 | gold@10 |
|---|---:|---:|---:|
| **B2 Qwen** | **175/186** | **94.1%** | 111 |
| M1 Qwen 默认 | 159/186 | 85.5% | 75 |

同题配对只有 M1 对 3、只有 B2 对 19（p ≈ 0.00086）；分维度差距最大在 opinion（95 vs 83）。
→ **CloneMem 是负结果：M1 在这批 3 persona 上暂时没有体现独特优势。**

### 群像 · PHEME/RumourEval SDQC 分布对齐（50-agent / 30-round / seed 0）

公开发言（`visibility ∈ {public, media, post}`）的 SDQC 分布 vs RumourEval 2019 train-key（n = 4519：Support .2014 / Deny .0761 / Query .0792 / Comment .6433）：

| 臂 | n | Support | Deny | Query | Comment | JS divergence |
|---|---:|---:|---:|---:|---:|---:|
| baseline（无 B 种子，selective 0） | 169 | .0059 | .2959 | .0059 | .6923 | .1620 |
| **treatment（B 组点火 + selective 1）** | 131 | .1603 | .0229 | .0076 | .8092 | **.0442** |
| debunk（事后澄清条件） | 129 | .3101 | .1705 | .0078 | .5116 | .0518 |
| prebunk（事前接种条件） | 165 | .2242 | .4000 | .0061 | .3697 | .1414 |

→ treatment 的 JS 0.0442 是四臂最低，但仍有结构偏差：Comment 偏高 **+16.6 pp**（80.9% vs 64.3%），Support / Query / Deny 偏低。**只做 SDQC 分布对齐，不是分类准确率**；SDQC 标签由规则阈值给出，真实 LLM 台词不改变任何数值与标签。legacy 25-agent 旧校准（JS .086–.089）仅存档于 [eval/legacy/README.md](eval/legacy/README.md)。

---

## 局限与未完成

**知忆**

1. LongMemEval 只有 **60 题**（1 题 = 1.67 pp），p 值未做多重比较校正；M1 与 B2 同档、未显著胜出，不能写成定论。
2. Qwen 的 `lambda_confirmation=0` 是在同一批 60 题的 preference 10 题上选出的，**有选择偏差**；M1 Qwen 校准 68.3% 不是独立验证成绩。
3. CloneMem 只是 100k 英文 3/10 persona、186/1183 题的试点，M1 用默认检索（未跑 `m1_noconf`），在这批数据上暂时落后。
4. 英文解析层第一版偏宽（71.0% chunk 有证据、61.5% 非零 valence），`_looks_unfinished` 仍以裸 `?` 触发（86.2% chunk）未修；temporal 时间过滤 bug 已修（`m1_60_timefix.jsonl`）。
5. 三个插件**只在合成 / 控制场景验证**，不是人类外部效度；MR 的 β 差值仅超阈值约 0.000041，不能归因于「推理」；LongMemEval 上 MR 有触发无收益，SR / SI 是 no-op。
6. 原始 LongMemEval / CloneMem 数据不在仓库（见 [DATA.md](DATA.md)）；同上下文 answer / judge 存在判定噪声。

**群像**

7. 参数多为合成 / 代理校准，外部效度有限；PHEME 只做 SDQC 分布对齐，**不是准确率**，四臂不是单变量对照、每臂 129–169 条公开表达且单 seed。
8. **修复 seed 转发 bug（2026-12-27）前**的多 seed 实验（`b_dose`、`ablation_50` 等）未纳入仓库、不作结论；`runs/social_eval/` 只放修复后的真 seeds 结果。
9. **真实 DeepSeek 台词只接管离线文本层**（`text / text_source`），没有接管数值主循环：机制、轨迹与实验数字由规则 + 剧本包参数 + 种子决定；沙盒重跑的新场景默认是模板台词。
10. 群像的个体层**没有启用** MR / SR / SI 插件；个体—社会桥接是社会层规则（选择性接触、微宏观耦合、群体规范），不是插件。
11. 未纳入 git（部分见 Releases，其余需自备）：`dist/SmartwatchSociety-win64.zip` 见 GitHub Releases v0.1.0；PHEME 四臂逐轮快照（39–43 MB/臂）需放回 `unity_viewer/Assets/StreamingAssets/` 才能重跑对齐脚本；早期 `telem_*.jsonl` 遥测大文件；旧 Storyboard 工程、答辩 PPT 与演示视频（汇报材料，不入库，保留在原工作区）；框架版 PPT 与中间产物。

---

## 仓库结构

```text
smartwatch-society/
├── README.md                     ← 双主线总入口（本页）
├── LICENSE                       MIT（第三方素材 / 数据见 THIRD_PARTY_NOTICES.md、DATA.md）
├── THIRD_PARTY_NOTICES.md        字体 / LPC / Kenney / 场景素材 / LLM 台词 / 数据集
├── CITATION.cff                  引用信息
├── DATA.md                       数据 / 素材 / 台词层来源、许可与未入库清单
├── requirements.txt / pyproject.toml    依赖（numpy/pydantic/networkx）与包元数据（cogmem 0.1.0）
├── .github/workflows/ci.yml      CI：Python 3.11 → pytest / doctor / sandbox_runner --print-config
├── configs/default.toml          知忆默认配置
├── scenarios/                    群像剧本数据（引擎不内置剧情）
│   ├── smartwatch_privacy.json   默认剧本事实脚本（claim / truth / e01–e13）
│   ├── example_rumor.json        最小示例事实脚本（充电宝自燃传闻）
│   └── packs/                    smartwatch_privacy.json（默认包）· example_rumor.json（最小模板）
├── src/cogmem/                   ★ 唯一权威包（知忆内核 + 群像社会层）
│   ├── core/ kernel/ memory/ retrieval/ affect/ agent/ schema/    知忆三轨内核与 Kernel
│   ├── social/                   群像：pack.py / society.py / world.py / types.py / metrics.py
│   ├── corpus/ experiments/      内部机制实验与语料（python -m cogmem exp）
│   ├── llm/ embeddings.py personas.py clock.py config.py types.py
│   └── cli.py __main__.py
├── tests/                        23 个测试文件（知忆 22 + 双语解析 1；116 个 unittest）
├── plugins/
│   ├── README.md                 插件总览：hooks / 三核心插件 / 口径
│   ├── motivated_reasoning/      MR（plugin.py · extension.py · smoke.py · results.csv · tests/）
│   ├── suppression_rebound/      SR（plugin.py · run_experiment.py · results.csv · summary.csv · tests/）
│   ├── social_influence/         SI（model.py · plugin.py · results.csv · tests/）
│   ├── plugin_template/          新插件模板
│   └── experimental/cross_session_reasoning/    非核心实验插件（存档）
├── scripts/                      群像引擎与实验：scenario_runner / sandbox_runner / export_scenarios /
│                                 run_smartwatch_p1 / llm_voice / realize_scenario_voice /
│                                 run_event_sequence_ignition / run_multisource_sequence / run_coupling_selective /
│                                 run_external_ignition / run_media_repetition / run_event_sequence_demo_eval /
│                                 run_pheme_sdqc_alignment_demo50 / kernel_optional_mechanisms
├── unity_viewer/                 ★ Unity 2022.3 六模式观测台（LogDrivenDemo/Edit/Pack/Stage/Director.cs）
│   ├── Assets/StreamingAssets/scenarios/   8 个库场景 JSON（含 DeepSeek 台词）
│   ├── Assets/Resources/Demo/              字体 + 头像 + 场景素材
│   └── README.md                 模式 / 按键 / 场景 JSON / 验证夹具
├── eval/
│   ├── README.md                 外部评测索引 + 最小正确数字集合
│   ├── cogmem/                   知忆评测归档：MASTER_RESULTS.md · RESULTS_TABLE.csv · reports/audit/ ·
│   │                             scripts/ · results/ · manifest/ · reference/
│   ├── social/README.md          群像 PHEME/RumourEval SDQC 对齐（结果 JSON 在 runs/social_eval/）
│   └── legacy/README.md          25-agent 旧校准与伪 seed 说明（只作背景）
├── runs/
│   ├── social_eval/              真 seeds 汇总 JSON + llm_voice_text.json 冻结层 + 两份 PHEME JSON
│   └── sandbox/                  scenario_custom_seq_k8_s7.json 示例 + 7 个库场景台词层 voice_<id>.json
├── docs/
│   ├── social/README.md          群像主线长 README
│   ├── cogmem/README.md          知忆文档索引 + 8 篇核心文档 + DESIGN / ROADMAP + 模型图
│   ├── MULTIAGENT_SOCIETY_SUMMARY.md · SCENARIO_CONSOLE.md · SCENARIO_PACK_GUIDE.md ·
│   │   EVENT_SEQUENCE_IGNITION.md · EXTERNAL_IGNITION.md · MICRO_MACRO_COUPLING.md ·
│   │   EXPOSURE_CALIBRATION.md · SEED_BUG_NOTE.md · REFERENCE_EVENT_ALIGNMENT.md · CALIBRATION_STATUS.md
│   └── screenshots/              10 张界面截图
└── dist/SmartwatchSociety-win64.zip   （.gitignore；见 GitHub Releases v0.1.0）
```

---

## 文档索引 / 许可 / 引用

| 想知道什么 | 看这里 |
|---|---|
| 群像：三层架构、50 人 / 8 场景 / 六模式、全部实验口径 | [docs/social/README.md](docs/social/README.md) · [docs/MULTIAGENT_SOCIETY_SUMMARY.md](docs/MULTIAGENT_SOCIETY_SUMMARY.md) |
| 怎么新建剧本包 / 剧本模式 | [docs/SCENARIO_PACK_GUIDE.md](docs/SCENARIO_PACK_GUIDE.md) |
| 观测台实现与验证（沙盒四步、六模式） | [docs/SCENARIO_CONSOLE.md](docs/SCENARIO_CONSOLE.md) · [unity_viewer/README.md](unity_viewer/README.md) |
| 点火剂量 / 外部点火 / 耦合 / 曝光校准 / seed bug | [EVENT_SEQUENCE_IGNITION](docs/EVENT_SEQUENCE_IGNITION.md) · [EXTERNAL_IGNITION](docs/EXTERNAL_IGNITION.md) · [MICRO_MACRO_COUPLING](docs/MICRO_MACRO_COUPLING.md) · [EXPOSURE_CALIBRATION](docs/EXPOSURE_CALIBRATION.md) · [SEED_BUG_NOTE](docs/SEED_BUG_NOTE.md) |
| 知忆：三轨模型、Kernel、因果验证、插件开发 | [docs/cogmem/README.md](docs/cogmem/README.md) |
| 知忆评测：LongMemEval / CloneMem 完整表格与审计报告 | [eval/cogmem/MASTER_RESULTS.md](eval/cogmem/MASTER_RESULTS.md) · [eval/cogmem/README.md](eval/cogmem/README.md) |
| 外部评测索引与口径 | [eval/README.md](eval/README.md) |
| 插件：三核心插件、模板、实验插件 | [plugins/README.md](plugins/README.md) |
| 数据 / 素材 / 台词层来源与许可 | [DATA.md](DATA.md) · [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) |

**许可**：代码与数据以 **MIT** 发布（[LICENSE](LICENSE)）。第三方素材另见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)：Noto Sans SC（SIL OFL 1.1）；LPC 角色 / 办公室 / Be Seated!（OGA-BY 3.0 / CC-BY-SA 3.0 / GPL 3.0，**不是 CC0**）；Kenney（CC0）；场景 / 道具素材（自制或注明来源）；DeepSeek 台词为演示数据。未使用 CraftPix 或禁止再分发素材。数据集（LongMemEval / CloneMem / PHEME）不随仓库分发，见 [DATA.md](DATA.md)。

**引用**：

```bibtex
@misc{cogmem_smartwatch_2026,
  title  = {知忆与群像：CogMem 认知内核与 50 智能体社会模拟},
  author = {24组 · 知忆（王墨延、陈阳、张誉馨、蔡沛垚）},
  year   = {2026},
  note   = {课程项目 · 期末答辩}
}
```

机器可读引用见 [CITATION.cff](CITATION.cff)。
