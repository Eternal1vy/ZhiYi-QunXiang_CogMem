# 知忆 Kernel：整体实验报告

> 版本：2026-12-10  
> 对象：`src/cogmem/kernel/` + `src/cogmem/retrieval/` + `src/cogmem/memory/`  
> 数据：`runs/kernel_causal/master.csv`（1746 行）  
> 测试：**110 passed**  
> 范围：内部机制验证；不含外部 LongMemEval/B1/B2、人工评分、产品 UI。

---

# 0. 摘要

## 0.1 一句话

> **Kernel 已经是一个可运行、可恢复、可挂 hook、可开启可选机制的研究内核；内部因果实验覆盖了 B→R、R→Z、M→R、R→M、Z→R、Z→B、B→Z、R→B、System 2、纠正与 assistant 索引，但外部效度仍未验证。**

## 0.2 最重要的结论

1. **B→R 是相对 stance 门控，不是线索特异性记忆门控**；  
   K1 的 λ 效应在 flashback 与 control 上都是 +0.50。
2. **gate + 可变 k 能恢复线索特异性**；  
   smoke：flashback 目标 6/6，control 目标 0/6。
3. **R→Z 由 c_R 驱动**；  
   gain 0/.55/1.65 的斜率 0/.11/.33。
4. **M→R 强度强、排名弱**；  
   90 天高重要记忆不再必然赢新琐碎记忆。
5. **Z→B 可消融；B→Z 只走 U，不直接改 V。**
6. **R→B 不是被 α 完全吃掉**；  
   没有可选记忆时 aggregate 为空，接上先验记忆后第二次更新 α≈0.49。
7. **invalidate 是唯一同时“当前正确 + 历史可查”的纠正策略。**

---

# 1. 研究问题

1. 记忆强度能否与语义相似分开？
2. 情绪是否改变“想起什么”和“怎么回应”？
3. 看法是否路径依赖？
4. 反思/纠正/自传体承诺能否被机制化？

---

# 2. 系统架构

## 2.1 三轨 + 枢纽

```text
M 记忆轨：强度、重要性、pulse、affect、stance、validity
Z 情绪轨：V-A-U
B 信念轨：stance、confidence、图
R 检索枢纽：读 M/Z/B，写 M/Z/B
G 输出
```

三轨不是三个模块；R 是交汇点。

## 2.2 一轮主循环

```text
event
→ observed / evidence
→ PE（pre-state，只算一次）
→ pre_appraisal hook
→ Z_event
→ R（gate → rank → margin/top-p/k_max）
→ post_retrieval hook
→ Z_recall（仅 k>0）
→ G
→ encode M
→ B update（事件 stance）
→ R→M pulse
→ optional System 2
→ post_turn hook
→ snapshot
```

## 2.3 Kernel v1 能力

| 能力 | 状态 |
|---|---|
| 独立 Kernel | ✅ 不继承 `CognitiveAgent` |
| 46 参数 `CoreConfig` | ✅ |
| 全量 `AppConfig` | ✅ |
| 四个 hook | ✅ |
| `plugin_state` | ✅ 进 hash |
| System 2 | ✅ 可选 |
| recall gate + 可变 k | ✅ 可选 |
| R→B stance / confidence | ✅ |
| validity + invalidate | ✅ |
| snapshot 表 + restore | ✅ |
| assistant 索引 | ✅ 开关 + 测试 |
| 插件 registry | ✅ 基础版 |

---

# 3. 实验设计

## 3.1 原则

- 全部跑在 Kernel；
- MockLLM + hashing embedding；
- 主指标预注册；
- 配对差 + wins；
- 阈值：margin/strength ≥0.05，ΔV ≥0.03，方向一致 ≥2/3；
- 不达标不写结论。

## 3.2 数据规模

| 实验组 | 行数 |
|---|---:|
| K1/K2/K6 | 240 |
| K3–K5 | 150 |
| K1+/K3a+/K3b+ | 30 |
| K1-control/K4b/K5loop/P2 | 273 |
| System2 | 24 |
| R→B | 36 |
| scene | 12 |
| gate | 12 |
| E6 | 6 |
| optional | 108 |
| Gate calibration / K1-control gate | 147 |
| E1 expanded | 288 |
| Restore trajectory | 36 |
| Parameter sensitivity | 252 |
| Qwen gate calibration + holdout | 120 |
| **合计** | **1746** |

