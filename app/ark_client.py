from __future__ import annotations

import asyncio

from app.payloads import ImagePayload


class ArkClient:
    def __init__(self, api_key: str) -> None:
        from volcenginesdkarkruntime import Ark

        self._client = Ark(api_key=api_key)

    async def create_completion(self, *, model: str, prompt: str, images: list[ImagePayload]) -> str:
        content = [
            {"type": "image_url", "image_url": {"url": image.data_url}}
            for image in images
        ]
        content.append({"type": "text", "text": prompt})

        response = await asyncio.to_thread(
            self._client.chat.completions.create,
            model=model,
            messages=[{"role": "user", "content": content}],
        )
        return response.choices[0].message.content
