# Kernel：最小可运行、可扩展的主循环

> 版本：2026-12-10  
> 文件：`src/cogmem/kernel/`  
> 测试：`tests/test_kernel.py`  
> 当前全量：**110 passed**

---

## 0. 一句话

> **Kernel 是一个不继承 `CognitiveAgent` 的独立主循环：M/Z/B/R 固定，六个 stage 允许插件挂新现象；空 hook 不改变 snapshot hash。**

---

## 1. 与 CoreAgent 的区别

| | `CoreAgent` | `Kernel` |
|---|---|---|
| 实现方式 | 继承 `CognitiveAgent` | **独立循环** |
| 主循环 | 继承 `chat()` | `Kernel.step()` |
| System 2 | 关闭 | **默认关闭；`enable_system2=True` 可开** |
| 可选机制 | 中性化 | 不进入 kernel |
| 扩展点 | 4 个组件替换 | 6 个 stage + 4 个组件 |
| 现象插件 | 不够 | **最小可用** |
| snapshot | 有 | 有（共享 builder） |
| 参数 | `CoreConfig` 46 | `CoreConfig` 46 |
| snapshot 持久化 | 无 | 有（`snapshots` 表） |
| restore | 无 | 有（`restore_state`） |

---

## 2. 固定主循环

```text
event
→ observed affect
→ evidence = stance_from_text(event)
→ PE (pre-state)
→ pre_appraisal hook
→ appraisal
→ Z(event step)
→ R (M/Z/B)
→ post_retrieval hook
→ Z(recall step)
→ G
→ encode
→ b update (event stance)
→ R→M pulse
→ post_turn hook
→ StateDelta
→ snapshot
```

### 关键顺序

1. **PE 在 event step 之前算**；
2. `pre_appraisal` 只能改 appraisal，**不能改 PE**；
3. `post_retrieval` 在 R→Z **之前**；
4. `post_retrieval` 改了 selected，必须重算 `c_R`；
5. `b update` 用 **event stance**，不是 retrieved stance；
6. R→M pulse 在 b update 之后；
7. `post_turn` 在 pulse 之后、snapshot 之前；
8. `StateDelta` 原子应用，不能直接改 M/Z/B。

---

## 3. Hook 契约

```python
class TurnHooks(Protocol):
    def pre_appraisal(self, ctx: TurnContext) -> AppraisalPatch | None: ...
    def pre_encode(self, ctx: TurnContext, memory: MemoryItem) -> MemoryPatch | None: ...
    def post_retrieval(self, ctx: TurnContext, result: RetrievalResult) -> RetrievalResult | None: ...
    def pre_belief(self, ctx: TurnContext) -> BeliefPatch | None: ...
    def post_turn(self, ctx: TurnContext) -> StateDelta | None: ...
    def post_episode(self, ctx: EpisodeContext) -> StateDelta | None: ...
```

### `TurnContext`

```python
@dataclass(frozen=True)
class TurnContext:
    turn: int
    now: datetime
    event: str
    scene: str
    observed: Affect
    evidence: dict[str, float]
    pe: float
    pre_affect: Affect
    state: Affect
    result: RetrievalResult | None
    memory: MemoryItem | None
    reply: str
    schema_outcome: SchemaOutcome | None
    plugin_state: dict
```

### `AppraisalPatch`

```python
@dataclass(frozen=True)
class AppraisalPatch:
    appraisal: Affect | None = None
```

**不允许** patch PE。  
如果允许改 observed/PE，必须显式设计，否则日志里的 PE 和 importance 用的 PE 会不一致。

### `StateDelta`

```python
@dataclass(frozen=True)
class StateDelta:
    affect: Affect | None = None
    beliefs: dict[str, float] = {}
    memory_append: tuple[MemoryItem, ...] = ()
    memory_patch: tuple[MemoryPatch, ...] = ()
    plugin_state: dict = {}
```

`MemoryPatch` 只能改 `importance_delta / affect / tags`，不能改 content/embedding；
Kernel 负责注入审计日志，`importance_delta` 写入 `importance_adjustment`，不重写 encoded I。

