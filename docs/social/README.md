# 群像主线：智能手表隐私传闻 · 多智能体社会模拟沙盒（Smartwatch Society）

> 本页是「知忆与群像」仓库的**群像主线**说明（原仓库首页，2026-12-31 迁入 `docs/social/`）。
> 总入口见 [仓库根 README](../../README.md)（双主线、快速开始、快速跑测试）；知忆主线见 [docs/cogmem/README.md](../cogmem/README.md)；评测结果见 [eval/cogmem/MASTER_RESULTS.md](../../eval/cogmem/MASTER_RESULTS.md) 与 [eval/social/README.md](../../eval/social/README.md)。

> 50 个有自己信念、情绪和行为的虚拟用户 · 5 类群体画像 · 3 家媒体 · 30 轮固定主循环
> 一条「智能手表在监听用户」的传闻如何被**点燃、扩散、改变行为** —— 可回放、可观测到每个人、可改参数重跑，也可以换一个故事从头再来（内核与剧本已解耦）。

![回放：第 1 镜 · 私下转述（DeepSeek 台词）](../screenshots/01_film_llm.png)

**纯 Python 引擎（仅 numpy / pydantic / networkx 三个依赖）+ Unity 观测台（Windows 可执行程序，源码可重建）**。
引擎负责「社会如何演化」；观测台把每一轮、每个人、每条消息摊开给你看 —— 可以像沙盒游戏一样改参数、加媒体发布或撤回干预、重跑一条新时间线并与基准做 A/B 对比，可以直接编辑剧本包并试跑，还可以把 50 个角色按身份放进会议室 / 办公室 / 街道 / 住宅逐轮演出，或用八幕「导演」模式看这件事具体怎么演变。

