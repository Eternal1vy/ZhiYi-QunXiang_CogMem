# 剧本包与剧本模式指南

> 从群像主线 [README.md](social/README.md) 迁出的完整参考（总入口：[仓库根 README](../README.md)）：怎样为 Smartwatch Society 写一个新故事（剧本包 `scenarios/packs/<id>.json` + 事实脚本 `scenarios/<script>.json`），以及第 4 模式「剧本」GUI 的说明。
> 相关实现与验证见 [SCENARIO_CONSOLE.md](SCENARIO_CONSOLE.md) §7（解耦）、§8（剧本模式 GUI）。

---

## 4. 新建一个剧本包

引擎只负责「社会如何演化」，不认任何具体故事。要讲一个新故事，只需要两份 JSON：

- **剧本包** `scenarios/packs/<pack_id>.json` —— 设定：有哪些人、媒体出口、行为规则、模板台词、事件流、可调参数 `knobs`、点火预设、导演规则、LLM prompt、界面标签；
- **事实脚本** `scenarios/<script>.json` —— 这个故事的「事实」：传闻原文、真相，以及按轮次发生的事件 `events[]`（谁在什么时候发了什么）。

包里**不写**「谁会信、谁会转发、结局如何」—— 这些由内核 × 包参数 × 随机种子算出来。所以换一个故事 = 换这两份数据，内核代码一行不用改。

> 仓库附带一个现成模板 **`example_rumor`**（「充电宝充电时自燃」传闻：5 个群体、3 个事件、4 个可调参数、完整 LLM 台词设定）。它**没有**注册进内置页签，专门用来复制 / 对照。

### 4.1 包文件 `scenarios/packs/<pack_id>.json`

顶层键：

| 键 | 作用 | 要点 |
|---|---|---|
| `pack_id` | 包 id | **与文件名一致**。台词工具和观测台按场景 JSON 的 `meta.packId` → `scenarios/packs/<packId>.json` 找回它 |
| `pack_version` / `title` | 版本 / 标题 | `title` 用作沙盒页签默认短名与默认标题 |
| `script_file` | 事实脚本路径 | 相对**包文件**，如 `"../smartwatch_privacy.json"` |
| `groups[]` | 群体（必填 `group_id`、`label`） | 字段见 4.1.1；agent id = `<group_id>-<序号>` |
| `outlets[]` | 媒体出口：`outlet_id, label, kind, reach, credibility` | 影响力 = `reach × credibility`；事件与干预用 `outlet_id` 引用 |
| `behavior` | 「会改变行为的那群人」（不写 = 没有行为开关） | 见 4.1.2 |
| `copy` | 模板台词 + SDQC 阈值 | `templates{Support, Deny, Query, Comment}`、`forward_text`、`forward_credibility`(.55)、`role_gate{role: 概率}`（发言门槛）、`default_gate`(.6)、`sdqc{trust_low .40, belief_high .55, trust_high .55, belief_low .45, uncertainty_high .55}` |
| `streams[]` | 脚本化的发布流（重复报道 / 多来源交替 / 出口发布） | 见 4.1.3 |
| `knobs` | 暴露给沙盒 / 命令行的可调参数 | `key: {type: "int"｜"float", min, max（数字或 "rounds"）, default, nullable, label}`；`max: "rounds"` = 不超过轮数；`nullable: true` 且 `default: null` 的 float = 「用事件 / 流自带的可信度」 |
| `ignition` | 点火预设（实验用） | `name: {via: "media", outlet_id, text, stance, credibility}` 或 `{via: "agent", sender, recipients, text, stance, credibility, kind, visibility, …}`；只在 `run(..., ignition_mode=name)` 时 R1 注入，沙盒不用 |
| `event_overrides` | 按事件 id 覆盖（可不写） | `{"<event_id>": {"ignition_skips": true}}`（用 ignition 时跳过该事件）或 `{"<event_id>": {"stance_key": "<配置键>"}}`（立场改由配置项提供） |
| `director` | 导演规则（镜头怎么挑，可不写） | `outlet_group`（媒体方用哪个组色）、`group_voice_order[]`（每组首条公开发言镜头的顺序；缺省按组序且排除 `outlet_group`）、`featured_events[{rule, event_id, title, note}]`（为指定事件追加镜头） |
| `labels` | 界面上的中文名 | `groups{id: 名}`、`roles{role: 名}`、`behaviors{行为值: 名}`、`disabled_metric`（对比表第 4 项指标名）、`role_fallback`。**不填会回退成智能手表默认名，新包务必填** |
| `voice` | LLM 台词设定（可选，不跑 LLM 台词可整段省略） | `prompt_version, system, group_profiles{组id: {title, identity, voice, vocab, action, traits}}, sdqc_desc{4 类}, trust_subject, trust_gloss{high, mid, low}, behavior_lines{role: {triggered, open}}, comment_hint, rumor_hint, max_chars, max_cjk, lint{comment_conclusive, support_against[], deny_affirm_words[], rumor_deny_words[]}` |

