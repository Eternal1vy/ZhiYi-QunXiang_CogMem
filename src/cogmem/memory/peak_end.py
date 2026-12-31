"""Peak-end encoding of an episode.

The LLM (when enabled) may produce a *subjective episode card*: the moment the
agent would replay, how it ended, what it meant.  Numeric peak/end intensities
are always computed deterministically from turn affects, so the language model
cannot inflate its own importance score.
"""

from __future__ import annotations

import math
import re
from functools import lru_cache
from typing import TYPE_CHECKING, Iterable

from ..config import PeakEndConfig
from ..types import Affect, EpisodeCard, EpisodeTurn, Personality

if TYPE_CHECKING:  # pragma: no cover
    from ..llm.base import LLMClient

_POSITIVE = {
    "开心", "高兴", "愉快", "温暖", "感激", "感谢", "信任", "成功", "顺利",
    "惊喜", "安心", "满足", "自豪", "希望", "喜欢", "帮助", "支持", "公平",
    "真诚", "可靠", "原谅", "理解", "陪伴", "鼓励", "优秀", "安全", "幸福",
    "期待", "好奇", "轻松", "美好", "幸运", "完成", "进步", "做到", "被夸",
}
_NEGATIVE = {
    "难过", "悲伤", "愤怒", "生气", "害怕", "恐惧", "焦虑", "紧张", "失望",
    "绝望", "背叛", "欺骗", "撒谎", "失败", "挫折", "打击", "羞辱", "羞耻",
    "内疚", "孤独", "冷漠", "拒绝", "伤害", "危险", "不公", "偏见", "怀疑",
    "担心", "崩溃", "痛苦", "讨厌", "憎恨", "不公平", "失误", "辜负", "争吵",
    "冲突", "威胁", "损失", "搞砸", "失控", "无能", "偏袒", "双标", "出卖",
    "否决", "尴尬", "烫", "离开",
}
_HIGH_AROUSAL = {
    "愤怒", "生气", "害怕", "恐惧", "焦虑", "紧张", "惊喜", "崩溃", "震惊",
    "恐慌", "狂喜", "羞辱", "争吵", "冲突", "威胁", "背叛", "欺骗", "危险",
    "否决", "尴尬",
}
_UNCERTAIN = {"也许", "可能", "不知道", "不确定", "犹豫", "大概", "似乎", "？", "?"}
_NEG_WEIGHT = 1.3
_PHRASES = {
    "被最信任": ("people_trustworthy", -1.6),
    "不再相信": ("people_trustworthy", -1.4),
    "被辜负": ("people_trustworthy", -1.5),
    "被背叛": ("people_trustworthy", -1.8),
    "被欺骗": ("people_trustworthy", -1.6),
    "我说了算": ("self_efficacy", 1.0),
    "无能为力": ("self_efficacy", -1.8),
    "毫无办法": ("self_efficacy", -1.6),
}

_STANCE_WORDS: dict[str, tuple[set[str], set[str]]] = {
    "world_benevolent": (
        {"温暖", "善意", "帮助", "支持", "公平", "安全", "美好", "幸运", "陪伴"},
        {"背叛", "欺骗", "冷漠", "危险", "恶意", "伤害", "残酷", "不公", "绝望"},
    ),
    "people_trustworthy": (
        {"信任", "可靠", "真诚", "诚实", "守约", "陪伴", "支持", "理解"},
        {"背叛", "欺骗", "撒谎", "辜负", "怀疑", "出卖", "隐瞒"},
    ),
    "self_efficacy": (
        {"成功", "做到", "掌控", "解决", "胜任", "进步", "自信", "完成"},
        {"失败", "无能", "失控", "搞砸", "挫败", "做不到", "崩溃", "无力", "否决"},
    ),
    "fairness": (
        {"公平", "公正", "应得", "合理", "透明", "规则"},
        {"不公", "偏袒", "剥夺", "双标", "不公平", "暗箱"},
    ),
    "openness": (
        {"好奇", "尝试", "探索", "新鲜", "学习", "开放", "接近"},
        {"拒绝", "封闭", "保守", "排斥", "害怕未知", "退缩"},
    ),
}

