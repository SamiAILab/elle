"""Offline Gemini provider tests; these never contact Google's service."""

import json
import unittest
from types import SimpleNamespace

from backend.providers.gemini import GeminiProvider, GeminiServiceError


EVIDENCE = {"morphology": [
    {"word": "davvisámegielba", "provider": "nds", "analyses": [
        {"lemma": "davvisámegiel", "tags": ["A", "Attr", "Foc/ba"]}
    ]},
    {"word": "davvisámegiela", "provider": "nds", "analyses": [
        {"lemma": "davvisámegiella", "tags": ["N", "Sg", "Acc"]},
        {"lemma": "davvisámegiella", "tags": ["N", "Sg", "Gen"]}
    ]}
]}


class FakeModels:
    def __init__(self, data):
        self.data = data
        self.calls = []

    def generate_content(self, **kwargs):
        self.calls.append(kwargs)
        return SimpleNamespace(text=json.dumps(self.data, ensure_ascii=False))


class GeminiProviderTests(unittest.TestCase):
    def setUp(self):
        self.models = FakeModels({"issues": [
            {"original": "hálat", "suggestion": "hálan", "category": "grammar", "explanation": "Possible person mismatch."}
        ]})
        self.provider = GeminiProvider(client=SimpleNamespace(models=self.models))

    def test_valid_structured_result(self):
        result = self.provider.review("Mun hálat davvvisámegiela.")
        self.assertEqual(result["provider"], "gemini")
        self.assertEqual(len(result["issues"]), 1)
        self.assertEqual(result["issues"][0]["suggestion"], "hálan")
        self.assertEqual(self.models.calls[0]["model"], "gemini-3.8-flash")
        self.assertEqual(self.models.calls[0]["config"]["response_mime_type"], "application/json")

    def test_missing_original_is_discarded(self):
        self.models.data = {"issues": [
            {"original": "not in text", "suggestion": "something", "category": "grammar", "explanation": "Wrong."}
        ]}
        self.assertEqual(self.provider.review("Mun hálat.")["issues"], [])

    def test_unsupported_language_rejected_before_request(self):
        with self.assertRaises(ValueError):
            self.provider.review("Hello", language="eng")
        self.assertEqual(self.models.calls, [])

    def test_long_text_rejected_before_request(self):
        with self.assertRaises(ValueError):
            self.provider.review("á" * 1001)
        self.assertEqual(self.models.calls, [])

    def test_empty_or_malformed_model_result_rejected(self):
        self.models.data = {"unexpected": []}
        with self.assertRaises(GeminiServiceError):
            self.provider.review("Mun hálat.")

    def test_baseline_request_omits_evidence(self):
        self.provider.review("Mun hálat.")
        payload = json.loads(self.models.calls[0]["contents"])
        self.assertEqual(payload, {"language": "sme", "explanation_language": "en", "text": "Mun hálat."})
        self.assertNotIn("linguistic_evidence", payload)

    def test_evidence_is_included_when_supplied(self):
        self.models.data = {"issues": []}
        self.provider.review("Mun hálan davvisámegielba.", evidence=EVIDENCE)
        call = self.models.calls[0]
        payload = json.loads(call["contents"])
        self.assertEqual(payload["linguistic_evidence"], EVIDENCE)
        self.assertIn("does not prove", call["config"]["system_instruction"])

    def test_invalid_evidence_is_rejected_before_request(self):
        with self.assertRaises(ValueError):
            self.provider.review("Mun hálat.", evidence={"morphology": [{"provider": "untrusted"}]})
        self.assertEqual(self.models.calls, [])

    def test_oversized_evidence_is_rejected_before_request(self):
        long_evidence = {"morphology": [{"word": "a", "provider": "nds", "analyses": [
            {"lemma": "b" * 100, "tags": ["c" * 32] * 10} for _ in range(10)
        ]} for _ in range(4)]}
        with self.assertRaises(ValueError):
            self.provider.review("Mun hálat.", evidence=long_evidence)
        self.assertEqual(self.models.calls, [])


if __name__ == "__main__":
    unittest.main()