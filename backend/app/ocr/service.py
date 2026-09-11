from functools import lru_cache
from pathlib import Path

from app.core.config import get_settings
from app.core.errors import AppError
from app.ocr.base import BaseOCRProvider, OCRResult
from app.ocr.providers import PaddleOCRProvider, RapidOCRProvider, TesseractOCRProvider


class OCRService:
    def __init__(self) -> None:
        self.providers: dict[str, BaseOCRProvider] = {
            "paddle": PaddleOCRProvider(),
            "rapid": RapidOCRProvider(),
            "tesseract": TesseractOCRProvider(),
        }

    def status(self) -> dict:
        settings = get_settings()
        primary = self.providers.get(settings.ocr_provider)
        fallback = self.providers.get(settings.ocr_fallback_provider)
        active = (
            primary
            if primary and primary.installed()
            else fallback
            if fallback and fallback.installed() and settings.ocr_provider != "none"
            else None
        )
        return {
            "status": "READY" if active else "NOT_INSTALLED",
            "configured": settings.ocr_provider,
            "active": active.name if active else None,
            "fallback": bool(active and active != primary),
            "detail": "依赖可用；实际推理请运行 OCR 测试" if active else "请安装 OCR 依赖或启用 OCR",
        }

    def recognize(self, path: Path, page_number: int) -> OCRResult:
        settings = get_settings()
        if settings.ocr_provider == "none":
            raise AppError("OCR_FAILED", "OCR 已禁用，扫描页无法提取文字")
        choices = list(dict.fromkeys([settings.ocr_provider, settings.ocr_fallback_provider]))
        failures = []
        for name in choices:
            provider = self.providers.get(name)
            if not provider or not provider.installed():
                failures.append(f"{name} 未安装")
                continue
            try:
                result = provider.recognize(path, page_number)
                if failures:
                    result.warning = f"OCR 降级至 {name}：" + "；".join(failures)
                return result
            except Exception as exc:
                failures.append(f"{name} 推理失败 ({type(exc).__name__})")
        raise AppError("OCR_FAILED", "；".join(failures))


@lru_cache
def get_ocr_service() -> OCRService:
    return OCRService()
