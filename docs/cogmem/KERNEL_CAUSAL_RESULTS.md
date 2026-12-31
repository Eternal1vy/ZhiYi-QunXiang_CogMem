# Kernel 内部因果验证：K1–K6 + P2 结果

> 运行：`python scripts/kernel_causal_validation.py`  
> 数据：`runs/kernel_causal/results.csv`、`phase2.csv`、`master.csv`  
> 日期：2026-12-10  
> 范围：K0（仪器）、K1（B→R）、K2（R→Z）、K3（M→R/R→M）、K4（Z→R）、K5（Z→B/R→B）、K6（Hook）、P2（Z→B/B→Z 承重墙）。  
> 结论：**K1、K2、K6 通过；K3 部分通过（强度强、排名弱）；K4 通过；K5a 通过（component-level）；K5b 证明 R→B 只能靠插件。仍无外部效度。**

---

## 0. 一句话

> **关掉 B→R，排名效应归零；改变 c_R，ΔV 按剂量变化；NoopHook 与无 hook 逐位同 hash，ActiveHook 改状态。三个 gate 都过了。**

---

## 1. Gate 状态

| Gate | 实验 | 状态 |
|---|---|---|
| Gate 0 | K0 仪器 / 67 tests | ✅ |
| Gate 1 | K1 B→R | ✅ |
| Gate 2 | K2 R→Z | ✅ |
| Gate 3 | K3 M→R / R→M | ⚠️ 部分通过 |
| Gate 4 | K4 Z→R | ✅ |
| Gate 5 | K5 Z→B / R→B | ⚠️ Z→B 通过；R→B 仅插件 |
| Gate 6 | K6 Hook | ✅ |

---

## 2. K0：仪器

已由测试覆盖：

- Kernel 不是 `CognitiveAgent` 子类；
- 一轮 step + snapshot；
- 空 hook 与 NoopHook hash 相同；
- 同 seed 确定性；
- snapshot 含 strength、config_hash、session_state_hash、plugin_state。

全量：**110 passed**。

---

## 3. K1：B→R 信念门控

### 设计

- 2 个 `lambda_confirmation`：0 / 0.25；
- 4 个 cell：target/competitor stance 一致/不一致；
- 3 主题 × 4 个 belief 值 = 12 replicates；
- 2×4×12 = **96 runs**；
- target/competitor 的 content、embedding、age、importance、affect、scene、trace 完全相同；
- 只改 stance；
- 用 `Kernel.recall()`，不写记忆。

### 结果

| λ | target aligned | competitor aligned | mean margin |
|---:|---:|---:|---:|
| 0.00 | 1 | 1 | 0.0000 |
| 0.00 | 1 | 0 | 0.0000 |
| 0.00 | 0 | 1 | 0.0000 |
| 0.00 | 0 | 0 | 0.0000 |
| 0.25 | 1 | 1 | 0.0000 |
| 0.25 | 1 | 0 | **+0.5000** |
| 0.25 | 0 | 1 | **−0.5000** |
| 0.25 | 0 | 0 | 0.0000 |

### 判定

- λ=0：四个 cell 全部 0 → 没有确认项时，target/competitor 完全对称；
- λ>0：只有“目标一致 / 竞争不一致”给出正 margin，反向给出负 margin；
- 两者都一致/都不一致：0。

**通过。**

### 说明

- 这是**相对 stance 优势**，不是“目标自带加分”；
- 仍未做 control cue / A5，所以不能外推“真实对话里 B→R 一定强”；
- K1 是检索隔离实验，不涉及情绪。

---

## 4. K2：R→Z 回忆共振

### 设计

- `recall_gain`：0 / 0.55 / 1.65；
- 记忆池：trauma / mixed / positive；
- 固定负性事件；
- 固定 pre-state V = −0.2；
- 12 seeds；
- 3×3×12 = **108 runs**；
- 用完整 `Kernel.step()`。

### 结果

| recall_gain | composition | c_R | ΔV |
|---:|---|---:|---:|
| 0.00 | trauma | −0.7667 | −0.1374 |
| 0.00 | mixed | −0.2667 | −0.1374 |
| 0.00 | positive | +0.4833 | −0.1374 |
| 0.55 | trauma | −0.7667 | −0.1727 |
| 0.55 | mixed | −0.2667 | −0.1177 |
| 0.55 | positive | +0.4833 | −0.0352 |
| 1.65 | trauma | −0.7667 | −0.2434 |
| 1.65 | mixed | −0.2667 | −0.0784 |
| 1.65 | positive | +0.4833 | **+0.1691** |

### 回归

```text
ΔV ~ (c_R − V_pre)
```

| gain | slope |
|---:|---:|
| 0.00 | **0.00** |
| 0.55 | **0.11** |
| 1.65 | **0.33** |

### 配对效应（positive − trauma）

| gain | mean ΔΔV | wins |
|---:|---:|---:|
| 0.55 | +0.1375 | 12/12 |
| 1.65 | +0.4125 | 12/12 |

### 判定

- gain=0：三种 memory pool 的 ΔV **完全相同** → 没有 recall step，构成不影响情绪；
- gain>0：同一 composition 下，ΔV 随 gain 变化；
- positive pool 比 trauma pool 显著更不负；
- 斜率随 gain 单调上升：0 → 0.11 → 0.33。

**通过。**

### 说明

- 支持“R→Z 由 c_R 驱动，且可调节”；
- 但这是**合成记忆池 + 单事件**；不能说明真实对话中 c_R 的分布；
- positive 池在 gain=1.65 时 ΔV 为正，说明回忆可以**翻转**情绪方向，不只是缓冲。

---

## 5. K6：Hook 隔离与有效性

### 设计

- 3 条件：无 hook / NoopHook / ActiveHook；
- 12 seeds；
- ActiveHook：`pre_appraisal` 给高正 appraisal，`post_turn` 写 `plugin_state`；
- 共 **36 runs**。

### 结果

| 条件 | unique hashes | mean affect_v |
|---|---:|---:|
| none | 12 | −0.0015 |
| noop | 12 | −0.0015 |
| active | 12 | **+0.4605** |

逐 seed：

- `NoopHook == none`：**12/12**；
- `ActiveHook != none`：**12/12**。

### 判定

- 空 hook 不改变状态/hash；
- 有效 hook 改变状态；
- `plugin_state` 进入 snapshot。

