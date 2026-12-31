"""Directional discounting of claim evidence for CogMem 0.1.0-alpha."""

import math
import re
from dataclasses import dataclass

from cogmem.kernel import PluginManifest, PluginRegistry, StateDelta, TurnContext
from cogmem.types import Affect

NAME = "motivated_reasoning"
MANIFEST = PluginManifest(
    name=NAME, version="0.2.0", hooks=("post_turn",), state_namespace=NAME
)
PREFIX = "mr:v1:"


def _check(claim_id, evidence):
    if not re.fullmatch(r"[\w.-]{1,80}", claim_id):
        raise ValueError("Use 1-80 letters, digits, underscores, dots or hyphens")
    if not 0 < abs(evidence) <= 1:
        raise ValueError("Evidence must be nonzero and in [-1, 1]")


def evidence_tag(claim_id: str, evidence: float) -> str:
    """Put this first in step(tags=[...]). Omit for questions and recall."""
    _check(claim_id, evidence)
    return f"{PREFIX}{claim_id}:{float(evidence)}"


def read_claim(kernel, claim_id: str) -> dict | None:
    """Read without creating a new event or counting another exposure."""
    claims = kernel.plugin_state.get(NAME, {}).get("claims", {})
    return dict(claims[claim_id]) if claim_id in claims else None


@dataclass(frozen=True)
class MotivatedReasoningPlugin:
    beta: float = 2.0
    emotion_gain: float = 1.0
    initial_belief: float = 0.0
    confidence: float = 0.7
    eta: float = 0.55
    z_weight: float = 0.45
    accumulate: bool = False

    def __post_init__(self):
        for x in (self.beta, self.emotion_gain):
            if not math.isfinite(x) or x < 0:
                raise ValueError("Gains must be finite and nonnegative")
        if not -1 <= self.initial_belief <= 1:
            raise ValueError("initial_belief must be in [-1,1]")
        if not all(0 <= x <= 1 for x in (self.confidence, self.eta, self.z_weight)):
            raise ValueError("confidence, eta and z_weight must be in [0,1]")

    def _update(self, old: dict, e: float, state: Affect) -> dict:
        b = old.get("belief", self.initial_belief)
        c = old.get("confidence", self.confidence)
        conflict = max(0.0, -b * e)
        defense = max(0.0, -state.valence) * state.arousal
        weight = math.exp(-self.beta * conflict * c * (1 + self.emotion_gain * defense))
        extra = {}
        if self.accumulate and self.beta:
            tension = min(1.0, abs(e - b)) * c if conflict > 0 else 0.0
            load = tension + 0.5 * old.get("remaining", 0.0)
            switch = tension > 0 and load >= 1.0
            if switch:
                weight = 1.0
            extra = dict(
                tension=tension,
                load=load,
                remaining=0.0 if switch else load,
                strategy="reconsider"
                if switch
                else "discount"
                if weight < 1
                else "ordinary",
            )
        u = min(
            1.0, (1 - self.z_weight) * abs(e - b) + self.z_weight * state.uncertainty
        )
        alpha = u / (u + c + 1e-6)
        step = self.eta * alpha * weight * (e - b)
        return {
            **extra,
            "belief": b + step,
            "confidence": c,
            "exposure_count": old.get("exposure_count", 0) + 1,
            "conflict_count": old.get("conflict_count", 0) + int(conflict > 0),
            "before": b,
            "evidence": e,
            "conflict": conflict,
            "defense": defense,
            "weight": weight,
            "alpha": alpha,
            "step": step,
        }

    def post_turn(self, ctx: TurnContext) -> StateDelta | None:
        if ctx.memory is None:
            return None
        tagged = [t for t in ctx.memory.tags if t.startswith(PREFIX)]
        if not tagged:
            return None
        if len(tagged) != 1:
            raise ValueError("Expected one claim per event")
        key, raw = tagged[0][len(PREFIX) :].split(":")
        e = float(raw)
        _check(key, e)
        namespace = ctx.plugin_state.get(NAME, {})
        claims = dict(namespace.get("claims", {}))
        claims[key] = self._update(claims.get(key, {}), e, ctx.state)
        return StateDelta(plugin_state={NAME: {**namespace, "claims": claims}})


def register(registry: PluginRegistry, **params) -> None:
    registry.register(MANIFEST, MotivatedReasoningPlugin(**params))