#### 4.1.1 `groups[]` 字段

| 字段 | 默认 | 含义 |
|---|---|---|
| `group_id`, `label` | 必填 | 组 id（**当前观测台按 `A`–`E` 五组渲染**，见 §4.6）与中文名 |
| `role` | `"member"` | 角色；`copy.role_gate`、`behavior.role`、`labels.roles` 用它对应 |
| `count` | 1 | 基准人数；沙盒 / 库场景按 `count × 2`（`BASE.scale`）展开 |
| `reach` / `credibility` / `voice` | .3 / .5 / .5 | 触达（一句话能被多少人看到）/ 可信度 / 发言意愿 |
| `privacy_concern` | .5 | 安全 / 隐私关注（只进快照属性，不进行为公式） |
| `initial_belief` | .2 | 初始信念（对传闻，0–1） |
| `initial_affect` | 全 0 | `{valence, arousal, uncertainty}` 初始情绪 |
| `initial_behavior` | `"stay"` | 初始行为值（如 `using`）；和 `behavior.triggered` 对照判断谁「已经变了」 |
| `trust` | `{}` | `{其他组 id: 0–1}` 组间信任（对涉事方所在组的信任） |
| `color` | `#888888` | 群组色 |
| `belief_sd / affect_sd / trust_sd / privacy_sd` | .08 / .08 / .06 / .08 | 个体差异幅度（按种子随机） |
| `behavior_threshold` | .55 | 行为触发门槛（见 4.1.2） |
| `peer_pressure` | .10 | 同组同伴影响权重 |
| `within_degree / between_degree` | 2 / 1 | 组内 / 组间网络度数 |
| `institution` | false | 是否故事里的机构方（如公司公关） |

#### 4.1.2 `behavior`（行为开关规则）

```json
"behavior": {"role": "consumer", "triggered": "stopped",
             "weights": {"belief": 0.45, "distrust": 0.25, "arousal": 0.15, "peers": 0.15},
             "trust_drift": -0.005, "blocks": ["publish", "forward"]}
```

`role` 匹配的 agent 每轮算风险分 `risk = w.belief·belief + w.distrust·(1 − 对涉事组的信任) + w.arousal·arousal + w.peers·同组已触发占比`；`risk ≥ behavior_threshold` 就把行为从 `initial_behavior` 切成 `triggered`（**粘性**：之后不再恢复，且每轮信任 `+ trust_drift`）；已触发的人按 `blocks` 跳过「公开发言 / 私下转发」。终局处于 `triggered` 的人数就是对比表里的「终局关闭上传 / 停用」（`labels.disabled_metric`）。

#### 4.1.3 `streams[]`（重复报道 / 多来源）

| `type` | 需要的字段 | 行为 |
|---|---|---|
| `repeat` | `source_event`（事实脚本里某个事件 id）、`rounds_key`、`credibility_key`（可选） | 该事件 R1 首发；knob `rounds_key` = k（k > 1）时 R2…Rk 每轮重发一次（`credibility_key` 非空则替换可信度） |
| `alternate` | `rounds_key`、`members[]`（stream id 列表） | knob `rounds_key` = k 时 R2…Rk 每轮发 `members[轮次 % len]`（奇偶轮交替） |
| `publish` | `outlet_id`、`text`、`stance`、`kind`、`sdqc`、`credibility_default`、`credibility_key`（可选） | 自己不排程，只在被 `alternate.members` 选中时调用 `kernel.publish`（按出口 `reach` 抽受众；可信度空则用出口默认） |

