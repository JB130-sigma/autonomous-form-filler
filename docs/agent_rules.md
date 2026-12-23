# 📋 Agent Rules — AGENT_RULES Compliance Guide

> These rules govern ALL code in `backend/app/agents/`, `backend/app/graph/`, and the
> standalone `backend/app/engine/` package. They are non-negotiable and must be
> enforced in every code review.

---

## Rule 1 — Single Responsibility

Each agent file **does exactly one thing**. No agent accumulates responsibilities over time.

| Agent | ONE responsibility |
|-------|-------------------|
| `form_type_agent` | Classify the form, nothing else |
| `ocr_agent` | Run OCR on one page, nothing else |
| `doc_classify_agent` | Label one document, nothing else |
| `extract_agent` | Extract fields from OCR text, nothing else |
| `translate_agent` | Translate text, nothing else |
| `validate_agent` | Run validation checks, nothing else |
| `map_agent` | Map fields to positions, nothing else |
| `human_review_agent` | Surface flags for the user, nothing else |
| `schema_inference_agent` | Infer schema for unknown forms, nothing else |
| `document_guidance_agent` | Build required-docs checklist, nothing else |

---

## Rule 2 — Agent Signature (Pure Partial Updates)

Every agent function must follow this exact signature:

```python
def my_agent(state: AgentState) -> dict:
    # ... do work ...
    return {
        "field_i_own": new_value,
        "route_history": route_history + ["my_agent"],
        # optionally: "error": None  (to clear error after handling)
    }
```

**Never:**
- Return a full `AgentState`
- Mutate `state` in place
- Call another agent function directly
- Access fields you don't own without documenting why

---

## Rule 3 — Routing Lives ONLY in the Orchestrator

```
graph/orchestrator.py  ← the ONLY file with routing logic
```

No agent may ever `import` another agent or decide what happens next.
No `if form_type == "X": do_something_else()` inside an agent.

The orchestrator is a **pure function**: `(AgentState) -> str`. No side effects.
Every conditional edge in `build_graph.py` calls `orchestrate()`.

---

## Rule 4 — No Business Logic in State or Schemas

`graph/state.py` — **type definitions only**. No functions. No validation. No defaults with logic.

`schemas/agent_io.py` — **Pydantic models only**. No classmethods with business logic.

Business logic belongs in:
- `services/` (PDF rendering, LLM calls, OCR, storage)
- `engine/` (pure transformation pipeline)
- `registry/` (form schema lookups)

---

## Rule 5 — Form Knowledge Lives in the Registry

Adding support for a new form **must not require editing any agent file**.

**CORRECT — add to registry only:**
```python
# form_registry.py
"NEW_FORM": {
    "form_type": "NEW_FORM",
    "display_name": "...",
    "required_docs": [...],
    "key_fields": [...],
    "aliases": [...],
}
```

**WRONG — do not do this:**
```python
# inside an agent
if form_type == "NEW_FORM":
    required_docs = [...]  # hardcoded
```

---

## Rule 6 — Plain-Language Reasons, Always

Every `ValidationResult`, `ReviewFlag`, and `needs_review` entry **must** contain a `reason` that:
1. Says **what** failed or is missing
2. Says **why** it matters (regulatory reason, business rule, etc.)
3. Tells the user **what to do** to fix it

**WRONG:**
```python
reason="Invalid value"
reason="PAN check failed"
reason="Missing"
```

**CORRECT:**
```python
reason=(
    "PAN number 'ABCDE123F' is invalid. A valid PAN is 5 uppercase letters, "
    "4 digits, 1 letter (e.g. ABCDE1234F). It is mandatory for KYC under "
    "PMLA regulations. Please check your PAN card."
)
```

---

## Rule 7 — Never Invent Data

Agents must **never guess, infer, or hallucinate** field values.

If a value is not present in OCR text:
- `extract_agent` → returns `null` for that field
- `map_agent` → sets `action = "needs_review"`
- `human_review_agent` → surfaces a `ReviewFlag`

LLM prompts must include explicit negative constraints:
```
"Return null for any field not present verbatim in the input text.
Do not guess. Do not infer. Do not extrapolate."
```

LLM confidence is capped at `0.85` — `1.0` is reserved for values confirmed by validators only.

---

## Rule 8 — Every Write is Checked (Engine Layer)

In `engine/`, the fill pipeline enforces pre-write and post-write checks:

**Pre-write (mapper.py):**
- Value normalized to exact string
- Validated against field's semantic type
- Checked for junk/boilerplate
- Fits within field capacity

**Post-write (verifier.py — 8 checks):**
1. Geometry: drawn rect inside field rect
2. Capacity: char count ≤ max_chars; text width ≤ field width
3. Format: value re-validates against semantic type
4. Label Leakage: value ≠ any label, header, or boilerplate string
5. Round-Trip: text extracted back from PDF equals the written value
6. Coverage: every non-protected field is filled, N/A'd, or listed
7. Consistency: cross-field rules pass
8. Visual QA: (planned) vision model confirms placement

Pipeline fails if any check fails. No silent writes.

---

## Rule 9 — Retry Guard

Agents that can fail must never cause infinite loops.

```python
# In orchestrator.py
MAX_PAGE_RETRIES = 3

# Orchestrator checks this BEFORE routing to any agent
if retry_count >= MAX_PAGE_RETRIES:
    return NODE_HUMAN_REVIEW

# Global guard
if retry_count >= MAX_PAGE_RETRIES * 2:
    return END
```

Every call to `human_review_agent` increments `retry_count`.

---

## Rule 10 — Structured LLM Output Only

All LLM calls must use structured (JSON) output via Pydantic models.
**Never parse LLM free-text with regex or string splitting.**

```python
# CORRECT
from app.schemas.agent_io import InferredFormSchema

llm_result = llm.with_structured_output(InferredFormSchema).invoke(prompt)

# WRONG
raw = llm.invoke(prompt).content
fields = raw.split("\n")  # NEVER
```

Available structured output models in `schemas/agent_io.py`:
- `InferredFormSchema`
- `ValidationResult`
- `ReviewFlag`
- `ManifestEntry`
- `RequiredDoc`

---

## Rule 11 — No Direct DB Access in Agents

Agents work on `AgentState` only. Database reads/writes happen in:
- `routers/process.py` (post graph invocation)
- `services/storage_service.py` (file paths)
- `db/models.py` + `db/session.py` (SQLAlchemy session)

No agent imports `from app.db import ...`.

---

## Rule 12 — Engine Package is Independent

`app/engine/` is a **standalone library** with no imports from:
- `app/agents/`
- `app/graph/`
- `app/services/` (except where explicitly bridged)

It can be called from CLI, tests, or the FastAPI layer.
It does NOT use `form_registry.py` — it discovers schema dynamically from any PDF.

---

## Compliance Checklist (use in code review)

Before merging any PR, verify:

- [ ] Agent has exactly one responsibility
- [ ] Agent returns a partial dict, not full state
- [ ] No agent imports another agent
- [ ] Routing decision is in `orchestrator.py`, not in the agent
- [ ] New form added to `form_registry.py`, not hardcoded in agents
- [ ] All `ValidationResult` and `ReviewFlag` reasons are plain-language + actionable
- [ ] No invented / guessed values in LLM prompts or extraction
- [ ] LLM output uses structured Pydantic model
- [ ] No DB calls in agent functions
- [ ] All new writes pass verifier checks (engine layer)
- [ ] Tests added for new agent logic
