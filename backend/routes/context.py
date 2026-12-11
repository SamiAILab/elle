"""Local, opt-in Flask endpoint for contextual review experiments."""

import hmac
import json
import os
import secrets
import time
from threading import Lock
from urllib.parse import urlsplit

from flask import Blueprint, jsonify, request, session

from backend.providers.gemini import GeminiServiceError
from backend.services.context_evidence import EvidenceCollectionError
from backend.services.context_review import ContextReviewError, ContextReviewService


MAX_REQUEST_BYTES = 4096
MAX_DEV_REQUESTS = int(os.environ.get("SAMI_CONTEXT_DEV_MAX_REQUESTS", "5"))
MAX_UNLOCK_ATTEMPTS = 5
DEV_UNLOCK_SECONDS = 600
DEV_SESSION_SECONDS = int(os.environ.get("SAMI_CONTEXT_DEV_SESSION_SECONDS", "1800"))
LOCAL_ADDRESSES = {"127.0.0.1", "::1"}
LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}
ALLOWED_FIELDS = {"text", "mode", "language", "focus_words", "explanation_language"}


def create_context_blueprint(service=None, max_requests=MAX_DEV_REQUESTS):
    """Build a disabled-by-default, loopback-only route with a per-process quota."""
    if type(max_requests) is not int or max_requests < 1:
        raise ValueError("max_requests must be a positive integer.")

    blueprint = Blueprint("context", __name__, url_prefix="/api")
    review_service = service
    used_requests = 0
    unlock_attempts = 0
    unlock_used = False
    unlock_code = secrets.token_urlsafe(18)
    unlock_created = time.monotonic()
    lock = Lock()

    if os.environ.get("SAMI_CONTEXT_DEV_ENABLED") == "1":
        print(f"[CONTEXT] Browser unlock code (valid 10 minutes): {unlock_code}", flush=True)

    def is_local():
        return (
            request.remote_addr in LOCAL_ADDRESSES
            and urlsplit(request.host_url).hostname in LOCAL_HOSTS
        )

    def is_same_origin():
        return (
            request.headers.get("Origin") == request.host_url.rstrip("/")
            and request.headers.get("Sec-Fetch-Site") in (None, "same-origin")
        )

    @blueprint.post("/context/unlock")
    def unlock_context():
        nonlocal unlock_attempts, unlock_used

        if os.environ.get("SAMI_CONTEXT_DEV_ENABLED") != "1":
            return jsonify({"error": "Not found."}), 404

        if not is_local() or not is_same_origin():
            return jsonify({"error": "Local same-origin access only."}), 403

        if len(os.environ.get("SAMI_CONTEXT_DEV_TOKEN", "")) < 32:
            return jsonify({"error": "Development access token is not configured."}), 503

        provided_code = request.headers.get("X-Sami-Context-Unlock", "")

        with lock:
            if unlock_used or time.monotonic() - unlock_created > DEV_UNLOCK_SECONDS:
                return jsonify({"error": "Browser unlock code expired or already used."}), 403

            if unlock_attempts >= MAX_UNLOCK_ATTEMPTS:
                return jsonify({"error": "Too many browser unlock attempts."}), 429

            unlock_attempts += 1

            if not hmac.compare_digest(provided_code, unlock_code):
                return jsonify({"error": "Invalid browser unlock code."}), 403

            unlock_used = True

        session["sami_context_dev_until"] = time.time() + DEV_SESSION_SECONDS
        return jsonify({"authorized": True, "expires_in": DEV_SESSION_SECONDS}), 200

    @blueprint.post("/context")
    def review_context():
        nonlocal review_service, used_requests

        if os.environ.get("SAMI_CONTEXT_DEV_ENABLED") != "1":
            return jsonify({"error": "Not found."}), 404

        if not is_local():
            return jsonify({"error": "Local access only."}), 403

        expected_token = os.environ.get("SAMI_CONTEXT_DEV_TOKEN", "")
        provided_token = request.headers.get("X-Sami-Context-Token", "")

        if len(expected_token) < 32:
            return jsonify({"error": "Development access token is not configured."}), 503

        token_valid = hmac.compare_digest(provided_token, expected_token)
        session_valid = (
            session.get("sami_context_dev_until", 0) > time.time()
            and is_same_origin()
        )

        if not token_valid and not session_valid:
            return jsonify({"error": "Access denied."}), 403

        if not request.is_json:
            return jsonify({"error": "Content-Type must be application/json."}), 415

        if request.content_length is not None and request.content_length > MAX_REQUEST_BYTES:
            return jsonify({"error": "Request body is too large."}), 413

        raw = request.stream.read(MAX_REQUEST_BYTES + 1)

        if len(raw) > MAX_REQUEST_BYTES:
            return jsonify({"error": "Request body is too large."}), 413

        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeError, ValueError):
            return jsonify({"error": "Invalid JSON request."}), 400

        if not isinstance(data, dict) or set(data) - ALLOWED_FIELDS:
            return jsonify({"error": "Unsupported request fields."}), 400

        text = data.get("text")
        mode = data.get("mode")
        language = data.get("language", "sme")
        focus_words = data.get("focus_words")

        if not isinstance(text, str) or not text.strip() or len(text) > 1000:
            return jsonify({"error": "Text must contain 1-1000 characters."}), 400

        if not isinstance(mode, str) or mode not in ContextReviewService.MODES:
            return jsonify({"error": "Unsupported review mode."}), 400

        if language != "sme":
            return jsonify({"error": "Unsupported language."}), 400

        if focus_words is not None:
            if (
                not isinstance(focus_words, list)
                or not 1 <= len(focus_words) <= 4
                or any(not isinstance(word, str) or not 1 <= len(word) <= 100 for word in focus_words)
            ):
                return jsonify({"error": "Invalid focus_words."}), 400

            if mode not in {"nds", "combined", "lexical", "full"}:
                return jsonify({"error": "focus_words requires NDS mode."}), 400

        if mode in {"lexical", "full"} and (
            focus_words is None or len(focus_words) != 1
        ):
            return jsonify({"error": "This review mode requires exactly one focus word."}), 400

        explanation_language = data.get("explanation_language", "en")
        if not isinstance(explanation_language, str) or explanation_language not in {"en", "fi", "no", "sme"}:
            return jsonify({"error": "Unsupported explanation language."}), 400

        # Count each authorized attempt before making provider requests.
        # The quota is per Python process, not a Google billing limit.
        with lock:
            if used_requests >= max_requests:
                return jsonify({"error": "Development review quota reached."}), 429

            used_requests += 1

            if review_service is None:
                review_service = ContextReviewService()

            selected_service = review_service

        try:
            review_options = {
                "mode": mode,
                "language": language,
                "focus_words": focus_words,
            }

            if explanation_language != "en":
                review_options["explanation_language"] = explanation_language

            result = selected_service.review(text, **review_options)
        except ValueError:
            return jsonify({"error": "Invalid review request."}), 400
        except ContextReviewError:
            return jsonify({
                "error": "Requested linguistic evidence was unavailable; Gemini was not called."
            }), 422
        except EvidenceCollectionError:
            return jsonify({"error": "Linguistic evidence service unavailable."}), 502
        except GeminiServiceError:
            return jsonify({"error": "Contextual AI service unavailable."}), 502

        response = jsonify(result)
        response.headers["Content-Type"] = "application/json; charset=utf-8"
        return response, 200

    return blueprint


context_bp = create_context_blueprint()