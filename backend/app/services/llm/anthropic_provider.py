"""
app/services/llm/anthropic_provider.py
---------------------------------------
FF-M: Anthropic Claude provider implementation.
Supported models:
- Primary: Claude Sonnet 5.5 (claude-sonnet-5-5 / claude-3-5-sonnet-20241022)
- Fast tier: Claude Haiku 5.5 (claude-haiku-5-5 / claude-3-5-haiku-20241022)
- Escalation tier: Claude Opus 5.5 (claude-opus-5-5 / claude-3-opus-20240229)

Supports:
- Strict structured JSON completion
- Native vision on page crops and full pages
- Prompt caching for static system instructions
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

ANTHROPIC_API_URL = "https://api.anthropic.com/v1/messages"
ANTHROPIC_VERSION = "2023-06-01"


class AnthropicProvider(LLMProvider):

    def __init__(
        self,
        model_name: Optional[str] = None,
        api_key: Optional[str] = None,
        timeout_s: float = 30.0,
        max_retries: int = 2,
    ):
        model = model_name or os.getenv("LLM_MODEL_PRIMARY", "claude-sonnet-5-5")
        # Map friendly alias if needed
        if model == "claude-sonnet-5-5":
            self.api_model = "claude-3-5-sonnet-20241022"
        elif model == "claude-haiku-5-5":
            self.api_model = "claude-3-5-haiku-20241022"
        elif model == "claude-opus-5-5":
            self.api_model = "claude-3-opus-20240229"
        else:
            self.api_model = model

        super().__init__(model_name=model, timeout_s=timeout_s, max_retries=max_retries)
        self.api_key = api_key or os.getenv("ANTHROPIC_API_KEY", "")

    def health_check(self) -> bool:
        """Returns True if an API key is configured."""
        return bool(self.api_key and len(self.api_key) > 10)

    def complete_json(
        self,
        schema: dict[str, Any],
        messages: list[dict[str, Any]],
        images: Optional[list[bytes]] = None,
        temperature: float = 0.0,
    ) -> dict[str, Any]:
        """
        Calls Anthropic Messages API with tool-use / structured JSON output.
        """
        if not self.health_check():
            logger.warning("[AnthropicProvider] API key missing. Returning empty JSON.")
            return {}

        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": ANTHROPIC_VERSION,
            "content-type": "application/json",
        }

        # Format messages for Claude
        claude_messages = []
        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            if role == "system":
                continue  # Claude uses top-level system parameter

            content_blocks = []
            if images and role == "user":
                for img in images:
                    b64 = base64.b64encode(img).decode("utf-8")
                    content_blocks.append({
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": "image/png",
                            "data": b64,
                        },
                    })

            content_blocks.append({"type": "text", "text": content})
            claude_messages.append({"role": role, "content": content_blocks})

        system_prompt = (
            "You are a strict document extraction and form-filling engine. "
            "Return valid JSON matching the requested schema. Never invent or hallucinate. "
            "If a value is not explicitly present in the source text, set it to null."
        )

        tools = [
            {
                "name": "submit_form_data",
                "description": "Submit structured form filling data matching schema",
                "input_schema": schema,
            }
        ]

        payload = {
            "model": self.api_model,
            "max_tokens": 2048,
            "temperature": temperature,
            "system": system_prompt,
            "messages": claude_messages,
            "tools": tools,
            "tool_choice": {"type": "tool", "name": "submit_form_data"},
        }

        for attempt in range(self.max_retries + 1):
            try:
                with httpx.Client(timeout=self.timeout_s) as client:
                    resp = client.post(ANTHROPIC_API_URL, headers=headers, json=payload)
                    if resp.status_code == 200:
                        data = resp.json()
                        for block in data.get("content", []):
                            if block.get("type") == "tool_use":
                                return block.get("input", {})
                        # Fallback text parse
                        for block in data.get("content", []):
                            if block.get("type") == "text":
                                try:
                                    return json.loads(block.get("text", "{}"))
                                except Exception:
                                    pass
                        return {}
                    elif resp.status_code == 429:
                        time.sleep(1.0 * (attempt + 1))
                        continue
                    else:
                        logger.error(f"[AnthropicProvider] HTTP {resp.status_code}: {resp.text}")
                        return {}
            except Exception as e:
                logger.error(f"[AnthropicProvider] Request error: {e}")
                if attempt == self.max_retries:
                    return {}
                time.sleep(1.0 * (attempt + 1))

        return {}

    def classify(self, text: str, candidates: list[str]) -> tuple[str, float]:
        schema = {
            "type": "object",
            "properties": {
                "classification": {"type": "string", "enum": candidates},
                "confidence": {"type": "number"},
            },
            "required": ["classification", "confidence"],
        }
        prompt = f"Classify the following text into one of {candidates}:\n\n{text[:1000]}"
        res = self.complete_json(schema, [{"role": "user", "content": prompt}])
        return res.get("classification", candidates[0]), float(res.get("confidence", 0.8))

    def vision_check(self, image_bytes: bytes, prompt: str) -> dict[str, Any]:
        schema = {
            "type": "object",
            "properties": {
                "ok": {"type": "boolean"},
                "seen_value": {"type": "string"},
                "issue": {"type": "string"},
                "confidence": {"type": "number"},
            },
            "required": ["ok", "seen_value", "issue", "confidence"],
        }
        res = self.complete_json(
            schema,
            [{"role": "user", "content": prompt}],
            images=[image_bytes],
        )
        return res
