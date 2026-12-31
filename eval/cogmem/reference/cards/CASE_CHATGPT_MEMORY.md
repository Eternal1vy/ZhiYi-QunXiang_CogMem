> 对象：ChatGPT Memory（OpenAI，消费级 + 企业版）
> 证据等级：C　来源类型：官方文档
> 核实日期：2026-12-02（Help Center 页面抓取自述更新于抓取前约 14 小时）

# CASE_CHATGPT_MEMORY

> 来源：[Memory in ChatGPT](https://help.openai.com/en/articles/8590148-memory-in-chatgpt)
> 使用限制：本文只描述「设计上怎么做」，不含任何效果数据。本卡不得用于论证「记忆有效」。

---

## 1. 案例卡（13 栏）

| 字段 | 内容 |
|---|---|
| **对象** | ChatGPT Memory（OpenAI，消费级 + 企业版） |
| **类型** | 通用对话助手的产品级记忆系统；闭源商业产品，非研究系统 |
| **证据等级** | **C**（官方产品文档：无方法论、无样本量、无对照、无公开评测） |
| **来源类型** | 官方文档 · [Memory in ChatGPT](https://help.openai.com/en/articles/8590148-memory-in-chatgpt) |
| **记忆单元** | **saved memory**：用户显式要求记住的条目，或系统判定有用而保存的上下文，**独立于聊天历史存储**<br>**chat history 派生记忆**：从历史对话动态取用，不单独存储<br>**improved memory**：持续更新的**摘要**；与 **legacy saved memories**（逐条条目）两代并存，可切换<br>另有 custom instructions、Library / Space 文件、连接应用（Gmail 等）作为来源 |
| **写入** | **自动 + 显式**。显式：说「记住这个」；自动：*"or that ChatGPT saves as useful context when that behavior is available"*。来源随 plan / region / platform / workspace 变化；企业版 Regulated Workspace 默认关闭 improved memory；支持 Project-only memory（限 project 内） |
| **更新与冲突** | **用户侧可纠正**：Make a correction、划词修改、`Don't mention this again`（降权）、`Delete and turn off memory`。**系统侧如何消解新旧矛盾，未公开**；improved memory 会持续更新摘要 |
| **巩固与遗忘** | improved memory = **摘要压缩**；legacy = 逐条条目。删除有**传播延迟**，OpenAI 为安全与调试至多保留已删 saved memory 日志 **30 天**；关闭 `Reference chat history` 后派生记忆计划 30 天内删除。**容量淘汰机制未公开** |
| **检索** | **按需取用**，非全量扫描：*"ChatGPT looks for relevant context when it is likely to improve a response."* 回复下方 **Sources 面板**显示来源；**分享链接不含 Sources** |
| **人格与情感** | **prompt + custom instructions**；无显式人格状态，无「观点随经历缓慢变化 + 变化有记录」。**情绪状态未公开**（文档不涉及，不等于没有） |
| **用户控制** | 查看 ✓（Memory summary / Saved memories / Sources）· 编辑 ✓ · 删除 ✓（需覆盖多来源）· 关闭 ✓（Memory / Reference chat history / Reference saved memories 三个开关）· **导出：未核实**（本文未提记忆导出） |
| **评测与报告效果** | **仅产品说明**：无 benchmark、无数字、无样本量、无基线、无模型版本、无对照 |
| **可借鉴 / 不可比** | **可借鉴**：Sources 面板 = 知忆「为什么想起」；降权与删除分离 = 面板要有两个独立动作；关闭 ≠ 删除；临时对话 = 「不记录模式」；多来源合并 = 未来接入的优先级设计。<br>**不可比**：无数字/样本量/模型版本/对照；摘要式记忆无法回溯单条事实的强度与情绪，与「状态卡」不是同一抽象层级；产品目标是「少重复解释」，不是「情绪与看法随时间演化」；能力随 plan / region 变化 |

---

## 2. 矩阵行（交成员 4 合并进 `CASES_MATRIX.md`）

| 对象 | 类型 | 证据等级 | 来源类型 | 记忆单元 | 写入 | 更新与冲突 | 巩固与遗忘 | 检索 | 人格与情感 | 用户控制 | 评测与报告效果 | 可借鉴 / 不可比 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ChatGPT | 通用对话助手 | C | 官方文档 | saved memory 条目（独立存储）+ chat history 派生 + improved memory 摘要 | 自动 + 显式；来源可扩展至文件与连接应用 | 用户可纠正 / 降权；系统侧冲突消解未公开 | 摘要压缩；删除有传播延迟，日志至多 30 天；容量淘汰未公开 | 按需取用；Sources 面板显示来源 | prompt + custom instructions；情绪状态未公开 | 查看 / 编辑 / 删除 / 关闭；导出未核实 | 仅产品说明；无 benchmark、无数字 | 借鉴 Sources 与降权/删除分离；不可比：无任何效果数据 |

---

## 3. 细节：记忆的多个来源

| 类型 | 存什么 | 存储独立性 |
|---|---|---|
| **saved memory** | 用户显式要求记住的条目，或系统判定有用而保存的上下文 | **独立于聊天历史存储**，删原聊天不会自动删它 |
| **chat history 派生记忆** | 从历史对话里动态取用的相关信息 | 不单独存储；随「什么最值得记」的更新而变化 |
| **custom instructions** | 用户直接给的稳定指令，不是「学」来的 | 独立 |
| **文件 / 连接应用** | Library、Space 里的文件；Gmail 等已连接应用的内容 | 依赖外部来源 |
| **临时对话** | **不产生也不更新记忆** | 无 |

边界：文档明说「**不保留每次对话的每个细节**」，只保留与回答相关的那部分。

> 最值得注意的结构差异：**摘要式记忆 vs 条目式记忆**。知忆走的是后者（状态卡）。

---

## 4. 细节：编辑与删除的入口和边界

**入口**

1. **Settings → Personalization → Memory**：总开关 + `Reference saved memories` / `Reference chat history` / `Memory summary` / `Manage` / `Saved memories`；
2. **Memory summary 面板**：文本框内改、划词改、`Don't mention this again`、`Delete and turn off memory`；
3. **Sources 面板**（回复下方）：open、correct、delete 某条 saved memory、删除被引用的聊天、标记 relevant / not relevant、查看 `Why this memory?`。

**边界（比入口更重要）**

- `Don't mention this again` **只减少未来引用，不删除原始来源**；
- **删聊天 ≠ 删 saved memory**：saved memory 独立存储；
- 真正删除要覆盖**所有来源**：memory summary、saved memories、常规与归档聊天、Library/Space 文件、连接的 app；
- 删除有**传播延迟**；日志至多保留 30 天；
- **Sources 不完备**：文档承认可能不显示影响回答的全部因素；
- **分享链接不含 Sources**。

> 「**降权与删除分离**」这套设计，对知忆的面板交互是直接可抄的。

---

## 5. 细节：隐私、关闭与导出

| 开关 | 效果 | 不做什么 |
|---|---|---|
| **Memory 总开关** | 停止个性化 | 不删除历史聊天；重新打开后可能从留存的聊天里重新生成记忆 |
| **Reference chat history** | 关闭后派生记忆**计划 30 天内删除** | 原始聊天保留 |
| **Reference saved memories** | 关闭会**连带关闭** chat history | saved memories 本身需单独处理 |

- 关闭个性化**不关闭**罕见高风险场景下的安全类上下文使用；
- **临时对话**：可选 `Unpersonalized`，开始后不能改；不创建也不更新记忆；**保存会转成普通对话**，此后可能被用于个性化；
- **训练**：个人账号在 `Improve the model for everyone` 开启时可能用于改进模型；Business / Enterprise / Edu / Healthcare 默认不用；
- **导出**：本文未提记忆导出，**待核实**，不要凭印象写「可以导出」。

---

## 6. 产品差异（与成员 1 的正式卡核对，2026-12-02）

四家的差异不在「存多少」，在「**记给谁、为什么记**」：

| 维度 | ChatGPT | Pi | Replika | Character.AI |
|---|---|---|---|---|
| 记忆目的 | 少重复解释 | 了解你这个人 | 关系与陪伴 | 剧情与设定不崩 |
| 记忆载体 | 历史检索 + 摘要 + 显式条目 | 画像（长期为真的事实） | 显式条目 + 隐式画像双层 | 设定 + Facts + Story Memory |
| 临时事件 | 会进（来自 chat history） | **显式排除** | 未承诺 | 剧情事件可 pin |
| 写入 | 自动 + 显式 | 自动 + 显式（需重复几次） | 自动为主 + 显式补丁 | 2025 纯手动 → 2026 双轨 |
| 巩固与遗忘 | 摘要压缩 | 未公开（写入端过滤） | 模式抽取（deeper system） | 压缩 + 配额 + pin 保护 |
| 人格承载 | prompt + custom instructions | prompt（单一人格） | prompt + 关系等级 | 角色卡 |
| 用户控制 | 查看/纠错/降权/删除/关闭；**多来源** | 查看/编辑/删除，无导出 | 查看/编辑/删除（有代价） | 查看/编辑/删除，无导出 |
| 证据等级 | C | C | C | C |

**只有 ChatGPT 有的三样**：多来源（对话 / 文件 / 应用）；**Sources 面板**（四家里唯一的「为什么想起」入口）；降权与删除分离。

**文档未涉及的三样**（是「没写」，不是「没有」）：情绪状态与衰减曲线；记忆条目的重要性 / 线索；跨会话的人格连续性（人格在 prompt 里）。

**对 CogMem 的判断**：主流产品都把长期记忆收敛在「画像 / 设定」层，**事件记忆 + 弱线索唤起在公开产品中无对标**——既是差异化点，也意味着没有现成基线可引。

> 一句话：ChatGPT = 检索与摘要，Pi = 画像事实库，Replika = 关系状态，Character.AI = 剧情存档。知忆想做第五种——**可衰减、可解释的状态卡**。

---

## 7. 本卡结论

ChatGPT Memory 提供了当前最成熟的**产品级控制面**（查看、纠错、降权、删除、关闭、临时模式），可以整块借鉴；但它**不提供任何可引用的效果证据**，且「摘要 + 检索」的抽象层级与知忆的「状态卡 + 衰减」不同——**只能作交互参照，不能作方法对标**。

---

## 附：关键原文摘录（便于复核）

- *"Memory does not retain every detail from every conversation."*
- *"Saved memories are stored separately from chat history. Deleting the original chat does not automatically delete a separate saved memory."*
- *"Don't mention this again reduces future references to the information. It does not delete the original source."*
- *"If you turn Reference chat history off, information remembered from past chats is scheduled for deletion from OpenAI systems within 30 days."*
- *"Turning off Memory does not delete your past chats."*
- *"Temporary chats do not create or update memories, even with personalization on."*
- *"OpenAI may retain logs of deleted saved memories for up to 30 days for safety and debugging purposes."*
- *"Sources may not show every factor that shaped a response."*
