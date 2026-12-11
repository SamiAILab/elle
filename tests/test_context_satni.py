"""Offline tests for contextual Sátni evidence; no network requests."""

import copy
import unittest

from backend.providers.gemini import validate_evidence
from backend.providers.satni import SatniServiceError
from backend.services.context_evidence import EvidenceCollectionError
from backend.services.context_lexical import ContextLexicalCollector
from backend.services.context_review import ContextReviewError, ContextReviewService
from backend.services.lemma import get_primary_lemma


TEXT = "Mun in geavat dihtor."

SATNI_RESPONSE = {
    "dictionary": {
        "lemma": "dihtor",
        "provider": "satni",
        "entries": [
            {
                "source": "gtsmefin",
                "translations": [
                    {
                        "text": "tietokone",
                        "language": "fin",
                        "part_of_speech": "N"
                    }
                ]
            }
        ]
    },
    "terminology": {
        "lemma": "dihtor",
        "provider": "satni",
        "concepts": [
            {
                "id": "SD-terms:dihtor",
                "terms": [
                    {
                        "text": "dihtor",
                        "language": "sme",
                        "status": None,
                        "source": "Sátni"
                    },
                    {
                        "text": "computer",
                        "language": "eng",
                        "status": "recommended",
                        "source": None
                    }
                ],
                "definitions": [
                    {
                        "text": "electronic computing device",
                        "language": "eng"
                    }
                ]
            }
        ]
    }
}


class FakeSatni:
    def __init__(self, response=None, error=None):
        self.response = SATNI_RESPONSE if response is None else response
        self.error = error
        self.calls = []

    def lexical_info(self, lemma, language="sme"):
        self.calls.append((lemma, language))

        if self.error:
            raise self.error

        return self.response


class FakeEvidence:
    def __init__(self, morphology=None):
        self.calls = []
        self.morphology = morphology if morphology is not None else [
            {
                "word": "dihtor",
                "provider": "nds",
                "analyses": [
                    {
                        "lemma": "dihtor",
                        "tags": ["N", "Sg", "Nom"]
                    }
                ]
            }
        ]

    def collect(self, text, **options):
        self.calls.append(options)

        result = {
            "morphology": self.morphology
        }

        if options["include_divvun"]:
            result["grammar"] = {
                "provider": "divvun",
                "status": "completed",
                "annotations": []
            }

        return result


class FakeGemini:
    def __init__(self):
        self.calls = []

    def review(self, text, language="sme", evidence=None):
        self.calls.append((text, language, evidence))

        return {"issues": []}


