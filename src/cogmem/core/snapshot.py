"""Shared snapshot builder for CoreAgent and Kernel.

The hash intentionally excludes random memory IDs.  Two runs with the same
seed, same events and same plugin state should produce the same
``session_state_hash`` even though their UUIDs differ.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

from ..memory.trace import trace_strength


def build_snapshot(agent: Any) -> dict[str, Any]:
    now = agent.clock.now()
    memories = agent.store.list_memories(agent.agent_id)
    memory_states = []
    for memory in memories:
        memory_states.append(
            {
                "memory_id": memory.id,
                "content_hash": hashlib.sha256(
                    memory.content.encode("utf-8")
                ).hexdigest()[:16],
                "strength": round(
                    float(trace_strength(memory, now, agent.trace_cfg)), 8
                ),
                "importance": round(float(memory.importance), 8),
                "status": memory.state.value,
                "pulses": len(memory.pulses),
                "assistant_reply_hash": hashlib.sha256(
                    memory.assistant_reply.encode("utf-8")
                ).hexdigest()[:16],
                "session_id": memory.session_id,
                "episode_id": memory.episode_id,
                "recorded_at": memory.recorded_at.isoformat() if memory.recorded_at else None,
                "source_role": memory.source_role,
                "source_message_id": memory.source_message_id,
            }
        )

    rng = getattr(agent.sde, "rng", None)
    rng_state = (
        rng.bit_generator.state
        if rng is not None and hasattr(rng, "bit_generator")
        else None
    )
    config_hash = getattr(agent, "config_hash", None) or agent.core_config.resolved_config_hash()
    belief_values = agent.personality.belief_values()
    belief_state = {
        axis: {
            "value": belief.value,
            "confidence": belief.confidence,
            "plasticity": belief.plasticity,
            "unresolved_conflicts": belief.unresolved_conflicts,
        }
        for axis, belief in agent.personality.beliefs.items()
    }
    graph_topology = agent.graph.topology() if hasattr(agent, "graph") else {}
    plugin_state = getattr(agent, "plugin_state", {})

    canonical = {
        "ts_virtual": now.isoformat(),
        "affect": agent.state.model_dump(),
        "beliefs": belief_values,
        "belief_state": belief_state,
        "graph_topology": graph_topology,
        "memories": [
            {
                "content_hash": m["content_hash"],
                "strength": m["strength"],
                "importance": m["importance"],
                "status": m["status"],
                "pulses": m["pulses"],
                "assistant_reply_hash": m["assistant_reply_hash"],
                "session_id": m["session_id"],
                "recorded_at": m["recorded_at"],
                "source_role": m["source_role"],
                "source_message_id": m["source_message_id"],
            }
            for m in memory_states
        ],
        "config_hash": config_hash,
        "rng_state": rng_state,
        "plugin_state": plugin_state,
    }
    session_hash = hashlib.sha256(
        json.dumps(
            canonical, sort_keys=True, ensure_ascii=False, default=str
        ).encode("utf-8")
    ).hexdigest()

    return {
        "snapshot_id": hashlib.sha256(
            f"{agent.agent_id}:{agent.turn_index}:{now.isoformat()}".encode("utf-8")
        ).hexdigest()[:16],
        "agent_id": agent.agent_id,
        "turn": agent.turn_index,
        "ts_virtual": now.isoformat(),
        "affect": agent.state.model_dump(),
        "affect_valence": agent.state.valence,
        "affect_arousal": agent.state.arousal,
        "affect_uncertainty": agent.state.uncertainty,
        "beliefs": belief_values,
        "belief_state": belief_state,
        "belief_digest": json.dumps(
            belief_state, sort_keys=True, ensure_ascii=False
        ),
        "graph_topology": graph_topology,
        "memory_count": len(memory_states),
        "memories": memory_states,
        "config_hash": config_hash,
        "rng_state": rng_state,
        "plugin_state": plugin_state,
        "session_state_hash": session_hash,
    }
