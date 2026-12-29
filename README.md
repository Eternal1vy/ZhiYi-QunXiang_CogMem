# 智能手表隐私传闻 · 多智能体社会模拟沙盒（Smartwatch Society）

> 50 个有自己信念、情绪和行为的虚拟用户 · 5 类群体画像 · 3 家媒体 · 30 轮固定主循环
> 一条「智能手表在监听用户」的传闻如何被**点燃、扩散、改变行为** —— 可回放、可观测到每个人、可改参数重跑。

![回放：seed_b6 的台词镜头](docs/screenshots/01_film_llm.png)

**纯 Python 引擎（仅 numpy / pydantic / networkx 三个依赖）+ Unity 观测台**：引擎负责「社会如何演化」，观测台（Windows 可执行程序 / 源码可重建）把每一轮、每个人、每条消息摊开给你看，并且可以像玩沙盒游戏一样改参数、加媒体发布或撤回干预、重跑一条新的时间线、和基准场景 A/B 对比。

---

## 1. 这是什么

一个**双层多智能体社会模拟器**，固定场景是「智能手表隐私传闻」（claim：「智能手表在监听用户，健康数据可能泄露个人身份。」）。

| 层 | 内容 |
|---|---|
| 微观（每个 agent） | 一个认知内核：对传闻的信念 `belief`、对公司的信任 `trust`、情绪 `valence / arousal`、不确定感 `uncertainty`、行为 `behavior`（重度用户可以「关闭健康数据上传」）、记忆与检索 |
| 群体（5 类画像） | **A 工程师** ×6（可信 .85 / 触达 .20 / 发言 .40）、**B 科技记者** ×6（.55 / .85 / .90）、**C 公司公关** ×4（.45 / .90 / .80）、**D 重度用户** ×28（.40 / .10 / .30，只有他们会关上传）、**E 行业分析师** ×6（.85 / .40 / .50） |
| 宏观（社会结构） | 3 家媒体（科技日报 `tech_daily` / 公司公告 `company_blog` / 独立实验室 `independent_lab`）、组内与组间信任网络、群体规范、媒体议程、公开表达类型（SDQC：Support / Deny / Query / Comment）、私下转发、**选择性接触**（高信念者会跳过与自己立场相左的低立场消息）、**微观·宏观耦合**（情绪 / 不确定感 / 检索 priming 调制社会层更新） |
| 场景脚本 | `scenarios/smartwatch_privacy.json` 的 13 个脚本化事件 e01–e13（工程师私下透露、科技日报爆料、用户晒关闭上传、分析师呼吁审计、公司澄清、平台下架……），按轮次与条件触发；「事实」固定，「反应」全部由模型算 |
| 判定 | **T50 .6**：全体中 `belief ≥ 0.6` 的占比首次过半的轮次；有 T50 即「扩散级联（cascade）」。另记 T50 .4 / .5、终局均值、峰值、终局关闭上传人数、公开发言总数 |

每轮固定主循环（顺序不变，随机只来自种子）：消息投递 → 场景事件 → 媒体重复 / 多来源报道 → 沙盒干预 → 群体规范 → 行为策略（是否关闭上传）→ 私下转发排队 → 公开表达 → 快照。
台词文本（模板 / LLM）**不影响任何数值**，只决定「这个人此刻会怎么说话」。

## 2. 效果一览（真 seeds 实验，数据在 `runs/social_eval/*.json`）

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

> 口径与局限（详见 [docs/MULTIAGENT_SOCIETY_SUMMARY.md](docs/MULTIAGENT_SOCIETY_SUMMARY.md)、[docs/SEED_BUG_NOTE.md](docs/SEED_BUG_NOTE.md)）：参数多为合成 / 代理校准，外部效度有限；`runs/social_eval/` 早期部分实验为修复 seed 转发 bug 前的伪 seed，只认修复后（seeds 0–19）的数字；LLM 只接管了离线台词层，未接管主循环。

