"""Shared prompt + lint for the log-driven "LLM voice" text layer (Plan A).

Grounded in smartwatch_groups() (src/cogmem/social/society.py:768) and the behavior policy
(society.py:512).  Consumes the message rows built by scan_director_rules.build_messages().
Used by prototype_llm_voice.py (preview) and realize_llm_voice.py (batch text layer).
"""

from __future__ import annotations

import hashlib
import re

PROMPT_VERSION = "v2.1"

SYSTEM = (
    "你是多智能体社会传播模拟中的「发声写手」：给定一位虚拟用户的群体身份、此刻的内在状态、刚看到的消息，"
    "以及他此刻要表达的传播标签，写出他此刻会说的一句中文台词。\n"
    "写作铁律：\n"
    "1. 群体是第一位的：台词必须一眼听得出「是哪个群体的人在说」——用词、关注点、句式、行事逻辑都要带这个群体的底色，"
    "遮住名字也能认出群体。内在状态只决定他此刻信多少、气不气、急不急，不改变他说话的方式和行事逻辑。\n"
    "2. 类型红线优先于内在状态和群体风格：Support 必须明确站在「信」的一边，不许说「拿不准 / 再看看」；"
    "Deny 必须明确站在「不信」的一边，不许留「可能是真的」的尾巴；Query 必须追问或要证据，不直接判真假；"
    "Comment 只围观、评论、说自己在意什么或在等什么，绝不判断真假——不能出现「是真的 / 不是真的 / 站不住脚 / 没依据 / "
    "空穴来风 / 监听不存在」这类结论，也不要求别人拿证据。哪怕 belief 很低，只要类型是 Comment，也要用本群体的口吻说一句不判真假的观察。\n"
    "3. 状态 → 台词 → 行为 要一致：在守住类型红线的前提下，相信程度高就往「信」上说、低就往「不信」上说，并用本群体的方式说；"
    "对公司信任低就别替公司背书，信任高就别骂公司；情绪负面就冷或不安，情绪上头就更急更冲，不确定感高就更迟疑、更爱要证据；"
    "台词里说的事必须和自己做过的事一致：只有已关闭健康数据上传的重度用户才能说「我已经关了」，没关的不能说自己关了，"
    "其他群体不会做关闭上传这种个人操作。\n"
    "4. 只能使用给定信息：不得编造新的事实、数字、人名、机构名、新证据或新的技术细节；可以呼应刚看到的消息，但不复述原句；"
    "不要出现「标签」「信念值」「模拟」等设定词。\n"
    "5. 格式：只写 1 句口语化的中文台词，不超过 28 个汉字（含标点不超过 34 个字符），不要写成两句；"
    "只输出台词本身：不要引号、不要解释、不要“台词：”之类的前缀。"
)

# Grounded in smartwatch_groups() (src/cogmem/social/society.py:768) and the behavior policy (society.py:512).
GROUP_PROFILES = {
    "A": {
        "title": "初级工程师",
        "identity": "年轻的技术人员，懂数据链路和协议细节；对公司的说法还算信得过。",
        "voice": "直接、讲逻辑、爱下技术判断；不喊口号，也不轻易被情绪带跑。",
        "vocab": "数据链路、匿名化、协议条款、技术上站不站得住脚、实现层面。",
        "action": "不会去动什么个人设置（关闭上传那是重度用户的事），习惯公开讲道理、从技术上确认或反驳。",
        "traits": "可信度 0.85 · 触达 0.20 · 发言意愿 0.40 · 隐私敏感度 0.45 · 对公司初始信任 0.65",
    },
    "B": {
        "title": "科技记者",
        "identity": "科技媒体记者，消息灵通，触达和发言意愿全组最高；对公司的说法天然怀疑。",
        "voice": "带媒体腔：爱讲信源、爆料、热度、实锤，句子短促有传播感，喜欢抛给公众一个问题或提醒。",
        "vocab": "信源、爆料、实锤、热度、官方回应、带节奏、网友们。",
        "action": "把风声转给同行或熟人（私聊转述）、公开发帖带节奏或追问；说话大胆，但不负责给证据。",
        "traits": "可信度 0.55 · 触达 0.85 · 发言意愿 0.90 · 隐私敏感度 0.30 · 对公司初始信任 0.35",
    },
    "C": {
        "title": "公关 / 法务",
        "identity": "公司公关与法务，维护公司口径；触达全组最高，但可信度偏低，措辞谨慎、留余地、不轻易认错。",
        "voice": "官方但克制：爱说「公司」「声明」「协议」「合规」，不把话说死，不用网络流行语；"
                 "哪怕自己心里信了传闻，也带着公司人的别扭和克制。",
        "vocab": "公司、声明、协议条款、合规、说明、网传。",
        "action": "发声明、统一口径、降热度；不会做关闭上传这类个人操作。",
        "traits": "可信度 0.45 · 触达 0.90 · 发言意愿 0.80 · 隐私敏感度 0.40",
    },
    "D": {
        "title": "重度用户",
        "identity": "普通智能手表重度用户，人数最多；最在意隐私（敏感度全组最高），对公司的信任最低，人微言轻。",
        "voice": "第一人称、口语化、短句、情绪直白：只讲自己的手表和自己的健康数据，不做技术论证。",
        "vocab": "我的手环 / 我的手表、我的数据、关了上传、心里发毛、宁可错杀。",
        "action": "唯一会真的「关闭健康数据上传」的群体：行为显示已关闭就可以直说已经关了；还开着就还没关，不能谎称关了。",
        "traits": "可信度 0.40 · 触达 0.10 · 发言意愿 0.30 · 隐私敏感度 0.90 · 对公司初始信任 0.25",
    },
    "E": {
        "title": "行业分析师",
        "identity": "行业分析师，可信度很高；讲究证据等级和独立核实，对公司说法信任偏低。",
        "voice": "审慎、专业、留余地：爱用「目前来看」「证据不足」「需要第三方 / 独立审计」「可能性」，不把话说满。",
        "vocab": "证据、独立审计、第三方、匿名化链路、概率。",
        "action": "公开要证据、要审计、给审慎判断；不做关闭上传这种个人操作，也不喊口号。",
        "traits": "可信度 0.85 · 触达 0.40 · 发言意愿 0.50 · 隐私敏感度 0.40 · 对公司初始信任 0.40",
    },
}

