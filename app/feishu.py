from __future__ import annotations

import base64
import mimetypes
import time
from typing import Any

import httpx

from app.payloads import ImagePayload


FIELD_ORIGINAL_IMAGES = "原图"
FIELD_STATUS = "状态"
FIELD_REPORT = "识图报告"
FIELD_GENERATION_PROMPT = "生图文案"
FIELD_GATEWAY_LOG = "网关日志"

STATUS_PENDING = "待处理"

REQUIRED_FIELDS = {
    FIELD_ORIGINAL_IMAGES,
    FIELD_STATUS,
    FIELD_REPORT,
    FIELD_GENERATION_PROMPT,
    FIELD_GATEWAY_LOG,
}


class FeishuError(RuntimeError):
    pass


class FeishuClient:
    def __init__(
        self,
        app_id: str,
        app_secret: str,
        app_token: str,
        table_id: str,
        *,
        timeout_seconds: float = 60.0,
    ) -> None:
        self.app_id = app_id
        self.app_secret = app_secret
        self.app_token = app_token
        self.table_id = table_id
        self.base_url = "https://open.feishu.cn/open-apis"
        self._token: str | None = None
        self._token_expires_at = 0.0
        self._client = httpx.AsyncClient(timeout=timeout_seconds, follow_redirects=True)

    async def close(self) -> None:
        await self._client.aclose()

    async def _tenant_access_token(self) -> str:
        now = time.time()
        if self._token and now < self._token_expires_at - 60:
            return self._token

        response = await self._client.post(
            f"{self.base_url}/auth/v3/tenant_access_token/internal",
            json={"app_id": self.app_id, "app_secret": self.app_secret},
        )
        data = self._decode_response(response)
        self._token = data["tenant_access_token"]
        self._token_expires_at = now + int(data.get("expire", 7200))
        return self._token

    async def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {await self._tenant_access_token()}"}

    @staticmethod
    def _decode_response(response: httpx.Response) -> dict[str, Any]:
        try:
            data = response.json()
        except ValueError as exc:
            response.raise_for_status()
            raise FeishuError("Feishu response was not JSON") from exc
        if data.get("code", 0) != 0:
            raise FeishuError(f"Feishu API error code={data.get('code')} msg={data.get('msg')}")
        return data.get("data") or data

    async def list_fields(self) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        page_token: str | None = None
        while True:
            params: dict[str, Any] = {"page_size": 100}
            if page_token:
                params["page_token"] = page_token
            response = await self._client.get(
                f"{self.base_url}/bitable/v1/apps/{self.app_token}/tables/{self.table_id}/fields",
                headers=await self._headers(),
                params=params,
            )
            data = self._decode_response(response)
            items.extend(data.get("items", []))
            if not data.get("has_more"):
                return items
            page_token = data.get("page_token")

    async def validate_required_fields(self) -> None:
        fields = await self.list_fields()
        names = {field.get("field_name") for field in fields}
        missing = sorted(REQUIRED_FIELDS - names)
        if missing:
            raise FeishuError(f"missing required fields: {', '.join(missing)}")

    async def list_records(self) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        page_token: str | None = None
        while True:
            params: dict[str, Any] = {"page_size": 500}
            if page_token:
                params["page_token"] = page_token
            response = await self._client.get(
                f"{self.base_url}/bitable/v1/apps/{self.app_token}/tables/{self.table_id}/records",
                headers=await self._headers(),
                params=params,
            )
            data = self._decode_response(response)
            items.extend(data.get("items", []))
            if not data.get("has_more"):
                return items
            page_token = data.get("page_token")

    async def update_record(self, record_id: str, fields: dict[str, Any]) -> None:
        response = await self._client.put(
            f"{self.base_url}/bitable/v1/apps/{self.app_token}/tables/{self.table_id}/records/{record_id}",
            headers=await self._headers(),
            json={"fields": fields},
        )
        self._decode_response(response)

    async def download_attachment(self, attachment: dict[str, Any]) -> ImagePayload:
        url = attachment.get("url")
        if not url:
            file_token = attachment.get("file_token")
            if not file_token:
                raise FeishuError("attachment missing file_token/url")
            url = f"{self.base_url}/drive/v1/medias/{file_token}/download"

        response = await self._client.get(url, headers=await self._headers())
        response.raise_for_status()

        name = str(attachment.get("name") or attachment.get("file_token") or "image")
        mime_type = str(
            attachment.get("type")
            or response.headers.get("content-type", "").split(";", 1)[0]
            or mimetypes.guess_type(name)[0]
            or "application/octet-stream"
        )
        encoded = base64.b64encode(response.content).decode("ascii")
        return ImagePayload(name=name, mime_type=mime_type, data_url=f"data:{mime_type};base64,{encoded}")


def record_field(record: dict[str, Any], field_name: str) -> Any:
    fields = record.get("fields") or {}
    return fields.get(field_name)


def has_original_images(record: dict[str, Any]) -> bool:
    value = record_field(record, FIELD_ORIGINAL_IMAGES)
    return isinstance(value, list) and len(value) > 0


def missing_output_fields(record: dict[str, Any]) -> bool:
    return not record_field(record, FIELD_REPORT) or not record_field(record, FIELD_GENERATION_PROMPT)


def is_pending_with_original_images(record: dict[str, Any]) -> bool:
    return (
        record_field(record, FIELD_STATUS) == STATUS_PENDING
        and has_original_images(record)
        and missing_output_fields(record)
    )
