> 对象：CogMem 当前实现与建议核心 v1  
> 版本：2026-12-03  
> 状态：**评估稿 + 2026-12-03 修复记录**  
> 依据：`DESIGN.md`、`core.py`、`scheduler.py`、`scoring.py`、`beliefs.py`、`sde.py`、`trace.py`、`config.py`

# 现在的建模：一页总览 + 详细边界

## 0. 一页总览

当前 CogMem 是一个**三状态、带反馈的对话 agent**：

- **M 记忆**：带重要性、幂律遗忘、提取 pulse 的痕迹系统；
- **Z 情绪**：V-A-U 三个连续变量的均值回归 SDE；
- **B 看法**：精度门控的信念更新；
- **R 检索**：把语义、痕迹、心境、证实偏差、未完成项合成一个分数；
- **G 生成**：把当前情绪、看法、Top-K 记忆交给 LLM；
- **System 2**：可选的慢反思，聚合回忆证据、重估记忆、写反思。

但**真正默认生效的耦合结构**不是“三条跨轨闭环”，而是：

```text
三条“经过 R 的自反馈”：
  Z → R → Z
  M → R → M
  B → R → B（默认断）

两条“直接跨轨边”：
  Z → B（0.45·U_state）
  B → Z（PE_schema → U）
```

其中：

- **B→R 是唯一强边**（margin +0.413）；
- **R→B 只在 System 2 内发生**，默认配置不闭合；
- 所以“三轨统一闭环”目前是**文档主张**，不是默认实现事实。

---

## 1. 当前实现的单轮时序

`core.py:156-296` 的主路径：

```text
1. 事件 x(t) 进来
2. 解析 appraisal o(t) 与事件 stance e(t)
3. 算 PE(t)
4. Z 先走一步事件 SDE
5. 用当前 Z/B 检索 R
6. 用选中记忆按痕迹强度加权的平均情感 c_R 再走一步 Z
7. 生成 G
8. 编码新记忆 M
9. 用事件 stance e(t) 更新 B
10. 可选：R→M pulse（auto_consolidate）
11. 可选：System 2（默认阈值高，很少触发）
```

对应代码：

| 步骤 | 代码 |
|---|---|
| 事件 stance | `core.py:173` |
| PE | `core.py:174`、`core.py:130-153` |
| 事件 SDE | `core.py:177-184` |
| 检索 | `core.py:186-189` |
| 回忆 SDE | `core.py:191-196` |
| 生成 | `core.py:200-216` |
| 编码 | `core.py:219-231`、`core.py:356-409` |
| 主路径 B 更新 | `core.py:234-241` |
| R→M | `core.py:246-247`、`core.py:323-329` |
| System 2 | `core.py:250-267`、`core.py:412-503` |

---

## 2. 当前实际使用的公式

### 2.1 预测误差

`core.py:130-153`：

$$
\hat z(t)=0.65\,z(t)+0.35\,z^*
$$

$$
\mathrm{PE}_{\text{affect}}(t)
=\frac{|o_V-\hat z_V|+|o_A-\hat z_A|+|o_U-\hat z_U|}{3}
$$

$$
\mathrm{PE}_{\text{schema}}(t)
=\frac{1}{|A|}\sum_{a\in A}\left|\mathrm{att}_a(t)-b_a(t)\right|
$$

$$
\mathrm{PE}(t)=0.65\,\mathrm{PE}_{\text{affect}}(t)
+0.35\,\mathrm{PE}_{\text{schema}}(t)
$$

若 $o_V<0$，再乘 $1.10$。

### 2.2 记忆：强度、重要性、pulse

`trace.py:37-51`：

$$
s(m,t)=I(m)\left(1+\frac{t-t_m}{t_0}\right)^{-\gamma(m)}
+\sum_k \eta_{\text{pulse}}(k)e^{-(t-\tau_k)/\tau_c}
$$

`trace.py:62-79`：

$$
I(m)=I_0
+g_{pe}\left|\mathrm{PE}(m)\right|\left(1+\beta_A A(m)\right)
+g_{neg}\max(0,-V(m))\left(0.5+0.5A(m)\right)
+g_{end}2\left(\mathrm{Pk}(m)-0.5\right)
$$

