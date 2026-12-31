# CogMem 设计文档：三轨统一架构

## 0. 设计立场

这不是三个并排的模块，而是一个**时间尺度分离的耦合随机系统**：

- **轨道 A（慢 / 离散）**：发生了什么。记忆以幂律变淡，但会被提取/反思脉冲重新激活。
- **轨道 B（更慢 / 参数化）**：我相信什么。信念不是 Prompt，而是精度门控的贝叶斯式更新。
- **轨道 C（快 / 连续 / 随机）**：我现在如何。V-A-U 随机微分方程，噪声随不确定度增大。

耦合点有三个：

1. `z`（当前情感）进入检索打分的情境项；
2. 检索到的记忆按痕迹强度加权的平均情感反过来进入 SDE 的 `Read(M,z)`；
3. 记忆中的 stance 进入信念更新，信念又进入下一轮检索的证实偏差项。

因此，单轮对话不是 `retrieve -> prompt -> answer`，而是：

```text
perceive -> predict -> PE -> SDE event step
         -> retrieval under mood -> memory resonance -> SDE recall step
         -> LLM generation -> encode -> schema update -> optional System 2
```

## 1. 一轮完整对话的时序（伪代码）

```python
def chat(user_text, scene, observed_affect=None):
    now = clock.now()
    o = observed_affect or parse_affect(user_text)
    e = parse_stance(user_text)                 # {axis: [-1, 1]}

    # --- 1. 预测误差 -------------------------------------------------
    z_hat = 0.65 * z + 0.35 * z_baseline
    pe_affect = normalized_l1(o, z_hat)
    pe_schema = mean(|e[a] - b[a]| for a in e)
    pe = 0.65 * pe_affect + 0.35 * pe_schema
    if o.valence < 0: pe *= 1.10

    # --- 2. 事件冲击（快轨道） ----------------------------------------
    z = euler_maruyama(
        z, drift=F(z, b, appraisal=o), diffusion=Sigma(z),
        dt=0.55, rng=rng
    )

    # --- 3. 心境检索（三轨耦合） --------------------------------------
    q = embed(scene + " " + user_text)
    candidates = store.list(agent_id)
    R = top_k(
        candidates,
        key=lambda m: w_rel * cos(q, m.embedding)
                    + lambda_trace * s(m, now)
                    + lambda_context * sim(z, m.affect, scene, m.scene)
                    + lambda_confirmation * dot(m.stance, b)
                    + lambda_unfinished * m.unfinished
    )

    # --- 4. 记忆共振（闪回的快速反馈） --------------------------------
    if R.selected:
        z = euler_maruyama(
            z, drift=F(z, b, recall=R.mean_affect),
            diffusion=Sigma(z), dt=0.20, rng=rng
        )

    # --- 5. System 1 生成 ---------------------------------------------
    temperature = bounded_temperature(z)
    reply = llm(system=persona_prompt, user=generation_prompt(z, b, R), T=temperature)

    # --- 6. 峰终编码 + 归档 -------------------------------------------
    card = peak_end_card([user_turn, assistant_turn])
    I = I0 + g_pe * abs(pe) * (1 + beta_A * o.arousal) + ...
    gamma = gamma0 - gamma_neg * max(0, -o.valence) * (0.5 + 0.5 * o.arousal)
    memory = MemoryItem(content=user_text, importance=I, gamma=gamma,
                        affect=blend(o, z), stance=e, unfinished=...)
    store.upsert(memory)

    # --- 7. B 更新 + 提取巩固 ------------------------------------------
    personality = update_beliefs(personality, e, uncertainty=z.U)
    for m in R.selected:
        store.upsert(add_pulse(m, now, gain=base + difficulty_gain * (1 - s(m))))

    # --- 8. 慢轨道 -----------------------------------------------------
    if U > theta_u or A > theta_a or pe > theta_pe or graph.fractured:
        system2(revalue_top_memories, aggregate_evidence, reflect)

    return reply, z, pe, R
```

