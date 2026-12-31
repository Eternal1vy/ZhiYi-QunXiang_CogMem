# 数据、素材与台词层（DATA.md）

> 本文件说明仓库里**有哪些数据**、**没有哪些数据**、各自从哪来、什么许可、怎么重新生成。
> 第三方素材的逐项署名见 [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md)；评测口径见 [`eval/README.md`](eval/README.md) 与 [`eval/cogmem/MASTER_RESULTS.md`](eval/cogmem/MASTER_RESULTS.md)。

## 1. 随仓库附带的数据

| 路径 | 内容 | 大小 | 来源 / 许可 |
|---|---|---|---|
| `scenarios/smartwatch_privacy.json`、`scenarios/example_rumor.json` | 剧本的事实脚本（claim / truth / 事件） | ~56 KB | 本项目原创，MIT |
| `scenarios/packs/*.json` | 剧本包（群体画像 / 出口 / 行为规则 / 模板台词 / streams / knobs / labels / voice prompt） | 同上 | 本项目原创，MIT |
| `unity_viewer/Assets/StreamingAssets/scenarios/scenario_*.json` | 8 个内置场景的库快照（`meta / events / messages / shots / rounds`，含 DeepSeek 台词） | ~9.9 MB | 引擎由剧本包 + seed 0 生成；台词为 DeepSeek 演示数据（§4） |
| `runs/social_eval/{coupling_selective,event_sequence_ignition,event_sequence_k10_seed0_demo_eval,external_ignition,media_repetition,multisource_sequence}.json` | 群像真 seeds 实验汇总（修复 seed bug 后） | ~680 KB | 本项目实验输出，MIT |
| `runs/social_eval/llm_voice_text.json` | `seed_b6` 的 409 条 DeepSeek 台词冻结层 | 318 KB | DeepSeek 生成（§4） |
| `runs/sandbox/voice_<scenarioId>.json` | 7 个库场景的 DeepSeek 台词层（2,452 条） | ~2.3 MB | 同上 |
| `runs/sandbox/scenario_custom_seq_k8_s7.json` | 自带的沙盒示例场景（编辑器演示产物，第 9 号页签） | 小 | 引擎输出 |
| `runs/social_eval/pheme_alignment_demo50.json`、`pheme_alignment.json` | PHEME/RumourEval SDQC 对齐结果（50-agent 主口径 + 25-agent legacy） | ~16 KB | 对照 PHEME 公开统计（§3），结果为本项目输出 |
| `eval/cogmem/` | 知忆评测归档：`results/`（逐条件 JSONL 摘要）、`reports/audit/`、`scripts/`、`manifest/`、`reference/` | 3.0 MB | 评测输出 + 审计报告（MIT）；`manifest/` 对应 2026-12-17 原始 zip |
| `docs/screenshots/*.png` | 观测台六模式截图 10 张 | 9.5 MB | 本项目程序截图（含 LPC / Kenney 素材，见 notices） |
| `unity_viewer/Assets/Resources/Demo/*` | 字体、群体头像、场景素材 | — | 见 [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md) §1–§4 |
| `eval/social/README.md`、`eval/legacy/README.md` | 群像外部对齐口径说明 | 小 | 本项目文档 |

## 2. 不随仓库分发的数据（及其去向）