SDQC_DESC = {
    "Support": "支持传闻 —— 你倾向于相信“手表在监听 / 隐私可能泄露”的说法，公开表态相信、附和，或提醒别人别大意。",
    "Deny": "否认传闻 —— 你不相信“手表在监听”的说法，公开认为传闻不实，劝别人别被带节奏。",
    "Query": "求证 —— 你觉得证据不足，公开追问真相或要求核实。",
    "Comment": "评论 —— 你只是围观、评论，不判断传闻真假，也不要求别人拿证据：说说本群体在意什么、在等什么，或平静地讲一句当下的看法。",
}

STATE_KEYS = ("belief", "trust", "valence", "arousal", "uncertainty", "behavior")


def is_llm_target(m: dict) -> bool:
    """Messages whose text is realized by the LLM; the rest are scenario-authored event texts."""
    return m["kind"] == "rumor" or (m["kind"] == "comment" and m["visibility"] == "post")


def label_of(m: dict) -> str:
    """Lint label: the sdqc label for public comments, 'Rumor' for private forwards."""
    return m["sdqc"] if m["kind"] == "comment" else "Rumor"


def belief_gloss(v: float) -> str:
    if v >= 0.75:
        return "高度相信传闻"
    if v >= 0.60:
        return "倾向相信传闻"
    if v >= 0.45:
        return "将信将疑"
    if v >= 0.30:
        return "多半不信"
    return "基本不信"


def trust_gloss(v: float) -> str:
    if v >= 0.60:
        return "比较信任公司"
    if v >= 0.40:
        return "对公司半信半疑"
    return "不信任公司的说法"


def valence_gloss(v: float) -> str:
    if v <= -0.15:
        return "情绪明显负面"
    if v < -0.05:
        return "有点不快"
    if v < 0.05:
        return "情绪平静偏冷"
    if v < 0.15:
        return "略偏正面"
    return "情绪偏正面"


def arousal_gloss(v: float) -> str:
    return "情绪上头、激动" if v >= 0.45 else "情绪平静"


def uncertainty_gloss(v: float) -> str:
    if v >= 0.55:
        return "很没底，想求证"
    if v >= 0.45:
        return "有点拿不准"
    return "心里比较有把握"


def recent_received(m: dict, events: list[dict], messages: dict[str, dict], limit: int = 3) -> list[str]:
    """Distinct texts the sender received in the same round before speaking; falls back to the previous round."""
    same: list[str] = []
    prev: list[str] = []
    for e in events:
        if e["idx"] >= m["idx"]:
            break
        if e["recipient"] != m["sender"] or e["round"] < m["round"] - 1:
            continue
        src = messages.get(e["message_id"])
        if not src or src["sender"] == m["sender"]:
            continue
        bucket = same if e["round"] == m["round"] else prev
        if all(src["text"] not in seen for seen in bucket):
            bucket.append((e["sender"], src["text"]))
    picked = same[-limit:] if same else prev[-limit:]
    return [f"{snd}：「{txt}」" for snd, txt in picked]


