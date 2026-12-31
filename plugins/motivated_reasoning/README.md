# CogMem 0.1.0-alpha 扩展 · 动机性推理与冲突累积 0.2.0

交接第 2 项。请发整个插件目录。新版通过正式的 CoreComponents 接口接入五维信念和情绪引擎，同时保留命题级 hook。无需修改内核文件。仅调用旧 register 不会启用新版引擎。

## 运行

Python 3.11+，依赖同组内核。解压到空目录，进入能看到 plugins 的那层。下方路径应指向同时包含 src 和 scripts 的内核根目录。使用内存 SQLite 和本地 MockLLM。

```powershell
$kernel = 'D:\你的路径\cogmem-kernel-0.1.0-alpha'
$env:PYTHONPATH = Join-Path $kernel 'src'
python -B -m plugins.motivated_reasoning
python -B -m plugins.motivated_reasoning.smoke $kernel
python -B -m pytest -p no:cacheprovider -q plugins/motivated_reasoning/tests
```

第一条演示五维信念变化和旧版命题对照。第二条重跑组员脚本并重写插件内 smoke.csv。第三条需要 pytest。原始 optional.csv 保留不动。

## 接入

```python
from cogmem.core import CoreConfig
from cogmem.kernel import Kernel
from cogmem.memory.store import SQLiteStore
from cogmem.personas import make_profile
from plugins.motivated_reasoning.extension import bundle, NS

cfg = CoreConfig().to_app_config()  # 有自己的配置时直接传已有 AppConfig
store = SQLiteStore(":memory:")
agent = Kernel(make_profile("balanced").personality, store=store, **bundle(cfg, seed=0))
agent.step("你被最信任的人背叛了。")
print(agent.plugin_state.get(NS))
print(agent.personality.belief_values())
store.close()
```

每个 Agent 单独调用 bundle。它提供 app_config、seed、plugin_registry 和 components，请勿重复传参。已有自定义引擎的项目需手动合并组件。恢复快照要使用相同的组件和插件参数。CoreConfig 默认 beta_va=0 且冲突敏化关闭，bundle 尊重这些值。普通五维信念折扣仍生效。复现开关对照请运行 smoke 命令。

## 现象、使用 stage 和 plugin_state

- pre_belief 读取内核当轮 V/A，BeliefEngine 使用当前人格、证据、U 和历史记录，在本次更新中改变各信念轴的实际移动幅度。原证据、记忆与图结构更新输入保留。内核负责顺应判定、置信度变化和反思生成。内部 System2 更新不作为新的外部证据重复折扣。
- post_turn 保存 mr_dissonance.axes 下各轴最近一次的冲突、不适代理值、残留、策略、权重和内核更新模式。未被刺激的轴保留原值。每次该轴更新时，若证据距离超过内核冲突阈值，新增张力 T = min(1, |E-B|) × 置信度，否则 T=0。累积值 L = T + 0.5 × 前次残留。发生顺应后清零。
- 反向证据按 W = exp(−β max(0,−BE) C (1+λ max(0,−V) A)) 折扣。β 默认 2、λ 默认 1。实际学习率为 ηW。当 T>0 且 L≥1 时进入 reconsider，恢复 W=1。重新考虑不强制信念反转，内核也可能在折扣下达到顺应条件。策略与实际结果分别记录。以上阈值和衰减是模型假设。
- 对有 evidence_tag 的具体命题，另在 motivated_reasoning.claims 维护信念。新版 bundle 默认也启用累积，命题层仅反向信息增加张力，重新考虑后清零。旧 register 和 run_experiment 保留不累积对照。标签规范、旧实验 results.csv 和 scenario.yaml 见 CLAIM_ONLY.md 与 expected_signature.md。普通五维更新无需标签。
- 可选 EventMidpoint 仅改变事件步的 A→V 项。原本用步初 A，现用 A 与预测步末 A 的平均值。预测值使用内核漂移并限制在 [0,1]，不额外抽取噪声。保留原 beta_va、时间步、刺激与读出。midpoint=False 可独立关闭该数值方案。它与动机性推理是两个可分离的改动。

## 操纵、预期签名与证伪条件

smoke.py 动态加载组员 scripts/kernel_optional_mechanisms.py，在内存中替换该实验模块构造 Kernel 的入口，将输出重定向至临时目录，执行原 main。保留原脚本所有输入、模型配置、种子和计数逻辑。第一列差值为 beta_va=0.28 减 0 的平均情绪效价变化差，12 对。顺应统计为四轮中至少一轴发生顺应的轮数，6 对。原报告给出 β 幅度阈值 0.03，冲突项报告无差异，未列单独数值阈值。本包要求 β 平均差低于 −0.03 且冲突每对开启后均增加。另检查两个组件独立启用与组合启用的对应指标一致。任一不满足则命令报错。

## 结果

| 加载方式 | β 差值 | 关闭敏化 | 开启敏化 | 顺应差值 |
|---|---:|---:|---:|---:|
| 原内核 | +0.004004 | 3.167 | 3.167 | 0 |
| 旧命题 hook | +0.004004 | 3.167 | 3.167 | 0 |
| 仅情绪积分改动 | −0.030041 | 3.167 | 3.167 | 0 |
| 仅方向折扣 | +0.004004 | 0 | 3 | +3 |
| 折扣与累积 | +0.004004 | 0.667 | 3 | +2.333 |
| 完整扩展 | −0.030041 | 0.667 | 3 | +2.333 |

## 失败案例与边界

β 仅比阈值多约 0.000041，12 对使用共同噪声，差值一致。效果来自数值积分改动，不能归因于推理。冲突组的差异主要来自关闭敏化时防御压低顺应次数。启用敏化后完整扩展的顺应次数略低于原内核。仅折扣也能产生差异，因此此实验无法单独证明累积模型更好。该版本基于已知实验开发，结果属于回归与机制检查。尚未用独立人类数据验证心理学假设，也未自动抽取任意命题或实现群体转发。
