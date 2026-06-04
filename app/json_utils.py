from __future__ import annotations

import json
import re
from typing import Any


REQUIRED_PROMPT_FIELDS = {
    "screen",
    "view",
    "reference_images_used",
    "color",
    "model_target",
    "prompt_cn",
    "negative_prompt",
    "key_focus",
    "aspect_ratio",
}


class ModelJsonError(ValueError):
    pass


def extract_json_text(raw: str) -> str:
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)
        text = text.strip()

    try:
        json.loads(text)
        return text
    except json.JSONDecodeError:
        pass

    candidates: list[tuple[int, int]] = []
    if "{" in text and "}" in text:
        candidates.append((text.find("{"), text.rfind("}") + 1))
    if "[" in text and "]" in text:
        candidates.append((text.find("["), text.rfind("]") + 1))

    for start, end in sorted(candidates, key=lambda item: item[0]):
        if start >= 0 and end > start:
            candidate = text[start:end].strip()
            try:
                json.loads(candidate)
                return candidate
            except json.JSONDecodeError:
                continue

    raise ModelJsonError("model output is not valid JSON")


def parse_product_report(raw: str) -> tuple[dict[str, Any], str]:
    text = extract_json_text(raw)
    parsed = json.loads(text)
    if not isinstance(parsed, dict):
        raise ModelJsonError("product_report must be a JSON object")
    return parsed, json.dumps(parsed, ensure_ascii=False, indent=2)


def parse_generation_prompts(raw: str) -> tuple[list[dict[str, Any]], str]:
    text = extract_json_text(raw)
    parsed = json.loads(text)
    if not isinstance(parsed, list) or len(parsed) != 6:
        raise ModelJsonError("generation prompt output must be an array of length 6")

    screens = []
    for index, item in enumerate(parsed, start=1):
        if not isinstance(item, dict):
            raise ModelJsonError(f"screen {index} must be an object")
        missing = REQUIRED_PROMPT_FIELDS - set(item)
        if missing:
            raise ModelJsonError(f"screen {index} missing fields: {', '.join(sorted(missing))}")
        screens.append(item.get("screen"))

    if screens != [1, 2, 3, 4, 5, 6]:
        raise ModelJsonError("screen values must be exactly 1..6 in order")

    return parsed, json.dumps(parsed, ensure_ascii=False, indent=2)
