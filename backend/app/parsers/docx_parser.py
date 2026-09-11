from pathlib import Path

from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph

from app.parsers.base import ParsedPage


class DocxParser:
    def parse(self, path: Path) -> list[ParsedPage]:
        document = Document(path)
        pages: list[ParsedPage] = []
        blocks: list[dict] = []
        length = 0
        # Body order matters: tables may contain parties, price and sign-off.
        for index, element in enumerate(document.element.body.iterchildren()):
            if element.tag.endswith("}p"):
                paragraph = Paragraph(element, document)
                text = paragraph.text.strip()
                kind = (
                    "heading"
                    if paragraph.style and paragraph.style.name.startswith("Heading")
                    else "paragraph"
                )
            elif element.tag.endswith("}tbl"):
                table = Table(element, document)
                text = "\n".join(
                    " | ".join(dict.fromkeys(cell.text.strip() for cell in row.cells)) for row in table.rows
                )
                kind = "table"
            else:
                continue
            if not text:
                continue
            if blocks and length + len(text) > 2500:
                pages.append(self._page(pages, blocks))
                blocks, length = [], 0
            blocks.append({"text": text, "block_index": index, "kind": kind, "bbox": None, "confidence": 1.0})
            length += len(text)
        if blocks:
            pages.append(self._page(pages, blocks))
        return pages

    @staticmethod
    def _page(pages: list[ParsedPage], blocks: list[dict]) -> ParsedPage:
        number = len(pages) + 1
        return ParsedPage(
            page_number=number,
            blocks=[{**b, "page_number": number} for b in blocks],
            normalized_text="\n".join(b["text"] for b in blocks),
            extraction_method="DOCX_LOGICAL",
        )
