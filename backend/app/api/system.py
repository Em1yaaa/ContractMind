import time
from urllib.parse import urlsplit

from fastapi import APIRouter
from sqlalchemy import select, text

from app.api.dependencies import DB, AdminUser, CurrentUser
from app.core.config import ROOT, get_settings
from app.core.errors import AppError
from app.llm.factory import LLMFactory
from app.models import Evaluation, LLMCallLog, PromptVersion
from app.ocr.service import get_ocr_service
from app.repositories.contracts import serialize
from app.schemas.domain import Classification
from app.vision.service import VisualInspectionService

router = APIRouter(tags=["系统与评测"])


def database_status(db) -> dict:
    try:
        db.execute(text("SELECT 1"))
        return {"status": "CONNECTED", "engine": db.bind.dialect.name}
    except Exception:
        db.rollback()
        return {"status": "ERROR", "engine": "unknown"}


@router.get("/health")
def health(db: DB):
    status = database_status(db)
    if status["status"] != "CONNECTED":
        raise AppError("DATABASE_ERROR", "数据库不可用", 503)
    return {"status": "UP", "database": status, "version": "1.0.0"}


@router.get("/system/status")
def system_status(db: DB, user: CurrentUser):
    config = get_settings()
    provider = LLMFactory.create()
    url = (
        config.qwen_base_url
        if config.llm_provider == "qwen"
        else config.local_llm_base_url
        if config.llm_provider == "local"
        else ""
    )
    parsed = urlsplit(url)
    safe_url = (
        f"{parsed.scheme}://{parsed.hostname}" + (f":{parsed.port}" if parsed.port else "") + parsed.path
        if url
        else "offline"
    )
    return {
        "backend": {"status": "UP"},
        "database": database_status(db),
        "llm": provider.health_check(),
        "ocr": get_ocr_service().status(),
        "vision": VisualInspectionService.status(),
        "settings": {
            "provider": config.llm_provider,
            "model": provider.model,
            "base_url": safe_url,
            "api_key_configured": bool(
                config.qwen_api_key if config.llm_provider == "qwen" else config.local_llm_api_key
            ),
            "mock_fallback": config.llm_allow_mock_fallback,
            "max_upload_size_mb": config.max_upload_size_mb,
            "chunk_size": config.llm_chunk_size,
            "chunk_overlap": config.llm_chunk_overlap,
            "vision_provider": config.vision_provider,
        },
    }


@router.get("/llm/status")
def llm_status(user: CurrentUser):
    return LLMFactory.create().health_check()


@router.post("/llm/test")
def llm_test(db: DB, user: AdminUser):
    from app.llm.service import LLMService

    started = time.perf_counter()
    llm = LLMService(db)
    result = llm.call(
        "contract_classification", {"text": "采购合同\n甲方：测试甲公司\n乙方：测试乙公司"}, Classification
    )
    return {
        "status": "CONNECTED",
        "result": result.model_dump(),
        "duration": round(time.perf_counter() - started, 3),
        "provider": llm.last_provider,
        "warnings": llm.warnings,
    }


@router.post("/database/test")
def database_test(db: DB, user: AdminUser):
    return database_status(db)


@router.post("/ocr/test")
def ocr_test(user: AdminUser):
    image = ROOT / "demo_data" / "scanned_purchase_risk.png"
    if not image.exists():
        raise AppError("NOT_FOUND", "请先运行 Demo 数据生成脚本", 404)
    started = time.perf_counter()
    result = get_ocr_service().recognize(image, 1)
    return {
        "status": "READY",
        "provider": result.provider,
        "blocks": len(result.blocks),
        "warning": result.warning,
        "duration": round(time.perf_counter() - started, 3),
        "sample": "\n".join(b.text for b in result.blocks[:5]),
    }


@router.post("/vision/test")
def vision_test(db: DB, user: AdminUser):
    if get_settings().vision_provider == "none":
        return VisualInspectionService.status()
    from app.llm.service import LLMService

    image = ROOT / "demo_data" / "scanned_purchase_risk.png"
    if not image.exists():
        raise AppError("NOT_FOUND", "Demo 图片不存在", 404)
    result = LLMService(db).vision_call(image, "SEAL")
    return {"status": "READY", "result": result.model_dump()}


@router.get("/system/llm-calls")
def llm_calls(db: DB, user: AdminUser):
    return [
        serialize(row) for row in db.scalars(select(LLMCallLog).order_by(LLMCallLog.id.desc()).limit(200))
    ]


@router.get("/system/prompts")
def prompts(db: DB, user: AdminUser):
    return [serialize(row) for row in db.scalars(select(PromptVersion).order_by(PromptVersion.id))]


@router.post("/evaluations/run-demo")
def run_evaluation(user: AdminUser):
    from app.services.evaluation import run_demo_evaluation

    return serialize(run_demo_evaluation(user.id))


@router.get("/evaluations")
def evaluations(db: DB, user: CurrentUser):
    return [
        serialize(row) for row in db.scalars(select(Evaluation).order_by(Evaluation.id.desc()).limit(100))
    ]
