"""Track B -- precision-gated belief / schema dynamics.

The scalar update is intentionally simple and inspectable:

    U       = subjective confusion (dissonance + current uncertainty)
    alpha   = U / (U + p)          # p = confidence / precision
    db      = eta * alpha * (z - b)
    p'      = p + kappa (1 - alpha)     if assimilated
    p'      = p - lambda alpha          if accommodated

High confidence therefore *slows* updating (belief perseverance / confirmation
bias), while high confusion *accelerates* it (accommodation).  A run of
unresolved conflicts lowers the accommodation threshold, which gives the
non-linear "schema fracture" behaviour studied by the phase-transition
extension.  The graph is a lightweight belief network: edges are co-activation
weights, and a change in connected components is a topology-level signal for
System 2.
"""

from __future__ import annotations

import math
from datetime import datetime
from typing import Iterable

import networkx as nx

from ..clock import ensure_aware, utcnow
from ..config import SchemaConfig
from ..types import (
    AXIS_LABELS,
    BELIEF_AXES,
    BeliefUpdate,
    Personality,
    ReflectionDraft,
    SchemaOutcome,
)

_DEFAULT_EDGES: tuple[tuple[str, str, float], ...] = (
    ("world_benevolent", "people_trustworthy", 0.72),
    ("people_trustworthy", "fairness", 0.66),
    ("fairness", "self_efficacy", 0.58),
    ("self_efficacy", "openness", 0.61),
    ("world_benevolent", "openness", 0.54),
)


def _clip(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, float(x)))


class BeliefGraph:
    """A small weighted graph; NetworkX is used for topology, not for magic."""

    def __init__(self, edges: Iterable[tuple[str, str, float]] = _DEFAULT_EDGES) -> None:
        self.graph = nx.Graph()
        self.graph.add_nodes_from(BELIEF_AXES)
        for u, v, weight in edges:
            self.graph.add_edge(u, v, weight=float(weight))

    def update(self, active_axes: Iterable[str], *, strength: float, cfg: SchemaConfig) -> None:
        active = {a for a in active_axes if a in self.graph}
        for u, v, data in list(self.graph.edges(data=True)):
            weight = float(data.get("weight", 0.0))
            if u in active and v in active:
                weight += cfg.graph_lr * _clip(strength, 0.0, 1.0) * (1.0 - weight)
            else:
                weight *= cfg.graph_edge_decay
            data["weight"] = round(_clip(weight, 0.0, 1.0), 4)
        for u, v, data in list(self.graph.edges(data=True)):
            if float(data.get("weight", 0.0)) < cfg.graph_prune:
                self.graph.remove_edge(u, v)

    def topology(self) -> dict[str, float]:
        if self.graph.number_of_nodes() == 0:
            return {"components": 0.0, "clustering": 0.0, "density": 0.0,
                    "edge_count": 0.0, "mean_weight": 0.0}
        weights = [float(d.get("weight", 0.0)) for _, _, d in self.graph.edges(data=True)]
        return {
            "components": float(nx.number_connected_components(self.graph)),
            "clustering": round(float(nx.average_clustering(self.graph, weight="weight")), 4),
            "density": round(float(nx.density(self.graph)), 4),
            "edge_count": float(self.graph.number_of_edges()),
            "mean_weight": round(sum(weights) / len(weights), 4) if weights else 0.0,
        }

    def edge_list(self) -> list[tuple[str, str, float]]:
        return [
            (u, v, round(float(d.get("weight", 0.0)), 4))
            for u, v, d in self.graph.edges(data=True)
        ]

    def to_dict(self) -> dict[str, object]:
        return {"topology": self.topology(), "edges": self.edge_list()}


