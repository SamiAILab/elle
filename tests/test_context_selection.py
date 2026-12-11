"""Offline tests for bounded contextual evidence word selection."""

import unittest

from backend.services.context_evidence import ContextEvidenceCollector


class FakeNDS:
    def __init__(self, missing=()):
        self.calls = []
        self.missing = set(missing)

    def analyze(self, word, language="sme"):
        self.calls.append(word)

        return {
            "analyses": [] if word in self.missing else [
                {
                    "lemma": word.lower(),
                    "tags": ["N"]
                }
            ]
        }


class FakeDivvun:
    def __init__(self, errors=()):
        self.calls = []
        self.errors = errors

    def check(self, text, language="sme"):
        self.calls.append(text)
        annotations = []

        for word in self.errors:
            start = text.index(word)

            annotations.append({
                "type": "grammar",
                "from": start,
                "to": start + len(word),
                "original": word,
                "code": "test",
                "message": "Test",
                "suggestions": [word + "X"]
            })

        return {
            "text": text,
            "annotations": annotations
        }


class SelectionTests(unittest.TestCase):
    def setUp(self):
        self.text = "Okte guokte golbma njeallje vihtta guhtta čieža gávcci."
        self.nds = FakeNDS()
        self.divvun = FakeDivvun()

        self.collector = ContextEvidenceCollector(
            nds=self.nds,
            divvun=self.divvun
        )

    def test_longer_text_samples_four_instead_of_rejecting(self):
        result = self.collector.collect(self.text)

        self.assertEqual(
            self.nds.calls,
            ["Okte", "golbma", "guhtta", "gávcci"]
        )
        self.assertEqual(len(result["morphology"]), 4)

    def test_divvun_findings_have_priority_even_if_not_spread(self):
        self.divvun.errors = ["njeallje"]

        result = self.collector.collect(
            self.text,
            include_nds=True,
            include_divvun=True
        )

        self.assertIn("njeallje", self.nds.calls)
        self.assertEqual(len(self.nds.calls), 4)
        self.assertEqual(result["grammar"]["status"], "completed")

    def test_focus_words_override_automatic(self):
        self.divvun.errors = ["njeallje"]

        self.collector.collect(
            self.text,
            focus_words=["guokte"],
            include_divvun=True
        )

        self.assertEqual(self.nds.calls, ["guokte"])

    def test_too_many_focus_words_stop_before_calls(self):
        with self.assertRaises(ValueError):
            self.collector.collect(
                self.text,
                focus_words=[
                    "Okte",
                    "guokte",
                    "golbma",
                    "njeallje",
                    "vihtta"
                ],
                include_divvun=True
            )

        self.assertEqual(self.nds.calls, [])
        self.assertEqual(self.divvun.calls, [])

    def test_no_grammar_mode_uses_samples(self):
        self.collector.collect(
            self.text,
            include_divvun=True
        )

        self.assertEqual(len(self.nds.calls), 4)
        self.assertEqual(len(self.divvun.calls), 1)

    def test_divvun_only_not_limited_to_four_words(self):
        result = self.collector.collect(
            self.text,
            include_nds=False,
            include_divvun=True
        )

        self.assertEqual(result["grammar"]["annotations"], [])
        self.assertEqual(self.nds.calls, [])

    def test_short_sentence_all_words_unchanged(self):
        self.collector.collect("Mun hálan davvisámegielba.")

        self.assertEqual(
            self.nds.calls,
            ["Mun", "hálan", "davvisámegielba"]
        )

    def test_missing_nds_analysis_is_not_invented(self):
        self.nds.missing.add("golbma")

        result = self.collector.collect(self.text)

        self.assertNotIn(
            "golbma",
            [item["word"] for item in result["morphology"]]
        )
        self.assertIn("golbma", self.nds.calls)

    def test_duplicate_words_are_not_rechecked(self):
        self.collector.collect("Mun mun dál Mun dál.")

        self.assertEqual(self.nds.calls, ["Mun", "dál"])

    def test_multiword_annotation_prioritizes_both_original_tokens(self):
        self.divvun.errors = ["guokte golbma"]

        self.collector.collect(
            self.text,
            include_divvun=True
        )

        self.assertIn("guokte", self.nds.calls)
        self.assertIn("golbma", self.nds.calls)


if __name__ == "__main__":
    unittest.main()