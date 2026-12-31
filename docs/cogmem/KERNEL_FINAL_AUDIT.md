# Kernel 最终审查

> 日期：2026-12-11  
> 对象：`src/cogmem/kernel/`、`src/cogmem/retrieval/`、`src/cogmem/memory/`  
> 测试：**110 passed**  
> 数据：`runs/kernel_causal/master.csv`（1746 行）  
> 结论：**可以作为 alpha 研究内核交给组员；还不能作为稳定插件平台或已验证模型上线。**

---

# 0. 一页结论

| 问题 | 结论 |
|---|---|
| 单 agent 能完整跑一轮吗？ | ✅ |
| 能从 0h restore 到 30d 吗？ | ✅ 12/12 hash 一致 |
| 能替换组件吗？ | ✅ retriever / encoder / affect / belief |
| 能挂插件吗？ | ✅ 6 个 stage + registry |
| 插件能改记忆吗？ | ✅ 只能白名单 patch，有审计 |
| 插件异常会炸 kernel 吗？ | ❌ 已隔离 |
| 插件顺序可控吗？ | ✅ registry priority；直接 hooks 可用 HookBinding |
| 插件版本不一致能 restore 吗？ | ❌ 故意拒绝 |
| gate 默认开启了吗？ | ❌ 全局默认关闭；Qwen 1024 已校准出 0.7 preset |
| 参数最小化了吗？ | ❌ 仍 46 字段 |
| 外部效度验证了吗？ | ❌ |

**一句话：**

> **Kernel v1 功能上已经“能跑、能恢复、能扩展”，但平台治理和科学验证还差最后一层。**

---

# 1. 当前能力

## 1.1 主循环

```text
event
→ observed / evidence
→ PE（pre-state，只算一次）
→ pre_appraisal
→ Z_event
→ R（gate → rank → margin/top-p/k_max）
→ post_retrieval
→ Z_recall（仅 k>0）
→ G
→ encode
→ pre_encode（写入前）
→ B update（事件 stance）
→ R→M pulse
→ optional System 2
→ post_turn
→ episode end: post_episode
→ snapshot
```

## 1.2 状态

- **M**：强度、重要性、importance_adjustment、pulse、affect、stance、validity；
- **Z**：V-A-U；
- **B**：stance、confidence、图；
- **R**：五路分数 + MMR + 可选 gate；
- **plugin_state**：进 snapshot/hash；
- **plugin_audit**：记录 patch。

## 1.3 生命周期

- `snapshot`：只读；
- `export_state` / `restore_state`：完整状态；
- `persist_snapshot` / `restore_snapshot`：SQLite `snapshots` 表；
- `start_episode` / `end_episode`：episode 边界；
- `tick`：维护/衰减；
- 跨配置 restore：**拒绝**（config hash / plugin schema 不一致）。

## 1.4 扩展面

| 扩展 | 状态 |
|---|---|
| 组件替换 | ✅ 4 个 |
| Hook stage | ✅ 6 个 |
| 插件 registry | ✅ priority / enable / disable |
| 异常隔离 | ✅ |
| MemoryPatch | ✅ 白名单 + 审计 |
| EpisodeContext | ✅ |
| PeakEndEncoder | ✅ 原型 |
| RuminationPlugin | ✅ 原型 |
| PeakEndPlugin | ✅ 原型 |

---

# 2. 验证状态

## 2.1 测试

- 全量：**110 passed**；
- 覆盖：主循环、hooks、restore、snapshot 表、assistant 索引、validity、插件优先级、异常隔离、PeakEnd/Rumination、memory patch。

## 2.2 实验数据

`runs/kernel_causal/master.csv`：**1626 行**。

主要结果：

| 机制 | 结果 |
|---|---|
| B→R | 相对 stance 门控；K1-control 开 gate 后 control 目标 0/3 |
| R→Z | c_R 驱动；gain 斜率 0 / .11 / .33 |
| M→R | 强度强、排名弱；30d ratio 1.24，90d 同 γ 0.90 |
| R→M | pulse 与 spacing 成立 |
| Z→R | affect 通道；scene-only 需换操纵 |
| Z→B | U 通道，可消融 |
| B→Z | 只改 U，不改 V |
| R→B | 有先验记忆时 stance 生效；confidence 模式可选 |
| System2 | reflection 降 U |
| Restore | 1/7/30d 12/12 hash 一致 |
| E1 | invalidate 当前 96/96、历史 96/96 |
| E6 | assistant 索引 rank 1.67→1.33，弱 |
| Gate | hashing 不可校准；Qwen 1024 校准为 0.7，held-out 通过 |

---

# 3. 最终审查发现

## 3.1 已解决

