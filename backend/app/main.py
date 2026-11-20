import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.api import (
    admin,
    auth,
    chats,
    contracts,
    dashboard,
    demo,
    libraries,
    notifications,
    relationships,
    suggestions,
    system,
    workflow,
)
from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.errors import AppError
from app.core.logging import configure_logging
from app.core.security import secret_key
from app.models import Contract, ReviewTask
from app.models.entities import utcnow
from app.scripts.seed import seed
from app.services.tasks import LocalTaskRunner


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Browser model choices belong to this server run, not the next restart.
    app.state.model_session_id = uuid.uuid4().hex
    configure_logging()
    secret_key()
    seed()
    with SessionLocal() as db:
        # Local worker cannot resume Python frames after restart; preserve committed stage data.
        interrupted = list(
            db.scalars(select(ReviewTask).where(ReviewTask.status.in_(["PENDING", "RUNNING"])))
        )
        for task in interrupted:
            task.status, task.error_code, task.finished_at = "FAILED", "WORKER_INTERRUPTED", utcnow()
            task.error_message = "服务重启导致本地任务中断；已保存阶段保留，请重新审核"
            contract = db.get(Contract, task.contract_id)
            if contract:
                contract.status = "FAILED"
                if contract.workflow_status == "AI_PROCESSING":
                    contract.workflow_status = "FAILED"
        db.commit()
    app.state.task_runner = LocalTaskRunner()
    yield
    app.state.task_runner.close()


app = FastAPI(
    title="SmartContractReview",
    description="企业合同智能审核与风险预警 · A24",
    version="1.0.0",
    lifespan=lifespan,
)
config = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in config.cors_origins.split(",")],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID", "X-LLM-Provider"],
    expose_headers=["X-Request-ID", "Content-Disposition"],
)


@app.middleware("http")
async def request_context(request: Request, call_next):
    request.state.request_id = uuid.uuid4().hex
    start = time.perf_counter()
    response = await call_next(request)
    response.headers["X-Request-ID"] = request.state.request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    logging.getLogger("scr").info(
        "http_request",
        extra={"request_id": request.state.request_id, "duration": round(time.perf_counter() - start, 4)},
    )
    return response


def error_response(request: Request, code: str, message: str, status: int, detail=None):
    return JSONResponse(
        status_code=status,
        content={
            "code": code,
            "message": message,
            "detail": detail,
            "request_id": getattr(request.state, "request_id", ""),
        },
    )


@app.exception_handler(AppError)
async def app_error(request: Request, exc: AppError):
    return error_response(request, exc.code, exc.message, exc.status, exc.detail)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    # Pydantic errors can contain submitted password/input; only locations and generic messages are returned.
    detail = [
        {"field": ".".join(str(item) for item in error["loc"]), "message": error["msg"]}
        for error in exc.errors()
    ]
    return error_response(request, "VALIDATION_ERROR", "请求参数不符合要求", 422, detail)


@app.exception_handler(IntegrityError)
async def integrity_error(request: Request, exc: IntegrityError):
    return error_response(request, "CONFLICT", "记录编码已存在或存在关联约束", 409)


@app.exception_handler(SQLAlchemyError)
async def database_error(request: Request, exc: SQLAlchemyError):
    logging.getLogger("scr").error(
        "database_error",
        extra={"request_id": getattr(request.state, "request_id", ""), "error_code": type(exc).__name__},
    )
    return error_response(request, "DATABASE_ERROR", "数据库操作失败，请检查连接与迁移状态", 503)


@app.exception_handler(Exception)
async def unknown_error(request: Request, exc: Exception):
    logging.getLogger("scr").error(
        "unhandled_error",
        extra={"request_id": getattr(request.state, "request_id", ""), "error_code": type(exc).__name__},
    )
    return error_response(request, "INTERNAL_ERROR", "服务发生异常，请使用请求编号检查日志", 500)


for router in (
    auth.router,
    contracts.router,
    workflow.router,
    suggestions.router,
    notifications.router,
    admin.router,
    libraries.router,
    chats.router,
    dashboard.router,
    system.router,
    demo.router,
    relationships.router,
):
    app.include_router(router, prefix="/api/v1")
