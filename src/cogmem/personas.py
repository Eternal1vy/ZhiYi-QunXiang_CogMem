"""Persona calibration.

We do not hand-write a separate SDE for every character.  Instead the Big-Five
traits are mapped monotonically onto (a) V-A-U baselines and relaxation rates,
(b) diffusion magnitudes, and (c) retrieval weights.  The mapping is a
*calibration prior*, not a validated psychometric model: it is explicit,
versioned and easy to refit against experience-sampling data later.
"""

from __future__ import annotations

from dataclasses import dataclass

from .config import AffectConfig, RetrievalConfig
from .types import BELIEF_AXES, Affect, Belief, Personality


def _clip(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, float(x)))


TRAIT_ARCHETYPES: dict[str, dict[str, float]] = {
    "optimistic": {
        "openness": 0.68,
        "conscientiousness": 0.62,
        "extraversion": 0.74,
        "agreeableness": 0.72,
        "neuroticism": 0.22,
    },
    "neurotic": {
        "openness": 0.52,
        "conscientiousness": 0.44,
        "extraversion": 0.34,
        "agreeableness": 0.38,
        "neuroticism": 0.82,
    },
    "balanced": {
        "openness": 0.55,
        "conscientiousness": 0.55,
        "extraversion": 0.50,
        "agreeableness": 0.55,
        "neuroticism": 0.48,
    },
}


def _belief_value(axis: str, traits: dict[str, float]) -> float:
    o = traits["openness"] - 0.5
    c = traits["conscientiousness"] - 0.5
    e = traits["extraversion"] - 0.5
    a = traits["agreeableness"] - 0.5
    n = traits["neuroticism"] - 0.5
    formulas = {
        "world_benevolent": 0.35 * e + 0.40 * a - 0.30 * n,
        "people_trustworthy": 0.55 * a - 0.40 * n,
        "self_efficacy": 0.55 * c + 0.35 * e - 0.35 * n,
        "fairness": 0.35 * a - 0.25 * n,
        "openness": 0.60 * o - 0.20 * n,
    }
    return round(_clip(formulas[axis], -0.8, 0.8), 4)


def personality_from_traits(
    name: str = "balanced",
    traits: dict[str, float] | None = None,
    *,
    description: str = "",
    style: str = "简洁、第一人称、带一点主观保留",
) -> Personality:
    t = dict(TRAIT_ARCHETYPES.get(name, TRAIT_ARCHETYPES["balanced"]))
    if traits:
        t.update({k: _clip(v, 0.0, 1.0) for k, v in traits.items()})
    confidence = _clip(0.55 + 0.20 * (t["conscientiousness"] - 0.5) - 0.15 * (
        t["neuroticism"] - 0.5
    ), 0.25, 0.85)
    plasticity = _clip(0.28 + 0.20 * t["openness"] + 0.15 * t["neuroticism"], 0.1, 0.9)
    beliefs = {
        axis: Belief(
            axis=axis,
            value=_belief_value(axis, t),
            confidence=round(confidence, 4),
            plasticity=round(plasticity, 4),
        )
        for axis in BELIEF_AXES
    }
    mood = Affect(
        valence=round(_clip(0.10 + 0.45 * (t["extraversion"] - 0.5)
                            + 0.25 * (t["agreeableness"] - 0.5)
                            - 0.45 * (t["neuroticism"] - 0.5), -0.7, 0.7), 4),
        arousal=round(_clip(0.28 + 0.30 * (t["neuroticism"] - 0.5)
                            + 0.08 * (t["extraversion"] - 0.5), 0.05, 0.85), 4),
        uncertainty=round(_clip(0.32 + 0.45 * (t["neuroticism"] - 0.5)
                                - 0.10 * (t["conscientiousness"] - 0.5), 0.05, 0.9), 4),
    )
    return Personality(
        name=name,
        description=description or {
            "optimistic": "一个倾向把模糊情境读成机会的人；受过伤，但恢复得比较快。",
            "neurotic": "一个对威胁高度敏感的人；容易反复检查关系与自己的表现。",
            "balanced": "一个既不特别乐观也不特别悲观的人；靠经验慢慢修正判断。",
        }.get(name, ""),
        style=style,
        traits=t,
        beliefs=beliefs,
        mood=mood,
    )


def calibrate_affect(traits: dict[str, float], base: AffectConfig | None = None) -> AffectConfig:
    """Map traits to SDE parameters with monotonic, documented directions."""

    b = base or AffectConfig()
    n = _clip(traits.get("neuroticism", 0.5), 0.0, 1.0)
    e = _clip(traits.get("extraversion", 0.5), 0.0, 1.0)
    c = _clip(traits.get("conscientiousness", 0.5), 0.0, 1.0)
    return b.model_copy(
        update={
            "v_baseline": _clip(0.10 + 0.45 * (e - 0.5) - 0.45 * (n - 0.5), -0.7, 0.7),
            "a_baseline": _clip(b.a_baseline + 0.28 * (n - 0.5) - 0.05 * (c - 0.5), 0.05, 0.85),
            "u_baseline": _clip(b.u_baseline + 0.42 * (n - 0.5) - 0.08 * (c - 0.5), 0.05, 0.9),
            "lambda_v": b.lambda_v * (1.25 - 0.50 * n),
            "lambda_a": b.lambda_a * (1.12 - 0.30 * n),
            "lambda_u": b.lambda_u * (1.10 - 0.35 * n),
            "beta_va": b.beta_va * (0.70 + 1.10 * n),
            "beta_av": b.beta_av * (0.80 + 0.70 * n),
            "beta_au": b.beta_au * (0.80 + 0.70 * n),
            "sigma_v": b.sigma_v * (0.55 + 1.45 * n),
            "sigma_a": b.sigma_a * (0.55 + 1.25 * n),
            "sigma_u": b.sigma_u * (0.50 + 1.60 * n),
            "temperature_arousal": b.temperature_arousal * (0.80 + 0.80 * n),
        }
    )


def calibrate_retrieval(
    traits: dict[str, float],
    base: RetrievalConfig | None = None,
) -> RetrievalConfig:
    """Anxious / low-openness personas weight trace and confirmation more."""

    b = base or RetrievalConfig()
    n = _clip(traits.get("neuroticism", 0.5), 0.0, 1.0)
    o = _clip(traits.get("openness", 0.5), 0.0, 1.0)
    return b.model_copy(
        update={
            "lambda_trace": b.lambda_trace * (0.75 + 0.55 * n),
            "lambda_context": b.lambda_context * (0.85 + 0.45 * n),
            "lambda_confirmation": b.lambda_confirmation
            * (1.25 - 0.55 * o)
            * (0.70 + 0.80 * n),
        }
    )


@dataclass(frozen=True)
class PersonaProfile:
    personality: Personality
    affect: AffectConfig
    retrieval: RetrievalConfig


def make_profile(
    name: str = "balanced",
    *,
    base_affect: AffectConfig | None = None,
    base_retrieval: RetrievalConfig | None = None,
) -> PersonaProfile:
    traits = dict(TRAIT_ARCHETYPES.get(name, TRAIT_ARCHETYPES["balanced"]))
    return PersonaProfile(
        personality=personality_from_traits(name, traits),
        affect=calibrate_affect(traits, base_affect),
        retrieval=calibrate_retrieval(traits, base_retrieval),
    )
