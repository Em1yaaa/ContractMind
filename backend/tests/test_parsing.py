from pathlib import Path

import pymupdf
import pytest
from docx import Document

from app.core.errors import AppError
from app.ocr.base import BaseOCRProvider, OCRBlock, OCRResult
from app.ocr.postprocess import OCRPostProcessor
from app.parsers.base import ParsedPage
from app.parsers.docx_parser import DocxParser
from app.parsers.pdf_parser import PDFParser
from app.schemas.domain import VisualResult
from app.services.elements import extract_demo_elements
from app.services.text import ClauseSplitter, TextChunker
from app.services.upload import validate_content


def test_docx_tables_preserve_order_and_fields(tmp_path):
    doc = Document()
    doc.add_paragraph("采购合同")
    table = doc.add_table(rows=2, cols=2)
    table.cell(0, 0).text, table.cell(0, 1).text = "甲方", "甲公司"
    table.cell(1, 0).text, table.cell(1, 1).text = "合同金额", "人民币10万元"
    doc.add_paragraph("第一条 交付设备。")
    path = tmp_path / "input.docx"
    doc.save(path)
    pages = DocxParser().parse(path)
    text = pages[0].normalized_text
    assert text.index("甲方") < text.index("第一条")
    assert any(b["kind"] == "table" for b in pages[0].blocks)
    elements = {e.key: e for e in extract_demo_elements(text)}
    assert elements["party_a"].value == "甲公司"
    assert elements["amount"].normalized_value == "100000"


def test_electronic_and_scanned_pdf_detection(tmp_path):
    from app.core.config import get_settings

    output = get_settings().storage_root / "pages" / "parser-test"
    output.mkdir(parents=True, exist_ok=True)
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text(
        (50, 50), "Purchase contract with meaningful electronic content for parser verification."
    )
    page = doc.new_page()
    page.draw_rect(pymupdf.Rect(20, 20, 200, 200), color=(1, 0, 0))
    path = tmp_path / "mixed.pdf"
    doc.save(path)
    pages = PDFParser().parse(path, output)
    assert pages[0].extraction_method == "PDF_TEXT"
    assert pages[0].blocks[0]["bbox"][0] == 100
    assert pages[1].extraction_method == "NEEDS_OCR"


def test_ocr_provider_interface_and_postprocessing():
    class FakeProvider(BaseOCRProvider):
        name = "fixture"

        def installed(self):
            return True

        def recognize(self, path: Path, page_number: int):
            return OCRResult(
                blocks=[
                    OCRBlock(
                        text="甲 方",
                        confidence=0.8,
                        bbox=[1, 2, 30, 40],
                        page_number=page_number,
                        block_index=0,
                    )
                ],
                width=100,
                height=200,
                provider=self.name,
            )

    result = FakeProvider().recognize(Path("unused"), 2)
    assert result.blocks[0].page_number == 2
    assert result.width == 100
    assert OCRPostProcessor().normalize("甲 方\n\n\n 乙 方") == "甲方\n\n 乙方"


@pytest.mark.parametrize("number", ["第一条", "第2条", "1.", "1.1", "1.1.1", "一、", "（一）", "(二)"])
def test_clause_splitter_numbers(number):
    pages = [ParsedPage(1, normalized_text=f"合同标题\n{number} 责任条款\n需要限制责任。")]
    clauses = ClauseSplitter().split(pages)
    assert clauses[-1].clause_number == number
    assert clauses[-1].position_end == len(pages[0].normalized_text)


def test_chunker_never_loses_text_and_rejects_invalid_overlap():
    text = "合同风险" * 500
    chunks = TextChunker(200, 30).split(text)
    assert chunks[0] + "".join(chunk[30:] for chunk in chunks[1:]) == text
    with pytest.raises(ValueError):
        TextChunker(100, 100)


def test_dates_and_amounts_are_not_clause_numbers():
    text = "采购合同\n第一条 交付\n2026年9月1日完成交付\n100000元分期支付\n2026-09-01\n第二条 验收"
    clauses = ClauseSplitter().split([ParsedPage(1, normalized_text=text)])
    assert [c.clause_number for c in clauses] == ["前言", "第一条", "第二条"]


def test_visual_schema_rejects_invalid_geometry():
    with pytest.raises(ValueError):
        VisualResult(
            page_number=1,
            finding_type="SEAL",
            bbox=[1, 2, 0, 3],
            confidence=0.5,
            status="DETECTED",
            source="CV",
            reason="candidate",
        )
    finding = VisualResult(
        page_number=1,
        finding_type="SIGNATURE",
        confidence=0.3,
        status="UNCERTAIN",
        source="CV",
        reason="unverified",
    )
    assert finding.party_match == "UNVERIFIED"


def test_file_magic_and_zip_limits():
    with pytest.raises(AppError):
        validate_content(b"not a pdf", "pdf")
    with pytest.raises(AppError):
        validate_content(b"invalid", "docx")
