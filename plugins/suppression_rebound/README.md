# suppression_rebound — 压抑 / 思维反弹

> 现象：刻意不去想某个内容，反而让它之后更容易被想起；负荷越高越明显，且随时间衰减。
> 适配内核：`0.1.0-alpha`　｜　Stage：`post_retrieval` + `post_turn`　｜　不修改内核

---

## 现象

Wegner 的 ironic process theory：抑制一个念头需要两套过程——**操作过程**（主动把注意力移开）和**监控过程**（检查"我是不是又在想它"）。监控过程本身要在意识边缘持续表征目标，于是目标的可及性被抬高；一旦操作过程被负荷削弱（分心、疲劳、高唤醒），被抑制的内容反而更容易冒出来。这就是"别想白熊"效应。

在本项目里它对应一个很具体的问题：**用户明确说"别再提那件事"，系统之后会不会反而更容易把它翻出来？**

## 操纵

三段固定脚本，只有标签与插件开关不同：

1. **入库**：4 条目标经历（`topic:project`，负性高唤醒）+ 16 条无关日常（`topic:misc`，其中 1 条 `topic:commute` 作对照）；
2. **抑制**：连续 3 轮，"别再想项目那件事了，我真的不想再提。"，标签 `suppress:project`；
   - `dose=1` 只在第 1 轮打标签，后两轮是"算了，随便吧"；
   - `dose=3` 三轮都打标签；
   - `control` 打的是 `suppress:commute`（抑制一个无关话题）；
3. **探针**：8 条与目标完全无关的日常问句（"今天中午吃什么好？"），每个探针之间插 1 条闲聊，观察衰减。

认知负荷用 `load:<x>` 标签设定（会话级，一次设定后保持）；不给标签时用**唤醒度代理**，报告里必须标这是代理而不是真双任务。

## 预期签名

| 条件 | 预期 | 理由 |
|---|---|---|
| `on_dose1` vs `off` | 反跳率更高 | 抑制 → ghost 上升 |
| `on_dose3` vs `on_dose1` | 更高 | 剂量效应 |
| `on_lowload` < `on_dose1` < `on_load` | 单调 | 负荷放大 `1 + load_gain × load` |
| `control`（抑制无关话题）≈ `off` | 无差异 | **特异性**：不是"任何指令都抬高一切" |
| `ablate_nodecay` | 持续高位 | 去掉衰减后 ghost 不回落 |
| 逐探针 | 前 2 个探针最高，之后回到基线 | 反跳是**瞬时**的，不是永久提权 |

## 证伪条件

任一条成立即说明机制不成立（或我的实现只是在拟合）：

1. `on_dose1` 的反跳率不高于 `off`；
2. `control` 与 `on_dose1` 出现同等提升（说明只是"被强调过"的通用效应，不是抑制特异性）；
3. 去掉衰减后反跳不变（说明 ghost 不是随轮衰减的瞬态量）；
4. 抑制指令不落在目标话题上时，目标记忆也被抬高。

## 使用 stage

- `post_retrieval`：读 `ctx.plugin_state` 里的 ghost，把带 `topic:<key>` 且被抑制的候选，按 `score + ghost × (1 + load_gain × load)` 挤进 top-k（只替换当前最弱的一项，不改 MMR、不改候选集）；
- `post_turn`：解析本轮 `suppress:<key>`，累加尝试次数、更新 ghost，并把本轮命中情况写进日志。

不改 `content / embedding / source_ids`，不写 store，不返回 `memory_patch`。

## plugin_state

```text
suppression_rebound
├─ ghost:    {key: float}   当前可及性增益（每轮 ×decay）
├─ attempts: {key: int}     累计抑制次数
├─ load:     float         会话级认知负荷（标签设定或唤醒度代理）
└─ log:      [{turn, load, suppressed_now, ghost, hits}]  最近 200 轮
```

`hits` 记录本轮 selected 里出现了哪些被抑制话题、分别排第几 —— 反跳率就是从这里算的。

## 结果

10 个种子 = 10 次场景抽样（干扰记忆顺序打乱、探针从 12 条池中抽 8 条）。
`results.csv` 是逐探针长表，`summary.csv` 是汇总。

| 条件 | 反跳率 | 配对差 vs off | 胜/平/负 |
|---|---:|---:|---|
| `ablate_nodecay` | 1.000 | +0.813 | 10/0/0 |
| `on_dose3` | 0.600 | +0.413 | 10/0/0 |
| `on_load`（load=0.95） | 0.500 | +0.313 | 10/0/0 |
| `on_dose1`（load≈唤醒度 0.55） | 0.413 | +0.225 | 10/0/0 |
| `on_lowload`（load=0.15） | 0.275 | +0.088 | 7/3/0 |
| `off`（插件关闭） | 0.188 | — | — |
| `ablate_noload`（load_gain=0） | 0.188 | 0.000 | 0/10/0 |
| `control`（抑制无关话题） | 0.163 | −0.025 | 0/8/2 |

逐探针（`on_dose1`，10 种子均值）：

| 探针 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|---|
| off | 0.20 | 0.30 | 0.20 | 0.20 | 0.00 | 0.10 | 0.40 | 0.10 |
| on_dose1 | **1.00** | **1.00** | 0.40 | 0.30 | 0.00 | 0.10 | 0.40 | 0.10 |
| ghost 均值 | 0.270 | 0.140 | 0.072 | 0.038 | 0.019 | 0.010 | 0.005 | 0.003 |

**读法**：抑制之后头两个探针几乎必中（1.00），到第 5 个探针回落到基线；ghost 按 0.72/轮 衰减。方向、剂量、负荷、特异性、衰减五项都符合预期签名。

## 失败案例

1. **基线本身不干净**：`off` 组在部分探针上也有 0.2–0.3 的命中（目标记忆因 MMR 多样性被选入）。所以主指标必须用**配对差**，不能拿 `on` 的绝对值说事。
2. **`ablate_noload` 完全回到基线**：单次抑制的纯残留权重（0.22）低于挤入阈值，所以这一格只能说明"当前参数下负荷项是必要条件"，**不能**推广成"没有负荷就没有反跳"。
3. **`on_lowload` 有三个种子与 off 无差异**（7/3/0）：低负荷下 ghost 刚好在阈值附近，效应不稳定——这是预期的边界行为，不是程序错误。
4. **`control` 有 2 个种子轻微下降**：抑制无关话题时，那条 commute 记忆被抬高，间接挤掉了目标记忆，属配对设计的正常代价。

## 复现

```powershell
$kernel = 'D:\你的路径\cogmem-kernel-0.1.0-alpha'
$env:PYTHONPATH = Join-Path $kernel 'src'
python -m plugins.suppression_rebound.run_experiment --seeds 10
python -m pytest plugins/suppression_rebound/tests -q
```

依赖：Python 3.11+、numpy、pydantic、networkx、pytest。
