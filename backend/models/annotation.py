"""Sámi Editor annotation model."""


def make_annotation(
    *,
    provider,
    annotation_type,
    severity="warning",
    start,
    end,
    original,
    code=None,
    title=None,
    message=None,
    suggestions=None,
    metadata=None,
):
    return {
        "id": f"{provider}:{annotation_type}:{code or ''}:{start}:{end}",
        "provider": provider,
        "type": annotation_type,
        "severity": severity,
        "from": start,
        "to": end,
        "original": original,
        "code": code,
        "title": title,
        "message": message,
        "suggestions": suggestions or [],
        "metadata": metadata or {},
    }