每个 stream 还可带 `stream_id, label, cred_label, note`（编辑器里显示：数据流名 / 参数中文名 / 一行说明）。

### 4.2 事实脚本 `scenarios/<script>.json`

顶层：`scenario, title, claim_id, claim_text, truth, conditions: ["none"], events[]`。`truth` 只喂给 LLM 台词作语境，不进数值；引擎只读 `events[]`。事件字段：

| 字段 | 说明 |
|---|---|
| `id` | 事件 id（`streams.source_event`、`event_overrides`、导演 `featured_events` 用它引用） |
| `round`, `order` | 第几轮触发；同轮内的顺序（小者先） |
| `conditions[]` | 在哪些条件下生效。**库导出与沙盒的条件都是 `"none"`，必须含 `"none"`，否则事件永不触发** |
| `outlet_id` | 有它 = 媒体发布（`kernel.publish`，按出口 `reach` 随机抽受众），不用写 `sender` |
| `sender`, `recipients`（`"all"` 或 id 列表）, `visibility`（`public / private / media`）, `channel` | 没有 `outlet_id` = 个体消息，投递给 `recipients` |
| `kind` | `media / rumor / question / comment / action / debunk / announcement / prebunk …`（导演按 `media` `question` `rumor` `debunk` `action` 挑镜头） |
| `stance` | 0–1：消息对传闻的立场（越高越支持「传闻是真的」，0 = 断然否认，约 .5 中立） |
| `credibility` | 0–1：可信度 |
| `sdqc` | `Support / Deny / Query / Comment` |
| `text` | 事件原文：**剧本台词**，永远标注 `台词 场景`，LLM 不会改它 |
| `action: "takedown"` | （可选）关闭公开频道：之后公开表达不再投递（平台删帖 / 下架） |
| `behavior: "<行为值>"` | （可选，仅个体事件）把发送者的行为直接置为该值（如「已关闭上传」） |

### 4.3 六步做一个新剧本包

仓库里的 `example_rumor` 就是这么做的，可以直接复制。

**① 写事实脚本** `scenarios/<name>.json`：`claim_id / claim_text / truth` + 3–5 个事件，每个事件 `conditions` 里带 `"none"`。

**② 复制一个包改名**：`scenarios/packs/example_rumor.json`（最小）或 `smartwatch_privacy.json`（字段最全）→ 存成 `scenarios/packs/<pack_id>.json`，改 `pack_id / title / script_file / groups / outlets / behavior / copy / streams / knobs / labels / voice`。组用 `A`–`E`（原因见 §4.6）。

**③ 命令行直接试跑（不用注册任何东西）**——`sandbox_runner.py --base` 除库场景 id 外，也接受任意 `scenarios/packs/<pack_id>.json` 的 pack id：

```bash
PYTHONPATH=src python scripts/sandbox_runner.py --base example_rumor --print-config
# → 打印规范化配置：seed 0 / 30 轮 / 各 knob 默认值 / 各组 count×2

PYTHONPATH=src python scripts/sandbox_runner.py --base example_rumor \
    --set rounds=12 --set news_repeat=6 --set second_source_rounds=6 --set seed=1 --id example_rumor_s1
# → runs/sandbox/scenario_example_rumor_s1.json（26 人 · 12 轮 · 41 条消息 · 10 个镜头 · 约 21 秒）
```

未注册的新包用「空臂默认配置」当基准：seed 0、30 轮、公开率 .20、选择性接触 1、耦合 1、同伴压力 0、knob 默认值、人数 `count × 2`。`--set / --intervention / --config / --id / --short / --title / --desc / --order / --out / --print-config` 全部可用；导出的场景 JSON 里 `meta.config.base = <pack_id>`，所以之后在观测台按 F5 重跑也认这个新包。

