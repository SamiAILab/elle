"""Neahttadigisánit morphology provider for Sámi Editor."""

import requests

from backend.models.word_analysis import make_morphology_analysis, make_word_analysis


class NDSServiceError(Exception):
    pass


class NDSProvider:
    BASE_URL = "https://sanit.oahpa.no"

    def lookup(self, word, language="sme"):
        try:
            response = requests.get(
                f"{self.BASE_URL}/lookup/{language}/nob/",
                params={"lookup": word, "pretty": "true"},
                timeout=10,
            )
            response.raise_for_status()
            return response.json()
        except (requests.RequestException, ValueError) as error:
            raise NDSServiceError(str(error)) from error

    def analyze(self, word, language="sme"):
        data = self.lookup(word, language)
        analyses = []
        seen = set()

        for item in data.get("tags", []):
            if not isinstance(item, list) or len(item) < 2:
                continue

            lemma = item[0]
            raw = item[1]
            prefix = f"{lemma} "
            tag_text = raw[len(prefix) :] if raw.startswith(prefix) else raw
            tags = tag_text.split()
            key = (lemma, tuple(tags))

            if key in seen:
                continue

            seen.add(key)
            analyses.append(make_morphology_analysis(lemma=lemma, tags=tags, raw=raw))

        return make_word_analysis(
            word=word,
            language=language,
            provider="nds",
            analyses=analyses,
            metadata={"tag_message": data.get("tag_msg")},
        )
