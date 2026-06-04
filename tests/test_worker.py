import json

import pytest

from app.config_store import ConfigStore
from app.feishu import FIELD_GENERATION_PROMPT, FIELD_REPORT, FIELD_STATUS
from app.payloads import ImagePayload
from app.worker import ProcessingWorker


def generation_payload() -> str:
    items = []
    for index in range(1, 7):
        items.append(
            {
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
        )
    return json.dumps(items, ensure_ascii=False)


class FakeFeishu:
    def __init__(self, records):
        self.records = records
        self.updates = []

    async def list_records(self):
        return self.records

    async def update_record(self, record_id, fields):
        self.updates.append((record_id, fields))

    async def download_attachment(self, attachment):
        return ImagePayload(
            name=attachment["name"],
            mime_type="image/png",
            data_url="data:image/png;base64,ZmFrZQ==",
        )


class FakeArk:
    def __init__(self, outputs):
        self.outputs = list(outputs)
        self.calls = []

    async def create_completion(self, *, model, prompt, images):
        self.calls.append({"model": model, "prompt": prompt, "image_count": len(images)})
        return self.outputs.pop(0)


def make_worker(tmp_path, feishu, ark):
    store = ConfigStore(tmp_path / "config.json", env_poll_interval=120, env_max_concurrency=3)
    store.ensure_exists()
    return ProcessingWorker(
        config_store=store,
        feishu=feishu,
        ark_factory=lambda: ark,
        missing_env=[],
    )


@pytest.mark.asyncio
async def test_worker_processes_pending_record_successfully(tmp_path):
    feishu = FakeFeishu(
        [
            {
                "record_id": "rec1",
                "fields": {"状态": "待处理", "原图": [{"name": "front.png"}], "公司款号": "SKU-1"},
            },
            {
                "record_id": "rec2",
                "fields": {"状态": "已完成", "原图": [{"name": "done.png"}]},
            },
        ]
    )
    ark = FakeArk(['{"garment_type":"dress"}', generation_payload()])
    worker = make_worker(tmp_path, feishu, ark)

    result = await worker.run_once(trigger="test")

    assert result["matched"] == 1
    assert result["succeeded"] == 1
    final_update = feishu.updates[-1][1]
    assert FIELD_STATUS not in final_update
    assert json.loads(final_update[FIELD_REPORT]) == {"garment_type": "dress"}
    assert len(json.loads(final_update[FIELD_GENERATION_PROMPT])) == 6
    assert len(ark.calls) == 2
    assert "product_report" in ark.calls[1]["prompt"]


@pytest.mark.asyncio
async def test_worker_marks_partial_failed_when_second_output_is_invalid(tmp_path):
    feishu = FakeFeishu(
        [
            {
                "record_id": "rec1",
                "fields": {"状态": "待处理", "原图": [{"name": "front.png"}]},
            }
        ]
    )
    ark = FakeArk(['{"garment_type":"dress"}', "not json", "also not json"])
    worker = make_worker(tmp_path, feishu, ark)

    result = await worker.run_once(trigger="test")

    assert result["partial_failed"] == 1
    final_update = feishu.updates[-1][1]
    assert FIELD_STATUS not in final_update
    assert json.loads(final_update[FIELD_REPORT]) == {"garment_type": "dress"}
    assert FIELD_GENERATION_PROMPT not in final_update


@pytest.mark.asyncio
async def test_worker_skips_pending_record_when_outputs_already_exist(tmp_path):
    feishu = FakeFeishu(
        [
            {
                "record_id": "rec1",
                "fields": {
                    "状态": "待处理",
                    "原图": [{"name": "front.png"}],
                    "识图报告": "{}",
                    "生图文案": "[]",
                },
            }
        ]
    )
    ark = FakeArk([])
    worker = make_worker(tmp_path, feishu, ark)

    result = await worker.run_once(trigger="test")

    assert result["matched"] == 0
    assert feishu.updates == []
    assert ark.calls == []
