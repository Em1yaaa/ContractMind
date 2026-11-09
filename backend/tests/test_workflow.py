from io import BytesIO

import pymupdf
from PIL import Image
from sqlalchemy import func, select

from app.core.config import get_settings
from app.llm.prompts import VERSION
from app.models import Contract, Feedback, ReviewTask, RiskFinding
from tests.helpers import docx_bytes, review, upload_docx


def image_bytes(color: tuple[int, int, int], extension: str) -> bytes:
    stream = BytesIO()
    Image.new("RGB", (120, 180), color).save(stream, format="PNG" if extension == "png" else "JPEG")
    return stream.getvalue()


def test_upload_security_and_limit(authorized, db, monkeypatch):
    assert (
        authorized.post(
            "/api/v1/contracts/upload", files={"file": ("fake.pdf", b"not pdf", "application/pdf")}
        ).status_code
        == 400
    )
    assert (
        authorized.post(
            "/api/v1/contracts/upload", files={"file": ("file.exe", b"abc", "application/octet-stream")}
        ).status_code
        == 400
    )
    assert (
        authorized.post(
            "/api/v1/contracts/upload", files={"file": ("file.docx", docx_bytes("采购合同"), "image/png")}
        ).status_code
        == 400
    )
    response = authorized.post(
        "/api/v1/contracts/upload",
        files={
            "file": (
                "../../escape.docx",
                docx_bytes("采购合同"),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert response.status_code == 201
    contract = db.get(Contract, response.json()["id"])
    assert contract.original_filename == "escape.docx" and ".." not in contract.stored_filename
    assert contract.sha256 and len(contract.sha256) == 64
    monkeypatch.setattr(get_settings(), "max_upload_size_mb", 1)
    response = authorized.post(
        "/api/v1/contracts/upload",
        files={"file": ("big.pdf", b"%PDF-" + b"x" * 1_100_000, "application/pdf")},
    )
    assert response.status_code == 413


def test_ordered_image_upload_builds_pdf_in_confirmed_order(authorized, db):
    response = authorized.post(
        "/api/v1/contracts/upload",
        files=[
            ("files", ("page-10.jpg", image_bytes((235, 30, 30), "jpg"), "image/jpeg")),
            ("files", ("page-2.png", image_bytes((25, 55, 230), "png"), "image/png")),
        ],
    )
    assert response.status_code == 201, response.text
    contract = db.get(Contract, response.json()["id"])
    assert contract.file_type == "pdf"
    assert contract.original_filename == "page-10 等 2 张图片.pdf"

    path = get_settings().storage_root / "contracts" / contract.stored_filename
    with pymupdf.open(path) as document:
        assert len(document) == 2
        first = document[0].get_pixmap().pixel(60, 90)
        second = document[1].get_pixmap().pixel(60, 90)
    assert first[0] > 200 and first[1] < 70 and first[2] < 70
    assert second[0] < 70 and second[1] < 90 and second[2] > 190


def test_image_batch_rejects_documents_and_enforces_page_limit(authorized, monkeypatch):
    response = authorized.post(
        "/api/v1/contracts/upload",
        files=[
            ("files", ("page-1.png", image_bytes((255, 255, 255), "png"), "image/png")),
            ("files", ("contract.pdf", b"%PDF-1.4", "application/pdf")),
        ],
    )
    assert response.status_code == 400

    monkeypatch.setattr(get_settings(), "max_image_upload_count", 2)
    response = authorized.post(
        "/api/v1/contracts/upload",
        files=[
            (
                "files",
                (f"page-{index}.jpg", image_bytes((index * 20, 40, 60), "jpg"), "image/jpeg"),
            )
            for index in range(1, 4)
        ],
    )
    assert response.status_code == 400


def test_complete_review_feedback_chat_and_reports(authorized, db):
    contract = upload_docx(authorized)
    result = review(authorized, contract["id"])
    assert (
        result["contract_type"] == "PURCHASE"
        and result["risks"]
        and result["elements"]
        and result["clause_comparisons"]
    )
    assert result["summary"]["overall_assessment"] and result["risk_score"] > 0
    assert all(r["evidence"] in r["original_clause"] for r in result["risks"])
    risk = result["risks"][0]
    for correct in (True, False):
        response = authorized.post(
            f"/api/v1/risks/{risk['id']}/feedback",
            json={"is_correct": correct, "corrected_risk_level": "LOW", "comment": "人工复核"},
        )
        assert response.status_code == 200
    assert db.scalar(select(func.count()).select_from(Feedback)) == 1
    export = authorized.get("/api/v1/feedback/export/json").json()
    assert export[0]["risk"]["prompt_version"] == VERSION and "llm_call" in export[0]
    session = authorized.post(f"/api/v1/contracts/{contract['id']}/chat/sessions").json()
    response = authorized.post(
        f"/api/v1/chat/sessions/{session['id']}/messages", json={"content": "把违约责任上限改为合同金额的20%"}
    )
    assert response.status_code == 201 and "20%" in response.json()["revision"]["suggested_clause"]
    messages = authorized.get(f"/api/v1/chat/sessions/{session['id']}/messages").json()
    assert len(messages) == 2 and messages[0]["role"] == "user"
    assert authorized.get(f"/api/v1/contracts/{contract['id']}/report/pdf").content.startswith(b"%PDF")
    assert "审核报告" in authorized.get(f"/api/v1/contracts/{contract['id']}/report/html").text


def test_rereview_preserves_old_results_and_feedback(authorized, db):
    contract = upload_docx(authorized)
    first = review(authorized, contract["id"])
    authorized.post(f"/api/v1/risks/{first['risks'][0]['id']}/feedback", json={"is_correct": True})
    second = review(authorized, contract["id"])
    assert second["review_version"] == 2
    assert first["risks"][0]["id"] != second["risks"][0]["id"]
    old = authorized.get(f"/api/v1/contracts/{contract['id']}?version=1").json()
    assert old["risks"][0]["id"] == first["risks"][0]["id"] and old["risk_score"] == first["risk_score"]
    assert db.scalar(select(func.count()).select_from(ReviewTask)) == 2
    assert db.scalar(select(func.count()).select_from(Feedback)) == 1
    assert authorized.delete(f"/api/v1/contracts/{contract['id']}").status_code == 200
    assert db.scalar(select(func.count()).select_from(RiskFinding)) == 0


def test_html_report_escapes_untrusted_text(authorized):
    contract = upload_docx(
        authorized, "采购合同\n甲方：<script>alert(1)</script>\n乙方：乙公司\n第一条 乙方承担无限责任。"
    )
    review(authorized, contract["id"])
    html = authorized.get(f"/api/v1/contracts/{contract['id']}/report/html")
    assert "<script>" not in html.text
    assert "&lt;script&gt;" in html.text
    assert "default-src 'none'" in html.headers["content-security-policy"]


def test_library_crud_and_regex_validation(authorized):
    rule = {
        "code": "CUSTOM_LATE",
        "name": "新增交付风险",
        "category": "交付",
        "description": "测试政策",
        "default_level": "MEDIUM",
        "keywords": ["延期90天"],
        "suggestion_template": "明确交付日期。",
        "enabled": True,
    }
    response = authorized.post("/api/v1/risk-rules", json=rule)
    assert response.status_code == 201
    row = response.json()
    assert (
        authorized.put(f"/api/v1/risk-rules/{row['id']}", json={**rule, "regex_pattern": "["}).status_code
        == 422
    )
    assert (
        authorized.put(f"/api/v1/risk-rules/{row['id']}", json={**rule, "enabled": False}).status_code == 200
    )
    assert authorized.delete(f"/api/v1/risk-rules/{row['id']}").status_code == 200
    standard = {
        "code": "TEST_STANDARD",
        "name": "测试交付",
        "clause_category": "交付",
        "standard_text": "双方应按约定日期交付。",
        "required": True,
    }
    response = authorized.post("/api/v1/standard-clauses", json=standard)
    assert response.status_code == 201
    assert authorized.delete(f"/api/v1/standard-clauses/{response.json()['id']}").status_code == 200


def test_no_secret_leak_in_validation_and_status(authorized):
    response = authorized.post("/api/v1/auth/login", json={"username": "", "password": "DO_NOT_ECHO_SECRET"})
    assert response.status_code == 422 and "DO_NOT_ECHO_SECRET" not in response.text
    response = authorized.get("/api/v1/system/status")
    assert response.status_code == 200 and "TestAdmin@2026!" not in response.text
    assert get_settings().jwt_secret_key not in response.text
