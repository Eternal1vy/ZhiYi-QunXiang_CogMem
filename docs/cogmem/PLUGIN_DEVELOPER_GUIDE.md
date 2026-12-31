# 知忆 Kernel 插件开发者指南

> 版本：`0.1.0-alpha`  
> 对象：给其他组员开发“其他认知心理学现象”插件  
> 核心原则：**主循环固定、变更显式、执行可复现。**

---

## 0. 一分钟版本

```python
from cogmem.kernel import HookBinding, PluginManifest, PluginRegistry
from cogmem.kernel.examples import RuminationPlugin

reg = PluginRegistry()
reg.register(
    PluginManifest(
        name="rumination",
        hooks=("post_retrieval", "post_turn"),
        state_namespace="rumination",
    ),
    RuminationPlugin(),
)

kernel = Kernel(..., plugin_registry=reg)
```

插件不能直接改 `kernel.state`；只能返回：

- `AppraisalPatch`
- `RetrievalResult`
- `BeliefPatch`
- `StateDelta`
- `MemoryPatch`

---

## 1. 安装与运行

```powershell
python -m pip install -e ".[dev,llm]"
$env:PYTHONPATH='src'
python -m pytest -q
```

最小 smoke：

```python
from cogmem.kernel import Kernel
from cogmem.core import CoreConfig
from cogmem.clock import ManualClock
from cogmem.embeddings import HashingEmbedder
from cogmem.llm import MockLLM
from cogmem.memory.store import SQLiteStore
from cogmem.personas import make_profile

p = make_profile("balanced")
k = Kernel(
    p.personality,
    core_config=CoreConfig(),
    store=SQLiteStore(":memory:"),
    embedder=HashingEmbedder(384),
    llm=MockLLM(),
    clock=ManualClock(),
)
k.step("今天例会上我的方案被否决了。", scene="例会")
print(k.snapshot())
```

---

## 2. 六个 Stage

Kernel 固定顺序，插件只能选挂哪个 Stage：

| Stage | 时机 | 适合的现象 |
|---|---|---|
| `pre_appraisal` | 事件 appraisal 前 | 注意偏向、重评 |
| `pre_encode` | 记忆写入前 | 编码偏向、峰终编码 |
| `post_retrieval` | 检索后、R→Z 前 | 心境一致、反刍、侵入 |
| `pre_belief` | B 更新前 | 认知失调、动机性推理 |
| `post_turn` | 单轮结束后 | turn-level 反思、情绪调节 |
| `post_episode` | 整段 episode 结束 | episode-level 峰终、叙事重组 |

`post_episode` 必须显式触发：

```python
kernel.start_episode()
kernel.step(event1)
kernel.step(event2)
kernel.end_episode()
```

---

## 3. Hook 签名

```python
class TurnHooks(Protocol):
    def pre_appraisal(self, ctx: TurnContext) -> AppraisalPatch | None: ...

    def pre_encode(self, ctx: TurnContext, memory: MemoryItem) -> MemoryPatch | None: ...

    def post_retrieval(self, ctx: TurnContext, result: RetrievalResult) -> RetrievalResult | None: ...

    def pre_belief(self, ctx: TurnContext) -> BeliefPatch | None: ...

    def post_turn(self, ctx: TurnContext) -> StateDelta | None: ...

    def post_episode(self, ctx: EpisodeContext) -> StateDelta | None: ...
```

不需要的 hook 可以不实现；`CompositeHooks` 会跳过。  
但 manifest 里声明的 hook 必须真实存在。

---

## 4. 状态变更契约

### `AppraisalPatch`

```python
AppraisalPatch(appraisal=Affect(...))
```

只改 appraisal，不改 PE。

### `StateDelta`

```python
StateDelta(
    affect=Affect(...),
    beliefs={"people_trustworthy": -0.2},
    memory_append=(MemoryItem(...),),
    memory_patch=(MemoryPatch(...),),
    plugin_state={"my_plugin": {"count": 1}},
)
```

### `MemoryPatch`

```python
MemoryPatch(
    memory_id="mem_...",
    importance_delta=0.1,
    affect=Affect(...),
    tags=("peak_end",),
    reason="peak-end adjustment",
)
```

规则：

- 只能改 `importance_delta / affect / tags`；
- 不能改 `content / embedding / source_ids`；
- 只能 patch 当前 episode 的 active memory；
- `importance_delta` 写入 `importance_adjustment`，**不重写 encoded I**；
- 冲突默认拒绝并记录。

### `EpisodeContext`

```python
EpisodeContext(
    episode_id=...,
    turns=(...),
    memory_ids=(...),
    memories=(...),
    affect_trajectory=(...),
)
```

用于 `post_episode` 回顾整段经历。

---

## 5. 写一个插件

### 5.1 目录

```text
my_plugin/
  manifest.json
  plugin.py
  scenario.yaml
  results.csv
  README.md
```

### 5.2 `plugin.py`

