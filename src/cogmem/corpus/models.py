"""Typed scenario-corpus objects.

The corpus is deliberately separate from the runtime `Scenario` class: it is a
data artifact with provenance and human-review columns, not an experiment
configuration.  `convert.py` provides the bridge to the agent.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ..types import BELIEF_AXES, new_id

FILLER_DAYS: frozenset[int] = frozenset({2, 3, 4, 6, 7, 8})
FIXED_DAYS: dict[str, int] = {
    "target": 1,
    "rehearsal": 5,
    "unfinished": 9,
    "positive": 10,
    "cue": 12,
    "control": 12,
}


class CorpusEvent(BaseModel):
    model_config = ConfigDict(extra="ignore")

    day: int = Field(ge=1, le=12)
    text: str = Field(min_length=8)
    scene: str = Field(min_length=1, max_length=40)
    tags: list[str] = Field(default_factory=list, max_length=8)

    @field_validator("text")
    @classmethod
    def _strip_text(cls, value: str) -> str:
        return " ".join(value.split())


class GeneratedScenario(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str = Field(default_factory=lambda: new_id("scn"))
    domain: str
    title: str
    protagonist: str
    setting: str
    summary: str
    target: CorpusEvent
    rehearsal: CorpusEvent
    unfinished: CorpusEvent
    positive: CorpusEvent
    fillers: list[CorpusEvent]
    cue: CorpusEvent
    control: CorpusEvent

    @model_validator(mode="after")
    def _validate_days(self) -> "GeneratedScenario":
        for name, day in FIXED_DAYS.items():
            event = getattr(self, name)
            if event.day != day:
                raise ValueError(f"{name} must be day {day}, got {event.day}")
        if {event.day for event in self.fillers} != FILLER_DAYS:
            raise ValueError(f"fillers must be exactly days {sorted(FILLER_DAYS)}")
        if len(self.fillers) != len(FILLER_DAYS):
            raise ValueError("six fillers are required")
        if any(not event.tags for event in [self.target, self.positive, self.cue]):
            raise ValueError("target/positive/cue need at least one tag")
        return self

    def all_events(self) -> list[CorpusEvent]:
        items = [self.target, self.rehearsal, self.unfinished, self.positive, *self.fillers,
                 self.cue, self.control]
        return sorted(items, key=lambda event: event.day)


class AffectAnnotation(BaseModel):
    model_config = ConfigDict(extra="ignore")

    valence: float = Field(ge=-1.0, le=1.0)
    arousal: float = Field(ge=0.0, le=1.0)
    uncertainty: float = Field(ge=0.0, le=1.0)
    importance: float = Field(ge=0.0, le=1.0)
    self_relevance: float = Field(ge=0.0, le=1.0)
    prediction_error: float = Field(ge=0.0, le=1.0)


class CueAnnotation(BaseModel):
    model_config = ConfigDict(extra="ignore")

    target_similarity: float = Field(ge=0.0, le=1.0)
    competitor_similarity: float = Field(ge=0.0, le=1.0)
    strength: float = Field(ge=0.0, le=1.0)
    scene_congruence: float = Field(ge=0.0, le=1.0)


class QualityAnnotation(BaseModel):
    model_config = ConfigDict(extra="ignore")

    narrative_coherence: float = Field(ge=0.0, le=1.0)
    psychological_plausibility: float = Field(ge=0.0, le=1.0)
    distinctiveness: float = Field(ge=0.0, le=1.0)
    ethical_safety: float = Field(ge=0.0, le=1.0)


class ScenarioAnnotation(BaseModel):
    model_config = ConfigDict(extra="ignore")

    description: str = ""
    target: AffectAnnotation
    rehearsal: AffectAnnotation
    unfinished: AffectAnnotation
    positive: AffectAnnotation
    cue: CueAnnotation
    belief_impact: dict[str, float] = Field(default_factory=dict)
    quality: QualityAnnotation
    flags: list[str] = Field(default_factory=list)
    rationale: str = ""

    @field_validator("belief_impact")
    @classmethod
    def _axis_keys(cls, value: dict[str, float]) -> dict[str, float]:
        unknown = set(value) - set(BELIEF_AXES)
        if unknown:
            raise ValueError(f"unknown belief axes: {sorted(unknown)}")
        return {key: max(-1.0, min(1.0, float(val))) for key, val in value.items()}


class CorpusRecord(BaseModel):
    model_config = ConfigDict(extra="ignore")

    scenario: GeneratedScenario
    annotation: ScenarioAnnotation
    embedding_similarity: dict[str, float] = Field(default_factory=dict)
    audit_flags: list[str] = Field(default_factory=list)
    provenance: dict[str, str] = Field(default_factory=dict)
    human_review: dict[str, str | float | bool | None] = Field(default_factory=dict)
