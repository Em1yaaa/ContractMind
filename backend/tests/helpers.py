import time
from io import BytesIO

from docx import Document


def docx_bytes(text: str) -> bytes:
    doc = Document()
    for line in text.splitlines():
        doc.add_paragraph(line)
    stream = BytesIO()
    doc.save(stream)
    return stream.getvalue()


def upload_docx(
    client,
    content: str = "采购合同\n甲方：测试甲公司\n乙方：测试乙公司\n合同金额：100000元\n第一条 乙方承担无限责任。\n第二条 甲方有单方解除权。",
) -> dict:
    response = client.post(
        "/api/v1/contracts/upload",
        files={
            "file": (
                "test.docx",
                docx_bytes(content),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def review(client, contract_id: int) -> dict:
    response = client.post(f"/api/v1/contracts/{contract_id}/review")
    assert response.status_code == 202, response.text
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        state = client.get(f"/api/v1/contracts/{contract_id}/review-status").json()
        if state["task"]["status"] in {"SUCCESS", "FAILED"}:
            break
        time.sleep(0.03)
    assert state["task"]["status"] == "SUCCESS", state
    return client.get(f"/api/v1/contracts/{contract_id}").json()
