# 知忆 · 跨会话证据整合与时间推理 0.1.0

> **位置说明**：本插件为实验性（experimental）插件，不计入三个核心插件（[motivated_reasoning](../../motivated_reasoning/README.md)、[suppression_rebound](../../suppression_rebound/README.md)、[social_influence](../../social_influence/README.md)），也没有在 LongMemEval 或人类数据上验证过问答准确率。

插件读取已经检索到的记忆，补充可核对的日期、关联编号和部分事件间隔。默认关闭，不改变检索顺序，不额外调用大模型。可独立使用，不依赖其他插件。

## 功能开关

context.build_context 可分别设置 timestamps（记录时间）、temporal（日期解析）、linking（证据关联）。三个开关默认均为 False。for_mode 和 client.ask 也接受以下快捷配置，字母仅表示功能组合。

| 参数 | 功能 |
|---|---|
| B | 关闭补充 |
| C | 记录日期和提问日期 |
| D | C 加日期解析与排序 |
| E | C 加跨记录关联 |
| F | 全部启用，满足条件时给出日期差 |

使用 Python 3.11+，解压后在包含 plugins 的目录运行。离线演示命令为 `python -B -m plugins.experimental.cross_session_reasoning`。

## 直接使用已有记忆

只需 Python 标准库。selected 支持字典、MemoryItem 和知忆 result.selected 中的 ScoredMemory。M1 指第一条记忆。ctx.text 是可选的补充文本，ctx.trace 用于本地排查。

~~~python
from plugins.experimental.cross_session_reasoning.context import for_mode

question = "青禾项目从申请到获批经过几天？"
selected = [
    {"id": "a", "content": "昨天提交了青禾项目的申请。", "session_id": "s1", "recorded_at": "2026-03-10", "source_role": "user"},
    {"id": "c", "content": "青禾项目昨天获批。", "session_id": "s3", "recorded_at": "2026-03-15", "source_role": "user"},
]
ctx = for_mode("F", question, selected, question_time="2026-03-17")
print(ctx.text)   # 插入模型输入
print(ctx.trace)  # 仅在外部记录
~~~

recorded_at 表示历史发言日期，question_time 表示提问日期。缺少日期时不按系统当前时间猜测。确认 created_at 确实代表发言时间时，可传 use_created_at=True。budget 限制新增字符数，默认 650，实际 Token 开销取决于模型。批量处理的输入格式见 [example.jsonl](example.jsonl)。

## 接入 CogMem 0.1.0-alpha

已安装内核或已将其 src 加入 PYTHONPATH 时可使用下列示例。

~~~python
from datetime import datetime, timezone
from cogmem.kernel import Kernel, PluginRegistry
from cogmem.llm import MockLLM
from cogmem.personas import make_profile
from cogmem.memory.store import SQLiteStore
from plugins.experimental.cross_session_reasoning.plugin import register

registry = PluginRegistry()
client = register(registry, MockLLM())  # 示例客户端，可替换为自己的 LLMClient
store = SQLiteStore(":memory:")
agent = Kernel(make_profile("balanced").personality, store=store,
               llm=client, plugin_registry=registry)
try:
    for sid, day, text in [("s1","2026-03-10","昨天提交了青禾项目的申请。"),
                           ("s2","2026-03-15","青禾项目昨天获批。")]:
        agent.start_episode(episode_id=f"ep-{sid}", session_id=sid)
        agent.clock.set(datetime.fromisoformat(day).replace(tzinfo=timezone.utc))
        agent.step(text)
        agent.end_episode()
    reply, ctx = client.ask(agent, "青禾项目从申请到获批经过几天？",
                            mode="F", question_time="2026-03-17")
    print(ctx.text)
    print(reply.text)
finally:
    store.close()
~~~

普通 agent.step 不添加补充。client.ask 默认关闭增强，使用 post_retrieval 读取本轮记忆，通过 LLMClient 包装器在主回答前插入补充文本。MockLLM 只用于演示输入。每个 Kernel 独立注册。自定义提示模板或单独使用 recall() 时可使用上面的直接调用接口。

## 能力边界

- 需要的记忆不在 selected 中，本版不会补检。跨会话只做明确共用标识、单次共享编号连接和共同词提示。无法稳定处理代词、同名对象、隐含关系或复杂多跳问答。没有会话 ID 时只能判断片段相关，不能确认跨越了不同会话。
- 若 `MemoryItem` 已有 `session_id` / `recorded_at` / `source_role`，插件直接读取；旧数据仍可通过 `metadata` 覆盖。
- 日期支持部分中英文完整日期、昨天、前天、几天或几周前、上周几等。单独“3 月 5 日”未给年份时不补猜。英文 last Monday 按最近一个严格早于锚点的星期一处理。相对说法有歧义时需回看原文。
- 自动算天数限定在明确同一标识且起止事件唯一的申请与获批、下单与收货、开始与结束。日期缺失、顺序相反、明确计划或否定等情况会抑制日差。复杂语句仍可能误判。只有明示替代关系才提示更新，不按最后发言直接覆盖历史。

尚未验证真实问答准确率与运行成本。