`trace.py:86-117` 的 `consolidate()`：

$$
d=1-\frac{s_{\text{before}}}{s_{\max}},\qquad
\eta_{\text{pulse}}=\eta_0+\eta_1 d
$$

$$
I(m)\leftarrow I(m)+0.015\left(1-I(m)\right)d
$$

**这里有一个关键事实**：`consolidate()` **确实会轻微改写 `I(m)`**。  
所以“`I` 编码后永不改写、增强只走 pulse”这句话**与当前代码不符**。  
如果 dose 实验的解释依赖“I 不变”，必须删掉这行，或把“再巩固”明确建模成第二个变量。

### 2.3 情绪：V-A-U SDE

`sde.py:46-80`：

$$
\begin{aligned}
dV&=\big[\lambda_V(V^*-V)+\beta_{VA}(A-A^*)-\beta_{VU}(U-U^*)\\
&\quad+\kappa_V(o_V-V)+\rho_V(c_R-V)\big]dt+\sigma_V\,dW_V,\\
dA&=\big[\lambda_A(A^*-A)+\beta_{AV}|V-V^*|+\beta_{AU}(U-U^*)\\
&\quad+\kappa_A(o_A-A)+\rho_A(c_R-A)\big]dt+\sigma_A\,dW_A,\\
dU&=\big[\lambda_U(U^*-U)+\beta_{UV}|V-V^*|+\beta_{UA}(A-A^*)\\
&\quad+\kappa_U(o_U-U)+\rho_U(c_R-U)\big]dt+\sigma_U\,dW_U.
\end{aligned}
$$

注意：

- `appraisal_gain`（κ）和 `recall_gain`（ρ）在代码里是**两个独立字段**（`config.py:102-103`）；
- 没分离的是**实验**，不是代码；
- `B→Z` 只通过 `PE_schema` 改 **U**（`sde.py:161-167`），不改 V/A。

### 2.4 检索

`scoring.py:64-111`：

$$
\mathrm{score}(m)=\cos(q,\mathrm{emb}_m)
+\lambda_1\frac{s(m,t)}{s_{\max}}
+\lambda_2\mathrm{sim}(z,c_m)
+\lambda_3\mathrm{align}(\mathrm{att}_m,b)
+\lambda_4\mathrm{unfinished}(m)
$$

`scoring.py:40-46`：

$$
\mathrm{sim}(z,c_m)=0.72\,\mathrm{sim}_{\text{affect}}
+0.28\,\mathrm{sim}_{\text{scene}}
$$

然后按分数取候选，再用 MMR 选 top-$k$（`scoring.py:146-170`）。

### 2.5 看法更新

`beliefs.py:103-190`：

$$
\Delta_a=\mathrm{att}_a-b_a
$$

$$
U=\operatorname{clip}\left(0.55\,\overline{|\Delta|}+0.45\,U_{\text{state}},0,1\right),
\qquad
\alpha_b=\frac{U}{U+p_a}
$$

$$
b'_a=b_a+\eta_b\,\alpha_b\,\Delta_a
$$

冲突敏化：

$$
|\Delta_a|>\theta(b)\ \text{and update is small}
\Rightarrow \text{conflicts}\leftarrow\text{conflicts}+1
$$

$$
\text{conflicts}\ge\text{patience}
\Rightarrow
\alpha_b\leftarrow\max(\alpha_b,\text{accommodation\_boost})
$$

其中 `beliefs.py:135` 的 `0.45 * uncertainty` 就是 `Z→B` 的实现。

### 2.6 生成温度

`sde.py:135-152`：

$$
T=\operatorname{clip}\left(
T_0+k_A(A-A^*)+k_U(U-U^*)
+k_\sigma\left(\frac{\bar\sigma}{\sigma_0}-1\right),
T_{\min},T_{\max}
\right)
$$

### 2.7 System 2

触发条件（`scheduler.py:37-49`）：

- $U\ge0.70$；
- $A\ge0.78$；
- $\mathrm{PE}\ge0.55$；
- 信念图 `fractured`；
- 且不在冷却期。

动作（`core.py:412-503`）：