---

# 4. 结果

## 4.1 K1：B→R

| λ | 目标一致/竞争一致 | 目标一致/竞争不一致 | 目标不一致/竞争一致 | 都不一致 |
|---:|---:|---:|---:|---:|
| 0.00 | 0.000 | 0.000 | 0.000 | 0.000 |
| 0.25 | 0.000 | **+0.500** | **−0.500** | 0.000 |

**结论：** B→R 是相对 stance 优势，不是目标 bonus。

## 4.2 K1-control：线索特异性

| λ | flashback | control |
|---:|---:|---:|
| 0.00 | +2.11 | −2.11 |
| 0.25 | **+2.61** | **−1.61** |

λ 效应在两条 cue 上都是 **+0.50**。

**结论：** B→R 没有线索特异性；它是常驻相对偏置。

## 4.3 Gate smoke

`RecallPolicy(gate_threshold=0.2)`：

| cue | mean k | target recalled |
|---|---:|---:|
| flashback | 1.0 | **6/6** |
| control | 1.0 | **0/6** |

**结论：** 特异性可以来自 gate，而不是 confirmation。

## 4.4 K2：R→Z

| recall_gain | trauma ΔV | mixed ΔV | positive ΔV |
|---:|---:|---:|---:|
| 0.00 | −0.137 | −0.137 | −0.137 |
| 0.55 | −0.173 | −0.118 | −0.035 |
| 1.65 | −0.243 | −0.078 | **+0.169** |

斜率：0 / .11 / .33。  
**结论：** c_R 驱动 ΔV，正向记忆可翻转方向。

## 4.5 M→R / R→M

### K3a

| λ_trace | age | strength | margin |
|---:|---:|---:|---:|
| 0.0 | 1 | .467 | 0 |
| 0.0 | 90 | .149 | 0 |
| 0.3 | 1 | .467 | +.042 |
| 0.3 | 90 | .149 | −.012 |

**结论：** 强度强、排名弱。

### K3a+

| 对比 | ratio |
|---|---:|
| 30d high vs 1d low | **1.24** |
| 90d high vs 1d low | **0.90** |

**结论：** 幂律有 30 天边界，不能写“永远占优”。

### K3b / K3b+

| 条件 | strength |
|---|---:|
| pulse=0 | 0.487 不变 |
| pulse=.18, dose 1/3/9 | .667 / 1.027 / 1.800 |
| massed day7 | .415 |
| spaced day7 | **.780** |

**结论：** pulse 与 spacing 成立。

## 4.6 K4 / K4b：Z→R

| 通道 | negative | neutral | positive |
|---|---:|---:|---:|
| affect-only | 1.00 | .50 | .00 |
| scene-only | .50 | .50 | .50 |
| both | 1.00 | .50 | .00 |

**结论：** Z→R 来自 affect 通道；scene 在“只变 mood”下不变，是新实验的操纵问题。

## 4.7 Scene-only

| λ_context | 同场景 | 异场景 |
|---:|---:|---:|
| 0.0 | 0 | 0 |
| 0.3 | **+.0714** | **−.0714** |

**结论：** scene 是 match score（1.0/.15），不是连续 similarity；换操纵变量后生效。

## 4.8 Z→B / B→Z

### Z→B

- U .1/.5/.9 → belief shift −.276/−.312/−.339；
- weight=0：U 斜率 **0**；
- weight=.45：U 斜率 **−.063**。

### B→Z

| weight | belief | ΔU | ΔV |
|---:|---:|---:|---:|
| 0.0 | ±.8 | .020 | −.354 |
| .35 | −.8 | .048 | −.354 |
| .35 | +.8 | **.128** | −.354 |

**结论：** Z→B 可消融；B→Z 只改 U，不改 V。

## 4.9 R→B

| 条件 | belief_shift | confidence_shift |
|---|---:|---:|
| no_system2 | −.3175 | .0298 |
| system2_stance | **−.4608** | .1043 |
| system2_confidence | −.3175 | **.1426** |

配对差：

- stance −.1433，12/12；
- confidence +.1128，12/12。

**结论：** 之前“无效”是 empty aggregate；有先验记忆时第二次更新 α≈.49。confidence 模式绕开 stance 自限。