## 2. 轨道 A：痕迹记忆

### 2.1 强度

\[
s_j(t)=I_j\left(1+\frac{t-t_j}{t_0}\right)^{-\gamma_j}
+\sum_k \eta_k e^{-(t-\tau_k)/\tau_k}
\]

实现见 `memory/trace.py::trace_strength`。

- 第一项是**重尾**遗忘：与指数衰减相比，老年高重要性记忆不会在 30 天后几乎归零。
- 第二项是**脉冲**：每次成功提取、System 2 重估都会写入一个 `TracePulse(at, gain, tau, reason)`。
- `I_j` 是编码时的重要性，不随后续提取直接改写；后续增强通过 pulse 表达，避免“强度”和“重要性”混为一个变量。

### 2.2 编码重要性

\[
I_j=I_0+g_{pe}|PE_j|(1+\beta_A A_j)
+g_{neg}\max(0,-V_j)(0.5+0.5A_j)
+g_{end}\cdot 2(P_j-0.5)
\]

其中 \(P_j\) 是峰终指数 \(\lambda P_{peak}+(1-\lambda)P_{end}\)。负性、高唤醒、预测误差大的事件更重要。

### 2.3 提取巩固

`consolidate()`：

- 计算当前强度 `s_before`；
- 难度 `d = 1 - s_before / max_strength`；
- 脉冲增益 `eta = base + difficulty_gain * d`；
- 更新 `last_accessed_at`、`rehearsals`、状态回 ACTIVE；
- **不修改 `importance`**：编码后 `I_j` 保持固定，增强只通过追加 pulse 表达。否则 dose 实验无法区分“编码重要性”和“再巩固重要性”。

这是“desirable difficulty / spacing effect”的最小实现，不是严格的分数阶微积分。

### 2.4 状态管理

- `ACTIVE ↔ DORMANT` 使用滞回阈值，避免在单一阈值附近抖动；
- `compression_candidates()` 只负责找出“老且休眠”的轨迹，真正的 gist 压缩留给后续维护任务；
- 这样不会在对话主路径上偷偷改变实验变量。

## 3. 轨道 B：信念图式

### 3.1 精度门控更新

对每个有证据的轴：

\[
U=\mathrm{clip}(0.55|\Delta|+0.45\,U_{state})
\]

\[
\alpha=\frac{U}{U+p},\qquad
b' = b+\eta\alpha(e-b)
\]

- \(p\) 是 `Belief.confidence`，表示精度/自信；
- \(U\) 是主观困惑：事件与当前信念的差异 + 当前不确定度；
- \(p\) 大 → \(\alpha\) 小 → 证实偏差/固执；
- \(U\) 大 → \(\alpha\) 大 → 顺应/重构。

### 3.2 冲突敏化与“相变”

- 阈值 \(\theta(b)=\max(\theta_{min},\theta_0 e^{-\kappa \cdot \text{conflicts}})\)；
- 当 \(|\Delta|>\theta\) 但更新步长不足时，`unresolved_conflicts += 1`；
- 连续 `conflict_patience` 次后，临时把 \(\alpha\) 提升到 `accommodation_boost`，允许一次更大的重构；
- 这会留下 `mode="accommodate"` 的记录与一条 reflection memory，供实验追踪。

这不是严格的贝叶斯后验更新，而是“精度加权、带滞回和敏化的近似”；名称在代码与文档中都避免过度声称。

### 3.3 信念图

`BeliefGraph`：

- 节点：五个信念轴；
- 边：共激活权重；
- 每轮有证据的轴集合会增强内部边，未共激活的边按 `graph_edge_decay` 衰减；
- 低于 `graph_prune` 的边被剪除；
- `topology()` 返回 `components / clustering / density / edge_count / mean_weight`。

`components` 增大或边数减少会被标记为 `fractured`，并作为 System 2 的触发条件之一。

**注意**：这是图拓扑，不是 TDA。若未来要做持续同调，需要另外的过滤复形与持久图计算。

