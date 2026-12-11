"""Offline orchestration tests; no Gemini, NDS or Divvun network requests."""

import unittest

from backend.services.context_review import ContextReviewService, ContextReviewError
from backend.services.context_evidence import EvidenceCollectionError


TEXT = "Mun hálan davvisámegielba."

MORPHOLOGY = [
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

GRAMMAR = {
    "provider": "divvun",
    "status": "completed",
    "annotations": []
}


class FakeCollector:
    def __init__(self, evidence=None, error=None):
        self.evidence = evidence
        self.error = error
        self.calls = []

    def collect(self, text, **kwargs):
        self.calls.append((text, kwargs))

        if self.error:
            raise self.error

        return self.evidence


class FakeGemini:
    def __init__(self, error=None):
        self.calls = []
        self.error = error

    def review(self, text, language="sme", evidence=None):
        self.calls.append((text, language, evidence))

        if self.error:
            raise self.error

        return {
            "provider": "gemini",
            "language": language,
            "issues": []
        }


class ContextReviewTests(unittest.TestCase):
    def setUp(self):
        self.collector = FakeCollector({
            "morphology": MORPHOLOGY,
            "grammar": GRAMMAR
        })

        self.gemini = FakeGemini()

        self.service = ContextReviewService(
            collector=self.collector,
            gemini=self.gemini
        )

    def test_gemini_only_does_not_call_collector(self):
        result = self.service.review(TEXT, mode="gemini")

        self.assertEqual(self.collector.calls, [])
        self.assertEqual(self.gemini.calls, [(TEXT, "sme", None)])
        self.assertIsNone(result["evidence_summary"]["divvun_findings"])

    def test_nds_only(self):
        self.collector.evidence = {"morphology": MORPHOLOGY}

        result = self.service.review(
            TEXT,
            mode="nds",
            focus_words=["davvisámegielba"]
        )

        self.assertTrue(self.collector.calls[0][1]["include_nds"])
        self.assertFalse(self.collector.calls[0][1]["include_divvun"])
        self.assertEqual(
            result["evidence_summary"]["nds_words"],
            ["davvisámegielba"]
        )

    def test_empty_divvun_result_is_completed_check(self):
        self.collector.evidence = {"grammar": GRAMMAR}

        result = self.service.review(TEXT, mode="divvun")

        self.assertEqual(result["evidence_summary"]["divvun_findings"], 0)
        self.assertTrue(result["evidence_summary"]["divvun_checked"])
        self.assertEqual(self.gemini.calls[0][2], {"grammar": GRAMMAR})

    def test_combined_passes_both_sources(self):
        result = self.service.review(TEXT, mode="combined")

        self.assertEqual(self.gemini.calls[0][2], self.collector.evidence)
        self.assertTrue(self.collector.calls[0][1]["include_nds"])
        self.assertTrue(self.collector.calls[0][1]["include_divvun"])
        self.assertEqual(result["evidence_summary"]["divvun_findings"], 0)

    def test_bad_mode_fails_without_requests(self):
        with self.assertRaises(ValueError):
            self.service.review(TEXT, mode="unknown")

        self.assertEqual(self.collector.calls, [])
        self.assertEqual(self.gemini.calls, [])

    def test_focus_words_require_nds(self):
        with self.assertRaises(ValueError):
            self.service.review(
                TEXT,
                mode="divvun",
                focus_words=["hálan"]
            )

        self.assertEqual(self.collector.calls, [])

    def test_missing_nds_evidence_stops_before_gemini(self):
        self.collector.evidence = {"grammar": GRAMMAR}

        with self.assertRaises(ContextReviewError):
            self.service.review(TEXT, mode="combined")

        self.assertEqual(self.gemini.calls, [])

    def test_missing_divvun_evidence_stops_before_gemini(self):
        self.collector.evidence = {"morphology": MORPHOLOGY}

        with self.assertRaises(ContextReviewError):
            self.service.review(TEXT, mode="combined")

        self.assertEqual(self.gemini.calls, [])

    def test_upstream_failure_stops_before_gemini(self):
        self.collector.error = EvidenceCollectionError("unavailable")

        with self.assertRaises(EvidenceCollectionError):
            self.service.review(TEXT, mode="combined")

        self.assertEqual(self.gemini.calls, [])

    def test_invalid_text_rejected_before_requests(self):
        with self.assertRaises(ValueError):
            self.service.review(" ", mode="combined")

        self.assertEqual(self.collector.calls, [])
        self.assertEqual(self.gemini.calls, [])

    def test_unsupported_language_rejected_before_requests(self):
        with self.assertRaises(ValueError):
            self.service.review(
                TEXT,
                mode="combined",
                language="eng"
            )

        self.assertEqual(self.collector.calls, [])
        self.assertEqual(self.gemini.calls, [])

    def test_gemini_error_is_not_silenced(self):
        self.gemini.error = RuntimeError("model failed")

        with self.assertRaises(RuntimeError):
            self.service.review(TEXT, mode="combined")


if __name__ == "__main__":
    unittest.main()