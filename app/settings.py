from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


load_dotenv()


def _int_env(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw)
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    feishu_app_id: str
    feishu_app_secret: str
    feishu_app_token: str
    feishu_main_table_id: str
    ark_api_key: str
    config_admin_password: str
    poll_interval_seconds: int = 120
    max_concurrency: int = 3
    config_path: Path = Path("data/config.json")

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            feishu_app_id=os.getenv("FEISHU_APP_ID", "").strip(),
            feishu_app_secret=os.getenv("FEISHU_APP_SECRET", "").strip(),
            feishu_app_token=os.getenv("FEISHU_APP_TOKEN", "").strip(),
            feishu_main_table_id=os.getenv("FEISHU_MAIN_TABLE_ID", "").strip(),
            ark_api_key=os.getenv("ARK_API_KEY", "").strip(),
            config_admin_password=os.getenv("CONFIG_ADMIN_PASSWORD", "").strip(),
            poll_interval_seconds=max(1, _int_env("POLL_INTERVAL_SECONDS", 120)),
            max_concurrency=min(10, max(1, _int_env("MAX_CONCURRENCY", 3))),
            config_path=Path(os.getenv("CONFIG_PATH", "data/config.json")),
        )

    def missing_required(self) -> list[str]:
        required = {
            "FEISHU_APP_ID": self.feishu_app_id,
            "FEISHU_APP_SECRET": self.feishu_app_secret,
            "FEISHU_APP_TOKEN": self.feishu_app_token,
            "FEISHU_MAIN_TABLE_ID": self.feishu_main_table_id,
            "ARK_API_KEY": self.ark_api_key,
        }
        return [name for name, value in required.items() if not value]