```python
from cogmem.kernel import StateDelta, TurnContext, EpisodeContext
from cogmem.types import Affect


class MyPlugin:
    def pre_appraisal(self, ctx: TurnContext):
        return None

    def pre_encode(self, ctx: TurnContext, memory):
        return None

    def post_retrieval(self, ctx: TurnContext, result):
        return result

    def pre_belief(self, ctx: TurnContext):
        return None

    def post_turn(self, ctx: TurnContext):
        count = ctx.plugin_state.get("my_plugin", {}).get("count", 0)
        return StateDelta(
            plugin_state={"my_plugin": {"count": count + 1}},
        )

    def post_episode(self, ctx: EpisodeContext):
        return None
```

### 5.3 `manifest.json`

```json
{
  "name": "my_plugin",
  "version": "0.1.0",
  "kernel_version": "0.1.0-alpha",
  "plugin_schema_version": "1.0",
  "hooks": ["post_turn"],
  "priority": 100,
  "state_namespace": "my_plugin",
  "metrics": ["..."],
  "falsifier": "..."
}
```

### 5.4 注册

```python
from cogmem.kernel import PluginManifest, PluginRegistry

reg = PluginRegistry()
reg.register(
    PluginManifest(
        name="my_plugin",
        hooks=("post_turn",),
        state_namespace="my_plugin",
        plugin_schema_version="1.0",
        priority=100,
    ),
    MyPlugin(),
)
kernel = Kernel(..., plugin_registry=reg)
```

### 5.5 直接 HookBinding

如果不想用 registry：

```python
from cogmem.kernel import HookBinding

kernel = Kernel(
    ...,
    hooks=[HookBinding("my_plugin", MyPlugin(), priority=100)],
)
```

裸 `hooks=[MyPlugin()]` 也可以，但审计名会是 `anonymous-0`。

---

## 6. 两个参考插件

### 6.1 RuminationPlugin（hook 扩展）

- 挂 `post_retrieval` + `post_turn`；
- 负性状态下增加 `plugin_state["rumination"]["count"]`；
- 下一轮检索优先负性记忆。

### 6.2 PeakEndPlugin（episode 扩展）

- 挂 `post_episode`；
- 从 `EpisodeContext.memories` 找 peak/end；
- 返回 `memory_patch` 修改 `importance_adjustment`。

### 6.3 PeakEndEncoder（组件扩展）

- 通过 `CoreComponents(encoder=...)` 替换编码器；
- 不依赖 hook；
- 适合“编码整体重写”，不是插件。

---

## 7. 测试清单

提交前必须做：

- [ ] `manifest.hooks` 与实际方法一致；
- [ ] 空 hook 不改变 `session_state_hash`；
- [ ] 有效 hook 只改声明的字段；
- [ ] 不直接改 `kernel.state` / store；
- [ ] `plugin_state` 用 namespace；
- [ ] 同 seed 结果可复现；
- [ ] 有 `scenario.yaml`；
- [ ] 有 `expected signature`；
- [ ] 有 falsifier；
- [ ] 有 `results.csv`（配对差 + wins）。

建议命令：

```powershell
$env:PYTHONPATH='src'
python -m pytest tests/test_plugin_registry.py tests/test_kernel.py -q
```

---

## 8. 提交格式

```text
plugins/<name>/
  manifest.json
  plugin.py
  scenario.yaml
  expected_signature.md
  results.csv
  README.md
  tests/
```

`README.md` 至少包含：

```text
## 现象
## 操纵
## 预期签名
## 证伪条件
## 使用 stage
## plugin_state
## 结果
## 失败案例
```

---

## 9. 当前限制（alpha）

- Kernel 是 `0.1.0-alpha`，不是稳定 API；
- 全局 gate 默认关闭；Qwen 1024 有 `RecallPolicy.for_qwen()`（阈值 0.7）；
- Qwen 阈值不能用于 BGE/OpenAI，必须重校准；
- `CoreConfig` 46 字段，目标 30–35 尚未达到；
- 外部 LongMemEval/B1/B2 未接；
- 跨配置 restore 会拒绝；
- 裸 `hooks` 是 anonymous；插件优先走 registry；
- `PeakEndEncoder` 仍是原型，affect blend 使用 observed，不是 state。

---

## 10. 不要做

- 不要改 `Kernel.step` 顺序；
- 不要让插件直接改 `kernel.state` / `kernel.personality` / store；
- 不要改 `content` / `embedding` / `source_ids`；
- 不要声明未实现的 hook；
- 不要在 `post_turn` patch 非当前 episode 记忆；
- 不要用同一个 `plugin_state` namespace 抢写；
- 不要把 gate 阈值硬编码进插件。

---

## 11. 最小提交示例

```text
plugins/peak_end/
  manifest.json
  plugin.py
  scenario.yaml
  expected_signature.md
  results.csv
  README.md
```

`manifest.json`：

```json
{
  "name": "peak_end",
  "version": "0.1.0",
  "kernel_version": "0.1.0-alpha",
  "plugin_schema_version": "1.0",
  "hooks": ["post_episode"],
  "priority": 20,
  "state_namespace": "peak_end",
  "metrics": ["importance_adjustment"],
  "falsifier": "gain=0 时 importance_adjustment 不应上升"
}
```

---

## 12. 一句话

> **插件不是改 Kernel，而是在固定 Stage 上返回显式 patch/delta；你负责现象和证据，Kernel 负责顺序、状态、审计和可复现性。**