## 4. 轨道 C：V-A-U SDE

### 4.1 漂移

\[
\begin{aligned}
dV &= \lambda_v(V^*-V)+\beta_{va}(A-A^*)-\beta_{vu}(U-U^*)\,dt \\
dA &= \lambda_a(A^*-A)+\beta_{av}|V-V^*|+\beta_{au}(U-U^*)\,dt \\
dU &= \lambda_u(U^*-U)+\beta_{uv}|V-V^*|+\beta_{ua}(A-A^*)\,dt
\end{aligned}
\]

外加：

- `appraisal`：事件观测把状态拉向 \(o_t\)；
- `recall`：被检索记忆按痕迹强度加权的平均情感把状态拉向 \(c_R\)；
- 所有状态在每一步后投影到 \(V\in[-1,1], A,U\in[0,1]\)。

### 4.2 状态依赖噪声

\[
\Sigma(z)=\mathrm{diag}(\sigma_V(z),\sigma_A(z),\sigma_U(z))
\]

\[
\sigma_V(z)=\sigma_V^0(1+k_{vU}U)\big(0.2+0.8\sqrt{1-V^2}\big)
\]

A/U 使用 \(\sqrt{x(1-x)}\) 形状。这样：

- 高 U 时 V/A 的扩散更大；
- 高 A 时 U 的扩散更大；
- 极端状态噪声自然收缩，避免越界；
- 关闭噪声时（消融）确定性轨迹完全可复现。

### 4.3 Euler-Maruyama

```python
drift = F(z)
diffusion = Sigma(z)
dW = rng.normal(0, sqrt(dt), size=3)
z_next = clip(z + drift * dt + diffusion * dW)
```

不使用 `solve_ivp`：SDE 的随机项需要在离散时间上积分，Euler-Maruyama 是正确的最小方法；`scipy` 不是必需品。

### 4.4 温度读出

\[
T=\mathrm{clip}\left(T_0+k_A(A-A^*)+k_U(U-U^*)+k_\sigma(\bar\Sigma/\bar\Sigma_0-1),T_{min},T_{max}\right)
\]

这是**启发式读出**，不是心理定律。它被收在一个函数里，便于消融和替换。

## 5. 统一检索

\[
\mathrm{score}(m_j)=\cos(q,e_j)+\lambda_1 s_j(t)+\lambda_2 \mathrm{sim}(z,c_j)+\lambda_3\langle e_j,b_t\rangle+\lambda_4\mathbb{1}[\text{unfinished}]
\]

实现细节：

- `s_j(t)` 除以 `max_strength` 归一化；
- `sim(z,c_j)` 由 72% 情感相似 + 28% 场景匹配组成；
- `⟨e_j,b_t⟩` 用 stance 向量与信念值的余弦型对齐，避免维度爆炸；
- `unfinished` 来自显式标签或文本标记；
- 休眠/压缩状态有惩罚；
- 先按分数取 `candidate_k`，再用 MMR 取 `top_k`；
- 每个分项都写进 `ScoredMemory.components`，消融时直接置零。

## 6. System 1 / System 2

System 1：

- 用当前 `z`、`b`、Top-K 记忆生成；
- 温度由 `z` 决定；
- 不进行额外推理。

System 2 触发：

- `U >= theta_u`；
- `A >= theta_a`；
- `PE >= theta_pe`；
- 信念图 `fractured`；
- 且满足冷却时间。

System 2 动作：

1. 对 top memories 加 `system2` pulse（重估）；
2. 聚合被回忆记忆的 stance，按痕迹强度加权；
3. 再做一次精度门控更新（允许重构）；
4. 生成一条 reflection memory；
5. 尝试把 U/A 拉低（不保证成功）。

默认阈值偏保守，普通 10 天场景不触发；`probe_system2` 用降低阈值的敏感性检查验证路径可达。这是“慢过程应该昂贵”的设计选择，但也意味着阈值需要后续校准。