1. 对 top 记忆加 `system2` pulse；
2. 聚合被回忆记忆的 stance（按 trace 权重）；
3. 再做一次信念更新；
4. 生成 reflection memory；
5. 尝试降低 U/A。

---

## 3. 实际耦合图：三条自反馈 + 两条直接跨轨

把 R 当作“透明枢纽”，八条边的性质如下：

| 名义 | 实际 | 是否跨轨 | 默认生效？ |
|---|---|---|---|
| 回路① `Z→R→Z` | **Z 的自反馈**（借 R 当介质） | 否 | 是，但两条边弱/未消融 |
| 回路③ `M→R→M` | **M 的自反馈** | 否 | 是，但 M→R 弱 |
| 回路② `B→R→B` | **B 的自反馈** | 否 | **否**；R→B 只在 System 2 内 |
| `Z→B` | 直接跨轨：`0.45·U_state` | **是** | 是，从未消融 |
| `B→Z` | 直接跨轨：`PE_schema→U` | **是** | 是，从未消融 |
| `M→R` | 记忆对检索 | 是（但 R 是枢纽） | 是，弱 |
| `R→M` | 检索对记忆 | 是 | 是（auto_consolidate） |
| `B→R` | 看法对检索 | 是 | 是，强 |

### 关键结论

> **所谓“三条跨轨回路”，实际是三条“经过 R 的自反馈”。真正的直接跨轨耦合只有 `Z→B` 和 `B→Z`，而这两条从未消融。**

这并不否定“中介耦合也是耦合”；但它说明：

- “三轨统一”的承重墙不是三条自反馈，而是 **Z→B / B→Z**；
- 三条自反馈的指标应该是 **cross-track mediation**，不是单边 margin；
- 如果只测 `λ3`，测到的是 B→R 的门控，不是 B 的闭环。

---

## 4. 边界判定：核心 / 脚手架 / 待判 / 可选

### 4.1 建议的两闸门判据

一条边进核心，必须同时满足：

1. **结构闸门**：删掉它，M/B/Z 之间至少一个闭合回路消失或断开；
2. **功能闸门**：删掉它，预先登记的回路级指标变化 ≥ 阈值，且方向一致 ≥2/3 cells。

**拓扑是必要条件，不是充分条件。**  
回路级指标：`edge slope`、`loop gain`、`回归半衰期`、`cross-track mediation`。

### 4.2 逐条判定

| 边 | 判定 | 理由 |
|---|---|---|
| **B→R** | **核心（强）** | +0.413，24/24；但 A5 要排除刺激设计 |
| **M→R** | **核心脚手架 / 弱效应** | 没有它记忆不参与检索；但不能声称强排名 |
| **R→M** | **核心（强度）/ 非排名** | strength +0.131，margin +0.026 |
| **Z→R** | **待判** | 从未置零消融；A1 |
| **R→Z** | **待判 / 弱** | 代码可分离；实验未分离；A2 |
| **R→B** | **默认非核心 / 条件核心** | 只在 System 2；不开反思就开环 |
| **Z→B** | **待判** | `0.45 U_state` 有路径，未消融；A7 |
| **B→Z** | **待判 / 弱** | 只改 U；未消融；A7 |

### 4.3 核心脚手架（不是研究对象）

- 记忆的幂律遗忘 + pulse；
- V-A-U 均值回归 + appraisal/recall；
- 精度门控；
- 检索的基础五项。

这些是让三条轨“成立”的底座，不是论文的因果主张。

### 4.4 可选/扩展

- 6 个 `β_ij`：**暂缓**，A3 要看稳定性，不只拓扑；
- `g_end` 峰终：可选，但与 I/M→R 强度有关；
- `γ_neg`：可选，需确认与 `g_neg` 不共线；
- 冲突敏化 / patience / boost：如果主线是“信念突变”，它是核心；否则扩展；
- 信念图 / `fractured`：二阶结构，扩展；
- System 2：**不能同时声称三回路**；要么条件核心，要么改主张；
- scene 28%：不可辨识，A1 拆分；
- 温度 `k_σ`：共线，可选。

---

## 5. 代码与文档不一致（必须先修）

这几条不是“边界”，是实现事实：

