"""Divvun grammar provider for Sámi Editor."""

import requests

from backend.models.annotation import make_annotation


class DivvunServiceError(Exception):
    pass


class DivvunProvider:
    BASE_URL = "https://api-giellalt.uit.no"
    LANGUAGE_CODES = {"sme": "se"}

    def check(self, text, language="sme"):
        api_language = self.LANGUAGE_CODES.get(language, language)

        try:
            response = requests.post(
                f"{self.BASE_URL}/grammar/{api_language}",
                json={"text": text},
                timeout=10,
            )
            response.raise_for_status()
            data = response.json()
        except (requests.RequestException, ValueError) as error:
            raise DivvunServiceError(str(error)) from error

        annotations = []

        for error in data.get("errs", []):
            annotations.append(
                make_annotation(
                    provider="divvun",
                    annotation_type="spelling" if error.get("error_code") == "typo" else "grammar",
                    severity="error",
                    start=error.get("start_index", 0),
                    end=error.get("end_index", 0),
                    original=error.get("error_text", ""),
                    code=error.get("error_code"),
                    title=error.get("title"),
                    message=error.get("description"),
                    suggestions=error.get("suggestions"),
                )
            )

        return {"text": data.get("text", text), "annotations": annotations}