## 4.10 System 2

| enabled | reflections | post_U |
|---:|---:|---:|
| 0 | 0 | .675 |
| 1 | 1 | **.054** |

**结论：** System 2 降 U、写 reflection；belief shift 不变。

## 4.11 E1 纠正

| 策略 | 当前正确 | 旧泄漏 | 历史正确 |
|---|---:|---:|---:|
| append | 1/3 | 2/3 | 3/3 |
| overwrite | 3/3 | 0/3 | **0/3** |
| invalidate | **3/3** | 0/3 | **3/3** |

**结论：** invalidate 是唯一“当前正确 + 历史可查”的策略。

## 4.12 E6 assistant 索引

| 模式 | rank | top1 |
|---|---:|---:|
| user_only | 1.67 | 1/3 |
| transcript | **1.33** | **2/3** |

**结论：** 方向对、效应弱；需要双索引/字段权重。

## 4.13 可选机制 smoke

| 机制 | 关闭 | 打开 | 判定 |
|---|---:|---:|---|
| β_va | −.585 | −.581 | 未过阈值 |
| 峰终 | .786 | **1.000** | 通过 |
| 冲突敏化 | 3.17 | 3.17 | 无差异 |
| 图演化 | .622 | **.537** | 通过 |
| 温度噪声 | .604 | .579 | 未过阈值 |

**结论：** 峰终、图有可见效应；β/冲突/温度噪声需要更合适的操纵。

---

# 5. 主张账单

## 5.1 支持

- R→Z 由 c_R 驱动；
- M→R 改强度；
- R→M pulse；
- spacing；
- Z→B 的 U 通道；
- gate 能挡无关目标；
- invalidate 保留历史；
- System 2 降 U。

## 5.2 部分支持

- B→R 是相对 stance 门控，但没有线索特异性；
- M→R 排名效应弱；
- 幂律只在 30 天窗口成立；
- Z→R 只来自 affect；
- R→B 依赖先验记忆；
- E6 assistant 索引效应弱。

## 5.3 不支持/收窄

- “B→R 是线索特异性记忆门控” → 收窄为“相对 stance 偏置”；
- “B→Z 直接改 V” → 收窄为“只改 U”；
- “老的重要记忆永远赢” → 收窄为“30 天可及”；
- “三轨统一闭环默认成立” → 不成立，R→B 条件性；
- “β/冲突/温度噪声已生效” → 只是代码可开，smoke 未过阈值。

---

# 6. 限制

1. MockLLM + hashing embedding；
2. 合成记忆池、单场景为主；
3. 部分实验是确定性 cell，不是 12 个随机 seed；
4. 没有人工评分；
5. 没有外部 LongMemEval/B1/B2；
6. 默认 recall gate 关闭，阈值未跨 embedding 校准；
7. 可选机制只做了 smoke；
8. snapshot restore 不支持跨配置；
9. 插件 registry 只是基础校验，不是沙箱/调度器。

---

# 7. 结论

## 7.1 构建

> **Kernel v1 基础设施完整：独立循环、hooks、System2、gate、validity、snapshot、assistant 索引、registry。**

## 7.2 验证

> **内部因果链基本覆盖；但外部效度和部分可选机制仍未验证。**

## 7.3 当前最准确的一句话

> **这是一个“可运行、可消融、可恢复、可扩展”的认知记忆 Kernel；它支持“B→R 相对门控 + R→Z 构成调节 + Z→B 不确定通道 + R→M pulse”的最小模型，不支持“默认三轨统一闭环”。**

---

# 8. 复现

```powershell
$env:PYTHONPATH='src'
python -m pytest -q
python scripts/kernel_causal_validation.py
python scripts/kernel_causal_validation_2.py
python scripts/kernel_p1_followups.py
python scripts/kernel_complete_experiments.py
python scripts/kernel_full_system2.py
python scripts/r_to_b_diagnose.py
python scripts/kernel_scene_experiment.py
python scripts/recall_gate_experiment.py
python scripts/e1_correction_experiment.py
python scripts/e6_assistant_retrieval.py
python scripts/kernel_optional_mechanisms.py
```

数据：

- `runs/kernel_causal/master.csv`
- `runs/kernel_causal/README.md`
- `docs/EXPERIMENT_REGISTRY.md`

