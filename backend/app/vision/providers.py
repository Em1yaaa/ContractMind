from pathlib import Path

from app.llm.service import LLMService
from app.schemas.domain import VisualConfirmation
from app.vision.base import BaseVisionProvider


class LLMVisionProvider(BaseVisionProvider):
    def __init__(self, llm: LLMService):
        self.llm = llm

    def confirm(self, image: Path, finding_type: str) -> VisualConfirmation:
        return self.llm.vision_call(image, finding_type)
