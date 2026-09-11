from pathlib import Path

import pymupdf

from app.core.config import get_settings
from app.core.errors import AppError
from app.parsers.base import ParsedPage


def text_is_usable(text: str) -> bool:
    meaningful = sum(c.isalnum() for c in text)
    return meaningful >= 24 and text.count("\ufffd") / max(1, len(text)) < 0.05


class PDFParser:
    def parse(self, path: Path, output_dir: Path) -> list[ParsedPage]:
        settings = get_settings()
        pages = []
        with pymupdf.open(path) as document:
            if document.is_encrypted:
                raise AppError("PARSE_FAILED", "暂不支持加密 PDF，请上传解密后的文件")
            if len(document) > settings.max_document_pages:
                raise AppError("INVALID_FILE", f"PDF 不可超过 {settings.max_document_pages} 页")
            for i, page in enumerate(document):
                # Bound rendering for malicious huge page sizes.
                scale = min(2.0, 2400 / max(page.rect.width, page.rect.height))
                pixmap = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=False)
                output = output_dir / f"page-{i + 1}.png"
                pixmap.save(output)
                blocks = [
                    {
                        "text": b[4].strip(),
                        "bbox": [float(x * scale) for x in b[:4]],
                        "page_number": i + 1,
                        "block_index": n,
                        "confidence": 1.0,
                        "kind": "text",
                    }
                    for n, b in enumerate(page.get_text("blocks", sort=True))
                    if b[6] == 0 and b[4].strip()
                ]
                text = "\n".join(b["text"] for b in blocks)
                method = "PDF_TEXT" if text_is_usable(text) else "NEEDS_OCR"
                pages.append(
                    ParsedPage(
                        page_number=i + 1,
                        width=pixmap.width,
                        height=pixmap.height,
                        image_path=output.relative_to(settings.storage_root).as_posix(),
                        normalized_text=text if method == "PDF_TEXT" else "",
                        blocks=blocks,
                        extraction_method=method,
                    )
                )
        return pages
