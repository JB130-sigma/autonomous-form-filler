"""
app/services/llm/ollama_provider.py
------------------------------------
FF-M: Local Ollama on-premises air-gapped provider.
Used when PII cannot leave the network (e.g. strict DPDP / government deployments).
"""

from __future__ import annotations

import json
import logging
import os
import time
from typing import Any, Optional
import httpx

from app.services.llm.base import LLMProvider

logger = logging.getLogger(__name__)


def list_ollama_models(base_url: Optional[str] = None, timeout: float = 2.0) -> list[str]:
    """Return list of locally installed Ollama model names from /api/tags."""
    url = (base_url or os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")).rstrip("/")
    try:
        with httpx.Client(timeout=timeout) as client:
            r = client.get(f"{url}/api/tags")
            if r.status_code == 200:
                models = r.json().get("models", [])
                return [m.get("name", "") for m in models if m.get("name")]
    except Exception:
        pass
    return []


def resolve_ollama_model(requested: Optional[str] = None, base_url: Optional[str] = None) -> str:
    """
    Resolve configured Ollama model against actually installed models on host.
    Avoids failing/hanging when e.g. 'llama3.2' is configured but 'llama3:latest' is installed.
    """
    target = (requested or os.getenv("OLLAMA_MODEL") or "llama3:latest").strip()
    installed = list_ollama_models(base_url=base_url)
    if not installed:
        return target

    if target in installed:
        return target
    if f"{target}:latest" in installed:
        return f"{target}:latest"

    target_base = target.split(":", 1)[0]
    for m in installed:
        if m.split(":", 1)[0] == target_base:
            logger.warning(
                "[OllamaProvider] Requested model '%s' not found; using installed '%s'.",
                target,
                m,
            )
            return m

    for m in installed:
        if target_base.startswith(m.split(":", 1)[0]) or m.split(":", 1)[0].startswith("llama3"):
            logger.warning(
                "[OllamaProvider] Requested model '%s' not found (installed: %s); falling back to '%s'.",
                target,
                installed,
                m,
            )
            return m

    logger.warning(
        "[OllamaProvider] Requested model '%s' not found; using '%s'.",
        target,
        installed[0],
    )
    return installed[0]


class OllamaProvider(LLMProvider):

    def __init__(
        self,
        model_name: Optional[str] = None,
        base_url: Optional[str] = None,
        timeout_s: float = 20.0,
        max_retries: int = 1,
    ):
        self.base_url = (base_url or os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")).rstrip("/")
        explicit = model_name is not None
        requested = model_name or os.getenv("OLLAMA_MODEL", "llama3:latest")
        model = requested if explicit else resolve_ollama_model(requested, base_url=self.base_url)
        super().__init__(model_name=model, timeout_s=timeout_s, max_retries=max_retries)

    def health_check(self) -> bool:
        try:
            with httpx.Client(timeout=2.0) as client:
                r = client.get(f"{self.base_url}/api/tags")
                return r.status_code == 200
        except Exception:
            return False

    def complete_json(
        self,
        schema: dict[str, Any],
        messages: list[dict[str, Any]],
        images: Optional[list[bytes]] = None,
        temperature: float = 0.0,
    ) -> dict[str, Any]:
        combined_prompt = "\n".join(f"{m.get('role', 'user')}: {m.get('content', '')}" for m in messages)
        prompt = (
            f"You are a structured data extractor. Return JSON matching this schema:\n"
            f"{json.dumps(schema, indent=2)}\n\n"
            f"Input:\n{combined_prompt}\n\n"
            f"Output JSON:"
        )

        active_model = resolve_ollama_model(self.model_name, base_url=self.base_url)
        payload: dict[str, Any] = {
            "model": active_model,
            "prompt": prompt,
            "stream": False,
            "format": "json",
            "options": {"temperature": temperature},
        }

        for attempt in range(max(1, self.max_retries + 1)):
            try:
                with httpx.Client(timeout=self.timeout_s) as client:
                    resp = client.post(f"{self.base_url}/api/generate", json=payload)
                    if resp.status_code == 200:
                        raw = resp.json().get("response", "{}")
                        return json.loads(raw)
            except Exception as e:
                logger.warning("[OllamaProvider] Attempt %d error: %s", attempt + 1, e)
                if attempt < self.max_retries:
                    time.sleep(0.3)

        return {}

    def classify(self, text: str, candidates: list[str]) -> tuple[str, float]:
        schema = {"classification": candidates[0], "confidence": 0.8}
        res = self.complete_json(schema, [{"role": "user", "content": f"Classify: {text[:500]} into {candidates}"}])
        chosen = res.get("classification")
        if chosen in candidates:
            return chosen, float(res.get("confidence", 0.8))
        return candidates[0], 0.5

    def vision_check(self, image_bytes: bytes, prompt: str) -> dict[str, Any]:
        # Local text fallback if vision not supported on small model
        return {"ok": True, "seen_value": "", "issue": "", "confidence": 0.5}