## 3. 观测台（Unity 播放器）

![观测台：R30](docs/screenshots/02_observer.png)

- **回放**：按导演规则从日志挑 13–20 个镜头（首条私下转述、首条媒体报道、首条转发、峰值轮、终局汇总……），带镜头内台词气泡、证据行（`消息 · 事件 · 台词 模型/场景/模板`）、轮次时间轴，空格暂停、R 重播、←/→ 切镜。
- **观测**：任选一轮 × 任选一人。左栏 50 人群名册（组色、信念条、本轮发言人金边）；中栏 Detail（信念 %、态度、行为 chip「已关闭上传/仍开启」、trust / valence / arousal / uncertainty / retrieval / memory、R1–R30 信念柱 + 0.6 参考线、最近公开发言）；右栏「本轮动态」（该 agent 本轮收到的前 5 条投递：谁 → 他、前后信念 Δ、原话；以及他本轮发出的前 3 条）。←/→ 翻轮、空格自动步进、W/S 或点击名册换人。
- **编辑**（沙盒）：三栏工作台 —— **参数**（seed、轮数、公开发声率 / 同伴压力 / 微宏观耦合 / 选择性接触、种子组 / 人数 / 信念、e03 重复轮数与可信度、多来源轮数与第二来源可信度、五组人数与初值、相对基准的改动预览）、**消息时间表**（+ 发布·媒体 / + 发布·个体（公开或私密收件人）/ + 撤回（e03 流、独立实验室、多来源、13 个场景事件、自己的发布））、**结果对比**（A 基准 / B 对照 双线群体均值曲线、终局 / 峰值 / T50 / 关闭上传 Δ、五组终局表）。「运行此配置」真实调用引擎重跑（约 1–3 分钟，横幅显示 Rk/轮数 进度），完成后自动加入页签并填入对比 B。
- **重跑（F5）**：把当前场景在 seed+1 上后台重跑，进度横幅推进，完成后自动切到新页签；**F2** 刷新沙盒页签（重新读取 `runs/sandbox/scenario_*.json`）。

内置 8 个场景页签（键 1–8）：

| # | id | 页签 | 配置（seed 0，30 轮，50 人） | 20-seed 结果 |
|---:|---|---|---|---|
| 1 | `seed_b6` | 种子B6 | B 组 6 人 @ 0.85（demo treatment），409 条 DeepSeek 台词 + 5 条场景原文 | 5/5 · .771 · T50 均值 ~10 · 20-seed 20/20 .749 |
| 2 | `seq_k1` | 单次 | e03 只在 R1 发布 | 0/5 · .008 |
| 3 | `seq_k8` | e03×8 | e03 重复 R1–R8 | 9/20 · .499 · T50 8.33 |
| 4 | `seq_k10` | e03×10 | e03 重复 R1–R10 | 19/20 · .645 · T50 8.89 |
| 5 | `seq_k20` | e03×20 | e03 重复 R1–R20 | 20/20 · .776 · T50 8.95 |
| 6 | `seq_cred90_k8` | e03×8·.90 | e03（cred .90）重复 R1–R8 | 20/20 · .719 · T50 5.25 |
| 7 | `alt_k8` | 双源×8·.90 | 奇轮 e03 + 偶轮 independent_lab（.90） | 20/20 · .678 · T50 6.30 |
| 8 | `samecred_k8` | 双源×8·.55 | 同上，第二来源 cred .55 | 11/20 · .553 · T50 9.27 |

`seed_b6` 是唯一带 LLM 台词的场景（`deepseek-chat`，prompt v2.1：群体画像 + 当轮状态 + 最近收到的消息 → 一句台词，lint 红线）；其余场景用模拟器模板台词，证据行会标注 `台词 模板`；场景原文（媒体、e_* 事件、干预）永远标注 `台词 场景`。

![编辑：三栏工作台 + A/B 对比](docs/screenshots/03_editor_compare.png)

