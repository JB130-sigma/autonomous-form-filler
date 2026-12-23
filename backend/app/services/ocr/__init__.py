"""
app/services/ocr/__init__.py
----------------------------
Pluggable OCR provider registry and factory.
"""

from __future__ import annotations

import os
from app.services.ocr.base import BaseOCRProvider, OCRProviderOutput
from app.services.ocr.paddle_provider import PaddleOCRProvider
from app.services.ocr.rapidocr_provider import RapidOCRProvider, get_rapid_ocr

__all__ = [
    "BaseOCRProvider",
    "OCRProviderOutput",
    "PaddleOCRProvider",
    "RapidOCRProvider",
    "get_ocr_provider",
    "get_rapid_ocr",
    "list_available_ocr_providers",
]


def get_ocr_provider(provider_name: str | None = None, lang: str = "en") -> BaseOCRProvider:
    """
    Select OCR provider cleanly by explicit preference or OCR_PROVIDER env var.
    Automatically falls back from PaddleOCR -> RapidOCR when PaddleOCR is absent.
    """
    choice = (provider_name or os.getenv("OCR_PROVIDER", "auto")).strip().lower()
    paddle = PaddleOCRProvider()
    rapid = RapidOCRProvider()

    if choice == "paddleocr":
        if paddle.is_available():
            return paddle
        return rapid
    if choice == "auto":
        if lang in ("hi", "mr") and paddle.is_available():
            return paddle
        return rapid
    return rapid


def list_available_ocr_providers() -> list[dict[str, object]]:
    providers: list[BaseOCRProvider] = [RapidOCRProvider(), PaddleOCRProvider()]
    return [
        {
            "name": p.name,
            "available": p.is_available(),
            "supported_languages": list(p.supported_languages),
        }
        for p in providers
    ]
