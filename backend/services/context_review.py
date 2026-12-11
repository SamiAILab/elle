"""Orchestrate one explicitly requested contextual review experiment."""

import json

from backend.providers.gemini import (GeminiProvider, EXPLANATION_LANGUAGE_INSTRUCTIONS)
from backend.services.context_evidence import (
    ContextEvidenceCollector,
    EvidenceCollectionError,
)
from backend.services.context_lexical import ContextLexicalCollector
from backend.services.lemma import get_primary_lemma


class ContextReviewError(Exception):
    """Requested evidence was unavailable; no Gemini review was performed."""


class ContextReviewService:
    MODES = {
        "gemini": (False, False, False),
        "nds": (True, False, False),
        "divvun": (False, True, False),
        "combined": (True, True, False),
        "lexical": (True, False, True),
        "full": (True, True, True),
    }

    MAX_TEXT_LENGTH = 1000
    MAX_EVIDENCE_LENGTH = 4000

    def __init__(self, collector=None, gemini=None, lexical_collector=None):
        self.collector = (
            collector if collector is not None else ContextEvidenceCollector()
        )
        self.gemini = gemini if gemini is not None else GeminiProvider()
        self.lexical_collector = (
            lexical_collector
            if lexical_collector is not None
            else ContextLexicalCollector()
        )

    def review(self, text, *, mode, language="sme", focus_words=None, explanation_language="en"):
        if not isinstance(mode, str) or mode not in self.MODES:
            raise ValueError("Unsupported contextual review mode.")

        if language != "sme":
            raise ValueError("Only Northern Sámi (sme) is supported.")

        if (not isinstance(explanation_language, str)
            or explanation_language not in EXPLANATION_LANGUAGE_INSTRUCTIONS):
            raise ValueError("Unsupported explanation language.")

        if not isinstance(text, str) or not text.strip():
            raise ValueError("Text must be a non-empty string.")

        if len(text) > self.MAX_TEXT_LENGTH:
            raise ValueError(f"Text exceeds {self.MAX_TEXT_LENGTH} characters.")

        include_nds, include_divvun, include_satni = self.MODES[mode]

        if focus_words is not None and not include_nds:
            raise ValueError("focus_words requires NDS evidence collection.")

        if include_satni and (
            not isinstance(focus_words, (list, tuple))
            or len(focus_words) != 1
            or not isinstance(focus_words[0], str)
        ):
            raise ValueError("Sátni modes require exactly one focus word.")

        evidence = None

        if include_nds or include_divvun:
            evidence = self.collector.collect(
                text,
                language=language,
                focus_words=focus_words,
                include_nds=include_nds,
                include_divvun=include_divvun,
            )

            if include_nds and (
                not evidence or not evidence.get("morphology")
            ):
                raise ContextReviewError(
                    "NDS returned no analyses; Gemini was not called."
                )

            if include_divvun and (
                not evidence or "grammar" not in evidence
            ):
                raise ContextReviewError(
                    "Divvun evidence is missing; Gemini was not called."
                )

        if include_satni:
            target = focus_words[0].casefold()

            matching = next(
                (
                    entry
                    for entry in evidence["morphology"]
                    if entry["word"].casefold() == target
                ),
                None,
            )

            if matching is None:
                raise ContextReviewError(
                    "The selected word has no NDS analysis; Gemini was not called."
                )

            lemma = get_primary_lemma(matching, matching["word"])

            evidence["lexical"] = self.lexical_collector.collect(
                lemma,
                language=language,
            )

        if evidence and len(json.dumps(evidence, ensure_ascii=False)) > self.MAX_EVIDENCE_LENGTH:
            raise EvidenceCollectionError(
                "Combined linguistic evidence exceeds the size limit."
            )

        gemini_options = {
            "language": language,
            "evidence": evidence,
        }

        if explanation_language != "en":
            gemini_options["explanation_language"] = explanation_language

        result = self.gemini.review(text, **gemini_options)

        return {
            "mode": mode,
            "evidence_summary": {
                "nds_words": [
                    entry["word"]
                    for entry in evidence.get("morphology", [])
                ] if evidence else [],
                "divvun_checked": bool(evidence and "grammar" in evidence),
                "divvun_findings": (
                    len(evidence["grammar"]["annotations"])
                    if evidence and "grammar" in evidence
                    else None
                ),
                "satni_checked": bool(evidence and "lexical" in evidence),
                "satni_lemma": (
                    evidence["lexical"]["lemma"]
                    if evidence and "lexical" in evidence
                    else None
                ),
                "satni_dictionary_entries": (
                    len(evidence["lexical"]["dictionary"])
                    if evidence and "lexical" in evidence
                    else None
                ),
                "satni_concepts": (
                    len(evidence["lexical"]["terminology"])
                    if evidence and "lexical" in evidence
                    else None
                ),
                "satni_truncated": (
                    evidence["lexical"]["truncated"]
                    if evidence and "lexical" in evidence
                    else None
                ),
            },
            "review": result,
        }