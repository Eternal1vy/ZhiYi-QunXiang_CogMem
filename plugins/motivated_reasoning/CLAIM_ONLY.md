# CogMem 情绪与动机性推理插件 · 0.1.0

适配 CogMem 0.1.0-alpha、Python 3.11+。需要组内已有的内核和它的依赖。插件只用标准库和 CogMem，演示使用内存 SQLite、MockLLM 和本地向量，不需要 API Key。

## 一分钟运行

把 ZIP 解压到任意空目录，用 PowerShell 进入能看见 plugins 文件夹的那一层。将下面第一行改成自己电脑上包含 cogmem 文件夹的 src 路径。已在当前环境安装 CogMem 的同学可跳过第一行。

```powershell
$env:PYTHONPATH = 'D:\你的路径\cogmem-kernel-0.1.0-alpha\src'
python -B -m plugins.motivated_reasoning
```

看到 8 轮信念与权重即运行成功。演示的命题是“周五图书馆闭馆”，正值表示支持，负值表示反对。第 6 轮应从正转负。安装 pytest 后可运行测试。重新跑实验会覆盖解压目录内的 results.csv。

```powershell
python -B -m pytest -p no:cacheprovider -q plugins/motivated_reasoning/tests
python -B -m plugins.motivated_reasoning.run_experiment
```

## 接入自己的程序

从上述解压目录运行，或把解压目录加入 PYTHONPATH。只需要运行逻辑时，单独复制 plugin.py 到自己的脚本旁，把下方导入改成 from plugin import ... 即可。注册在创建 Kernel 前完成，放入文件不会自动启用。

```python
from cogmem.kernel import Kernel, PluginRegistry
from cogmem.memory.store import SQLiteStore
from cogmem.personas import make_profile
from plugins.motivated_reasoning.plugin import register, evidence_tag, read_claim

reg = PluginRegistry()
register(reg)  # 默认新命题立场 0，固定置信度 0.7
store = SQLiteStore(":memory:")
agent = Kernel(make_profile("balanced").personality, plugin_registry=reg, store=store)
agent.step("周五图书馆闭馆。", tags=[evidence_tag("closure", 0.9)])
agent.step("周五图书馆照常开放。", tags=[evidence_tag("closure", -0.9)])
print(read_claim(agent, "closure"))
store.close()
```

## 现象

研究已有立场如何影响对反向证据的接受。以同方向信息为对照，检验负面高唤醒状态是否进一步延缓立场改变。心理学背景见 [Kunda 1990](https://doi.org/10.1037/0033-2909.108.3.480) 和 [Lord 等 1979](https://doi.org/10.1037/0022-3514.37.11.2098)。具体公式和参数是本插件的建模假设。

## 使用 stage

只使用 post_turn，读取当轮已编码记忆的标签和当轮内核情绪 ctx.state，通过 StateDelta 写回。内核正常处理事件和记忆。插件不修改五维信念、情绪、记忆内容和检索结果。当前回复已生成，插件不会自动改变措辞或转发消息。未来传播程序可在 step 后用 read_claim 读取每个智能体各自的立场，再决定是否传播。

## plugin_state

- 路径为 motivated_reasoning → claims → 命题 ID。保留 belief、confidence、exposure_count、conflict_count 和最近一次更新的 before、evidence、conflict、defense、weight、alpha、step。读取不存在的命题返回 None。
- 每个事件只传一个 evidence_tag，放在 tags 首位以避免内核截断。ID 用 1–80 个文字、数字、下划线、点或连字符。同一命题的改写与反驳共用 ID。证据范围为 [-1,1]，正负表示支持或反对，绝对值表示强度。实验者负责标注方向与强度，不传真假答案。
- 不带标签的普通对话、提问、内部检索不增加曝光。纯测量直接用 read_claim。重复发送带标签事件会重复计数。手写非法标签可能被内核隔离，检查 agent.hooks.errors。
- 每个 Kernel 独立保存状态。请用相同参数恢复快照，内核不会检查这里所有的插件参数。initial_belief 和 confidence 是所有新命题的共同初值，本版固定置信度以便控制变量。

## 操纵

scenario.yaml 使用 JSON 兼容的 YAML 格式，可直接用标准库读取。三个模型依次为 baseline、mr、full，数组表示 [β, λ]。三组共用同一个命题更新器，baseline 令 β 为零以关闭方向折扣。完全卸载插件时内核没有该命题指标。

输入情绪为 [V,A,U]。操纵输入后，公式读取内核实际状态，包含噪声和回忆反馈。10 个配对种子 × 2 种输入情绪 × 2 个证据方向 × 2 档置信度 × 3 个模型，共 240 次独立运行。每次连续输入 12 轮，间隔 1 小时。固定正向先验 0.8，证据为 ±0.9。

## 预期签名

反向证据下，方向折扣减少首轮位移。高置信度且负面高唤醒时，情绪调制预期延长立场反转时间。同向证据下三组轨迹应一致。公式和判据见 expected_signature.md。

## 证伪条件

若同向证据出现组间差异，或 β 为零仍有折扣，机制实现不符合设计。若高置信度、负面高唤醒下 full 相对 mr 的平均反转轮次没有增加，主实验的延迟预测不成立。

## 结果

随包 results.csv 共 84 行配对统计。负面高唤醒、置信度 0.9 时的 10 个种子均值如下。

| 模型 | 首轮接受权重 | 首轮信念变化绝对值 | 首次反转轮次 | 第 12 轮信念 |
|---|---:|---:|---:|---:|
| baseline | 1.000 | 0.492 | 2 | -0.743 |
| mr | 0.274 | 0.135 | 5 | -0.673 |
| full | 0.177 | 0.087 | 6 | -0.644 |

full 相对 mr 的反转延迟为 1 轮，10 对均延迟。同向证据的三个指标均无组间差异。这些结果说明该计算模型在指定条件下的行为，尚无人类数据验证。

## 失败案例

负面高唤醒、置信度 0.3 时，mr 和 full 都在第 2 轮反转。中性输入、置信度 0.9 时两组均在第 5 轮反转。权重变化未必会跨过一整轮的测量阈值。当前未进行自动命题识别、独立来源判断、长期置信度学习或群体传播实验。