| 数据 | 为什么不在仓库 | 获取 / 重建方式 |
|---|---|---|
| **LongMemEval-s cleaned** `longmemeval_s_cleaned.json`（约 266 MB） | 体积大；原始许可以其官方仓库为准 | 按 `xiaowu0162/LongMemEval` 官方说明获取；本仓库只含由它生成的 60 题评测结果（`eval/cogmem/results/`） |
| **CloneMem** 100k / 500k 数据 | 同上（仓库标注 Apache-2.0） | https://github.com/AvatarMemory/CloneMemBench（本仓库只含 186 题试点结果） |
| **PHEME / RumourEval 2019** 原始推文 | 受 Twitter / 数据集条款约束，不重分发 | 按 SemEval-2019 Task 7 发布渠道获取；仓库只保留参考分布的统计数字（n=4519）与对齐结果 |
| 群像 demo 臂逐轮快照 `demo_{baseline,treatment,measures_debunk,measures_prebunk}_rounds.json`（39–43 MB/臂，takedown 17 MB） | 体积大（~190 MB） | 重跑 `scripts/run_pheme_sdqc_alignment_demo50.py` 前需放回 `unity_viewer/Assets/StreamingAssets/`（原工作区 `runs/social_eval/`） |
| 库场景 seed-0 快照缓存 `runs/social_eval/scenario_*_seed0_rounds.json`（~30 MB/个） | 体积大，可由 `scripts/export_scenarios.py` 重建 | `PYTHONPATH=src python scripts/export_scenarios.py`（`.gitignore` 已忽略） |
| 评测遥测 `eval/cogmem/results/b1b2/telem_{24,smoke,bge}.jsonl`（约 30 MB） | 体积大，早期检索遥测 | 历史记录；对应引用保留在 `EXPERIMENT_LOG.md` / `manifest/RESULTS_INDEX.csv` |
| 内部机制实验面板 `runs/kernel_causal/`、`runs/experiments/` 等 | 未纳入 git | 用 `python -m cogmem exp` 重新生成 |
| `dist/SmartwatchSociety-win64.zip`（~52 MB，537 条） | Windows 发布包，不入 git | 到 GitHub **Releases** 下载（需手动上传）；含观测台 Build、`src/` `plugins/` `tests/` `eval/` `docs/`（不含 `docs/presentation/` 与 Unity 工程源）；或按根 README「快速开始」从源码构建 |
| 答辩 PPT 与演示视频（`知忆与群像_24组NLP期末答辩.pptx`、`SmartwatchStoryboard.mp4`、`SmartwatchLogDriven.mp4`） | 汇报材料，不入库、不随仓库分发 | 保留在原工作区 `docs/` 与 `unity_viewer/Build/` |
| 旧 Storyboard 工程（`StoryboardDemo.cs` 等与构建产物） | 冻结资产、体积大、不入库 | 保留在原工作区，不随仓库分发 |
| 框架版 PPT、中间截图、`scratch/`、`review_incoming/` | 非最终材料 | 不归档 |
| 任何 API key / `.env` | 安全 | 不提交；调用时通过环境变量注入 |

## 3. 外部评测的数据口径

- **LongMemEval-s 60**：从 `longmemeval_s_cleaned.json` 分层抽样，6 类 × 10 题，seed=13；B1 / B2 / M1 共用同一 answer prompt 与同一个 DeepSeek judge（LLM judge v2）；选择题按 gold 判分。详见 [`eval/cogmem/reference/datasets.md`](eval/cogmem/reference/datasets.md)。
- **CloneMem 186**：100k 英文 3 个 persona（32+76+78 题），选择题按 `correct_choice_id` 精确判分（不用 LLM judge）；按 `question_time` 只放入之前 trace。
- **PHEME/RumourEval 2019 参考分布**：train-key subtask A（english，twitter-english only），n = 4519（Support 910 / Deny 344 / Query 358 / Comment 2907）；只用于 SDQC 分布对齐（JS divergence），不是逐条分类评测。详见 [`eval/social/README.md`](eval/social/README.md)。
- **旧口径**：25-agent PHEME 校准（`pheme_alignment.json`，JS .086–.089）与伪 seed 时期实验仅存档于 [`eval/legacy/README.md`](eval/legacy/README.md)，不用于结论。

## 4. 台词层（DeepSeek 演示数据）

- 生成：`scripts/llm_voice.py`（prompt v2.1，`system_sha256 aad6d123dc22468d`，temperature 0.9，max_tokens 80）+ `scripts/realize_scenario_voice.py`（OpenAI 兼容接口，`deepseek-chat`）。
- 范围：8 个库场景共 2,861 条模型台词 + 96 条剧本原文（`seed_b6` 409 条在冻结层 `runs/social_eval/llm_voice_text.json`，2026-12-26；其余 7 个场景 2,452 条在 `runs/sandbox/voice_<id>.json`，2026-12-31 原位应用）。
- 改写约束：只改目标消息的 `text` 与 `text_source = "llm"`；每条保留模板原句 `template_text`；`events / shots / rounds` 与模板版逐字节一致（`verify_applied` 自检）。
- 缓存键 = prompt 摘要 + 模型 + 温度 + lint；离线也可只用 `--preview`（无需 key、不调接口、不写盘）。
- Key 只从环境变量 `COGMEM_LLM_API_KEY` 读取，不落盘；评测脚本另有 `COGMEM_EMBED_BASE` / `COGMEM_EMBED_MODEL` / `COGMEM_EMBED_KEY` 等环境变量，仓库内**没有任何 key**。
- 性质：演示数据，由规则模板 + 当轮状态构造 prompt 生成；**不影响任何模拟数值**，也不代表真实社交平台的用户言论。
