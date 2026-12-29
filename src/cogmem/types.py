"""Domain objects shared by the memory, affect, schema and experiment layers.

The models deliberately keep *observable state* and *psychological parameters*
separate.  A language model may propose a subjective episode card, but it never
writes a numeric belief or a memory strength directly; those are produced by the
deterministic engines in :mod:`cogmem.memory`, :mod:`cogmem.affect` and
:mod:`cogmem.schema`.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .clock import ensure_aware, utcnow

BELIEF_AXES: tuple[str, ...] = (
    "world_benevolent",
    "people_trustworthy",
    "self_efficacy",
    "fairness",
    "openness",
)

AXIS_LABELS: dict[str, str] = {
    "world_benevolent": "世界总体是善意的",
    "people_trustworthy": "他人值得信任",
    "self_efficacy": "我有能力掌控局面",
    "fairness": "规则与回报大体公平",
    "openness": "未知事物值得接近",
}


def new_id(prefix: str = "m") -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def _clip(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, float(x)))


class MemoryState(StrEnum):
    ACTIVE = "active"
    DORMANT = "dormant"
    COMPRESSED = "compressed"
    ARCHIVED = "archived"


class MemoryKind(StrEnum):
    EPISODE = "episode"
    FACT = "fact"
    REFLECTION = "reflection"
    GIST = "gist"
    UTTERANCE = "utterance"


class Affect(BaseModel):
    """The V-A-U state used by the stochastic affective engine.

    ``valence`` is signed appraisal, ``arousal`` is activation, and
    ``uncertainty`` is the subjective feeling of not knowing what will happen.
    The latter is not a PAD dominance axis: it is the quantity that controls
    exploration, noise and the precision gate in the schema track.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    valence: float = Field(0.0, ge=-1.0, le=1.0)
    arousal: float = Field(0.0, ge=0.0, le=1.0)
    uncertainty: float = Field(0.3, ge=0.0, le=1.0)

    @property
    def intensity(self) -> float:
        return _clip(0.6 * abs(self.valence) + 0.4 * self.arousal, 0.0, 1.0)

    @property
    def label(self) -> str:
        if self.valence >= 0.35:
            return "愉快而投入" if self.arousal >= 0.5 else "平静而满足"
        if self.valence <= -0.35:
            return "愤怒/紧张" if self.arousal >= 0.5 else "低落"
        if self.uncertainty >= 0.65:
            return "悬着心"
        return "复杂" if self.arousal >= 0.45 else "中性"

    def distance(self, other: "Affect") -> float:
        """Normalised L1 distance in [0, 1] (valence rescaled to unit range)."""

        return _clip(
            (abs(self.valence - other.valence) / 2.0
             + abs(self.arousal - other.arousal)
             + abs(self.uncertainty - other.uncertainty)) / 3.0,
            0.0,
            1.0,
        )

    def similarity(self, other: "Affect") -> float:
        return 1.0 - self.distance(other)

    def blend(self, other: "Affect", alpha: float) -> "Affect":
        a = _clip(alpha, 0.0, 1.0)
        return Affect(
            valence=(1.0 - a) * self.valence + a * other.valence,
            arousal=(1.0 - a) * self.arousal + a * other.arousal,
            uncertainty=(1.0 - a) * self.uncertainty + a * other.uncertainty,
        )

    def as_vector(self) -> list[float]:
        return [self.valence, self.arousal, self.uncertainty]


class Belief(BaseModel):
    """A scalar belief on one interpretable axis, plus confidence/plasticity."""

    model_config = ConfigDict(extra="forbid")

    axis: str
    value: float = Field(0.0, ge=-1.0, le=1.0)
    confidence: float = Field(0.5, ge=0.0, le=1.0)
    plasticity: float = Field(0.30, ge=0.0, le=1.0)
    unresolved_conflicts: int = Field(0, ge=0)
    updated_at: datetime = Field(default_factory=utcnow)

    @field_validator("axis")
    @classmethod
    def _known_axis(cls, value: str) -> str:
        if value not in BELIEF_AXES:
            raise ValueError(f"unknown belief axis: {value}")
        return value


class PrimeState(BaseModel):
    """Residual activation from the most recent emotionally salient event."""

    model_config = ConfigDict(extra="forbid")

    tags: list[str] = Field(default_factory=list)
    affect: Affect = Field(default_factory=Affect)
    strength: float = Field(0.0, ge=0.0, le=1.0)
    updated_at: datetime = Field(default_factory=utcnow)