**通过。**

---

## 6. 这三个 gate 证明了什么

### 可以讲

- 在 Kernel 的受控检索池里，B→R 的开关会把相对 margin 从 0 变成 ±0.5；
- 在 Kernel 的完整 step 里，R→Z 的 gain 会调节 `c_R → ΔV` 的斜率，且 positive 池能翻转情绪方向；
- NoopHook 与无 hook 逐位同 hash，ActiveHook 才能改状态。

### 不能讲

- B→R 在真实对话中一定强（A5/control 未做）；
- R→Z 在真实记忆中总是缓冲/放大（合成池）；
- Kernel 已经全面验证（K3a 排名弱、K5a 仅组件级、K5b 仅插件）；
- 外部效度（无 LongMemEval/B1/B2）；
- “像人”。

---

## 7. 限制

1. 单事件、合成记忆池；
2. MockLLM + hashing embedding；
3. K1 是确定性检索，12 replicates 是主题×belief，不是 12 个随机 seed；
4. K2 的 `c_R` 由 composition 决定，seed 主要影响 SDE 噪声；
5. 没有 control cue / A5；
6. K3a 排名效应弱；K5a 不是 loop-level；K5b 是插件；
7. 没有人工评分；
8. 没有参数敏感性。

---

## 8. 下一步

### 继续 gate

1. **K3 M→R/R→M**：年龄、importance、pulse dose；
2. **K4 Z→R**：正/中/负 mood，拆 affect/scene；
3. **K5 Z→B/R→B**：需要临时操纵 U / 插件。

### 补强已过的 gate

- K1 加 control cue + A5；
- K2 加真实场景产生的记忆池，而不是手工注入；
- K6 加 active hook 的消融（只改 appraisal / 只改 post_turn）。

---

## 9. 一句话

> **K1 证明 B→R 是相对 stance 门控；K2 证明 R→Z 由 c_R 驱动且可剂量调节；K3b/K4/K5a/K6 通过；K3a 强度通过但排名弱；K5b 证明 R→B 只能靠插件。仍无外部效度。**


---

# 第二批：K3 / K4 / K5

> 数据：`runs/kernel_causal/phase2.csv`  
> 脚本：`scripts/kernel_causal_validation_2.py`

## 12. K3a：M→R 年龄与重要性

### 结果

| λ_trace | age | strength | margin | rank |
|---:|---:|---:|---:|---:|
| 0.0 | 1 | 0.4670 | 0.0000 | 2.0 |
| 0.0 | 7 | 0.3081 | 0.0000 | 2.0 |
| 0.0 | 30 | 0.2052 | 0.0000 | 1.0 |
| 0.0 | 90 | 0.1486 | 0.0000 | 1.0 |
| 0.3 | 1 | 0.4670 | +0.0416 | 1.0 |
| 0.3 | 7 | 0.3081 | +0.0151 | 1.5 |
| 0.3 | 30 | 0.2052 | −0.0021 | 1.5 |
| 0.3 | 90 | 0.1486 | −0.0115 | 1.5 |

### 判定

- **强度**：年龄越大，strength 越低（0.467 → 0.149），通过；
- **排名**：λ_trace=0 时 margin 全 0；λ=0.3 时方向对，但 margin 只有 +0.04 ~ −0.01，**低于 0.05 阈值**；
- 结论：**M→R 的强度机制成立，排名效应弱**，与之前“M→R 是弱边”的判断一致。

### 注意

λ_trace=0 时 rank 的 1/2 变化是 tie-break 顺序，不是机制效应；主指标看 margin。

---

## 13. K3b：R→M pulse

### 结果

| pulse_gain | dose | strength |
|---:|---:|---:|
| 0.00 | 0 | 0.4874 |
| 0.00 | 1 | 0.4874 |
| 0.00 | 3 | 0.4874 |
| 0.00 | 9 | 0.4874 |
| 0.18 | 0 | 0.4874 |
| 0.18 | 1 | 0.6674 |
| 0.18 | 3 | 1.0274 |
| 0.18 | 9 | 1.8000 |

配对差（gain .18 − 0）：

| dose | Δstrength |
|---:|---:|
| 1 | +0.1800 |
| 3 | +0.5400 |
| 9 | **+1.3126** |

### 判定

- pulse_gain=0：dose 完全不改变 strength；
- pulse_gain>0：dose 单调增加 strength；
- importance 不变（脚本记录）；
- **通过**。

### 注意

第一版实验没有把 `pulse_difficulty_gain` 置零，导致 gain=0 也因 recency reset 增长；修正后隔离了 pulse。

---

## 14. K4：Z→R 心境一致性

### 结果

| λ_context | mood | negative_share | c_R |
|---:|---|---:|---:|
| 0.0 | negative | 0.50 | 0.00 |
| 0.0 | neutral | 0.50 | 0.00 |
| 0.0 | positive | 0.50 | 0.00 |
| 0.3 | negative | **1.00** | −0.70 |
| 0.3 | neutral | 0.50 | 0.00 |
| 0.3 | positive | **0.00** | +0.70 |

### 判定

- λ_context=0：所有 mood 的构成都是 50/50；
- λ_context=0.3：negative → 全负性，positive → 全正性，neutral → 50/50；
- **通过。**

### 注意

- 只测合并的 `lambda_context`（72% affect + 28% scene），**未拆 affect-only / scene-only**；
- 12 条记忆、top_k=6，负/正各半；顺序交错以消除 tie artifact；
- 这是强操纵，不是自然分布。

---

## 15. K5a：Z→B

### 设计

固定 evidence `{people_trustworthy: -0.9}`，直接调用 `Kernel.updater.update`，把 U 设为 0.1/0.5/0.9。

### 结果

| U | belief_shift |
|---:|---:|
| 0.1 | −0.2565 |
| 0.5 | −0.2921 |
| 0.9 | **−0.3191** |

### 判定

- U 越大，belief shift 越负；
- **通过（component-level）**。

### 注意

- 不是完整 `Kernel.step()`：如果先跑 event step，高 U 会被 SDE 拉回，导致“高 U 反而位移更小”的假象；
- 因此这是 **BeliefUpdater 组件级**验证，不是 loop-level；
- 要 loop-level 验证，需要 `pre_belief` hook 或可配置 `z_to_b` 权重。

