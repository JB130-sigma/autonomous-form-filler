"""
app/services/llm/openai_provider.py
------------------------------------
FF-M: OpenAI adapter (GPT-4o / GPT-4o-mini).
Useful for structured output and vision benchmarking.
"""

from __future__ import annotations

import base64
import json
import logging
import os
from typing import Any, Optional
import httpx

from app.services.llm.base import LLMProvider, mask_pii_in_text

logger = logging.getLogger(__name__)


class OpenAIProvider(LLMProvider):

    def __init__(
        self,
        model_name: Optional[str] = None,
        api_key: Optional[str] = None,
        timeout_s: float = 30.0,
        max_retries: int = 2,
    ):
        model = model_name or os.getenv("OPENAI_MODEL", "gpt-4o")
        super().__init__(model_name=model, timeout_s=timeout_s, max_retries=max_retries)
        self.api_key = api_key or os.getenv("OPENAI_API_KEY", "")

    def health_check(self) -> bool:
        return bool(self.api_key and len(self.api_key) > 10)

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
        }

        openai_messages = []
        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")

            if images and role == "user":
                content_list: list[dict[str, Any]] = [{"type": "text", "text": mask_pii_in_text(content)}]
                for img in images:
                    b64 = base64.b64encode(img).decode("utf-8")
                    content_list.append({
                        "type": "image_url",
                        "image_url": {"url": f"data:image/png;base64,{b64}"},
                    })
                openai_messages.append({"role": role, "content": content_list})
            else:
                openai_messages.append({"role": role, "content": mask_pii_in_text(content)})

        payload = {
            "model": self.model_name,
            "messages": openai_messages,
            "temperature": temperature,
            "response_format": {"type": "json_object"},
        }

        try:
            with httpx.Client(timeout=self.timeout_s) as client:
                r = client.post("https://api.openai.com/v1/chat/completions", headers=headers, json=payload)
                if r.status_code == 200:
                    text_out = r.json()["choices"][0]["message"]["content"]
                    return json.loads(text_out)
        except Exception as e:
            logger.warning(f"[OpenAIProvider] Error: {e}")

        return {}

    def classify(self, text: str, candidates: list[str]) -> tuple[str, float]:
        schema = {"classification": candidates[0], "confidence": 0.8}
        res = self.complete_json(schema, [{"role": "user", "content": f"Classify into {candidates}: {text[:500]}"}])
        return res.get("classification", candidates[0]), float(res.get("confidence", 0.8))

    def vision_check(self, image_bytes: bytes, prompt: str) -> dict[str, Any]:
        schema = {"ok": True, "seen_value": "", "issue": "", "confidence": 0.8}
        return self.complete_json(schema, [{"role": "user", "content": prompt}], images=[image_bytes])