class Personality(BaseModel):
    """A deliberately small, auditable persona representation."""

    model_config = ConfigDict(extra="forbid")

    name: str
    description: str = ""
    style: str = "简洁、第一人称、带一点主观保留"
    traits: dict[str, float] = Field(
        default_factory=lambda: {
            "openness": 0.5,
            "conscientiousness": 0.5,
            "extraversion": 0.5,
            "agreeableness": 0.5,
            "neuroticism": 0.5,
        }
    )
    beliefs: dict[str, Belief] = Field(
        default_factory=lambda: {
            axis: Belief(axis=axis, value=0.0, confidence=0.45, plasticity=0.35)
            for axis in BELIEF_AXES
        }
    )
    mood: Affect = Field(
        default_factory=lambda: Affect(valence=0.0, arousal=0.25, uncertainty=0.35)
    )

    def belief(self, axis: str) -> Belief:
        return self.beliefs.get(
            axis,
            Belief(axis=axis if axis in BELIEF_AXES else BELIEF_AXES[0], value=0.0,
                   confidence=0.35, plasticity=0.4),
        )

    def belief_values(self) -> dict[str, float]:
        return {axis: b.value for axis, b in self.beliefs.items()}

    def trait(self, name: str, default: float = 0.5) -> float:
        return _clip(self.traits.get(name, default), 0.0, 1.0)


class EpisodeTurn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Literal["user", "assistant", "narrator", "other"] = "user"
    content: str
    affect: Affect | None = None
    tags: list[str] = Field(default_factory=list)


class EpisodeCard(BaseModel):
    """The subjective 'episode card' produced at encoding time."""

    model_config = ConfigDict(extra="forbid")

    title: str
    felt_sense: str
    peak_quote: str
    peak_why: str = ""
    end_quote: str
    end_why: str = ""
    one_line: str
    self_relevance: float = Field(0.5, ge=0.0, le=1.0)
    surprise: float = Field(0.5, ge=0.0, le=1.0)
    peak_intensity: float = Field(0.0, ge=0.0, le=1.0)
    end_intensity: float = Field(0.0, ge=0.0, le=1.0)
    affect: Affect = Field(default_factory=Affect)
    stance: dict[str, float] = Field(default_factory=dict)
    tags: list[str] = Field(default_factory=list)
    scene: str = ""


