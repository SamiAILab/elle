"""Normalize one selected Sátni lookup into bounded contextual evidence."""

import json

from backend.providers.satni import SatniProvider, SatniServiceError
from backend.services.context_evidence import EvidenceCollectionError


class ContextLexicalCollector:
    MAX_DICTIONARY_ENTRIES = 3
    MAX_TRANSLATIONS = 4
    MAX_CONCEPTS = 2
    MAX_TERMS = 8
    MAX_DEFINITIONS = 2
    MAX_TEXT_LENGTH = 240
    MAX_EVIDENCE_LENGTH = 2500

    def __init__(self, satni=None):
        self.satni = satni if satni is not None else SatniProvider()

    def collect(self, lemma, language="sme"):
        """Make one Sátni request for a selected lemma; never calls Gemini."""
        if language != "sme":
            raise ValueError("Only Northern Sámi (sme) is supported.")

        if not isinstance(lemma, str) or not 1 <= len(lemma.strip()) <= 100:
            raise ValueError("Lemma must be a non-empty string of at most 100 characters.")

        try:
            result = self.satni.lexical_info(lemma, language=language)
        except SatniServiceError as exc:
            raise EvidenceCollectionError("Sátni lookup failed.") from exc

        if not isinstance(result, dict):
            raise EvidenceCollectionError("Invalid Sátni response.")

        dictionary = result.get("dictionary")
        terminology = result.get("terminology")

        if not all(isinstance(item, dict) for item in (dictionary, terminology)):
            raise EvidenceCollectionError("Invalid Sátni dictionary or terminology response.")

        if any(
            item.get("provider") != "satni" or item.get("lemma") != lemma
            for item in (dictionary, terminology)
        ):
            raise EvidenceCollectionError("Sátni response source or lemma mismatch.")

        entries = dictionary.get("entries")
        concepts = terminology.get("concepts")

        if not isinstance(entries, list) or not isinstance(concepts, list):
            raise EvidenceCollectionError("Invalid Sátni entries or concepts.")

        truncated = (
            len(entries) > self.MAX_DICTIONARY_ENTRIES
            or len(concepts) > self.MAX_CONCEPTS
        )

        dictionary_out = []

        for item in entries[:self.MAX_DICTIONARY_ENTRIES]:
            if not isinstance(item, dict) or not isinstance(item.get("translations"), list):
                raise EvidenceCollectionError("Invalid Sátni dictionary entry.")

            source = self._short(item.get("source"), 100)
            translations = item["translations"]
            truncated |= len(translations) > self.MAX_TRANSLATIONS

            selected = []

            for translation in translations[:self.MAX_TRANSLATIONS]:
                if not isinstance(translation, dict):
                    raise EvidenceCollectionError("Invalid Sátni translation.")

                selected.append({
                    "text": self._short(translation.get("text"), self.MAX_TEXT_LENGTH),
                    "language": self._short(translation.get("language"), 12),
                })

            if selected:
                dictionary_out.append({
                    "source": source,
                    "translations": selected
                })

        terminology_out = []

        for item in concepts[:self.MAX_CONCEPTS]:
            if not isinstance(item, dict):
                raise EvidenceCollectionError("Invalid Sátni terminology concept.")

            terms = item.get("terms")
            definitions = item.get("definitions")

            if not isinstance(terms, list) or not isinstance(definitions, list):
                raise EvidenceCollectionError("Invalid Sátni terminology fields.")

            truncated |= (
                len(terms) > self.MAX_TERMS
                or len(definitions) > self.MAX_DEFINITIONS
            )

            normalized_terms = []

            for term in terms[:self.MAX_TERMS]:
                if not isinstance(term, dict):
                    raise EvidenceCollectionError("Invalid Sátni term.")

                status = term.get("status")
                source = term.get("source")

                if status is not None:
                    status = self._short(status, 60)

                if source is not None:
                    source = self._short(source, 100)

                normalized_terms.append({
                    "text": self._short(term.get("text"), self.MAX_TEXT_LENGTH),
                    "language": self._short(term.get("language"), 12),
                    "status": status,
                    "source": source,
                })

            normalized_definitions = []

            for definition in definitions[:self.MAX_DEFINITIONS]:
                if not isinstance(definition, dict):
                    raise EvidenceCollectionError("Invalid Sátni definition.")

                definition_language = definition.get("language")

                if definition_language is not None:
                    definition_language = self._short(definition_language, 12)

                normalized_definitions.append({
                    "text": self._short(
                        definition.get("text"),
                        self.MAX_TEXT_LENGTH
                    ),
                    "language": definition_language,
                })

            terminology_out.append({
                "id": self._short(item.get("id"), 160),
                "terms": normalized_terms,
                "definitions": normalized_definitions,
            })

        evidence = {
            "provider": "satni",
            "status": "completed",
            "lemma": lemma,
            "dictionary": dictionary_out,
            "terminology": terminology_out,
            "truncated": bool(truncated),
        }

        if len(json.dumps(evidence, ensure_ascii=False)) > self.MAX_EVIDENCE_LENGTH:
            raise EvidenceCollectionError("Sátni evidence exceeds the size limit.")

        return evidence

    @staticmethod
    def _short(value, limit):
        if (
            not isinstance(value, str)
            or not value.strip()
            or len(value) > limit
        ):
            raise EvidenceCollectionError("Invalid or oversized Sátni text field.")

        return value