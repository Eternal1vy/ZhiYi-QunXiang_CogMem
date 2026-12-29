"""System 1 / System 2 arbitration.

System 1 is the default fast path.  System 2 is a *costly* intervention, so it
is gated by (a) high uncertainty, (b) high arousal, (c) a large prediction
error, or (d) a topology change in the belief graph, and then followed by a
cooldown.  The gate is intentionally inspectable: the reason list is logged.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..config import AgentConfig
from ..types import Affect


@dataclass(frozen=True)
class System2Decision:
    trigger: bool
    reasons: tuple[str, ...] = ()


class DualProcessScheduler:
    def __init__(self, cfg: AgentConfig) -> None:
        self.cfg = cfg
        self.last_trigger_turn = -10_000

    def decide(
        self,
        *,
        affect: Affect,
        prediction_error: float,
        fractured: bool,
        turn: int,
    ) -> System2Decision:
        reasons: list[str] = []
        if affect.uncertainty >= self.cfg.system2_u:
            reasons.append(f"uncertainty={affect.uncertainty:.2f}")
        if affect.arousal >= self.cfg.system2_a:
            reasons.append(f"arousal={affect.arousal:.2f}")
        if prediction_error >= self.cfg.system2_pe:
            reasons.append(f"pe={prediction_error:.2f}")
        if fractured:
            reasons.append("belief_graph_fracture")
        if not reasons:
            return System2Decision(False)
        if turn - self.last_trigger_turn < self.cfg.system2_cooldown_turns:
            return System2Decision(False, tuple(reasons + ["cooldown"]))
        return System2Decision(True, tuple(reasons))

    def mark(self, turn: int) -> None:
        self.last_trigger_turn = turn