**④ 放进观测台**：沙盒 JSON 在 `runs/sandbox/` 下 → 播放器里按 **F2**（或重启）出现页签，回放 / 观测 / 重跑（F5）都能看；顶部五格群体条、名册、行为 chip、出口名、数据流名、参数标签、对比指标名都读场景 JSON 的 `meta`，显示新包自己的名字。注意：**编辑模式的参数面板只认默认包的 4 个 knob 与五组 A–E**（§4.6），新包调参请用命令行 `--set` 重跑再按 F2。

**⑤（可选）配 LLM 台词**：`realize_scenario_voice.py` 按场景 `meta.packId` 取包里的 `voice` 段：

```bash
# 预览 prompt（无需 key、不写盘）
PYTHONPATH=src python scripts/realize_scenario_voice.py runs/sandbox/scenario_example_rumor_s1.json --preview 2
# 真实样例：只生成前 8 条对照（先审后批）
COGMEM_LLM_API_KEY=... python scripts/realize_scenario_voice.py runs/sandbox/scenario_example_rumor_s1.json --limit 8
# 批量 + 原位应用（之后观测台按 F2）
COGMEM_LLM_API_KEY=... python scripts/realize_scenario_voice.py runs/sandbox/scenario_example_rumor_s1.json
```

**⑥（可选）进内置 8 页签**：想让新剧本成为内置库场景（`--capture` / 随发布分发）时才需要——在 `scripts/export_scenarios.py` 的 `SCENARIOS` 加一条：

```python
{"id": "<scn_id>", "order": 9, "short": "页签短名", "title": "标题", "desc": "一句话",
 "arm": "<arm>", "pack": "<pack_id>", "config": {"<knob>": 8},
 "stats": ("<结果文件>.json", "<arm>")}
```

`stats` 指向 `runs/social_eval/<结果文件>.json`：导出器用 `results[<arm>]` 生成 `meta.stats` 一行、用 `runs[].seed == 0` 那一行做 seed-0 parity 校验（没有就报 `seed-0 parity failed` / `no seed 0 row`）；缺 `runs/social_eval/scenario_<id>_seed0_rounds.json` 快照缓存时会自动跑一次 seed 0 补上。`--only <scn_id>` 可单独导。细节见 [SCENARIO_CONSOLE.md](SCENARIO_CONSOLE.md) §7。

### 4.4 示例包 `example_rumor` 里有什么

| 文件 | 内容 |
|---|---|
| `scenarios/example_rumor.json` | 传闻「某品牌充电宝在充电时会自燃，已经有人被烧伤」；3 个事件：`e01_user_post`（R1，普通用户 A-1 发帖，Support，cred .35）、`e02_news`（R1，新闻快讯 `news`，Support，cred .5）、`e03_company`（R2，厂商公关 C-1 辟谣，Deny，cred .85） |
| `scenarios/packs/example_rumor.json` | 5 组：A 普通用户(8)、B 科技媒体(4)、C 厂商公关(4)、D 评测博主(6)、E 行业分析师(4)（人数 = `count × 2`）；出口 `news / company_blog / lab_test`；行为开关 `consumer → stopped`；4 条模板台词；streams：`e02_news` 重复流 + `multi_source` 交替流（`lab_test` ↔ `e02_news`）+ `lab_test` 出口发布；4 个 knob：`news_repeat / news_cred / second_source_rounds / second_source_cred`；完整 `voice`（prompt v2.1-example） |

已跑通的验证：

- `--base example_rumor --set rounds=12 --set news_repeat=6 --set second_source_rounds=6 --set seed=1 --id example_rumor_s1`：validate 0 错误；26 人 / 12 轮 / 41 条消息（28 条模板 + 13 条场景）/ 10 个镜头 / final 0.259 / T50 —（未跨 0.6 门槛）/ 约 21 s；
- `realize_scenario_voice.py --preview 2`：prompt 用示例包的 v2.1-example（`system_sha256 54ce7cdcdf4e9b9b`），28 条 LLM 目标消息（Deny 4 + Comment 24）+ 13 条场景原文；
- 用播放器打开导出的场景：页签、顶部五格群体条、名册、Detail 都显示示例包的组名（A 普通用户 … E 行业分析师），媒体出口显示「新闻快讯」。

