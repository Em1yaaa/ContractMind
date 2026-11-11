import hashlib
import uuid
import zipfile
from io import BytesIO
from pathlib import Path

import pymupdf
from fastapi import UploadFile
from PIL import Image, ImageOps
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
IMAGE_EXTENSIONS = {"png", "jpg", "jpeg"}


def safe_upload_name(filename: str | None) -> str:
    original = (filename or "contract").replace("\\", "/").split("/")[-1]
    return "".join(c for c in original if c.isprintable())[:240] or "contract"


def validate_upload_metadata(file: UploadFile) -> tuple[str, str]:
    original = safe_upload_name(file.filename)
    extension = Path(original).suffix.lower().lstrip(".")
    if extension not in MIME_TYPES:
        raise AppError("INVALID_FILE", "仅支持 DOCX、PDF、PNG、JPG、JPEG")
    # application/octet-stream is accepted only after byte-level verification.
    if file.content_type not in MIME_TYPES[extension] | {"application/octet-stream"}:
        raise AppError("INVALID_FILE", "文件 MIME 类型不匹配")
    return original, extension


async def read_upload(file: UploadFile, limit: int) -> bytes:
    data = bytearray()
    while block := await file.read(1024 * 1024):
        data.extend(block)
        if len(data) > limit:
            raise AppError("FILE_TOO_LARGE", f"单个文件不得超过 {limit // 1024 // 1024} MB", 413)
    if not data:
        raise AppError("INVALID_FILE", "文件为空")
    return bytes(data)


def persist_contract(
    *,
    db: Session,
    user: User,
    name: str,
    original_filename: str,
    stored_filename: str,
    file_type: str,
    path: Path,
) -> Contract:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while block := stream.read(1024 * 1024):
            digest.update(block)
    contract = Contract(
        owner_id=user.id,
        name=name,
        original_filename=original_filename,
        stored_filename=stored_filename,
        file_type=file_type,
        file_size=path.stat().st_size,
        sha256=digest.hexdigest(),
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


def store_upload_bytes(data: bytes, extension: str, folder: str = "contracts") -> tuple[str, str, int]:
    """Persist validated bytes with a UUID name; returns (stored, sha256, size)."""
    stored = f"{uuid.uuid4().hex}.{extension}"
    path = get_settings().storage_root / folder / stored
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return stored, hashlib.sha256(data).hexdigest(), len(data)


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
    settings = get_settings()
    original, extension = validate_upload_metadata(file)
    data = await read_upload(file, settings.max_upload_size_mb * 1024 * 1024)
    validate_content(data, extension)
    stored = f"{uuid.uuid4().hex}.{extension}"
    path = settings.storage_root / "contracts" / stored
    path.write_bytes(data)
    return persist_contract(
        db=db,
        user=user,
        name=Path(original).stem,
        original_filename=original,
        stored_filename=stored,
        file_type=extension,
        path=path,
    )


def append_image_page(document: pymupdf.Document, data: bytes, extension: str) -> None:
    with Image.open(BytesIO(data)) as original:
        normalized = ImageOps.exif_transpose(original)
        normalized.load()
        if normalized.mode in {"RGBA", "LA"} or "transparency" in normalized.info:
            rgba = normalized.convert("RGBA")
            image = Image.new("RGB", rgba.size, "white")
            image.paste(rgba, mask=rgba.getchannel("A"))
        else:
            image = normalized.convert("RGB")

        encoded = BytesIO()
        if extension == "png":
            image.save(encoded, format="PNG", optimize=True)
        else:
            image.save(encoded, format="JPEG", quality=95, subsampling=0, optimize=True)

        longest_side = 842.0
        scale = longest_side / max(image.width, image.height)
        page_width = max(72.0, image.width * scale)
        page_height = max(72.0, image.height * scale)
        page = document.new_page(width=page_width, height=page_height)
        page.insert_image(page.rect, stream=encoded.getvalue(), keep_proportion=True)


async def save_ordered_image_uploads(files: list[UploadFile], db: Session, user: User) -> Contract:
    settings = get_settings()
    count_limit = min(settings.max_image_upload_count, settings.max_document_pages)
    if not files:
        raise AppError("INVALID_FILE", "请选择至少一张合同图片")
    if len(files) > count_limit:
        raise AppError("INVALID_FILE", f"合同图片不得超过 {count_limit} 张")

    per_file_limit = settings.max_upload_size_mb * 1024 * 1024
    batch_limit = settings.max_image_batch_size_mb * 1024 * 1024
    pages: list[tuple[str, str, bytes]] = []
    total_size = 0
    for file in files:
        original, extension = validate_upload_metadata(file)
        if extension not in IMAGE_EXTENSIONS:
            raise AppError("INVALID_FILE", "多文件上传仅支持 PNG、JPG、JPEG 合同图片")
        data = await read_upload(file, per_file_limit)
        total_size += len(data)
        if total_size > batch_limit:
            raise AppError(
                "FILE_TOO_LARGE",
                f"合同图片总大小不得超过 {settings.max_image_batch_size_mb} MB",
                413,
            )
        validate_content(data, extension)
        pages.append((original, extension, data))

    stored = f"{uuid.uuid4().hex}.pdf"
    path = settings.storage_root / "contracts" / stored
    document = pymupdf.open()
    try:
        for _, extension, data in pages:
            append_image_page(document, data, extension)
        document.save(path, garbage=4, deflate=True)
    except Exception as exc:
        path.unlink(missing_ok=True)
        if isinstance(exc, AppError):
            raise
        raise AppError("INVALID_FILE", "合同图片合并失败，请检查图片是否完整") from exc
    finally:
        document.close()

    first_stem = Path(pages[0][0]).stem[:200] or "合同扫描件"
    original_filename = f"{first_stem} 等 {len(pages)} 张图片.pdf"
    return persist_contract(
        db=db,
        user=user,
        name=f"{first_stem}（{len(pages)}页）",
        original_filename=original_filename,
        stored_filename=stored,
        file_type="pdf",
        path=path,
    )