# ---------------------------------------------------------------------------
# English lexicons.  The parsing layer is bilingual: Chinese terms keep the
# original substring semantics, while English terms use word boundaries and a
# small negation window so that "not trustworthy" is not read as positive.
# ---------------------------------------------------------------------------
_POSITIVE_EN = {
    "happy", "glad", "joyful", "delighted", "excited", "thrilled", "grateful",
    "thankful", "appreciate", "appreciated", "safe", "secure", "proud", "hopeful",
    "optimistic", "love", "loved", "enjoy", "enjoyed", "enjoying", "help",
    "helped", "helpful", "support", "supported", "supportive", "fair", "kind",
    "caring", "friendly", "honest", "reliable", "trustworthy", "trust", "trusted",
    "comfortable", "relieved", "pleased", "satisfied", "content", "confident",
    "successful", "success", "succeeded", "accomplished", "improved", "improve",
    "progress", "calm", "peaceful", "warm", "welcome", "welcomed", "encouraged",
    "encouraging", "validated", "understood", "respected", "lucky", "good",
    "great", "wonderful", "amazing", "nice", "pleasure", "strong", "capable",
    "managed", "achieved", "achievement", "smooth", "smoothly",
}
_NEGATIVE_EN = {
    "sad", "unhappy", "angry", "mad", "furious", "upset", "afraid", "scared",
    "fearful", "fear", "anxious", "nervous", "worried", "worry", "stressed",
    "stressful", "frustrated", "frustrating", "frustration", "disappointed",
    "disappointing", "disappointment", "hurt", "painful", "pain", "hate",
    "hated", "dislike", "disliked", "betray", "betrayed", "betrayal", "deceive",
    "deceived", "deception", "lie", "lied", "lying", "fail", "failed", "failure",
    "unable", "helpless", "powerless", "hopeless", "lonely", "alone", "ignored",
    "rejected", "unfair", "unjust", "biased", "cruel", "dangerous", "unsafe",
    "threat", "threatened", "threatening", "conflict", "argument", "fight",
    "shouting", "yelled", "cried", "crying", "grief", "grieving", "loss", "lost",
    "regret", "guilt", "guilty", "ashamed", "embarrassed", "humiliated",
    "humiliation", "broken", "abandoned", "neglected", "disrespected", "insulted",
    "insulting", "disgusting", "terrible", "awful", "horrible", "bad", "worse",
    "worst", "crisis", "emergency", "uncomfortable", "suspicious", "doubt",
    "doubtful", "annoyed", "annoying", "tired", "exhausted", "overwhelmed",
    "terrified", "panicked", "panic", "devastated", "miserable", "upsetting",
    "wronged", "unfairly",
}
_HIGH_AROUSAL_EN = {
    "angry", "furious", "rage", "enraged", "afraid", "scared", "terrified",
    "fearful", "anxious", "nervous", "panicked", "panic", "shocked", "shocking",
    "surprised", "excited", "thrilled", "hysterical", "urgent", "emergency",
    "stressed", "devastated", "outraged", "upset", "crisis", "humiliated",
    "embarrassed",
}
_UNCERTAIN_EN = {
    "maybe", "perhaps", "probably", "possibly", "unsure", "uncertain", "unclear",
    "confused", "confusing", "wondering", "wonder", "guess", "guessing",
    "not sure", "don't know", "do not know", "no idea", "hard to say",
    "can't tell", "cannot tell", "it seems", "seems like",
}
_PHRASES_EN = {
    "have my back": ("people_trustworthy", 1.5),
    "had my back": ("people_trustworthy", 1.5),
    "has my back": ("people_trustworthy", 1.5),
    "let me down": ("people_trustworthy", -1.6),
    "lets me down": ("people_trustworthy", -1.6),
    "sold me out": ("people_trustworthy", -1.7),
    "stabbed me in the back": ("people_trustworthy", -1.8),
    "broke my trust": ("people_trustworthy", -1.8),
    "broke their promise": ("people_trustworthy", -1.6),
    "kept their word": ("people_trustworthy", 1.4),
    "keeps their word": ("people_trustworthy", 1.4),
    "can always count on": ("people_trustworthy", 1.5),
    "can count on": ("people_trustworthy", 1.3),
    "can't count on": ("people_trustworthy", -1.5),
    "can rely on": ("people_trustworthy", 1.2),
    "can't rely on": ("people_trustworthy", -1.4),
    "the world is against me": ("world_benevolent", -1.6),
    "bad things happen": ("world_benevolent", -1.2),
    "good things happen": ("world_benevolent", 1.2),
    "figured it out": ("self_efficacy", 1.5),
    "messed it up": ("self_efficacy", -1.5),
    "messed up": ("self_efficacy", -1.3),
    "can do it": ("self_efficacy", 1.2),
    "can't do it": ("self_efficacy", -1.4),
    "out of control": ("self_efficacy", -1.5),
    "in control": ("self_efficacy", 1.2),
    "double standard": ("fairness", -1.5),
    "double standards": ("fairness", -1.5),
    "fair share": ("fairness", 1.2),
    "treated unfairly": ("fairness", -1.5),
    "treated fairly": ("fairness", 1.2),
    "try new things": ("openness", 1.3),
    "new experience": ("openness", 1.0),
    "new experiences": ("openness", 1.0),
    "stuck in my ways": ("openness", -1.4),
    "afraid to try": ("openness", -1.3),
    "willing to try": ("openness", 1.3),
    "open to": ("openness", 1.0),
    "outside my comfort zone": ("openness", 1.4),
}
_STANCE_WORDS_EN: dict[str, tuple[set[str], set[str]]] = {
    "world_benevolent": (
        {"warm", "kind", "kindness", "helpful", "help", "support", "supportive",
         "fair", "safe", "good", "lucky", "friendly", "caring", "generous",
         "protected", "trustworthy", "trust", "welcome", "welcoming", "comforting",
         "hope", "hopeful", "benevolent", "gentle", "understanding"},
        {"betrayal", "betrayed", "betray", "deception", "deceived", "deceit",
         "cruel", "cruelty", "dangerous", "danger", "hostile", "hostility",
         "unfair", "unjust", "bad", "evil", "malicious", "harm", "hurt",
         "hurtful", "cold", "indifferent", "hopeless", "despair", "abandoned",
         "neglected", "rejected", "threat", "threatening", "suspicious"},
    ),
    "people_trustworthy": (
        {"trust", "trusted", "trustworthy", "reliable", "honest", "truthful",
         "dependable", "loyal", "faithful", "supportive", "support", "understanding",
         "sincere", "transparent"},
        {"betray", "betrayed", "betrayal", "deceive", "deceived", "deception",
         "lie", "lied", "lying", "dishonest", "disappoint", "disappointed",
         "suspect", "suspicious", "doubt", "doubtful", "untrustworthy",
         "unreliable", "unfaithful", "cheat", "cheated", "cheating", "hide",
         "hidden", "secret", "secretive", "manipulate", "manipulative"},
    ),
    "self_efficacy": (
        {"success", "successful", "succeed", "succeeded", "achieve", "achieved",
         "achievement", "accomplish", "accomplished", "capable", "competent",
         "confident", "confidence", "manage", "managed", "handle", "handled",
         "solve", "solved", "solution", "control", "progress", "improve",
         "improved", "complete", "completed", "finish", "finished", "able",
         "strong", "determined", "resourceful"},
        {"fail", "failed", "failure", "unable", "helpless", "powerless",
         "incompetent", "incapable", "lose", "lost", "mess", "messed", "mistake",
         "mistakes", "frustrated", "frustration", "overwhelmed", "collapse",
         "collapsed", "broken", "weak", "defeat", "defeated", "stuck",
         "give up", "gave up", "can't", "cannot"},
    ),
    "fairness": (
        {"fair", "fairness", "just", "justice", "deserved", "deserve",
         "reasonable", "transparent", "transparency", "equal", "equality",
         "rule", "rules", "honest", "ethical"},
        {"unfair", "unfairness", "unjust", "biased", "bias", "discriminate",
         "discrimination", "deprived", "favoritism", "secretive", "rigged",
         "cheat", "cheated", "cheating", "unreasonable"},
    ),
    "openness": (
        {"curious", "curiosity", "try", "tried", "trying", "explore", "explored",
         "exploration", "new", "fresh", "learn", "learned", "learning", "open",
         "openness", "willing", "interested", "adventure", "experience"},
        {"refuse", "refused", "refusing", "closed", "conservative", "reject",
         "rejected", "avoid", "avoided", "resist", "resisted", "withdraw",
         "withdrew", "narrow", "reluctant", "afraid", "fear", "unwilling"},
    ),
}