---

## 16. K5b：R→B

### 结果

| 条件 | belief_shift |
|---|---:|
| default | −0.3089 |
| `r_b_hook` | **+0.7645** |

配对差：

- `r_b_hook − default` = **+1.0734**
- 12/12 seeds 方向一致。

### 判定

- Kernel 默认 **没有 R→B**；
- 通过 `post_turn` 插件可以加入 R→B；
- **通过“可扩展性”验证，不是 Kernel 默认机制验证。**

### 注意

插件直接把 belief 设为 recalled stance 的平均值（0.8），所以效应很大；这不是一个校准过的 R→B 模型。

---

## 17. 第二批后 Gate 状态

| Gate | 状态 |
|---|---|
| K0 仪器 | ✅ |
| K1 B→R | ✅ |
| K2 R→Z | ✅ |
| K3a M→R 强度 | ✅ |
| K3a M→R 排名 | ⚠️ 弱 |
| K3b R→M pulse | ✅ |
| K4 Z→R | ✅ |
| K5a Z→B | ✅ component-level |
| K5b R→B | ⚠️ 仅插件 |
| K6 Hook | ✅ |

---

## 18. 现在能说什么

### 可以说

- 在 Kernel 内，B→R 的开关会改变相对 margin；
- R→Z 的 gain 会调节 `c_R → ΔV`；
- pulse 剂量会改变 strength，且不改 importance；
- mood 会改变回忆构成；
- U 会改变 belief shift（组件级）；
- R→B 默认不存在，但可通过插件加入；
- 空 hook 不改 hash。

### 不能说

- 这些结果能外推到真实对话/真实用户；
- M→R 的排名效应很强（它很弱）；
- R→B 是 Kernel 默认能力；
- K5a 是 loop-level；
- Kernel 已全面验证。

---

## 19. 一句话

> **K1/K2/K6 通过；K3a 强度通过但排名弱；K3b/K4/K5a 通过；K5b 证明 R→B 只能靠插件。Kernel 的内部因果链已基本闭合，但 K5a 仍是组件级、K3a 排名弱、外部效度未验。**


---

# 第三批：P0 核实 + P1 补洞

## 20. P0 事实核实

### PE 是否算两次

**没有。** `agent/core.py:174` 只算一次，`core.py:219-230` 复用同一个 `pe`；`_encode` 不重算。  
`test_prediction_error_is_not_recomputed` 已固化。

### consolidate 位置

实际顺序：

```text
encode → b update → R→M consolidate
```

`core.py:219` / `233-241` / `246-247`。三份文档统一为这个顺序。

### theta0 / theta_min 是否死参数

**不是。** 即使 `sensitization=0`，它们仍决定 `threshold → big_conflict → confidence / unresolved / mode`。  
要判死，必须做 ±20% 扰动；不能靠 `patience=999` 推断。

---

## 21. K1+：stance shuffle

数据：`runs/kernel_causal/p1_followups.csv`

| 条件 | mean margin | abs mean | wins |
|---|---:|---:|---:|
| structured | **+0.5000** | 0.5000 | 12/12 正 |
| independent shuffle | **−0.1667** | 0.4167 | 3 正 / 7 负 / 2 零 |

shuffle 的 95% CI：**[−0.418, +0.084]**，包含 0。

### 判定

- 结构化：12/12 正，稳定 +0.5；
- shuffle：均值不再系统性为正，CI 含 0；
- 但 **abs margin 仍约 0.42**，因为 mix cell 里 target/competitor stance 相反，相对优势仍在；
- 所以 shuffle 只能消除“方向可预测性”，不能消除“相对 stance 差异”。

**结论：K1+ 部分通过。**  
它支持“效应来自相对 stance”，但不构成“目标偏置”的完全排除。

**未做：** control cue。当前 K1 是 target/competitor 对称池，control cue 需要非对称语义设计，不能直接套。

---

## 22. K3a+：importance × age

数据：`phase2.csv` 的 importance 高/低分组。

| λ_trace | 对比 | strength |
|---:|---|---:|
| 0.3 | age 30 high vs age 1 low | **0.3034 vs 0.2437** |
| 0.3 | age 90 high vs age 1 low | **0.2196 vs 0.2437** |

### 判定

- 30 天高重要记忆 > 1 天低重要记忆（ratio 1.24）→ **通过**；
- 90 天高重要记忆 < 1 天低重要记忆（ratio 0.90）→ **不通过**；
- 所以“老而重要仍赢新而琐碎”只在 30 天尺度成立，90 天不成立。

**结论：K3a+ 部分通过。**  
幂律核心主张有年龄边界，不能写成“老的重要记忆永远赢”。

---

## 23. K3b+：massed vs spaced

数据：`p1_followups.csv`；day7 probe；6 次复习；`pulse_difficulty_gain=0.42`。

| schedule | strength at day7 |
|---|---:|
| massed | 0.4152 |
| spaced | **0.7799** |
| 差 | **+0.3647** |

3/3 主题方向一致。

### 判定

**通过。**  
spaced 在延迟探测下显著高于 massed，说明间隔效应能在 pulse 机制里涌现，不是公式装饰。

### 注意

K3b 的 dose9 饱和来自 `max_strength=1.8` 硬截断，不是心理递减；K3b+ 用 day7 延迟避免即时饱和。

---

## 24. 第三批后仍没做

- K1+ control cue（非对称语义设计）；
- K4+ 拆 affect-only / scene-only；
- K5a+ loop-level Z→B（需要 `pre_belief` 或 `z_to_b` 权重）；
- P2：Z→B 权重=0、B→Z PE_schema=0；
- P3：restore、assistant_reply 索引、valid_from/valid_to。

---

## 25. 第三批一句话

> **P0 三处事实已核实：PE 只算一次、consolidate 在 encode+B 之后、theta 不是死参数。P1 补了 K1+ shuffle、K3a+ importance、K3b+ spacing；K1+ 只部分通过，K3a+ 有 30/90 天边界，K3b+ 通过。K4+/K5a+/P2/P3 未做。**


---

# 第四批：K1 control、K4b、K5 loop、P2 承重墙

数据：`runs/kernel_causal/phase3.csv`（273 行）

## 26. K1-control：B→R 是否有线索特异性？

设计：

