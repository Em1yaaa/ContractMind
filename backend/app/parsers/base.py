from dataclasses import dataclass, field


@dataclass
class ParsedPage:
    page_number: int
    width: float = 0
    height: float = 0
    image_path: str | None = None
    raw_ocr_text: str = ""
    normalized_text: str = ""
    blocks: list[dict] = field(default_factory=list)
    extraction_method: str = "TEXT"
    warning: str | None = None