### 4.5 常见坑

- 事件 `conditions` 没写 `"none"` → 库 / 沙盒条件都是 `none`，事件永不触发，看起来像「没人理」。
- 包文件名与 `pack_id` 不一致，或包不在 `scenarios/packs/` → 观测台 F5 重跑、`realize_scenario_voice` 找不到包。
- `script_file` 是相对**包文件**的路径（`"../<script>.json"`）。
- `labels` 忘填 → 界面显示智能手表默认名（工程师 / 科技记者 / 公司公关 / 重度用户 / 行业分析师、关闭上传……）。
- `knobs.*.max` 写 `"rounds"` 表示不超过轮数；`nullable: true` + `default: null` 的 float knob = 「用事件 / 流自带的可信度」。
- `sdqc` 只有 `Support / Deny / Query / Comment` 四个值，拼错会在导演 / 台词 lint 里对不上。
- `voice.group_profiles` 要覆盖每组、`sdqc_desc` 要覆盖 4 类，`lint` 词表要换成新故事的说法（示例包把「监听 / 上传」换成了「自燃 / 起火」），否则 `--preview` 报错或 lint 漏拦截。
- `behavior.role` 必须是某个组的 `role`；`triggered` 的行为值要在 `labels.behaviors` 里给中文名。
- 组 id 用 `A`–`E`；`director.outlet_group` 写媒体所在的组。

### 4.6 能力边界（现状）

- **引擎 / runner / 沙盒 CLI / 台词工具已经与剧本无关**：任意组数、任意组 id、任意出口、任意 knob、任意事件 id 都能跑（开发时用 3 组的临时包和 5 组的 `example_rumor` 都验证过）。
- **Unity 观测台（现状）**：五格群体条 / 名册 / 曲线 / 头像固定 5 组 `A`–`E`（组名 / 角色名 / 行为名 / 出口 / 数据流 / 参数标签 / 对比指标名由 `meta` 驱动）。**改剧本包本身用第 4 模式「剧本」（§5）**：它直接改 `scenarios/packs/<id>.json` + `scenarios/<script>.json` 并以 `--base <packId>` 试跑，组人数 / 初值 / 出口 / 模板台词 / 事件 / 该包的 knobs 都能在界面里改，不受旧「编辑」模式那套 5 组 / 4 knob 固定控件的限制（界面形状仍是 5 组 `A`–`E`，可编辑字段见 §5）。**看人物按身份在场景里活动用第 5 模式「场景」**（见根 README「六种模式」、[SCENARIO_CONSOLE.md](SCENARIO_CONSOLE.md) §9）：四场馆映射按发送者 `role`（缺省按组）规则走，组名 / 出口名 / 行为名 / 会议室标牌同样读 `meta`，所以新包导出的场景也能演（住宅电视屏显示该包的行为标签，如示例包「已停用 / 仍在使用」）。**看整件事按八幕演变用第 6 模式「导演」**（见根 README「六种模式」、[SCENARIO_CONSOLE.md](SCENARIO_CONSOLE.md) §10）：八幕桥段从场景数据里挑，人物 / 出口 / 群体 / 行为名读 `meta`，第 3 幕的用户行为选项按该包的两个行为键（`offKey / onKey`）+「转告他人」生成（新包没有双行为时只剩「转告他人」）。旧「编辑」模式（针对单个场景的 `meta.config`）参数面板仍固定为默认包 4 个 knob 与五组人数 / 初值 —— 新包场景在「编辑」模式里点「运行此配置」会因「未知配置项」被 runner 拒绝；回放 / 观测 / 场景 / 导演 / F5 重跑不受影响。
- **新机制要改代码**：repeat / alternate / publish 之外的流类型、新的行为规则逻辑、`takedown` / 置 `behavior` 之外的事件动作，都需要改 `scenario_runner.py` / `society.py`。剧本包只覆盖「设定 + 日程 + 词汇」。

---

## 5. 剧本模式（GUI，已实现 2026-12-30）

