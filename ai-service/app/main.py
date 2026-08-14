from datetime import UTC, datetime
import logging
from typing import Annotated, Any

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from pydantic import BaseModel

from app.config import get_settings
from app.llm.base import ContractLlmProvider
from app.llm.errors import LlmServiceError
from app.llm.provider_factory import get_llm_provider
from app.llm.schemas import (
    ChatAdviceRequest, ChatAdviceResult, ClassificationRequest, ClassificationResult,
    ExtractionRequest, ExtractionResult, GraphExtractionRequest, GraphExtractionResult,
    LlmResponse, RiskAuditRequest, RiskAuditResult,
)
from app.ocr import decode_image_with_orientation, get_ocr_engine, recognize_with_rotation

settings = get_settings()
app = FastAPI(title=settings.app_name, version="1.0.0")
logger = logging.getLogger(__name__)


class OcrLine(BaseModel):
    text: str
    confidence: float
    box: list[list[float]]


class OcrResponse(BaseModel):
    text: str
    lines: list[OcrLine]
    averageConfidence: float
    language: str
    detectedRotation: int


@app.get("/health", tags=["system"])
def health() -> dict[str, str]:
    return {"status": "UP", "service": settings.app_name, "timestamp": datetime.now(UTC).isoformat()}


async def invoke_model(
    prompt_name: str, request: BaseModel, response_type: type[BaseModel], provider: ContractLlmProvider
) -> dict[str, Any]:
    payload = compact_payload(request.model_dump())
    logger.info("Model request received prompt=%s contractId=%s paragraphCount=%s",
                prompt_name, payload.get("contractId"), len(payload.get("paragraphs", [])))
    try:
        result, metadata = await provider.invoke(prompt_name, payload, response_type)
        return {"result": result, "metadata": metadata}
    except LlmServiceError as exc:
        raise HTTPException(status_code=exc.status_code,
                            detail={"code": exc.code, "message": exc.message, "retryable": exc.retryable}) from exc


def compact_payload(payload: dict[str, Any]) -> dict[str, Any]:
    paragraphs = payload.get("paragraphs")
    if not isinstance(paragraphs, list):
        return payload
    keywords = ("金额", "价款", "付款", "违约", "解除", "终止", "保密", "知识产权",
                "争议", "法院", "仲裁", "期限", "验收", "不可抗力", "数据")
    candidates: list[dict[str, Any]] = []
    seen: set[str] = set()
    for paragraph in paragraphs[:60]:
        candidates.append(paragraph)
        seen.add(str(paragraph.get("paragraphId")))
    for paragraph in paragraphs:
        identifier = str(paragraph.get("paragraphId"))
        if identifier not in seen and any(word in str(paragraph.get("text", "")) for word in keywords):
            candidates.append(paragraph)
            seen.add(identifier)
    for paragraph in paragraphs[-40:]:
        identifier = str(paragraph.get("paragraphId"))
        if identifier not in seen:
            candidates.append(paragraph)
            seen.add(identifier)
    selected: list[dict[str, Any]] = []
    used = 0
    for paragraph in candidates:
        text = str(paragraph.get("text", ""))
        if used + len(text) > settings.llm_prompt_input_chars and selected:
            break
        selected.append(paragraph)
        used += len(text)
    payload["paragraphs"] = selected
    return payload


@app.post("/ai/classify", response_model=LlmResponse[ClassificationResult], tags=["model"])
async def classify(request: ClassificationRequest,
                   provider: ContractLlmProvider = Depends(get_llm_provider)) -> dict[str, Any]:
    return await invoke_model("classification", request, ClassificationResult, provider)


@app.post("/ai/extract", response_model=LlmResponse[ExtractionResult], tags=["model"])
async def extract(request: ExtractionRequest,
                  provider: ContractLlmProvider = Depends(get_llm_provider)) -> dict[str, Any]:
    return await invoke_model("extraction", request, ExtractionResult, provider)


@app.post("/ai/risk-audit", response_model=LlmResponse[RiskAuditResult], tags=["model"])
async def risk_audit(request: RiskAuditRequest,
                     provider: ContractLlmProvider = Depends(get_llm_provider)) -> dict[str, Any]:
    return await invoke_model("risk_audit", request, RiskAuditResult, provider)


@app.post("/ai/graph-extract", response_model=LlmResponse[GraphExtractionResult], tags=["model"])
async def graph_extract(request: GraphExtractionRequest,
                        provider: ContractLlmProvider = Depends(get_llm_provider)) -> dict[str, Any]:
    return await invoke_model("graph", request, GraphExtractionResult, provider)


@app.post("/ai/chat-advice", response_model=LlmResponse[ChatAdviceResult], tags=["model"])
async def chat_advice(request: ChatAdviceRequest,
                      provider: ContractLlmProvider = Depends(get_llm_provider)) -> dict[str, Any]:
    return await invoke_model("chat_advice", request, ChatAdviceResult, provider)


@app.post("/ocr", response_model=OcrResponse, tags=["ocr"])
async def ocr(file: Annotated[UploadFile, File()]) -> dict:
    if file.content_type not in {"image/jpeg", "image/png"}:
        raise HTTPException(status_code=400, detail="Only JPG, JPEG and PNG are supported")
    content = await file.read(settings.ocr_max_file_size + 1)
    await file.close()
    if not content:
        raise HTTPException(status_code=400, detail="Image must not be empty")
    if len(content) > settings.ocr_max_file_size:
        raise HTTPException(status_code=413, detail="Image exceeds 50 MB")
    try:
        image, exif_rotation = decode_image_with_orientation(content, settings.ocr_max_pixels)
        result = recognize_with_rotation(get_ocr_engine(), image, base_rotation=exif_rotation)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail="OCR engine unavailable") from exc
    if not result["text"].strip():
        raise HTTPException(status_code=422, detail="OCR produced no text")
    return result
