from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass(frozen=True)
class Message:
    id: str
    round: int
    sender: str
    recipients: tuple[str, ...]
    text: str
    claim_id: str = "rumor_1"
    variant: str = "v1"
    stance: float = 0.8
    credibility: float = 0.6
    kind: str = "rumor"  # rumor | debunk | prebunk
    visibility: str = "private"  # public | private | group
    channel: str = "office"
    timestamp: datetime | None = None
    sender_influence: float = 1.0
    sender_credibility: float | None = None
    sender_role: str | None = None
    sdqc: str | None = None


@dataclass
class SocialConfig:
    rounds: int = 10
    seed: int = 0
    condition: str = "none"  # none | debunk | prebunk
    seed_agent: str = "A"
    authority: str = "E"
    claim_id: str = "rumor_1"
    forward_threshold: float = 0.55
    auto_forward: bool = False
    base_public_rate: float = 0.0
    confirmation_bias: float = 0.0
    selective_exposure: float = 0.0
    micro_macro_coupling: float = 0.0
    max_recipients: int = 2
    correction_round: int = 5
    belief_alpha: float = 0.55
    expression_threshold: float = 0.55
    rumor_credibility: float = 0.65
    correction_credibility: float = 0.95
    prebunk_credibility: float = 0.9


@dataclass(frozen=True)
class TraceRow:
    condition: str
    seed: int
    round: int
    agent: str
    sender: str
    message_id: str
    kind: str
    claim_id: str
    variant: str
    visibility: str
    channel: str
    text: str
    belief_before: float
    belief_after: float
    confidence: float
    trust: float
    valence: float
    arousal: float
    forwarded: bool
    silent: bool


@dataclass
class ClaimState:
    """One claim's belief state for one agent (Phase 1 social layer)."""

    claim_id: str
    belief: float = 0.0
    confidence: float = 0.4
    prior: float = 0.0
    source_trust: float = 0.5
    evidence: list[dict[str, object]] = field(default_factory=list)
    last_update_round: int = 0


@dataclass(frozen=True)
class SocialSummary:
    condition: str
    seed: int
    round: int
    believers: int
    mean_belief: float
    variance: float
    total_shares: int
    messages_processed: int
