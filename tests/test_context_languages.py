"""Offline tests for contextual explanation languages."""

import json
import unittest
from types import SimpleNamespace

from backend.providers.gemini import GeminiProvider
from backend.services.context_review import ContextReviewService


class FakeModels:
    def __init__(self):
        self.calls = []

    def generate_content(self, **kwargs):
        self.calls.append(kwargs)

        return SimpleNamespace(text=json.dumps({
            "issues": [
                {
                    "original": "hálat",
                    "suggestion": "hálan",
                    "category": "grammar",
                    "explanation": "Korjaa verbin persoonamuoto."
                }
            ]
        }))


class FakeGemini:
    def __init__(self):
        self.calls = []

    def review(
        self,
        text,
        language="sme",
        evidence=None,
        explanation_language="en",
    ):
        self.calls.append({
            "language": language,
            "evidence": evidence,
            "explanation_language": explanation_language,
        })

        return {
            "issues": [],
            "explanation_language": explanation_language,
        }


class LegacyGemini:
    def __init__(self):
        self.calls = []

    def review(self, text, language="sme", evidence=None):
        self.calls.append((language, evidence))
        return {"issues": []}


class ContextLanguagesTests(unittest.TestCase):
    def setUp(self):
        self.models = FakeModels()
        self.provider = GeminiProvider(
            client=SimpleNamespace(models=self.models)
        )
        self.text = "Mun hálat davvisámegiela."

    def test_default_provider_english(self):
        result = self.provider.review(self.text)

        self.assertEqual(result["language"], "sme")
        self.assertEqual(result["explanation_language"], "en")

        call = self.models.calls[0]

        self.assertIn(
            "English",
            call["config"]["system_instruction"]
        )

        self.assertEqual(
            json.loads(call["contents"])["explanation_language"],
            "en"
        )

    def test_finnish_provider_preserves_sami_correction(self):
        result = self.provider.review(
            self.text,
            explanation_language="fi"
        )

        self.assertEqual(
            result["issues"][0]["original"],
            "hálat"
        )

        self.assertEqual(
            result["issues"][0]["suggestion"],
            "hálan"
        )

        self.assertEqual(result["explanation_language"], "fi")

        call = self.models.calls[0]

        self.assertIn(
            "Finnish",
            call["config"]["system_instruction"]
        )

        payload = json.loads(call["contents"])

        self.assertEqual(payload["language"], "sme")
        self.assertEqual(payload["explanation_language"], "fi")

    def test_unsupported_provider_languages_rejected(self):
        for locale in ("sv", "de", "FIN", None, ["fi"]):
            with self.subTest(locale=locale):
                with self.assertRaises(ValueError):
                    self.provider.review(
                        self.text,
                        explanation_language=locale
                    )

        self.assertEqual(self.models.calls, [])

    def test_service_forwards_finnish(self):
        gemini = FakeGemini()

        result = ContextReviewService(
            gemini=gemini
        ).review(
            self.text,
            mode="gemini",
            explanation_language="fi",
        )

        self.assertEqual(
            gemini.calls[0]["explanation_language"],
            "fi"
        )

        self.assertEqual(
            result["review"]["explanation_language"],
            "fi"
        )

    def test_norwegian_and_sami_explanation_languages(self):
        languages = {
            "no": "Norwegian",
            "sme": "Northern Sámi",
        }

        for locale, language_name in languages.items():
            with self.subTest(locale=locale):
                result = self.provider.review(
                    self.text,
                    explanation_language=locale
                )

                self.assertEqual(
                    result["explanation_language"],
                    locale
                )

                self.assertEqual(
                    result["language"],
                    "sme"
                )

                self.assertEqual(
                    result["issues"][0]["original"],
                    "hálat"
                )

                self.assertEqual(
                    result["issues"][0]["suggestion"],
                    "hálan"
                )

                call = self.models.calls[-1]

                self.assertIn(
                    language_name,
                    call["config"]["system_instruction"]
                )

                payload = json.loads(call["contents"])

                self.assertEqual(
                    payload["explanation_language"],
                    locale
                )

                self.assertEqual(
                    payload["language"],
                    "sme"
                )

    def test_service_forwards_norwegian_and_sami(self):
        gemini = FakeGemini()

        service = ContextReviewService(
            gemini=gemini
        )

        for locale in ("no", "sme"):
            with self.subTest(locale=locale):
                result = service.review(
                    self.text,
                    mode="gemini",
                    explanation_language=locale
                )

                self.assertEqual(
                    gemini.calls[-1]["explanation_language"],
                    locale
                )

                self.assertEqual(
                    result["review"]["explanation_language"],
                    locale
                )

    def test_default_remains_compatible_with_legacy_fake(self):
        gemini = LegacyGemini()

        ContextReviewService(
            gemini=gemini
        ).review(
            self.text,
            mode="gemini",
        )

        self.assertEqual(gemini.calls, [("sme", None)])

    def test_invalid_service_language_stops_before_gemini(self):
        gemini = FakeGemini()

        with self.assertRaises(ValueError):
            ContextReviewService(
                gemini=gemini
            ).review(
                self.text,
                mode="gemini",
                explanation_language="sv",
            )

        self.assertEqual(gemini.calls, [])


if __name__ == "__main__":
    unittest.main()