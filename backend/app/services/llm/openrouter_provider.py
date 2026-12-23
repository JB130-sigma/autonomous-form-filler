"""
app/services/llm/openrouter_provider.py
----------------------------------------
OpenRouter unified API adapter (OpenAI-compatible chat completions).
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


class OpenRouterProvider(LLMProvider):

    def __init__(
        self,
        model_name: Optional[str] = None,
        api_key: Optional[str] = None,
        timeout_s: float = 30.0,
        max_retries: int = 2,
    ):
        model = model_name or os.getenv("OPENROUTER_MODEL", "google/gemini-2.5-flash")
        super().__init__(model_name=model, timeout_s=timeout_s, max_retries=max_retries)
        self.api_key = api_key or os.getenv("OPENROUTER_API_KEY", "")

    def health_check(self) -> bool:
        return bool(self.api_key and len(self.api_key.strip()) > 10)

    def complete_json(
        self,
        schema: dict[str, Any],
        messages: list[dict[str, Any]],
        images: Optional[list[bytes]] = None,
        temperature: float = 0.0,
    ) -> dict[str, Any]:
        if not self.health_check():
            return {}

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": os.getenv("OPENROUTER_SITE_URL", "http://localhost:5173"),
            "X-Title": os.getenv("OPENROUTER_APP_NAME", "Multilingual Agentic Form Filler"),
        }

        or_messages = []
        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            if images and role == "user":
                content_list: list[dict[str, Any]] = [
                    {"type": "text", "text": mask_pii_in_text(content)}
                ]
                for img in images:
                    b64 = base64.b64encode(img).decode("utf-8")
                    content_list.append({
                        "type": "image_url",
                        "image_url": {"url": f"data:image/png;base64,{b64}"},
                    })
                or_messages.append({"role": role, "content": content_list})
            else:
                or_messages.append({"role": role, "content": mask_pii_in_text(content)})

        payload = {
            "model": self.model_name,
            "messages": or_messages,
            "temperature": temperature,
            "response_format": {"type": "json_object"},
        }

        for attempt in range(max(1, self.max_retries + 1)):
            try:
                with httpx.Client(timeout=self.timeout_s) as client:
                    r = client.post(
                        "https://openrouter.ai/api/v1/chat/completions",
                        headers=headers,
                        json=payload,
                    )
                if r.status_code == 200:
                    text_out = r.json()["choices"][0]["message"]["content"]
                    return json.loads(text_out)
                if r.status_code == 429 and attempt < self.max_retries:
                    time.sleep(0.5 * (attempt + 1))
                    continue
                if r.status_code in (401, 403):
                    logger.warning("[OpenRouterProvider] Unauthorized (%s).", r.status_code)
                    return {}
            except Exception as e:
                logger.warning("[OpenRouterProvider] Attempt %d error: %s", attempt + 1, e)
                if attempt < self.max_retries:
                    time.sleep(0.3)

        return {}

    def classify(self, text: str, candidates: list[str]) -> tuple[str, float]:
        schema = {"classification": candidates[0], "confidence": 0.8}
        res = self.complete_json(
            schema,
            [{"role": "user", "content": f"Classify into {candidates}: {text[:500]}"}],
        )
        chosen = res.get("classification")
        if chosen in candidates:
            return chosen, float(res.get("confidence", 0.8))
        return candidates[0], 0.5

    def vision_check(self, image_bytes: bytes, prompt: str) -> dict[str, Any]:
        schema = {"ok": True, "seen_value": "", "issue": "", "confidence": 0.8}
        return self.complete_json(schema, [{"role": "user", "content": prompt}], images=[image_bytes])
