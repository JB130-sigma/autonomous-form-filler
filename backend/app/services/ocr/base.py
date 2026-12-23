"""
app/services/ocr/base.py
------------------------
Abstract base contract and normalized structures for OCR providers.
Decouples preprocessing, provider execution, and postprocessing from API routes.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any
import numpy as np


@dataclass
class OCRProviderOutput:
    """Normalized raw output from a single OCR provider invocation."""
    raw_text: str
    confidence: float
    bboxes: list[dict[str, Any]] = field(default_factory=list)
    provider_name: str = "unknown"
    is_blank: bool = False
    error: str | None = None


class BaseOCRProvider(ABC):
    """Common interface that all OCR providers must implement."""

    name: str = "base"
    supported_languages: tuple[str, ...] = ("en",)

    @abstractmethod
    def is_available(self) -> bool:
        """Return True only if the underlying OCR dependency is installed and loadable."""

    @abstractmethod
    def extract_image(self, img_np: np.ndarray, lang: str = "en") -> OCRProviderOutput:
        """Run OCR on an RGB numpy image array and return normalized text + bboxes."""
