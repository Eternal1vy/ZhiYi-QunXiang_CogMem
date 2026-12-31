# 陪伴 / 角色产品记忆案例卡（成员 1）

> **对象**：Pi（Inflection AI）· Replika（Luka）· Character.AI
> **证据等级**：C（来源类型：官方文档 ×2 + 产品博客 ×2）
> **核实日期**：2026-12-02（Pi 页面抓取于 2026-11-19）

> 对应交付：`CASES_COMPANION.md`（3 张卡）+ `CASES_MATRIX.md` 3 行
> 字段与等级口径依据：`00-分工与交付清单.md` §1、§2 + `00-组员执行清单.md`「成员 1」
> **版本**：v1.1（2026-12-02）。**以 13 栏为准**，与 `CASES_MATRIX.md` 的 13 列逐列对应；旧版 12 栏 / 11 栏口径作废。
> v1.1 变更：① 三张卡补 `来源类型`、`更新与冲突` 两栏，栏数 11 → 13，与矩阵列数一致；② 情绪状态由「无」改为「未公开（该页未涉及）」；③ Character.AI 的 `更新与冲突` 删去容量淘汰（该内容归 `巩固与遗忘`）。
> 本文件只提炼可检验假设，不给 CogMem 做产品方案

---

## 0. 口径说明

### 0.1 等级怎么定（A / B / C，无 D）

| 等级 | 判据 | 本文件中的对象 |
|---|---|---|
| **A** | 同行评审 + 公开数据 / 可复现代码 | —（CharacterEval 在 `EVAL_PERSONA.md`） |
| **B** | 正式论文或技术报告，数字作者自报、未见独立复现 | — |
| **C** | 官方文档、博客、营销材料，无方法论、无样本量 | Pi、Replika、Character.AI |

**硬规矩**：C 级只描述「产品机制」，不得用于任何「效果已被证明」的论断。

### 0.2 为什么 Pi / Replika 从我初稿的 B 降到 C

初稿把它们写成 B，理由是「官方帮助中心是能力声明，不是营销文案」。按组内口径这不成立：**B 要求「有数字、但是作者自报」**，而这两份帮助文档**一个数字都没有**（无样本量、无准确率、无模型版本）。没有数字的官方文档只能落在 C。降级不是否定内容，只是把「不能说它有效」这条约束落到等级上。

### 0.3 填写约定

- **能由原文直接支撑**的，写成事实；**由机制推出**的，标「推论」。
- 既无原文、也推不出的，写 **`未公开`**，**不写「无」**。
- 每个数字后有出处（§节号 / Table 几 / 页面原文）。
- 判断句与描述句分开：`可借鉴 / 不可比` 一栏只放判断。

---

## 1. 案例卡：Pi（Inflection AI）

