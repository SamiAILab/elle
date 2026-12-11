"""Collect bounded NDS and Divvun evidence for contextual review experiments."""

import json
import re

from backend.providers.divvun import DivvunProvider, DivvunServiceError
from backend.providers.nds import NDSProvider, NDSServiceError


class EvidenceCollectionError(Exception):
    """A provider failed or returned unusable evidence."""


WORD_PATTERN = re.compile(r"[^\W\d_]+(?:[-'’][^\W\d_]+)*", re.UNICODE)


class ContextEvidenceCollector:
    MAX_TEXT_LENGTH = 1000
    MAX_WORDS = 4
    MAX_ANALYSES = 10
    MAX_ANNOTATIONS = 5
    MAX_SUGGESTIONS = 5
    MAX_EVIDENCE_LENGTH = 4000

    def __init__(self, nds=None, divvun=None):
        self.nds = nds if nds is not None else NDSProvider()
        self.divvun = divvun if divvun is not None else DivvunProvider()

    def collect(self, text, language="sme", focus_words=None, *, include_nds=True, include_divvun=False):
        """Collect a small evidence sample without calling Gemini.

        NDS-only remains the default. Focus words override automatic selection.
        In combined mode, Divvun findings take priority for NDS sampling.
        Unselected words are not morphologically analyzed.
        """
        if language != "sme":
            raise ValueError("Only Northern Sámi (sme) is supported.")
        if not isinstance(text, str) or not text.strip():
            raise ValueError("Text must be a non-empty string.")
        if len(text) > self.MAX_TEXT_LENGTH:
            raise ValueError(f"Text exceeds {self.MAX_TEXT_LENGTH} characters.")
        if not isinstance(include_nds, bool) or not isinstance(include_divvun, bool):
            raise ValueError("Provider selections must be boolean.")
        if not include_nds and not include_divvun:
            raise ValueError("Select at least one evidence provider.")
        if not include_nds and focus_words is not None:
            raise ValueError("focus_words requires NDS evidence collection.")

        # Validate NDS focus/selection before any external requests.
        if include_nds:
            self._select_words(text, focus_words)

        grammar = self._collect_divvun(text, language) if include_divvun else None
        evidence = {}

        if include_nds:
            annotations = grammar["annotations"] if grammar else ()
            words = self._select_words(text, focus_words, annotations=annotations)
            morphology = []

            for word in words:
                try:
                    result = self.nds.analyze(word, language=language)
                except NDSServiceError as exc:
                    raise EvidenceCollectionError(f"NDS lookup failed for '{word}'.") from exc

                if not isinstance(result, dict) or not isinstance(result.get("analyses"), list):
                    raise EvidenceCollectionError(f"Invalid NDS response for '{word}'.")

                analyses = []

                for analysis in result["analyses"][:self.MAX_ANALYSES]:
                    if not isinstance(analysis, dict):
                        raise EvidenceCollectionError(f"Invalid NDS analysis for '{word}'.")

                    lemma = analysis.get("lemma")
                    tags = analysis.get("tags")

                    if (
                        not isinstance(lemma, str) or not 1 <= len(lemma) <= 100
                        or not isinstance(tags, list) or not 1 <= len(tags) <= 10
                        or any(not isinstance(tag, str) or not 1 <= len(tag) <= 32 for tag in tags)
                    ):
                        raise EvidenceCollectionError(f"Invalid NDS analysis fields for '{word}'.")

                    analyses.append({
                        "lemma": lemma,
                        "tags": tags
                    })

                if analyses:
                    morphology.append({
                        "word": word,
                        "provider": "nds",
                        "analyses": analyses
                    })

            if morphology:
                evidence["morphology"] = morphology

        if grammar is not None:
            evidence["grammar"] = grammar

        if not evidence:
            return None

        if len(json.dumps(evidence, ensure_ascii=False)) > self.MAX_EVIDENCE_LENGTH:
            raise EvidenceCollectionError("Collected linguistic evidence exceeds the size limit.")

        return evidence

    def _collect_divvun(self, text, language):
        try:
            result = self.divvun.check(text, language=language)
        except DivvunServiceError as exc:
            raise EvidenceCollectionError("Divvun grammar check failed.") from exc

        if (
            not isinstance(result, dict)
            or result.get("text") != text
            or not isinstance(result.get("annotations"), list)
        ):
            raise EvidenceCollectionError("Invalid Divvun response or mismatched checked text.")

        annotations = result["annotations"]

        if len(annotations) > self.MAX_ANNOTATIONS:
            raise EvidenceCollectionError("Divvun returned too many annotations for this experiment.")

        normalized = []

        for item in annotations:
            if (
                not isinstance(item, dict)
                or not isinstance(item.get("type"), str)
                or item["type"] not in {"grammar", "spelling"}
            ):
                raise EvidenceCollectionError("Invalid Divvun annotation type.")

            start = item.get("from")
            end = item.get("to")
            original = item.get("original")

            if (
                type(start) is not int or type(end) is not int
                or not 0 <= start < end <= len(text)
                or not isinstance(original, str) or not 1 <= len(original) <= 100
                or text[start:end] != original
            ):
                raise EvidenceCollectionError("Divvun annotation range does not match the checked text.")

            code = item.get("code")
            message = item.get("message")
            suggestions = item.get("suggestions", [])

            if code is not None and (not isinstance(code, str) or len(code) > 80):
                raise EvidenceCollectionError("Invalid Divvun error code.")
            if message is not None and (not isinstance(message, str) or len(message) > 300):
                raise EvidenceCollectionError("Invalid Divvun explanation.")
            if not isinstance(suggestions, list):
                raise EvidenceCollectionError("Invalid Divvun suggestions.")

            selected_suggestions = suggestions[:self.MAX_SUGGESTIONS]

            if any(not isinstance(s, str) or not 1 <= len(s) <= 100 for s in selected_suggestions):
                raise EvidenceCollectionError("Invalid Divvun suggestion.")

            normalized.append({
                "type": item["type"],
                "from": start,
                "to": end,
                "original": original,
                "code": code,
                "message": message,
                "suggestions": selected_suggestions
            })

        return {
            "provider": "divvun",
            "status": "completed",
            "annotations": normalized
        }

    def _select_words(self, text, focus_words, annotations=()):
        """Select at most four distinct words; give Divvun findings priority.

        This is a bounded sample, not a claim of full morphological coverage.
        """
        unique_words = {}

        for match in WORD_PATTERN.finditer(text):
            word = match.group()
            unique_words.setdefault(word.casefold(), word)

        if focus_words is not None:
            if not isinstance(focus_words, (list, tuple)) or not focus_words:
                raise ValueError("focus_words must be a non-empty list of words.")

            selected = []
            seen = set()

            for word in focus_words:
                if not isinstance(word, str) or word.casefold() not in unique_words:
                    raise ValueError("Every focus word must occur as a complete word in the text.")

                key = word.casefold()

                if key not in seen:
                    seen.add(key)
                    selected.append(unique_words[key])

            if len(selected) > self.MAX_WORDS:
                raise ValueError(f"Select at most {self.MAX_WORDS} distinct focus words.")

            return selected

        if not unique_words:
            raise ValueError("No analyzable words found.")

        prioritized = []
        seen = set()

        # Give priority to words occurring in Divvun's actual error spans.
        for annotation in annotations:
            for match in WORD_PATTERN.finditer(annotation["original"]):
                key = match.group().casefold()

                if key in unique_words and key not in seen:
                    prioritized.append(key)
                    seen.add(key)

                    if len(prioritized) == self.MAX_WORDS:
                        break

            if len(prioritized) == self.MAX_WORDS:
                break

        # Fill unused slots with a deterministic spread across the text.
        remaining = [key for key in unique_words if key not in seen]
        slots = self.MAX_WORDS - len(prioritized)

        if slots > 0:
            prioritized.extend(self._spread(remaining, slots))

        # Return selected words in document order.
        chosen = set(prioritized)

        return [word for key, word in unique_words.items() if key in chosen]

    @staticmethod
    def _spread(words, count):
        """Choose a deterministic spread, including both ends when possible."""
        if count <= 0:
            return []

        if len(words) <= count:
            return words

        if count == 1:
            return [words[(len(words) - 1) // 2]]

        last = len(words) - 1

        return [words[round(index * last / (count - 1))] for index in range(count)]