class ContextSatniTests(unittest.TestCase):
    def setUp(self):
        self.satni = FakeSatni()
        self.lexical = ContextLexicalCollector(satni=self.satni)
        self.evidence = FakeEvidence()
        self.gemini = FakeGemini()

        self.review = ContextReviewService(
            collector=self.evidence,
            gemini=self.gemini,
            lexical_collector=self.lexical
        )

    def test_collect_one_lookup_and_preserve_sources(self):
        evidence = self.lexical.collect("dihtor")

        self.assertEqual(self.satni.calls, [("dihtor", "sme")])
        self.assertEqual(evidence["dictionary"][0]["source"], "gtsmefin")
        self.assertEqual(
            evidence["terminology"][0]["terms"][1]["status"],
            "recommended"
        )
        self.assertEqual(
            evidence["terminology"][0]["terms"][0]["source"],
            "Sátni"
        )

    def test_empty_result_distinct_from_failure(self):
        self.satni.response = {
            "dictionary": {
                "lemma": "dihtor",
                "provider": "satni",
                "entries": []
            },
            "terminology": {
                "lemma": "dihtor",
                "provider": "satni",
                "concepts": []
            }
        }

        result = self.lexical.collect("dihtor")

        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["dictionary"], [])
        self.assertEqual(result["terminology"], [])

    def test_satni_failure_is_explicit(self):
        self.satni.error = SatniServiceError("internal")

        with self.assertRaises(EvidenceCollectionError):
            self.lexical.collect("dihtor")

    def test_mismatched_lemma_rejected(self):
        self.satni.response = copy.deepcopy(SATNI_RESPONSE)
        self.satni.response["terminology"]["lemma"] = "other"

        with self.assertRaises(EvidenceCollectionError):
            self.lexical.collect("dihtor")

    def test_truncated_entry_limit_is_reported(self):
        self.satni.response = copy.deepcopy(SATNI_RESPONSE)
        self.satni.response["dictionary"]["entries"] *= 5

        result = self.lexical.collect("dihtor")

        self.assertTrue(result["truncated"])
        self.assertEqual(len(result["dictionary"]), 3)

    def test_reject_unsupported_language_before_lookup(self):
        with self.assertRaises(ValueError):
            self.lexical.collect("dihtor", language="eng")

        self.assertEqual(self.satni.calls, [])

    def test_lemma_prefers_full_word_over_compound_component(self):
        lemma = get_primary_lemma({
            "analyses": [
                {"lemma": "di", "tags": ["Cmp/SgNom"]},
                {"lemma": "dihtor", "tags": ["N", "Sg", "Nom"]}
            ]
        }, "fallback")

        self.assertEqual(lemma, "dihtor")

    def test_lexical_review_supplies_satni_data(self):
        result = self.review.review(
            TEXT,
            mode="lexical",
            focus_words=["dihtor"]
        )

        self.assertEqual(self.satni.calls, [("dihtor", "sme")])
        self.assertEqual(
            self.gemini.calls[0][2]["lexical"]["lemma"],
            "dihtor"
        )
        self.assertEqual(
            result["evidence_summary"]["satni_concepts"],
            1
        )
        self.assertFalse(
            self.evidence.calls[0]["include_divvun"]
        )

    def test_full_review_includes_divvun(self):
        result = self.review.review(
            TEXT,
            mode="full",
            focus_words=["dihtor"]
        )

        self.assertTrue(self.evidence.calls[0]["include_divvun"])
        self.assertTrue(result["evidence_summary"]["divvun_checked"])

    def test_lexical_requires_one_selected_word(self):
        with self.assertRaises(ValueError):
            self.review.review(TEXT, mode="lexical")

        self.assertEqual(self.evidence.calls, [])
        self.assertEqual(self.satni.calls, [])
        self.assertEqual(self.gemini.calls, [])

    def test_missing_selected_analysis_stops_before_satni(self):
        self.evidence.morphology = [
            {
                "word": "Mun",
                "provider": "nds",
                "analyses": [
                    {"lemma": "mun", "tags": ["Pron"]}
                ]
            }
        ]

        with self.assertRaises(ContextReviewError):
            self.review.review(
                TEXT,
                mode="lexical",
                focus_words=["dihtor"]
            )

        self.assertEqual(self.satni.calls, [])
        self.assertEqual(self.gemini.calls, [])

    def test_satni_error_stops_before_gemini(self):
        self.satni.error = SatniServiceError("offline")

        with self.assertRaises(EvidenceCollectionError):
            self.review.review(
                TEXT,
                mode="lexical",
                focus_words=["dihtor"]
            )

        self.assertEqual(self.gemini.calls, [])


class ContextSatniValidationTests(unittest.TestCase):
    def test_new_lexical_evidence_passes_gemini_validator(self):
        lexical = ContextLexicalCollector(
            satni=FakeSatni()
        ).collect("dihtor")

        validate_evidence({"lexical": lexical})

    def test_invalid_status_rejected(self):
        lexical = ContextLexicalCollector(
            satni=FakeSatni()
        ).collect("dihtor")

        lexical["status"] = "failed"

        with self.assertRaises(ValueError):
            validate_evidence({"lexical": lexical})

    def test_rejects_oversized_payload(self):
        lexical = ContextLexicalCollector(
            satni=FakeSatni()
        ).collect("dihtor")

        lexical["dictionary"][0]["translations"][0]["text"] = "x" * 5000

        with self.assertRaises(ValueError):
            validate_evidence({"lexical": lexical})


if __name__ == "__main__":
    unittest.main()