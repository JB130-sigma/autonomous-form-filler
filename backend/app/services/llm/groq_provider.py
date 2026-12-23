"""
app/services/llm/groq_provider.py
---------------------------------
Groq ultra-fast LLM provider adapter (OpenAI-compatible chat completions)
with multi-key rotation read EXCLUSIVELY from environment variables:
  GROQ_API_KEY_1 .. GROQ_API_KEY_10, GROQ_API_KEY
"""

from __future__ import annotations

import json
import logging
import os
import re
import time
from typing import Any, Optional

import httpx

from app.services.llm.base import LLMProvider, mask_pii_in_text

logger = logging.getLogger(__name__)

_GROQ_ENDPOINT = "https://api.groq.com/openai/v1/chat/completions"
_DEFAULT_GROQ_MODEL = "openai/gpt-oss-120b"
_FALLBACK_GROQ_MODELS = ("openai/gpt-oss-120b", "qwen/qwen3.8-27b", "openai/gpt-oss-20b")


def load_groq_keys_from_env() -> list[str]:
    """Load deduplicated Groq API keys from environment variables only."""
    candidates: list[str] = [os.getenv(f"GROQ_API_KEY_{i}", "") for i in range(1, 11)]
    candidates.append(os.getenv("GROQ_API_KEY", ""))

    seen: set[str] = set()
    keys: list[str] = []
    for k in candidates:
        ks = (k or "").strip()
        if ks and len(ks) > 12 and not ks.startswith("YOUR_") and ks not in seen:
            seen.add(ks)
            keys.append(ks)
    return keys


def _parse_json_object(text_out: str) -> dict[str, Any]:
    raw = (text_out or "").strip()
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except Exception:
        # Strip markdown fences or leading/trailing prose if present
        m = re.search(r"\{.*\}", raw, re.DOTALL)
        if m:
            try:
                parsed = json.loads(m.group(0))
                return parsed if isinstance(parsed, dict) else {}
            except Exception:
                return {}
    return {}


class GroqProvider(LLMProvider):
    """OpenAI-compatible Groq provider with automatic multi-key rotation."""

    def __init__(
        self,
        model_name: Optional[str] = None,
        api_key: Optional[str] = None,
        api_keys: Optional[list[str]] = None,
        timeout_s: float = 25.0,
        max_retries: int = 2,
    ):
        model = model_name or os.getenv("GROQ_MODEL", _DEFAULT_GROQ_MODEL)
        super().__init__(model_name=model, timeout_s=timeout_s, max_retries=max_retries)
        if api_keys is not None:
            self.api_keys = [k.strip() for k in api_keys if k and k.strip()]
        elif api_key:
            self.api_keys = [api_key.strip()]
        else:
            self.api_keys = load_groq_keys_from_env()
        self.api_key = self.api_keys[0] if self.api_keys else ""

    def health_check(self) -> bool:
        return any(len(k) > 12 for k in self.api_keys)

    def complete_json(
        self,
        schema: dict[str, Any],
        messages: list[dict[str, Any]],
        images: Optional[list[bytes]] = None,
        temperature: float = 0.0,
    ) -> dict[str, Any]:
        if not self.health_check():
            return {}

        groq_messages: list[dict[str, str]] = [
            {
                "role": "system",
                "content": (
                    "You are a precise structured-data AI assistant. "
                    "Respond ONLY with a single valid JSON object. Never fabricate missing facts."
                ),
            }
        ]
        for msg in messages:
            role = msg.get("role", "user")
            content = mask_pii_in_text(str(msg.get("content", "")))
            if schema and role == "user":
                content = f"Return strict JSON matching this schema hint:\n{json.dumps(schema)}\n\n{content}"
            groq_messages.append({"role": role, "content": content})

        models_to_try = [self.model_name] + [m for m in _FALLBACK_GROQ_MODELS if m != self.model_name]

        for idx, key in enumerate(self.api_keys):
            headers = {
                "Authorization": f"Bearer {key}",
                "Content-Type": "application/json",
            }
            for model_name in models_to_try:
                payload = {
                    "model": model_name,
                    "messages": groq_messages,
                    "temperature": temperature,
                    "response_format": {"type": "json_object"},
                }
                try:
                    with httpx.Client(timeout=self.timeout_s) as client:
                        r = client.post(_GROQ_ENDPOINT, headers=headers, json=payload)
                    if r.status_code == 200:
                        text_out = r.json()["choices"][0]["message"]["content"]
                        parsed = _parse_json_object(text_out)
                        if parsed:
                            return parsed
                        logger.warning("[GroqProvider] Key %d returned non-JSON content.", idx + 1)
                        break
                    if r.status_code == 400:
                        # Retry once without strict response_format (some Groq reasoning models emit 400 on json_validate_failed)
                        plain_payload = {k: v for k, v in payload.items() if k != "response_format"}
                        with httpx.Client(timeout=self.timeout_s) as client:
                            r2 = client.post(_GROQ_ENDPOINT, headers=headers, json=plain_payload)
                        if r2.status_code == 200:
                            text_out = r2.json()["choices"][0]["message"]["content"]
                            parsed = _parse_json_object(text_out)
                            if parsed:
                                return parsed
                        logger.warning("[GroqProvider] Key %d model '%s' returned HTTP 400; trying fallback.", idx + 1, model_name)
                        continue
                    if r.status_code == 404:
                        logger.warning("[GroqProvider] Key %d model '%s' returned HTTP 404; trying fallback.", idx + 1, model_name)
                        continue
                    if r.status_code == 429:
                        logger.warning("[GroqProvider] Key %d rate-limited (429); rotating.", idx + 1)
                        time.sleep(0.15)
                        break
                    if r.status_code in (401, 403):
                        logger.warning("[GroqProvider] Key %d unauthorized (%s); rotating.", idx + 1, r.status_code)
                        break
                    logger.warning("[GroqProvider] Key %d returned HTTP %s; rotating.", idx + 1, r.status_code)
                    break
                except Exception as exc:
                    logger.warning("[GroqProvider] Key %d error: %s", idx + 1, exc)
                    break

        return {}

    def classify(self, text: str, candidates: list[str]) -> tuple[str, float]:
        schema = {"classification": candidates[0], "confidence": 0.8}
        res = self.complete_json(
            schema,
            [{"role": "user", "content": f"Classify into {candidates}: {text[:800]}"}],
        )
        chosen = res.get("classification")
        if chosen in candidates:
            return chosen, float(res.get("confidence", 0.8))
        return candidates[0], 0.5

    def vision_check(self, image_bytes: bytes, prompt: str) -> dict[str, Any]:
        return {"ok": True, "seen_value": "", "issue": "Groq text provider does not perform vision QA.", "confidence": 0.0}