## 7. 参数校准策略

### 7.1 不做什么

不为每个人物写一段“你是乐观的人”的 Prompt；不让 LLM 直接输出 `sigma_v` 或 `lambda_confirmation`。

### 7.2 做什么

`personas.py` 把 Big-Five 单调映射到参数：

| 参数 | 方向 | 理由 |
|---|---|---|
| `v_baseline` | ↑ Extraversion, ↑ Agreeableness, ↓ Neuroticism | 乐观/温和的基线效价 |
| `a_baseline`, `u_baseline` | ↑ Neuroticism | 慢性唤醒/担忧 |
| `lambda_v` | ↓ Neuroticism | 负性状态恢复更慢 |
| `sigma_v, sigma_a, sigma_u` | ↑ Neuroticism | 更大的内在噪声 |
| `beta_va` | ↑ Neuroticism | 唤醒更容易拖低效价 |
| `lambda_trace` | ↑ Neuroticism | 更依赖显著旧记忆 |
| `lambda_confirmation` | ↑ Neuroticism, ↓ Openness | 更强烈的证实偏差 |
| `lambda_context` | ↑ Neuroticism | 更受当前心境/场景影响 |

这些是**先验映射**，不是已验证的心理测量模型。正式校准应：

1. 用经验采样（ESM）收集同一用户多天的 V/A/U 与事件 appraisal；
2. 用分层贝叶斯拟合个体参数；
3. 留出一天做后验预测检查；
4. 报告参数不确定性与敏感性，而不是只报点估计。

### 7.3 两个原型

- `optimistic`：高 E/A、低 N；高基线 V、低 U、低噪声、低 λ_trace/λ_confirmation。
- `neurotic`：低 E/A、高 N；低基线 V、高 U、高噪声、高 λ_trace/λ_confirmation。

实验结果：同一段经历下，optimistic 的目标记忆排名约 2.75，neurotic 为 1.00；这不是写死的，而是参数映射与检索回路共同产生的。

## 8. Baseline 与消融设计

### 8.1 Baseline：传统 RAG Agent

- 只保留 `cos(q,e_j)` 的 top-k；
- 无情感状态、无 SDE、无图式、无 pulse；
- 无情境/证实/未完成项；
- LLM 仍可生成，但没有“内在状态”进入 prompt。

这是“向量检索 + LLM”的最小对照，不是稻草人：它保留了相同的记忆库、相同的编码内容、相同的生成模型。

### 8.2 消融

| 条件 | 改变 | 想回答的问题 |
|---|---|---|
| `no_sde_noise` | `Σ(z)=0` | 行为变化是否只是事件驱动？个体差异是否来自噪声？ |
| `no_confirmation` | `λ3=0` | 弱线索下旧伤压过新正面记忆，是否依赖证实偏差？ |
| `no_flashback` | pulse 增益=0 | 提取巩固是否独立贡献可回忆强度？ |
| `exponential` | 幂律→指数 | 长程记忆优势是否来自重尾？ |
| `baseline_rag` | 仅余弦 | 三轨系统相对传统 RAG 的增量在哪？ |

### 8.3 指标

- 目标记忆排名 / 分数边际；
- 目标痕迹强度 / pulse 占比；
- 选中记忆的负性比例 / 平均效价；
- ΔV/ΔA/ΔU（cue 前后）；
- cue-control 配对差（DID）；
- 跨 seed 的 SD(ΔV)（个体差异）；
- 证实偏差对齐度；
- 温度、System 2 触发。

这些是**行为代理**，不是“拟人化”本体论证明。

## 9. 研究扩展

### 方向 2：认知崩塌 / 信念相变

已完成最小版本（`docs/SCHEMA.md`）：在总负性证据相同（trust −3.0、world −1.5）的条件下，比较 gradual（10 次中等）与 abrupt（1 次极端 + 9 次小）。30 seeds 的结果：