class BeliefUpdater:
    """Deterministic precision-gated updater for the five belief axes."""

    def __init__(self, cfg: SchemaConfig | None = None) -> None:
        self.cfg = cfg or SchemaConfig()

    def update(
        self,
        personality: Personality,
        evidence: dict[str, float],
        *,
        uncertainty: float,
        now: datetime | None = None,
        graph: BeliefGraph | None = None,
    ) -> tuple[Personality, SchemaOutcome]:
        now = ensure_aware(now or utcnow())
        before_topology = graph.topology() if graph else {}
        beliefs = {axis: b.model_copy(deep=True) for axis, b in personality.beliefs.items()}
        updates: list[BeliefUpdate] = []
        reflections: list[ReflectionDraft] = []
        active: list[str] = []

        for axis in BELIEF_AXES:
            observation = evidence.get(axis)
            if observation is None or abs(observation) < self.cfg.min_evidence:
                continue
            active.append(axis)
            b = beliefs[axis]
            delta = _clip(float(observation), -1.0, 1.0) - b.value
            if abs(delta) < 1e-6:
                continue

            threshold = max(
                self.cfg.theta_min,
                self.cfg.theta0 * math.exp(-self.cfg.sensitization * b.unresolved_conflicts),
            )
            # Subjective confusion: the event violates expectation *and* the
            # agent is already uncertain.  This is U in alpha = U / (U + p).
            w_z = self.cfg.z_to_b_weight
            confusion = _clip(
                (1.0 - w_z) * abs(delta) + w_z * uncertainty, 0.0, 1.0
            )
            alpha = confusion / (confusion + b.confidence + 1e-6)
            step = self.cfg.eta * alpha * delta
            big_conflict = abs(delta) > threshold
            accommodated = False

            if big_conflict and abs(step) < threshold:
                unresolved = b.unresolved_conflicts + 1
                if unresolved >= self.cfg.conflict_patience:
                    # Sensitisation: repeated failed assimilation eventually
                    # forces a larger, discontinuous revision.
                    alpha = max(alpha, self.cfg.accommodation_boost)
                    step = self.cfg.eta * alpha * delta
                    unresolved = 0
                    accommodated = True
            else:
                unresolved = 0
                accommodated = big_conflict and abs(step) >= threshold

            after = _clip(b.value + step, -1.0, 1.0)
            if accommodated:
                confidence = _clip(
                    b.confidence - self.cfg.confidence_loss * alpha,
                    0.05,
                    1.0,
                )
                plasticity = _clip(b.plasticity + self.cfg.plasticity_gain * alpha, 0.0, 1.0)
                mode = "accommodate"
                reflection = ReflectionDraft(
                    axis=axis,
                    text=(
                        f"关于「{AXIS_LABELS[axis]}」，我不再完全沿用原来的判断："
                        f"这次经历把它从 {b.value:+.2f} 推向 {after:+.2f}。"
                    ),
                    importance=round(
                        _clip(self.cfg.reflection_importance_base + 0.20 * alpha, 0.0, 1.0), 4
                    ),
                    dissonance=round(confusion, 4),
                    mode="accommodate",
                )
                reflections.append(reflection)
            else:
                confidence = _clip(
                    b.confidence + self.cfg.confidence_gain * (1.0 - alpha) * (1.0 - 0.5 * big_conflict),
                    0.05,
                    1.0,
                )
                plasticity = _clip(b.plasticity - 0.04 * (1.0 - alpha), 0.0, 1.0)
                mode = "assimilate"

            beliefs[axis] = b.model_copy(
                update={
                    "value": round(after, 4),
                    "confidence": round(confidence, 4),
                    "plasticity": round(plasticity, 4),
                    "unresolved_conflicts": unresolved,
                    "updated_at": now,
                }
            )
            updates.append(
                BeliefUpdate(
                    axis=axis,
                    before=round(b.value, 4),
                    evidence=round(float(observation), 4),
                    after=round(after, 4),
                    confidence_before=round(b.confidence, 4),
                    confidence_after=round(confidence, 4),
                    dissonance=round(confusion, 4),
                    alpha=round(alpha, 4),
                    threshold=round(threshold, 4),
                    mode=mode,  # type: ignore[arg-type]
                )
            )

        after_topology: dict[str, float] = {}
        fractured = False
        if graph is not None and active:
            strength = sum(abs(evidence[a]) for a in active) / len(active)
            graph.update(active, strength=strength, cfg=self.cfg)
            after_topology = graph.topology()
            fractured = (
                after_topology.get("components", 0.0) > before_topology.get("components", 0.0)
                or after_topology.get("edge_count", 0.0) < before_topology.get("edge_count", 0.0)
            )

        new_personality = personality.model_copy(update={"beliefs": beliefs})
        outcome = SchemaOutcome(
            updates=updates,
            reflections=reflections,
            max_dissonance=max((u.dissonance for u in updates), default=0.0),
            max_alpha=max((u.alpha for u in updates), default=0.0),
            topology_before=before_topology,
            topology_after=after_topology,
            fractured=fractured,
            meta={
                "active_axes": active,
                "edge_list": graph.edge_list() if graph else [],
            },
        )
        return new_personality, outcome

    def aggregate_evidence(
        self,
        personality: Personality,
        evidence_items: Iterable[tuple[dict[str, float], float]],
    ) -> dict[str, float]:
        """Confidence-weighted average of evidence, used by System 2."""

        numer: dict[str, float] = {}
        denom: dict[str, float] = {}
        for evidence, weight in evidence_items:
            w = max(0.0, weight)
            for axis, value in evidence.items():
                if axis not in personality.beliefs:
                    continue
                numer[axis] = numer.get(axis, 0.0) + w * value
                denom[axis] = denom.get(axis, 0.0) + w
        return {
            axis: _clip(numer[axis] / denom[axis], -1.0, 1.0)
            for axis in numer
            if denom.get(axis, 0.0) > 0
        }
