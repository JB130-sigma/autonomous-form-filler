# End-to-End (E2E) Browser Testing with Playwright

This project includes an end-to-end browser test suite using [Playwright](https://playwright.dev/).

## Running the E2E Suite

### Prerequisites
Ensure frontend dependencies and Chromium browser binary are installed:

```bash
cd frontend
npm install
npx playwright install chromium
```

### Running Tests Locally

Run all browser tests headless:
```bash
npm run test:e2e
```

Run tests with interactive UI mode / inspector:
```bash
npx playwright test --ui
```

Run tests with visible browser window:
```bash
npx playwright test --headed
```

View test run HTML reports:
```bash
npx playwright show-report
```

## Scenarios Covered

The test file `frontend/e2e/form-filler.spec.ts` covers the full user journey:
1. **Initial Page Load:** Verifies header branding, default checklist with plain-English regulatory reasons, and file upload zone.
2. **Language Switcher (i18n):** Toggles UI dynamically between English and Hindi, verifying translated text and `localStorage` persistence.
3. **Target Form Upload:** Uploads a PDF form, verifies session initialization, page count badge, and checklist updates.
4. **Supporting Document Upload:** Uploads documents into the checklist, verifying green check badges, filename display, and progress bar percentage update.
5. **Pipeline Execution & Results:** Triggers form filling, verifies loading state, download links (PDF + manifest), dynamic route history nodes, and confidence visualization badges (High, Medium, Low).
6. **Human Review & Verification:** Intercepts blocking review flags, displays plain-English guidance summaries, expands term glossary help, captures user correction, and resumes the pipeline.
7. **Form Layout Inspector:** Opens the annotated page preview modal, navigates pages, zooms, and clicks fields to inspect bounding box geometry and capacity limits.
