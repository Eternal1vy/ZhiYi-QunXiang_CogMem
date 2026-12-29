# 曝光频率校准：从真实事件到 media_repetition

> **2026-12-27 注**：本文写于 seed 转发 bug 修复前——文中的 5-seed 数字实为同一条 seed 0 轨迹重复（seed 0 数值仍有效，多 seed 声明作废）。真 seeds 重跑：旧配置（selective 0 / coupling 0）下「同一故事重复 8 次」仍为 5/5（final .635，见 `media_repetition.json`）；demo 配置（selective 1 / coupling 1）下同一故事 k8 只有 9/20（45%）、k10 19/20、k20 20/20（见 `event_sequence_ignition.json`）；多来源交替与同可信度/可信度对照（20 seeds）见 `multisource_sequence.json`、`event_sequence_ignition.json` 与本文第 7 节。详见 [SEED_BUG_NOTE.md](SEED_BUG_NOTE.md)。

> 文件：`data/media_coverage_samsung.json`
>
> 目标：不用“8 次”当事实，而是看真实事件中到底有多少来源、多少天、什么节奏。

---

## 1. 已观测到的覆盖

Samsung Health AI consent：

```text
时间窗口：2026-07-13 到 2026-07-16（约 4 天）
可见文章：至少 12 篇
可见媒体：至少 12 个来源
初始：early July consent prompt
报道：2026-07-13/14
跟进：2026-07-16
```

包括：

```text
Android Authority
SamMobile
TechRepublic
Digital Trends
PhoneArena
Tech Advisor
PCMag
WinFuture
3DNews
RTBF
Yahoo Tech
其他后续报道
```

注意：

```text
这不是穷尽统计
不是每个用户的曝光次数
不是 impression
不是热搜
```

---

## 2. 真实曝光不是“同一故事重复 8 次”

真实事件更像：

```text
多个来源
多个 framing
初始报道
后续澄清
用户讨论
公司回应
持续数天
```

而当前模型的：

```text
media_repetition = 8
```

是：

```text
同一 outlet
同一故事
连续 8 轮
```

所以二者不等价。

当前模型里的“8 次”只能解释为：

```text
重复曝光/持续报道的机制存在性代理
```

不能解释为：

```text
真实用户会看 8 次同一篇报道
真实事件需要 8 篇报道
```

---

## 3. 可以校准什么

### 可以

```text
事件窗口长度
来源数量
报道/回应的先后顺序
单次 vs 多来源
持续天数
初始报道 → 公司澄清 → 用户讨论 的节奏
```

### 不能

```text
每个用户实际看到几次
平台 impression
算法分发
截图/转发次数
```

没有平台数据时，只能：

```text
用来源数量/报道窗口作为 exposure proxy
并明确标注
```

---

## 4. 对模型的建议

不要继续把：

```text
media_repetition = 8
```

当成现实参数。

下一步应该测试：

```text
same-source repetition
vs
multi-source repetition
vs
event sequence
```

并比较：

```text
T50 .6
final
peak
disabled
```

当前已经知道：

```text
单次高可信报道：0/5（真 seeds，旧配置）
同一故事重复 8 次：5/5（真 seeds，旧配置 selective 0 / coupling 0，final .635）
```

但还不知道：

```text
多来源 8 次是否也 5/5              → 见第 7 节：demo 配置下 20/20（final .678，T50 6.30）；但同可信度对照（samecred 11/20 ≈ 单来源 9/20）表明是可信度剂量效应（20 seeds）
单次高显著报道是否能 cascade        → 已答：单次高可信报道（cred .90）真 seeds 仍 0/5，见 EXTERNAL_IGNITION.md
公司回应是否抵消                    → 仍未单测（consent_warning 单次 0/5）
```

---

## 5. 目前初始状态还缺什么

```text
claim-specific belief
trust_in_company
baseline disabled rate
```

这些不能从媒体覆盖中得到。  
需要：

```text
calibrations/survey_smartwatch_privacy.md
```

或至少：

```text
D 20 人 + A/B/C/E 各 2–3 人
```

---

## 6. 一句话

> **真实 Samsung 事件是“4 天内至少 12 个来源的多源报道序列”，当前模型的“同一故事重复 8 次”只是重复曝光的机制代理，不是曝光频率校准；下一步应比较多来源、单次高显著事件和事件序列，并用问卷补 claim-specific belief。**

---

## 7. 真 seeds 重跑与多来源实验（2026-12-27）

### 7.1 旧配置（selective 0 / coupling 0）真 seeds 重跑

文件：`runs/social_eval/media_repetition.json`（50 agents，30 rounds，无种子，seeds 0–4）。这是 §2 所说“同一故事重复 8 次”的原始配置（demo 配置 selective 1 / coupling 1 下的结果不同，见 [EVENT_SEQUENCE_IGNITION.md](EVENT_SEQUENCE_IGNITION.md)）。

