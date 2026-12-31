"""Shared prompt + lint for the log-driven "LLM voice" text layer.

Every story-specific string lives in the scenario pack (scenarios/packs/<id>.json: ``voice`` and
``labels``): system prompt, group profiles, SDQC descriptions, trust/behaviour lines, task hints,
length limits, lint vocabularies and label names.  Functions take an optional ``pack`` argument
(default: the default pack) so callers on a non-default scenario pass ``pack_for_scenario(data)``.
"""

from __future__ import annotations

import hashlib
import re
from functools import lru_cache

from cogmem.social.pack import Pack, load_pack

STATE_KEYS = ("belief", "trust", "valence", "arousal", "uncertainty", "behavior")

_DEFAULT_PACK: Pack | None = None


def _pack(pack: Pack | str | None = None) -> Pack:
    global _DEFAULT_PACK
    if isinstance(pack, Pack):
        return pack
    if pack is None or pack == "":
        if _DEFAULT_PACK is None:
            _DEFAULT_PACK = load_pack(None)
        return _DEFAULT_PACK
    return load_pack(pack)


def system_prompt(pack: Pack | str | None = None) -> str:
    return _pack(pack).voice.system


def prompt_version(pack: Pack | str | None = None) -> str:
    return _pack(pack).voice.prompt_version


def is_llm_target(m: dict) -> bool:
    """Messages whose text is realized by the LLM; the rest are scenario-authored event texts."""
    return m["kind"] == "rumor" or (m["kind"] == "comment" and m["visibility"] == "post")


def label_of(m: dict) -> str:
    """Lint label: the sdqc label for public comments, 'Rumor' for private forwards."""
    return m["sdqc"] if m["kind"] == "comment" else "Rumor"


def group_label(g: str, pack: Pack | str | None = None) -> str:
    return _pack(pack).labels.get("groups", {}).get(g, g)


def role_label(role: str, pack: Pack | str | None = None) -> str:
    return _pack(pack).labels.get("roles", {}).get(role, role)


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


def trust_gloss(v: float, pack: Pack | str | None = None) -> str:
    high, mid, low = _pack(pack).voice.trust_gloss
    if v >= 0.60:
        return high or "比较信任"
    if v >= 0.40:
        return mid or "半信半疑"
    return low or "不太信任"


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
                      group_count: int, pack: Pack | str | None = None) -> str:
    pk = _pack(pack)
    v = pk.voice
    g = state["group_id"]
    prof = v.group_profiles[g]
    behavior = state.get("behavior", "stay")
    triggered = pk.behavior.triggered if pk.behavior is not None else "disabled"
    lines = [
        f"【传闻】{claim}",
        f"【语境事实（仅供你理解语境，台词里不必点破）】{truth}",
        f"【时间】第 {m['round']} 轮 / 共 {rounds} 轮",
        "",
        f"【你的群体】{group_label(g, pk)} · {prof['title']}（{g} 组，全组 {group_count} 人）",
        f"- 身份：{prof['identity']}",
        f"- 说话方式：{prof['voice']}",
        f"- 常用词 / 关注点：{prof['vocab']}",
        f"- 行事逻辑：{prof['action']}",
        f"- 群体参数：{prof['traits']}",
        f"【你是谁】{m['sender']}（{role_label(state['role'], pk)}）",
        "",
        "【你此刻的状态】（0–1；请用你所在群体的方式把这些状态说出来）",
        f"- 对传闻的相信程度 belief = {state['belief']:.2f}（{belief_gloss(state['belief'])}）",
        f"- 对{v.trust_subject}的信任 trust = {state['trust']:.2f}（{trust_gloss(state['trust'], pk)}）",
        f"- 情绪 valence = {state['valence']:+.2f}（{valence_gloss(state['valence'])}）"
        f"，唤醒 arousal = {state['arousal']:.2f}（{arousal_gloss(state['arousal'])}）",
        f"- 不确定感 uncertainty = {state['uncertainty']:.2f}（{uncertainty_gloss(state['uncertainty'])}）",
    ]
    bl = v.behavior_lines.get(state["role"])
    if bl:
        key = "triggered" if behavior == triggered else "open"
        if key in bl:
            lines.append("- 行为：" + bl[key])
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
        lines.append(f"你要发一条公开评论（所有人可见）。类型：{sdqc} —— {v.sdqc_desc[sdqc]}")
        lines.append(v.comment_hint)
    elif m["kind"] == "rumor":
        lines.append("你决定私下把这件事转告给你信任的熟人（私聊，只有对方可见）。")
        lines.append(v.rumor_hint)
    else:
        raise ValueError(f"build_user_prompt only covers comment/rumor, got {m.get('mid')}")
    return "\n".join(lines)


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
# "是真的" for Deny must not fire on "不是真的" / "并不是真的".
_DENY_AFFIRM_RE = re.compile(r"(?<![不并])是真的")
_SUPPORT_HEDGE = ("拿不准", "不确定", "说不好", "不好说", "未必", "不一定", "不太信", "存疑", "再看看", "不好判断")
# Story-specific vocabularies come from pack.voice.lint; these neutral lists are the fallback.
_DEFAULT_LINT = {
    "comment_conclusive": r"是真的|站不住脚|没(有)?依据|空穴来风|纯属谣|是假的|说不通|两码事|没问题",
    "support_against": ["不是真的", "站不住脚", "别被带节奏", "别信", "纯属谣"],
    "deny_affirm_words": ["八成是真", "可能是真", "确有其事", "不是空穴来风"],
    "rumor_deny_words": ["不是真的", "别信", "站不住脚", "纯属谣", "假消息", "别被带节奏", "证据不足",
                         "证据还不够", "别急着采信", "别急着信这", "未必站", "别太当真", "不好说",
                         "存疑", "观望", "等等看", "先别信", "可能是假"],
}
DEFAULT_MAX_CHARS = 34
DEFAULT_MAX_CJK = 28