_EN_NEGATIONS = frozenset({
    "not", "no", "never", "none", "nobody", "nothing", "neither", "nor",
    "cannot", "cant", "can't", "won't", "wont", "don't", "dont", "doesn't",
    "doesnt", "didn't", "didnt", "isn't", "isnt", "wasn't", "wasnt", "aren't",
    "arent", "weren't", "werent", "haven't", "havent", "hasn't", "hasnt",
    "hadn't", "hadnt", "wouldn't", "wouldnt", "shouldn't", "shouldnt",
    "couldn't", "couldnt", "without", "hardly", "barely", "scarcely", "seldom",
})
_EN_TOKEN_RE = re.compile(r"[a-z]+(?:'[a-z]+)?")


def _normalize_en(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower().replace("’", "'")).strip()


@lru_cache(maxsize=None)
def _en_pattern(term: str) -> re.Pattern[str]:
    return re.compile(r"(?<![a-z])" + re.escape(term) + r"(?![a-z])")


@lru_cache(maxsize=8)
def _en_token_sets(norm: str) -> tuple[frozenset[str], frozenset[str]]:
    """One-pass tokenization for single-word English terms."""
    tokens = _EN_TOKEN_RE.findall(norm)
    unnegated: set[str] = set()
    negated: set[str] = set()
    for idx, token in enumerate(tokens):
        window = tokens[max(0, idx - 3) : idx]
        if any(word in _EN_NEGATIONS for word in window):
            negated.add(token)
        else:
            unnegated.add(token)
    return frozenset(unnegated), frozenset(negated)


