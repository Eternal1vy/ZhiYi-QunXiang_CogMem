"""Pure Python group influence model. No CogMem imports."""

from dataclasses import dataclass
from math import fsum


def number(value, lo, hi):
    if type(value) not in (int, float) or not lo <= value <= hi:
        raise ValueError(f"Expected a finite number in [{lo}, {hi}]")
    return float(value)


def identifier(value):
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise ValueError("Expected a nonempty ID without outer whitespace")
    return value


def normalize(messages):
    """One claim per batch. Repeated identical opinions count once."""
    votes = {}
    key = None
    for m in messages:
        if (
            not isinstance(m, dict)
            or not {"claim_id", "sender_id", "stance"} <= m.keys()
        ):
            raise ValueError("Expected claim_id, sender_id, stance")
        # Future adapters can use origin_id, timestamp and relationship externally.
        # Weighting is a receiver decision. The sender cannot declare its own trust.
        claim = identifier(m["claim_id"])
        sender = identifier(m["sender_id"])
        value = number(m["stance"], -1, 1)
        if key is not None and key != claim:
            raise ValueError("Split different claims into separate batches")
        if sender in votes and votes[sender] != value:
            raise ValueError("One stance per sender per batch")
        key = claim
        votes[sender] = value
    if not votes:
        raise ValueError("A batch needs at least one opinion")
    return [
        {"claim_id": key, "sender_id": s, "stance": votes[s]} for s in sorted(votes)
    ]


@dataclass(frozen=True)
class Policy:
    initial_belief: float = 0.0
    confidence: float = 0.4
    sensitivity: float = 0.6
    threshold: float = 0.6
    emotion_gain: float = 0.5

    def __post_init__(self):
        number(self.initial_belief, -1, 1)
        number(self.confidence, 0, 1)
        number(self.sensitivity, 0, 1)
        number(self.threshold, 0.5, 1)
        number(self.emotion_gain, 0, 1)


def influence(
    messages, *, policy=Policy(), belief=None, valence=0.0, arousal=0.0, trust=None
):
    """Return a signal and proposed new stance. Never mutate caller data."""
    votes = normalize(messages)
    b = policy.initial_belief if belief is None else number(belief, -1, 1)
    v, a = number(valence, -1, 1), number(arousal, 0, 1)
    weights = {} if trust is None else trust
    pairs = [
        (m["stance"], number(weights.get(m["sender_id"], 1.0), 0, 1)) for m in votes
    ]
    total = fsum(w for _, w in pairs)
    pos = fsum(w for s, w in pairs if s > 0)
    neg = fsum(w for s, w in pairs if s < 0)
    share = max(pos, neg) / total if total else 0.0
    consensus = fsum(s * w for s, w in pairs) / total if total else 0.0
    # Do not follow a vocal minority when sign and majority disagree.
    agreed = share > 0.5 and share >= policy.threshold and (pos - neg) * consensus > 0
    pressure = (2 * share - 1) if agreed else 0.0
    gain = 1 + policy.emotion_gain * max(0.0, -v) * a
    strength = min(1.0, policy.sensitivity * (1 - policy.confidence) * pressure * gain)
    step = strength * (consensus - b)
    return dict(
        claim_id=votes[0]["claim_id"],
        senders=len(votes),
        consensus=consensus,
        majority_share=share,
        pressure=pressure,
        strength=strength,
        before=b,
        step=step,
        belief=max(-1.0, min(1.0, b + step)),
    )