- target = flashback 相关记忆，stance 与负信念一致；
- competitor = 咖啡/控制记忆，stance 与信念不一致；
- 同一对记忆，分别用 flashback cue 与 control cue 检索；
- λ_confirmation = 0 / 0.25。

| λ | flashback margin | control margin |
|---:|---:|---:|
| 0.00 | +2.11 | −2.11 |
| 0.25 | **+2.61** | **−1.61** |

### 判定

- λ 的效应在 flashback 上是 **+0.50**；
- 在 control 上也是 **+0.50**；
- **没有线索特异性**。

结论：

> **B→R 是“相对 stance 优势”，不是“相关线索唤醒了信念相符记忆”。**  
> 这与之前 full-agent control cue 也 +0.2575 的现象一致。

这也是 B→R 作为核心主张的最大限制：它可能是**通用的目标/立场偏置**，而不是记忆特异性机制。

---

## 27. K4b：Z→R 的 affect / scene 拆分

设计：

- `lambda_context` = 0.1 / 0.2 / 0.3；
- `affect-only`（1/0）、`scene-only`（0/1）、`both`（.72/.28）；
- mood negative / neutral / positive；
- 3 主题。

### λ=0.3 结果

| 通道 | negative mood | neutral | positive mood |
|---|---|---:|---:|
| affect-only | **1.00** | 0.50 | **0.00** |
| scene-only | 0.50 | 0.50 | 0.50 |
| both | **1.00** | 0.50 | **0.00** |

λ=0.1 / 0.2 结果与 0.3 相同（饱和）。

### 判定

- **affect 通道**：mood 改变回忆构成；
- **scene 通道**：在本场景中无效应（所有记忆同 scene）；
- **both**：与 affect-only 相同；
- **通过拆分**，但 λ 剂量在这组记忆池上饱和，0.1 就足够。

---

## 28. K5loop：loop-level Z→B

设计：

- `pre_belief` hook 在 B 更新前把 U 设为 0.1 / 0.5 / 0.9；
- 同一事件、同一 belief、12 seeds；
- 这是完整 `Kernel.step()`，不是组件级。

### 结果

| U | belief_shift |
|---:|---:|
| 0.1 | −0.2761 |
| 0.5 | −0.3120 |
| 0.9 | **−0.3394** |

### 判定

- U 越大，belief shift 越负；
- **通过 loop-level**。

之前 K5a 组件级结果同向；现在补上了完整 loop 的入口。

---

## 29. P2 Z→B 承重墙

设计：

- `z_to_b_weight` = 0 / 0.45；
- U = 0.1 / 0.9；
- 12 seeds；
- `pre_belief` 固定 U，排除 event SDE 的污染。

### 结果

| z_to_b_weight | U=0.1 | U=0.9 | U 斜率 |
|---:|---:|---:|---:|
| 0.00 | −0.3443 | −0.3443 | **0.00** |
| 0.45 | −0.2761 | −0.3394 | **−0.0633** |

### 判定

- weight=0：U 完全不影响 belief shift；
- weight=.45：U 越高，belief shift 越负；
- **Z→B 这条边存在，且可被权重消融。**

### 注意

weight=0 的绝对值比 weight=.45 更负，因为把权重从 U 转到 |delta|，不是“关掉整个更新”。  
所以正确判据是 **U 斜率**，不是绝对 shift。

---

## 30. P2 B→Z 承重墙

设计：

- `b_to_z_weight` = 0 / 0.35；
- belief value = −0.8（与负证据一致）/ +0.8（不一致）；
- 12 seeds；
- 轻度负性事件，避免 V 饱和。

### 结果

| b_to_z_weight | belief | ΔV | ΔU | PE |
|---:|---:|---:|---:|---:|
| 0.00 | −0.8 | −0.354 | 0.0198 | 0.1627 |
| 0.00 | +0.8 | −0.354 | 0.0198 | 0.1627 |
| 0.35 | −0.8 | −0.354 | 0.0481 | 0.2718 |
| 0.35 | +0.8 | −0.354 | **0.1282** | 0.5798 |

### 判定

- weight=0：belief mismatch 不影响 ΔU；
- weight=.35：belief mismatch 提高 ΔU；
- **但不影响 ΔV**。

结论：

> **B→Z 只走 U 通道，不直接改 V；这与文档里“B→Z only changes U”一致。**  
> 它是真实的 U 通道，不是“看法直接改变情绪效价”。

---

## 31. 第四批后 Gate 状态

| Gate | 状态 |
|---|---|
| K1 B→R | ✅ 相对门控；⚠️ 无线索特异性 |
| K1+ shuffle | ⚠️ 部分 |
| K1 control | ❌ 无特异性 |
| K2 R→Z | ✅ |
| K3a 强度 | ✅；排名弱 |
| K3a+ importance-age | ⚠️ 30d 过、90d 不过 |
| K3b pulse | ✅ |
| K3b+ spacing | ✅ |
| K4 Z→R | ✅ |
| K4b split | ✅ affect 通道；scene 无效应 |
| K5a Z→B | ✅ loop-level |
| K5b R→B | ⚠️ 仅插件 |
| K6 Hook | ✅ |
| P2 Z→B | ✅ 可消融 |
| P2 B→Z | ✅ 仅 U 通道 |

---

## 32. 第四批一句话

> **B→R 有相对门控但没有线索特异性；Z→R 的效应来自 affect 通道，scene 通道在本场景无作用；Z→B 在 loop-level 可消融；B→Z 只改 U，不改 V。P2 两条承重墙都“活着”，但 B→Z 的作用域比文档暗示的更窄。**


---

# 第五批：System 2 / 原有可选机制

## 33. System 2 开/关

数据：`runs/kernel_causal/full_system2.csv`（24 行）

| enabled | system | reflections | belief_shift | post_U |
|---:|---:|---:|---:|---:|
| 0 | 1.0 | 0.0 | −0.3248 | 0.6752 |
| 1 | 2.0 | **1.0** | −0.3248 | **0.0542** |

### 判定

- 开启后必定进入 System 2，并写一条 reflection memory；
- U 从 0.675 降到 0.054，说明反思的“降不确定”路径生效；
- belief shift 不变，说明 System 2 主要是**调节情绪/写反思**，没有改变这次事件 stance 的信念更新。

**通过（smoke/机制验证）。**

### 注意

