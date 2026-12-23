"""
scripts/check_llm.py
--------------------
Smoke test for verifying local Ollama connectivity and model readiness.
Run:
    python scripts/check_llm.py
"""

from __future__ import annotations

import os
import sys
import httpx
from dotenv import load_dotenv

# Ensure backend root is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.services.llm_service import check_ollama_health, OLLAMA_BASE_URL, OLLAMA_MODEL
from app.services.llm.ollama_provider import resolve_ollama_model


def main() -> int:
    load_dotenv()
    resolved_model = resolve_ollama_model(OLLAMA_MODEL, base_url=OLLAMA_BASE_URL)
    print("=" * 60)
    print(" MULTILINGUAL AGENTIC FORM FILLER — LLM HEALTH CHECK")
    print("=" * 60)
    print(f"Target URL     : {OLLAMA_BASE_URL}")
    print(f"Configured     : {OLLAMA_MODEL}")
    print(f"Resolved Model : {resolved_model}")
    print("-" * 60)

    # 1. Health check
    print(f"[*] Checking health at {OLLAMA_BASE_URL}/api/tags...")
    healthy = check_ollama_health(timeout=4.0)

    if not healthy:
        print("[FAIL] Ollama is unreachable!")
        print("       Please ensure Ollama is installed and running (`ollama serve`).")
        print("       See docs/LLM_SETUP.md for instructions.")
        return 1

    print("[SUCCESS] Ollama daemon is reachable.")

    # 2. List models
    try:
        with httpx.Client(timeout=4.0) as client:
            resp = client.get(f"{OLLAMA_BASE_URL.rstrip('/')}/api/tags")
            data = resp.json()
            models = [m.get("name") for m in data.get("models", [])]
            print(f"[*] Available models on host: {models}")

            if resolved_model in models:
                print(f"[SUCCESS] Resolved model '{resolved_model}' is installed.")
            else:
                print(f"[WARN] Target model '{OLLAMA_MODEL}' was not found in downloaded models.")
                print(f"       Run: `ollama pull {OLLAMA_MODEL}`")
    except Exception as e:
        print(f"[WARN] Could not parse model list: {e}")

    # 3. Test generate prompt
    print(f"[*] Testing simple prompt generation with model '{resolved_model}'...")
    try:
        from app.services.llm_service import _call_ollama
        res = _call_ollama("Reply with the single word 'OK' if you receive this.", timeout=10.0)
        if res:
            print(f"[SUCCESS] LLM response received: {res.strip()[:60]}")
        else:
            print("[WARN] No response generated (timeout or model not ready).")
    except Exception as e:
        print(f"[WARN] Generation failed: {e}")

    print("=" * 60)
    return 0


if __name__ == "__main__":
    sys.exit(main())
