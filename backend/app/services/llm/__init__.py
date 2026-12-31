"""
app/services/llm/__init__.py
----------------------------
FF-M: Swappable LLM Provider Layer package.
"""

from __future__ import annotations

import os
from typing import Optional

from app.services.llm.base import (
    LLMProvider,
    LLMProviderInfo,
    mask_pii_in_text,
    validate_source_span,
)
from app.services.llm.anthropic_provider import AnthropicProvider
from app.services.llm.ollama_provider import OllamaProvider, resolve_ollama_model, list_ollama_models
from app.services.llm.gemini_provider import GeminiProvider
from app.services.llm.groq_provider import GroqProvider, load_groq_keys_from_env
from app.services.llm.openai_provider import OpenAIProvider
from app.services.llm.openrouter_provider import OpenRouterProvider


def get_llm_provider(tier: str = "primary") -> LLMProvider:
    """
    Factory function returning the configured LLMProvider.
    Controlled by env vars:
      LLM_PROVIDER: 'groq' | 'anthropic' | 'ollama' | 'gemini' | 'openai' | 'openrouter' | 'auto' (default: 'anthropic')
      tier: 'primary' | 'fast' | 'escalation'
    """
    provider_name = os.getenv("LLM_PROVIDER", "anthropic").lower().strip()
    timeout_s = float(os.getenv("LLM_TIMEOUT_S", "30.0"))
    max_retries = int(os.getenv("LLM_MAX_RETRIES", "2"))

    if provider_name == "groq" or (provider_name == "auto" and load_groq_keys_from_env()):
        model = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
        provider = GroqProvider(model_name=model, timeout_s=timeout_s, max_retries=max_retries)
        if not provider.health_check() and os.getenv("OLLAMA_FALLBACK", "true").lower() == "true":
            ollama = OllamaProvider()
            if ollama.health_check():
                return ollama
        return provider

    elif provider_name == "ollama":
        model = resolve_ollama_model(os.getenv("OLLAMA_MODEL", "llama3:latest"))
        return OllamaProvider(model_name=model, timeout_s=timeout_s, max_retries=max_retries)

    elif provider_name == "gemini":
        model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
        provider = GeminiProvider(model_name=model, timeout_s=timeout_s, max_retries=max_retries)
        if not provider.health_check() and os.getenv("OLLAMA_FALLBACK", "true").lower() == "true":
            ollama = OllamaProvider()
            if ollama.health_check():
                return ollama
        return provider

    elif provider_name == "openrouter":
        model = os.getenv("OPENROUTER_MODEL", "google/gemini-2.5-flash")
        return OpenRouterProvider(model_name=model, timeout_s=timeout_s, max_retries=max_retries)

    elif provider_name == "openai":
        model = os.getenv("OPENAI_MODEL", "gpt-4o")
        return OpenAIProvider(model_name=model, timeout_s=timeout_s, max_retries=max_retries)

    else:
        if tier == "fast":
            model = os.getenv("LLM_MODEL_FAST", "claude-haiku-5-5")
        elif tier == "escalation":
            model = os.getenv("LLM_MODEL_ESCALATION", "claude-opus-5-5")
        else:
            model = os.getenv("LLM_MODEL_PRIMARY", "claude-sonnet-5-5")

        provider = AnthropicProvider(model_name=model, timeout_s=timeout_s, max_retries=max_retries)
        if not provider.health_check():
            ollama = OllamaProvider()
            if ollama.health_check():
                return ollama
        return provider


__all__ = [
    "LLMProvider",
    "LLMProviderInfo",
    "AnthropicProvider",
    "OllamaProvider",
    "GeminiProvider",
    "GroqProvider",
    "OpenAIProvider",
    "OpenRouterProvider",
    "get_llm_provider",
    "load_groq_keys_from_env",
    "resolve_ollama_model",
    "list_ollama_models",
    "mask_pii_in_text",
    "validate_source_span",
]