@lru_cache(maxsize=32)
def _compiled(pattern: str) -> re.Pattern:
    return re.compile(pattern)


def cjk_count(text: str) -> int:
    return len(_CJK_RE.findall(text))


def lint_rules(pack: Pack | str | None = None) -> dict:
    v = _pack(pack).voice
    return {**_DEFAULT_LINT, **(v.lint or {})}


def lint_line(label: str, text: str, template_text: str = "", pack: Pack | str | None = None) -> list[str]:
    """Return the list of violated rules (empty = compliant).

    label: sdqc label (Support / Deny / Query / Comment) for public comments, 'Rumor' for forwards.
    """
    v = _pack(pack).voice
    max_chars = v.max_chars or DEFAULT_MAX_CHARS
    max_cjk = v.max_cjk or DEFAULT_MAX_CJK
    rules = lint_rules(pack)
    errs: list[str] = []
    if not text:
        return ["空输出"]
    if len(text) < 4:
        errs.append("太短")
    if "\n" in text:
        errs.append("多行输出")
    if len(text) > max_chars:
        errs.append(f"超过 {max_chars} 字符（{len(text)}）")
    cjk = cjk_count(text)
    if cjk > max_cjk:
        errs.append(f"超过 {max_cjk} 汉字（{cjk}）")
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
        m = _compiled(rules["comment_conclusive"]).search(text)
        if m:
            errs.append(f"Comment 对真假下了结论「{m.group(0)}」")
        if "？" in text or "?" in text:
            errs.append("Comment 写成了问句")
    elif label == "Support":
        for w in _SUPPORT_HEDGE:
            if w in text:
                errs.append(f"Support 立场含糊「{w}」")
                break
        for w in rules["support_against"]:
            if w in text:
                errs.append(f"Support 说了否认立场的话「{w}」")
                break
    elif label == "Deny":
        for w in rules["deny_affirm_words"]:
            if w in text:
                errs.append(f"Deny 立场含糊「{w}」")
                break
        if _DENY_AFFIRM_RE.search(text):
            errs.append("Deny 说了肯定传闻的话「是真的」")
    elif label == "Rumor":
        for w in rules["rumor_deny_words"]:
            if w in text:
                errs.append(f"私下转述却说了否认的话「{w}」")
                break
    return errs