更多截图：[五组群体画像与媒体头条的回放镜头](docs/screenshots/05_scn_seq_k8.png)、[观测台 alt_k8 R6](docs/screenshots/06_observer_alt_k8.png)、[编辑器时间表](docs/screenshots/04_editor_timetable.png)。

### 按键

```text
1–9 / 点击页签      切换场景（回放从头开始；观测回到 R1；每个场景各自保留编辑草稿）
Tab                 切换 回放 → 观测 → 编辑（或点顶部按钮）
F5 / 重跑           后台重跑当前场景 seed+1（约 1–3 分钟，可继续看别的页签）
F2                  刷新沙盒页签（读取 runs/sandbox/scenario_*.json，如刚跑过 LLM 台词脚本）
回放:  空格 暂停 · R 重播 · ←/→ 上一镜 / 下一镜 · 点击时间轴刻度跳到该轮镜头
观测:  ←/→ 翻轮 · 点击刻度 · 空格 自动步进 1.6 s/轮 · W/S 或 ↑/↓ 换人 · 点击名册格 · 点击收到消息行选发送者
编辑:  「运行此配置」用当前草稿重跑；「恢复原配置」清空草稿
R                    观测回到 R1（回放：重播）
Esc                  退出
```

## 4. 快速开始

引擎需要 **Python ≥ 3.11**（`pip install -r requirements.txt`：`numpy / pydantic / networkx` 三个依赖；只有调用真实 LLM 接口时另需 `httpx`）。观测台是 **Unity 2022.3** 的 Windows 独立程序。

### 方式 A：直接运行（Windows，推荐）

1. 到本仓库 **Releases** 下载 `SmartwatchSociety-win64.zip` 并解压；
2. 双击 `启动.bat`（或 `unity_viewer\Build\SmartwatchLogDriven.exe`）；
3. 浏览 8 个内置场景、回放、观测、编辑参数、A/B 对比 —— 这些不需要 Python；
4. 只有点「重跑」「运行此配置」时才会调用本地 Python 引擎（需要 `python` 在 PATH 中，≥ 3.11，且已 `pip install -r requirements.txt`）。

> 没下 Release 也能自己构建，见方式 B；也只有一个空壳？先看「方式 C」在命令行直接跑引擎。

### 方式 B：从源码构建观测台

用 **Unity 2022.3**（本项目用 2022.3.62f3c1 构建）打开 `unity_viewer/`，菜单 `Tools → Smartwatch Demo → Build Log-Driven Player`，或命令行：

```bash
Unity -batchmode -quit -projectPath unity_viewer -executeMethod LogDrivenBuild.BuildPlayer -logFile unity_viewer/build.log
# 产物：unity_viewer/Build/SmartwatchLogDriven.exe（+ SmartwatchLogDriven_Data/）
```

把生成的 exe 留在 `unity_viewer/Build/` 下时，播放器会从 `Application.dataPath` 上溯找到仓库根（`scripts/sandbox_runner.py`），「重跑 / 运行此配置」直接可用。

### 方式 C：命令行跑引擎（任何系统）

```bash
pip install -r requirements.txt          # 一次即可：numpy / pydantic / networkx
# Linux / macOS / Git Bash
PYTHONPATH=src python scripts/sandbox_runner.py --base seq_k8 --print-config
PYTHONPATH=src python scripts/sandbox_runner.py --base seq_k8 --set media_repetition=12 \
    --set groups.D.count=20 --set groups.D.initial_belief=0.35
# → 写 runs/sandbox/scenario_custom_seq_k8_s12.json（同观测台场景格式），观测台按 F2 即可看到新页签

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

单次 30 轮 50 人引擎运行约 2–3 分钟（本机 22 核单线程实测 ~140–190 s）。`scripts/sandbox_runner.py --help` 列出全部可编辑参数与干预格式；`--progress-file` 可给外部 UI 轮询进度。

### 方式 D：LLM 台词（可选，需要自己的 DeepSeek key）

`seed_b6` 的 409 条模型台词已经随仓库附带。想给**新场景 / 其他库场景**也生成台词：

```bash
# 1) 预览 prompt（无需 key、不调接口、不写盘）
PYTHONPATH=src python scripts/realize_scenario_voice.py unity_viewer/Assets/StreamingAssets/scenarios/scenario_seq_k8.json --preview 6

