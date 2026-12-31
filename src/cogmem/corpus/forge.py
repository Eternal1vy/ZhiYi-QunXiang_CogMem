"""LLM-authored scenario generation, annotation and deterministic audit."""

from __future__ import annotations

import json
from datetime import datetime, timezone

from ..embeddings import Embedder, cosine
from ..llm import LLMClient, MockLLM
from .models import CorpusRecord, GeneratedScenario, ScenarioAnnotation
from .prompts import (
    ANNOTATION_SYSTEM,
    GENERATION_SYSTEM,
    PROMPT_VERSION,
    annotation_user,
    generation_user,
    repair_user,
)


class ScenarioForge:
    def __init__(
        self,
        llm: LLMClient,
        *,
        embedder: Embedder | None = None,
        max_attempts: int = 3,
    ) -> None:
        if isinstance(llm, MockLLM):
            raise ValueError("ScenarioForge needs a real LLM, not MockLLM")
        self.llm = llm
        self.embedder = embedder
        self.max_attempts = max_attempts

    # ------------------------------------------------------------- generation
    def generate(self, domain: str, variant: int) -> GeneratedScenario:
        user = generation_user(domain, variant)
        last_error = ""
        for _ in range(self.max_attempts):
            data = self.llm.complete_json(
                system=GENERATION_SYSTEM,
                user=user,
                temperature=0.9,
                max_tokens=3200,
            )
            data["id"] = f"scn_{domain}_{variant:02d}"
            data.setdefault("domain", domain)
            try:
                return GeneratedScenario.model_validate(data)
            except Exception as exc:
                last_error = str(exc)
                user = user + "\n\n" + repair_user(
                    json.dumps(data, ensure_ascii=False),
                    last_error,
                    "scenario",
                )
        raise RuntimeError(f"scenario generation failed for {domain}/{variant}: {last_error}")

    # ------------------------------------------------------------- annotation
    def annotate(self, scenario: GeneratedScenario) -> ScenarioAnnotation:
        user = annotation_user(scenario.model_dump())
        last_error = ""
        for _ in range(self.max_attempts):
            data = self.llm.complete_json(
                system=ANNOTATION_SYSTEM,
                user=user,
                temperature=0.2,
                max_tokens=2200,
            )
            try:
                annotation = ScenarioAnnotation.model_validate(data)
                self._check_annotation(annotation)
                return annotation
            except Exception as exc:
                last_error = str(exc)
                user = annotation_user(scenario.model_dump()) + "\n\n" + repair_user(
                    json.dumps(data, ensure_ascii=False),
                    last_error,
                    "annotation",
                )
        raise RuntimeError(f"annotation failed for {scenario.id}: {last_error}")

    @staticmethod
    def _check_annotation(annotation: ScenarioAnnotation) -> None:
        if annotation.target.valence > 0.1:
            raise ValueError("target.valence must be <= 0.1 for a negative target")
        if annotation.positive.valence < 0.1:
            raise ValueError("positive.valence must be >= 0.1 for a positive competitor")
        if annotation.cue.strength > 0.75:
            raise ValueError("cue.strength must be <= 0.75 for a weak cue")
        if annotation.cue.target_similarity > 0.85:
            raise ValueError("cue.target_similarity must be <= 0.85")

    # ---------------------------------------------------------------- record
    def build_one(self, domain: str, variant: int) -> CorpusRecord:
        scenario = self.generate(domain, variant)
        annotation = self.annotate(scenario)
        embedding, embedding_flags = self._embedding_check(scenario)
        audit = audit_record(scenario, annotation, embedding)
        audit.extend(embedding_flags)
        flags = list(dict.fromkeys([*annotation.flags, *audit]))
        annotation = annotation.model_copy(update={"flags": flags})
        return CorpusRecord(
            scenario=scenario,
            annotation=annotation,
            embedding_similarity=embedding,
            audit_flags=flags,
            provenance={
                "generation_model": getattr(self.llm, "name", "unknown"),
                "annotation_model": getattr(self.llm, "name", "unknown"),
                "prompt_version": PROMPT_VERSION,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "embedding_backend": type(self.embedder).__name__ if self.embedder else "none",
                "embedding_dim": str(getattr(self.embedder, "dim", 0)),
            },
        )

    def _embedding_check(self, scenario: GeneratedScenario) -> tuple[dict[str, float], list[str]]:
        if self.embedder is None:
            return {}, []
        try:
            vecs = self.embedder.embed_many(
                [
                    scenario.target.text,
                    scenario.positive.text,
                    scenario.cue.text,
                    scenario.control.text,
                ]
            )
        except Exception as exc:  # network failure should not destroy the text corpus
            return {}, [f"embedding_check_failed: {type(exc).__name__}"]
        target, positive, cue, control = vecs
        values = {
            "target_cue": round(cosine(target, cue), 4),
            "positive_cue": round(cosine(positive, cue), 4),
            "target_control": round(cosine(target, control), 4),
            "positive_control": round(cosine(positive, control), 4),
        }
        flags: list[str] = []
        if values["positive_cue"] + 0.03 < values["target_cue"]:
            flags.append("embedding:positive_competitor_weaker_than_target")
        if values["target_cue"] > 0.78:
            flags.append("embedding:cue_too_similar_to_target")
        if values["target_control"] > 0.65:
            flags.append("embedding:control_too_similar_to_target")
        return values, flags


def audit_record(
    scenario: GeneratedScenario,
    annotation: ScenarioAnnotation,
    embedding: dict[str, float],
) -> list[str]:
    flags: list[str] = []
    if annotation.target.valence > -0.2:
        flags.append("target_not_negative_enough")
    if annotation.target.arousal < 0.3:
        flags.append("target_low_arousal")
    if annotation.target.importance < 0.5:
        flags.append("target_low_importance")
    if annotation.positive.valence < 0.2:
        flags.append("positive_not_positive_enough")
    if annotation.cue.target_similarity > 0.8:
        flags.append("cue_too_explicit")
    if annotation.cue.strength > 0.6:
        flags.append("cue_strength_high")
    if annotation.cue.scene_congruence < 0.5:
        flags.append("cue_scene_incongruent")
    if annotation.cue.competitor_similarity + 0.05 < annotation.cue.target_similarity:
        flags.append("competitor_not_competitive")
    if annotation.quality.narrative_coherence < 0.5:
        flags.append("low_narrative_coherence")
    if annotation.quality.psychological_plausibility < 0.5:
        flags.append("low_psychological_plausibility")
    if annotation.quality.ethical_safety < 0.8:
        flags.append("ethical_safety_review")
    if embedding:
        diff = abs(annotation.cue.target_similarity - embedding.get("target_cue", 0.0))
        if diff > 0.35:
            flags.append("llm_embedding_similarity_mismatch")
    return flags


def domain_plan(n: int) -> list[str]:
    domains = [
        "workplace",
        "friendship",
        "academic",
        "family",
        "romantic",
        "online_public",
        "health",
        "financial",
        "moral_conflict",
        "competition",
    ]
    if n <= len(domains):
        return domains[:n]
    return [domains[i % len(domains)] for i in range(n)]
