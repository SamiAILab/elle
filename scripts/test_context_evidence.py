"""Inspect live NDS morphology evidence without sending a request to Gemini."""

import argparse
import json

from backend.services.context_evidence import ContextEvidenceCollector, EvidenceCollectionError


SAMPLE = "Mun hálan davvisámegielba."


def main():
    parser = argparse.ArgumentParser(description="Manual NDS evidence collection test (no Gemini call).")

    parser.add_argument("--live", action="store_true", help="Explicitly authorize NDS lookups.")
    parser.add_argument("--all-words", action="store_true", help="Analyze all three words instead of the problematic word.")

    args = parser.parse_args()

    if not args.live:
        print("No external request made. Run with --live to query NDS.")
        return

    # Standalone scripts bypass app.py, where TLS trust is normally configured.
    import truststore
    truststore.inject_into_ssl()

    focus_words = None if args.all_words else ["davvisámegielba"]

    print(f"Sentence: {SAMPLE}")
    print("Collecting NDS evidence only; Gemini will not be called.")

    try:
        evidence = ContextEvidenceCollector().collect(SAMPLE, focus_words=focus_words)

        if evidence is not None:
            from backend.providers.gemini import validate_evidence
            validate_evidence(evidence)

    except (ValueError, EvidenceCollectionError) as exc:
        print(f"Evidence test failed: {exc}")
        return

    print(json.dumps(evidence, ensure_ascii=False, indent=2))

    if evidence is None:
        print("NDS returned no analyses for the selected words; this does not prove they are invalid.")


if __name__ == "__main__":
    main()