# 2) 真实样例：只生成前 8 条，打印 模板→模型 对照，不写任何文件（先审后批量）
COGMEM_LLM_API_KEY=... python scripts/realize_scenario_voice.py runs/sandbox/scenario_<id>.json --limit 8

# 3) 批量 + 原位应用到沙盒场景（之后在观测台按 F2）
COGMEM_LLM_API_KEY=... python scripts/realize_scenario_voice.py runs/sandbox/scenario_<id>.json

# 4) 库场景 → 另存为带 LLM 台词的新沙盒场景（不改库 JSON）
COGMEM_LLM_API_KEY=... python scripts/realize_scenario_voice.py unity_viewer/Assets/StreamingAssets/scenarios/scenario_seq_k8.json \
    --out-scenario runs/sandbox/scenario_seq_k8_voice.json
```

Key 只从环境变量 `COGMEM_LLM_API_KEY` 读取，不会落盘；未设 key 时只允许 `--preview`。`--layer` 默认写到 `runs/sandbox/voice_<scenarioId>.json` 作缓存（prompt 摘要 + 模型 + 温度 + lint 全一致才复用）。调用真实接口需要 `pip install httpx`。

### 复现 20-seed 实验（可选，耗时较长）

```bash
PYTHONPATH=src python scripts/run_event_sequence_ignition.py --arms seq_k8 --seeds 0-19 --workers 8     # → runs/social_eval/event_sequence_ignition.json
PYTHONPATH=src python scripts/run_multisource_sequence.py --arms alt_k8 samecred_k8 --workers 8           # → multisource_sequence.json
PYTHONPATH=src python scripts/run_coupling_selective.py --workers 8                                       # → coupling_selective.json（4 格 × 20 seeds）
PYTHONPATH=src python scripts/run_external_ignition.py                                                    # → external_ignition.json
```

## 5. 仓库结构

```text
smartwatch-society/
├── README.md                     ← 你正在看的这一页
├── LICENSE                       MIT（第三方素材见 THIRD_PARTY_NOTICES.md）
├── requirements.txt              Python 依赖：numpy / pydantic / networkx（Python ≥ 3.11）
├── scenarios/smartwatch_privacy.json     场景脚本：claim / truth / 13 个事件 e01–e13
├── src/cogmem/
│   ├── social/                   ★ 多智能体社会层：society.py（群体画像 / 媒体 / 规范 / 主循环）、
│   │                               world.py（个体状态与交互）、types.py、metrics.py
│   ├── core/ kernel/ memory/ retrieval/ affect/ agent/ schema/
│   │                             认知内核：信念、记忆存储与遗忘、检索、V-A-U 情绪、个体调度
│   ├── clock.py config.py embeddings.py personas.py types.py
│   └── llm/                      OpenAI 兼容客户端（可选，httpx 懒加载）+ 提示词
├── scripts/
│   ├── run_smartwatch_p1.py      单次运行引擎（run(...)：条件 / 种子 / 轮数 / 媒体重复 / 多来源 / 干预 / 进度回调）
│   ├── sandbox_runner.py         ★ 沙盒 runner：可编辑配置 + 发布/撤回干预 → 场景 JSON（观测台「重跑 / 运行此配置」调的就是它）
│   ├── export_scenarios.py       库场景导出器（build_log / build_shots / validate 被沙盒复用）
│   ├── llm_voice.py              台词 prompt v2.1 + lint 红线
│   ├── realize_scenario_voice.py 给任意场景生成 LLM 台词文本层并原位应用（步骤 D）
│   ├── run_event_sequence_ignition.py / run_multisource_sequence.py / run_coupling_selective.py /
│   │   run_external_ignition.py / run_media_repetition.py / run_event_sequence_demo_eval.py   实验脚本（§2 的表）
├── unity_viewer/                 ★ Unity 观测台工程（2022.3）
│   ├── Assets/Scripts/LogDrivenDemo.cs   回放 / 观测台 / 重跑 / F2 / --capture（~2600 行）
│   ├── Assets/Scripts/LogDrivenEdit.cs   三栏场景编辑器 + A/B 对比（~2000 行，全部运行时 UI）
│   ├── Assets/Editor/LogDrivenBuild.cs   一键建场景 + 构建（Menu: Tools/Smartwatch Demo）
│   ├── Assets/StreamingAssets/scenarios/ 8 个内置场景 JSON（meta / events / messages / shots / rounds）
│   ├── Assets/Resources/Demo/            Noto Sans SC 字体 + 群体头像（LPC，见 THIRD_PARTY_NOTICES.md）
│   └── README.md                 播放器说明、场景 JSON 结构、验证模式（--capture / --editor-smoke / ...）
├── runs/
│   ├── social_eval/              §2 的结果 JSON（20-seed 汇总 + seed_b6 的 409 条台词层）
│   └── sandbox/scenario_custom_seq_k8_s7.json   自带的沙盒示例场景（编辑器演示产物，9 号页签）
└── docs/                         研究文档（构想 / 实验 / 控制台 / 台词）
    ├── MULTIAGENT_SOCIETY_SUMMARY.md   ★ 总汇总：构建设计、思路、全部实验数字与口径、局限
    ├── SCENARIO_CONSOLE.md             观测台 + 沙盒编辑器四步（runner / 重跑 / 编辑 UI / LLM 台词）
    ├── EVENT_SEQUENCE_IGNITION.md      事件序列点火（k1–k20、20-seed）
    ├── EXTERNAL_IGNITION.md / MICRO_MACRO_COUPLING.md / EXPOSURE_CALIBRATION.md / SEED_BUG_NOTE.md
    └── screenshots/                    本 README 引用的截图