---

# 9. 下一步

1. gate 阈值跨 embedding 校准，决定是否默认开启；
2. β/冲突/温度噪声用更合适的操纵变量重跑；
3. LongMemEval/B1/B2 外部评测；
4. 人工评分；
5. 跨配置 restore；
6. 插件调度/沙箱/版本兼容。


---

# 10. 追加：幂律“90d 占优”复检

“90d 占优”不是幂律的必然结果，而是依赖 `importance / gamma / age / pulse` 的派生结论。  
复检数据：`runs/kernel_causal/powerlaw_boundary.csv`。

| 模式 | 30d ratio | 90d ratio | 180d ratio |
|---|---:|---:|---:|
| same γ | 1.245 | 0.901 | 0.733 |
| γ differentiated | 1.520 | 1.141 | 0.951 |
| γ + arousal | 1.657 | 1.281 | 1.087 |

结论：

> **同 γ 时 90d 输；γ 分化后 90d 可赢；但没有“90 天定律”。正确主张是“中期可及”，不是“90 天必然占优”。**

因此“90d 占优”不应列为必须验证的核心机制；它是参数边界，不是模型承诺。


---

# 11. 四项收口（gate / K1-control / R→B / E1）

## 11.1 Gate 校准

- 64/128/384 维 hashing，threshold .05–.40；
- exact/partial 3/3，control 0/3 在全部阈值下成立；
- **没有可识别的分离阈值**，不能选普适常数；
- 决策：**默认 gate 关闭，RecallPolicy 作为可选组件**；真实 embedding 必须重校准。

## 11.2 K1-control with gate

| λ | cue | target recalled |
|---:|---|---:|
| 0 | flashback | 3/3 |
| 0 | control | 0/3 |
| .25 | flashback | 3/3 |
| .25 | control | 0/3 |

开 gate 后 control 目标 0/3 被想起；特异性来自 gate，不来自 confirmation。

## 11.3 R→B 决策

**不接默认主路径；删“默认三轨统一闭环”说法。**

保留：

- System 2 内 R→B stance；
- 可选 confidence 模式；
- 有先验记忆时生效。

原因：默认闭环会与 B→R 自选择、事件 stance 识别性冲突；0.7/0.3 无独立依据。

## 11.4 E1 扩展

8 facts ×12 seeds：

| 策略 | 当前正确 | 旧泄漏 | 历史正确 |
|---|---:|---:|---:|
| append | 48/96 | 48/96 | **96/96** |
| overwrite | 96/96 | 0/96 | 0/96 |
| invalidate | 96/96 | 0/96 | **96/96** |

invalidate 仍最优，但历史不是 100%；12 个历史失败需要排查。

## 11.5 最新一句话

> **gate 默认关闭，因为合成场景无法校准普适阈值；开 gate 时 control 目标 0/3 被想起，特异性成立。R→B 不接默认主路径，“三轨统一闭环”说法删除。E1 扩大到 8 facts ×12 seeds，invalidate 当前 100%、历史 87.5%。**


---

# 12. 三条“最后门槛”的执行结果

## 12.1 Restore 轨迹

`runs/kernel_causal/restore_trajectory.csv`

| horizon | hash equal | affect equal |
|---:|---:|---:|
| 1d | 12/12 | 12/12 |
| 7d | 12/12 | 12/12 |
| 30d | 12/12 | 12/12 |

结论：**原始分支与“0h 恢复后继续 tick”的分支逐位一致；Restore 可用于轨迹实验。**

## 12.2 两种插件原型

- `PeakEndEncoder`：通过 `CoreComponents(encoder=...)` 接入，不用新 hook；
- `RuminationPlugin`：通过 `post_retrieval + post_turn` 接入，状态进 `plugin_state`。

测试：`test_peak_end_encoder_component`、`test_rumination_plugin`。

结论：**组件扩展与 hook 扩展两条路都可行。**

仍未解决：

- PeakEnd 现在有 `post_episode + memory_patch` 插件原型；`pre_encode` 也已接入（编码前补丁）。
- 插件异常隔离、优先级、运行时禁止直接改 core 仍未做。

## 12.3 参数筛查

`runs/kernel_causal/parameter_sensitivity.csv`

