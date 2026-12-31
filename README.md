# Autonomous Form Filler (Multilingual Agentic System)

This is a multilingual (**English**, **Hindi**, and **Marathi**) AI based form filling web app. It help users to upload any blank form and their supporting documents, then it reads the documents, extract useful details, and fill the form automatically.

It is build using **FastAPI**, **LangGraph**, **PyMuPDF**, **RapidOCR**, **Playwright**, and **React + TypeScript + Vite**.

---

## Main Features

- **112 Registered Forms (EN / HI / MR) + Custom Forms**:
  - Total **112 form schemas** are registered inside the system: **56 English**, **28 Hindi**, and **28 Marathi** (`backend/app/registry/`).
  - Covers Aadhaar, PAN, Passport, CKYC, Bank Accounts, Loans (Home, Personal, Education, MUDRA, PMEGP, MSME), RTO Form 20, Vehicle Transfer, ITR forms, EPF/EPS, Insurance claims, Scholarship, Domicile, PM-KISAN and more.
  - There is also a **Supported Forms** button in the header that shows all registered forms with their direct PDF link, official download page, or online portal link.
  - If you upload a completely unknown or custom form, the system still tries to understand it using OCR, dynamic schema inference, and layout detection.

- **Separate Offline and Online Form Filling Modes**:
  - **Offline Mode (PDF & Image)**:
    - Accepts blank **PDF, PNG, JPG, JPEG, JFIF, WebP, GIF, BMP, TIF, TIFF** files (up to **25 MB** and **100 pages** per PDF).
    - Also checks magic bytes so valid renamed files still gets uploaded properly.
    - Uses both AcroForm filling and coordinate overlay (for dotted lines, underlines, boxes, checkboxes, and scanned image forms).
    - Scanned / image-only pages are handled automatically with **RapidOCR + OpenCV**.
  - **Online Mode (Playwright Automation)**:
    - Works on authorized web forms (tested on multi-step replicas like JEE Main, GATE, and MHT-CET registration forms).
    - You can **Inspect** a webpage, see auto-mapped fields, run **Preview Fill** to take a screenshot without submitting, and only submit after giving explicit approval.
    - It pauses safely if CAPTCHA or MFA is detected and never bypasses security gates.

- **Clean Minimal UI & 3-Bar Navigation Menu**:
  - Simple light SaaS interface with a **3-bar menu icon** on the left side of the header that opens Dashboard, New Application, My Documents, Application History, Voice Assistant, and Settings.
  - Includes a dedicated **9:16 Mobile View** toggle and **EN / हिन्दी / मराठी** language switcher.
  - Sign-in is **optional** in local dev mode (`ENV=dev`), or can be enabled in production with `ALLOW_ANONYMOUS_ACCESS=true`.

- **OCR, Translation & LLM Support**:
  - Uses native PyMuPDF text extraction for digital PDFs and RapidOCR when a page is scanned.
  - Single LLM provider wrapper (`backend/app/services/llm/`) that supports **Groq**, **Ollama**, **Gemini**, **OpenRouter**, **OpenAI**, and **Anthropic**, with regex/heuristic fallbacks if no LLM is available.
  - Preserves Devanagari matching so Hindi and Marathi forms can be identified and processed properly.

- **Human Review, Voice Assistant & User Vault**:
  - Lets you edit, confirm, reject, or review low-confidence fields before exporting the final PDF.
  - Full Voice Assistant mode helps users answer questions by voice or text with term explanations.
  - **User Vault** saves uploaded documents and profile fields so you don't need to upload the same documents every time.

- **Security Basics**:
  - Password hashing (PBKDF2-HMAC-SHA256) and JWT auth for accounts.
  - Per-user session isolation so users can only access their own files.
  - Blocks unsafe PDF actions (`/JavaScript`, `/JS`, `/Launch`), blocks SSRF metadata IPs in online mode, and uses configurable `TRUSTED_ORIGINS` for CORS.
  - API keys are loaded only from `.env` files (never hardcoded).

---

## Project Structure

```text
agentic-form-filler/
├── backend/
│   ├── app/
│   │   ├── main.py                  # FastAPI entry point and CORS setup
│   │   ├── db/                      # SQLAlchemy models (User, Application, Vault, Jobs, Checkpoints)
│   │   ├── routers/                 # auth, upload, process, jobs, review, forms, assist, vault, online_form
│   │   ├── agents/                  # LangGraph agent nodes (classify, ocr, extract, map, review, fill)
│   │   ├── graph/                   # Shared state, orchestration graph, SQLite checkpointer
│   │   ├── engine/                  # Geometric field detector, semantic typer, mapper
│   │   ├── registry/                # 56 EN + 28 HI + 28 MR schemas + unknown schema inference
│   │   └── services/                # pdf_service, scanned_form_filler, online_form_service, llm/, ocr_service
│   ├── tests/                       # Unit, security, registry, agent, and Playwright tests
│   ├── .env.example                 # Example env file
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── App.tsx                  # Main layout, 3-bar drawer, Offline/Online modes
│   │   ├── i18n.ts                  # English, Hindi, Marathi translations
│   │   └── components/              # UploadFlow, OnlineFormPanel, SupportedFormsModal, ReviewScreen, Vault, etc.
│   ├── e2e/                         # Playwright E2E tests
│   └── package.json
├── docs/                            # Extra project docs and deployment notes
└── render.yaml                      # Render backend deployment config
```

---

## How to Run Locally (Windows PowerShell)

### 1. Setup Backend Environment

Copy `backend/.env.example` to `backend/.env` and update values as needed:

```env
ENV=dev
JWT_SECRET_KEY=replace-with-strong-random-secret
TRUSTED_ORIGINS=http://localhost:3000,http://127.0.0.1:3000
LLM_PROVIDER=ollama
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3:latest
MAX_UPLOAD_SIZE_MB=25
MAX_PDF_PAGES=100
```

If you want to use Groq instead of Ollama, set `LLM_PROVIDER=groq` and put your key in `backend/.env`. Do not commit `.env` to GitHub.

### 2. Start Backend (`http://127.0.0.1:8000`)

```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### 3. Start Frontend (`http://127.0.0.1:3000`)

```powershell
cd frontend
npm install
npm run dev -- --host 127.0.0.1 --port 3000
```

---

## Running Tests

### Backend Tests

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest tests/routers/test_security.py -q
.\.venv\Scripts\python.exe -m pytest tests/registry/ tests/agents/ -q
.\.venv\Scripts\python.exe -m pytest tests/services/test_online_form_service.py -v
```

### Frontend Checks

```powershell
cd frontend
npm run lint
npx tsc --noEmit
npm test -- --run
npm run build
```

---

## Deployment

- **Frontend**: Deployed on Vercel using `frontend` as the Root Directory (`astra-deploy` branch).
- **Backend**: Configured for Render using `render.yaml` and `backend/Dockerfile`.
- Set `ALLOW_ANONYMOUS_ACCESS=true` on Render if you want users to use the app without signing in.

---

## Known Limitations

- Handwritten or very blurry scanned forms may still need manual review before downloading.
- Live government exam portals (like NTA, GOAPS, CET Cell) use login, OTP, and CAPTCHA, so online automation stops there and asks the user to complete those steps manually.
- Some government websites block direct PDF downloads or keep forms behind login portals, so the Supported Forms list clearly labels each link as **Direct PDF**, **Official Download Page**, or **Online Portal Only**.
- Older commits from early project history had exposed API keys; those keys should be rotated/revoked by the owner in their cloud console.
