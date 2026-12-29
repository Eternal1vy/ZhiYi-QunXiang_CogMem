"""Peak-end encoding of an episode.

The LLM (when enabled) may produce a *subjective episode card*: the moment the
agent would replay, how it ended, what it meant.  Numeric peak/end intensities
are always computed deterministically from turn affects, so the language model
cannot inflate its own importance score.
"""

from __future__ import annotations

import math
import re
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


def _clip(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, float(x)))


def _count(text: str, words: Iterable[str]) -> int:
    return sum(1 for w in words if w in text)


def infer_affect(text: str) -> Affect:
    """Lexicon-based affect, used as a deterministic fallback.

    A real deployment should calibrate this parser against human ratings (or use
    an LLM as a *proposal* checked by the deterministic bounds).  The important
    design rule is that the parser returns an observable appraisal, not a
    number that directly writes the SDE's parameters.
    """

    pos = _count(text, _POSITIVE)
    neg = _count(text, _NEGATIVE)
    high = _count(text, _HIGH_AROUSAL)
    phrases = sum(w for _, (_, w) in _PHRASES.items() if _ in text)
    net = pos - _NEG_WEIGHT * neg + phrases
    valence = math.tanh(net / 2.2) if net else 0.0
    exclam = len(re.findall(r"[!！]", text))
    question = _count(text, _UNCERTAIN)
    arousal = _clip(0.15 + 0.12 * high + 0.05 * exclam + 0.22 * abs(valence), 0.0, 1.0)
    uncertainty = _clip(0.22 + 0.08 * question + 0.18 * high + 0.10 * abs(valence), 0.0, 1.0)
    return Affect(valence=round(valence, 4), arousal=round(arousal, 4),
                  uncertainty=round(uncertainty, 4))


def stance_from_text(text: str) -> dict[str, float]:
    """Approximate evidence polarity on the belief axes, in [-1, 1]."""

    out: dict[str, float] = {}
    for axis, (pos_words, neg_words) in _STANCE_WORDS.items():
        pos = _count(text, pos_words)
        neg = _count(text, neg_words) * 1.35
        score = math.tanh((pos - neg) / 1.6)
        for phrase, (phrase_axis, weight) in _PHRASES.items():
            if phrase_axis == axis and phrase in text:
                score = math.tanh(math.atanh(_clip(score, -0.999, 0.999)) + weight)
        if abs(score) >= 0.08:
            out[axis] = round(_clip(score, -1.0, 1.0), 4)
    return out


def tags_from_text(text: str, limit: int = 6) -> list[str]:
    hits: list[str] = []
    for word in _POSITIVE | _NEGATIVE | _HIGH_AROUSAL:
        if word in text and word not in hits:
            hits.append(word)
    hits.sort(key=lambda w: (w in _HIGH_AROUSAL, len(w)), reverse=True)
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
