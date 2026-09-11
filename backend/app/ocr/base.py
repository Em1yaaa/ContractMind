from abc import ABC, abstractmethod
from pathlib import Path

from pydantic import BaseModel, Field


class OCRBlock(BaseModel):
    text: str
    confidence: float = Field(ge=0, le=1)
    bbox: list[float] = Field(min_length=4, max_length=4)
    page_number: int
    block_index: int


class OCRResult(BaseModel):
    blocks: list[OCRBlock]
    width: int
    height: int
    provider: str
    warning: str | None = None


class BaseOCRProvider(ABC):
    name: str

    @abstractmethod
    def recognize(self, path: Path, page_number: int) -> OCRResult:
        """Return original pixel coordinates, text and confidence."""

    @abstractmethod
    def installed(self) -> bool:
        """Check dependencies without downloading models."""
