from __future__ import annotations

import asyncio
import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Awaitable, Callable

from app.ark_client import ArkClient
from app.config_store import ConfigStore, ServiceConfig
from app.feishu import (
    FIELD_GATEWAY_LOG,
    FIELD_GENERATION_PROMPT,
    FIELD_ORIGINAL_IMAGES,
    FIELD_REPORT,
    FeishuClient,
    is_pending_with_original_images,
    record_field,
)
from app.json_utils import ModelJsonError, parse_generation_prompts, parse_product_report
from app.payloads import ImagePayload


class ProcessingError(RuntimeError):
    pass


@dataclass
class WorkerState:
    configured: bool = False
    polling_enabled: bool = True
    running: bool = False
    in_flight: int = 0
    last_run_started_at: str | None = None
    last_run_finished_at: str | None = None
    last_error: str | None = None
    last_result: dict[str, Any] = field(default_factory=dict)
    missing_env: list[str] = field(default_factory=list)

    def snapshot(self) -> dict[str, Any]:
        return {
            "configured": self.configured,
            "polling_enabled": self.polling_enabled,
            "running": self.running,
            "in_flight": self.in_flight,
            "last_run_started_at": self.last_run_started_at,
            "last_run_finished_at": self.last_run_finished_at,
            "last_error": self.last_error,
            "last_result": self.last_result,
            "missing_env": self.missing_env,
        }


def now_text() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def safe_error_message(error: BaseException) -> str:
    text = str(error)
    text = re.sub(r"data:image/[a-zA-Z0-9.+-]+;base64,[A-Za-z0-9+/=\r\n]+", "[base64-image]", text)
    text = re.sub(r"https://\S+", "[url]", text)
    text = re.sub(r"Bearer\s+\S+", "Bearer [redacted]", text, flags=re.IGNORECASE)
    return text[:800]


def build_generation_prompt(config: ServiceConfig, product_report: dict[str, Any]) -> str:
    report_text = json.dumps(product_report, ensure_ascii=False, indent=2)
    return (
        f"{config.generation_prompt}\n\n"
        "## 本次输入\n"
        f"country: {config.country}\n"
        f"platform: {config.platform}\n"
        f"ratio: {config.aspect_ratio}\n"
        f"model_target: {config.model_target}\n"
        "ref_images: 本次仅提供原图附件数组；请只引用实际提供的图片，不要引用空视角。\n"
        "product_report:\n"
        f"{report_text}"
    )


