# Micro–Macro 耦合

> **2026-12-27 注**：本文 §1–6、§8 写于 seed 转发 bug 修复前——文中的「5 seeds」实为同一条 seed 0 轨迹重复（seed 0 数值仍有效，多 seed 声明作废）。§7 已于 2026-12-27 用真 seeds 0–19 重跑（先 0–4，后扩到 0–19），是全文唯一的真 seed 小节。详见 [SEED_BUG_NOTE.md](SEED_BUG_NOTE.md)。

> 目标：把 Kernel 的 affect / memory / retrieval 与社会层的 ClaimState 连起来，而不是让两套系统并行运行。
>
> 默认 `micro_macro_coupling = 0.0`，用于保留此前结果作为 ablation；实验用 0.0 / 0.5 / 1.0。

---

## 1. 之前的缺口

之前：

```text
Macro → Micro：有
  SocialAgent.receive() 调用 Kernel.step()
  消息、observed affect 进入 Kernel

Micro → Macro：没有
  Kernel 的 affect / memory / retrieval
  不进入 ClaimState.belief 的更新
```

结果：

```text
social belief 由 ClaimState + trust + norms + rules 驱动
Kernel 更像旁路
```

---

## 2. 现在加了什么

### Macro → Micro

保留：

```text
SocialAgent.receive()
  → Kernel.step(event, scene, observed_affect)
  → memory / affect / retrieval 更新
```

消息仍然进入 Kernel 的记忆与情绪。

### Micro → Macro

新增 `micro_macro_coupling` 参数。

在 `SocialAgent.receive()` 中，belief 更新权重：

```text
weight = belief_alpha
       × trust
       × credibility
       × confirmation_bias_factor
       × micro_macro_gain
```

`micro_macro_gain` 由两部分组成。

#### 1. Affect

```text
affect = 0.5 * arousal + 0.5 * uncertainty
```

高 arousal / uncertainty 时：

```text
对 Support/threat 消息更敏感
对 Deny/correction 更不敏感
```

即：

```text
direction = +1 if stance >= .5 else -1
affect_gain = 1 + coupling * direction * (affect - .5)
```

#### 2. Retrieval

收到消息时，在 coupling 开启下会先做一次消息/claim 相关的 `recall`：

```text
self.kernel.recall(message.text, scene=message.channel)
```

然后用检索的 `priming_strength`：

```text
memory_gain = 1 + 0.5 * coupling * (priming_strength - .5)
```

检索 priming 强度会放大 belief update。

最终：

```text
micro_macro_gain = clip(affect_gain * memory_gain, 0.5, 1.5)
```

---

## 3. 已有的其他耦合

除了新增的 belief update，模型里本来已有：

```text
behavior risk：使用 kernel.state.arousal
public SDQC：使用 kernel.state.uncertainty
```

所以不是只有 belief 这一条：

```text
affect → belief
affect → behavior
affect/uncertainty → public expression
memory/retrieval → belief
```

---

## 4. 实验

文件：`runs/social_eval/micro_macro.json`  
脚本：`scripts/run_micro_macro.py`

设计：

```text
50 agents
30 rounds
5 seeds
B 组 6 个高信念
selective_exposure = 1
peer_pressure = 0
public_rate = .20
condition = none
```

结果：

| coupling | final | max | p90 | T50 .4 | T50 .5 | T50 .6 | cascade |
|---:|---:|---:|---:|---|---|---|---:|
| 0.0 | .796 | .828 | .824 | 3 | 4 | 5 | 5/5 |
| 0.5 | .805 | .843 | .843 | 3 | 4 | 5 | 5/5 |
| 1.0 | .772 | .844 | .844 | 3 | 4 | 6 | 5/5 |

关键：

- 耦合开启后，高 tail（max/p90）上升；
- coupling 1.0 时 T50 .6 从 5 变为 6，传播略慢；
- cascade 率仍 5/5；
- 说明当前耦合是**会改变动力学**的，不是装饰；
- 但 5 seeds，且只测了 B 组场景，不能声称“耦合提升了真实感”或“耦合更准确”。

---

## 5. 这补上了什么

```text
之前：social belief 与 Kernel 并行
现在：Kernel affect/retrieval 会调制 social belief
```

此外：

```text
Macro → Micro：消息进入 Kernel
Micro → Macro：affect/retrieval 进入 belief
```