| 组 | 参数 | 判定 |
|---|---|---|
| B→R | lambda_confirmation | 活跃 |
| R→Z | recall_gain | 活跃但效应小 |
| M→R | lambda_trace | 活跃但排名弱 |
| M→R | t0/pulse_gain | 本场景不可判死 |
| Z→B | eta | 强活跃 |
| Z→B | z_to_b_weight | ±20% 内无变化 |
| validity | 结构策略 | 不是连续参数，改用 E1 |

结论：**“±20% 无变化就删”不成立；必须按机制分层、按场景判定。**

## 12.4 对“三步闭环”的修正

- Restore 已完成，不是缺口；
- 插件原型已跑通；PeakEnd 走 `post_episode + memory_patch`，`pre_encode` 用于编码前干预。
- 参数筛查说明“最小参数集”需要结构化实验，不是单纯扰动。

## 12.5 一句话

> **Restore 已证明可用；组件与 hook 两种扩展都已跑通；参数筛查显示不能简单用 ±20% 判死，validity 应作为结构实验。**


---

# 13. 插件契约修复

## 13.1 新增 stage

```text
pre_appraisal
pre_encode          # 编码期干预
post_retrieval
pre_belief
post_turn
post_episode        # episode 结束，显式调用
```

Stage 由 Kernel 固定；插件不能改顺序。

## 13.2 MemoryPatch

```text
memory_id
importance_delta   # 写入 importance_adjustment，不重写 encoded I
affect
tags
reason
```

- 只能改白名单字段；
- 不能改 content / embedding / source_ids；
- 只能 patch 当前 episode 的 active memory；
- Kernel 生成审计记录：stage、old/new、reason、是否 applied；
- 同一 memory 多个 patch 现在默认拒绝（记录 conflict，不应用）。

## 13.3 EpisodeContext

`end_episode()` 生成：

```text
episode_id
turns
memory_ids
memories
affect_trajectory
```

`PeakEndPlugin` 已在 `post_episode` 中用它选择 peak/end 记忆并 patch。

## 13.4 执行治理

- hook 调用 try/except；错误进 `plugin_errors`，kernel 继续；
- `PluginRegistry` 支持 `priority`、`enable/disable`；
- manifest 声明的 hook 必须真实存在；
- snapshot/export 记录 `plugin_schema_versions`，restore 不一致直接拒绝。

## 13.5 测试

新增：

- `test_pre_encode_memory_patch_and_audit`
- `test_plugin_exception_is_isolated`
- `test_peak_end_plugin_post_episode_patch`
- `test_priority_and_enable_disable`

全量：**110 passed**。

## 13.6 一句话

> **插件平台从“hook 注入点”升级为“有 stage、有白名单 patch、有 episode context、有审计、有异常隔离、有 priority、有 schema 拒绝”的受控扩展层。**


---

# 14. Qwen 1024 真实 embedding 校准

## 14.1 环境

- Qwen `qwen3.7-text-embedding`，1024 维；
- `httpx` 已安装；
- sanity：相关 .80，无关 .24/.26。

## 14.2 校准

`runs/kernel_causal/qwen_gate_calibration.csv`（105 行）

| 阈值 | related target | control target | mean k |
|---:|---:|---:|---:|
| 0.2–0.6 | 9/9 | 0/6 | 1.00 |
| **0.7** | **9/9** | **0/6** | **0.73** |
| 0.8 | 8/9 | 0/6 | 0.67 |

Qwen 1024 推荐：**0.7**。

## 14.3 Held-out

`runs/kernel_causal/qwen_gate_holdout.csv`（15 行）

| cue | target recall | k |
|---|---:|---:|
| exact | 3/3 | 1.0 |
| paraphrase | 3/3 | 1.0 |
| weak | 3/3 | 1.0 |
| coffee | 0/3 | 0.33 |
| weather | 0/3 | 0.33 |

## 14.4 决策

- Qwen 1024：`RecallPolicy(gate_threshold=0.7)` 可作为 preset；
- 不把 gate 全局默认打开，因为阈值是 embedding-specific；
- control 仍可能取到 benign competitor，这是“没有创伤回忆”，不是“完全空检索”。

## 14.5 一句话

> **Qwen 1024 的 gate 阈值 0.7 在 calibration 与 holdout 上都成立；但它是 Qwen-specific preset，不是全局默认。**