- **8 个内置场景全部使用真实 DeepSeek 台词**（2026-12-31）：共 2,861 条模型台词 + 96 条剧本原文，0 条失败（见 [真实 LLM 台词](#真实-llm-台词2026-12-31)）
- 换一个故事 → [新建一个剧本包](#新建一个剧本包)（完整参考：[docs/SCENARIO_PACK_GUIDE.md](../SCENARIO_PACK_GUIDE.md)）
- 直接上手 → [快速开始](#快速开始)：下载 Release 的 `SmartwatchSociety-win64.zip`，双击 `启动.bat`

---

## 这是什么

一个**双层多智能体社会模拟器**，默认剧本是「智能手表隐私传闻」（claim：「智能手表在监听用户，健康数据可能泄露个人身份。」）。内核与剧情完全解耦，分三层：

| 层 | 位置 | 是什么 |
|---|---|---|
| 引擎（内核） | `src/cogmem/social/` + `scripts/scenario_runner.py` | 通用推演：个体信念 / 信任 / 情绪更新、群体规范、媒体议程、选择性接触、行为开关。**不含任何剧情字面量** |
| 剧本包 | `scenarios/packs/<pack_id>.json` + `scenarios/<script>.json` | 一个故事的「设定 + 事实脚本」：群体画像、媒体出口、行为规则、模板台词、事件流、可调参数、LLM prompt、界面标签。仓库自带两个包：`smartwatch_privacy`（默认，智能手表）和 `example_rumor`（最小示例，充电宝自燃传闻） |
| 观测台 | `unity_viewer/`（C#） | 回放 / 观测 / 编辑（沙盒）/ 剧本 / 场景 / 导演六种模式 + 后台重跑；界面标签按场景 JSON 的 `meta` 显示（组名、出口、数据流、参数名） |

默认剧本（`smartwatch_privacy` 包）的设定：

| 层 | 内容 |
|---|---|
| 微观（每个 agent） | 一个认知内核：对传闻的信念 `belief`、对公司的信任 `trust`、情绪 `valence / arousal`、不确定感 `uncertainty`、行为 `behavior`（重度用户可以「关闭健康数据上传」）、记忆与检索 |
| 群体（5 类画像） | **A 工程师** ×6（可信 .85 / 触达 .20 / 发言 .40）、**B 科技记者** ×6（.55 / .85 / .90）、**C 公司公关** ×4（.45 / .90 / .80）、**D 重度用户** ×28（.40 / .10 / .30，只有他们会关上传）、**E 行业分析师** ×6（.85 / .40 / .50） |
| 宏观（社会结构） | 3 家媒体（科技日报 `tech_daily` / 公司公告 `company_blog` / 独立实验室 `independent_lab`）、组内与组间信任网络、群体规范、媒体议程、公开表达类型（SDQC：Support / Deny / Query / Comment）、私下转发、**选择性接触**（高信念者会跳过与自己立场相左的低立场消息）、**微观·宏观耦合**（情绪 / 不确定感 / 检索 priming 调制社会层更新） |
| 场景脚本 | `scenarios/smartwatch_privacy.json` 的 13 个脚本化事件 e01–e13（工程师私下透露、科技日报爆料、用户晒关闭上传、分析师呼吁审计、公司澄清、平台下架……），按轮次与条件触发；「事实」固定，「反应」全部由模型算 |
| 判定 | **T50 .6**：全体中 `belief ≥ 0.6` 的占比首次过半的轮次；有 T50 即「扩散级联（cascade）」。另记 T50 .4 / .5、终局均值、峰值、终局关闭上传人数、公开发言总数 |

每轮固定主循环（顺序不变，随机只来自种子）：消息投递 → 场景事件 → 媒体重复 / 多来源报道 → 沙盒干预 → 群体规范 → 行为策略（是否关闭上传）→ 私下转发排队 → 公开表达 → 快照。
台词文本（模板 / LLM）**不影响任何数值**，只决定「这个人此刻会怎么说话」。

---

## 界面一览

观测台是 Unity 2022.3 的 Windows 独立程序（源码可重建），**六种模式**：

| | |
|---|---|
| ![回放](../screenshots/01_film_llm.png) **回放**：导演规则挑 13–20 个镜头，带台词气泡、证据行（`台词 模型 / 剧本原文`）、轮次时间轴 | ![观测台](../screenshots/02_observer.png) **观测**：任选一轮 × 任选一人 —— 50 人名册、Detail、本轮收到的消息与发出的消息 |
| ![编辑](../screenshots/03_editor_compare.png) **编辑（沙盒）**：参数 + 消息时间表（发布 / 撤回干预）+ A/B 结果对比，「运行此配置」真实重跑 | ![编辑器时间表](../screenshots/04_editor_timetable.png) 编辑模式：相对基准的改动预览与 3 条干预（发布 2 / 撤回 1） |
| ![场景回放 · 双源](../screenshots/05_scn_seq_k8.png) **回放 · `seq_k8`**（DeepSeek 台词）：首条私下转述，证据行 `台词 模型` | ![观测 · alt_k8](../screenshots/06_observer_alt_k8.png) **观测 · `alt_k8` R6**：右栏「本轮动态」逐条是模型台词 |
| ![场景模式 · 住宅](../screenshots/07_stage_home.png) **场景**：四个有背景与道具的场馆，住宅电视屏显示「已关闭上传 / 仍开启上传」与行为 chip | ![场景模式 · 会议室](../screenshots/08_stage_meeting.png) **场景 · 会议室**：圆桌 + 公告板（公司公告），按身份落位 |
| ![导演模式 · 第 2 幕](../screenshots/09_director_beat.png) **导演**：八幕固定桥段，金色阶段牌、打字机气泡、出口卡、五群体报告卡、导演台 | ![导演模式 · 第 3 幕](../screenshots/10_director_choice.png) **导演 · 第 3 幕「用户选择」**：关掉 / 继续用 / 转告他人 三选项，数据来自当轮 |

**界面文案去代码化**：所有模式不显示内部 id —— 人物显示为「科技记者1号 / 重度用户21号」；类型 / 可见性 / 渠道 / 立场 / 行为 / 出口 / 事件 / 数据流显示中文名；台词来源标注为 `台词 模型 / 剧本原文 / 模板`；轮数写「第 r / N 轮」。**标签跟着场景走**：页签、顶部五格群体条、名册、行为 chip、出口名、数据流名、参数标签、导演台全部从场景 JSON 的 `meta`（`labels / outlets / streams / knobs / eventIds`）读取，新剧本包导出的场景显示它自己的名字。

### 六种模式

- **回放**：按导演规则从日志挑 13–20 个镜头（首条私下转述、首条媒体报道、首条转发、峰值轮、终局汇总……），带镜头内台词气泡、证据行（`依据 公开报道 · 台词 模型`）、轮次时间轴。
- **观测**：任选一轮 × 任选一人。左栏 50 人群名册（组色、信念条、本轮发言人金边）；中栏 Detail（信念 %、态度、行为 chip、trust / valence / arousal / uncertainty / retrieval / memory、R1–R30 信念柱 + 0.6 参考线、最近公开发言）；右栏「本轮动态」（该 agent 本轮收到的前 5 条投递：谁 → 他、前后信念 Δ、原话；以及他本轮发出的消息）。
- **编辑（沙盒）**：三栏工作台 —— **参数**（seed、轮数、公开发声率 / 同伴压力 / 微宏观耦合 / 选择性接触、种子组 / 人数 / 信念、科技日报重复轮数与可信度、多来源轮数与第二来源可信度、五组人数与初值、改动预览）、**消息时间表**（+ 发布·媒体 / + 发布·个体（公开或私密收件人）/ + 撤回）、**结果对比**（A 基准 / B 对照 双线图、终局 / 峰值 / T50 / 关闭上传 Δ、五组终局表）。「运行此配置」真实调用引擎重跑（约 1–3 分钟，横幅显示进度），完成后自动入页签并填入对比 B。
- **剧本**（第 4 模式）：直接编辑剧本包本体 `scenarios/packs/<id>.json` + 事实脚本 —— 左栏选包 / 改标题 / 五组画像表（组名 · 人数 · 初值 · 触达 · 可信 · 发声）/ 出口表 / 模板台词；中栏事件卡（轮次 / 顺序 / ID、出口发布或个体消息、类型、SDQC、立场、可信度、正文，可增删事件）；右栏「另存为新包 / 保存」（写盘后自动 `--print-config` 体检）+ seed / rounds / 该包 knobs +「试跑」→ 后台 `sandbox_runner.py --base <packId>`。内置包只读。详见 [docs/SCENARIO_PACK_GUIDE.md](../SCENARIO_PACK_GUIDE.md) §5。
- **场景**（第 5 模式）：按身份把人物放进四个有背景 + 道具的场馆逐轮演出 —— 公关 → 公司会议室，工程师 / 分析师 → 办公室，记者 → 街道，重度用户 → 住宅（角色缺省按组）。每轮消息按重要度排，排第一的场馆是焦点（可跟随或手动固定）；会议室公告板 / 办公室白板 / 街道大屏 / 住宅电视屏显示当轮对应内容；行为变为「已关闭上传」的人头顶弹绿 chip；每场馆第一条个人消息由发言人头顶点亮打字机气泡。
- **导演**（第 6 模式）：和监修的 Storyboard 展示 demo 同一套视觉语言。八幕固定桥段全部从当前场景的 `events / messages / rounds` 里挑（不是写死的台词）：`01 引子` 第一条出口消息 → `02 发酵` 传播最广的私下转述 → `03 用户选择`「关掉，还是继续用？」→ `04 应对 · 追问` → `05 应对 · 回应` → `06 应对 · 核查` → `07 扩散` 全体信念首次跨过 0.6 的那一轮 → `08 余波` 终局。第 3 幕三选项（`已关闭上传` / `仍开启上传` / `转告他人`）数字来自数据，`W/S` 切换。
- **重跑（F5） / 刷新（F2）**：把当前场景在 seed+1 上后台重跑（剧本模式下 F5 = 试跑此剧本包），进度横幅推进，完成后自动切到新页签；F2 刷新沙盒页签（重新读取 `runs/sandbox/scenario_*.json`）。

### 内置 8 个场景（键 1–8）

| # | id | 页签 | 配置（seed 0，30 轮，50 人） | 20-seed 结果 |
|---:|---|---|---|---|
| 1 | `seed_b6` | 6名记者·全扩散 | B 组 6 人 @ 0.85（demo treatment），409 条 DeepSeek 台词 + 5 条剧本原文 | 5/5 · .771 · T50 均值 ~10 · 20-seed 20/20 .749 |
| 2 | `seq_k1` | 单次·不扩散 | e03 只在 R1 发布 | 0/5 · .008 |
| 3 | `seq_k8` | 8轮·约半数扩散 | e03 重复 R1–R8 | 9/20 · .499 · T50 8.33 |
| 4 | `seq_k10` | 10轮·近乎全扩散 | e03 重复 R1–R10 | 19/20 · .645 · T50 8.89 |
| 5 | `seq_k20` | 20轮·全部扩散 | e03 重复 R1–R20 | 20/20 · .776 · T50 8.95 |
| 6 | `seq_cred90_k8` | 8轮·高可信全扩散 | e03（cred .90）重复 R1–R8 | 20/20 · .719 · T50 5.25 |
| 7 | `alt_k8` | 双源·复核全扩散 | 奇轮 e03 + 偶轮 independent_lab（.90） | 20/20 · .678 · T50 6.30 |
| 8 | `samecred_k8` | 双源·同可信半数扩散 | 同上，第二来源 cred .55 | 11/20 · .553 · T50 9.27 |

### 按键

```text
1–9 / 点击页签      切换场景（回放从头开始；观测 / 场景回到 R1；导演回第 1 幕；每个场景各自保留编辑草稿）
Tab                 切换 回放 → 观测 → 编辑 → 剧本 → 场景 → 导演（或点顶部按钮；Shift+Tab 反向）
F5 / 重跑           回放 / 观测 / 编辑 / 场景 / 导演：后台重跑当前场景 seed+1；剧本：试跑当前剧本包（约 1–3 分钟，可继续看别的页签）
F2                  刷新沙盒页签（读取 runs/sandbox/scenario_*.json，如刚跑过 LLM 台词脚本 / 剧本试跑）
回放:  空格 暂停 · R 重播 · ←/→ 上一镜 / 下一镜 · 点击时间轴刻度跳到该轮镜头
观测:  ←/→ 翻轮 · 点击刻度 · 空格 自动步进 1.6 s/轮 · W/S 或 ↑/↓ 换人 · 点击名册格 · 点击收到消息行选发送者
编辑:  「运行此配置」用当前草稿重跑；「恢复原配置」清空草稿
剧本:  左栏改组 / 出口 / 模板；中栏「+ 事件」/ 点卡片改事件 /「删除此事件」；右栏「另存为新包」后「保存」「试跑」（内置包只读）
场景:  ←/→ 换轮（停播）· 空格 自动逐轮 3.8 s/轮 · W/S 或 ↑/↓ 换场馆 · 点击场馆卡 / 消息行 / 底部刻度 / 「跟随焦点」芯片 · R 重置
导演:  空格 自动逐幕 6.5 s/幕 · ←/→ 上一幕 / 下一幕 · W/S 或 ↑/↓ 换选项（第 3 幕）· R 回第一幕 · 点击幕芯片 / 选项 / 候选消息行
R                    观测 / 场景 / 导演回到开头（回放：重播）
Esc                  退出
```

播放器细节、场景 JSON 结构、验证夹具（`--capture` / `--editor-smoke` / `--voice-smoke` / `--pack-smoke` / `--stage-smoke` / `--director-smoke`）见 [unity_viewer/README.md](../../unity_viewer/README.md)；实现与验证记录见 [docs/SCENARIO_CONSOLE.md](../SCENARIO_CONSOLE.md)。

---

## 真实 LLM 台词（2026-12-31）

**全部 8 个内置场景的目标消息都是真实模型写的**：`deepseek-chat`，prompt v2.1（`system_sha256 aad6d123dc22468d`），temperature 0.9，max_tokens 80，8 并发，`--retries 2`。其中 `seed_b6` 的 409 条于 2026-12-26 生成（冻结层 `runs/social_eval/llm_voice_text.json`），其余 7 个场景 2,452 条于 2026-12-31 生成并**原位应用**到库场景（层文件 `runs/sandbox/voice_<scenarioId>.json` 随仓库附带）：

| 场景 | 页签 | 消息 | 模型台词 | 剧本原文 | 去重（场景内） | 首稿重写 |
|---|---|---:|---:|---:|---:|---:|
| `seed_b6` | 6名记者·全扩散 | 414 | 409 | 5 | 399 | 14 |
| `seq_k1` | 单次·不扩散 | 171 | 166 | 5 | 162 | 9 |
| `seq_k8` | 8轮·约半数扩散 | 387 | 375 | 12 | 369 | 24 |
| `seq_k10` | 10轮·近乎全扩散 | 399 | 385 | 14 | 372 | 21 |
| `seq_k20` | 20轮·全部扩散 | 399 | 375 | 24 | 366 | 16 |
| `seq_cred90_k8` | 8轮·高可信全扩散 | 410 | 398 | 12 | 395 | 15 |
| `alt_k8` | 双源·复核全扩散 | 389 | 377 | 12 | 368 | 18 |
| `samecred_k8` | 双源·同可信半数扩散 | 388 | 376 | 12 | 361 | 19 |
| **合计** | 8 场景 | **2,957** | **2,861** | **96** | **2,792** | **136** |

- **0 条失败**：7 个新场景 2,452/2,452 通过 lint；122 条首稿被 lint 打回后按错误反馈重写（117 条第二次通过，5 条第三次通过），全部保留错误最少的一稿。
- 单条 15–33 字符（含标点），CJK ≤ 28 字。
- 每条目标消息保留模板原句 `template_text`，只改 `text` 与 `text_source = "llm"`；非目标消息（媒体、事件发布、干预原文）标 `text_source = "scenario"`。**`events / shots / rounds` 与改写前逐字节一致**（脚本 `verify_applied` 自检 + 与 git HEAD 全量比对：7/7 场景 events、rounds 相同，messages 唯一改动键是目标消息的 `text / text_source`）。
- 场景 `meta.textLayer` 记录来源层、prompt 版本、模型、温度、条数；`meta.textNote` =「台词：模型按人物设定与当轮状态撰写（N 条）+ 剧本原文（M 条）」，显示在观测台底栏与证据行（`台词 模型`）。
- **台词不影响任何数值**：机制、轨迹、实验数字与模板版完全一致，只决定「这个人此刻会怎么说话」。

同一句话在不同场景里由模型按当轮状态写出不同说法（模板 → 模型）：

| 位置 | 模板台词 | DeepSeek 台词 |
|---|---|---|
| `seq_k8` R1 · 工程师1号 · 私下转述 | 我们确实上传了传感器数据，但应该是匿名化的；我不能保证绝对没有可识别信息。 | 你留意下，别急着信，链路层面哪来的监听？ |
| `alt_k8` R1 · 工程师1号 · 私下转述 | 同上 | 跟你说个事，手表监听这传闻，我听了心里有点发毛。 |
| `seq_k8` R2 · 科技记者1号 · 公开评论 | 我还在观察。 | 传闻热度不低，我这边在等官方回应和同行的爆料。 |
| `seq_k1` R3 · 工程师2号 · 公开否认 | 我认为这不是真的。 | 协议里写的是匿名化上传，链路走不到监听那一步。 |
| `seq_k8` R6 · 科技记者3号 · 公开支持 | 我也倾向于相信这个说法。 | 我信这风声，公司没给过实锤回应，网友们别大意。 |
| `seq_cred90_k8` R4 · 科技记者1号 · 公开支持 | 同上 | 风声已经起了，这爆料我信，网友们别太放心。 |

### 台词是怎么来的

`scripts/llm_voice.py`（默认包 prompt v2.1；其他剧本包用自己的 `voice` 段，如示例包 `v2.1-example`）：

- SYSTEM：群体口吻第一；SDQC 类型红线（Support 必须站「信」、Deny 必须站「不信」、Query 必须追问、Comment 绝不判真假）；状态与行为一致（没关上传的人不能说「我已经关了」）；不复述原句；≤ 28 汉字；只输出一句台词。
- user prompt：【传闻】【语境事实】【第 r 轮 / 共 30 轮】【你的群体】【你是谁】【你此刻的状态 0–1】【你最近看到的消息（最近 3 条）】【你此刻要做的：公开发帖 / 私下转述 + 类型】。
- 输出过 `lint_line`（多句、结论词误用、问号、照抄模板、超长、角色口吻……），不过则把错误反馈进 `【重写】` 重试，保留错误最少的一稿。
- 台词层（`meta + texts`，按消息 id）即缓存：prompt 摘要 + 模型 + 温度 + lint 全一致才复用；seed / 参数 / 干预 / 状态任一变化自动重生成。

```bash
# 1) 预览 prompt（无需 key、不调接口、不写盘）
PYTHONPATH=src python scripts/realize_scenario_voice.py unity_viewer/Assets/StreamingAssets/scenarios/scenario_seq_k8.json --preview 6

# 2) 真实样例：只生成前 8 条，打印 模板→模型 对照，不写任何文件（先审后批量）
COGMEM_LLM_API_KEY=... python scripts/realize_scenario_voice.py runs/sandbox/scenario_<id>.json --limit 8

# 3) 批量 + 原位应用沙盒场景（之后观测台按 F2）
COGMEM_LLM_API_KEY=... python scripts/realize_scenario_voice.py runs/sandbox/scenario_<id>.json

# 4) 库场景：显式允许原位改写（--apply-library，events / shots / rounds 自检未变）
COGMEM_LLM_API_KEY=... python scripts/realize_scenario_voice.py \
    unity_viewer/Assets/StreamingAssets/scenarios/scenario_seq_k8.json --apply-library

# 5) 或者不改库 JSON，另存为带 LLM 台词的新沙盒场景
COGMEM_LLM_API_KEY=... python scripts/realize_scenario_voice.py \
    unity_viewer/Assets/StreamingAssets/scenarios/scenario_seq_k8.json \
    --out-scenario runs/sandbox/scenario_seq_k8_voice.json
```

Key 只从环境变量 `COGMEM_LLM_API_KEY` 读取，不落盘；未设 key 时只允许 `--preview`；`--layer` 禁止指向冻结层 `runs/social_eval/llm_voice_text.json`。调用真实接口需要 `pip install httpx`。沙盒重跑出的新场景默认是模板台词（`台词 模板`），跑一遍脚本即可换成模型台词。

---

## 快速开始

引擎需要 **Python ≥ 3.11**（`pip install -r requirements.txt`：`numpy / pydantic / networkx` 三个依赖；只有调用真实 LLM 接口时另需 `httpx`）。观测台是 **Unity 2022.3** 的 Windows 独立程序。

### 方式 A：直接运行（Windows，推荐）

1. 到本仓库 **Releases** 下载 `SmartwatchSociety-win64.zip` 并解压（压缩包内含 `启动.bat`，并附带源码与引擎，可在解压目录里直接重跑）；
2. 双击 `启动.bat`（或 `unity_viewer\Build\SmartwatchLogDriven.exe`）；
3. 浏览 8 个内置场景、回放、观测、编辑参数、A/B 对比、剧本包编辑、场景演出、导演八幕 —— 这些不需要 Python；
4. 只有点「重跑」「运行此配置」「另存为新包（体检）」「试跑」时才调用本地 Python 引擎（需要 `python` 在 PATH 中，≥ 3.11，且已 `pip install -r requirements.txt`）。

### 方式 B：从源码构建观测台

用 **Unity 2022.3**（本项目用 2022.3.62f3c1 构建）打开 `unity_viewer/`，菜单 `Tools → Smartwatch Demo → Build Log-Driven Player`，或命令行：

```bash
Unity -batchmode -quit -projectPath unity_viewer -executeMethod LogDrivenBuild.BuildPlayer -logFile unity_viewer/build.log
# 产物：unity_viewer/Build/SmartwatchLogDriven.exe（+ SmartwatchLogDriven_Data/）
```

把生成的 exe 留在 `unity_viewer/Build/` 下时，播放器会从 `Application.dataPath` 上溯找到仓库根（`scripts/sandbox_runner.py`），「重跑 / 运行此配置」直接可用。构建后记得把 `unity_viewer/Assets/StreamingAssets/scenarios/*.json` 复制到 `Build/SmartwatchLogDriven_Data/StreamingAssets/scenarios/`（Unity 的 `StreamingAssets` 在构建时自动打包，重新构建即最新）。

### 方式 C：命令行跑引擎（任何系统）

```bash
pip install -r requirements.txt          # 一次即可：numpy / pydantic / networkx
# Linux / macOS / Git Bash
PYTHONPATH=src python scripts/sandbox_runner.py --base seq_k8 --print-config
PYTHONPATH=src python scripts/sandbox_runner.py --base seq_k8 --set media_repetition=12 \
    --set groups.D.count=20 --set groups.D.initial_belief=0.35
# → 写 runs/sandbox/scenario_custom_seq_k8_s12.json（同观测台场景格式），观测台按 F2 即可看到新页签

# 新剧本包（未注册也可以直接跑，--base 写 pack_id；详见 docs/SCENARIO_PACK_GUIDE.md §4.3）
PYTHONPATH=src python scripts/sandbox_runner.py --base example_rumor --print-config
PYTHONPATH=src python scripts/sandbox_runner.py --base example_rumor \
    --set rounds=12 --set news_repeat=6 --set second_source_rounds=6 --set seed=1 --id example_rumor_s1

# 干预示例：R6 让公司公关 C-1 公开辟谣（cred .95）+ R9 撤回 e03 报道流
PYTHONPATH=src python scripts/sandbox_runner.py --base seq_k8 \
    --intervention '{"action":"publish","round":6,"via":"agent","sender":"C-1","visibility":"public","text":"公司正式声明：没有监听，上传的是匿名化数据。","stance":0.0,"credibility":0.95,"kind":"debunk","sdqc":"Deny"}' \
    --intervention '{"action":"retract","round":9,"target":"e03_media_story"}'
```

```powershell
# Windows PowerShell
$env:PYTHONPATH = "src"
python scripts\sandbox_runner.py --base seq_k8 --print-config
```

单次 30 轮 50 人引擎运行约 2–3 分钟（本机 22 核单线程实测 ~140–190 s）。`scripts/sandbox_runner.py --help` 列出全部参数与干预格式；`--progress-file` 可给外部 UI 轮询进度。

### 复现 20-seed 实验（可选，耗时较长）

```bash
PYTHONPATH=src python scripts/run_event_sequence_ignition.py --arms seq_k8 --seeds 0-19 --workers 8     # → runs/social_eval/event_sequence_ignition.json
PYTHONPATH=src python scripts/run_multisource_sequence.py --arms alt_k8 samecred_k8 --workers 8           # → multisource_sequence.json
PYTHONPATH=src python scripts/run_coupling_selective.py --workers 8                                       # → coupling_selective.json（4 格 × 20 seeds）
PYTHONPATH=src python scripts/run_external_ignition.py                                                    # → external_ignition.json
```

---

## 实验结论（真 seeds 实验，数据在 `runs/social_eval/*.json`）

**① 点火剂量：同一篇报道 e03 连续发 k 轮**（无种子，20 seeds；k1–k4 为 5 seeds）

| 场景 | 20-seed 扩散率 | 终局均值 | T50 .6 | 终局关闭上传 |
|---|---|---|---|---|
| `seq_k1` 只发 1 轮 | 0/5 | .008 | — | 4.8 / 50 |
| `seq_k4` 发 4 轮 | 0/5 | .036 | — | 22.0 / 50 |
| `seq_k6` 发 6 轮 | 0/20 | .326（双峰） | — | 27.9 / 50 |
| `seq_k8` 发 8 轮 | **9/20（45%）** | .499 | 8.33 | 28.0 / 50 |
| `seq_k10` 发 10 轮 | **19/20（95%）** | .645 | 8.89 | 28.0 / 50 |
| `seq_k20` 发 20 轮 | **20/20（100%）** | .776 | 8.95 | 28.0 / 50 |
| `seed_b6` B 组 6 人种子 @.85（demo 对照） | 5/5（20-seed 2×2 同格 20/20） | .771（20-seed .749） | —（9.45） | 28.0 / 50 |

→ 传闻**不是一次就信**：同一故事重复到临界轮数才跨越群体阈值，过线后 T50 稳定在 8–9 轮；不点火时社会几乎无感（k1 终局 .008、只 4.8 人关上传）。

**② 可信度与第二来源**（20 seeds）

| 场景 | 扩散率 | 终局 | T50 | 读法 |
|---|---|---|---|---|
| `seq_k8`（e03 cred .55） | 9/20 | .499 | 8.33 | 单一来源、中等可信 |
| `seq_cred90_k8`（e03 cred .90） | **20/20** | .719 | **5.25** | 同剂量、可信度更高 → 更早更快 |
| `alt_k8`（第二来源 independent_lab .90） | **20/20** | .678 | 6.30 | 交替报道 |
| `samecred_k8`（第二来源 .55） | 11/20 | .553 | 9.27 | 第二来源同可信 ≈ 单来源 |

→ 多来源的优势**等于可信度剂量效应**（.90 的第二来源把 k8 拉到 20/20；换成 .55 就回到 ≈ 单来源），「多了一个来源」本身没有可分辨作用。

**③ 机制 2×2：选择性接触 × 微观·宏观耦合**（B×6 种子，20 seeds / 格）

| | selective 0 | selective 1 |
|---|---|---|
| **coupling 0** | 5/20（25%）· .293 | **20/20** · .775 |
| **coupling 1** | 4/20（20%）· .126 | **20/20** · .749 |

→ **选择性接触是主因**（开 → 40/40 扩散；关 → 9/40 = 22.5%），微宏观耦合是二阶效应（关掉 selective 时 coupling 反而略降）。

**④ 单次外部事件点不着火**（5 seeds）：高可信媒体 / 低可信传言 / 公司 consent 警告 → 全部 0/5（终局 .012–.027）。

> 口径与局限（详见 [docs/MULTIAGENT_SOCIETY_SUMMARY.md](../MULTIAGENT_SOCIETY_SUMMARY.md)、[docs/SEED_BUG_NOTE.md](../SEED_BUG_NOTE.md)）：参数多为合成 / 代理校准，外部效度有限；`runs/social_eval/` 早期部分实验为修复 seed 转发 bug 前的伪 seed，只认修复后（seeds 0–19）的数字；LLM 只接管了离线台词层，未接管主循环。

---

## 新建一个剧本包

引擎只负责「社会如何演化」，不认任何具体故事。换一个故事只需要两份 JSON：**剧本包** `scenarios/packs/<pack_id>.json`（设定：群体画像、出口、行为规则、模板台词、事件流、knobs、点火预设、LLM prompt、界面标签）和**事实脚本** `scenarios/<script>.json`（传闻原文、真相、按轮次发生的事件）。包里不写「谁会信、谁会转发、结局如何」—— 这些由内核 × 包参数 × 种子算出来。仓库附带现成模板 **`example_rumor`**（「充电宝充电时自燃」传闻：5 组、3 事件、4 个 knob、完整 LLM 台词设定）。

六步：

1. **写事实脚本** `scenarios/<name>.json`：`claim_id / claim_text / truth` + 3–5 个事件，每个事件 `conditions` 带 `"none"`。
2. **复制一个包改名**：`example_rumor.json`（最小）或 `smartwatch_privacy.json`（字段最全）→ `scenarios/packs/<pack_id>.json`，改组 / 出口 / 行为 / 模板台词 / streams / knobs / labels / voice。
3. **命令行试跑**（不用注册）：`sandbox_runner.py --base <pack_id> --set … → runs/sandbox/scenario_<id>.json`（实测 `example_rumor` 12 轮约 21 秒）。
4. **放进观测台**：按 F2 出现页签，回放 / 观测 / 重跑都能看，界面显示新包自己的名字；也可以直接在第 4 模式「剧本」里改包并保存（会先 `--print-config` 体检）。
5. **（可选）配 LLM 台词**：`realize_scenario_voice.py runs/sandbox/scenario_<id>.json --preview 2` 然后批量（prompt 按场景 `meta.packId` 取包里的 `voice` 段）。
6. **（可选）进内置 8 页签**：在 `scripts/export_scenarios.py` 的 `SCENARIOS` 加一条并重新导出。

**完整指南**（字段速查、`example_rumor` 的实测、常见坑、能力边界、剧本模式 GUI）：[docs/SCENARIO_PACK_GUIDE.md](../SCENARIO_PACK_GUIDE.md)。

---

## 群像目录结构

> 节选：只列群像主线相关目录；知忆内核源码、插件、评测归档见根 [README.md](../../README.md) 的仓库结构。

```text
smartwatch-society/
├── README.md                     ← 仓库总入口（知忆与群像双主线）
├── docs/social/README.md         ← 你正在看的这一页
├── LICENSE                       MIT（第三方素材见 THIRD_PARTY_NOTICES.md）
├── requirements.txt              Python 依赖：numpy / pydantic / networkx（Python ≥ 3.11）
├── scenarios/                    剧本数据（引擎不内置任何剧情）
│   ├── smartwatch_privacy.json           默认剧本的事实脚本：claim / truth / 13 个事件 e01–e13
│   ├── example_rumor.json                最小示例的事实脚本：claim / truth / 3 个事件（充电宝自燃传闻）
│   └── packs/
│       ├── smartwatch_privacy.json       ★ 默认剧本包：群体 / 出口 / 行为规则 / 模板台词 / 事件流 / 点火 / LLM prompt / 导演 / knobs / UI 标签
│       └── example_rumor.json            ★ 最小示例剧本包（新建剧本的模板，未注册进内置页签）
├── src/cogmem/
│   ├── social/                   ★ 多智能体社会层：pack.py（剧本包加载）、society.py（群体 / 媒体 / 规范 / 主循环）、
│   │                               world.py（个体状态与交互）、types.py、metrics.py ——内核无剧本字面量
│   ├── core/ kernel/ memory/ retrieval/ affect/ agent/ schema/
│   │                             认知内核：信念、记忆存储与遗忘、检索、V-A-U 情绪、个体调度
│   ├── clock.py config.py embeddings.py personas.py types.py
│   └── llm/                      OpenAI 兼容客户端（可选，httpx 懒加载）+ 提示词
├── scripts/
│   ├── scenario_runner.py        通用剧本 runner：run(condition, seed, ..., pack=None, options=None)
│   ├── run_smartwatch_p1.py      默认包薄封装（from scenario_runner import run），实验脚本沿用
│   ├── sandbox_runner.py         ★ 沙盒 runner：可编辑配置 + 发布/撤回干预 → 场景 JSON（观测台「重跑 / 运行此配置 / 试跑」调的就是它；--base 也接受新包）
│   ├── export_scenarios.py       库场景导出器（build_log / build_shots / validate 被沙盒复用）
│   ├── llm_voice.py              台词 prompt 构造 + lint 红线（按包的 voice 段生成）
│   ├── realize_scenario_voice.py 给任意场景生成 LLM 台词文本层并应用（支持沙盒场景与 --apply-library 库场景）
│   ├── run_event_sequence_ignition.py / run_multisource_sequence.py / run_coupling_selective.py /
│   │   run_external_ignition.py / run_media_repetition.py / run_event_sequence_demo_eval.py   实验脚本
├── unity_viewer/                 ★ Unity 观测台工程（2022.3）
│   ├── Assets/Scripts/LogDrivenDemo.cs       回放 / 观测台 / 重跑 / F2 / --capture 等（~2,990 行）
│   ├── Assets/Scripts/LogDrivenEdit.cs       第 3 模式「编辑」：三栏场景编辑器 + A/B 对比（~2,160 行，全部运行时 UI）
│   ├── Assets/Scripts/LogDrivenPack.cs       第 4 模式「剧本」：剧本包 + 事实脚本编辑 / 另存为 / 体检 / 试跑（~1,790 行）
│   ├── Assets/Scripts/LogDrivenStage.cs      第 5 模式「场景」：四场馆分角色演出（~1,450 行）
│   ├── Assets/Scripts/LogDrivenDirector.cs   第 6 模式「导演」：八幕导演剪辑（~1,195 行）
│   ├── Assets/Editor/LogDrivenBuild.cs       一键建场景 + 构建（Menu: Tools/Smartwatch Demo）
│   ├── Assets/StreamingAssets/scenarios/     8 个内置场景 JSON（meta / events / messages / shots / rounds；含 DeepSeek 台词）
│   ├── Assets/Resources/Demo/                Noto Sans SC 字体 + 群体头像（LPC）+ 场景 / 导演模式素材（来源见 THIRD_PARTY_NOTICES.md §4）
│   └── README.md                 播放器说明、场景 JSON 结构、验证模式（--capture / --editor-smoke / --voice-smoke / --pack-smoke / --stage-smoke / --director-smoke）
├── runs/
│   ├── social_eval/              §§ 实验的结果 JSON（20-seed 汇总）+ seed_b6 的 409 条台词层（llm_voice_text.json）
│   └── sandbox/
│       ├── scenario_custom_seq_k8_s7.json    自带的沙盒示例场景（编辑器演示产物，9 号页签）
│       └── voice_<id>.json                   7 个库场景的 DeepSeek 台词层（seq_k1 / seq_k8 / seq_k10 / seq_k20 / seq_cred90_k8 / alt_k8 / samecred_k8）
└── docs/                         群像研究文档（同目录另有 cogmem/ social/ 子目录）
    ├── MULTIAGENT_SOCIETY_SUMMARY.md   ★ 总汇总：构建设计、思路、全部实验数字与口径、局限
    ├── SCENARIO_CONSOLE.md             观测台 + 沙盒四步（runner / 重跑 / 编辑 UI / LLM 台词）+ §7 剧本包解耦 + §8 剧本模式 + §9 场景模式 + §10 导演模式 + §11 真实台词落地
    ├── SCENARIO_PACK_GUIDE.md          ★ 剧本包与剧本模式完整指南（字段、六步、示例包、常见坑、能力边界）
    ├── EVENT_SEQUENCE_IGNITION.md      事件序列点火（k1–k20、20-seed）
    ├── EXTERNAL_IGNITION.md / MICRO_MACRO_COUPLING.md / EXPOSURE_CALIBRATION.md / SEED_BUG_NOTE.md / REFERENCE_EVENT_ALIGNMENT.md
    └── screenshots/                    本页引用的 10 张截图
```

> `docs/` 中的研究文档沿用原工作区的路径写法（如 `runs/social_eval/scenario_*_seed0_rounds.json` 30 MB 级别的快照缓存未随仓库发布），数字以 `runs/social_eval/*.json` 与代码为准。

## 文档索引

| 想知道什么 | 看这里 |
|---|---|
| 整个系统怎么设计、实验数字与口径、局限 | [docs/MULTIAGENT_SOCIETY_SUMMARY.md](../MULTIAGENT_SOCIETY_SUMMARY.md) |
| 怎么新建剧本包 / 剧本模式 GUI | [docs/SCENARIO_PACK_GUIDE.md](../SCENARIO_PACK_GUIDE.md) |
| 观测台六种模式、沙盒、真实台词落地的实现与验证 | [docs/SCENARIO_CONSOLE.md](../SCENARIO_CONSOLE.md) |
| 播放器怎么用、场景 JSON 结构、验证夹具 | [unity_viewer/README.md](../../unity_viewer/README.md) |
| 点火剂量 / 多来源 / 耦合 / 外部点火实验 | [EVENT_SEQUENCE_IGNITION](../EVENT_SEQUENCE_IGNITION.md) · [EXTERNAL_IGNITION](../EXTERNAL_IGNITION.md) · [MICRO_MACRO_COUPLING](../MICRO_MACRO_COUPLING.md) · [EXPOSURE_CALIBRATION](../EXPOSURE_CALIBRATION.md) |
| seed 转发 bug 说明 | [docs/SEED_BUG_NOTE.md](../SEED_BUG_NOTE.md) |

## 许可与署名

- 代码与数据：**MIT**（`LICENSE`）。
- 字体 Noto Sans SC：SIL OFL 1.1；群体头像来自 LPC 素材包（OGA-BY 3.0 / CC-BY-SA 3.0 / GPL 3.0，非 CC0）。
- 场景模式（第 5 模式）与导演模式（第 6 模式）素材：场馆背景 = 本项目 PIL 重绘（会议室 / 住宅）+ Kenney **Tiny City**（街道，CC0）+ LPC **Revised: The Office** 与 Kenney 盆栽（办公室，OGA-BY 3.0）；站立角色 = LPC 角色精灵（同头像）；会议坐姿 = LPC **Be Seated!**（**CC-BY-SA 3.0**，Eliza Wyatt / Redshrike）；圆桌 / 椅子 / 住宅电视屏（`prop_thin_monitor`）为程序绘制（PIL 自绘）。未使用 CraftPix 或任何禁止再分发的素材库。
- 完整许可与逐项署名见 [THIRD_PARTY_NOTICES.md](../../THIRD_PARTY_NOTICES.md)（场景素材在第 4 节）与 `unity_viewer/LPC_CREDITS/`。
