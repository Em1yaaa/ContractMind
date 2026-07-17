from datetime import UTC, datetime
from typing import Annotated

from fastapi import FastAPI, File, HTTPException, UploadFile
from pydantic import BaseModel

from app.config import get_settings
from app.ocr import (
    decode_image_with_orientation,
    get_ocr_engine,
    recognize_with_rotation,
)

settings = get_settings()
app = FastAPI(title=settings.app_name, version="0.1.0")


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
    return {
        "status": "UP",
        "service": settings.app_name,
        "timestamp": datetime.now(UTC).isoformat(),
    }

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
        image, exif_rotation = decode_image_with_orientation(
            content, settings.ocr_max_pixels
        )
        result = recognize_with_rotation(
            get_ocr_engine(), image, base_rotation=exif_rotation
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail="OCR engine unavailable") from exc
    if not result["text"].strip():
        raise HTTPException(status_code=422, detail="OCR produced no text")
    return result