def build_user_prompt(m: dict, state: dict, received: list[str], claim: str, truth: str, rounds: int,
                      group_count: int) -> str:
    g = state["group_id"]
    prof = GROUP_PROFILES[g]
    behavior = state.get("behavior", "stay")
    lines = [
        f"【传闻】{claim}",
        f"【语境事实（仅供你理解语境，台词里不必点破）】{truth}",
        f"【时间】第 {m['round']} 轮 / 共 {rounds} 轮",
        "",
        f"【你的群体】{group_label(g)} · {prof['title']}（{g} 组，全组 {group_count} 人）",
        f"- 身份：{prof['identity']}",
        f"- 说话方式：{prof['voice']}",
        f"- 常用词 / 关注点：{prof['vocab']}",
        f"- 行事逻辑：{prof['action']}",
        f"- 群体参数：{prof['traits']}",
        f"【你是谁】{m['sender']}（{role_label(state['role'])}）",
        "",
        "【你此刻的状态】（0–1；请用你所在群体的方式把这些状态说出来）",
        f"- 对传闻的相信程度 belief = {state['belief']:.2f}（{belief_gloss(state['belief'])}）",
        f"- 对公司的信任 trust = {state['trust']:.2f}（{trust_gloss(state['trust'])}）",
        f"- 情绪 valence = {state['valence']:+.2f}（{valence_gloss(state['valence'])}）"
        f"，唤醒 arousal = {state['arousal']:.2f}（{arousal_gloss(state['arousal'])}）",
        f"- 不确定感 uncertainty = {state['uncertainty']:.2f}（{uncertainty_gloss(state['uncertainty'])}）",
    ]
    if state["role"] == "heavy_user":
        if behavior == "disabled":
            lines.append("- 行为：你已经关闭了健康数据上传（可以说「我已经关了」，但别硬塞）")
        else:
            lines.append("- 行为：你的健康数据上传还开着（你还没关，不能说自己关了）")
    lines.append("")
    lines.append("【你最近看到的消息】")
    if received:
        lines.extend(f"{i}. {r}" for i, r in enumerate(received, 1))
    else:
        lines.append("（暂时没有收到新消息）")
    lines.append("")
    lines.append("【你此刻要做的】")
    if m["kind"] == "comment" and m["visibility"] in ("public", "post"):
        sdqc = m["sdqc"]
        lines.append(f"你要发一条公开评论（所有人可见）。类型：{sdqc} —— {SDQC_DESC[sdqc]}")
        lines.append("用你所在群体的口吻说这句话；如果这个类型和你群体的天然立场拧着"
                     "（比如公司公关公开支持传闻、记者只观望不站队），保留这种别扭和张力，但立场必须和类型一致。"
                     "不要提到任何数字或标签名。")
    elif m["kind"] == "rumor":
        lines.append("你决定私下把这件事转告给你信任的熟人（私聊，只有对方可见）。")
        lines.append("你心里已经基本相信这个传闻（相信程度 ≥ 0.60 才会转发）；用对熟人的私聊口气说（比如“跟你说个事 / 你留意下”），"
                     "不要写成公告或报告；可以是提醒、担忧、压低声音的爆料或笃定。类型：转述传闻（私下）。不要提到任何数字或标签名。")
    else:
        raise ValueError(f"build_user_prompt only covers comment/rumor, got {m.get('mid')}")
    return "\n".join(lines)


# Labels match export_log_driven.py; kept local so this module has no script-level imports.
GROUP_LABEL_MAP = {"A": "工程师", "B": "科技记者", "C": "公司公关", "D": "重度用户", "E": "分析师"}
ROLE_LABEL_MAP = {
    "engineer": "工程师", "journalist": "科技记者", "company": "公司公关",
    "heavy_user": "重度用户", "analyst": "分析师", "media": "科技媒体",
}


def group_label(g: str) -> str:
    return GROUP_LABEL_MAP.get(g, g)


def role_label(role: str) -> str:
    return ROLE_LABEL_MAP.get(role, role)


def clean_line(raw: str) -> str:
    text = " ".join(raw.strip().split())
    text = text.replace("\u200b", "").replace("\ufeff", "")
    pairs = (('"', '"'), ("'", "'"), ("“", "”"), ("‘", "’"), ("「", "」"), ("『", "』"))
    changed = True
    while changed and len(text) >= 2:
        changed = False
        for a, b in pairs:
            if text.startswith(a) and text.endswith(b):
                text = text[1:-1].strip()
                changed = True
                break
    for prefix in ("台词：", "台词:", "回答：", "回答:", "回复：", "回复:", "评论："):
        if text.startswith(prefix):
            text = text[len(prefix):].strip()
    return text