def _en_term_hits(norm: str, term: str) -> tuple[bool, bool]:
    """Return (unnegated, negated) presence for an English word/phrase."""
    if " " not in term:
        unnegated, negated = _en_token_sets(norm)
        return term in unnegated, term in negated
    unnegated = negated = False
    for match in _en_pattern(term).finditer(norm):
        prefix = _EN_TOKEN_RE.findall(norm[: match.start()])
        if any(tok in _EN_NEGATIONS for tok in prefix[-3:]):
            negated = True
        else:
            unnegated = True
        if unnegated and negated:
            break
    return unnegated, negated


def _en_terms_present(norm: str, terms: Iterable[str]) -> int:
    return sum(1 for term in terms if any(_en_term_hits(norm, term)))


def _en_affect_counts(norm: str) -> tuple[int, int]:
    positive: set[str] = set()
    negative: set[str] = set()
    for term in _POSITIVE_EN:
        unneg, neg = _en_term_hits(norm, term)
        if unneg:
            positive.add(term)
        if neg:
            negative.add(term)
    for term in _NEGATIVE_EN:
        unneg, neg = _en_term_hits(norm, term)
        if unneg:
            negative.add(term)
        if neg:
            positive.add(term)
    return len(positive), len(negative)


def _en_stance_counts(norm: str, pos_terms: set[str], neg_terms: set[str]) -> tuple[int, int]:
    positive: set[str] = set()
    negative: set[str] = set()
    for term in pos_terms:
        unneg, neg = _en_term_hits(norm, term)
        if unneg:
            positive.add(term)
        if neg:
            negative.add(term)
    for term in neg_terms:
        unneg, neg = _en_term_hits(norm, term)
        if unneg:
            negative.add(term)
        if neg:
            positive.add(term)
    return len(positive), len(negative)


def _en_phrase_weight(norm: str, phrases: dict[str, tuple[str, float]]) -> float:
    total = 0.0
    for phrase, (_, weight) in phrases.items():
        unneg, neg = _en_term_hits(norm, phrase)
        if unneg:
            total += weight
        if neg:
            total -= weight
    return total


def _clip(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, float(x)))


def _count(text: str, words: Iterable[str]) -> int:
    return sum(1 for w in words if w in text)


_ROLE_MARKER = re.compile(r"(?m)^(user|assistant):\s*")


def _analysis_text(text: str) -> str:
    """For transcribed chunks, appraise the user's turns only.

    LongMemEval chunks contain both `user:` and `assistant:` lines.  Assistant
    boilerplate ("I'm happy to help", "great question") should not become the
    user's affect or evidence.  Plain single-event text is returned unchanged.
    """
    parts = _ROLE_MARKER.split(text)
    if len(parts) < 3:
        return text
    user_parts = [
        parts[idx + 1]
        for idx in range(1, len(parts) - 1, 2)
        if parts[idx] == "user"
    ]
    return "\n".join(user_parts) if user_parts else text


