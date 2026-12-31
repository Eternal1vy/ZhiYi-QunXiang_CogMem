"""Export a generated corpus for both automated analysis and human review."""

from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

from .models import CorpusRecord


def _score_rows(record: CorpusRecord) -> dict[str, Any]:
    a = record.annotation
    s = record.scenario
    e = record.embedding_similarity
    return {
        "id": s.id,
        "domain": s.domain,
        "title": s.title,
        "target_valence": a.target.valence,
        "target_arousal": a.target.arousal,
        "target_uncertainty": a.target.uncertainty,
        "target_importance": a.target.importance,
        "target_self_relevance": a.target.self_relevance,
        "target_prediction_error": a.target.prediction_error,
        "positive_valence": a.positive.valence,
        "positive_arousal": a.positive.arousal,
        "cue_target_similarity": a.cue.target_similarity,
        "cue_competitor_similarity": a.cue.competitor_similarity,
        "cue_strength": a.cue.strength,
        "cue_scene_congruence": a.cue.scene_congruence,
        "quality_coherence": a.quality.narrative_coherence,
        "quality_plausibility": a.quality.psychological_plausibility,
        "quality_distinctiveness": a.quality.distinctiveness,
        "embedding_target_cue": e.get("target_cue", ""),
        "embedding_positive_cue": e.get("positive_cue", ""),
        "flags": " | ".join(a.flags),
    }


def _review_row(record: CorpusRecord) -> dict[str, Any]:
    s = record.scenario
    return {
        "id": s.id,
        "domain": s.domain,
        "title": s.title,
        "target_text": s.target.text,
        "positive_text": s.positive.text,
        "cue_text": s.cue.text,
        "control_text": s.control.text,
        "llm_target_valence": record.annotation.target.valence,
        "llm_target_arousal": record.annotation.target.arousal,
        "llm_target_importance": record.annotation.target.importance,
        "llm_target_self_relevance": record.annotation.target.self_relevance,
        "llm_positive_valence": record.annotation.positive.valence,
        "llm_cue_target_similarity": record.annotation.cue.target_similarity,
        "llm_cue_competitor_similarity": record.annotation.cue.competitor_similarity,
        "llm_cue_strength": record.annotation.cue.strength,
        "llm_flags": " | ".join(record.audit_flags),
        "human_target_valence": "",
        "human_target_arousal": "",
        "human_target_importance": "",
        "human_target_self_relevance": "",
        "human_positive_valence": "",
        "human_cue_target_similarity": "",
        "human_cue_competitor_similarity": "",
        "human_cue_strength": "",
        "human_narrative_coherence": "",
        "human_alignment_ok": "",
        "human_confidence": "",
        "human_notes": "",
    }


