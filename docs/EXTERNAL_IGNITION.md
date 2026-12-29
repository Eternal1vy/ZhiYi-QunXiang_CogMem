# 外部点火实验：参考事件支持的 ignition

> 目标：用参考事件支持的“外部报道 / rumor / 公司 consent 警告”作为点火，不使用 B 组 6/50 高信念。
>
> 文件：`runs/social_eval/external_ignition.json`（20 runs = 4 modes × 5 seeds）
> 脚本：`scripts/run_external_ignition.py`
>
> **2026-12-27 重跑说明**：本文数字已更新为 seed 转发 bug 修复后的真 seeds 0–4（旧版「5 seeds」实为 seed 0 重复；旧数字只与新版 seed 0 行对应）。详见 [SEED_BUG_NOTE.md](SEED_BUG_NOTE.md)。

---

## 1. 设计

```text
50 agents, 30 rounds, 5 seeds (0..4, 真 seed)
no high seed (外部模式)
selective_exposure = 0
micro_macro_coupling = 0
peer_pressure = 0
public_rate = .20
condition = none
```

对照：

```text
B_group_no_selective = B 组 6 个高信念(.85)，但 selective_exposure = 0（coupling 仍 0）
```

外部模式（均为第 1 轮单次发布）：

```text
ignition_mode = credible_media：tech_daily 高可信报道，credibility=.90，stance=.70
ignition_mode = lowcred_rumor：tech_daily 低可信传言，credibility=.20，stance=.80
ignition_mode = consent_warning：公司（C-1）consent 警告，credibility=.90，stance=.65
```

---

## 2. 结果（真 seeds 0–4）

| 模式 | final | peak | p90 | max | T50 .4 | T50 .5 | T50 .6 | cascade | disabled |
|---|---:|---:|---:|---:|---|---|---|---:|---:|
| credible_media | .027 | .290 | .050 | .095 | None | None | None | 0/5 | 8.2 |
| lowcred_rumor | .014 | .200 | .031 | .060 | None | None | None | 0/5 | 3.4 |
| consent_warning | .012 | .240 | .025 | .042 | None | None | None | 0/5 | 1.8 |
| B_group_no_selective | .394 | .592 | .434 | .454 | 2 / 7 / 2 / 4 / 5 | 6 / 20 / 4 / 4 / — | 8 / — / 6 / — / — | **2/5** | 28.0 |

逐 seed final：

| seed | credible_media | lowcred_rumor | consent_warning | B_group_no_selective |
|---|---:|---:|---:|---:|
| 0 | .008 | .005 | .005 | .691 |
| 1 | .062 | .039 | .031 | .544 |
| 2 | .006 | .008 | .001 | .693 |
| 3 | .042 | .013 | .022 | .019 |
| 4 | .016 | .006 | .001 | .021 |

---

## 3. 关键发现

### 1. 单次外部事件不足以触发 cascade（真 seed 下仍是稳健负结果）

```text
credible_media：0/5
lowcred_rumor：0/5
consent_warning：0/5
```

final .012–.027、peak .20–.29、T50 .4 / .5 / .6 全 None。单次外部报道、单次 rumor、单次公司 consent 警告都没有形成级联。

### 2. 高可信不等于足够

```text
credible_media credibility=.90，仍 0/5
单次高可信报道 < 持续重复曝光
```

### 3. 【更正】无 selective exposure 时 B 组点火不是 5/5

旧文「B 组高信念 + selective_exposure=0 → 5/5 T50 .6 = 8」是伪 seed 结果（= seed 0 重复 5 次）。真 seeds 0–4 下 `B_group_no_selective` 只有 **2/5** cascade（20 seeds 2×2 中该格为 5/20 = 25%，见下）：

```text
seed 0：T50 .6 = 8，final .691
seed 2：T50 .6 = 6，final .693
seed 1：final .544（T50 .5 = 20，但没到 .6）
seed 3 / 4：final .019 / .021（未扩散）
```

所以旧结论「B 组点火不依赖 selective exposure」**不成立**：在 selective 0 且 coupling 0 的配置下，B 组种子级联并不稳健；而 demo treatment 配置（selective 1.0、coupling 1.0）下 B×6@.85 真 seeds 5/5（`event_sequence_ignition.json` 的 seed_B6：final .741–.821，T50 5/12/14/10/11）；同配置 20 seeds 见下方 2×2 的 (1,1) 格（.749 ± .061，20/20）。

