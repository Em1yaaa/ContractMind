from io import BytesIO

from fastapi import APIRouter, UploadFile
from starlette.datastructures import Headers

from app.api.dependencies import DB, BusinessUser, CurrentUser
from app.core.config import ROOT
from app.core.errors import AppError
from app.core.workflow import WF_PENDING_LEGAL
from app.models import ContractVersion
from app.repositories.contracts import serialize  # noqa: F401  (kept for compatibility)
from app.services.upload import save_upload
from app.services.workflow import enriched_contract

router = APIRouter(tags=["合成演示"])
DEMO_FILES = [
    ("purchase_risk.docx", "采购合同 · 多项风险", "docx"),
    ("scanned_purchase_risk.pdf", "扫描采购合同 · 签署异常", "scan"),
    ("nda_normal.docx", "保密协议 · 常规样例", "docx"),
    ("outsourcing_risk.docx", "服务外包 · 风险样例", "docx"),
    ("employment_normal.docx", "劳动合同 · 常规样例", "docx"),
    ("sales_risk.docx", "销售合同 · 风险样例", "docx"),
    ("purchase_normal.docx", "采购合同 · 常规样例", "docx"),
    ("mixed_contract.pdf", "电子与扫描混合 PDF", "scan"),
]


@router.get("/demo/contracts")
def demo_list(user: CurrentUser):
    return [
        {"filename": name, "label": label, "kind": kind}
        for name, label, kind in DEMO_FILES
        if (ROOT / "demo_data" / name).is_file()
    ]


@router.post("/demo/contracts/{filename}/upload", status_code=201)
async def demo_upload(filename: str, db: DB, user: BusinessUser):
    if filename not in {item[0] for item in DEMO_FILES}:
        raise AppError("NOT_FOUND", "示例不存在", 404)
    path = ROOT / "demo_data" / filename
    if not path.is_file():
        raise AppError("NOT_FOUND", "请先生成 Demo 数据", 404)
    mime = (
        "application/pdf"
        if filename.endswith(".pdf")
        else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
    file = UploadFile(
        file=BytesIO(path.read_bytes()), filename=filename, headers=Headers({"content-type": mime})
    )
    try:
        contract = await save_upload(file, db, user)
        contract.workflow_status = WF_PENDING_LEGAL
        db.add(
            ContractVersion(
                contract_id=contract.id,
                version_no=1,
                stored_filename=contract.stored_filename,
                original_filename=contract.original_filename,
                file_type=contract.file_type,
                file_size=contract.file_size,
                sha256=contract.sha256,
                uploaded_by_id=user.id,
                change_note="示例合同",
                origin="BUSINESS",
                is_current=True,
            )
        )
        db.commit()
        return enriched_contract(db, contract)
    finally:
        await file.close()
