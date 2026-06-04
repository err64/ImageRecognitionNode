import pytest
import httpx

from app.feishu import FeishuClient, is_pending_with_original_images


def test_is_pending_with_original_images_filters_records():
    assert is_pending_with_original_images({"fields": {"状态": "待处理", "原图": [{"name": "a.png"}]}})
    assert not is_pending_with_original_images({"fields": {"状态": "处理中", "原图": [{"name": "a.png"}]}})
    assert not is_pending_with_original_images({"fields": {"状态": "待处理", "原图": []}})
    assert not is_pending_with_original_images({"fields": {"状态": "待处理"}})
    assert not is_pending_with_original_images(
        {"fields": {"状态": "待处理", "原图": [{"name": "a.png"}], "识图报告": "{}", "生图文案": "[]"}}
    )


@pytest.mark.asyncio
async def test_download_attachment_returns_data_url_with_mime_type():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/auth/v3/tenant_access_token/internal"):
            return httpx.Response(
                200,
                json={"code": 0, "tenant_access_token": "tenant-token", "expire": 7200},
            )
        if request.url.path.endswith("/drive/v1/medias/file-token/download"):
            assert request.headers["authorization"] == "Bearer tenant-token"
            return httpx.Response(200, content=b"png-bytes", headers={"content-type": "image/png"})
        return httpx.Response(404)

    client = FeishuClient("app", "secret", "app-token", "table")
    await client._client.aclose()
    client._client = httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=True)

    image = await client.download_attachment(
        {"file_token": "file-token", "name": "front.png", "type": "image/png"}
    )

    assert image.name == "front.png"
    assert image.mime_type == "image/png"
    assert image.data_url == "data:image/png;base64,cG5nLWJ5dGVz"
    await client.close()
