"""Sámi Editor terminology result model."""


def make_terminology_term(*, text, language, part_of_speech=None, status=None, note=None, source=None):
    return {
        "text": text,
        "language": language,
        "part_of_speech": part_of_speech,
        "status": status,
        "note": note,
        "source": source,
    }


def make_terminology_text(*, text, language=None):
    return {"text": text, "language": language}


def make_terminology_concept(*, concept_id, collections=None, definitions=None, explanations=None, terms=None):
    return {
        "id": concept_id,
        "collections": collections or [],
        "definitions": definitions or [],
        "explanations": explanations or [],
        "terms": terms or [],
    }


def make_terminology_result(*, lemma, language, provider, available_languages=None, concepts=None):
    return {
        "lemma": lemma,
        "language": language,
        "provider": provider,
        "available_languages": available_languages or [],
        "concepts": concepts or [],
    }
