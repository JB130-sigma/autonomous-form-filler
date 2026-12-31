"""
app/services/ocr/rapidocr_provider.py
-------------------------------------
Local offline OCR provider powered by rapidocr_onnxruntime.
Lazy-loads the model singleton on first image inference.
Includes rotation retry (90 / 180 / 270 deg) for non-blank images that yield empty results.
"""

from __future__ import annotations

from typing import Any, Optional
import numpy as np

from app.services.ocr.base import BaseOCRProvider, OCRProviderOutput
from app.services.ocr.postprocessing import sort_bboxes_reading_order
from app.services.ocr.preprocessing import is_blank_image, preprocess_image_for_ocr, rotate_image_90

_rapid_ocr_instance: Optional[Any] = None


def get_rapid_ocr() -> Optional[Any]:
    """Lazy-initializes and returns the RapidOCR engine singleton."""
    global _rapid_ocr_instance
    if _rapid_ocr_instance is None:
        try:
            from rapidocr_onnxruntime import RapidOCR
            _rapid_ocr_instance = RapidOCR()
        except Exception:
            _rapid_ocr_instance = None
    return _rapid_ocr_instance


class RapidOCRProvider(BaseOCRProvider):
    name = "rapidocr"
    supported_languages = ("en",)

    def is_available(self) -> bool:
        return get_rapid_ocr() is not None

    def _run_once(self, engine: Any, img_np: np.ndarray) -> tuple[str, float, list[dict[str, Any]]]:
        results, _ = engine(img_np)
        if not results:
            return "", 0.0, []
        confs = [float(r[2]) for r in results if r and len(r) > 2 and r[2] is not None]
        avg_conf = sum(confs) / len(confs) if confs else 0.88
        bboxes: list[dict[str, Any]] = []
        for r in results:
            if r and len(r) > 1 and r[1]:
                bbox_coords = r[0] if isinstance(r[0], (list, tuple)) else []
                conf = float(r[2]) if len(r) > 2 and r[2] is not None else avg_conf
                bboxes.append({
                    "text": str(r[1]),
                    "bbox": bbox_coords,
                    "confidence": conf,
                })
        ordered = sort_bboxes_reading_order(bboxes)
        text = "\n".join(b["text"] for b in ordered).strip()
        if not text:
            return "", 0.0, []
        return text, max(avg_conf, 0.85), ordered

    def extract_image(self, img_np: np.ndarray, lang: str = "en") -> OCRProviderOutput:
        if is_blank_image(img_np):
            return OCRProviderOutput(
                raw_text="",
                confidence=1.0,
                bboxes=[],
                provider_name=self.name,
                is_blank=True,
            )

        engine = get_rapid_ocr()
        if engine is None:
            return OCRProviderOutput(
                raw_text="[Scanned image without OCR layer]",
                confidence=0.40,
                bboxes=[],
                provider_name=self.name,
                error="RapidOCR runtime unavailable",
            )

        try:
            text, conf, bboxes = self._run_once(engine, img_np)
            if not text:
                # Retry with OpenCV preprocessing (upscale + CLAHE contrast)
                prep_img, _ = preprocess_image_for_ocr(img_np)
                text, conf, bboxes = self._run_once(engine, prep_img)
            if not text:
                # Retry rotated orientations (e.g. sideways/upside-down scans)
                for k in (1, 3, 2):
                    rot_img = rotate_image_90(img_np, k)
                    t_r, c_r, b_r = self._run_once(engine, rot_img)
                    if t_r:
                        text, conf, bboxes = t_r, c_r, b_r
                        break
            if text:
                return OCRProviderOutput(
                    raw_text=text,
                    confidence=conf,
                    bboxes=bboxes,
                    provider_name=self.name,
                    is_blank=False,
                )
        except Exception as exc:
            return OCRProviderOutput(
                raw_text="[Scanned image without OCR layer]",
                confidence=0.40,
                bboxes=[],
                provider_name=self.name,
                is_blank=False,
                error=str(exc),
            )

        return OCRProviderOutput(
            raw_text="[Scanned image without OCR layer]",
            confidence=0.40,
            bboxes=[],
            provider_name=self.name,
            is_blank=False,
            error="OCR yielded no text on non-blank image",
        )
