"""
app/services/ocr/preprocessing.py
---------------------------------
OpenCV / NumPy image preprocessing and blank-page detection for OCR:
- Blank page detection (pixel variance & ink ratio) so genuinely blank pages
  are never confused with OCR failures on textured/inked scans.
- Contrast enhancement (CLAHE) & gentle upscaling for small low-DPI scans.
- Rotation helper (0 / 90 / 180 / 270) when text detection yields zero lines.
"""

from __future__ import annotations

import numpy as np

try:
    import cv2
except ImportError:
    cv2 = None  # type: ignore[assignment]


def _to_gray(img_np: np.ndarray) -> np.ndarray:
    if img_np.ndim == 2:
        return img_np
    if cv2 is not None and img_np.shape[2] >= 3:
        return cv2.cvtColor(img_np[:, :, :3], cv2.COLOR_RGB2GRAY)
    return img_np.mean(axis=2).astype(np.uint8)


def is_blank_image(img_np: np.ndarray, ink_threshold: float = 0.0015) -> bool:
    """
    Distinguish a genuinely blank white/uniform page from an inked page.
    Returns True if standard deviation < 3.0 OR fraction of dark/ink pixels < ink_threshold.
    """
    if img_np is None or img_np.size == 0:
        return True
    gray = _to_gray(img_np)
    if float(np.std(gray)) < 3.0:
        return True
    # Count foreground strokes that deviate significantly from median paper brightness
    median_val = float(np.median(gray))
    ink_pixels = int(np.sum(np.abs(gray.astype(np.float32) - median_val) > 28.0))
    ink_ratio = ink_pixels / float(gray.size)
    return ink_ratio < ink_threshold


def preprocess_image_for_ocr(img_np: np.ndarray) -> tuple[np.ndarray, list[str]]:
    """
    Prepare an image array for OCR:
    - Converts grayscale / RGBA -> RGB uint8
    - Upscales very small images (< 600px on short/wide readable band)
    - Applies light CLAHE contrast boost + denoising when OpenCV is available
    """
    steps: list[str] = []
    if img_np is None or img_np.size == 0:
        return img_np, steps

    if img_np.ndim == 2:
        rgb = np.stack([img_np, img_np, img_np], axis=-1)
        steps.append("gray_to_rgb")
    elif img_np.shape[2] == 4:
        rgb = img_np[:, :, :3]
        steps.append("strip_alpha")
    else:
        rgb = img_np

    if cv2 is None:
        return rgb, steps

    h, w = rgb.shape[:2]
    # Upscale small crops/scans for crisper character recognition
    if min(h, w) < 220 or max(h, w) < 500:
        scale = 2.0
        rgb = cv2.resize(rgb, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
        steps.append("upscale_2x")

    # Apply CLAHE contrast enhancement on L channel
    try:
        lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)
        l_chan, a_chan, b_chan = cv2.split(lab)
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        cl = clahe.apply(l_chan)
        merged = cv2.merge((cl, a_chan, b_chan))
        rgb = cv2.cvtColor(merged, cv2.COLOR_LAB2RGB)
        steps.append("clahe_contrast")
    except Exception:
        pass

    return rgb, steps


def rotate_image_90(img_np: np.ndarray, k_90: int) -> np.ndarray:
    """Rotate image counter-clockwise by 90 * k_90 degrees cleanly."""
    k = k_90 % 4
    if k == 0:
        return img_np
    return np.rot90(img_np, k=k).copy()