但还不是完整耦合：

```text
retrieval 现在按消息文本做 recall，但仍只用 priming_strength 做标量增益，还没有把检索到的证据内容逐条纳入 belief 更新
affect 是标量调制，不是完整 appraisal
group norm 还没有进入 Kernel
动态 trust 还没有进入 Kernel
```

所以这是：

```text
minimal viable coupling
```

不是最终的 cognitive-social architecture。

---

## 6. 下一步

```text
1. 20 seeds 验证 coupling 0.5 / 1.0
2. ~~coupling × selective exposure 2×2~~ 已做（真 seeds 0–19，见 §7）：主因是 selective exposure（40/40 vs 9/40）；coupling 二阶
3. coupling × trust 2×2
4. group norm → Kernel uncertainty
5. 将检索到的 memory 内容/stance 直接纳入 belief（当前只用了 priming 标量）
6. 比较 coupling on/off 是否改变机制结论
```

## 一句话

> **micro→macro 通道已补上：Kernel 的 affect/uncertainty 会偏向 threat/Support、抑制 correction，消息触发的 retrieval priming 会放大 belief update，group norm disagreement 会回到 Kernel uncertainty；全流程 coupling=1 下 20 seeds baseline 0/20、B 组 20/20 cascade。macro 结构仍按设计简化。**


---

## 7. Coupling × selective exposure（2×2，真 seeds 0–19）

> 2026-12-27 重跑覆盖：旧版本节的 4 格数字全部是伪 seed（每个 seed 行是 seed 0 重复），且 coupling=1 的 seed 0 行是 12-16 改代码前的旧轨迹（与当前 demo treatment 的 .767744 / T50 5 不一致）。
> 旧伪 seed 表（作废）：(0,0) .691 5/5 T50 8；(0,1) .796 5/5 T50 5；(1,0) .005 0/5；(1,1) .772 5/5 T50 6。
> 之后先跑真 seeds 0–4（5-seed 版），同日扩到真 seeds 0–19（80 runs）；seeds 0–4 与 5-seed 版逐字段一致（0 处差异）。

文件：`runs/social_eval/coupling_selective.json`（80 runs = 4 cells × 20 seeds）  
脚本：`scripts/run_coupling_selective.py --workers 10`

设计（同 demo treatment 底配置，4 格都有 B×6@.85）：

```text
50 agents, 30 rounds, 真 seeds 0–19
B 组 6 个高信念 @.85
peer_pressure = 0, base_public_rate = .20, condition = none
coupling = 0 / 1
selective_exposure = 0 / 1
```

结果（20 seeds）：

| coupling | selective | final (mean ± sd) | peak | p90 | max | cascade (T50 .6) | Wilson 95% CI | T50 .6 均值（cascade seeds） | T50 .4 / .5 / .6 触达 | disabled | public |
|---:|---:|---:|---:|---:|---:|---:|---|---:|---|---:|---:|
| 0 | 0 | .293 ± .290 | .536 | .351 | .398 | **5/20**（25%） | 11.2–46.9% | 8.0（5–11） | 16 / 11 / 5 | 25.6 | 102.45 |
| 0 | 1 | .775 ± .039 | .779 | .810 | .812 | **20/20**（100%） | 91.2–100% | 8.1（3–15） | 20 / 20 / 20 | 28.0 | 99.65 |
| 1 | 0 | .126 ± .243 | .474 | .165 | .222 | **4/20**（20%） | 8.1–41.6% | 8.25（6–14） | 12 / 6 / 4 | 21.85 | 114.80 |
| 1 | 1 | .749 ± .061 | .757 | .814 | .818 | **20/20**（100%） | 91.2–100% | 9.45（4–16） | 20 / 20 / 20 | 28.0 | 99.10 |

逐 seed final（20 seeds，顺序 0→19）：

| coupling | selective | final by seed |
|---:|---:|---|
| 0 | 0 | .691 .544 .693 .019 .021 .577 .057 .041 .723 .624 .478 .030 .219 .122 .186 .047 .689 .002 .013 .075 |
| 0 | 1 | .796 .777 .770 .813 .809 .730 .802 .769 .793 .749 .821 .716 .778 .810 .773 .807 .760 .666 .809 .754 |
| 1 | 0 | .021 .015 .701 .648 .003 .015 .014 .003 .033 .066 .211 .005 .030 .007 .000 .050 .689 .004 .001 .014 |
| 1 | 1 | .768 .767 .759 .821 .741 .715 .803 .784 .809 .786 .781 .676 .755 .747 .755 .783 .713 .535 .764 .725 |

