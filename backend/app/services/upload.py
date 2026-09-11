import hashlib
import uuid
import zipfile
from io import BytesIO
from pathlib import Path

from fastapi import UploadFile
from PIL import Image
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.models import Contract, User

MIME_TYPES = {
    "docx": {"application/vnd.openxmlformats-officedocument.wordprocessingml.document"},
    "pdf": {"application/pdf"},
    "png": {"image/png"},
    "jpg": {"image/jpeg"},
    "jpeg": {"image/jpeg"},
}


def validate_content(data: bytes, extension: str) -> None:
    try:
        if extension == "pdf":
            if not data.startswith(b"%PDF-"):
                raise ValueError("signature")
        elif extension == "docx":
            with zipfile.ZipFile(BytesIO(data)) as archive:
                infos = archive.infolist()
                if len(infos) > 3000 or sum(i.file_size for i in infos) > 80_000_000:
                    raise ValueError("zip limits")
                if any(i.flag_bits & 1 for i in infos):
                    raise ValueError("encrypted zip")
                if (
                    "word/document.xml" not in archive.namelist()
                    or "[Content_Types].xml" not in archive.namelist()
                ):
                    raise ValueError("not docx")
        else:
            with Image.open(BytesIO(data)) as image:
                expected = "PNG" if extension == "png" else "JPEG"
                if image.format != expected or image.width * image.height > 25_000_000:
                    raise ValueError("image format/size")
                image.verify()
    except Exception as exc:
        raise AppError("INVALID_FILE", "文件内容与扩展名不符、已损坏或超出安全限制") from exc


async def save_upload(file: UploadFile, db: Session, user: User) -> Contract:
    original = (file.filename or "contract").replace("\\", "/").split("/")[-1]
    original = "".join(c for c in original if c.isprintable())[:240]
    extension = Path(original).suffix.lower().lstrip(".")
    if extension not in MIME_TYPES:
        raise AppError("INVALID_FILE", "仅支持 DOCX、PDF、PNG、JPG、JPEG")
    # application/octet-stream is accepted only after byte-level verification.
    if file.content_type not in MIME_TYPES[extension] | {"application/octet-stream"}:
        raise AppError("INVALID_FILE", "文件 MIME 类型不匹配")
    limit = get_settings().max_upload_size_mb * 1024 * 1024
    data = bytearray()
    while block := await file.read(1024 * 1024):
        data.extend(block)
        if len(data) > limit:
            raise AppError("FILE_TOO_LARGE", f"文件不得超过 {get_settings().max_upload_size_mb} MB", 413)
    if not data:
        raise AppError("INVALID_FILE", "文件为空")
    validate_content(bytes(data), extension)
    stored = f"{uuid.uuid4().hex}.{extension}"
    path = get_settings().storage_root / "contracts" / stored
    path.write_bytes(data)
    contract = Contract(
        owner_id=user.id,
        name=Path(original).stem,
        original_filename=original,
        stored_filename=stored,
        file_type=extension,
        file_size=len(data),
        sha256=hashlib.sha256(data).hexdigest(),
    )
    try:
        db.add(contract)
        db.commit()
        db.refresh(contract)
        return contract
    except Exception:
        db.rollback()
        path.unlink(missing_ok=True)
        raise
