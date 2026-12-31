"""Deprecated compatibility shim.

Track A moved to :mod:`cogmem.memory.trace` when the biexponential curve was
replaced by the power-law + flashback model.  The old function names are kept
as aliases so earlier notebooks keep importing, but new code should use
``trace_strength``, ``consolidate`` and ``maybe_sleep`` directly.
"""

from __future__ import annotations

from .trace import consolidate, maybe_sleep, trace_strength

retention = trace_strength
effective_weight = trace_strength

__all__ = ["consolidate", "effective_weight", "maybe_sleep", "retention", "trace_strength"]