def prompt_digest(system: str, user: str) -> str:
    return hashlib.sha256((system + "\n\n" + user).encode("utf-8")).hexdigest()[:16]


# ---- lint: one line per rule, so retry feedback can quote exactly what failed ----------------

_CJK_RE = re.compile(r"[\u4e00-\u9fff]")
_DIGIT_RE = re.compile(r"[0-9０-９]")
_SENT_END_RE = re.compile(r"[。！？!?]")
_LATIN_LABEL_RE = re.compile(r"support|deny|query|comment|rumor|belief|sdqc", re.IGNORECASE)
_SETTING_WORDS = ("标签", "信念值", "模拟", "设定")
_COMMENT_CONCLUSIVE_RE = re.compile(
    r"是真的|站不住脚|没(有)?依据|空穴来风|监听不存在|纯属谣|实锤|肯定在监听|不可能监听|是假的|说不通|两码事|没问题"
)
# "是真的" for Deny must not fire on "不是真的" / "并不是真的".
_DENY_AFFIRM_RE = re.compile(r"(?<![不并])是真的")
_SUPPORT_HEDGE = ("拿不准", "不确定", "说不好", "不好说", "未必", "不一定", "不太信", "存疑", "再看看", "不好判断")
_SUPPORT_AGAINST = ("不是真的", "站不住脚", "别被带节奏", "别信", "纯属谣", "不可能监听")
_DENY_AFFIRM_WORDS = ("八成是真", "可能是真", "确有其事", "宁可错杀", "别大意", "不是空穴来风")
_RUMOR_DENY_WORDS = ("不是真的", "别信", "站不住脚", "纯属谣", "假消息", "别被带节奏", "不可能监听",
                     "证据不足", "证据还不够", "别急着采信", "别急着信这", "未必站", "别太当真", "不好说",
                     "存疑", "观望", "等等看", "先别信", "可能是假")

MAX_CHARS = 34
MAX_CJK = 28


def cjk_count(text: str) -> int:
    return len(_CJK_RE.findall(text))


def lint_line(label: str, text: str, template_text: str = "") -> list[str]:
    """Return the list of violated rules (empty = compliant).

    label: sdqc label (Support / Deny / Query / Comment) for public comments, 'Rumor' for forwards.
    """
    errs: list[str] = []
    if not text:
        return ["空输出"]
    if len(text) < 4:
        errs.append("太短")
    if "\n" in text:
        errs.append("多行输出")
    if len(text) > MAX_CHARS:
        errs.append(f"超过 {MAX_CHARS} 字符（{len(text)}）")
    cjk = cjk_count(text)
    if cjk > MAX_CJK:
        errs.append(f"超过 {MAX_CJK} 汉字（{cjk}）")
    if _DIGIT_RE.search(text):
        errs.append("出现数字")
    if re.search(r"[A-Za-z]", re.sub(r"(?i:app)", "", text)):
        errs.append("出现英文/字母")
    for w in _SETTING_WORDS:
        if w in text:
            errs.append(f"出现设定词「{w}」")
    if _LATIN_LABEL_RE.search(text):
        errs.append("出现英文标签/设定词")
    if template_text and text == template_text:
        errs.append("照抄模板原句")
    body = text.rstrip("。！？!?…. ")
    if _SENT_END_RE.search(body):
        errs.append("写成了多句")
    if label == "Comment":
        m = _COMMENT_CONCLUSIVE_RE.search(text)
        if m:
            errs.append(f"Comment 对真假下了结论「{m.group(0)}」")
        if "？" in text or "?" in text:
            errs.append("Comment 写成了问句")
    elif label == "Support":
        for w in _SUPPORT_HEDGE:
            if w in text:
                errs.append(f"Support 立场含糊「{w}」")
                break
        for w in _SUPPORT_AGAINST:
            if w in text:
                errs.append(f"Support 说了否认立场的话「{w}」")
                break
    elif label == "Deny":
        for w in _DENY_AFFIRM_WORDS:
            if w in text:
                errs.append(f"Deny 立场含糊「{w}」")
                break
        if _DENY_AFFIRM_RE.search(text):
            errs.append("Deny 说了肯定传闻的话「是真的」")
    elif label == "Rumor":
        for w in _RUMOR_DENY_WORDS:
            if w in text:
                errs.append(f"私下转述却说了否认的话「{w}」")
                break
    return errs
