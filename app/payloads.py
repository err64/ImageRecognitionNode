from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ImagePayload:
    name: str
    mime_type: str
    data_url: str