def infer_affect(text: str) -> Affect:
    """Lexicon-based affect, used as a deterministic fallback.

    A real deployment should calibrate this parser against human ratings (or use
    an LLM as a *proposal* checked by the deterministic bounds).  The important
    design rule is that the parser returns an observable appraisal, not a
    number that directly writes the SDE's parameters.
    """

    text = _analysis_text(text)

    norm = _normalize_en(text)
    pos_zh = _count(text, _POSITIVE)
    neg_zh = _count(text, _NEGATIVE)
    high_zh = _count(text, _HIGH_AROUSAL)
    phrases_zh = sum(w for _, (_, w) in _PHRASES.items() if _ in text)
    pos_en, neg_en = _en_affect_counts(norm)
    high_en = _en_terms_present(norm, _HIGH_AROUSAL_EN)
    phrases_en = _en_phrase_weight(norm, _PHRASES_EN)
    pos = pos_zh + pos_en
    neg = neg_zh + neg_en
    high = high_zh + high_en
    phrases = phrases_zh + phrases_en
    net = pos - _NEG_WEIGHT * neg + phrases
    valence = math.tanh(net / 2.2) if net else 0.0
    exclam = len(re.findall(r"[!！]", text))
    question_zh = _count(text, _UNCERTAIN)
    question_en = _en_terms_present(norm, _UNCERTAIN_EN)
    question = question_zh + question_en
    arousal = _clip(0.15 + 0.12 * high + 0.05 * exclam + 0.22 * abs(valence), 0.0, 1.0)
    uncertainty = _clip(0.22 + 0.08 * question + 0.18 * high + 0.10 * abs(valence), 0.0, 1.0)
    return Affect(valence=round(valence, 4), arousal=round(arousal, 4),
                  uncertainty=round(uncertainty, 4))


def stance_from_text(text: str) -> dict[str, float]:
    """Approximate evidence polarity on the belief axes, in [-1, 1]."""

    text = _analysis_text(text)
    norm = _normalize_en(text)
    out: dict[str, float] = {}
    for axis, (pos_words, neg_words) in _STANCE_WORDS.items():
        pos_en, neg_en = _en_stance_counts(norm, *_STANCE_WORDS_EN[axis])
        pos = _count(text, pos_words) + pos_en
        neg = (_count(text, neg_words) + neg_en) * 1.35
        score = math.tanh((pos - neg) / 1.6)
        for phrase, (phrase_axis, weight) in _PHRASES.items():
            if phrase_axis == axis and phrase in text:
                score = math.tanh(math.atanh(_clip(score, -0.999, 0.999)) + weight)
        for phrase, (phrase_axis, weight) in _PHRASES_EN.items():
            if phrase_axis != axis:
                continue
            unneg, neg = _en_term_hits(norm, phrase)
            if unneg:
                score = math.tanh(math.atanh(_clip(score, -0.999, 0.999)) + weight)
            if neg:
                score = math.tanh(math.atanh(_clip(score, -0.999, 0.999)) - weight)
        if abs(score) >= 0.08:
            out[axis] = round(_clip(score, -1.0, 1.0), 4)
    return out


def tags_from_text(text: str, limit: int = 6) -> list[str]:
    text = _analysis_text(text)
    norm = _normalize_en(text)
    hits: list[str] = []
    for word in _POSITIVE | _NEGATIVE | _HIGH_AROUSAL:
        if word in text and word not in hits:
            hits.append(word)
    for word in _POSITIVE_EN | _NEGATIVE_EN | _HIGH_AROUSAL_EN:
        if any(_en_term_hits(norm, word)) and word not in hits:
            hits.append(word)
    hits.sort(key=lambda w: (w in _HIGH_AROUSAL or w in _HIGH_AROUSAL_EN, len(w)), reverse=True)
    return hits[:limit]


def _intensity(affect: Affect) -> float:
    return _clip(0.65 * abs(affect.valence) + 0.35 * affect.arousal, 0.0, 1.0)


def _end_intensity(intensities: list[float], cfg: PeakEndConfig) -> float:
    window = intensities[-cfg.end_window :]
    weights = [math.exp(-cfg.end_decay * (len(window) - 1 - i)) for i in range(len(window))]
    total = sum(weights) or 1.0
    return sum(w * s for w, s in zip(weights, window)) / total


def _title_from(turns: list[EpisodeTurn], fallback: str) -> str:
    for turn in turns:
        text = turn.content.strip()
        if text:
            text = re.sub(r"\s+", " ", text)
            return text[:22] + ("…" if len(text) > 22 else "")
    return fallback


def peak_end_index(card: EpisodeCard, cfg: PeakEndConfig) -> float:
    return cfg.lambda_peak * card.peak_intensity + (1.0 - cfg.lambda_peak) * card.end_intensity


