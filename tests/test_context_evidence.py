"""Offline tests: no external NDS or Gemini requests."""

import unittest

from backend.providers.nds import NDSServiceError
from backend.services.context_evidence import ContextEvidenceCollector, EvidenceCollectionError


class FakeNDS:
    def __init__(self, responses=None, error=None):
        self.responses = responses or {}
        self.error = error
        self.calls = []

    def analyze(self, word, language="sme"):
        self.calls.append((word, language))

        if self.error:
            raise self.error

        return self.responses.get(word, {"analyses": []})


class ContextEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.nds = FakeNDS({
            "davvisámegielba": {
                "word": "davvisámegielba",
                "provider": "nds",
                "analyses": [
                    {
                        "lemma": "davvisámegiel",
                        "tags": ["A", "Attr", "Foc/ba"],
                        "raw": "davvisámegiel A Attr Foc/ba"
                    }
                ],
                "metadata": {"tag_message": "other data"}
            }
        })

        self.collector = ContextEvidenceCollector(nds=self.nds)
        self.text = "Mun hálan davvisámegielba."

    def test_focus_word_returns_compatible_evidence_without_other_fields(self):
        evidence = self.collector.collect(
            self.text,
            focus_words=["davvisámegielba"]
        )

        self.assertEqual(evidence, {
            "morphology": [
                {
                    "word": "davvisámegielba",
                    "provider": "nds",
                    "analyses": [
                        {
                            "lemma": "davvisámegiel",
                            "tags": ["A", "Attr", "Foc/ba"]
                        }
                    ]
                }
            ]
        })

        self.assertEqual(self.nds.calls, [("davvisámegielba", "sme")])

    def test_default_collects_only_words_in_sentence(self):
        evidence = self.collector.collect(self.text)

        self.assertEqual(self.nds.calls, [
            ("Mun", "sme"),
            ("hálan", "sme"),
            ("davvisámegielba", "sme")
        ])

        self.assertEqual(len(evidence["morphology"]), 1)

    def test_duplicate_words_are_looked_up_once(self):
        self.collector.collect("Mun mun davvisámegielba.")

        self.assertEqual(self.nds.calls, [
            ("Mun", "sme"),
            ("davvisámegielba", "sme")
        ])

    def test_cannot_submit_candidate_outside_sentence(self):
        with self.assertRaises(ValueError):
            self.collector.collect(
                self.text,
                focus_words=["davvisámegiela"]
            )

        self.assertEqual(self.nds.calls, [])

    def test_more_than_four_words_are_sampled(self):
        self.collector.collect("Okte guokte golbma njeallje vihtta.")

        self.assertEqual(self.nds.calls, [
            ("Okte", "sme"),
            ("guokte", "sme"),
            ("njeallje", "sme"),
            ("vihtta", "sme")
        ])

    def test_no_analysis_returns_none(self):
        self.assertIsNone(self.collector.collect("Mun hálan."))

    def test_upstream_failure_is_not_silently_ignored(self):
        self.nds.error = NDSServiceError("down")

        with self.assertRaises(EvidenceCollectionError):
            self.collector.collect(
                self.text,
                focus_words=["davvisámegielba"]
            )

    def test_invalid_upstream_analysis_rejected(self):
        self.nds.responses["davvisámegielba"] = {
            "analyses": [
                {
                    "lemma": None,
                    "tags": []
                }
            ]
        }

        with self.assertRaises(EvidenceCollectionError):
            self.collector.collect(
                self.text,
                focus_words=["davvisámegielba"]
            )

    def test_unsupported_language_rejected_before_network(self):
        with self.assertRaises(ValueError):
            self.collector.collect(self.text, language="eng")

        self.assertEqual(self.nds.calls, [])


if __name__ == "__main__":
    unittest.main()