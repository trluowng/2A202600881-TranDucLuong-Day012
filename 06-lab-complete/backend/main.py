"""Production FastAPI application for An Symptom Triage Assistant."""
import asyncio
import json
import logging
import os
import signal
import time
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field
from redis.exceptions import RedisError
from starlette.concurrency import run_in_threadpool

import triage_service
from auth import verify_api_key
from config import settings
from cost_guard import check_budget, get_usage, record_usage
from rate_limiter import check_rate_limit
from redis_client import get_redis
from session_store import append_turn, delete_session, load_history, load_profile


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "event": getattr(record, "event", "log"),
            "message": record.getMessage(),
        }
        payload.update(getattr(record, "fields", {}))
        return json.dumps(payload, ensure_ascii=True)


handler = logging.StreamHandler()
handler.setFormatter(JsonFormatter())
logger = logging.getLogger("an_triage")
logger.handlers.clear()
logger.addHandler(handler)
logger.setLevel(getattr(logging, settings.log_level, logging.INFO))
logger.propagate = False


def log_event(event: str, **fields: object) -> None:
    logger.info(event, extra={"event": event, "fields": fields})


START_TIME = time.time()
INSTANCE_ID = os.getenv("INSTANCE_ID", f"an-{uuid.uuid4().hex[:8]}")
STATIC_DIR = Path(settings.static_dir)
_ready = False
_accepting_requests = True
_in_flight = 0


@asynccontextmanager
async def lifespan(_app: FastAPI):
    global _ready, _accepting_requests
    _accepting_requests = True
    log_event(
        "startup",
        app=settings.app_name,
        version=settings.app_version,
        instance_id=INSTANCE_ID,
        provider=settings.triage_provider,
    )
    try:
        get_redis().ping()
        _ready = True
    except RedisError as exc:
        _ready = False
        log_event("redis_unavailable", error=str(exc))
    yield
    _accepting_requests = False
    _ready = False
    log_event("graceful_shutdown", signal=signal.SIGTERM.name, in_flight=_in_flight)
    await asyncio.sleep(0)
    get_redis().close()
    log_event("shutdown_complete")


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    lifespan=lifespan,
    docs_url="/api/docs" if settings.environment != "production" else None,
    redoc_url=None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type", "X-API-Key"],
)


@app.middleware("http")
async def request_middleware(request: Request, call_next):
    global _in_flight
    if not _accepting_requests and not request.url.path.endswith(("/health", "/ready")):
        return JSONResponse(status_code=503, content={"detail": "Service is shutting down"})
    started = time.perf_counter()
    _in_flight += 1
    try:
        response: Response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-Instance-ID"] = INSTANCE_ID
        log_event(
            "request",
            method=request.method,
            path=request.url.path,
            status=response.status_code,
            duration_ms=round((time.perf_counter() - started) * 1000, 2),
        )
        return response
    finally:
        _in_flight -= 1


@app.exception_handler(RedisError)
async def redis_error_handler(_request: Request, exc: RedisError):
    log_event("redis_error", error=str(exc))
    return JSONResponse(status_code=503, content={"detail": "State service unavailable"})


class TriageRequest(BaseModel):
    session_id: str = Field(..., min_length=3, max_length=100, pattern=r"^[A-Za-z0-9_.-]+$")
    message: str = Field(..., min_length=1, max_length=3000)


def _subject(client_id: str, session_id: str) -> str:
    return f"{client_id}:{session_id}"


def _tokens(text: str) -> int:
    return max(1, len(text) // 4)


@app.post("/api/triage")
async def triage(
    body: TriageRequest,
    request: Request,
    client_id: str = Depends(verify_api_key),
):
    if not settings.provider_configured:
        raise HTTPException(
            status_code=503,
            detail=f"{settings.provider_api_key_name} is not configured",
        )

    subject = _subject(client_id, body.session_id)
    rate = check_rate_limit(subject)
    check_budget(subject)
    history = load_history(subject)

    started = time.perf_counter()
    try:
        result = await run_in_threadpool(triage_service.run_triage, history, body.message)
    except Exception as exc:
        log_event("provider_error", error=type(exc).__name__, detail=str(exc))
        raise HTTPException(status_code=502, detail="AI provider temporarily unavailable") from exc

    assistant_text = triage_service.response_history_text(result)
    usage = record_usage(subject, _tokens(body.message), _tokens(assistant_text))
    append_turn(subject, body.message, assistant_text, result.get("profile", {}))
    result.setdefault("_meta", {})
    result["_meta"].update(
        {
            "latencyMs": round((time.perf_counter() - started) * 1000),
            "instanceId": INSTANCE_ID,
            "rateRemaining": rate["remaining"],
            "requestCostUsd": usage["request_cost_usd"],
        }
    )
    result.pop("assistant_text", None)
    log_event(
        "triage_complete",
        session_id=body.session_id,
        client_ip=request.client.host if request.client else "unknown",
        latency_ms=result["_meta"]["latencyMs"],
    )
    return result


@app.get("/api/session/{session_id}")
def session(session_id: str, client_id: str = Depends(verify_api_key)):
    subject = _subject(client_id, session_id)
    return {
        "session_id": session_id,
        "history": load_history(subject),
        "profile": load_profile(subject),
    }


@app.delete("/api/session/{session_id}")
def clear_session(session_id: str, client_id: str = Depends(verify_api_key)):
    return {"session_id": session_id, "deleted": delete_session(_subject(client_id, session_id))}


@app.get("/api/usage/{session_id}")
def usage(session_id: str, client_id: str = Depends(verify_api_key)):
    return {"session_id": session_id, **get_usage(_subject(client_id, session_id))}


@app.get("/api/health")
@app.get("/health")
def health():
    return {
        "status": "ok",
        "app": settings.app_name,
        "version": settings.app_version,
        "instance_id": INSTANCE_ID,
        "provider": settings.triage_provider,
        "provider_configured": settings.provider_configured,
        "uptime_seconds": round(time.time() - START_TIME, 1),
    }


@app.get("/api/ready")
@app.get("/ready")
def ready():
    if not _ready or not _accepting_requests:
        raise HTTPException(status_code=503, detail="Service is not ready")
    try:
        get_redis().ping()
    except RedisError as exc:
        raise HTTPException(status_code=503, detail="Redis is not ready") from exc
    return {
        "ready": True,
        "redis": "ok",
        "provider_configured": settings.provider_configured,
        "instance_id": INSTANCE_ID,
    }


@app.get("/{path:path}", include_in_schema=False)
def frontend(path: str):
    if path.startswith("api/"):
        raise HTTPException(status_code=404, detail="API route not found")
    candidate = (STATIC_DIR / path).resolve()
    if path and STATIC_DIR.resolve() in candidate.parents and candidate.is_file():
        return FileResponse(candidate)
    index = STATIC_DIR / "index.html"
    if index.is_file():
        return FileResponse(index)
    return JSONResponse(
        status_code=200,
        content={
            "app": settings.app_name,
            "message": "Frontend has not been built. Run npm run build in frontend/.",
            "health": "/health",
        },
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=settings.port,
        timeout_graceful_shutdown=30,
    )
