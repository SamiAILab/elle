"""Offline tests for Divvun evidence and combined contextual review inputs."""

import json
import unittest
from types import SimpleNamespace

from backend.providers.divvun import DivvunServiceError
from backend.providers.gemini import GeminiProvider, validate_evidence
from backend.services.context_evidence import ContextEvidenceCollector, EvidenceCollectionError


TEXT = "Mun hálat davvvisámegiela."


class FakeNDS:
    def __init__(self):
        self.calls = []

    def analyze(self, word, language="sme"):
        self.calls.append((word, language))

        return {
            "analyses": [
                {
                    "lemma": word.lower(),
                    "tags": ["N", "Sg", "Nom"]
                }
            ]
        }


class FakeDivvun:
    def __init__(self, annotations=None, error=None):
        self.calls = []
        self.annotations = [] if annotations is None else annotations
        self.error = error
        self.result_text = None

    def check(self, text, language="sme"):
        self.calls.append((text, language))

        if self.error is not None:
            raise self.error

        return {
            "text": text if self.result_text is None else self.result_text,
            "annotations": self.annotations
        }


def annotation():
    start = TEXT.index("hálat")

    return {
        "provider": "divvun",
        "type": "grammar",
        "from": start,
        "to": start + len("hálat"),
        "original": "hálat",
        "code": "agreement",
        "title": "Test",
        "message": "Person mismatch",
        "suggestions": ["hálan", "hálat"],
        "metadata": {}
    }


class ContextDivvunTests(unittest.TestCase):
    def setUp(self):
        self.nds = FakeNDS()
        self.divvun = FakeDivvun()

        self.collector = ContextEvidenceCollector(
            nds=self.nds,
            divvun=self.divvun
        )

    def test_completed_empty_check_is_not_missing_evidence(self):
        evidence = self.collector.collect(
            TEXT,
            include_nds=False,
            include_divvun=True
        )

        self.assertEqual(evidence, {
            "grammar": {
                "provider": "divvun",
                "status": "completed",
                "annotations": []
            }
        })

        self.assertEqual(self.divvun.calls, [(TEXT, "sme")])
        self.assertEqual(self.nds.calls, [])
        self.assertIs(validate_evidence(evidence), evidence)

    def test_normalized_divvun_annotation(self):
        self.divvun.annotations = [annotation()]

        evidence = self.collector.collect(
            TEXT,
            include_nds=False,
            include_divvun=True
        )

        record = evidence["grammar"]["annotations"][0]

        self.assertEqual(record, {
            "type": "grammar",
            "from": 4,
            "to": 9,
            "original": "hálat",
            "code": "agreement",
            "message": "Person mismatch",
            "suggestions": ["hálan", "hálat"]
        })

        self.assertNotIn("metadata", record)
        self.assertIs(validate_evidence(evidence), evidence)

    def test_combined_evidence(self):
        self.divvun.annotations = [annotation()]

        evidence = self.collector.collect(
            TEXT,
            focus_words=["hálat"],
            include_nds=True,
            include_divvun=True
        )

        self.assertEqual(evidence["morphology"][0]["word"], "hálat")
        self.assertEqual(evidence["grammar"]["annotations"][0]["original"], "hálat")
        self.assertEqual(self.nds.calls, [("hálat", "sme")])

        validate_evidence(evidence)

    def test_mismatched_annotation_rejected(self):
        item = annotation()
        item["to"] = item["to"] + 1
        self.divvun.annotations = [item]

        with self.assertRaises(EvidenceCollectionError):
            self.collector.collect(
                TEXT,
                include_nds=False,
                include_divvun=True
            )

    def test_changed_checked_text_rejected(self):
        self.divvun.result_text = "changed text"

        with self.assertRaises(EvidenceCollectionError):
            self.collector.collect(
                TEXT,
                include_nds=False,
                include_divvun=True
            )

    def test_divvun_failure_propagates(self):
        self.divvun.error = DivvunServiceError("offline")

        with self.assertRaises(EvidenceCollectionError):
            self.collector.collect(
                TEXT,
                include_nds=False,
                include_divvun=True
            )

    def test_bad_focus_rejected_before_any_call(self):
        with self.assertRaises(ValueError):
            self.collector.collect(
                TEXT,
                focus_words=["nonexistent"],
                include_divvun=True
            )

        self.assertEqual(self.nds.calls, [])
        self.assertEqual(self.divvun.calls, [])

    def test_grammar_only_does_not_require_four_word_limit(self):
        evidence = self.collector.collect(
            "Okte guokte golbma njeallje vihtta.",
            include_nds=False,
            include_divvun=True
        )

        self.assertEqual(evidence["grammar"]["annotations"], [])

    def test_too_many_divvun_annotations_rejected(self):
        self.divvun.annotations = [annotation()] * 6

        with self.assertRaises(EvidenceCollectionError):
            self.collector.collect(
                TEXT,
                include_nds=False,
                include_divvun=True
            )

    def test_invalid_evidence_rejected_before_gemini_request(self):
        fake_models = SimpleNamespace(
            generate_content=lambda **kwargs: self.fail("Should not call Gemini")
        )

        provider = GeminiProvider(
            client=SimpleNamespace(models=fake_models)
        )

        with self.assertRaises(ValueError):
            provider.review(
                TEXT,
                evidence={
                    "grammar": {
                        "provider": "divvun",
                        "status": "failed",
                        "annotations": []
                    }
                }
            )

    def test_combined_evidence_sent_to_gemini(self):
        self.divvun.annotations = [annotation()]

        evidence = self.collector.collect(
            TEXT,
            focus_words=["hálat"],
            include_divvun=True
        )

        calls = []

        def generate_content(**kwargs):
            calls.append(kwargs)
            return SimpleNamespace(text=json.dumps({"issues": []}))

        provider = GeminiProvider(
            client=SimpleNamespace(
                models=SimpleNamespace(generate_content=generate_content)
            )
        )

        result = provider.review(TEXT, evidence=evidence)
        payload = json.loads(calls[0]["contents"])

        self.assertEqual(payload["linguistic_evidence"], evidence)
        self.assertIn("Divvun", calls[0]["config"]["system_instruction"])
        self.assertEqual(result["issues"], [])


if __name__ == "__main__":
    unittest.main()