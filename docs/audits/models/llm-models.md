# LLM Models Audit

- **Primary Local Provider:** Ollama (`OllamaProvider` in `app/services/llm/ollama_provider.py`)
  - **Resolved Installed Model on Host:** `llama3:latest` (dynamically resolved via `/api/tags` when `llama3.2` absent)
  - **Base URL:** `http://localhost:11434`
  - **Hardware / Size:** Local CPU/GPU GGUF (~4.7 GB for `llama3:latest`); requires active `ollama serve`
  - **Smoke Check Result:** Daemon reachable (`Available models on host: ['llama3:latest']`, `Resolved Model: llama3:latest`); cold-load 10s generation timed out prior to warm-up (configurable via `OLLAMA_TIMEOUT=30.0`).
- **Cloud Providers (Unified `LLMProvider` abstraction, env keys only):**
  - `GeminiProvider` (env multi-key rotation + PII masking before external call)
  - `OpenRouterProvider` (`OPENROUTER_API_KEY`)
  - `OpenAIProvider` (`OPENAI_API_KEY`)
  - `AnthropicProvider` (`ANTHROPIC_API_KEY`)
- **Failover Behavior:** Zero silent failures; falls back to grounded heuristic schema inference (`llm_available=False` + non-blocking `ReviewFlag`) and deterministic extractors when LLMs are offline or rate-limited.
- **Perplexity / Benchmark MMLU:** **NOT EVALUATED** (domain unit/mocked JSON tests in `tests/services/test_llm_provider.py`).
- **Last Evaluation:** 2026-12-21
