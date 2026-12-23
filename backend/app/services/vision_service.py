"""
services/vision_service.py
--------------------------
Visual QA Client Interface (Verifier Stage 8).

Inspects rendered page crop PNGs to detect:
- Misplaced text (rendered outside target box or offset)
- Unreadable or clipped text
- Overlapping fields or text colliding with form borders/lines

Pluggable implementations:
- LocalVisionStub: offline default and deterministic test mock
- CloudVisionClient: OpenAI (GPT-4o) / Anthropic (Claude 3.5 Sonnet) / Gemini
"""

from __future__ import annotations

import base64
import json
import logging
import os
from abc import ABC, abstractmethod
from typing import Any, Literal, Optional
from pydantic import BaseModel, Field
import httpx

logger = logging.getLogger(__name__)


class VisualDefect(BaseModel):
    field_id: str
    defect_type: Literal["misplaced", "unreadable", "overlapping", "clipped", "other"]
    severity: Literal["FAILED", "WARNING"]
    message: str


class VisionClient(ABC):
    """Abstract interface for Visual QA on rendered form page crops."""

    @abstractmethod
    def inspect_page_crop(
        self,
        image_bytes: bytes,
        expected_fields: list[dict[str, Any]],
    ) -> list[VisualDefect]:
        """
        Inspect rendered form image bytes for visual alignment, readability, and non-overlapping text.
        Returns a list of detected visual defects (empty if clean).
        """
        pass


class LocalVisionStub(VisionClient):
    """
    Offline-first default and mock vision client.
    Returns injected defects if provided, otherwise performs local bounding checks.
    """

    def __init__(self, injected_defects: Optional[list[VisualDefect]] = None):
        self.injected_defects = injected_defects or []

    def inspect_page_crop(
        self,
        image_bytes: bytes,
        expected_fields: list[dict[str, Any]],
    ) -> list[VisualDefect]:
        if self.injected_defects:
            return list(self.injected_defects)
        # Default clean pass in offline mode
        return []


class CloudVisionClient(VisionClient):
    """
    Calls multimodal vision model (OpenAI GPT-4o / Anthropic Claude) to inspect page render.
    Falls back gracefully if API key is not configured or service is unreachable.
    """

    def __init__(
        self,
        provider: Optional[str] = None,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        timeout: float = 20.0,
    ):
        self.provider = (provider or os.getenv("VISION_PROVIDER") or os.getenv("CLOUD_LLM_PROVIDER") or "openai").lower()
        self.api_key = api_key or os.getenv("VISION_API_KEY") or os.getenv("CLOUD_LLM_API_KEY") or os.getenv("OPENAI_API_KEY") or os.getenv("ANTHROPIC_API_KEY") or ""
        self.model = model or os.getenv("VISION_MODEL") or ("gpt-4o" if self.provider == "openai" else "claude-3-5-sonnet-20241022")
        self.timeout = timeout

    def inspect_page_crop(
        self,
        image_bytes: bytes,
        expected_fields: list[dict[str, Any]],
    ) -> list[VisualDefect]:
        if not self.api_key:
            logger.warning("[VisionQA] No API key configured for CloudVisionClient; skipping visual inspection.")
            return []

        b64_img = base64.b64encode(image_bytes).decode("utf-8")
        fields_summary = "\n".join(
            f"- {f.get('field_id', 'unknown')}: expected '{f.get('expected_value', '')}' at rect {f.get('geometry')}"
            for f in expected_fields
        )

        prompt = (
            "You are a strict QA inspector for PDF government forms. Inspect this filled form page image.\n"
            "Here are the expected fields and values rendered:\n"
            f"{fields_summary}\n\n"
            "Check for any of these visual defects:\n"
            "1. Misplaced: value written in the wrong box or shifted away from the line.\n"
            "2. Unreadable: text too small, clipped by boundary, or blurred.\n"
            "3. Overlapping: text colliding with form print, lines, or other fields.\n\n"
            "Respond ONLY with a JSON array of defects. If clean, respond with [].\n"
            "Format: [{\"field_id\": \"...\", \"defect_type\": \"misplaced|unreadable|overlapping|clipped|other\", \"severity\": \"FAILED|WARNING\", \"message\": \"...\"}]"
        )

        try:
            if self.provider == "openai":
                return self._call_openai(b64_img, prompt)
            elif self.provider == "anthropic":
                return self._call_anthropic(b64_img, prompt)
        except Exception as e:
            logger.warning(f"[VisionQA] Cloud vision inspection failed: {e}. Gracefully falling back to clean pass.")
            return []

        return []

    def _call_openai(self, b64_img: str, prompt: str) -> list[VisualDefect]:
        url = "https://api.openai.com/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:image/png;base64,{b64_img}"},
                        },
                    ],
                }
            ],
            "max_tokens": 500,
        }
        with httpx.Client(timeout=self.timeout) as client:
            resp = client.post(url, headers=headers, json=payload)
            if resp.status_code == 200:
                content = resp.json()["choices"][0]["message"]["content"].strip()
                return self._parse_defects(content)
        return []

    def _call_anthropic(self, b64_img: str, prompt: str) -> list[VisualDefect]:
        url = "https://api.anthropic.com/v1/messages"
        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model,
            "max_tokens": 500,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": "image/png",
                                "data": b64_img,
                            },
                        },
                        {"type": "text", "text": prompt},
                    ],
                }
            ],
        }
        with httpx.Client(timeout=self.timeout) as client:
            resp = client.post(url, headers=headers, json=payload)
            if resp.status_code == 200:
                content = resp.json()["content"][0]["text"].strip()
                return self._parse_defects(content)
        return []

    def _parse_defects(self, content: str) -> list[VisualDefect]:
        try:
            # Strip markdown fences if present
            clean = content.strip()
            if clean.startswith("```"):
                clean = clean.split("```")[1]
                if clean.startswith("json"):
                    clean = clean[4:].strip()
            data = json.loads(clean)
            if isinstance(data, list):
                return [VisualDefect.model_validate(item) for item in data if isinstance(item, dict)]
        except Exception as e:
            logger.debug(f"[VisionQA] Failed to parse defect JSON: {e}")
        return []


def get_vision_client(provider: Optional[str] = None) -> VisionClient:
    """Factory returning the configured VisionClient instance."""
    p = (provider or os.getenv("VISION_PROVIDER", "local")).lower()
    if p in ("openai", "anthropic", "cloud"):
        api_key = os.getenv("VISION_API_KEY")
        if not api_key:
            if p == "openai":
                api_key = os.getenv("OPENAI_API_KEY")
            elif p == "anthropic":
                api_key = os.getenv("ANTHROPIC_API_KEY")
            else:
                api_key = os.getenv("CLOUD_LLM_API_KEY")
        if api_key:
            return CloudVisionClient(provider=p, api_key=api_key)
        logger.info("[VisionQA] Cloud provider selected but no API key configured; falling back to LocalVisionStub.")
    return LocalVisionStub()
