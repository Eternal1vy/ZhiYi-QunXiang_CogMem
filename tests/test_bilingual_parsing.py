from __future__ import annotations

import unittest

from cogmem.memory.peak_end import infer_affect, stance_from_text, tags_from_text


class BilingualParsingTests(unittest.TestCase):
    def test_chinese_behaviour_unchanged(self) -> None:
        self.assertEqual(
            round(infer_affect("今天例会上我的方案被否决了。").valence, 4), -0.5305
        )
        self.assertEqual(
            stance_from_text("你被最信任的人背叛了。"),
            {"world_benevolent": -0.6878, "people_trustworthy": -0.9487},
        )

    def test_english_belief_evidence(self) -> None:
        stance = stance_from_text("I trusted my colleague but she lied to me.")
        self.assertIn("people_trustworthy", stance)
        self.assertLess(stance["people_trustworthy"], 0.0)

    def test_english_negation(self) -> None:
        stance = stance_from_text("I don't trust him anymore.")
        self.assertIn("people_trustworthy", stance)
        self.assertLess(stance["people_trustworthy"], 0.0)

    def test_transcript_uses_user_turns_only(self) -> None:
        text = "user: I don't trust him.\nassistant: I'm so happy to help!"
        affect = infer_affect(text)
        self.assertLess(affect.valence, 0.0)
        self.assertFalse(any(tag == "happy" for tag in tags_from_text(text)))
        self.assertLess(stance_from_text(text)["people_trustworthy"], 0.0)


if __name__ == "__main__":
    unittest.main()