**2026-12-27 已做 selective × coupling 2×2（真 seeds 0–19，80 runs）**（`coupling_selective.json`，B×6@.85 在 4 格都有，见 [MICRO_MACRO_COUPLING.md](MICRO_MACRO_COUPLING.md) §7）：

| coupling | selective | final (mean ± sd) | cascade (T50 .6) | T50 .6 均值（cascade seeds） |
|---:|---:|---:|---:|---:|
| 0 | 0 | .293 ± .290 | 5/20（25%） | 8.0（5–11） |
| 0 | 1 | .775 ± .039 | **20/20** | 8.1（3–15） |
| 1 | 0 | .126 ± .243 | 4/20（20%） | 8.25（6–14） |
| 1 | 1 | .749 ± .061 | **20/20** | 9.45（4–16） |

起作用的主要是 **selective exposure**：selective=1 时 coupling 0/1 都 20/20（合计 40/40）；selective=0 时 coupling 0/1 只有 5/20 与 4/20（合计 9/40 = 22.5%，Wilson 95% CI 12.3–37.5%；两 coupling 格之间 Fisher / McNemar p = 1.0），其中 (0,0) 的 seeds 0–4 逐 seed 等于本页的 `B_group_no_selective`。coupling 只把终值压低（selective=1 时 −.026、T50 略晚 1.35 轮；selective=0 时 final 均值 .293 → .126、失败 seed 崩得更深），不是 B_group_no_selective 掉到 2/5 的原因。selective=0 的结果双峰（final .0001–.723；(0,0) 成功 seed {0,2,8,9,16}、(1,0) {2,3,5,16}，交集 {2,16}；20 个 seed 里 7 个至少成功一次），且 (1,0) seed 5 跨 .6 后跌回 .015（T50 跨阈不保证持久）。

### 4. 媒体重复 8 次在旧配置下真 seeds 仍 5/5；demo 配置需 k≥10

`media_repetition.json` 真 seeds 重跑（selective 0 / coupling 0）：

```text
k1：0/5，final .014，peak .256
k2：0/5，final .028，peak .324
k4：0/5，final .047，peak .446
k8：5/5，final .635，T50 .6 = 7 / 7 / 8 / 10 / 8，disabled 28
```

但在 demo treatment 配置（selective 1.0 / coupling 1.0）下，同一故事重复（20 seeds）k8 只有 9/20（45%，final .499），k10 19/20（.645）、k20 20/20（.776）；k12 5/5（.692）、k14 5/5（.726）、k16 5/5（.749）仍是 5 seeds；单来源把 e03 可信度提到 .90 后 k8 即 20/20（.719，T50 5.25）——见 [EVENT_SEQUENCE_IGNITION.md](EVENT_SEQUENCE_IGNITION.md)。多来源交替与同可信度对照见 `multisource_sequence.json` 与 §4 第 3 条。

### 5. 参考事件更像“持续报道/事件序列”，不是单次信息

现实事件（Samsung/Interaxon/Oura）都有初始曝光、媒体跟进、公司回应、用户讨论、持续数天。单次消息不足以代表真实事件——真 seed 重跑后这一点更加明确（三种单次外部事件全部 0/5）。

---

## 4. 当前点火类型（真 seeds 口径）

```text
1. 结构点火（合成）：B 组 6 人 @.85
   - demo treatment 配置（selective 1 / coupling 1）：5/5，final .741–.821
   - selective 0 / coupling 0：2/5，final .394（.019–.693）
   - 2×2（真 seeds 0–19，80 runs）：selective 1 时 coupling 0/1 均 20/20（.775 / .749）；selective 0 时 coupling 0/1 为 5/20、4/20（.293 / .126，合计 9/40 = 22.5%）→ 稳健性主要靠 selective exposure，coupling 仅二阶
2. 同一故事重复（e03，无种子；20 seeds：k6/k8/k10/k20；5 seeds：k1–k4/k12/k14/k16）
   - demo 配置：k6 0/20（.326）、k8 9/20（45%，.499）、k10 19/20（.645）、k20 20/20（.776 ± .005）；k12 5/5（.692）、k14 5/5（.726）、k16 5/5（.749）；k≤4 0/5
   - 单来源高可信（e03 cred .90，20 seeds）：k8 20/20（.719，T50 5.25）、k10 20/20（.756）
   - selective 0 / coupling 0：k8 5/5（.635）；k≤4 0/5
3. 多来源交替序列 / 同可信度对照（无种子，demo 配置；k6/k8/k10 真 seeds 0–19，k2/k4 5 seeds）：
   - alt（independent_lab cred .90）：k6 17/20（.605）、k8 20/20（.678，T50 6.30）、k10 20/20（.721，T50 6.30）；k2 0/5、k4 1/5
   - samecred（independent_lab cred .55）：k6 1/20（.326）、k8 11/20（.553）、k10 18/20（.642）≈ 单来源（0/20、9/20、19/20）→ 第二来源本身无可分辨作用
   - alt vs samecred 唯一差别是可信度 .90 vs .55（配对 20/20 更高）→「多来源效应」= 可信度剂量效应；单来源 cred .90（seq_cred90）k8 .719、k10 .756，反超 alt（详见 EVENT_SEQUENCE_IGNITION.md §8 与 `multisource_sequence.json`）
4. 外部单次事件：credible media / lowcred rumor / consent warning 均 0/5
```