| # | 问题 | 代码 | 影响 |
|---|---|---|---|
| 1 | **`I` 曾被再巩固改写** | 已修：`consolidate()` 不再写 `importance`，只追加 pulse | 已加 `test_consolidate_does_not_rewrite_importance` |
| 2 | **`c_R` 命名与实现不一致** | 已修：新增 `weighted_affect`，`mean_affect` 保留为兼容别名；文档改为 trace-weighted | 行为不变，命名诚实 |
| 3 | **助手回复没有入库** | 已修：`MemoryItem.assistant_reply` + SQLite schema migration + 写入/读取 | 回复已入库；检索仍只索引 user_text，不能声称“可检索” |
| 4 | **`β_va` 符号与文档相反** | 已修：`sde.py` 改为 `-β_va(A-A*)` | 已加 `test_arousal_lowers_valence_when_beta_va_positive` |
| 5 | **`τ_c` 公式与字段名不一致** | 已修：文档/公式改为 `τ_k`（每个 pulse 自己的 tau） | 代码本来就是 per-pulse |
| 6 | **“六条边”实际八条** | 已修：文档按 8 条统计 | 口径统一 |

### 关于 `β_va` 的细节

修复前：

```python
dv = lambda_v*(v_baseline-v) + beta_va*(a-a_baseline) - beta_vu*(u-u_baseline)
```

`beta_va > 0` 时，**高唤醒提高效价**，与 `DESIGN.md` 的“高唤醒拖低效价”相反。

已修：

```python
dv = lambda_v*(v_baseline-v) - beta_va*(a-a_baseline) - beta_vu*(u-u_baseline)
```

并加 `test_arousal_lowers_valence_when_beta_va_positive`。

---

## 6. 建议的核心 v1

### 6.1 主张

课程范围内建议：

> **B→R 是强门控；M/Z 是调制；R→B 只在反思时闭合。**

不要写“三轨统一闭环”，除非做 A6 把 R→B 加进主路径。

### 6.2 保留

- M：幂律 + pulse + 重要性（`I` 是否再巩固要二选一）；
- Z：V-A-U 均值回归 + appraisal/recall；
- B：精度门控；
- R：relevance + trace + confirmation + unfinished（A4 决定）；
- 边：B→R、M→R、R→M、R→Z、Z→R；
- 不默认包含 R→B。

### 6.3 移出主线

- 6 个 β；
- peak-end / `gamma_neg`；
- 冲突敏化 / patience / boost；
- 信念图 / fractured；
- System 2 / reflection；
- scene 28%；
- 温度 `k_σ`。

### 6.4 参数预算

当前 `config.py`：**90 个 typed 字段**。

| 模块 | 当前 | 建议核心 |
|---|---:|---:|
| Trace | 21 | ~10 |
| Retrieval | 10 | ~9 |
| Affect | 29 | ~22 |
| Schema | 15 | ~7 |
| PeakEnd | 9 | 0 |
| Agent/System2 | 6 | 0 |
| **合计** | **90** | **~48** |

但“~48 能复现四条结论”必须重跑，不能假设。

### 6.5 四条已确立结论与核心参数

| 结论 | 依赖 | 核心是否保留 | 风险 |
|---|---|---|---|
| 幂律 vs 指数 +0.202 | `t0, gamma_base, max_strength` | ✅ | 去掉 `gamma_neg` 可能改变强度 |
| dose +0.131 / spacing | `pulse_gain, pulse_difficulty_gain` | ✅ | 去掉 peak-end 可能改变 I |
| confirmation +0.413 | `lambda_confirmation` + B→R | ✅ | A5 可能推翻 |
| appraisal 主导 ΔV | `appraisal_gain` + λ | ✅ | 去掉 β 可能改变恢复形状 |

---

## 7. 实验计划：A5 → A1/A2（含放大档）→ A7 → A3/A4

### 7.1 为什么加放大档

如果 A1/A2 只跑 `0 vs default`，而 default 本身偏小，会把“欠调”误判成“机制无效”。  
`ROBUSTNESS.md §4` 也提示 `recall_gain/λ_trace` 可能偏小。

因此：

- 放大后有效 → 机制成立，需校准，**不能删**；
- 放大后仍无效 → 才能判定无功能，降为可选。

### 7.2 成本

