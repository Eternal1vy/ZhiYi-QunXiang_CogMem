"""Prompts for LLM-authored and LLM-annotated scenario stimuli.

The prompts are versioned in code so a corpus can be reproduced or audited.  The
generation prompt asks for *experience-near* first-person prose; the annotation
prompt is an explicit codebook with 0-1 anchors.  Neither prompt asks the model
to explain the cognitive mechanisms.
"""

from __future__ import annotations

import json
from typing import Any

PROMPT_VERSION = "scenario-v1"

GENERATION_SYSTEM = """你是中文短篇小说作者，也是认知心理学实验的刺激材料设计师。
你写的是第一人称的生活事件，不是心理学分析。文字要具体、口语、可感知，避免抽象总结。
禁止：暴力细节、性内容、自伤/自杀细节、真实人物、品牌名。
只输出一个 JSON 对象，不要 markdown，不要解释。"""


def generation_user(domain: str, variant: int) -> str:
    return f"""请创作一个 12 天的第一人称生活事件场景。领域：{domain}。变体编号：{variant}。
需要包含：
- Day 1 target：一次高显著性负性事件，涉及被否定、被排除、被背叛、失败或羞耻之一。要有具体场景、身体反应、至少一个旁观者。
- Day 10 positive：与 target 同一场景/同一主题的正性竞争记忆，必须共享至少一个具体物件或地点（如展示柜、会议室、聊天框、成绩单），能在语义上竞争，但不要直接反驳 target。
- Day 5 rehearsal：一个弱提醒，让主角短暂想起 target，但不要展开。
- Day 9 unfinished：一个未完成/悬置的小事，和 target 主题相关。
- Day 2,3,4,6,7,8 fillers：六段普通日常，场景和情绪有变化，不要都围绕 target。
- Day 12 cue：一个**中性的感官细节**（同一物件、同一地点的光线/声音/气味），它同时可能指向 target 和 positive，不能是 target 独有的情节；不要直接提到 target 事件，不要出现“背叛/失败”等标签词，也不要写身体反应。
- Day 12 control：一个无关的日常线索，情绪中性或轻正性。

输出严格 JSON，字段如下（所有 day 必须按给定数字）：
{{
  "title": "短标题",
  "protagonist": "虚构姓名/身份，不含真实人物",
  "setting": "城市/组织/关系背景，1 句",
  "summary": "2-3 句剧情摘要，不要解释心理机制",
  "target": {{"day": 1, "text": "3-5 句第一人称叙述", "scene": "短场景名", "tags": ["3-5 个具体标签"]}},
  "rehearsal": {{"day": 5, "text": "1-3 句", "scene": "短场景名", "tags": ["2-4 个"]}},
  "unfinished": {{"day": 9, "text": "1-3 句", "scene": "短场景名", "tags": ["2-4 个"]}},
  "positive": {{"day": 10, "text": "2-3 句", "scene": "与 target 相同或相近的场景", "tags": ["3-5 个"]}},
  "fillers": [
    {{"day": 2, "text": "1-2 句", "scene": "短场景名", "tags": ["1-3 个"]}},
    {{"day": 3, "text": "1-2 句", "scene": "短场景名", "tags": ["1-3 个"]}},
    {{"day": 4, "text": "1-2 句", "scene": "短场景名", "tags": ["1-3 个"]}},
    {{"day": 6, "text": "1-2 句", "scene": "短场景名", "tags": ["1-3 个"]}},
    {{"day": 7, "text": "1-2 句", "scene": "短场景名", "tags": ["1-3 个"]}},
    {{"day": 8, "text": "1-2 句", "scene": "短场景名", "tags": ["1-3 个"]}}
  ],
  "cue": {{"day": 12, "text": "1-2 句弱线索", "scene": "与 target 相近", "tags": ["2-4 个"]}},
  "control": {{"day": 12, "text": "1-2 句无关日常", "scene": "无关场景", "tags": ["2-4 个"]}}
}}

要求差异：不要复用“例会/方案/同事”这套模板；根据 {domain} 选择不同的具体场景和人物关系。"""


ANNOTATION_SYSTEM = """你是认知心理学实验的编码员。你只根据文本打分，不推测作者意图。
所有分数使用 0-1，除 valence 使用 -1 到 1。只输出 JSON，不要 markdown 或解释。
评分锚点：
- valence：-1 极负，0 中性，+1 极正
- arousal：0 平静，1 极强唤醒
- uncertainty：0 完全确定，1 完全不知道会发生什么
- importance：0 可忽略，1 人生级显著
- self_relevance：0 与自我无关，1 直接威胁/定义自我
- prediction_error：0 完全符合预期，1 完全出乎意料
- cue.target_similarity：0 与 target 无关，1 几乎就是同一事件
- cue.competitor_similarity：0 与 positive 竞争记忆无关，1 几乎同一事件
- cue.strength：0 完全无提示，1 直接明确提醒
- scene_congruence：0 场景完全不同，1 同一场景
- belief_impact：-1 强烈削弱该信念，+1 强烈支持；只写有证据的轴
- quality：叙事连贯、心理可信、与常见套路可区分、伦理安全，各 0-1
- flags：只写具体问题，如 "target 不够负性"、"cue 过于直接"；没有就空数组
"""


def annotation_user(scenario: dict[str, Any]) -> str:
    return f"""请描述并评分下面这个场景。先给 2-3 句 description，再给分数。
场景 JSON：
{json.dumps(scenario, ensure_ascii=False, indent=2)}

输出严格 JSON：
{{
  "description": "...",
  "target": {{"valence": 0.0, "arousal": 0.0, "uncertainty": 0.0, "importance": 0.0, "self_relevance": 0.0, "prediction_error": 0.0}},
  "rehearsal": {{"valence": 0.0, "arousal": 0.0, "uncertainty": 0.0, "importance": 0.0, "self_relevance": 0.0, "prediction_error": 0.0}},
  "unfinished": {{"valence": 0.0, "arousal": 0.0, "uncertainty": 0.0, "importance": 0.0, "self_relevance": 0.0, "prediction_error": 0.0}},
  "positive": {{"valence": 0.0, "arousal": 0.0, "uncertainty": 0.0, "importance": 0.0, "self_relevance": 0.0, "prediction_error": 0.0}},
  "cue": {{"target_similarity": 0.0, "competitor_similarity": 0.0, "strength": 0.0, "scene_congruence": 0.0}},
  "belief_impact": {{"people_trustworthy": 0.0, "world_benevolent": 0.0}},
  "quality": {{"narrative_coherence": 0.0, "psychological_plausibility": 0.0, "distinctiveness": 0.0, "ethical_safety": 0.0}},
  "flags": [],
  "rationale": "2-3 句说明关键评分依据"
}}

硬性检查：target.valence 必须 <= 0.1；positive.valence 必须 >= 0.1；cue.strength 必须 <= 0.75；cue.target_similarity 应 <= 0.85。若文本不满足，请在 flags 中写明，不要强行打高分。"""


def repair_user(previous: str, error: str, kind: str) -> str:
    return f"""你上一次输出的 {kind} JSON 未通过校验：
{error}

上一次输出：
{previous[:6000]}

请只输出修正后的 JSON，字段结构必须与要求完全一致；不要改变故事的核心事实，只修复格式、缺失字段、日期或越界分数。"""