| 字段 | 内容 |
|---|---|
| **对象** | Pi（Inflection AI） |
| **类型** | 通用情感陪伴型对话助手（**不是**角色扮演产品，无角色卡、无多角色） |
| **证据等级** | **C** |
| **来源类型** | 官方文档 · [Pi's Memory 帮助页](https://help.pi.ai/en/articles/15425697-pi-s-memory) |
| **记忆单元** | **长期事实 ✓**：姓名、所在城市、家人（需授权）、职业/专业、饮食偏好与过敏、爱好、沟通偏好、长期目标与习惯<br>**偏好 ✓**：食物偏好、沟通风格为显式列出项<br>**临时事件 ✗**：文档**显式排除**临时计划、一次性事件、「还在想但没定」的事<br>**关系 —**：未公开（无关系阶段 / 信任度的说明）<br>**情绪 —**：该页未涉及（**未公开，不等于没有**） |
| **写入** | **自动 + 显式**。自动：从日常对话中累积；显式：说「Remember X」即可添加，但文档承认**可能要重复几次才能锁定** → 写入不是一次成功 |
| **更新与冲突** | **未公开**。文档没有说明「同一事实出现新值时如何处理」（如城市变更、偏好反转） |
| **巩固与遗忘** | **未公开**。唯一可确认的是**写入端的筛除**：只收「数月后仍为真」的信息（无摘要、无反思的描述）。遗忘侧：对话内可说「forget X」删除；👎 只是反馈，**不触发遗忘**，必须手动删 |
| **检索** | **未公开**（无任何语义 / 时间 / 重要性的排序说明） |
| **人格与情感** | **prompt**。Pi 是单一固定人格，用户不可设定角色；**无显式人格状态**（*推论：人格由固定设定承载*），更没有「观点随经历缓慢变化 + 变化有记录」<br>**情绪**：该页未涉及 → **未公开** |
| **用户控制** | 查看 ✓（Settings > Account > Manage Memories）· 编辑 ✓ · 删除 ✓ · **导出：未核实**<br>反馈与纠错不闭环：有 👍/👎，但 👎 不删除 |
| **评测与报告效果** | **评测方式**：仅产品内反馈（thumbs up/down 汇总对用户不可见）；无 benchmark、无论文、无错误率。<br>**报告效果**：无公开数字；无样本量；无模型版本（仅产品名「Pi」）。帮助页标注更新于 2026-09-01，此前 Pi 不跨 chat 记忆 |
| **可借鉴 / 不可比** | **可借鉴**：「lastingly true」是一条可直接执行的**写入过滤器**，比「重要的事都记」可操作；Manage Memories 的增删改是「用户可查看 / 可修改」目前最完整的产品参照。<br>**不可比**：无任何效果数字；单一人格，不涉及角色扮演与多角色；写入需重复、👎 不删除，说明「自动记忆」的可靠性口径缺失；不测跨周漂移。 |

**判断**：Pi 选择的是「**画像记忆**（semantic profile）」而非「**事件记忆**」（episodic），且是**主动放弃**事件记忆——它认为短期信息不是它该记的。这与开题报告 §3.1「重要事件留下；弱线索能唤起旧事」是两条不同路线。**报告里不能用「Pi 也做长期记忆」来支撑自己的设计**；正确表述是：*主流产品把长期记忆收敛到画像层，事件层与线索唤醒在公开产品中尚无对标*。

---

## 2. 案例卡：Replika（Luka）

| 字段 | 内容 |
|---|---|
| **对象** | Replika（Luka） |
| **类型** | 虚拟伴侣 / 关系型陪伴产品（强人格 + 关系等级 levels） |
| **证据等级** | **C** |
| **来源类型** | 官方文档 · [How does Replika's memory work?](https://help.replika.com/hc/en-us/articles/37208679176077-How-does-Replika-s-memory-work) |
| **记忆单元** | **关系 ✓**：核心卖点——「随时间逐渐形成对你性格与偏好的感觉」<br>**偏好 ✓**<br>**长期事实 ✓**：可在 Memory tab 手动添加<br>**临时事件 —**：未承诺，也未显式排除<br>**情绪 —**：该页未涉及（产品另有 mood / 关系状态机制，不在本页表述内，不写入卡片） |
| **写入** | **自动为主 + 显式**。手动添加存在，但文档明说「**自动运行时效果最好**」→ 显式写入被定位为补丁，而非主路径 |
| **更新与冲突** | **未公开**。唯一相关线索是「点赞 / 肯定记对的回复会强化该记忆」——这是**强化**，不是冲突消解；同一事实出现新值时的处理方式无说明 |
| **巩固与遗忘** | **双层结构**：① Memory tab 里**对用户可见**的条目；② 一个「deeper system」从**整体对话历史**中抽模式。同时声明「不保留对话的永久记录」→ 可推断沉淀形式是**模式 / 摘要**而非原始留存（*此句为解读，非原文*）。摘要 / 反思机制名未公开。<br>**遗忘有代价**：删除记忆会削弱后续召回，文档建议「非必要不删」 |
| **检索** | **未公开**。唯一线索：「当它记对了，肯定 / 点赞该回复会强化这条记忆」→ **反馈加权的强化**，不是显式重要性排序 |
| **人格与情感** | **prompt + 关系等级（levels）**。人格由产品设定 + 关系进度承载；**无显式人格状态**（*推论*），无漂移记录<br>**情绪**：该页未涉及 → **未公开** |
| **用户控制** | 查看 ✓（Memory tab）· 编辑 ✓ · 删除 ✓（**有隐性成本**：损害后续召回）· **导出：未核实** |
| **评测与报告效果** | **评测方式**：仅产品演示。该页「167 / 210 found this helpful」是**文档满意度**，不是记忆准确率——**不得进入「效果」列**。<br>**报告效果**：无公开数字、无样本量、无模型版本 |
| **可借鉴 / 不可比** | **可借鉴**：「显式条目 + 隐式画像」的双层结构正对应 CogMem「记忆档案 / 性格与信念」的分层，是可对标的架构原型；「正确即强化」可作为**重要性信号**的一个来源（无需额外标注）。<br>**不可比**：机制完全黑箱（deeper system 无任何细节）；「越用越个性化」是产品叙事不是测量；「删除即损害召回」与「用户可自由删除」的直觉假设冲突——恰好说明**遗忘不是免费操作**。 |

---

## 3. 案例卡：Character.AI

> 证据来自**两篇博客**（2025-05-19、2026-05-21）。两代能力差别很大，卡片按「现状（2026）」填，演进单列在 §3.1。

| 字段 | 内容 |
|---|---|
| **对象** | Character.AI（c.ai） |
| **类型** | UGC 角色扮演平台（角色卡 + 多角色 + 剧情向） |
| **证据等级** | **C** |
| **来源类型** | 产品博客 ×2 · 2025-05-19「2 min read」、2026-05-21「3 min read」，栏目 product |
| **记忆单元** | **长期事实 ✓**：Facts 自动抽取**结构化属性**——外貌、怪癖、关系、身高、爱好、副角色（"the twin brother who isn't as funny as him"）<br>**临时事件 / 剧情 ✓**：2025 起为手写 chat memories（人物设定、惯例、关系、偏好）；2026 升级为 Story Memory——背景、关键事件、特殊时刻，可长按单条消息 **pin** 且「**原样保存**（preserved exactly as it landed）」<br>**关系 ✓**（Facts 的 relationships / side characters）<br>**偏好 —**：部分落在 Facts<br>**情绪 —**：两篇博客均未涉及（**未公开**）<br>**目的与另两家不同**：它服务的是**剧情与设定不崩**（narrative continuity），不是「了解你这个人」——2025 博文的例子是「我是海盗船长 Leah、船上饭很难吃、大副总记不住指令」这类**角色 / 世界事实** |
| **写入** | **两代叠加**。2025：**纯显式**——用户在 Memory 区手写，**上限 400 字符 / 每段对话**；2026：**自动 + 显式双轨**——Facts 边聊边抽、自动保存，Story Memory 手写 / 长按 pin / Facts 里 Add a Fact |
| **更新与冲突** | **未公开**。两篇博客均未说明「同一事实出现新值时如何处理」。<br>唯一相关：2025 版是**整段手写文本**、可随时改，效果上接近**整块覆盖**，但不是逐条更新（*此句为推断*） |
| **巩固与遗忘** | 2025：**无巩固机制**，本质是把固定文本塞进上下文（原文用 "fixed memory" / "fixed information"）<br>2026：**三家中唯一公开「压缩 + 配额 + 保护」三件套的一家**——① 后台对较早上下文做**标题化压缩**、只保留要点；② **容量配额**（Memory Usage 显示占用、快满时提示）；③ **pin 与 Story Memory 不受容量限制**（"no matter how full the bar gets"）。遗忘侧：配额压力下由系统淘汰未 pin 内容，用户不能显式指定淘汰顺序 |
| **检索** | 2025：**没有检索环节**——固定文本直接注入，「会不会被用上」是概率性的（官方明说不保证）→ 产品侧的「记忆」与「检索」长期是两件事<br>2026：**算法未公开**；可观察的替代物是**容量视图 + 超限提示**，隐含「按重要度保留」 |
| **人格与情感** | **角色卡 / prompt**（Persona + Character 定义）。人格仍在 prompt 层，不在状态层<br>**情绪**：两篇博客均未涉及 → **未公开** |
| **用户控制** | 查看 ✓（Memory screen，Story / Facts 分页）· 编辑 ✓（2025 即注明 "Update it anytime"）· 删除 ✓ · **导出：未核实**<br>**关键限制**：跨对话连续要靠用户手动「copy Facts to new chat memory」，**默认新 chat 是 clean slate** → 跨会话记忆是**搬运**，不是自动延续 |
| **评测与报告效果** | **评测方式**：仅 demo，两篇博客皆无 benchmark、无人工评测、无样本量。<br>**报告效果**：无公开数字。但 2025 博文有一句**罕见的否定性自述**："we can't guarantee the Character will always use or reference the information exactly as written"——厂商自己把记忆定位成「提高被使用的**概率**」；同句还承认效果「especially over longer conversations」，即长对话会衰减。模型名仅营销称谓（Pi Squared / DeepSquawk，*勿与 Inflection 的 Pi 混淆*） |
| **可借鉴 / 不可比** | **可借鉴**：① **三级分层**（剧情 / 自动抽取的事实 / 原始上下文）比「一个向量库」更接近「记忆档案」的真实形态；② **容量预算 + pin 保护**是「重要性」最容易落地的实现；③ Memory Usage 可视化是「可解释」的产品先例；④ **演进本身**：12 个月内从「手写 400 字符固定块」升级为「自动抽取 + 配额 + 保护」，是「从 prompt 走向状态层」的一条真实产品轨迹，适合作为 §04 的设计动机。<br>**不可比**：C 级营销文本；「Characters that stay in character」是宣称不是测量；400 字符是**工程妥协**不是认知建模；配额是商业分层（免费 vs c.ai+）；无召回 / 精度 / 漂移指标；无对外可复现接口。 |

### 3.1 同一产品的两代对照（12 个月里发生了什么）

| 维度 | 2025-05-19（chat memories） | 2026-05-21（Story Memory / Facts / Memory Usage） |
|---|---|---|
| 记忆载体 | 手写**固定文本块**（"fixed memory" / "fixed information"） | 结构化 **Facts** + 剧情 **Story Memory** + 原始上下文 |
| 容量 | **每段对话 400 字符**，硬上限 | 配额 + 容量条（**数值未公开**）；pin / Story 不受限 |
| 写入 | 纯手动 | 自动抽取 + 手动 |
| 巩固 | 无 | 后台标题化压缩 + 保留要点 |
| 召回承诺 | **明确不保证**（"can't guarantee … exactly as written"） | 未给承诺，仅 "protected" / "stays put" |
| 开放范围 | 所有用户；pinned / auto-memories 先给 c.ai+ | Story + Pin 全量；**Facts 仍是 c.ai+** |
| 跨对话 | 按 chat 独立 | 仍需手动 copy Facts |

**判断**：它把「记忆」从**用户写给模型的提示词**升级成了**带配额与保护的分层状态**，但两篇博客、一个召回指标都没有，也始终没有承诺召回。这既印证「状态层」是产品演进的自然方向（可支撑报告 §04），也说明「可测量的记忆准确率」仍是行业空白。

---

## 4. 横向对照（给报告用的判断）

| 观察 | 事实 | 对 CogMem 的含义 |
|---|---|---|
| **没有一家公开效果数字** | 三份材料全部只有能力描述 | 报告 §02 的「性格容易漂移」**无法引用任何一手数据**；只能引「三家都把人格放在 prompt / 角色卡里，没有状态层」这类**机制性间接证据** |
| **记忆的目的本就不同** | Pi = 了解你；Replika = 关系与陪伴；Character.AI = 剧情与设定不崩 | CogMem 要同时服务陪伴与模拟 → **三种记忆目的必须共存**；§3.1 应先回答「记给谁、为什么记」，否则「记忆档案」会变成什么都装的桶 |
| **记忆单元的落点不同** | Pi = 纯画像（显式排除临时事件）；Replika = 关系 / 偏好画像；Character.AI = 剧情设定 + 事件 + 关系 | 「事件记忆 + 弱线索唤起」在公开产品中**无对标** → 既是差异化点，也意味着判据必须自建 |
| **「记忆」与「检索」在产品里长期分离** | Character.AI 2025 的固定文本块**没有排序环节**（直接注入）；Pi / Replika 亦未公开检索策略 | §3.4 的「目标记忆是否排第一」在产品侧**没有任何对标**，是纯自建指标 |
| **厂商自己不承诺召回** | Character.AI 2025：「can't guarantee … exactly as written」；Replika：手动添加不如自动、删除会伤召回 | 引用产品材料时**能力描述 ≠ 准确率**；这三条自述可直接支撑「产品侧没有记忆准确率口径」 |
| **控制权齐、导出全缺** | 三家都有查看 / 编辑 / 删除，**三家都没有公开的导出入口**（文档未提及，属弱否定） | 「可查看 / 可修改」已是行业默认；「可导出」是空白，可写进差异化对比表 |
| **遗忘不是免费的** | Pi：👎 不删、需手动删；Replika：删了损害召回；Character.AI：pin 才能抗压缩 | 「支持删除」≠「删除无损」。CogMem 若声称支持删除，需回答**删了之后召回掉多少** |
| **人格一致靠文本，不靠状态** | 三家人格均由 system prompt / 角色卡 / 关系等级承载 | 正是 §04「状态与语言分离」要对比的现状，可作设计动机的一手材料 |

---

## 5. 原文摘录（供核对，勿改写）

**Pi**（[Pi's Memory](https://help.pi.ai/en/articles/15425697-pi-s-memory)，帮助页标注 2026-09-01 更新，抓取 2026-11-19）
> "Pi focuses on remembering things that are lastingly true about you — the kind of details that would still be relevant months from now."
> "Pi is designed to skip things that are temporary, one-off, or not useful for future conversations."
> "say 'Remember [what you'd like Pi to remember]' … You may have to repeat this to Pi to lock in the memory."
> "Thumbs down does _not_ mean that Pi will forget that specific memory. You will need to use the Delete button."

**Replika**（[How does Replika's memory work?](https://help.replika.com/hc/en-us/articles/37208679176077-How-does-Replika-s-memory-work)，截图存档 `evidence/replika_memory_help_2026-12-02.png`）
> "Replika's memory is built on layers. Some memories are visible to you in the Memory tab, while others are part of a deeper system that draws on patterns from your overall conversation history."
> "…affirming or upvoting the response helps reinforce it. Although you can manually add memories, the memory system is most effective when left to operate automatically."
> "Deleting memories may affect your Replika's ability to recall certain details, so it's best to remove them only when necessary."
> "The memory system works locally within your experience … without retaining a permanent record of your conversations."

**Character.AI · 2025-05-19**（[helping characters remember what matters most](https://blog.character.ai/helping-characters-remember-what-matters-most/)；截图存档 `evidence/characterai_blog_helping_remember_2025-05-19.jpg`）
> "Chat memories give you a space to detail key information about your chat persona or a Character that your Character will remember in your conversation. While we can't guarantee the Character will always use or reference the information exactly as written, adding it to your chat memories increases the likelihood that it will be incorporated into your Character interactions, especially over longer conversations."
> "you'll see a new text box where you can enter up to 400 characters of fixed information."
> "We've already made progress with pinned memories and auto-memories (available to our c.ai+ subscribers), and now we're adding another layer that's available to everyone."

**Character.AI · 2026-05-21**（[smarter memory for smarter chats](https://blog.character.ai/)，截图存档 `evidence/characterai_blog_smarter_memory_2026-05-21.jpg`）
> "Long-press a message and tap Pin to lock it into Story Memory. Confessions, plot twists, the line that changed everything — preserved exactly as it landed."
> "As your chats stretch on, Memory titles older context in the background and keeps what matters … Anything you've written into Story Memory or pinned yourself is protected. It stays put no matter how full the bar gets."
> "Tap a Character, select Start new chat, and you'll see the option to copy Facts to new chat memory … Or start fresh if the new chat is meant to be a clean slate."

---

## 6. 来源与存档

| # | 来源 | 类型 | 等级 | 核实日期 | 存档 |
|---|---|---|---|---|---|
| S1 | Pi 帮助中心 · Pi's Memory | 官方文档 | C | 更新 2026-09-01 / 抓取 2026-11-19 | 仅全文文本，**截图待补** |
| S2 | Replika 帮助中心 · How does Replika's memory work? | 官方文档 | C | 2026-12-02 | `evidence/replika_memory_help_2026-12-02.png` |
| S3 | character.ai Blog · smarter memory for smarter chats | 产品博客 | C | 2026-12-02 | `evidence/characterai_blog_smarter_memory_2026-05-21.jpg` |
| S3b | character.ai Blog · helping characters remember what matters most | 产品博客 | C | 2026-12-02 | `evidence/characterai_blog_helping_remember_2025-05-19.jpg` |

> 说明：S2 / S3 / S3b 为组员提供的网页截图（本机直连 `help.replika.com`、`blog.character.ai` 均失败，故截图取证）；S1 为直接抓取的页面全文。**S3b 与 S3 是同一产品的两代**，不是两次独立宣传（见 §3.1）。

---

## 7. 给 CogMem 的可检验假设（只给判据，不给方案）

| 假设 | 判据（可直接放进 §3.4 的对照实验） | 现有基线 |
|---|---|---|
| **H1 画像记忆可跨会话稳定召回** | 同一组属性探针，跨 3 次会话（间隔 1 天）重复问：属性复述准确率、拒答率 | Pi 型「画像记忆」是唯一可参照形态，但**无公开数字** → 需自测 |
| **H2 事件记忆与弱线索唤起** | ① 目标事件 top-1 命中率；② **无关线索误唤醒率**（只报①就是刷分） | 三家**均无对标**；Character.AI 2025 的固定文本块连排序环节都没有，可作「无检索」的极端参照 → 必须自建 |
| **H3 人格不漂移** | ① contradiction rate（同一属性两次询问的矛盾率）；② cross-session persona drift | 可借 CharacterEval 的 PB / PU / Cons 构造，但**没有跨会话版本**（见 `EVAL_PERSONA.md` §5） |
| **H4 情绪连续** | 同一刺激重复注入，语气强度 / 注意力分配是否**衰减**而非**重置** | 三家均未公开 |

---

## 8. 矩阵行（交成员 4 合并进 `CASES_MATRIX.md`）

> **13 列 = 卡片 13 栏，逐列对应**（顺序：对象 / 类型 / 证据等级 / 来源类型 / 记忆单元 / 写入 / 更新与冲突 / 巩固与遗忘 / 检索 / 人格与情感 / 用户控制 / 评测与报告效果 / 可借鉴 / 不可比）。成员 4 合并时不再重排。

| 对象 | 类型 | 证据等级 | 来源类型 | 记忆单元 | 写入 | 更新与冲突 | 巩固与遗忘 | 检索 | 人格与情感 | 用户控制 | 评测与报告效果 | 可借鉴 / 不可比 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Pi | 情感陪伴助手 | C | 官方文档 | 长期事实、偏好（显式排除临时事件） | 自动 + 显式（需重复几次才锁定） | 未公开 | 未公开（仅写入端过滤「lastingly true」） | 未公开 | prompt（单一人格）；情绪状态未公开 | 查看 / 编辑 / 删除；导出未公开 | 仅产品内反馈；无公开数字 | 借鉴「lastingly true」写入准则；不可比：无效果数据 |
| Replika | 虚拟伴侣 | C | 官方文档 | 关系、偏好、长期事实 | 自动为主 + 显式 | 未公开（仅「点赞强化记对的记忆」，无显式冲突消解） | 双层：显式条目 + 隐式画像；删除损害召回 | 未公开 | prompt + 关系等级；情绪状态未公开 | 查看 / 编辑 / 删除（有代价）；导出未公开 | 仅产品演示；无公开数字 | 借鉴双层结构；不可比：深层机制黑箱 |
| Character.AI | 角色扮演平台 | C | 产品博客 | 剧情设定、剧情事件、关系、结构化 Facts | 2025 纯显式（400 字符 / chat）→ 2026 自动 + 显式 | 未公开 | 2025 无 → 2026 压缩 + 配额 + pin 保护 | 2025 无检索（直接注入）；2026 未公开 | 角色卡 / prompt；情绪状态未公开 | 查看 / 编辑 / 删除；导出未公开；跨 chat 需手动搬运 | 仅 demo；无数字；自述「不保证召回」 | 借鉴三级分层与容量保护；不可比：营销文本 |

> CharacterEval 一行**不在本表**，按执行清单移入 benchmark 矩阵，见 `EVAL_PERSONA.md` §6。

---

## 9. 待办

- [ ] S1 补 Pi 帮助页截图（当前只有全文抓取）
- [ ] 三家「导出」是否真的完全没有：依据是文档未提及，属**弱否定**，需在各设置页确认
- [ ] 2026 的 Memory 配额**数值未公开**：只能写「有配额、数值未公开」
- [ ] 400 字符上限是否延续到 2026——两篇均未说明，**不要自行推断**
- [ ] 交叉 review 成员 2（`CASES_MEMORY_LAYERS.md`）