def importance_from_card(card: EpisodeCard, cfg: PeakEndConfig) -> float:
    """I0 = sigmoid(b + w_p P + w_e E + w_s self + w_u surprise + w_v |v|)."""

    z = (
        cfg.bias
        + cfg.w_peak * card.peak_intensity
        + cfg.w_end * card.end_intensity
        + cfg.w_self_relevance * card.self_relevance
        + cfg.w_surprise * card.surprise
        + cfg.w_valence * abs(card.affect.valence)
    )
    return round(1.0 / (1.0 + math.exp(-z)), 4)


def _heuristic_card(
    turns: list[EpisodeTurn],
    personality: Personality,
    title: str | None,
    scene: str,
    cfg: PeakEndConfig,
) -> EpisodeCard:
    if not turns:
        raise ValueError("an episode needs at least one turn")
    affects = [t.affect or infer_affect(t.content) for t in turns]
    intensities = [_intensity(a) for a in affects]
    peak_idx = max(range(len(turns)), key=lambda i: intensities[i])
    end = _end_intensity(intensities, cfg)
    peak = intensities[peak_idx]

    mean_v = sum(a.valence for a in affects) / len(affects)
    peak_arousal = max(a.arousal for a in affects)
    mean_u = sum(a.uncertainty for a in affects) / len(affects)
    felt = Affect(
        valence=_clip(0.55 * mean_v + 0.45 * affects[-1].valence, -1.0, 1.0),
        arousal=_clip(peak_arousal, 0.0, 1.0),
        uncertainty=_clip(mean_u, 0.0, 1.0),
    )
    text_all = " ".join(t.content for t in turns)
    stance = stance_from_text(text_all)
    tags = tags_from_text(text_all)
    self_count = text_all.count("我") + text_all.count("自己")
    self_relevance = _clip(
        0.22 + 0.07 * self_count + 0.30 * max(intensities) + 0.18 * abs(mean_v), 0.0, 1.0
    )
    surprise = _clip(
        0.35 + 0.30 * abs(mean_v - personality.mood.valence) / 2.0 + 0.15 * peak_arousal,
        0.0,
        1.0,
    )
    peak_quote = turns[peak_idx].content.strip()[:120]
    end_quote = turns[-1].content.strip()[:120]
    end_affect = affects[-1]
    felt_line = (
        f"整个过程留下的是「{felt.label}」的感觉；"
        f"最刺到我的那一刻是“{peak_quote[:36]}”；"
        f"结束时我更接近「{end_affect.label}」。"
    )
    one_line = (
        f"那次{title or _title_from(turns, '经历')}，我记住了“{peak_quote[:30]}”，"
        f"最后是{end_affect.label}。"
    )
    return EpisodeCard(
        title=title or _title_from(turns, "一段经历"),
        felt_sense=felt_line,
        peak_quote=peak_quote,
        peak_why="这句话把当时的情绪推到了最高点。",
        end_quote=end_quote,
        end_why="结束时的感受会覆盖我对整件事的总结。",
        one_line=one_line,
        self_relevance=round(self_relevance, 4),
        surprise=round(surprise, 4),
        peak_intensity=round(peak, 4),
        end_intensity=round(end, 4),
        affect=felt,
        stance=stance,
        tags=tags,
        scene=scene,
    )


class PeakEndExtractor:
    """Heuristic encoder, optionally upgraded by an LLM's subjective card."""

    def __init__(
        self,
        cfg: PeakEndConfig | None = None,
        llm: "LLMClient | None" = None,
        *,
        use_llm: bool = False,
    ) -> None:
        self.cfg = cfg or PeakEndConfig()
        self.llm = llm
        self.use_llm = use_llm

    def extract(
        self,
        turns: list[EpisodeTurn],
        personality: Personality,
        *,
        title: str | None = None,
        scene: str = "",
    ) -> EpisodeCard:
        base = _heuristic_card(turns, personality, title, scene, self.cfg)
        if not (self.llm and self.use_llm):
            return base
        try:
            from ..llm.prompts import peak_end_messages

            system, user = peak_end_messages(turns, personality, base)
            data = self.llm.complete_json(system=system, user=user, temperature=0.7)
            merged = {**base.model_dump(), **data}
            # Deterministic signals always win over LLM self-report.
            merged["peak_intensity"] = base.peak_intensity
            merged["end_intensity"] = base.end_intensity
            merged["scene"] = scene or base.scene
            merged["title"] = title or merged.get("title") or base.title
            return EpisodeCard.model_validate(merged)
        except Exception:
            # Encoding must never fail because a model returned malformed JSON.
            return base
