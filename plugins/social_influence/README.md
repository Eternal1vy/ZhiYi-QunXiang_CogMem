# 社会影响与从众 · 0.1.0 交接说明

对应选题第 9 项。一个智能体看到若干人表达立场后，自己的判断会向群体移动多少？第一版建模个体从众，使用脚本提供虚拟群体。每个智能体独立保存自己的命题立场。

## 如何运行

解压后在能看到 plugins 的目录运行。仅需组内 CogMem 0.1.0-alpha 原有 Python 环境，测试另需 pytest。内存数据库、MockLLM，离线运行。最后一行会重新生成本插件的 results.csv。

~~~powershell
$env:PYTHONUTF8 = '1'
$env:PYTHONPATH = 'D:\你的内核路径\src'
python -B -m plugins.social_influence
python -B -m pytest -p no:cacheprovider -q plugins/social_influence/tests
python -B -m plugins.social_influence.run_experiment
~~~

## 给后续多智能体开发者

只传入一次观察到的同一命题的一批意见。每条只需要三个字段。批次边界由调用方决定，网络、消息格式、时间和调度均由外部管理。sender_id 表示在该批表达立场的人。相同发送者的相同意见只算一次，同批自相矛盾或混入不同命题时会报错。跨批可重复，空批次跳过。发送者应由调用方过滤，传入该个体能看到的其他人的观点。

~~~python
from plugins.social_influence.model import influence

messages = [
    {"claim_id":"closure", "sender_id":"a", "stance":1},
    {"claim_id":"closure", "sender_id":"b", "stance":1},
    {"claim_id":"closure", "sender_id":"c", "stance":-1},
]
result = influence(messages, belief=-0.4)
print(result["consensus"], result["strength"], result["belief"])
~~~

上面只需 Python 标准库。stance 在 [−1,1]，正值支持，负值反对，0 表示中立。ID 采用非空字符串。influence 是无状态函数，调用方可以直接取群体信号，或把返回的 belief 用作下一轮输入。

### 使用 stage 与 plugin_state

延续上例，接入内核时通过 post_turn 读取当前情绪和一枚 si:v1 标签。插件只写 plugin_state["social_influence"][claim_id]，保存最近的群体统计、立场、批次计数和轮次。插件不占用 BeliefEngine，不读取其他插件状态，不修改五维信念或回复。receive 会正常调用一次内核 step，因此内核自身会记录经历并处理情绪。普通未标注对话跳过此插件。

~~~python
from cogmem.kernel import Kernel, PluginRegistry
from cogmem.personas import make_profile
from cogmem.memory.store import SQLiteStore
from plugins.social_influence.plugin import register, receive, read

reg = PluginRegistry()
register(reg, initial_belief=-0.4)
# 如需接收者自己的权重，可将上一行换成 register(reg, trust={"a": 0.8})
store = SQLiteStore(":memory:")
agent = Kernel(make_profile("balanced").personality, store=store, plugin_registry=reg)
try:
    receive(agent, messages)
    print(read(agent, "closure"))
finally:
    store.close()
~~~

如已有调用 step 的程序，可改用 tags=[social_tag(messages)]，不要对同一批再调用 receive。每个接收者单独创建注册表并使用原配置恢复快照。模型只接受接收者设置的权重，未设置时每人权重均为 1。附加消息字段会被忽略。

## 现象和实现

核心计算见 [model.py](model.py)。群体均值 S 是所有立场的加权平均。多数比例 p 为正、反两侧较大一侧的权重占总权重的比例，中立者计入分母。在全部给出 ±1 时，8 人赞成、2 人反对得到 p=0.8、S=0.6。立场允许不同强度，因此这两个量一般不能互相替代。

- 只有 p>0.5、达到 threshold 且多数方向与 S 同向时，压力 P=2p−1。其他情况压力为 0。
- 影响系数 G=min(1, sensitivity × (1−confidence) × P × (1+emotion_gain × max(0,−V) × A))。
- 新立场 B′=B+G(S−B)。默认敏感性 0.6，固定置信度 0.4，门槛 0.6，情绪系数 0.5，初始立场 0。负面高唤醒增强从众是待检验的模型假设。

## 操纵和结果

[scenario.yaml](scenario.yaml) 用兼容 JSON 的 YAML 配置 9 组条件。每组 10 个种子，每个种子 3 轮，初始立场 −0.4。每轮 10 个发送者。只改变标签或指定变量，事件文本保持一致。[results.csv](results.csv) 给出逐轮配对结果。

| 条件 | 第三轮平均立场 |
|---|---:|
| 关闭社会敏感性，8 人赞成 | −0.4000 |
| 5 人赞成 | −0.4000 |
| 6 人赞成 | −0.2793 |
| 8 人赞成 | +0.1189 |
| 8 人赞成，个人置信度 0.9 | −0.2957 |
| 2 人赞成 | −0.5038 |

负面高唤醒输入下，8 人赞成时，打开和关闭情绪调制的末轮均值分别为 +0.1603 和 +0.1181。两组差 +0.0422。这些数据验证当前模型的计算行为，没有使用真实社会样本。

## 预期签名与证伪条件

对半分组不应引起移动，关闭社会敏感性后立场应保持不变。相同初值下，八成赞成组应比六成赞成组更偏向支持。任一失败都需要检查实现。更多判据和指标见 [expected_signature.md](expected_signature.md)。

## 失败案例和边界

- 两人各持 +0.1，另一人持 −1。人数与加权均值方向相反，这批意见不产生影响。模型无法描述强烈少数派说服多数的过程。
- 全体一致的 1 人和 10 人产生相同的压力。当前只考虑比例。逐条调用与合并成一批不同，研究群体多数时请先按观察窗口汇总。
- 多个账号的同源转发可以形成多数印象。插件没有把这些表态计入事实证据，也没有做来源推断。数据只表示个体立场，尚未实现传播网络、自动转发或自然语言立场提取。
- 改公式只需维护 model.py，改内核接入只需维护 [plugin.py](plugin.py)。未来调度器可直接调用纯函数，无须安装本组其他插件。
