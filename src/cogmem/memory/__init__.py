"""Memory substrate: trace retention, peak-end encoding and SQLite storage."""

from .peak_end import (
    PeakEndExtractor,
    importance_from_card,
    infer_affect,
    peak_end_index,
    stance_from_text,
    tags_from_text,
)
from .store import SQLiteStore
from .trace import (
    consolidate,
    encode_importance,
    gamma_for,
    maybe_sleep,
    revalue,
    trace_strength,
)

__all__ = [
    "PeakEndExtractor",
    "SQLiteStore",
    "consolidate",
    "encode_importance",
    "gamma_for",
    "importance_from_card",
    "infer_affect",
    "maybe_sleep",
    "peak_end_index",
    "revalue",
    "stance_from_text",
    "tags_from_text",
    "trace_strength",
]