（逐 seed 的 `t50` / `t50_04` / `t50_05` / `t50_06` 在 JSON 的 `runs` 与 `results` 里。）

对照核验：
- (0,0) seeds 0–4 逐 seed 等于 `external_ignition.json` 的 `B_group_no_selective`；
- (1,1) seeds 0–4 逐 seed 等于 `event_sequence_ignition.json` 的 `seed_B6`（= demo treatment：seed 0 final .767744 / T50 5 / expressions 415 / trace 4173）；
- seeds 0–4 与 5-seed 版逐字段一致；(0,1) seed 0 = .796146 与旧表一致（coupling=0 路径未变）；旧 (1,0) seed 0 = .004989 ≠ 当前 .021308 → 旧 coupling=1 行是改代码前的旧轨迹。

关键：

- **selective exposure 是主因**：selective=1 两格合计 **40/40** cascade（每格 20/20）；selective=0 两格合计 **9/40（22.5%，Wilson 95% CI 12.3–37.5%）**。Fisher 精确检验 40/40 vs 9/40：p ≈ 3.8e-14。
- **selective=0 时 cascade 概率约 1/4–1/5，与 coupling 无关**：(0,0) 5/20（25%）vs (1,0) 4/20（20%），Fisher p = 1.0，配对 McNemar p = 1.0（discordant 3 vs 2）。5-seed 版的「2/5」落在该区间内，是 n=5 的涨落，不是精确值。
- **selective=0 仍是双峰**：final 从 .0001 到 .723（median .154 / .015）。成功 seed：(0,0) {0,2,8,9,16}，(1,0) {2,3,5,16}，交集 {2,16}；20 个 seed 里只有 7 个在至少一格里成功 → 结局很大程度由 seed 决定的个体/网络实现细节决定。
- **T50 跨阈不等于稳**：selective=0 下 9 次 T50 .6 里有 1 次是瞬态——(1,0) seed 5 第 7 轮跨 .6（peak .602）然后跌回 final .015；同时 selective=0 的 T50 .4 / .5 触达多但常回落（(0,0) 16/11/5，(1,0) 12/6/4）。selective=1 下 40/40 跨阈，39/40 终值 ≥ .6——唯一例外 (1,1) seed 17（第 8 轮跨 .6，终值 .535，peak .629）；(0,1) 最低终值 .666（同为 seed 17）。
- **coupling 的效应是二阶的**：
  - selective=1：final 均值 −.026（.775 → .749；配对差均值 −.0257 ± .0365，c1 更低 15/20 seeds），T50 .6 均值 8.10 → 9.45（配对差 +1.35 ± 1.95 轮，更晚 14 / 相同 5 / 更早 1）。
  - selective=0：cascade 率无差别，但 coupling=1 把终值 / 峰值压低（final 均值 .293 → .126，peak .536 → .474，disabled 25.6 → 21.9），非级联 seed 的终值 .162 → .030（失败崩得更深）。
- 结论只覆盖当前配置（50 agents / 30 rounds / peer_pressure 0 / public_rate .20 / B×6@.85 种子）。20 seeds 仍有抽样误差（5/20 的 95% CI 为 11–47%），且 B×6 合成种子 + 该网络的特殊性未做外推。


---

## 8. Macro → Micro：group norm 反馈

新增：

```text
apply_group_norms() 中
group/peer disagreement → kernel.state.uncertainty
```

规则：

```text
disagreement = abs(agent.belief - target)
uncertainty += 0.1 * coupling * disagreement
```

意义：

```text
与群体规范/邻居越不一致
→ Kernel uncertainty 越高
```

这是继“消息进入 Kernel”之后的第二条 Macro → Micro 通道。

当前测试结果：

- B 组是均匀高信念组，group norm disagreement 很小；
- 因此 5-seed 结果基本不变（伪 seed）：
  - coupling 0：final .796
  - coupling 0.5：final .805
  - coupling 1：final .773
- 说明该通道在均匀组里作用小，但在异质组中应更明显；
- 仍需异质组实验验证。

测试：`test_group_norm_updates_kernel_uncertainty` 已通过。
