"""
app/services/ocr/paddle_provider.py
-----------------------------------
Optional PaddleOCR provider implementing BaseOCRProvider.
Honesty rule: is_available() returns True ONLY if the `paddleocr` package
actually imports in the active Python environment. Never fakes availability.
"""

from __future__ import annotations

import importlib.util
from typing import Any, Optional
import numpy as np

from app.services.ocr.base import BaseOCRProvider, OCRProviderOutput
from app.services.ocr.postprocessing import sort_bboxes_reading_order
from app.services.ocr.preprocessing import is_blank_image

_paddle_instances: dict[str, Any] = {}


def _get_paddle_instance(lang: str = "en") -> Optional[Any]:
    if importlib.util.find_spec("paddleocr") is None:
        return None
    lang_code = "hi" if lang in ("hi", "mr", "devanagari") else "en"
    if lang_code not in _paddle_instances:
        try:
            from paddleocr import PaddleOCR  # type: ignore
            _paddle_instances[lang_code] = PaddleOCR(use_angle_cls=True, lang=lang_code, show_log=False)
        except Exception:
            return None
    return _paddle_instances[lang_code]


class PaddleOCRProvider(BaseOCRProvider):
    name = "paddleocr"
    supported_languages = ("en", "hi", "mr")

    def is_available(self) -> bool:
        return importlib.util.find_spec("paddleocr") is not None

    def extract_image(self, img_np: np.ndarray, lang: str = "en") -> OCRProviderOutput:
        if is_blank_image(img_np):
            return OCRProviderOutput(raw_text="", confidence=1.0, bboxes=[], provider_name=self.name, is_blank=True)

        engine = _get_paddle_instance(lang)
        if engine is None:
            return OCRProviderOutput(
                raw_text="",
                confidence=0.0,
                bboxes=[],
                provider_name=self.name,
                error="paddleocr package is not installed in this environment",
            )

        try:
            raw_res = engine.ocr(img_np, cls=True)
            bboxes: list[dict[str, Any]] = []
            for block in (raw_res or []):
                if not block:
                    continue
                for line in block:
                    if not line or len(line) < 2:
                        continue
                    box, (txt, conf) = line[0], line[1]
                    if txt:
                        bboxes.append({"text": str(txt), "bbox": box, "confidence": float(conf)})
            ordered = sort_bboxes_reading_order(bboxes)
            text = "\n".join(b["text"] for b in ordered).strip()
            avg_conf = (sum(b["confidence"] for b in ordered) / len(ordered)) if ordered else 0.0
            return OCRProviderOutput(
                raw_text=text,
                confidence=avg_conf,
                bboxes=ordered,
                provider_name=self.name,
                is_blank=False,
            )
        except Exception as exc:
            return OCRProviderOutput(
                raw_text="",
                confidence=0.0,
                bboxes=[],
                provider_name=self.name,
                error=str(exc),
            )
