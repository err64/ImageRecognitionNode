from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.prompts import DEFAULT_ANALYSIS_PROMPT, DEFAULT_GENERATION_PROMPT


class ServiceConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    polling_enabled: bool = True
    ark_model: str = "doubao-seed-2-0-lite-260215"
    model_target: str = "gpt-image-2"
    country: str = "中国"
    platform: str = "淘宝天猫"
    aspect_ratio: str = "1:1"
    poll_interval_seconds: int = Field(default=120, ge=1)
    max_concurrency: int = Field(default=3, ge=1, le=10)
    analysis_prompt: str = DEFAULT_ANALYSIS_PROMPT
    generation_prompt: str = DEFAULT_GENERATION_PROMPT

    @field_validator(
        "ark_model",
        "model_target",
        "country",
        "platform",
        "aspect_ratio",
        "analysis_prompt",
        "generation_prompt",
    )
    @classmethod
    def not_blank(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("must not be blank")
        return value.strip()


class ConfigStore:
    def __init__(self, path: Path, env_poll_interval: int, env_max_concurrency: int) -> None:
        self.path = path
        self._lock = threading.RLock()
        self._defaults = ServiceConfig(
            poll_interval_seconds=env_poll_interval,
            max_concurrency=env_max_concurrency,
        )

    def ensure_exists(self) -> ServiceConfig:
        with self._lock:
            if self.path.exists():
                return self.load()
            self.save(self._defaults)
            return self._defaults

    def load(self) -> ServiceConfig:
        with self._lock:
            if not self.path.exists():
                return self._defaults
            data = json.loads(self.path.read_text(encoding="utf-8"))
            merged: dict[str, Any] = self._defaults.model_dump()
            merged.update(data)
            return ServiceConfig(**merged)

    def save(self, config: ServiceConfig) -> ServiceConfig:
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp_path = self.path.with_suffix(self.path.suffix + ".tmp")
            tmp_path.write_text(
                json.dumps(config.model_dump(), ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            tmp_path.replace(self.path)
            return config
