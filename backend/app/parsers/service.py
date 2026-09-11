from pathlib import Path

from PIL import Image, ImageOps

from app.core.config import get_settings
from app.core.errors import AppError
from app.parsers.base import ParsedPage
from app.parsers.docx_parser import DocxParser
from app.parsers.pdf_parser import PDFParser


class DocumentParser:
    def parse(self, path: Path, file_type: str, contract_id: int, version: int) -> list[ParsedPage]:
        settings = get_settings()
        output = settings.storage_root / "pages" / str(contract_id) / str(version)
        output.mkdir(parents=True, exist_ok=True)
        try:
            if file_type == "docx":
                pages = DocxParser().parse(path)
            elif file_type == "pdf":
                pages = PDFParser().parse(path, output)
            else:
                with Image.open(path) as original:
                    if original.width * original.height > 25_000_000:
                        raise AppError("INVALID_FILE", "图片像素数量超过 2500 万，请降低分辨率")
                    image = ImageOps.exif_transpose(original).convert("RGB")
                    image.thumbnail((2400, 3200))
                    destination = output / "page-1.png"
                    image.save(destination)
                    pages = [
                        ParsedPage(
                            page_number=1,
                            width=image.width,
                            height=image.height,
                            image_path=destination.relative_to(settings.storage_root).as_posix(),
                            extraction_method="NEEDS_OCR",
                        )
                    ]
            if not pages:
                raise AppError("PARSE_FAILED", "文档中未找到可读取内容")
            if len(pages) > settings.max_document_pages:
                raise AppError("INVALID_FILE", "文档页数超出上限")
            return pages
        except AppError:
            raise
        except Exception as exc:
            raise AppError("PARSE_FAILED", f"文档解析失败 ({type(exc).__name__})") from exc
