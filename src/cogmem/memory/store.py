"""SQLite-backed memory store.

For the MVP a vector database is not the bottleneck: the candidate set is small,
metadata filtering is simple, and SQLite makes an experiment directory
self-contained and bit-reproducible.  The interface is deliberately narrow so a
Chroma/Qdrant adapter can replace it later without touching retrieval or the
agent.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Iterable

import numpy as np

from ..types import Affect, MemoryItem, MemoryKind, MemoryState, TracePulse

_SCHEMA = """
CREATE TABLE IF NOT EXISTS memories (
    id TEXT PRIMARY KEY,
    agent_id TEXT NOT NULL,
    kind TEXT NOT NULL,
    content TEXT NOT NULL,
    assistant_reply TEXT NOT NULL DEFAULT '',
    session_id TEXT,
    episode_id TEXT,
    recorded_at TEXT,
    source_role TEXT,
    source_message_id TEXT,
    valid_from TEXT,
    valid_to TEXT,
    status TEXT NOT NULL DEFAULT 'active',
    supersedes TEXT,
    created_at TEXT NOT NULL,
    last_accessed_at TEXT NOT NULL,
    importance REAL NOT NULL,
    importance_adjustment REAL NOT NULL DEFAULT 0,
    gamma REAL NOT NULL,
    t0_days REAL NOT NULL,
    rehearsals INTEGER NOT NULL,
    state TEXT NOT NULL,
    low_weight_streak INTEGER NOT NULL,
    unfinished INTEGER NOT NULL,
    scene TEXT NOT NULL,
    tags TEXT NOT NULL,
    affect TEXT NOT NULL,
    stance TEXT NOT NULL,
    source_ids TEXT NOT NULL,
    meta TEXT NOT NULL,
    pulses TEXT NOT NULL,
    embedding BLOB
);
CREATE INDEX IF NOT EXISTS idx_memories_agent ON memories(agent_id, created_at);
CREATE TABLE IF NOT EXISTS snapshots (
    snapshot_id TEXT PRIMARY KEY,
    agent_id TEXT NOT NULL,
    ts_virtual TEXT NOT NULL,
    session_state_hash TEXT NOT NULL,
    payload TEXT NOT NULL
);
"""


def _json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


class SQLiteStore:
    def __init__(self, path: str | Path = ":memory:") -> None:
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(_SCHEMA)
        self._migrate()
        self.conn.commit()

    def _migrate(self) -> None:
        """Add columns introduced after the first on-disk schema."""
        columns = {
            row["name"]
            for row in self.conn.execute("PRAGMA table_info(memories)").fetchall()
        }
        if "assistant_reply" not in columns:
            self.conn.execute(
                "ALTER TABLE memories ADD COLUMN assistant_reply TEXT NOT NULL DEFAULT ''"
            )
        for name, ddl in (
            ("session_id", "TEXT"),
            ("episode_id", "TEXT"),
            ("recorded_at", "TEXT"),
            ("source_role", "TEXT"),
            ("source_message_id", "TEXT"),
            ("valid_from", "TEXT"),
            ("valid_to", "TEXT"),
            ("status", "TEXT NOT NULL DEFAULT 'active'"),
            ("supersedes", "TEXT"),
            ("importance_adjustment", "REAL NOT NULL DEFAULT 0"),
        ):
            if name not in columns:
                self.conn.execute(f"ALTER TABLE memories ADD COLUMN {name} {ddl}")

    def __enter__(self) -> "SQLiteStore":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def close(self) -> None:
        self.conn.close()

    # ------------------------------------------------------------------ write
    def upsert(self, memory: MemoryItem) -> MemoryItem:
        embedding = (
            np.asarray(memory.embedding, dtype=np.float32).tobytes()
            if memory.embedding is not None
            else None
        )
        self.conn.execute(
            """
            INSERT INTO memories (
                id, agent_id, kind, content, assistant_reply,
                session_id, episode_id, recorded_at, source_role, source_message_id,
                valid_from, valid_to, status, supersedes,
                created_at, last_accessed_at,
                importance, importance_adjustment, gamma, t0_days, rehearsals, state, low_weight_streak,
                unfinished, scene, tags, affect, stance, source_ids, meta, pulses, embedding
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                assistant_reply=excluded.assistant_reply,
                session_id=excluded.session_id,
                episode_id=excluded.episode_id,
                recorded_at=excluded.recorded_at,
                source_role=excluded.source_role,
                source_message_id=excluded.source_message_id,
                last_accessed_at=excluded.last_accessed_at,
                importance=excluded.importance,
                importance_adjustment=excluded.importance_adjustment,
                gamma=excluded.gamma,
                t0_days=excluded.t0_days,
                rehearsals=excluded.rehearsals,
                state=excluded.state,
                low_weight_streak=excluded.low_weight_streak,
                unfinished=excluded.unfinished,
                scene=excluded.scene,
                tags=excluded.tags,
                affect=excluded.affect,
                stance=excluded.stance,
                source_ids=excluded.source_ids,
                meta=excluded.meta,
                pulses=excluded.pulses,
                embedding=excluded.embedding
            """,
            (
                memory.id,
                memory.agent_id,
                memory.kind.value,
                memory.content,
                memory.assistant_reply,
                memory.session_id,
                memory.episode_id,
                memory.recorded_at.isoformat() if memory.recorded_at else None,
                memory.source_role,
                memory.source_message_id,
                memory.valid_from.isoformat() if memory.valid_from else None,
                memory.valid_to.isoformat() if memory.valid_to else None,
                memory.status,
                memory.supersedes,
                memory.created_at.isoformat(),
                memory.last_accessed_at.isoformat(),
                memory.importance,
                memory.importance_adjustment,
                memory.gamma,
                memory.t0_days,
                memory.rehearsals,
                memory.state.value,
                memory.low_weight_streak,
                int(memory.unfinished),
                memory.scene,
                _json(memory.tags),
                memory.affect.model_dump_json(),
                _json(memory.stance),
                _json(memory.source_ids),
                _json(memory.meta),
                _json([p.model_dump(mode="json") for p in memory.pulses]),
                embedding,
            ),
        )
        self.conn.commit()
        return memory

    def upsert_many(self, memories: Iterable[MemoryItem]) -> None:
        for memory in memories:
            self.upsert(memory)

    # ------------------------------------------------------------------- read
    def get(self, memory_id: str) -> MemoryItem | None:
        row = self.conn.execute("SELECT * FROM memories WHERE id = ?", (memory_id,)).fetchone()
        return self._row_to_memory(row) if row else None

    def list_memories(self, agent_id: str | None = None, *, limit: int | None = None) -> list[MemoryItem]:
        sql = "SELECT * FROM memories"
        params: list[object] = []
        if agent_id is not None:
            sql += " WHERE agent_id = ?"
            params.append(agent_id)
        sql += " ORDER BY created_at ASC"
        if limit is not None:
            sql += " LIMIT ?"
            params.append(int(limit))
        rows = self.conn.execute(sql, params).fetchall()
        return [self._row_to_memory(row) for row in rows]

    def count(self, agent_id: str | None = None) -> int:
        if agent_id is None:
            row = self.conn.execute("SELECT COUNT(*) AS n FROM memories").fetchone()
        else:
            row = self.conn.execute(
                "SELECT COUNT(*) AS n FROM memories WHERE agent_id = ?", (agent_id,)
            ).fetchone()
        return int(row["n"])

    def invalidate(self, memory_id: str, *, at: datetime, supersedes: str | None = None) -> None:
        """Mark a memory as invalid without deleting its history."""

        self.conn.execute(
            "UPDATE memories SET status = 'invalid', valid_to = ?, supersedes = ? WHERE id = ?",
            (at.isoformat(), supersedes, memory_id),
        )
        self.conn.commit()

    def save_snapshot(
        self,
        *,
        snapshot_id: str,
        agent_id: str,
        ts_virtual: datetime,
        session_state_hash: str,
        payload: dict[str, object],
    ) -> None:
        self.conn.execute(
            """
            INSERT INTO snapshots (snapshot_id, agent_id, ts_virtual, session_state_hash, payload)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                snapshot_id,
                agent_id,
                ts_virtual.isoformat(),
                session_state_hash,
                _json(payload),
            ),
        )
        self.conn.commit()

    def get_snapshot(self, snapshot_id: str) -> dict[str, object] | None:
        row = self.conn.execute(
            "SELECT * FROM snapshots WHERE snapshot_id = ?", (snapshot_id,)
        ).fetchone()
        if row is None:
            return None
        return {
            "snapshot_id": row["snapshot_id"],
            "agent_id": row["agent_id"],
            "ts_virtual": row["ts_virtual"],
            "session_state_hash": row["session_state_hash"],
            "payload": json.loads(row["payload"]),
        }

    def list_snapshots(self, agent_id: str | None = None) -> list[dict[str, object]]:
        if agent_id is None:
            rows = self.conn.execute(
                "SELECT * FROM snapshots ORDER BY ts_virtual ASC"
            ).fetchall()
        else:
            rows = self.conn.execute(
                "SELECT * FROM snapshots WHERE agent_id = ? ORDER BY ts_virtual ASC",
                (agent_id,),
            ).fetchall()
        return [
            {
                "snapshot_id": row["snapshot_id"],
                "agent_id": row["agent_id"],
                "ts_virtual": row["ts_virtual"],
                "session_state_hash": row["session_state_hash"],
            }
            for row in rows
        ]

    def delete_agent(self, agent_id: str) -> None:
        self.conn.execute("DELETE FROM memories WHERE agent_id = ?", (agent_id,))
        self.conn.commit()

    def _row_to_memory(self, row: sqlite3.Row) -> MemoryItem:
        embedding = None
        if row["embedding"] is not None:
            embedding = np.frombuffer(row["embedding"], dtype=np.float32).tolist()
        pulses = [
            TracePulse.model_validate(item) for item in json.loads(row["pulses"] or "[]")
        ]
        return MemoryItem(
            id=row["id"],
            agent_id=row["agent_id"],
            kind=MemoryKind(row["kind"]),
            content=row["content"],
            assistant_reply=row["assistant_reply"] or "",
            session_id=row["session_id"],
            episode_id=row["episode_id"],
            recorded_at=datetime.fromisoformat(row["recorded_at"]) if row["recorded_at"] else None,
            source_role=row["source_role"],
            source_message_id=row["source_message_id"],
            valid_from=datetime.fromisoformat(row["valid_from"]) if row["valid_from"] else None,
            valid_to=datetime.fromisoformat(row["valid_to"]) if row["valid_to"] else None,
            status=row["status"] or "active",
            supersedes=row["supersedes"] or None,
            created_at=datetime.fromisoformat(row["created_at"]),
            last_accessed_at=datetime.fromisoformat(row["last_accessed_at"]),
            importance=float(row["importance"]),
            importance_adjustment=float(row["importance_adjustment"] or 0.0),
            gamma=float(row["gamma"]),
            t0_days=float(row["t0_days"]),
            rehearsals=int(row["rehearsals"]),
            state=MemoryState(row["state"]),
            low_weight_streak=int(row["low_weight_streak"]),
            unfinished=bool(row["unfinished"]),
            scene=row["scene"],
            tags=json.loads(row["tags"] or "[]"),
            affect=Affect.model_validate_json(row["affect"]),
            stance=json.loads(row["stance"] or "{}"),
            source_ids=json.loads(row["source_ids"] or "[]"),
            meta=json.loads(row["meta"] or "{}"),
            pulses=pulses,
            embedding=embedding,
        )
