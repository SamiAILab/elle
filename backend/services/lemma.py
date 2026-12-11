"""Select a primary lemma from normalized NDS morphology."""

def get_primary_lemma(analysis, fallback):
    analyses = analysis.get("analyses") or []

    # Prefer a full-word analysis over compound components.
    for item in analyses:
        lemma = item.get("lemma")
        tags = item.get("tags") or []
        if not lemma:
            continue

        is_compound_part = "ⓒ" in tags or any(tag.startswith("Cmp/") for tag in tags)
        if not is_compound_part:
            return lemma

    # Fall back to the first available lemma.
    for item in analyses:
        lemma = item.get("lemma")
        if lemma:
            return lemma

    # If morphology finds nothing, Sátni can still try the surface form.
    return fallback