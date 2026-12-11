"""Sámi Editor word-analysis model."""


def make_morphology_analysis(*, lemma, tags, raw):
    return {"lemma": lemma, "tags": tags, "raw": raw}


def make_word_analysis(*, word, language, provider, analyses=None, metadata=None):
    return {
        "word": word,
        "language": language,
        "provider": provider,
        "analyses": analyses or [],
        "metadata": metadata or {},
    }
