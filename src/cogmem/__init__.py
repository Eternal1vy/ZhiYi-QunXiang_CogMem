"""CogMem: a cognitive-memory agent laboratory.

The package deliberately separates three layers:

1. deterministic controllers (decay, schema update, reranking);
2. probabilistic / linguistic proposals (LLM extraction and judging);
3. evaluation harness (scenarios, metrics, statistics).

An LLM may *propose* an interpretation, but never writes numeric personality
parameters directly. This keeps experiments reproducible and ablatable.
"""

from __future__ import annotations

__version__ = "0.1.0"

__all__ = ["__version__"]
