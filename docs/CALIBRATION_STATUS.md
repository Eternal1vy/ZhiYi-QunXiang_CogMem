# 校准状态：公开数据阶段

> 热搜不做。当前只测量公开可得到的初始/结构数据。
>
> 状态：**public_proxy_only；initial belief / behavior / network 仍未测量。**

---

## 1. 已完成的公开测量

### 1.1 参考事件

```text
Samsung Health AI training consent（2026-07）
Interaxon/Muse EEG AI training（2026-11）
Oura/Palantir data-sharing rumor（2025-12）
Strava heatmap（2017-2018）
```

### 1.2 公开可观察事实

```text
Samsung Health consent prompt
opt-out warning / delete / sync
later Samsung clarification
```

### 1.3 公开代理变量

用 Pew 2023 数据作为通用隐私态度 proxy：

```text
privacy_concern = .81
lack_of_control = .73
trust in companies on AI = .30
privacy understanding = .33
```

这些不是 Samsung 或 smartwatch 特定数据，只是公开代理。

### 1.4 表达分布

```text
PHEME n=4519
Support .201 / Deny .076 / Query .079 / Comment .643
```

只用于表达分布，不用于初始 belief。

---

## 2. 当前分组校准

| 组 | 当前状态 |
|---|---|
| A 工程师 | 合成；无公开工程师泄露对应 |
| B 科技记者 | 公开事件中有对应媒体角色 |
| C 公司公关 | 公开事件中有对应 |
| D 重度用户 | 有隐私担忧代理，但无真实比例/行为基线 |
| E 分析师 | 公开隐私/伦理研究者，可作角色参考 |

D 当前只填了：

```text
trust_in_company = .30（Pew AI company proxy）
privacy_concern = .81（Pew privacy concern proxy）
```

其余全部 `unmeasured`。

---

## 3. 仍然缺失的初始状态

```text
group count / role proportions
claim-specific initial belief
trust_in_company by role
reach / voice
media reach / credibility
behavior baseline
network topology
```

这些不能从 Pew 或 PHEME 直接得到。

因此当前：

```text
参考事件：已选定
公开代理：已测量
初始状态：未对齐
```

不能称：

```text
fully aligned
```

---

## 4. 下一步测量

### 必须做

1. 事件前小样本 survey：
   - belief
   - trust
   - baseline behavior
   - role/device/platform
2. 媒体 timeline：
   - Samsung 事件日期
   - 报道数量/媒体层级
3. 网络数据：
   - 公开回复/转发网络，或明确代理。

### 可选

```text
专家访谈
真实用户访谈
事件后 survey
```

### 不能做

```text
把 Pew 的 81% 直接当 D 的 claim belief
把 PHEME 的 SDQC 直接当初始 belief
把 B 组 6/50 高信念当真实初始状态
```

---

## 5. 当前 baseline / treatment

### Baseline

```text
high_seed = false
selective_exposure = 0
confirmation_bias = 0
```

### Treatment

```text
B 组高信念 .85
selective_exposure = 1
T50 阈值
behavior threshold
```

当前 cascade 结果属于 treatment 条件，不属于真实初始状态。

---

## 6. 一句话

> **公开可测的部分已经测量：Samsung 时间线、PHEME 表达分布、Pew 隐私态度代理；但 claim-specific initial belief、behavior baseline、网络和媒体 reach 仍缺失。因此当前是“公开代理校准”，还不是“真实社会初始状态对齐”。**
