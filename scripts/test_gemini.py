"""Run explicit Gemini comparisons with optional backend-collected evidence."""

import argparse
import json

from backend.providers.gemini import GeminiProvider, GeminiServiceError
from backend.services.context_evidence import ContextEvidenceCollector, EvidenceCollectionError


SAMPLES = {
    "original": "Mun hálat davvvisámegiela.",
    "correct": "Mun hálan davvisámegiela.",
    "divvun-missed": "Mun hálan davvisámegielba."
}

NDS_EVIDENCE = {
    "morphology": [
        {
            "word": "davvisámegielba",
            "provider": "nds",
            "analyses": [
                {"lemma": "davvisámegiel", "tags": ["A", "Attr", "Foc/ba"]}
            ]
        },
        {
            "word": "davvisámegiela",
            "provider": "nds",
            "analyses": [
                {"lemma": "davvisámegiella", "tags": ["N", "Sg", "Acc"]},
                {"lemma": "davvisámegiella", "tags": ["N", "Sg", "Gen"]}
            ]
        }
    ]
}


def main():
    parser = argparse.ArgumentParser(
        description="Manual Gemini contextual review (paid API request)."
    )

    source = parser.add_mutually_exclusive_group()
    source.add_argument("--sample", choices=SAMPLES, default="original")
    source.add_argument("--text", help="Custom non-sensitive Northern Sámi text.")

    nds_options = parser.add_mutually_exclusive_group()
    nds_options.add_argument(
        "--with-nds",
        action="store_true",
        help="Use the saved NDS snapshot."
    )
    nds_options.add_argument(
        "--auto-nds",
        action="store_true",
        help="Collect NDS analyses from input text."
    )

    parser.add_argument(
        "--with-divvun",
        action="store_true",
        help="Check the text using Divvun."
    )
    parser.add_argument(
        "--focus-word",
        action="append",
        metavar="WORD",
        help="NDS focus word (repeatable)."
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="Authorize external calls, including one paid Gemini request."
    )

    args = parser.parse_args()

    if args.with_nds and (args.text is not None or args.sample != "divvun-missed"):
        parser.error("--with-nds requires --sample divvun-missed.")

    if args.with_nds and args.with_divvun:
        parser.error("Use --auto-nds with --with-divvun, not the saved NDS snapshot.")

    if args.focus_word and not args.auto_nds:
        parser.error("--focus-word requires --auto-nds.")

    if not args.live:
        print("No external requests made. Use --live to authorize the experiment.")
        return

    # Standalone scripts bypass app.py, where TLS trust is normally configured.
    import truststore
    truststore.inject_into_ssl()

    text = args.text if args.text is not None else SAMPLES[args.sample]
    print(f"Reviewing: {text}")

    try:
        if args.with_nds:
            evidence = NDS_EVIDENCE
            print("Evidence: saved NDS snapshot")

        elif args.auto_nds or args.with_divvun:
            print("Collecting live linguistic evidence...")

            evidence = ContextEvidenceCollector().collect(
                text,
                focus_words=args.focus_word,
                include_nds=args.auto_nds,
                include_divvun=args.with_divvun
            )

            if evidence is None:
                print("NDS returned no analyses. No Gemini request made.")
                return

            print(json.dumps(evidence, ensure_ascii=False, indent=2))

        else:
            evidence = None
            print("Evidence: none (Gemini-only baseline)")

        print("Sending one request to Gemini (may incur a paid API charge).")

        result = GeminiProvider().review(
            text,
            evidence=evidence
        )

    except (GeminiServiceError, EvidenceCollectionError, ValueError) as exc:
        print(f"Test failed: {exc}")
        return

    print("\nGemini result:")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()