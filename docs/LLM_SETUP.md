# 🦙 Local LLM Setup & Configuration Guide (Ollama)

This guide walks you through setting up and verifying the local LLM (Ollama) for offline schema inference and field extraction in the Agentic Form Filler.

---

## 1. Prerequisites & Installation

### Windows / macOS / Linux
1. Download Ollama from [https://ollama.com](https://ollama.com).
2. Install the package following your OS instructions.
3. Start the Ollama background daemon:
   ```bash
   ollama serve
   ```

---

## 2. Model Download

The system defaults to **`llama3:latest`** (and automatically resolves any local installed variant via `resolve_ollama_model()` if the configured model tag is missing):

```bash
ollama pull llama3
```

*(Optional lightweight alternative: `llama3.2`, or `llama3.1:8b` / `mistral`)*

Verify downloaded models:
```bash
ollama list
```

---

## 3. Environment Configuration

Copy `.env.example` to `.env` in `backend/`:

```env
# ── Primary Provider Selection ───────────────────────────────────────────────
LLM_PROVIDER=ollama          # ollama | gemini | openrouter | openai | anthropic
OLLAMA_FALLBACK=true

# ── Local Ollama ─────────────────────────────────────────────────────────────
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3:latest
OLLAMA_TIMEOUT=30.0

# ── Confidence Threshold for Cloud Escalation ────────────────────────────────
INFERENCE_CONFIDENCE_THRESHOLD=0.70

# ── Optional Cloud Providers (never commit real keys!) ──────────────────────
# GEMINI_API_KEY=your-gemini-api-key
# OPENROUTER_API_KEY=your-openrouter-api-key
# OPENAI_API_KEY=your-openai-api-key
# ANTHROPIC_API_KEY=your-anthropic-api-key
```

---

## 4. Smoke Testing with `check_llm.py`

Run the included smoke test script:

```bash
cd backend
.venv\Scripts\python.exe scripts/check_llm.py
```

Expected output when running:
```
[INFO] Checking Ollama daemon at http://localhost:11434 ...
[SUCCESS] Ollama is reachable.
[INFO] Available models on host: ['llama3:latest', ...]
[INFO] Resolved Model : llama3:latest
```

---

## 5. Offline & Unreachable Fallback Behavior

The system is designed with **zero silent failures**:
- When Ollama is active: `InferredFormSchema.llm_available = True`.
- When Ollama is unreachable:
  - System executes a strictly grounded heuristic fallback based on visible text labels.
  - Sets `InferredFormSchema.llm_available = False`.
  - Attaches a visible `ReviewFlag` (non-blocking) alerting the user that the schema was inferred without an active LLM and requires manual confirmation.
  - Never fabricates or hallucinates fields.

---

## 6. Troubleshooting

| Issue | Cause | Fix |
|---|---|---|
| `Connection refused (11434)` | Ollama daemon not running | Run `ollama serve` in a terminal |
| `model 'llama3.2' not found` | Model not downloaded yet | Run `ollama pull llama3.2` |
| `Inference timeout` | Model loading or slow CPU | Increase `OLLAMA_TIMEOUT=30.0` in `.env` |
| Port 11434 conflict | Another process using port | Check `netstat -ano \| findstr 11434` and restart daemon |