- affect 会被 clip 到合法范围；
- beliefs 只改 value，不直接改 confidence；
- memory_append 由 kernel upsert；
- plugin_state 更新到 `kernel.plugin_state`，并进入 snapshot/hash。

---

## 4. 空 hook 不改变 hash

```python
a = Kernel(..., hooks=[])
b = Kernel(..., hooks=[NoopHooks()])
# 同 seed、同事件、同 agent 状态
assert a.snapshot()["session_state_hash"] == b.snapshot()["session_state_hash"]
```

测试：`test_empty_hooks_do_not_change_hash`。

**关键**：hook 注册不能进 `config_hash`，否则空 hook 也会改 hash。

---

## 5. 最小用法

```python
from cogmem.kernel import Kernel
from cogmem.core import CoreConfig
from cogmem.clock import ManualClock
from cogmem.embeddings import HashingEmbedder
from cogmem.llm import MockLLM
from cogmem.memory.store import SQLiteStore
from cogmem.personas import make_profile
from cogmem.types import Affect

profile = make_profile("balanced")
kernel = Kernel(
    profile.personality,
    core_config=CoreConfig(),
    store=SQLiteStore(":memory:"),
    embedder=HashingEmbedder(384),
    llm=MockLLM(),
    clock=ManualClock(),
    agent_id="kernel-demo",
    seed=1,
)

reply = kernel.step(
    "今天例会上我的方案被否决了。",
    scene="例会",
    observed_affect=Affect(valence=-0.7, arousal=0.6, uncertainty=0.5),
)
print(reply.text)
print(kernel.snapshot())
```

---

## 6. 三类现象怎么挂

| 现象 | 挂法 |
|---|---|
| 峰终 | 替换 encoder / 在 encoder 里改 Pk |
| 心境一致性 | 替换 retriever |
| 间隔效应 | 已由 pulse/合意困难涌现 |
| 情绪重评 | `pre_appraisal` |
| 反刍/侵入 | `post_retrieval` + `post_turn` |
| 反思 | `post_turn`（写 reflection memory + delta） |
| 认知失调/顺应 | `post_turn` 记录 conflicts；**若要改本次 b 更新，需要 `pre_belief` 或替换 belief engine** |
| 依恋 | `plugin_state` 存关系变量 + 在 hook 里读 |
| 叙事身份 | `post_turn` 重组记忆 |

### 诚实说明

当前 **没有 `pre_belief`**。  
认知失调若要在“本次更新”中改变精度/阈值，最干净的方式仍是替换 `BeliefEngine`，而不是只用 `post_turn`。

---

## 7. 插件状态

- 每个插件用 namespace：

```python
plugin_state={"rumination": {"count": 3}}
```

- `plugin_state` 进 `session_state_hash`；
- 空 hook 必须保持空；
- 插件不能直接改 `kernel.state` / `kernel.personality` / store；
- 只能通过 `StateDelta`。

---

## 8. 测试

`tests/test_kernel.py`：

- Kernel 不是 CognitiveAgent 子类；
- 能跑一轮 + snapshot；
- 空 hook 与 NoopHook hash 相同；
- `pre_appraisal` 生效；
- `post_retrieval` 被调用；
- `post_turn` 的 affect/belief/plugin_state 生效；
- 同 seed 确定性。

当前全量：**110 passed**。

---

## 9. 还没做

- `snapshots` 表持久化；
- 跨配置 restore（当前拒绝 hash 不匹配）；
- `pre_belief` hook；
- 插件注册/版本/优先级；
- 插件运行时校验；
- 默认 recall gate 的阈值校准；
- 参数敏感性/28 参数；
- Core/Kernel 与旧 `CognitiveAgent` 等价性；
- E2/E3 在 Kernel 上复现。

---

## 10. 一句话

> **Kernel 是“固定主循环 + 四个 hook + plugin_state + export/restore”的可运行内核；它还没有 snapshots 表持久化、插件注册和外部验证。**