class TracePulse(BaseModel):
    """A re-activation / flashback pulse added by retrieval or reflection."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    at: datetime
    gain: float = Field(0.0, ge=0.0)
    tau_days: float = Field(2.5, gt=0.0)
    reason: str = "retrieval"

    @field_validator("at")
    @classmethod
    def _aware(cls, value: datetime) -> datetime:
        return ensure_aware(value)


class MemoryItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(default_factory=lambda: new_id("mem"))
    agent_id: str
    kind: MemoryKind = MemoryKind.EPISODE
    content: str
    assistant_reply: str = ""
    session_id: str | None = None
    episode_id: str | None = None
    recorded_at: datetime | None = None
    source_role: str | None = None
    source_message_id: str | None = None
    valid_from: datetime | None = None
    valid_to: datetime | None = None
    status: str = "active"
    supersedes: str | None = None
    created_at: datetime = Field(default_factory=utcnow)
    last_accessed_at: datetime = Field(default_factory=utcnow)

    # Track A parameters.  ``importance`` is I_j at encoding time; the current
    # retrievability is computed by the power-law + pulse equation, never stored.
    importance: float = Field(0.5, ge=0.0, le=1.0)
    importance_adjustment: float = Field(0.0, ge=-1.0, le=1.0)
    gamma: float = Field(0.42, gt=0.0)
    t0_days: float = Field(1.0, gt=0.0)
    pulses: list[TracePulse] = Field(default_factory=list)
    rehearsals: int = Field(0, ge=0)

    state: MemoryState = MemoryState.ACTIVE
    low_weight_streak: int = Field(0, ge=0)
    unfinished: bool = False

    scene: str = ""
    tags: list[str] = Field(default_factory=list)
    affect: Affect = Field(default_factory=Affect)
    stance: dict[str, float] = Field(default_factory=dict)
    source_ids: list[str] = Field(default_factory=list)
    meta: dict[str, Any] = Field(default_factory=dict)
    embedding: list[float] | None = Field(default=None, repr=False)

    @field_validator("created_at", "last_accessed_at")
    @classmethod
    def _aware_time(cls, value: datetime) -> datetime:
        return ensure_aware(value)

    @model_validator(mode="after")
    def _time_order(self) -> "MemoryItem":
        if self.last_accessed_at < self.created_at:
            object.__setattr__(self, "last_accessed_at", self.created_at)
        return self

    def age_days(self, now: datetime) -> float:
        """Age since encoding, not since last retrieval."""

        return max(0.0, (ensure_aware(now) - ensure_aware(self.created_at)).total_seconds() / 86_400.0)

    def days_since_access(self, now: datetime) -> float:
        return max(
            0.0,
            (ensure_aware(now) - ensure_aware(self.last_accessed_at)).total_seconds() / 86_400.0,
        )

    def with_embedding(self, vector: list[float]) -> "MemoryItem":
        return self.model_copy(update={"embedding": vector})


class ReflectionDraft(BaseModel):
    axis: str
    text: str
    importance: float = Field(0.6, ge=0.0, le=1.0)
    dissonance: float = Field(0.0, ge=0.0, le=1.0)
    mode: Literal["assimilate", "accommodate"] = "accommodate"


class BeliefUpdate(BaseModel):
    axis: str
    before: float
    evidence: float
    after: float
    confidence_before: float
    confidence_after: float
    dissonance: float
    alpha: float
    threshold: float
    mode: Literal["assimilate", "accommodate"]


class SchemaOutcome(BaseModel):
    updates: list[BeliefUpdate] = Field(default_factory=list)
    reflections: list[ReflectionDraft] = Field(default_factory=list)
    max_dissonance: float = 0.0
    max_alpha: float = 0.0
    topology_before: dict[str, float] = Field(default_factory=dict)
    topology_after: dict[str, float] = Field(default_factory=dict)
    fractured: bool = False
    meta: dict[str, Any] = Field(default_factory=dict)

    @property
    def accommodated(self) -> bool:
        return any(u.mode == "accommodate" for u in self.updates)


class EpisodeRecord(BaseModel):
    id: str = Field(default_factory=lambda: new_id("ep"))
    agent_id: str
    title: str
    started_at: datetime
    ended_at: datetime
    turns: list[EpisodeTurn]
    card: EpisodeCard
    memory_id: str
    importance: float
    schema_outcome: SchemaOutcome = Field(default_factory=SchemaOutcome)
    meta: dict[str, Any] = Field(default_factory=dict)


class ScoredMemory(BaseModel):
    memory: MemoryItem
    score: float
    components: dict[str, float] = Field(default_factory=dict)


class RetrievalTrace(BaseModel):
    trace_id: str = Field(default_factory=lambda: new_id("tr"))
    agent_id: str
    query: str
    created_at: datetime
    selected: list[str] = Field(default_factory=list)
    candidates: list[ScoredMemory] = Field(default_factory=list)
    config: dict[str, Any] = Field(default_factory=dict)


class RetrievalResult(BaseModel):
    query: str
    selected: list[ScoredMemory] = Field(default_factory=list)
    candidates: list[ScoredMemory] = Field(default_factory=list)
    trace_id: str = ""
    priming_strength: float = 0.0

    @property
    def ids(self) -> list[str]:
        return [s.memory.id for s in self.selected]

    @property
    def weighted_affect(self) -> Affect | None:
        """Trace-weighted mean affect of selected memories.

        This is deliberately not an equal-weight average: a vivid memory should
        pull harder than a barely retrievable one.
        """

        if not self.selected:
            return None
        weights = [max(0.05, s.components.get("trace", 0.05)) for s in self.selected]
        total = sum(weights) or 1.0
        return Affect(
            valence=sum(w * s.memory.affect.valence for w, s in zip(weights, self.selected)) / total,
            arousal=sum(w * s.memory.affect.arousal for w, s in zip(weights, self.selected)) / total,
            uncertainty=sum(w * s.memory.affect.uncertainty for w, s in zip(weights, self.selected)) / total,
        )

    @property
    def mean_affect(self) -> Affect | None:
        """Backward-compatible alias for :attr:`weighted_affect`."""

        return self.weighted_affect


class AgentReply(BaseModel):
    text: str
    retrieved_ids: list[str] = Field(default_factory=list)
    trace_id: str = ""
    model: str = "template"
    affect: Affect = Field(default_factory=Affect)
    prediction_error: float = 0.0
    temperature: float = 0.7
    system: Literal[1, 2] = 1
    meta: dict[str, Any] = Field(default_factory=dict)


class System2Event(BaseModel):
    turn: int
    reasons: list[str] = Field(default_factory=list)
    revalued_ids: list[str] = Field(default_factory=list)
    belief_updates: int = 0
    reflection_id: str = ""
    affect_before: Affect = Field(default_factory=Affect)
    affect_after: Affect = Field(default_factory=Affect)
    meta: dict[str, Any] = Field(default_factory=dict)