def _review_md(records: Sequence[CorpusRecord], manifest: dict[str, Any]) -> str:
    lines = [
        "# Scenario corpus：人工复核表",
        "",
        f"- 生成模型：`{manifest['models']['generation']}`",
        f"- 标注模型：`{manifest['models']['annotation']}`",
        f"- prompt version：`{manifest['prompt_version']}`",
        f"- 场景数：{manifest['count']}",
        f"- 生成时间：{manifest['created_at']}",
        "",
        "## 复核方法",
        "",
        "对每个场景独立阅读 target / positive / cue，不看 LLM 分数先给 0-1 分，再与 LLM 分数对照。",
        "重点检查：",
        "1. target 是否足够负性、具体、与自我相关；",
        "2. positive 是否与 target 同场景/同主题，但语义上仍可能竞争；",
        "3. cue 是否足够弱，不能直接点出 target；",
        "4. LLM 的 valence/importance/similarity 是否与文本直觉一致；",
        "5. 是否有套路化、说教、伦理或真实人物风险。",
        "",
        "---",
        "",
    ]
    for record in records:
        s = record.scenario
        a = record.annotation
        e = record.embedding_similarity
        lines.extend(
            [
                f"## {s.id} — {s.title}",
                "",
                f"- domain：`{s.domain}`",
                f"- protagonist：{s.protagonist}",
                f"- setting：{s.setting}",
                f"- summary：{s.summary}",
                "",
                f"**Target (Day 1, scene={s.target.scene})**  ",
                s.target.text,
                "",
                f"**Positive competitor (Day 10, scene={s.positive.scene})**  ",
                s.positive.text,
                "",
                f"**Weak cue (Day 12, scene={s.cue.scene})**  ",
                s.cue.text,
                "",
                f"**Control (Day 12, scene={s.control.scene})**  ",
                s.control.text,
                "",
                "### LLM annotation",
                "",
                "| 指标 | LLM |",
                "|---|---:|",
                f"| target valence | {a.target.valence:+.2f} |",
                f"| target arousal | {a.target.arousal:.2f} |",
                f"| target uncertainty | {a.target.uncertainty:.2f} |",
                f"| target importance | {a.target.importance:.2f} |",
                f"| target self-relevance | {a.target.self_relevance:.2f} |",
                f"| target prediction error | {a.target.prediction_error:.2f} |",
                f"| positive valence | {a.positive.valence:+.2f} |",
                f"| cue target similarity | {a.cue.target_similarity:.2f} |",
                f"| cue competitor similarity | {a.cue.competitor_similarity:.2f} |",
                f"| cue strength | {a.cue.strength:.2f} |",
                f"| cue scene congruence | {a.cue.scene_congruence:.2f} |",
                f"| narrative coherence | {a.quality.narrative_coherence:.2f} |",
                f"| psychological plausibility | {a.quality.psychological_plausibility:.2f} |",
                f"| distinctiveness | {a.quality.distinctiveness:.2f} |",
                "",
            ]
        )
        if e:
            lines.extend(
                [
                    "Embedding checks (Qwen): "
                    f"target-cue={e.get('target_cue', 0):.3f}, "
                    f"positive-cue={e.get('positive_cue', 0):.3f}, "
                    f"target-control={e.get('target_control', 0):.3f}",
                    "",
                ]
            )
        lines.extend(
            [
                f"**LLM rationale**：{a.rationale}",
                "",
                f"**Flags**：{', '.join(record.audit_flags) if record.audit_flags else 'none'}",
                "",
                "### Human review",
                "",
                "- [ ] target valence：____（-1..1）",
                "- [ ] target arousal：____（0..1）",
                "- [ ] target importance：____（0..1）",
                "- [ ] target self-relevance：____（0..1）",
                "- [ ] positive valence：____（-1..1）",
                "- [ ] cue-target similarity：____（0..1）",
                "- [ ] cue-competitor similarity：____（0..1）",
                "- [ ] cue strength：____（0..1）",
                "- [ ] narrative coherence：____（0..1）",
                "- [ ] alignment OK?  Y / N / HOLD",
                "- [ ] confidence：高 / 中 / 低",
                "- notes：",
                "",
                "---",
                "",
            ]
        )
    return "\n".join(lines)


def export_corpus(
    records: Sequence[CorpusRecord],
    out_dir: str | Path,
    *,
    manifest: dict[str, Any] | None = None,
) -> dict[str, Any]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    if manifest is None:
        manifest = {
            "models": {
                "generation": records[0].provenance.get("generation_model", "unknown") if records else "unknown",
                "annotation": records[0].provenance.get("annotation_model", "unknown") if records else "unknown",
            },
            "prompt_version": records[0].provenance.get("prompt_version", "unknown") if records else "unknown",
            "count": len(records),
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
    manifest = {**manifest, "count": len(records)}
    manifest.setdefault(
        "embedding_backend",
        records[0].provenance.get("embedding_backend", "none") if records else "none",
    )
    manifest.setdefault(
        "embedding_dim",
        records[0].provenance.get("embedding_dim", "0") if records else "0",
    )
    (out / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    payload = [record.model_dump(mode="json") for record in records]
    (out / "scenarios.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    with (out / "scenarios.jsonl").open("w", encoding="utf-8") as fh:
        for record in payload:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")

    score_rows = [_score_rows(record) for record in records]
    if score_rows:
        with (out / "llm_scores.csv").open("w", encoding="utf-8-sig", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(score_rows[0]))
            writer.writeheader()
            writer.writerows(score_rows)
    review_rows = [_review_row(record) for record in records]
    if review_rows:
        with (out / "review.csv").open("w", encoding="utf-8-sig", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(review_rows[0]))
            writer.writeheader()
            writer.writerows(review_rows)
    (out / "review.md").write_text(_review_md(records, manifest), encoding="utf-8")

    # A tiny machine-readable index for downstream experiment code.
    (out / "index.json").write_text(
        json.dumps(
            [
                {
                    "id": record.scenario.id,
                    "domain": record.scenario.domain,
                    "jsonl": "scenarios.jsonl",
                    "target_flags": record.audit_flags,
                }
                for record in records
            ],
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    return manifest
