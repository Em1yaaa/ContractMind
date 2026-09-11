from abc import ABC, abstractmethod
from pathlib import Path

from app.schemas.domain import VisualConfirmation


class BaseVisionProvider(ABC):
    @abstractmethod
    def confirm(self, image: Path, finding_type: str) -> VisualConfirmation:
        """Confirm a visual candidate, never its legal authenticity."""
