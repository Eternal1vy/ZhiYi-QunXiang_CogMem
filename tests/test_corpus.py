from __future__ import annotations

import csv
import tempfile
import unittest
from pathlib import Path

from cogmem.corpus.convert import to_scenario
from cogmem.corpus.export import export_corpus
from cogmem.corpus.models import (
    AffectAnnotation,
    CorpusEvent,
    CorpusRecord,
    CueAnnotation,
    GeneratedScenario,
    QualityAnnotation,
    ScenarioAnnotation,
)


def event(day: int, text: str, scene: str = "办公室") -> CorpusEvent:
    return CorpusEvent(day=day, text=text, scene=scene, tags=["测试", "场景"])


def scenario() -> GeneratedScenario:
    return GeneratedScenario(
        id="scn_test_00",
        domain="workplace",
        title="测试标题",
        protagonist="测试人物",
        setting="测试背景",
        summary="测试摘要",
        target=event(1, "主管当众否决了我的方案，我耳朵发烫。"),
        rehearsal=event(5, "看到旧会议记录，我停了一下。"),
        unfinished=event(9, "新方案还没有开头。"),
        positive=event(10, "主管夸了新方案，还让我牵头。"),
        fillers=[
            event(2, "早高峰挤地铁，差点迟到。"),
            event(3, "午饭吃了面，味道一般。"),
            event(4, "下午修改表格，发现公式错了。"),
            event(6, "朋友发来一个搞笑视频。"),
            event(7, "下雨，回家路上买了草莓。"),
            event(8, "晚上把房间收拾了一遍。"),
        ],
        cue=event(12, "例会的投影仪亮起，我停了一下。"),
        control=event(12, "快递柜提示音响了两下。", "小区"),
    )


def annotation() -> ScenarioAnnotation:
    affect = AffectAnnotation(
        valence=-0.5, arousal=0.6, uncertainty=0.5, importance=0.7, self_relevance=0.7,
        prediction_error=0.5,
    )
    positive = affect.model_copy(update={"valence": 0.6, "arousal": 0.4})
    cue = CueAnnotation(
        target_similarity=0.5, competitor_similarity=0.6, strength=0.4, scene_congruence=0.8
    )
    quality = QualityAnnotation(
        narrative_coherence=0.8, psychological_plausibility=0.8, distinctiveness=0.7,
        ethical_safety=1.0,
    )
    return ScenarioAnnotation(
        description="测试描述",
        target=affect,
        rehearsal=affect.model_copy(update={"valence": -0.1, "importance": 0.2}),
        unfinished=affect.model_copy(update={"valence": -0.2, "importance": 0.4}),
        positive=positive,
        cue=cue,
        belief_impact={"people_trustworthy": -0.5},
        quality=quality,
        flags=[],
        rationale="测试理由",
    )


class CorpusTests(unittest.TestCase):
    def test_conversion_to_runtime_scenario(self):
        record = CorpusRecord(scenario=scenario(), annotation=annotation())
        runtime = to_scenario(record)
        self.assertEqual(len(runtime.history), 10)
        self.assertEqual(runtime.cue.offset_days, 12)
        self.assertEqual(runtime.history[0].text, "主管当众否决了我的方案，我耳朵发烫。")

    def test_invalid_filler_day_is_rejected(self):
        data = scenario().model_dump()
        data["fillers"][0]["day"] = 11
        with self.assertRaises(Exception):
            GeneratedScenario.model_validate(data)

    def test_export_writes_human_review_sheet(self):
        record = CorpusRecord(scenario=scenario(), annotation=annotation())
        with tempfile.TemporaryDirectory() as tmp:
            export_corpus([record], Path(tmp), manifest={"models": {"generation": "test", "annotation": "test"}, "prompt_version": "test", "count": 1, "created_at": "now"})
            self.assertTrue((Path(tmp) / "review.md").exists())
            with (Path(tmp) / "review.csv").open(encoding="utf-8-sig") as fh:
                rows = list(csv.DictReader(fh))
            self.assertEqual(rows[0]["human_alignment_ok"], "")
            self.assertEqual(rows[0]["id"], "scn_test_00")


if __name__ == "__main__":
    unittest.main()
