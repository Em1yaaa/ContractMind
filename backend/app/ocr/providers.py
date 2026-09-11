import importlib.util
import threading
from pathlib import Path

from PIL import Image

from app.ocr.base import BaseOCRProvider, OCRBlock, OCRResult


def box_from_polygon(points) -> list[float]:
    return [
        float(min(p[0] for p in points)),
        float(min(p[1] for p in points)),
        float(max(p[0] for p in points)),
        float(max(p[1] for p in points)),
    ]


class RapidOCRProvider(BaseOCRProvider):
    name = "rapid"

    def __init__(self) -> None:
        self._engine = None
        self._lock = threading.Lock()

    def installed(self) -> bool:
        return importlib.util.find_spec("rapidocr_onnxruntime") is not None

    def recognize(self, path: Path, page_number: int) -> OCRResult:
        from rapidocr_onnxruntime import RapidOCR

        with self._lock:
            if self._engine is None:
                self._engine = RapidOCR(intra_op_num_threads=2, inter_op_num_threads=2)
            lines, _elapsed = self._engine(str(path))
        with Image.open(path) as image:
            width, height = image.size
        blocks = [
            OCRBlock(
                text=line[1],
                confidence=float(line[2]),
                bbox=box_from_polygon(line[0]),
                page_number=page_number,
                block_index=i,
            )
            for i, line in enumerate(lines or [])
        ]
        return OCRResult(blocks=blocks, width=width, height=height, provider=self.name)


class PaddleOCRProvider(BaseOCRProvider):
    name = "paddle"

    def __init__(self) -> None:
        self._engine = None
        self._lock = threading.Lock()

    def installed(self) -> bool:
        return all(importlib.util.find_spec(name) is not None for name in ("paddleocr", "paddle"))

    def recognize(self, path: Path, page_number: int) -> OCRResult:
        from paddleocr import PaddleOCR

        from app.core.config import get_settings

        blocks = []
        with self._lock:
            if self._engine is None:
                self._engine = PaddleOCR(
                    lang=get_settings().ocr_lang,
                    use_doc_orientation_classify=False,
                    use_doc_unwarping=False,
                    use_textline_orientation=False,
                )
            for result in self._engine.predict(str(path)):
                data = result.json
                data = data.get("res", data)
                for text, score, polygon in zip(data["rec_texts"], data["rec_scores"], data["rec_polys"]):
                    blocks.append(
                        OCRBlock(
                            text=text,
                            confidence=float(score),
                            bbox=box_from_polygon(polygon),
                            page_number=page_number,
                            block_index=len(blocks),
                        )
                    )
        with Image.open(path) as image:
            width, height = image.size
        return OCRResult(blocks=blocks, width=width, height=height, provider=self.name)


class TesseractOCRProvider(BaseOCRProvider):
    name = "tesseract"

    def installed(self) -> bool:
        import shutil

        return importlib.util.find_spec("pytesseract") is not None and shutil.which("tesseract") is not None

    def recognize(self, path: Path, page_number: int) -> OCRResult:
        import pytesseract

        data = pytesseract.image_to_data(str(path), lang="chi_sim+eng", output_type=pytesseract.Output.DICT)
        blocks = []
        for i, text in enumerate(data["text"]):
            if text.strip() and float(data["conf"][i]) >= 0:
                x, y, w, h = (float(data[k][i]) for k in ("left", "top", "width", "height"))
                blocks.append(
                    OCRBlock(
                        text=text,
                        confidence=float(data["conf"][i]) / 100,
                        bbox=[x, y, x + w, y + h],
                        page_number=page_number,
                        block_index=len(blocks),
                    )
                )
        with Image.open(path) as image:
            width, height = image.size
        return OCRResult(blocks=blocks, width=width, height=height, provider=self.name)
