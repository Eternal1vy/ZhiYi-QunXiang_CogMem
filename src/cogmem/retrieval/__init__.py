"""Unified retrieval scoring and MMR selection."""

from .recall_policy import RecallPolicy, apply_recall_policy
from .scoring import (
    affect_context_similarity,
    alignment_of,
    confirmation_alignment,
    rank_of,
    retrieve,
    score_memory,
)

__all__ = [
    "affect_context_similarity",
    "alignment_of",
    "confirmation_alignment",
    "rank_of",
    "RecallPolicy",
    "apply_recall_policy",
    "retrieve",
    "score_memory",
]