观测台顶部第 4 个按钮 **「剧本」**（或 Tab 循环）：在播放器里直接编辑一份剧本包 + 它的故事，并一键试跑。全部运行时 UI（`unity_viewer/Assets/Scripts/LogDrivenPack.cs`，~1,650 行），形态与 §4 的两份 JSON 一一对应。

**三栏**

| 栏 | 内容 |
|---|---|
| 剧本包 · pack（左） | 选包芯片（`scenarios/packs/*.json`，含自建的）、标题、五组画像表（组名 label / 人数 / 初值 / 触达 / 可信 / 发声 / role，仅显示 `institution` 标记；表头右侧「组人数 N · 试跑 2N 人」）、出口表（名称 label / kind / 触达 / 可信）、模板台词 `Support / Deny / Query / Comment` + 私下转发 `forward_text`；底部只读说明（behavior 规则、knobs 默认值、保存时自动同步 `labels.groups / labels.roles`，其余字段原样保留） |
| 事实脚本 · script（中） | 事件卡列表（按文件顺序显示前 5 条，超出提示）+ 选中事件的详情：轮次 / 顺序 / ID、**出口发布** 或 **个体消息**（发送者 `组-编号` / 可见性 public·private / 收件人：留空或 `all` 或逗号分隔的 id 列表）、类型 kind、SDQC 芯片（无 / Support / Deny / Query / Comment）、立场 stance、可信度 cred、正文 text；「+ 事件」「删除此事件」。切出口/个体时自动补默认字段（`outlet_id` / `sender` / `visibility` / `channel` / `kind` / `recipients`） |
| 保存与试跑（右） | 状态（内置只读 / 自建可保存 · 有无未保存改动）、两份文件路径与计数；**另存为 / 保存**：新包 id（`[A-Za-z0-9_-]+`；目标已存在会拒绝）、「另存为新包」= 写 `scenarios/packs/<id>.json` + `scenarios/<id>.json`（同时改 `pack_id / script_file / scenario` 并同步 `labels`）、「保存」= 覆盖当前打开的自建包；每次写盘后自动体检；**试跑**：seed（0–999999）/ rounds（1–60）/ 该包 `knobs` 逐行（int / float，越界与非法值当场拒绝并红横幅）+「试跑此剧本包」 |

**流程（以自带示例包为例）**

1. 进入「剧本」→ 默认打开 `example_rumor`（3 个事件）；内置包（`smartwatch_privacy`、`example_rumor`）**只读**：直接点试跑 / 保存会被红横幅拦下并提示先另存；
2. 改任意值（如 D 组人数 3→8、标题、事件正文、`+ 事件` 后改轮次 / 发送者 / SDQC / stance）→ 徽章出现「未保存改动」；
3. 右栏填新 id →「另存为新包」：写盘 + 自动 `--print-config` 体检 → 绿横幅 `已另存为 <id> · 体检通过 · 36 人 · 30 轮`（人数 = 包内组人数 ×2，见下）；不通过则红横幅给出 runner 的报错原文（如「未知配置项 / knob 越界 / 事件 id 重复」），文件仍会写出供修正；
4. 填 seed / rounds / knobs →「试跑此剧本包」（F5 同效）：后台跑 `python -u scripts/sandbox_runner.py --base <id> --set seed=N --set rounds=R --set <knob>=<val>… --progress-file runs/sandbox/jobs/player_job.json`，横幅显示 `沙盒重跑中：剧本 <id> → seed N · 12 轮 · Rk/R`，完成后 `runs/sandbox/scenario_custom_<id>_s<seed>.json` 自动进页签（第 9+ 个），点「回放 / 观测」即可看；
5. 也可在外部改完 JSON 后点左栏选包芯片 / 重进「剧本」重新载入。

**说明与限制**

