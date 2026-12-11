"""Sámi Editor word information routes."""

from flask import Blueprint, jsonify, request
from backend.providers.nds import NDSProvider, NDSServiceError
from backend.providers.satni import SatniProvider, SatniServiceError
from backend.services.lemma import get_primary_lemma

word_info_bp = Blueprint("word_info", __name__, url_prefix="/api")

nds = NDSProvider()
satni = SatniProvider()


def get_available_languages(dictionary, terminology):
    languages = []

    for result in (dictionary, terminology):
        for language in result.get("available_languages") or []:
            if language not in languages:
                languages.append(language)

    return languages


@word_info_bp.post("/word-info")
def get_word_info():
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
        analysis = nds.analyze(word, language)
    except NDSServiceError as error:
        print(f"NDS error: {error}")
        return jsonify({"error": "Word analysis service unavailable."}), 502

    lemma = get_primary_lemma(analysis, word)
    dictionary = None
    terminology = None
    lexical_error = None

    try:
        lexical = satni.lexical_info(lemma, language)
        dictionary = lexical["dictionary"]
        terminology = lexical["terminology"]
    except SatniServiceError as error:
        print(f"Sátni error: {error}")
        lexical_error = "Lexical information service unavailable."

    available_languages = get_available_languages(dictionary or {}, terminology or {})
    errors = {"lexical": lexical_error} if lexical_error else {}

    return jsonify(
        {
            "word": word,
            "language": language,
            "lemma": lemma,
            "available_languages": available_languages,
            "analysis": analysis,
            "dictionary": dictionary,
            "terminology": terminology,
            "errors": errors,
        }
    )
