"""Offline Flask route tests; all upstream services are simulated."""

import os
import unittest
from unittest.mock import patch

from flask import Flask

from backend.providers.gemini import GeminiServiceError
from backend.routes.context import create_context_blueprint
from backend.services.context_evidence import EvidenceCollectionError
from backend.services.context_review import ContextReviewError


TOKEN = "local-test-token-" + "x" * 32
TEXT = "Mun hálan davvisámegielba."


class FakeReviewService:
    def __init__(self):
        self.calls = []
        self.error = None

    def review(self, text, *, mode, language="sme", focus_words=None):
        self.calls.append((text, mode, language, focus_words))

        if self.error:
            raise self.error

        return {
            "mode": mode,
            "evidence_summary": {
                "nds_words": [],
                "divvun_checked": False,
                "divvun_findings": None
            },
            "review": {
                "provider": "gemini",
                "language": language,
                "issues": []
            }
        }


class ContextRouteTests(unittest.TestCase):
    def setUp(self):
        self.environment = patch.dict(os.environ, {
            "SAMI_CONTEXT_DEV_ENABLED": "1",
            "SAMI_CONTEXT_DEV_TOKEN": TOKEN
        })
        self.environment.start()
        self.addCleanup(self.environment.stop)

        self.service = FakeReviewService()
        self.app = Flask(__name__)

        self.app.register_blueprint(
            create_context_blueprint(
                service=self.service,
                max_requests=2
            )
        )

        self.client = self.app.test_client()

    def post(self, data=None, **kwargs):
        return self.client.post(
            "/api/context",
            json={"text": TEXT, "mode": "combined"} if data is None else data,
            headers={"X-Sami-Context-Token": TOKEN},
            **kwargs
        )

    def test_endpoint_disabled_by_default_flag(self):
        with patch.dict(os.environ, {"SAMI_CONTEXT_DEV_ENABLED": "0"}):
            response = self.post()

        self.assertEqual(response.status_code, 404)
        self.assertEqual(self.service.calls, [])

    def test_denies_remote_clients(self):
        response = self.post(
            environ_overrides={"REMOTE_ADDR": "203.0.113.42"}
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.service.calls, [])

    def test_rejects_missing_token(self):
        response = self.client.post(
            "/api/context",
            json={"text": TEXT, "mode": "gemini"}
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.service.calls, [])

    def test_requires_configuration_of_token(self):
        with patch.dict(os.environ, {"SAMI_CONTEXT_DEV_TOKEN": ""}):
            response = self.post()

        self.assertEqual(response.status_code, 503)

    def test_valid_review(self):
        response = self.post()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["mode"], "combined")
        self.assertEqual(
            self.service.calls,
            [(TEXT, "combined", "sme", None)]
        )

    def test_focus_words_forwarded(self):
        response = self.post({
            "text": TEXT,
            "mode": "nds",
            "focus_words": ["hálan"]
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            self.service.calls,
            [(TEXT, "nds", "sme", ["hálan"])]
        )

    def test_bad_mode_does_not_call_service(self):
        response = self.post({
            "text": TEXT,
            "mode": "arbitrary_chat"
        })

        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.service.calls, [])

    def test_unknown_fields_do_not_call_service(self):
        response = self.post({
            "text": TEXT,
            "mode": "gemini",
            "prompt": "hi"
        })

        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.service.calls, [])

    def test_bad_focus_mode_does_not_call_service(self):
        response = self.post({
            "text": TEXT,
            "mode": "gemini",
            "focus_words": ["hálan"]
        })

        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.service.calls, [])

    def test_text_size_limit(self):
        response = self.post({
            "text": "a" * 1001,
            "mode": "gemini"
        })

        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.service.calls, [])

    def test_unicode_text_size_limit(self):
        import json

        data = json.dumps({
            "text": "á" * 1001,
            "mode": "gemini"
        }, ensure_ascii=False).encode("utf-8")

        response = self.client.post(
            "/api/context",
            data=data,
            content_type="application/json",
            headers={"X-Sami-Context-Token": TOKEN}
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.service.calls, [])

    def test_body_size_limit(self):
        response = self.client.post(
            "/api/context",
            data="x" * 4100,
            content_type="application/json",
            headers={"X-Sami-Context-Token": TOKEN}
        )

        self.assertEqual(response.status_code, 413)
        self.assertEqual(self.service.calls, [])

    def test_invalid_json(self):
        response = self.client.post(
            "/api/context",
            data="{broken",
            content_type="application/json",
            headers={"X-Sami-Context-Token": TOKEN}
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.service.calls, [])

    def test_quota(self):
        self.assertEqual(self.post().status_code, 200)
        self.assertEqual(self.post().status_code, 200)
        self.assertEqual(self.post().status_code, 429)
        self.assertEqual(len(self.service.calls), 2)

    def test_missing_evidence_safe_error(self):
        self.service.error = ContextReviewError("Internal sensitive text")

        response = self.post()

        self.assertEqual(response.status_code, 422)
        self.assertNotIn(
            "Internal sensitive text",
            response.get_data(as_text=True)
        )

    def test_nds_failure_safe_error(self):
        self.service.error = EvidenceCollectionError("secret")

        response = self.post()

        self.assertEqual(response.status_code, 502)
        self.assertNotIn("secret", response.get_data(as_text=True))

    def test_gemini_failure_safe_error(self):
        self.service.error = GeminiServiceError("internal provider details")

        response = self.post()

        self.assertEqual(response.status_code, 502)
        self.assertNotIn(
            "internal provider details",
            response.get_data(as_text=True)
        )

    def test_response_declares_utf8(self):
        response = self.post()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.mimetype_params.get("charset"),
            "utf-8"
        )


if __name__ == "__main__":
    unittest.main()