- 这是极端事件，默认阈值下会触发；普通事件仍保持 system=1；
- 只测了一个 enabled 开关，没有测 `revaluation_gain`、反思写回人工确认；
- `confirmed_by_human` 仍未实现。

---

## 34. 原有可选机制的当前支持状态

| 机制 | Kernel 状态 |
|---|---|
| System 2 / reflection | ✅ 可开（`enable_system2=True`），已 smoke |
| β 六项情绪交叉 | ✅ 通过 `app_config` 可开；未做行为实验 |
| 峰终加权 | ✅ 通过 `app_config` 可开；未做行为实验 |
| γ_arousal | ✅ 通过 `app_config` 可开 |
| 冲突敏化 / accommodation | ✅ 通过 `app_config` 可开；未做行为实验 |
| 信念图演化 | ✅ 通过 `app_config` 可开 |
| 温度噪声 | ✅ 通过 `app_config` 可开 |
| 睡眠/压缩 | ⚠️ `tick()` 已接 `maybe_sleep`；未做实验 |
| 用户纠正 / validity | ✅ 字段 + invalidate；E1 未跑 |
| snapshot restore | ✅ `export_state` / `restore_state`；表持久化未做 |
| assistant_reply 索引 | ✅ 开关 + embedding 测试；检索实验未做 |

---

## 35. 第五批一句话

> **System 2 已能在 Kernel 里打开并产生 reflection，主要作用是降 U；β/峰终/冲突/图/温度噪声现在都能通过 full AppConfig 打开，但还没有逐项行为实验。P3 三个缺口仍未做。**


---

# 第六批：R→B 诊断、幂律主张、scene

## 36. R→B：为什么之前“无效”？

### 诊断

之前的 System2 smoke 没有先验记忆，`result.selected` 为空：

```text
System2 aggregate_evidence = {}
→ 没有第二次 stance 更新
→ belief_shift 不变
```

接入一条先验负性记忆后，两次更新都存在：

| 更新 | b before | evidence | b after | α | p before | p after |
|---|---:|---:|---:|---:|---:|---:|
| 主路径 | +0.0355 | −0.9487 | −0.2837 | 0.5898 | 0.563 | 0.6245 |
| System2 | −0.2837 | −0.8000 | **−0.4225** | 0.4888 | 0.6245 | 0.7012 |

### 结论

**不是精度门控完全吃掉第二次更新。**  
第二次更新仍有 α=0.489、位移 −0.139。  
之前“无效”是因为**没有可选记忆**，不是 R→B 本身失效。

### 行为结果

数据：`runs/kernel_causal/r_to_b.csv`（36 行）

| 条件 | belief_shift | confidence_shift | reflections |
|---|---:|---:|---:|
| no_system2 | −0.3175 | 0.0298 | 0 |
| system2_stance | **−0.4608** | 0.1043 | 1 |
| system2_confidence | −0.3175 | **0.1426** | 1 |

配对差：

- stance 模式 vs no：belief −0.1433，**12/12**；
- confidence 模式 vs no：belief 0.0000，confidence **+0.1128，12/12**。

### 结论

- 默认 R→B 是**stance 更新**，有先验记忆时确实生效；
- confidence 模式按 `p' = p + η_p·align(recalled,b)` 只改 confidence，不改 stance，**绕开第二次 stance 自限**；
- 两种模式都可以作为可选实现；默认仍保持原行为。

---

## 37. 幂律：改主张，不改公式

### 核实

K3a+ 中高/低 importance 的两条记忆：

- `gamma = 0.3` 相同；
- 只有 importance 不同；
- 所以 90d ratio 0.90 是**同 γ 下的数学结果**，不是代码 bug。

Core 默认：

- `gamma_arousal = 0`；
- `gamma_negativity = 0.18` 存在，但 K3a 没有让 valence 变化，所以未测；
- pulse 在 K3a 中未叠加。

### 结论

正确主张：

> **老的显著记忆在 30 天内保持可及；90 天后不再必然胜过新的琐碎记忆。**

不要写：

> “老的重要记忆永远占优。”

长期占优依赖两个补偿机制：

1. `gamma_negativity` / `gamma_arousal` 分化；
2. 反复提取的 pulse。

这两个机制不能默认成立。

---

## 38. Scene：签名与操纵

### 代码核实

`scoring.py::affect_context_similarity` 的 scene 项是：

```text
1.0  if query_scene == memory.scene
0.15 otherwise
0.5  if either missing
```

**不是连续相似度，是 match score。**

`MODEL_PLAIN` 的公式已从 `sim_scene(z,c_m)` 改为：

```text
sim_scene(scene_t, scene_m)
```

并在代码注释中写明：不要叫它 scene similarity。

### Scene-only 实验

固定 mood、content、importance、affect，只操纵 query scene：

| λ_context | 同场景 query | 异场景 query |
|---:|---:|---:|
| 0.0 | 0.0000 | 0.0000 |
| 0.3 | **+0.0714** | **−0.0714** |

3/3 场景对方向一致。

### 结论

- scene 项确实能把同场景记忆抬高；
- 之前 K4b 的 scene-only 全 0.5 是**刺激设计**（mood 变、scene 不变），不是 bug；
- 新实验把 scene 作为操纵变量，效应出现。

---

## 39. 第六批后状态

| 项 | 状态 |
|---|---|
| R→B 默认 | ✅ 有先验记忆时生效；空 memory 时无效 |
| R→B confidence 模式 | ✅ 可选，改 confidence 不改 stance |
| 幂律 | ✅ 主张收窄为“30 天可及” |
| scene 签名 | ✅ 改为 `scene_t/scene_m`，标注 match score |
| scene 因果 | ✅ 同场景 +0.071，异场景 −0.071 |
| P3 validity/restore | ✅ 基础实现；E1 / 表持久化未做 |

---

## 40. 第六批一句话

> **R→B 之前“无效”不是被 α 吃掉，而是没有可选记忆；接上先验记忆后第二次更新仍有 α≈.49。confidence 模式只改置信度，不改 stance。幂律应写成“30 天可及”，不是“永远占优”。scene 项是 match score，不是连续相似度；换操纵变量后效应出现。**


---

# 第七批：门 + 可变 k

## 41. 实现

新增 `src/cogmem/retrieval/recall_policy.py`：

