"""Sámi Editor grammar routes."""

from flask import Blueprint, jsonify, request
from backend.providers.divvun import DivvunProvider, DivvunServiceError

grammar_bp = Blueprint("grammar", __name__, url_prefix="/api")
divvun = DivvunProvider()


@grammar_bp.post("/check")
def check_text():
    data = request.get_json(silent=True) or {}
    text = data.get("text", "")
    language = data.get("language", "sme")

    if not isinstance(text, str):
        return jsonify({"error": "Text must be a string."}), 400
    if language != "sme":
        return jsonify({"error": "Unsupported language."}), 400
    if not text.strip():
        return jsonify({"text": text, "annotations": []})

    try:
        return jsonify(divvun.check(text, language))
    except DivvunServiceError as error:
        print(f"Divvun error: {error}")
        return jsonify({"error": "Grammar service unavailable."}), 502
