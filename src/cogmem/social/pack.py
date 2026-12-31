"""Scenario packs: every story-specific datum lives in a pack JSON, the kernel stays generic.

A pack bundles what used to be hardcoded for the smartwatch scenario:

- groups / outlets (population, trust matrix, colours, institution group)
- the behaviour rule (who can switch behaviour, risk weights, what the switch blocks)
- copy (template lines for public posts and private forwards, SDQC rules)
- event streams (repeated coverage, multi-source alternation, outlet publishes)
- ignition presets and per-event overrides of the frozen fact script
- editable knobs (sandbox parameters), director rules, LLM voice prompt and UI labels

Layout on disk::

    scenarios/packs/<pack_id>.json      # the pack
    scenarios/<script>.json             # the frozen fact script it references (script_file)

``load_pack()`` accepts a pack id, a path or an already loaded ``Pack``.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from ..types import Affect
from .society import BehaviorRule, CopyPack, GroupSpec, MediaOutlet

ROOT = Path(__file__).resolve().parents[3]
PACKS_DIR = ROOT / "scenarios" / "packs"
DEFAULT_PACK = "smartwatch_privacy"

_GROUP_FIELDS = (
    "group_id", "label", "role", "count", "reach", "credibility", "voice", "privacy_concern",
    "initial_belief", "initial_behavior", "trust", "color", "belief_sd", "affect_sd", "trust_sd",
    "privacy_sd", "behavior_threshold", "peer_pressure", "within_degree", "between_degree",
    "institution",
)


@dataclass(frozen=True)
class StreamDef:
    """One scripted publication stream.

    type "repeat"    re-sends the scenario event ``source_event`` on rounds 2..k (k = option
                     ``rounds_key``), optionally with overridden credibility (``credibility_key``)
    type "publish"   publishes ``text`` through ``outlet_id``; only fires when named in an
                     alternate stream's ``members``
    type "alternate" every round 2..k (k = option ``rounds_key``) fires ``members[round % len]``
    """

    stream_id: str
    type: str
    label: str = ""
    cred_label: str = ""
    note: str = ""
    rounds_key: str | None = None
    credibility_key: str | None = None
    source_event: str | None = None
    outlet_id: str | None = None
    text: str | None = None
    stance: float = 0.0
    credibility_default: float | None = None
    kind: str = "media"
    sdqc: str | None = None
    members: tuple[str, ...] = ()


@dataclass(frozen=True)
class VoiceSpec:
    """LLM voice prompt data: system prompt, group personas, glosses, hints and lint words."""

    prompt_version: str = ""
    system: str = ""
    group_profiles: dict[str, dict] = field(default_factory=dict)
    sdqc_desc: dict[str, str] = field(default_factory=dict)
    trust_subject: str = ""
    trust_gloss: tuple[str, str, str] = ("", "", "")
    behavior_lines: dict[str, dict[str, str]] = field(default_factory=dict)
    comment_hint: str = ""
    rumor_hint: str = ""
    max_chars: int = 34
    max_cjk: int = 28
    lint: dict = field(default_factory=dict)


@dataclass(frozen=True)
class Pack:
    pack_id: str
    path: Path
    script: dict
    groups: tuple[GroupSpec, ...]
    outlets: tuple[MediaOutlet, ...]
    behavior: BehaviorRule | None
    copy: CopyPack
    streams: tuple[StreamDef, ...]
    ignition: dict[str, dict]
    event_overrides: dict[str, dict]
    knobs: dict[str, dict]
    director: dict
    voice: VoiceSpec
    labels: dict
    title: str = ""
    version: int = 1

    # ---- lookups ---------------------------------------------------------------------------
    def stream(self, stream_id: str) -> StreamDef | None:
        for s in self.streams:
            if s.stream_id == stream_id:
                return s
        return None

    def event(self, event_id: str) -> dict | None:
        for e in self.script.get("events", []):
            if e.get("id") == event_id:
                return e
        return None

    def event_ids(self) -> list[str]:
        return [str(e["id"]) for e in self.script.get("events", [])]

    @property
    def institution_group(self) -> GroupSpec | None:
        for g in self.groups:
            if g.institution:
                return g
        return None

    @property
    def institution_group_id(self) -> str:
        g = self.institution_group
        return g.group_id if g is not None else ""

    @property
    def institution_role(self) -> str:
        g = self.institution_group
        return g.role if g is not None else ""

    def cred_keys(self) -> dict[str, str]:
        """scenario event id -> knob key overriding its media credibility."""
        out: dict[str, str] = {}
        for s in self.streams:
            if s.type == "repeat" and s.source_event and s.credibility_key:
                out[s.source_event] = s.credibility_key
        return out

    def knob_defaults(self) -> dict:
        return {k: v.get("default") for k, v in self.knobs.items()}


def _group_from_dict(d: dict) -> GroupSpec:
    kw = {k: d[k] for k in _GROUP_FIELDS if k in d}
    for req in ("group_id", "label"):
        if req not in kw:
            raise KeyError(f"pack group missing {req!r}: {d!r}")
    aff = d.get("initial_affect") or {}
    kw["initial_affect"] = Affect(
        valence=float(aff.get("valence", 0.0)),
        arousal=float(aff.get("arousal", 0.0)),
        uncertainty=float(aff.get("uncertainty", 0.0)),
    )
    if "trust" in kw:
        kw["trust"] = {str(k): float(v) for k, v in kw["trust"].items()}
    return GroupSpec(**kw)


def _outlet_from_dict(d: dict) -> MediaOutlet:
    return MediaOutlet(
        outlet_id=str(d["outlet_id"]),
        label=str(d.get("label", d["outlet_id"])),
        kind=str(d.get("kind", "media")),
        reach=float(d.get("reach", 0.5)),
        credibility=float(d.get("credibility", 0.5)),
    )


def _behavior_from_dict(d: dict | None) -> BehaviorRule | None:
    if not d:
        return None
    default = BehaviorRule(role=str(d["role"]), triggered=str(d["triggered"]))
    return BehaviorRule(
        role=str(d["role"]),
        triggered=str(d["triggered"]),
        weights={k: float(v) for k, v in (d.get("weights") or default.weights).items()},
        trust_drift=float(d.get("trust_drift", default.trust_drift)),
        blocks=tuple(d.get("blocks", default.blocks)),
    )


def _copy_from_dict(d: dict | None) -> CopyPack:
    if not d:
        return CopyPack()
    kw: dict = {}
    if "templates" in d:
        kw["templates"] = {str(k): str(v) for k, v in d["templates"].items()}
    if "forward_text" in d:
        kw["forward_text"] = str(d["forward_text"])
    if "forward_credibility" in d:
        kw["forward_credibility"] = float(d["forward_credibility"])
    if "role_gate" in d:
        kw["role_gate"] = {str(k): float(v) for k, v in d["role_gate"].items()}
    if "default_gate" in d:
        kw["default_gate"] = float(d["default_gate"])
    sd = d.get("sdqc") or {}
    for key_json, key_py in (
        ("trust_low", "sdqc_trust_low"), ("belief_high", "sdqc_belief_high"),
        ("trust_high", "sdqc_trust_high"), ("belief_low", "sdqc_belief_low"),
        ("uncertainty_high", "sdqc_uncertainty_high"),
    ):
        if key_json in sd:
            kw[key_py] = float(sd[key_json])
    return CopyPack(**kw)


def _stream_from_dict(d: dict) -> StreamDef:
    return StreamDef(
        stream_id=str(d["stream_id"]),
        type=str(d["type"]),
        label=str(d.get("label", "")),
        cred_label=str(d.get("cred_label", "")),
        note=str(d.get("note", "")),
        rounds_key=d.get("rounds_key"),
        credibility_key=d.get("credibility_key"),
        source_event=d.get("source_event"),
        outlet_id=d.get("outlet_id"),
        text=d.get("text"),
        stance=float(d.get("stance", 0.0)),
        credibility_default=(None if d.get("credibility_default") is None else float(d["credibility_default"])),
        kind=str(d.get("kind", "media")),
        sdqc=d.get("sdqc"),
        members=tuple(d.get("members") or ()),
    )


def _voice_from_dict(d: dict | None) -> VoiceSpec:
    if not d:
        return VoiceSpec()
    tg = d.get("trust_gloss") or {}
    if isinstance(tg, dict):
        trust_gloss = (str(tg.get("high", "")), str(tg.get("mid", "")), str(tg.get("low", "")))
    else:
        vals = tuple(str(x) for x in tg) + ("", "", "")
        trust_gloss = (vals[0], vals[1], vals[2])
    return VoiceSpec(
        prompt_version=str(d.get("prompt_version", "")),
        system=str(d.get("system", "")),
        group_profiles=dict(d.get("group_profiles") or {}),
        sdqc_desc={str(k): str(v) for k, v in (d.get("sdqc_desc") or {}).items()},
        trust_subject=str(d.get("trust_subject", "")),
        trust_gloss=trust_gloss,
        behavior_lines={str(k): {str(kk): str(vv) for kk, vv in v.items()}
                        for k, v in (d.get("behavior_lines") or {}).items()},
        comment_hint=str(d.get("comment_hint", "")),
        rumor_hint=str(d.get("rumor_hint", "")),
        max_chars=int(d.get("max_chars", 34)),
        max_cjk=int(d.get("max_cjk", 28)),
        lint=dict(d.get("lint") or {}),
    )


@lru_cache(maxsize=None)
def _load_cached(path_str: str) -> Pack:
    path = Path(path_str)
    raw = json.loads(path.read_text(encoding="utf-8"))
    script_ref = raw.get("script_file")
    if script_ref:
        script_path = (path.parent / script_ref).resolve()
        script = json.loads(script_path.read_text(encoding="utf-8"))
    else:
        script = raw.get("script") or {}
    return Pack(
        pack_id=str(raw.get("pack_id") or path.stem),
        title=str(raw.get("title", "")),
        version=int(raw.get("pack_version", 1)),
        path=path,
        script=script,
        groups=tuple(_group_from_dict(g) for g in raw.get("groups", [])),
        outlets=tuple(_outlet_from_dict(o) for o in raw.get("outlets", [])),
        behavior=_behavior_from_dict(raw.get("behavior")),
        copy=_copy_from_dict(raw.get("copy")),
        streams=tuple(_stream_from_dict(s) for s in raw.get("streams", [])),
        ignition=dict(raw.get("ignition") or {}),
        event_overrides=dict(raw.get("event_overrides") or {}),
        knobs=dict(raw.get("knobs") or {}),
        director=dict(raw.get("director") or {}),
        voice=_voice_from_dict(raw.get("voice")),
        labels=dict(raw.get("labels") or {}),
    )


def load_pack(spec: str | Path | Pack | None = None) -> Pack:
    """Load a scenario pack by id (``scenarios/packs/<id>.json``), by path, or pass one through."""
    if isinstance(spec, Pack):
        return spec
    if spec is None or spec == "":
        spec = DEFAULT_PACK
    raw_path = Path(spec)
    if raw_path.suffix == ".json":
        path = raw_path if raw_path.exists() else PACKS_DIR / raw_path.name
    else:
        path = PACKS_DIR / f"{spec}.json"
    if not path.exists():
        known = sorted(p.stem for p in PACKS_DIR.glob("*.json")) if PACKS_DIR.is_dir() else []
        raise FileNotFoundError(f"scenario pack {spec!r} not found ({path}); packs: {known}")
    return _load_cached(str(path.resolve()))


def pack_for_scenario(data: dict) -> Pack:
    """The pack a scenario JSON was exported from (meta.packId, default pack if absent)."""
    meta = data.get("meta") or {}
    return load_pack(meta.get("packId") or DEFAULT_PACK)
