"""Sátni.org provider for Sámi Editor."""

import requests

from backend.models.terminology_result import (
    make_terminology_concept,
    make_terminology_result,
    make_terminology_term,
    make_terminology_text,
)


class SatniServiceError(Exception):
    pass


class SatniProvider:
    BASE_URL = "https://satni.uit.no/newsatni/"

    TARGET_LANGUAGES = [
        "sme", "smj", "smn", "sms", "fin", "nob",
        "swe", "eng", "nno", "sma", "lat",
    ]

    DICTIONARIES = [
        "termwiki",
        "gtsmenob",
        "gtnobsme",
        "gtnobsma",
        "gtsmanob",
        "gtsmefin",
        "gtfinsme",
        "gtsmesmn",
        "gtsmnsme",
        "sammallahtismefin",
        "gtfinsmn",
        "gtsmnfin",
    ]

    ARTICLE_QUERY = """
    query AllArticles(
        $lemma: String!,
        $srcLangs: [String]!,
        $targetLangs: [String]!,
        $wantedDicts: [String]!
    ) {
        dictEntryList(
            exact: $lemma,
            srcLangs: $srcLangs,
            targetLangs: $targetLangs,
            wantedDicts: $wantedDicts
        ) {
            dictName
            srcLang
            targetLang

            lookupLemmas {
                edges {
                    node {
                        lemma
                        language
                        pos
                    }
                }
            }

            translationGroups {
                translationLemmas {
                    edges {
                        node {
                            lemma
                            language
                            pos
                        }
                    }
                }

                restriction {
                    restriction
                    attributes
                }

                exampleGroups {
                    example
                    translation
                }
            }
        }

        conceptList(
            exact: $lemma,
            srcLangs: $srcLangs,
            targetLangs: $targetLangs
        ) {
            name
            collections
            definition
            explanation

            terms {
                note
                source
                status

                expression {
                    lemma
                    language
                    pos
                }
            }
        }
    }
    """

    def lookup(self, lemma, language="sme"):
        payload = {
            "operationName": "AllArticles",
            "variables": {
                "lemma": lemma,
                "srcLangs": [language],
                "targetLangs": self.TARGET_LANGUAGES,
                "wantedDicts": self.DICTIONARIES,
            },
            "query": self.ARTICLE_QUERY,
        }

        try:
            response = requests.post(self.BASE_URL, json=payload, timeout=10)
            response.raise_for_status()
            result = response.json()
        except (requests.RequestException, ValueError) as error:
            raise SatniServiceError(str(error)) from error

        if result.get("errors"):
            raise SatniServiceError(str(result["errors"]))

        return result.get("data", {})

    def dictionary(self, lemma, language="sme", data=None):
        if data is None:
            data = self.lookup(lemma, language)

        entries = []
        available_languages = []

        for item in data.get("dictEntryList") or []:
            source = item.get("dictName")
            source_language = item.get("srcLang")
            target_language = item.get("targetLang")

            if target_language and target_language not in available_languages:
                available_languages.append(target_language)

            lookup_edges = (item.get("lookupLemmas") or {}).get("edges") or []
            source_lemma = lemma
            part_of_speech = None

            if lookup_edges:
                node = lookup_edges[0].get("node") or {}
                source_lemma = node.get("lemma") or lemma
                part_of_speech = node.get("pos")

            translations = []
            seen = set()

            for group in item.get("translationGroups") or []:
                restriction = group.get("restriction") or {}
                restriction_text = restriction.get("restriction")
                translation_edges = (group.get("translationLemmas") or {}).get("edges") or []

                for edge in translation_edges:
                    node = edge.get("node") or {}
                    text = node.get("lemma")
                    if not text:
                        continue

                    translation = {
                        "text": text,
                        "language": node.get("language") or target_language,
                        "part_of_speech": node.get("pos"),
                        "restriction": restriction_text,
                    }

                    key = (
                        translation["text"],
                        translation["language"],
                        translation["part_of_speech"],
                        translation["restriction"],
                    )

                    if key in seen:
                        continue

                    seen.add(key)
                    translations.append(translation)

            if not translations:
                continue

            entries.append({
                "lemma": source_lemma,
                "part_of_speech": part_of_speech,
                "source": source,
                "source_language": source_language,
                "target_language": target_language,
                "translations": translations,
            })

        return {
            "lemma": lemma,
            "language": language,
            "provider": "satni",
            "available_languages": available_languages,
            "entries": entries,
        }

    def terminology(self, lemma, language="sme", data=None):
        if data is None:
            data = self.lookup(lemma, language)

        grouped = {}
        available_languages = []

        for item in data.get("conceptList") or []:
            concept_id = item.get("name")
            if not concept_id:
                continue

            if concept_id not in grouped:
                grouped[concept_id] = {
                    "collections": [],
                    "definitions": [],
                    "explanations": [],
                    "terms": [],
                    "term_keys": set(),
                    "definition_keys": set(),
                    "explanation_keys": set(),
                }

            concept = grouped[concept_id]

            for collection in item.get("collections") or []:
                if collection not in concept["collections"]:
                    concept["collections"].append(collection)

            item_languages = []

            for term in item.get("terms") or []:
                expression = term.get("expression") or {}
                text = expression.get("lemma")
                term_language = expression.get("language")

                if not text or not term_language:
                    continue

                if term_language not in available_languages:
                    available_languages.append(term_language)

                if term_language not in item_languages:
                    item_languages.append(term_language)

                key = (
                    text,
                    term_language,
                    expression.get("pos"),
                    term.get("status"),
                    term.get("note"),
                    term.get("source"),
                )

                if key in concept["term_keys"]:
                    continue

                concept["term_keys"].add(key)
                concept["terms"].append(
                    make_terminology_term(
                        text=text,
                        language=term_language,
                        part_of_speech=expression.get("pos"),
                        status=term.get("status"),
                        note=term.get("note"),
                        source=term.get("source"),
                    )
                )

            item_language = item_languages[0] if len(item_languages) == 1 else None
            definition = item.get("definition")

            if definition:
                key = (definition, item_language)
                if key not in concept["definition_keys"]:
                    concept["definition_keys"].add(key)
                    concept["definitions"].append(
                        make_terminology_text(text=definition, language=item_language)
                    )

            explanation = item.get("explanation")

            if explanation:
                key = (explanation, item_language)
                if key not in concept["explanation_keys"]:
                    concept["explanation_keys"].add(key)
                    concept["explanations"].append(
                        make_terminology_text(text=explanation, language=item_language)
                    )

        concepts = [
            make_terminology_concept(
                concept_id=concept_id,
                collections=item["collections"],
                definitions=item["definitions"],
                explanations=item["explanations"],
                terms=item["terms"],
            )
            for concept_id, item in grouped.items()
        ]

        return make_terminology_result(
            lemma=lemma,
            language=language,
            provider="satni",
            available_languages=available_languages,
            concepts=concepts,
        )

    def lexical_info(self, lemma, language="sme"):
        data = self.lookup(lemma, language)

        return {
            "dictionary": self.dictionary(lemma, language, data=data),
            "terminology": self.terminology(lemma, language, data=data),
        }