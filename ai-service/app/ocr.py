from __future__ import annotations

from functools import lru_cache
from io import BytesIO
import logging
from typing import Protocol

import numpy as np
from PIL import Image, ImageOps

logger = logging.getLogger(__name__)
LOW_CONFIDENCE_THRESHOLD = 0.60


class OcrEngine(Protocol):
    def recognize(self, image: np.ndarray) -> dict: ...


class PaddleOcrEngine:
    def __init__(self) -> None:
        from paddleocr import PaddleOCR

        self._engine = PaddleOCR(
            lang="ch",
            device="cpu",
            use_doc_orientation_classify=True,
            use_doc_unwarping=False,
            use_textline_orientation=False,
        )

    def recognize(self, image: np.ndarray) -> dict:
        results = self._engine.predict(image)
        lines: list[dict] = []
        detected_rotation = 0
        for result in results:
            payload = result.json if isinstance(result.json, dict) else result.json()
            data = payload.get("res", payload)
            detected_rotation = _normalize_rotation(
                data.get("doc_preprocessor_res", {}).get("angle", detected_rotation)
            )
            texts = data.get("rec_texts", [])
            scores = data.get("rec_scores", [])
            boxes = data.get("rec_polys", data.get("dt_polys", []))
            for index, text in enumerate(texts):
                score = float(scores[index]) if index < len(scores) else 0.0
                raw_box = boxes[index] if index < len(boxes) else []
                box = raw_box.tolist() if hasattr(raw_box, "tolist") else raw_box
                lines.append({"text": str(text), "confidence": score, "box": box})
        if not lines:
            return {
                "text": "",
                "lines": [],
                "averageConfidence": 0.0,
                "language": "zh",
                "detectedRotation": detected_rotation,
            }
        return {
            "text": "\n".join(line["text"] for line in lines),
            "lines": lines,
            "averageConfidence": sum(line["confidence"] for line in lines) / len(lines),
            "language": "zh",
            "detectedRotation": detected_rotation,
        }


@lru_cache
def get_ocr_engine() -> OcrEngine:
    return PaddleOcrEngine()


def decode_image(content: bytes, max_pixels: int) -> np.ndarray:
    image, _ = decode_image_with_orientation(content, max_pixels)
    return image


def decode_image_with_orientation(
    content: bytes, max_pixels: int
) -> tuple[np.ndarray, int]:
    with Image.open(BytesIO(content)) as image:
        image.verify()
    with Image.open(BytesIO(content)) as image:
        exif_rotation = _exif_rotation(image.getexif().get(274, 1))
        image = ImageOps.exif_transpose(image)
        if image.width * image.height > max_pixels:
            raise ValueError("Image pixel count exceeds limit")
        return np.asarray(image.convert("RGB")), exif_rotation


def recognize_with_rotation(
    engine: OcrEngine, image: np.ndarray, base_rotation: int = 0
) -> dict:
    best = _with_candidate_rotation(engine.recognize(image), base_rotation)
    if float(best.get("averageConfidence", 0.0)) < LOW_CONFIDENCE_THRESHOLD:
        for rotation in (90, 180, 270):
            candidate_image = np.rot90(image, rotation // 90)
            candidate = _with_candidate_rotation(
                engine.recognize(candidate_image), base_rotation + rotation
            )
            if float(candidate.get("averageConfidence", 0.0)) > float(
                best.get("averageConfidence", 0.0)
            ):
                best = candidate
    confidence = float(best.get("averageConfidence", 0.0))
    if confidence < LOW_CONFIDENCE_THRESHOLD:
        logger.warning(
            "OCR result confidence is low: confidence=%.3f rotation=%s line_count=%s",
            confidence,
            best.get("detectedRotation", 0),
            len(best.get("lines", [])),
        )
    return best


def _with_candidate_rotation(result: dict, candidate_rotation: int) -> dict:
    value = dict(result)
    official_rotation = _normalize_rotation(value.get("detectedRotation", 0))
    value["detectedRotation"] = (candidate_rotation + official_rotation) % 360
    return value


def _normalize_rotation(value: object) -> int:
    try:
        angle = int(value)
    except (TypeError, ValueError):
        return 0
    if angle in (1, 2, 3):
        angle *= 90
    return angle if angle in (0, 90, 180, 270) else 0


def _exif_rotation(orientation: object) -> int:
    try:
        value = int(orientation)
    except (TypeError, ValueError):
        return 0
    return {3: 180, 6: 90, 8: 270}.get(value, 0)