---

## 5. 仍然不能说

```text
不能说“参考事件中一次报道就能 cascade”
不能说“记者高信念是唯一机制”
不能说“外部单次事件无效是因为真实社会无效”
不能说“高可信媒体在现实中一定无效”
不能说“B 组级联在任何配置下都需要 selective exposure”（2×2 只覆盖本配置：20 seeds 下 selective 1 → 40/40、selective 0 → 9/40 = 22.5%（Wilson 95% CI 12.3–37.5%）；B×6 种子、该网络 / 参数下成立，未外推）
不能说“coupling 导致 B_group_no_selective 掉到 2/5”（2×2 显示 selective 0 时 coupling 0/1 的 cascade 率为 5/20 vs 4/20，Fisher p = 1.0；coupling 只是压低终值）
不能说“多来源比单一来源更有效”（20 seeds 四路对照：同可信度第二来源 samecred ≈ 单来源 seq，k8 11/20 vs 9/20；alt 的优势来自第二来源 credibility .90，单来源 cred .90 甚至反超 alt）
不能说“k8 或 k10 是稳定开关”（seq_k8 只有 9/20 = 45%，Wilson 25.8–65.8%；seq_k10 19/20，seed 19 final .599、seed 18 跨过又回落 .592）
```

---

## 6. 下一步

```text
1. ~~selective × coupling 2×2（B×6@.85 对照）解释 B_group_no_selective 为何掉到 2/5；扩到 20 seeds~~ 已做（真 seeds 0–19，`coupling_selective.json`，80 runs）：selective 1 两格 20/20、selective 0 两格 5/20 与 4/20（合计 9/40 = 22.5%）→ 主因是 selective exposure，coupling 仅二阶；见 MICRO_MACRO_COUPLING.md §7
2. ~~多来源序列在更小 k 下是否可行~~ 已做（20 seeds 巩固批）：alt_k6 17/20、alt_k8 20/20（.678，T50 6.30）、alt_k10 20/20（.721）；同可信度对照已完成（见 EVENT_SEQUENCE_IGNITION.md §8）
3. 其余旧实验按需用真 seeds 重跑（清单见 SEED_BUG_NOTE.md）
4. ~~同可信度第二来源对照（拆开“多来源”与“高可信度”）~~ 已做（真 seeds 0–19）：samecred_k6/8/10 ≈ seq_k6/8/10（k8 11/20 vs 9/20，Fisher p=.75），seq_cred90_k8/10 20/20 → 是可信度效应，不是来源多样性；见 EVENT_SEQUENCE_IGNITION.md §8
```

## 一句话

> **真 seeds 下：单次外部媒体 / rumor / consent 事件仍 0/5；B 组 6 人高信念在关闭 selective exposure 时 20 seeds 下只有 9/40 cascade（22.5%，两 coupling 格 5/20 与 4/20，与 coupling 无关；旧文的 5/5 作废）；旧配置媒体重复 8 次 5/5 成立、demo 配置 k8 9/20、k10 19/20、k20 20/20（.776）；单来源把 e03 可信度提到 .90 后 k8 即 20/20（.719）；多来源交替的优势（alt_k8 20/20 .678）来自第二来源 cred .90 而非来源多样性（samecred_k8 11/20 ≈ seq 9/20）；点火更像是“持续事件序列”而非“单次曝光”。**