- Restore 不是缺口；
- snapshots 表已落库；
- validity/invalidate 已有；
- 插件原型已跑通；
- `pre_encode` 已改为真正写入前；
- MemoryPatch 白名单、审计、episode scope；
- 冲突默认拒绝；
- 异常隔离；
- manifest 实际 hooks 校验；
- plugin schema version 严格拒绝。

## 3.2 仍需注意

### A. `plugin_name` 尚未可靠注入审计

当前 audit 有：

```text
stage / memory_id / reason / old/new / applied
```

但没有可信的 `plugin_name`。  
因为 `CompositeHooks` 只拿到 hook 对象，没有绑定 manifest name。

**影响：** 能追溯“哪个 stage 改的”，还不能追溯“哪个插件改的”。

### B. 直接 `hooks=[...]` 现在可用 HookBinding

```python
HookBinding(name="peak_end", plugin=..., priority=5)
```

裸 hook 仍标 `anonymous`；显式 binding 有名字和 priority。

### C. `PeakEndEncoder` 是原型

它用 `observed` 代替当前 state 做 affect blend；  
若要严格等价 core encoder，需要把 `state` 传入 Encoder 协议。

### D. gate 默认策略

- hashing 上阈值不可区分；
- Qwen 1024 已校准：`gate_threshold=0.7`，calibration 9/9、0/6，held-out 9/9、0/3；
- 但仍不把 gate 全局默认打开，因为阈值 embedding-specific；
- 默认 top-k 仍可能“被迫想起”。

### E. 参数仍 50

- 目标 30–35 未达成；
- 参数筛查显示不能靠 ±20% 无差别删除；
- `validity` 是结构策略，不是连续参数。

### F. 外部效度

- 无 LongMemEval / B1 / B2；
- 无人工评分；
- 全部 mock/hashing。

---

# 4. 上线判断

## 可以上线为 alpha

适合：

- 组员在自己的分支上加现象插件；
- 用 registry + manifest；
- 用 `post_turn` / `post_episode` / `memory_patch`；
- 用 fixture 做内部实验。

## 不能上线为稳定平台

原因：

1. plugin identity 审计不完整；
2. 裸 hooks 仍是 anonymous（显式 HookBinding 已支持）；
3. gate 默认策略未定；
4. 参数未瘦身；
5. 跨配置 restore 拒绝；
6. 外部效度未验。

## 不能称为“已验证模型”

因为：

- 核心机制有内部证据；
- 但外部 benchmark、人工评分、真实用户都没有。

---

# 5. 交付给组员的规范

## 5.1 插件必须带

```text
manifest.json
plugin.py
scenario.yaml
expected_signature.md
results.csv
README.md
```

## 5.2 manifest 最低字段

```json
{
  "name": "...",
  "version": "0.1.0",
  "kernel_version": "0.1.0-alpha",
  "plugin_schema_version": "1.0",
  "hooks": ["post_turn"],
  "priority": 100,
  "state_namespace": "...",
  "metrics": ["..."],
  "falsifier": "..."
}
```

## 5.3 禁止

- 直接改 `kernel.state` / `personality` / store；
- 改 content / embedding / source_ids；
- 声明未实现的 hook；
- 在 `post_turn` 里 patch 非当前 episode 记忆；
- 依赖未声明的 plugin_state。

---

# 6. 发布 checklist

- [x] 一轮主循环可跑
- [x] export/restore hash 一致
- [x] snapshots 表
- [x] validity / invalidate
- [x] 4 个组件替换
- [x] 6 个 stage
- [x] PeakEnd / Rumination 原型
- [x] 异常隔离
- [x] priority / enable / disable
- [x] manifest hook 校验
- [x] memory patch 白名单/审计/冲突拒绝
- [ ] plugin_name 注入审计
- [x] direct hooks priority（HookBinding）
- [ ] gate 默认策略
- [ ] 参数 30–35
- [ ] 外部验证

**当前可发布：`0.1.0-alpha`。**

---

# 7. 复现

```powershell
$env:PYTHONPATH='src'
python -m pytest -q
python scripts/restore_trajectory.py
python scripts/parameter_sensitivity.py
python scripts/kernel_causal_validation.py
python scripts/kernel_causal_validation_2.py
```

数据：

- `runs/kernel_causal/master.csv`
- `runs/kernel_causal/README.md`
- `docs/EXPERIMENT_REGISTRY.md`
- `docs/KERNEL_MASTER_REPORT.md`

---

# 8. 最终一句话

> **Kernel 已经具备“单 agent 研究内核 + alpha 插件宿主”的完整功能；还不是“稳定插件平台”，更不是“已验证模型”。**
