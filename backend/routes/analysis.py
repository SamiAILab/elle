"""Sámi Editor word analysis routes."""

from flask import Blueprint, jsonify, request
from backend.providers.nds import NDSProvider, NDSServiceError

analysis_bp = Blueprint("analysis", __name__, url_prefix="/api")
nds = NDSProvider()


@analysis_bp.post("/analyze")
def analyze_word():
    data = request.get_json(silent=True) or {}
    word = data.get("word", "")
    language = data.get("language", "sme")

    if not isinstance(word, str):
        return jsonify({"error": "Word must be a string."}), 400

    word = word.strip()

    if not word:
        return jsonify({"error": "Word is required."}), 400
    if language != "sme":
        return jsonify({"error": "Unsupported language."}), 400

    try:
        return jsonify(nds.analyze(word, language))
    except NDSServiceError as error:
        print(f"NDS error: {error}")
        return jsonify({"error": "Word analysis service unavailable."}), 502