| 重复次数 | final | peak | T50 .6 | cascade | disabled |
|---:|---:|---:|---|---:|---:|
| 1 | .014 | .256 | None | 0/5 | 5.6 |
| 2 | .028 | .324 | None | 0/5 | 10.0 |
| 4 | .047 | .446 | None | 0/5 | 26.2 |
| 8 | .635 | .635 | 7, 7, 8, 10, 8 | **5/5** | 28.0 |

- 「同一故事重复 8 次 → 5/5」在旧配置 + 真 seeds 下**仍然成立**（final .635，各 seed .605–.659），旧数字的数值口径以重跑为准。
- 但在 demo 配置（selective 1 / coupling 1）下，同一故事 k8 只有 2/5，需要 k≥10；两种配置不可直接对比。见 [EVENT_SEQUENCE_IGNITION.md](EVENT_SEQUENCE_IGNITION.md)。

### 7.2 单次外部事件（旧配置，真 seeds 重跑）

文件：`runs/social_eval/external_ignition.json`。credible_media（cred .90）0/5、lowcred_rumor 0/5、consent_warning 0/5 → §4 的问题「单次高显著报道是否能 cascade」在单次发布口径下答案是否；见 [EXTERNAL_IGNITION.md](EXTERNAL_IGNITION.md)。

### 7.3 多来源 8 次是否也 5/5（demo 配置）

文件：`runs/social_eval/multisource_sequence.json`（`multi_source_rounds = k`：第 1 轮 tech_daily e03，第 2..k 轮 tech_daily e03 与 independent_lab 复核（stance .8，cred .90）交替；`multi_source_credibility=.55` 为同可信度对照）。详细表格见 [EVENT_SEQUENCE_IGNITION.md](EVENT_SEQUENCE_IGNITION.md) §8。

初版 5 seeds（2026-12-27）：

| 来源方案 | k=6 | k=8 | k=10 |
|---|---|---|---|
| 单一来源（e03 连发） | 0/5，final .333 | 2/5，final .495 | 5/5，final .645，T50 8–10 |
| 多来源交替 | 4/5，final .611，T50 6 | **5/5，final .672，T50 6–7** | **5/5，final .718，T50 6–7** |

**2026-12-28 巩固批（真 seeds 0–19，四路对照）**：alt_k6/k8/k10 扩到 20 seeds，并补 samecred（第二来源 cred .55）与 seq_cred90（单来源 cred .90）：

| 来源方案（20 seeds） | k=6 | k=8 | k=10 |
|---|---|---|---|
| seq（1 来源，e03 cred .55） | .326，0/20 | .499，9/20，T50 8.33 | .645，19/20，T50 8.89 |
| seq_cred90（1 来源，e03 cred .90） | — | .719，**20/20**，T50 5.25 | .756，**20/20**，T50 5.25 |
| samecred（2 来源交替，第二来源 cred .55） | .326，1/20 | .553，11/20，T50 9.27 | .642，18/20，T50 8.67 |
| alt（2 来源交替，第二来源 cred .90） | .605，17/20，T50 6.35 | .678，**20/20**，T50 6.30 | .721，**20/20**，T50 6.30 |

- 答案：**多来源交替 8 次在 demo 配置下 20 seeds 是 20/20**（final .678，T50 6.30）；但它相对单来源的优势不是“来源多样性”——同可信度第二来源（samecred）与单来源无可分辨差异（k8 11/20 vs 9/20，p=.75；final 配对差 +.054 / −.003 / −.000）。
- 真正起作用的是**可信度剂量**：单来源把 e03 提到 .90（seq_cred90）k8 就 20/20（.719，T50 5.25），反超 alt（alt 一半轮次仍是 .55 可信度）；alt vs samecred 的唯一差别就是第二来源 credibility .90 vs .55（配对 20/20 更高）。kernel 里没有来源身份变量，outlet 只经 reach + credibility 生效。
- alt_k10 的 .721 仍未到合成种子平台（(1,1) 20-seed .749；seq_cred90_k10 .756）。
- 与 §2 的真实事件对照：真实 Samsung 事件是 4 天 + 多来源 + 多 framing；多来源交替臂在结构上比“同一故事重复 8 次”更接近它，但仍是 mechanism proxy，不是印象级校准。

### 7.4 仍未做

```text
（同可信度第二来源臂已于 2026-12-28 做完：samecred_k6/8/10 ≈ seq，见 7.3 与 EVENT_SEQUENCE_IGNITION.md §8）
公司回应 / 澄清插入序列的影响
真实曝光频率（impression）标定
```
