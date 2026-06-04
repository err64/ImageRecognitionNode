from __future__ import annotations

import secrets
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse

from app.ark_client import ArkClient
from app.config_store import ConfigStore, ServiceConfig
from app.feishu import FeishuClient
from app.settings import Settings
from app.web import HTML_PAGE
from app.worker import ProcessingWorker, safe_error_message


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = Settings.from_env()
    config_store = ConfigStore(
        settings.config_path,
        env_poll_interval=settings.poll_interval_seconds,
        env_max_concurrency=settings.max_concurrency,
    )
    missing_env = settings.missing_required()

    feishu = None
    ark_factory = None
    if not missing_env:
        feishu = FeishuClient(
            app_id=settings.feishu_app_id,
            app_secret=settings.feishu_app_secret,
            app_token=settings.feishu_app_token,
            table_id=settings.feishu_main_table_id,
        )
        ark_factory = lambda: ArkClient(settings.ark_api_key)

    worker = ProcessingWorker(
        config_store=config_store,
        feishu=feishu,
        ark_factory=ark_factory,
        missing_env=missing_env,
    )

    app.state.config_store = config_store
    app.state.worker = worker
    app.state.config_admin_password = settings.config_admin_password

    try:
        await worker.start()
    except Exception as exc:
        worker.state.configured = False
        worker.state.last_error = safe_error_message(exc)

    try:
        yield
    finally:
        await worker.stop()


app = FastAPI(title="Feishu Image Recognition", lifespan=lifespan)


def config_store(request: Request) -> ConfigStore:
    return request.app.state.config_store


def worker(request: Request) -> ProcessingWorker:
    return request.app.state.worker


def verify_config_password(supplied_password: str, admin_password: str) -> None:
    if not admin_password:
        raise HTTPException(status_code=500, detail="CONFIG_ADMIN_PASSWORD is not set")
    if not secrets.compare_digest(supplied_password, admin_password):
        raise HTTPException(status_code=403, detail="配置保存密码不正确")


@app.get("/", response_class=HTMLResponse)
async def index() -> str:
    return HTML_PAGE


@app.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/config", response_model=ServiceConfig)
async def get_config(request: Request) -> ServiceConfig:
    return config_store(request).ensure_exists()


@app.put("/api/config", response_model=ServiceConfig)
async def put_config(request: Request, config: ServiceConfig) -> ServiceConfig:
    verify_config_password(
        supplied_password=request.headers.get("x-config-password", ""),
        admin_password=request.app.state.config_admin_password,
    )
    return config_store(request).save(config)


@app.get("/api/status")
async def get_status(request: Request) -> dict:
    status = worker(request).state.snapshot()
    status["config_password_enabled"] = bool(request.app.state.config_admin_password)
    return status


@app.post("/api/run-once")
async def run_once(request: Request) -> dict:
    result = await worker(request).run_once(trigger="manual")
    if result.get("reason") == "missing_required_env":
        raise HTTPException(status_code=400, detail=f"missing required env: {', '.join(result['missing_env'])}")
    if result.get("reason") == "not_configured":
        raise HTTPException(status_code=400, detail=result.get("error") or "worker is not configured")
    return result