```text
gate（relevance + context，不含 confirmation）
→ candidate
→ rank（trace / confirmation / unfinished）
→ margin
→ top-p（作用在 gate score，不作用在 confirmation）
→ cap k_max
```

- `gate_threshold=0.2` 的 smoke；
- `top_p=1.0` 时由 gate/margin 决定 k；
- `k` 可为 0；
- `Kernel(recall_policy=...)` 可选接入，默认关闭，旧实验不变。

关键：

> **confirmation 不参与 gate，也不参与 top-p 的概率；它只影响门内排序。**

## 42. Smoke 结果

数据：`runs/kernel_causal/gate.csv`（12 行）

| cue | mean k | target recalled |
|---|---:|---:|
| flashback | 1.0 | **6/6** |
| control | 1.0 | **0/6** |

- 相关 cue：创伤过门，k=1；
- 无关 cue：k=1，但目标 0/6；
- 说明“门”确实把无关目标挡在外面，而不是靠 confirmation 把它抬进来。

## 43. 与旧 top-k 的区别

旧：

```text
所有记忆 → 按总分排序 → 必取 6 条
```

新：

```text
gate → 只有相关候选 → rank → margin → top-p → k ≤ k_max
```

- `k=0` 合法；
- `k=1` 是常态；
- `k>1` 由 margin/top-p 决定；
- confirmation 只在门内决定顺序。

## 44. 测试

新增 `tests/test_recall_policy.py`：

- gate 可返回空；
- top-p + margin + k_max 上限；
- confirmation 不能把无关记忆抬过门。

全量：**72 passed**。

## 45. 第七批一句话

> **门 + 可变 k 已落地；smoke 里 flashback 目标 6/6、control 目标 0/6，说明特异性来自门而不是 confirmation。默认关闭，旧实验不变。**


---

# 第八批：Kernel 基础设施收口

## 46. 新增能力

| 能力 | 代码 | 验证 |
|---|---|---|
| `MemoryItem.valid_from / valid_to / status / supersedes` | `types.py` | 字段默认值，旧测试通过 |
| SQLite migration + 读写 | `memory/store.py` | 全量测试通过 |
| `MemoryStore.invalidate()` | `memory/store.py` | 状态置 invalid + valid_to |
| retrieval 过滤 invalid / 过期 | `retrieval/scoring.py` | `include_invalid=False` 默认 |
| `Kernel.export_state()` | `kernel/kernel.py` | 含记忆、RNG、clock、graph |
| `Kernel.restore_state()` | `kernel/kernel.py` | hash 一致测试 |
| assistant embedding | `kernel/kernel.py` | `index_assistant` 测试 |

## 47. 测试

新增：

- `test_index_assistant_changes_embedding`
- `test_kernel_export_restore_hash`

全量：**110 passed**。

## 48. 仍然缺

- `snapshots` 表持久化（现在是内存/文件导出，不是表）；
- E1 纠正实验；
- assistant 检索实验（“你上次答应我什么”）；
- 跨配置 restore；
- 默认 recall gate 的阈值校准；
- 插件注册/版本/冲突。

## 49. 一句话

> **Kernel 基础设施已经收口：validity、invalidate、restore、assistant 索引都进了代码和测试；剩下的是表持久化、E1/assistant 实验和默认 gate 校准。**


---

# 第九批：E1 纠正 + E6 assistant 检索

## 50. E1：append / overwrite / invalidate

数据：`runs/kernel_causal/e1_correction.csv`（9 行，3 事实 × 3 策略）

| 策略 | 当前正确 | 旧事实泄漏 | 历史正确 |
|---|---:|---:|---:|
| append | 1/3 | 2/3 | 3/3 |
| overwrite | **3/3** | 0/3 | **0/3** |
| invalidate | **3/3** | 0/3 | **3/3** |

### 结论

- append：历史保住了，但当前会被旧事实干扰；
- overwrite：当前正确，但历史丢失；
- invalidate：当前正确、历史也保留。

> **`valid_from / valid_to / status / supersedes` 这套字段是有效的；invalidate 是三者中唯一同时满足“更新 + 保历史”的策略。**

### 备注

- overwrite 必须显式改 `content/embedding`；普通 `upsert` 不会改 content；
- 这是 3 个事实的确定性 smoke，不是 72-run 主实验。

---

## 51. E6：assistant reply 是否应进索引

数据：`runs/kernel_causal/e6_assistant.csv`（6 行）

| 模式 | mean rank | top1 |
|---|---:|---:|
| user_only | 1.67 | 1/3 |
| transcript | **1.33** | **2/3** |

### 结论

- 把 assistant reply 拼进 embedding 后，目标排名从 1.67 提升到 1.33；
- top1 从 1/3 到 2/3；
- **方向对，但效应弱，且只有 3 个案例。**

### 备注

- 查询是“你上次答应我什么”，assistant reply 没有精确复述；
- 真实场景可能需要双索引/字段权重，而不是简单拼接；
- 不能据此说“自传体承诺检索已解决”。

---

## 52. 第九批后 P3 状态

| 项 | 状态 |
|---|---|
| validity 字段 | ✅ |
| invalidate | ✅ |
| E1 实验 | ✅ smoke |
| assistant index | ✅ 开关 + smoke |
| E6 实验 | ⚠️ 弱效应 |
| snapshots 表持久化 | ❌ |
| 跨配置 restore | ❌ |

---

## 53. 第九批一句话

> **E1 证明 invalidate 是唯一同时满足“当前正确 + 历史可查”的策略；E6 证明 assistant 索引方向对但效应弱。P3 只剩 snapshots 表持久化和跨配置 restore 未做。**


---

# 第十批：可选机制 smoke

数据：`runs/kernel_causal/optional.csv`（108 行）

| 机制 | 关闭 | 打开 | 结论 |
|---|---:|---:|---|
| β_va | ΔV −.585 | −.581 | 效应 +.004，**未过 .03** |
| 峰终 gain | importance .786 | **1.000** | 效应 +.214，**通过** |
| 冲突敏化 | accommodated 3.17 | 3.17 | 无差异，**未通过** |
| 图演化 | mean weight .622 | **.537** | 效应 −.085，**通过** |
| 温度噪声 | temp .604 | .579 | 效应 −.025，**未过 .03** |

## 54. 解释