```

> `docs/` 中的研究文档沿用原工作区的路径写法（如 `runs/social_eval/scenario_*_seed0_rounds.json` 30 MB 级别的快照缓存未随仓库发布），数字以 `runs/social_eval/*.json` 与代码为准。

## 6. LLM 台词是怎么来的

`scripts/llm_voice.py`（prompt v2.1）：SYSTEM 规定群体口吻第一、SDQC 类型红线（Support 必须站「信」、Deny 必须站「不信」、Query 必须追问、Comment 绝不判真假）、状态与行为一致（没关上传的人不能说「我已经关了」）、不复述原句、≤ 28 汉字、只输出一句台词；user prompt 给【传闻】【语境事实】【第 r 轮 / 共 30 轮】【你的群体】【你是谁】【你此刻的状态 0–1】【你最近看到的消息（最近 3 条）】【你此刻要做的：公开发帖 / 私下转述 + 类型】。模型输出经 `lint_line` 检查（多句、结论词误用、问号、照抄模板、超长……），不过则把错误反馈进 `【重写】` 重试，保留错误最少的一稿。台词层按消息 id 存储（`text / source / label / template_text / prompt_sha256 / model / temperature / lint / state / received`），场景里目标消息记 `text_source = "llm"`，观测台据此显示 `台词 模型`。

## 7. 许可

- 代码与数据：**MIT**（`LICENSE`）。
- 字体 Noto Sans SC：SIL OFL 1.1；群体头像来自 LPC 素材包（OGA-BY 3.0 / CC-BY-SA 3.0 / GPL 3.0，非 CC0）——完整许可见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) 与 `unity_viewer/LPC_CREDITS/`。