- abrupt − gradual 的 max jump **+0.287**、path length **+0.222**；
- abrupt 触发 1 次 accommodation，gradual 为 0；
- 图拓扑从 5 条边/1 个分量变为 0 条边/5 个分量（gradual 为 1 条边/4 个分量）；
- 但最终 trust 只差 **+0.017**。

仍缺：路径依赖的顺序实验、阈值敏感性/有限尺度分析、与人类评分对照。注意：连通分量突变只能作为**图拓扑代理**，不能直接称为“相变”；需要有限尺度分析与零模型。

### 方向 3：群体极化

当前未实现。建议在单 Agent 闭环通过外部效度检查后再做：

- 每个 Agent 有独立 `M, b, z`；
- 跨 Agent 耦合项可写成对 `b` 或 `z` 的 Kuramoto 型拉拽；
- 观测群体观点方差、双峰性、回音室指标；
- 必须与“独立 Agent + 相同输入”的零模型比较，否则极化可能只是共同噪声。

## 9.5 单 Agent 鲁棒性操作化

后续研究新增 `Scenario` 抽象：内容模板 × cue 延迟 × dense/sparse 记忆模式。dense 模式下日常事件正常检索/编码；sparse 模式下日常日只推进时钟与 SDE，不检索、不编码。这样可以把“目标被反复提取（反刍/练习）”与“被动保持”分开，并测量 `target_selections`。

结果（详见 `docs/ROBUSTNESS.md`）：三轨分数相对 cosine RAG 的优势跨 3 内容 × 3 延迟稳定（9/9 cells），但 dense 再提取主要增加痕迹强度（+0.062, p=0.0002），没有显著改变 top-1 边际（+0.004, p=0.086）。因此排名效应不能被简化成“幂律单独造成”。

进一步的显式剂量实验（`docs/REHEARSAL.md`）关闭自动巩固，使用 0/1/3/9 次受控复习和 retrieval-only 探针：dose 9−0 对强度是 +0.131，对 top-1 边际只有 +0.026；而去掉证实偏差项带来 +0.413 的边际差。这说明 pulse 是强度调节器，不是排名总开关。

四步扩展（`docs/EMBEDDING.md`、`SPACING.md`、`WEIGHTS.md`、`DOSE_AFFECT.md`）分别回答：真实 embedding（本地 BGE，DeepSeek 无 embedding API）、固定剂量下的 spacing、λ 权重敏感性、以及 retrieval-only vs full affect loop。最重要的结论是：λ_confirmation 是当前候选池中 target 排第一的门控变量；受控 spaced 复习显著提高强度（+0.12）但边际只 +0.02；情感回路带来 −0.25 的 ΔV，却几乎不改变排名。

## 10. 效度威胁

1. **场景效度**：1 个 10 天 MVP + 3 个鲁棒性模板，仍为手写文本；非自然语料。
2. **测量效度**：appraisal 人工标注；词典只做 fallback。
3. **构念效度**：排名/边际/方差不是“情绪”本身。
4. **统计效度**：12–16 seeds 的稳定性诊断，不是人类样本显著性检验；指标多，存在多重比较。
5. **外部效度**：Mock LLM 固定文本；真实 LLM 的生成方差未评估。
6. **参数效度**：Big-Five 映射是先验，未拟合人类数据。
7. **实现效度**：pulse 的 rich-get-richer 会让高显著记忆被反复提取；sparse 对照显示它主要影响强度，而非 top-1 边际；仍需显式控制复习次数。

## 11. 结论

MVP 的贡献不是“做出了一个像人的 Agent”，而是：

- 把三个理论轨道落成**可计算、可消融、可复现**的耦合系统；
- 用配对场景与机制探针区分“语义相似”“痕迹显著”“证实偏差”“情感噪声”的独立贡献；
- 明确标注哪些是现象学近似、哪些是图拓扑代理、哪些只是启发式读出。

这比堆一个更复杂的多 Agent 叙事更接近可验证的认知计算研究。
