"""
app/services/llm/gemini_provider.py
------------------------------------
FF-M: Google Gemini provider adapter.
Useful for multilingual Indic language processing and OCR grounding benchmarks.
"""

from __future__ import annotations

import base64
import json
import logging
import os
import time
from typing import Any, Optional
import httpx

from app.services.llm.base import LLMProvider, mask_pii_in_text

logger = logging.getLogger(__name__)


def load_gemini_keys_from_env() -> list[str]:
    """Load deduplicated Gemini API keys from environment variables only."""
    candidates = [
        os.getenv("GEMINI_API_KEY_1", ""),
        os.getenv("GEMINI_API_KEY_2", ""),
        os.getenv("GEMINI_API_KEY_3", ""),
        os.getenv("GEMINI_API_KEY_4", ""),
        os.getenv("GEMINI_API_KEY_5", ""),
        os.getenv("GEMINI_API_KEY", ""),
    ]
    seen: set[str] = set()
    keys: list[str] = []
    for k in candidates:
        ks = k.strip()
        if ks and len(ks) > 10 and not ks.startswith("YOUR_") and ks not in seen:
            seen.add(ks)
            keys.append(ks)
    return keys


class GeminiProvider(LLMProvider):

    def __init__(
        self,
        model_name: Optional[str] = None,
        api_key: Optional[str] = None,
        api_keys: Optional[list[str]] = None,
        timeout_s: float = 30.0,
        max_retries: int = 2,
    ):
        model = model_name or os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
        super().__init__(model_name=model, timeout_s=timeout_s, max_retries=max_retries)
        if api_keys is not None:
            self.api_keys = [k.strip() for k in api_keys if k and k.strip()]
        elif api_key:
            self.api_keys = [api_key.strip()]
        else:
            self.api_keys = load_gemini_keys_from_env()
        self.api_key = self.api_keys[0] if self.api_keys else ""

    def health_check(self) -> bool:
        return any(len(k) > 10 for k in self.api_keys)

    def complete_json(
        self,
        schema: dict[str, Any],
        messages: list[dict[str, Any]],
        images: Optional[list[bytes]] = None,
        temperature: float = 0.0,
    ) -> dict[str, Any]:
        if not self.health_check():
            return {}

        parts: list[dict[str, Any]] = []
        if images:
            for img in images:
                parts.append({
                    "inline_data": {
                        "mime_type": "image/png",
                        "data": base64.b64encode(img).decode("utf-8"),
                    }
                })

        text_content = mask_pii_in_text("\n".join(m.get("content", "") for m in messages))
        if schema:
            prompt = (
                f"Output strict JSON conforming to this schema:\n{json.dumps(schema)}\n\n"
                f"Input:\n{text_content}"
            )
        else:
            prompt = text_content
        parts.append({"text": prompt})

        payload = {
            "contents": [{"parts": parts}],
            "generationConfig": {
                "response_mime_type": "application/json",
                "temperature": temperature,
            },
        }

        fallback_models = [self.model_name]
        for cand in ("gemini-2.0-flash", "gemini-1.5-flash"):
            if cand not in fallback_models:
                fallback_models.append(cand)

        for idx, key in enumerate(self.api_keys):
            for model_name in fallback_models:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={key}"
                try:
                    with httpx.Client(timeout=self.timeout_s) as client:
                        r = client.post(url, json=payload)
                    if r.status_code == 200:
                        text_out = r.json()["candidates"][0]["content"]["parts"][0]["text"]
                        parsed = json.loads(text_out)
                        return parsed if isinstance(parsed, dict) else {}
                    if r.status_code == 404:
                        logger.warning("[GeminiProvider] Key %d model '%s' returned HTTP 404; trying fallback model.", idx + 1, model_name)
                        continue
                    if r.status_code == 429:
                        logger.warning("[GeminiProvider] Key %d rate-limited (429); rotating.", idx + 1)
                        time.sleep(0.25)
                        break
                    if r.status_code in (401, 403):
                        logger.warning("[GeminiProvider] Key %d unauthorized (%s); rotating.", idx + 1, r.status_code)
                        break
                    logger.warning("[GeminiProvider] Key %d returned HTTP %s.", idx + 1, r.status_code)
                    break
                except Exception as e:
                    logger.warning("[GeminiProvider] Key %d error: %s", idx + 1, e)
                    break

        return {}

    def classify(self, text: str, candidates: list[str]) -> tuple[str, float]:
        schema = {"classification": candidates[0], "confidence": 0.8}
        res = self.complete_json(schema, [{"role": "user", "content": f"Classify into {candidates}: {text[:500]}"}])
        return res.get("classification", candidates[0]), float(res.get("confidence", 0.8))

    def vision_check(self, image_bytes: bytes, prompt: str) -> dict[str, Any]:
        schema = {"ok": True, "seen_value": "", "issue": "", "confidence": 0.8}
        return self.complete_json(schema, [{"role": "user", "content": prompt}], images=[image_bytes])