按 `3 内容 × 3 延迟 × 12 seeds = 108 runs/条件`：

| # | 操作 | 额外 runs |
|---|---|---:|
| A5 | positive stance 对齐 | 108 |
| A1 | λ2=0 + 拆分 scene/affect | 216 |
| A1-amp | λ2×3 / affect-only ×3 | +108~216 |
| A2 | ρ=0 | 108 |
| A2-amp | ρ×3 | +108 |
| A7 | `U_state` 权重=0；`PE_schema` 权重=0 | 216 |
| A3 | 6 个 β=0 | 108 |
| A4 | λ4=0 | 108 |
| **合计** | | **约 1,080 runs** |

A1 需要小改代码（`retrieval/scoring.py` + `config.py`）；A2/A3/A4/A7 只改 config；A5 只改场景 JSON。

### 7.3 判决顺序

1. **A5**：唯一强结论是否刺激设计产物；
2. **A1/A2 + 放大档**：最弱的两条自反馈是否成立；
3. **A7**：两条直接跨轨边（Z→B、B→Z）是否有效；
4. **A3/A4**：便宜，一次做完；
5. **A6 不做**，除非坚持三回路叙事并愿意改主路径。

### 7.4 功能阈值（跑之前定死）

建议预注册：

- margin / strength 绝对变化 **≥0.05**；
- ΔV **≥0.03**；
- loop gain 相对变化 **≥10%**；
- 回归半衰期相对变化 **≥10%**；
- 方向一致 **≥2/3 cells**。

不达标 → 冻结为常数或删，不写进论文。

---

## 8. 现在不能声称什么

1. 不能说“三条跨轨回路都闭合”；
2. 不能说“B→R→B 默认成立”；
3. 不能说“助手回复可被检索”（已入库，但检索仍只索引 user_text）；
4. 不能说“删掉 42 个参数仍能复现四条结论”（必须重跑）；
5. 不能说“三轨统一”的承重墙是三条自反馈（真正的直接跨轨是 Z→B/B→Z）。

---

## 9. 一句话

> **当前模型不是“三条跨轨闭环”，而是“一个强门控 B→R + 三条经过 R 的自反馈 + 两条未测的直接跨轨边 Z→B/B→Z”；先修代码—文档不一致，再用 A5/A1/A2/A7 决定边界，最后压到 ~48 个核心参数。**

---

## 10. 2026-12-03 修复与测试

已修：

- `consolidate()` 不再改写 `importance`，只追加 pulse；
- `c_R` 明确为 trace-weighted，新增 `weighted_affect`，`mean_affect` 保留兼容；
- `MemoryItem.assistant_reply` + SQLite schema migration，回复已入库；
- `β_va` 改为负号：高唤醒拖低效价；
- 文档 `τ_c` → `τ_k`（每个 pulse 自己的 tau）；
- “六条边”统一为 8 条。

测试：`pytest -q`，**49 passed**。

仍未解决（不是本轮修复范围）：

- 助手回复已入库，但检索只索引 user_text，尚不可检索；
- `I` 现已固定，但历史 run 的旧结果是在“会轻微再巩固”的旧代码下产生的，不能与新结果直接混用；
- 三回路/两闸门边界仍待 A1/A2/A5/A7 实验；
- `A6`（把 R→B 加进主路径）未做。

---

### 代码依据

- `core.py:150`：PE 权重；
- `core.py:173`：事件 stance；
- `core.py:191-196`：R→Z；
- `core.py:234-241`：主路径 B 更新；
- `core.py:246-247`：R→M；
- `core.py:250-267`：System 2 触发；
- `core.py:432-448`：System 2 内 R→B；
- `scheduler.py:37-49`：阈值；
- `scoring.py:40-46`：scene/affect 72/28；
- `scoring.py:49-61`：B→R；
- `scoring.py:80`：M→R；
- `trace.py:103-105`：`I` 再巩固；
- `types.py:369-378`：`c_R` 加权；
- `beliefs.py:135`：Z→B 的 0.45 U；
- `sde.py:52`：`β_va` 符号；
- `sde.py:73-78`：R→Z；
- `sde.py:161-167`：PE→U；
- `config.py:90-113`：β/σ/温度参数。