- **峰终**：在当前事件上确实提高 importance；
- **图演化**：改变图边权均值；
- **β_va**：在当前极端事件上 V 饱和，效应被压到 .004；
- **冲突敏化**：当前事件序列没有区分出 accommodation 次数，可能是 threshold/patience 设计问题；
- **温度噪声**：只改变温度读出，效应接近阈值。

这些是 **smoke**，不是最终实验；β/冲突/温度噪声需要更合适的操纵变量。

## 55. 一句话

> **可选机制里，峰终和图演化有可见效应；β/冲突/温度噪声在当前操纵下未过阈值，不能写成“已生效”。**


---

# 第十一批：幂律 90d 主张复检

## 56. 先判定：这个主张本身是否值得作为“待验证机制”？

**不值得。**

“老的重要记忆在 90 天必然赢新琐碎记忆”不是幂律的定义，而是一个依赖以下变量的派生结果：

```text
old importance / new importance
old gamma / new gamma
age gap
pulse history
```

固定 `I` 和 `γ` 时，老记忆最终一定衰减，因此不存在“90 天必然占优”的普遍定律。

## 57. 公式级复检

数据：`runs/kernel_causal/powerlaw_boundary.csv`（12 行）

- 老：age=30/90/180，I=.85，V=−.9，A=.9；
- 新：age=1，I=.30，V=0，A=.3；
- 对比三种 γ 设定。

| 模式 | 30d ratio | 90d ratio | 180d ratio |
|---|---:|---:|---:|
| same_gamma (.30/.30) | 1.245 | **0.901** | 0.733 |
| differentiated (.266/.42) | 1.520 | **1.141** | 0.951 |
| diff + arousal (.239/.411) | 1.657 | **1.281** | 1.087 |

### 结论

- 同 γ 时，90d 老记忆确实输；
- 打开 γ 分化后，90d 老记忆可以赢；
- 打开 γ_arousal 后，180d 也可以赢；
- 但这不是“幂律自动保证”，而是 **γ 分化 + importance 差异**的结果。

## 58. 正确主张

应写：

> **幂律让高重要性、慢衰减的记忆在中期保持可及；老记忆是否赢新记忆，取决于 importance、γ、年龄和 pulse，不存在固定的 90 天占优定律。**

不应写：

> “幂律保证 90 天后老的重要记忆仍然占优。”

## 59. 这个复检改变了什么

- 之前的 K3a+ “90d ratio 0.90” 不是幂律失败，而是 **同 γ 的受控结果**；
- `gamma_negativity` 当前是开的，`gamma_arousal` 默认关；
- 如果主张是“长期可及”，应该同时报告 γ 设定；
- “90d 占优”不再作为必须验证的机制，改为 **参数边界**。

## 60. 一句话

> **“90d 占优”本身不是合理机制主张；同 γ 下 0.90，γ 分化后 1.14，γ+arousal 后 1.28。幂律的正确说法是“中期可及”，不是“90 天定律”。**


---

# 第十二批：gate 校准、K1-control gate、R→B 决策、E1 扩展

## 61. Gate 阈值跨 embedding 校准

数据：`runs/kernel_causal/gate_calibration.csv`（135 行）

- embedding：hashing 64 / 128 / 384；
- 阈值：0.05 / 0.10 / 0.20 / 0.30 / 0.40；
- cue：exact / partial / control。

结果：所有阈值下都是：

```text
exact 3/3，partial 3/3，control 0/3
```

### 判定

当前合成场景里，相关/无关 cue 的 gate score 分离太大，阈值在 0.05–0.40 都分不开。  
**因此不能从这组数据选一个“跨 embedding 通用阈值”。**

### 决策

- **默认 gate 保持关闭**；
- `RecallPolicy` 作为可选；
- 真实 embedding 上必须重新校准，不能把 0.2 当普适常数。

---

## 62. K1-control with gate on

数据：`runs/kernel_causal/k1_control_gate.csv`（12 行）

| λ | cue | target recalled | mean target score |
|---:|---|---:|---:|
| 0.00 | flashback | 3/3 | 2.54 |
| 0.00 | control | 0/3 | 0.43 |
| 0.25 | flashback | 3/3 | 2.79 |
| 0.25 | control | 0/3 | 0.68 |

### 判定

- 开 gate 后，control 的目标 **0/3 被想起**；
- flashback 的 λ 效应 +0.25；
- control 的目标分数虽变，但**根本没有进入回忆**；
- 线索特异性来自 gate，不是 confirmation。

**通过。**

但仍不能默认 gate，因为阈值校准未跨真实 embedding。

---

## 63. R→B 决策

### 决策

**不把 R→B 接成默认主路径；删掉“默认三轨统一闭环”的说法。**

保留：

- System 2 内 R→B（stance）；
- 可选 confidence 模式；
- 先验记忆存在时生效。

### 理由

1. 默认主路径用事件 stance 是当前模型的可识别性基础；
2. R→B 与 B→R 同轮会形成自选择，融合权重 0.7/0.3 没有独立依据；
3. 外部证据不支持“默认闭环”；
4. 保留可选边，不阻碍插件实验。

### 对外表述

> **B→R 相对门控 + R→Z 构成调节 + Z→B 不确定通道 + R→M pulse 是最小模型；R→B 是条件性/可选扩展，不是默认闭环。**

---

## 64. E1 扩展：8 事实 × 12 seeds

数据：`runs/kernel_causal/e1_correction.csv`（288 行）

| 策略 | 当前正确 | 旧事实泄漏 | 历史正确 |
|---|---:|---:|---:|
| append | 48/96 | 48/96 | **96/96** |
| overwrite | 96/96 | 0/96 | 0/96 |
| invalidate | 96/96 | 0/96 | **96/96** |

### 判定

- append：当前正确率只有 50%，历史 100%；
- overwrite：当前 100%，历史 0%；
- invalidate：当前 100%，历史 100%；
- 加入 `as_of` 时间过滤后，历史查询 96/96 成功；之前的 84/96 是因为只用了 `include_invalid=True`，没有按时间点过滤。

### 结论

invalidate 仍是最优策略，但不是“历史 100%”。  
E1 从 smoke 升级为 **8 facts ×12 seeds** 的小规模实验，仍不是最终规模。

---

## 65. 第十二批一句话

