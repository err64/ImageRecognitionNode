import json

import pytest

from app.json_utils import ModelJsonError, parse_generation_prompts, parse_product_report


def _screen(index: int) -> dict:
    return {
        "screen": index,
        "view": "正面全身",
        "reference_images_used": ["img_front"],
        "color": "black",
        "model_target": "gpt-image-2",
        "prompt_cn": "a▸b▸c▸d▸e▸f▸g",
        "negative_prompt": "negative",
        "key_focus": ["focus"],
        "aspect_ratio": "1:1",
    }


def test_parse_product_report_strips_markdown_fence():
    parsed, text = parse_product_report('```json\n{"garment_type":"dress"}\n```')

    assert parsed == {"garment_type": "dress"}
    assert json.loads(text) == parsed


def test_parse_generation_prompts_requires_six_screens():
    parsed, text = parse_generation_prompts(json.dumps([_screen(i) for i in range(1, 7)], ensure_ascii=False))

    assert [item["screen"] for item in parsed] == [1, 2, 3, 4, 5, 6]
    assert len(json.loads(text)) == 6


def test_parse_generation_prompts_rejects_missing_field():
    bad = [_screen(i) for i in range(1, 7)]
    del bad[0]["negative_prompt"]

    with pytest.raises(ModelJsonError):
        parse_generation_prompts(json.dumps(bad, ensure_ascii=False))