- **人数 ×2**：`sandbox_runner` 的默认配置来自 `export_scenarios.scenario_config`（`BASE["scale"] = 2`），包内 `groups[].count` 是「组人数」，实际运行 agent 数 = 2 × 之和（`example_rumor` 13 → 26 人；`smartwatch_privacy` 25 → 50 人）。左栏表头写「组人数 N · 试跑 2N 人」，体检横幅里的人数是运行人数。
- **保存时写回**：未编辑的字段（`voice / ignition / director / event_overrides / streams / behavior / copy.sdqc / groups 的 trust、initial_affect、color、privacy_concern…`）按原 JSON 树保留，只更新被编辑的键 + `labels.groups / labels.roles`（按组名同步）；事件上 `conditions` 固定补 `["none"]`、`channel` 随可见性（public → public，private → private）。
- **删源事件有后果**：删掉数据流 / 点火引用的源事件（如 `e03` 流或 `ignition` 引用的事件）后，试跑会按 runner 的校验报错（红横幅），需在 JSON 里调整 `streams / ignition` 才能跑 —— GUI 不编辑流 / 点火定义。
- **只显示前 5 条事件卡**（文件顺序），更多事件用 JSON 编辑；`voice`（system prompt 一大段）不在 GUI 编辑；新的流类型 / 行为逻辑 / 事件动作仍要写 Python（§4.6）。
- **界面形状**：5 组 `A`–`E` + 5 个角色出口行 + 4 行 knob 是固定的（`example_rumor` 正好 3 出口 4 knob）；组名 / 出口名 / 事件名 / knob 标签都来自包本身，不写死智能手表的字面量。
- 试跑 / 体检需要本机 `python`（≥ 3.11 + `requirements.txt`）并从仓库内启动 exe 以便 `FindRepoRoot()` 找到 `scripts/sandbox_runner.py`（同「重跑」「运行此配置」）。
- 轨迹仍由内核 × 参数 × seed 涌现 —— 剧本模式编辑的是「设定 + 事件日程 + 词汇」，不是结果。

**验证（2026-12-30，`--pack-smoke` 夹具，约 1 分钟，产物自动清理）**

- 打开默认包 `example_rumor`（内置只读）→ 直接试跑被拒（红横幅 `内置包只读：请先在右栏「另存为新包」起一个新 id（如 example_rumor_v2），再试跑`）；
- 编辑：标题、D 组人数 3→8、A 组初值 0.15→0.30、e02 stance 0.75→0.80 / cred 0.50→0.55、`+ 事件` 得 `e04_new` 并改为 R5 · A-2 · public · Support · stance 0.6；
- 另存 `smoke_pack`（1.5 s）→ 绿横幅 `已另存为 smoke_pack · 体检通过 · 36 人 · 30 轮`，状态「自建包 · 可保存 · 与磁盘一致」，两份文件写出、`labels` 同步、未保存改动清零；
- 试跑 seed 0 · 12 轮 · `news_repeat=6` · `second_source_rounds=6` → 15.2 s 完成 `custom_smoke_pack_s0`（final 0.343616 · T50 —）→ 新页签 + 观测台显示 12 轮 / 36 人（A8 / B4 / C4 / D16 / E4）/ 示例包组名；
- knob 填 99 → 红横幅 `参数「e02 重复轮数」需在 1–12 之间（当前 99）`（不启进程）；另存 id 填 `example_rumor` → 红横幅 `已存在同名文件…`（不覆盖内置包）；
- 临时文件（`scenarios/packs/smoke_pack.json`、`scenarios/smoke_pack.json`、`runs/sandbox/scenario_custom_smoke_pack_s0.json`）自动删除；`--capture` 43 帧、`--editor-smoke`（final .771860 · T50 4）回归通过。

---

## 5a. 设计备忘（历史，2026-12-30 上午）

原方案把「剧情设置 GUI」拆成四步：① 后端 `--base <pack_id>` + `--print-config`（已有）→ ② 观测台第 4 模式「剧本」（左：包 · 中：事件表 · 右：保存 / 另存为 / 试跑）→ ③ 按 `meta` 动态渲染任意组数 / knob 个数（**未做**）→ ④ 保存时用 `load_pack` 校验。

首版（§5）实现了 ②，并在另存为 / 保存 / 试跑前调 ① `--print-config` 做体检；③ 未做 —— 「剧本」与「编辑」两种模式的界面形状都固定 5 组 A–E + 4 行 knob（标签 / 出口 / 事件 / 组名跟包走，不写死字面量）。