class ProcessingWorker:
    def __init__(
        self,
        *,
        config_store: ConfigStore,
        feishu: FeishuClient | None,
        ark_factory: Callable[[], ArkClient] | None,
        missing_env: list[str],
    ) -> None:
        self.config_store = config_store
        self.feishu = feishu
        self.ark_factory = ark_factory
        self.state = WorkerState(configured=not missing_env, missing_env=missing_env)
        self._run_lock = asyncio.Lock()
        self._stop_event = asyncio.Event()
        self._loop_task: asyncio.Task[None] | None = None
        self._ark: ArkClient | None = None

    async def start(self) -> None:
        self.config_store.ensure_exists()
        if not self.state.configured:
            self.state.last_error = f"missing required env: {', '.join(self.state.missing_env)}"
            return
        assert self.feishu is not None
        await self.feishu.validate_required_fields()
        self._loop_task = asyncio.create_task(self._poll_loop(), name="feishu-poll-loop")

    async def stop(self) -> None:
        self._stop_event.set()
        if self._loop_task:
            self._loop_task.cancel()
            try:
                await self._loop_task
            except asyncio.CancelledError:
                pass
        if self.feishu:
            await self.feishu.close()

    async def _poll_loop(self) -> None:
        while not self._stop_event.is_set():
            config = self.config_store.load()
            self.state.polling_enabled = config.polling_enabled
            if config.polling_enabled:
                await self.run_once(trigger="schedule")

            try:
                await asyncio.wait_for(
                    self._stop_event.wait(),
                    timeout=max(1, config.poll_interval_seconds),
                )
            except asyncio.TimeoutError:
                continue

    async def run_once(self, *, trigger: str = "manual") -> dict[str, Any]:
        if not self.state.configured or self.feishu is None:
            reason = "missing_required_env" if self.state.missing_env else "not_configured"
            result = {
                "started": False,
                "reason": reason,
                "missing_env": self.state.missing_env,
                "error": self.state.last_error,
            }
            self.state.last_result = result
            return result

        if self._run_lock.locked():
            result = {"started": False, "reason": "already_running", "trigger": trigger}
            self.state.last_result = result
            return result

        async with self._run_lock:
            started_at = now_text()
            self.state.running = True
            self.state.last_run_started_at = started_at
            self.state.last_error = None
            config = self.config_store.load()
            self.state.polling_enabled = config.polling_enabled

            try:
                records = await self.feishu.list_records()
                candidates = [record for record in records if is_pending_with_original_images(record)]
                semaphore = asyncio.Semaphore(config.max_concurrency)
                results = await asyncio.gather(
                    *[self._process_with_semaphore(record, config, semaphore) for record in candidates],
                    return_exceptions=True,
                )
                succeeded = sum(1 for item in results if item == "done")
                partial_failed = sum(1 for item in results if item == "partial_failed")
                failed = sum(1 for item in results if item == "failed" or isinstance(item, Exception))
                result = {
                    "started": True,
                    "trigger": trigger,
                    "scanned": len(records),
                    "matched": len(candidates),
                    "succeeded": succeeded,
                    "partial_failed": partial_failed,
                    "failed": failed,
                    "started_at": started_at,
                    "finished_at": now_text(),
                }
                self.state.last_result = result
                return result
            except Exception as exc:
                message = safe_error_message(exc)
                self.state.last_error = message
                result = {"started": True, "trigger": trigger, "error": message}
                self.state.last_result = result
                return result
            finally:
                self.state.running = False
                self.state.in_flight = 0
                self.state.last_run_finished_at = now_text()

    async def _process_with_semaphore(
        self,
        record: dict[str, Any],
        config: ServiceConfig,
        semaphore: asyncio.Semaphore,
    ) -> str:
        async with semaphore:
            self.state.in_flight += 1
            try:
                return await self._process_record(record, config)
            finally:
                self.state.in_flight = max(0, self.state.in_flight - 1)

    async def _process_record(self, record: dict[str, Any], config: ServiceConfig) -> str:
        assert self.feishu is not None
        record_id = str(record["record_id"])
        label = str(record_field(record, "公司款号") or record_id)
        await self.feishu.update_record(
            record_id,
            {
                FIELD_GATEWAY_LOG: f"[ImageRecognitionNode] {now_text()} 状态: 处理中\n记录: {label}",
            },
        )

        report_json: dict[str, Any] | None = None
        report_text: str | None = None
        try:
            images = await self._download_original_images(record)
            report_json, report_text = await self._create_product_report(config, images)
            generation_json, generation_text = await self._create_generation_prompts(
                config,
                images,
                report_json,
            )
            await self.feishu.update_record(
                record_id,
                {
                    FIELD_REPORT: report_text,
                    FIELD_GENERATION_PROMPT: generation_text,
                    FIELD_GATEWAY_LOG: (
                        f"[ImageRecognitionNode] {now_text()} 状态: 已完成\n"
                        f"图片: {len(images)}\n"
                        f"生图文案: {len(generation_json)} 屏"
                    ),
                },
            )
            return "done"
        except Exception as exc:
            message = safe_error_message(exc)
            if report_json is not None and report_text is not None:
                await self.feishu.update_record(
                    record_id,
                    {
                        FIELD_REPORT: report_text,
                        FIELD_GATEWAY_LOG: (
                            f"[ImageRecognitionNode] {now_text()} 状态: 部分失败\n"
                            f"错误: {message}"
                        ),
                    },
                )
                return "partial_failed"

            await self.feishu.update_record(
                record_id,
                {
                    FIELD_GATEWAY_LOG: (
                        f"[ImageRecognitionNode] {now_text()} 状态: 失败\n"
                        f"错误: {message}"
                    ),
                },
            )
            return "failed"

    async def _download_original_images(self, record: dict[str, Any]) -> list[ImagePayload]:
        assert self.feishu is not None
        attachments = record_field(record, FIELD_ORIGINAL_IMAGES)
        if not isinstance(attachments, list) or not attachments:
            raise ProcessingError("原图字段为空")
        return await asyncio.gather(
            *[self.feishu.download_attachment(attachment) for attachment in attachments]
        )

    def _ark_client(self) -> ArkClient:
        if self._ark is None:
            if self.ark_factory is None:
                raise ProcessingError("Ark client is not configured")
            self._ark = self.ark_factory()
        return self._ark

    async def _create_product_report(
        self,
        config: ServiceConfig,
        images: list[ImagePayload],
    ) -> tuple[dict[str, Any], str]:
        return await self._call_json_with_retry(
            label="product_report",
            call=lambda: self._ark_client().create_completion(
                model=config.ark_model,
                prompt=config.analysis_prompt,
                images=images,
            ),
            parser=parse_product_report,
        )

    async def _create_generation_prompts(
        self,
        config: ServiceConfig,
        images: list[ImagePayload],
        product_report: dict[str, Any],
    ) -> tuple[list[dict[str, Any]], str]:
        prompt = build_generation_prompt(config, product_report)
        return await self._call_json_with_retry(
            label="generation_prompts",
            call=lambda: self._ark_client().create_completion(
                model=config.ark_model,
                prompt=prompt,
                images=images,
            ),
            parser=parse_generation_prompts,
        )

    async def _call_json_with_retry(
        self,
        *,
        label: str,
        call: Callable[[], Awaitable[str]],
        parser: Callable[[str], tuple[Any, str]],
    ) -> tuple[Any, str]:
        last_error: Exception | None = None
        for _attempt in range(2):
            raw = await call()
            try:
                return parser(raw)
            except ModelJsonError as exc:
                last_error = exc
        raise ProcessingError(f"{label} JSON invalid after retry: {last_error}")