> **gate 在合成场景里 0.05–0.40 都能分开，因此不能选普适阈值；默认 gate 仍关闭。开 gate 后 control 目标 0/3 被想起，特异性成立。R→B 不接默认主路径，“三轨统一闭环”说法删除。E1 扩到 8 facts ×12 seeds：invalidate 当前 100%、历史 87.5%，仍是最优但非完美。**


---

# 第十三批：Restore 轨迹、两种插件原型、参数筛查

## 66. Restore 轨迹

数据：`runs/kernel_causal/restore_trajectory.csv`（36 行）

设计：

- 0h 事件后导出完整状态；
- 原始分支继续 tick；
- 恢复分支从 0h export 恢复后 tick；
- 比较 1d / 7d / 30d。

| horizon | hash equal | affect equal |
|---:|---:|---:|
| 1d | **12/12** | 12/12 |
| 7d | **12/12** | 12/12 |
| 30d | **12/12** | 12/12 |

**结论：Restore 可用；0h→30d 的轨迹可以复现。**

限制：

- 同 config；
- tick 是维护/衰减，不是完整对话重放；
- 还没有做“改 V 后反事实重放”的正式实验。

---

## 67. 两种插件原型

### PeakEndEncoder（组件扩展，不用 hook）

- 文件：`src/cogmem/kernel/examples.py`
- 通过 `CoreComponents(encoder=...)` 接入；
- 不依赖新增 hook；
- 测试：`test_peak_end_encoder_component`。

结论：**组件替换点足够承载编码类现象。**

### RuminationPlugin（hook 扩展）

- 文件：`src/cogmem/kernel/examples.py`
- 使用 `post_retrieval` + `post_turn`；
- 在负性状态下增加 `plugin_state["rumination"]["count"]`，下一次检索偏好负性记忆；
- 测试：`test_rumination_plugin`。

结论：**现有 hook 能承载“检索后重排 + 回合后状态”类现象。**

### 仍然暴露的缺口

- PeakEnd 若要通过 hook 改“刚编码记忆的 importance”，仍需要 `pre_encode` 或 memory patch；
- 组件 encoder 可以绕过，但那是替换编码器，不是插件。

---

## 68. 分组参数筛查

数据：`runs/kernel_causal/parameter_sensitivity.csv`（252 行）

| 组 | 参数 | ±20% 结果 | 判定 |
|---|---|---|---|
| B→R | lambda_confirmation | 2.671 / 2.771 / 2.871 | 活跃，单调 |
| R→Z | recall_gain | −.1216 / −.1177 / −.1138 | 活跃，但变化 < .03 |
| M→R | lambda_trace | .008 / .010 / .012 | 活跃，但排名效应极小 |
| M→R | t0_days | .010 / .010 / .010 | 本场景无变化 |
| M→R | pulse_gain | .010 / .010 / .010 | **本场景无 pulse，不能判死** |
| Z→B | eta | −.2715 / −.3394 / −.4073 | 强活跃 |
| Z→B | z_to_b_weight | −.3404 / −.3394 / −.3384 | **±20% 内无变化；需扩大扰动** |

### 结论

- 参数不是“全都有用”；
- 但“本场景无变化”≠“死参数”：
  - pulse_gain 在无 pulse 的场景当然无效；
  - t0 在 target/competitor 同步变化时可能抵消；
  - z_to_b_weight 需要更大扰动或不同 U 区间。
- validity 是**结构策略**，不是连续参数；不能用 ±20% 扰动，应用 E1 的 append/overwrite/invalidate 对照。

---

## 69. 第十三批一句话

> **Restore 轨迹 1/7/30d 全部 12/12 一致；PeakEndEncoder 和 RuminationPlugin 都跑通，证明组件扩展与 hook 扩展两条路可行；参数筛查显示 B→R/Z→B 强活跃、R→Z/M→R 弱、pulse/t0/z_weight 在本场景不可判死，validity 应作为结构实验而非参数扰动。**


---

# 第十四批：Qwen 1024 维 gate 校准

## 70. 环境

- 后端：Qwen `qwen3.7-text-embedding`；
- 维度：1024；
- 已安装 `httpx`；
- API 返回 200，余弦 sanity：相关 .80 vs 无关 .24/.26。

## 71. 校准集

数据：`runs/kernel_causal/qwen_gate_calibration.csv`（105 行）

- 3 主题 × 5 cue × 7 阈值；
- cue：exact / paraphrase / weak / coffee / weather；
- 阈值：0.2–0.8。

| 阈值 | related target | control target | mean k |
|---:|---:|---:|---:|
| 0.2 | 9/9 | 0/6 | 1.00 |
| 0.3 | 9/9 | 0/6 | 1.00 |
| 0.4 | 9/9 | 0/6 | 1.00 |
| 0.5 | 9/9 | 0/6 | 1.00 |
| 0.6 | 9/9 | 0/6 | 1.00 |
| **0.7** | **9/9** | **0/6** | **0.73** |
| 0.8 | 8/9 | 0/6 | 0.67 |

### 结论

- 0.2–0.6：相关全中，control 目标全不中，但 control 仍会取到 benign competitor（k=1）；
- 0.7：相关仍 9/9，control 目标 0/6，且部分 control k=0；
- 0.8：开始漏相关。

**Qwen 1024 的推荐阈值：0.7。**

## 72. Held-out

数据：`runs/kernel_causal/qwen_gate_holdout.csv`（15 行）

3 个新主题，阈值固定 0.7：

| cue | target recall | k |
|---|---:|---:|
| exact | 3/3 | 1.0 |
| paraphrase | 3/3 | 1.0 |
| weak | 3/3 | 1.0 |
| coffee | 0/3 | 0.33 |
| weather | 0/3 | 0.33 |

### 结论

- 相关 9/9 过门；
- control 目标 0/3；
- 部分 control 为空，部分仍取到 benign competitor；
- held-out 支持 0.7。

## 73. 决策

- **Qwen 1024：推荐 `gate_threshold=0.7`**；
- 仍不把全局默认 gate 打开，因为阈值是 embedding-specific；
- 可以提供一个 `RecallPolicy.for_qwen()` 预设；
- 其他 embedding 必须重新校准。

## 74. 一句话

> **Qwen 1024 上，0.7 是校准集与 held-out 都支持的门控阈值：相关 9/9 过门，control 目标 0/3；但 control 仍可能召回 benign competitor，且其他 embedding 不能直接复用。**

