import { test, expect } from "@playwright/test";

test.describe("Multilingual Agentic Form Filler - End-to-End Workflow", () => {
  test.beforeEach(async ({ page }) => {
    // Navigate to frontend root
    await page.goto("/");
  });

  test("1. Initial page load displays header, default checklist with regulatory reasons, and upload area", async ({ page }) => {
    await expect(page.getByRole("heading", { name: /Multilingual Agentic Form Filler/i })).toBeVisible();
    await expect(page.getByText(/Offline-First LangGraph Orchestration/i)).toBeVisible();

    // Check default checklist
    const checklistHeader = page.getByRole("heading", { name: /Required Supporting Documents/i });
    await expect(checklistHeader).toBeVisible();

    // Verify regulatory reasons are shown
    await expect(page.getByText(/Establishes applicant identity and citizenship/i)).toBeVisible();
    await expect(page.getByText(/Mandatory for KYC identification and tax compliance/i)).toBeVisible();

    // Initial readiness bar should be 0%
    await expect(page.getByTestId("upload-progress-bar")).toHaveCSS("width", "0px");
  });

  test("2. Language switcher toggles UI between English and Hindi with persistence", async ({ page }) => {
    // Click Hindi switch
    const hiBtn = page.getByTestId("lang-switch-hi");
    await hiBtn.click();

    // Verify Hindi translations appeared
    await expect(page.getByRole("heading", { name: "बहुभाषी एजेंटिक फॉर्म भरण प्रणाली" })).toBeVisible();
    await expect(page.getByRole("heading", { name: "आवश्यक सहायक दस्तावेज" })).toBeVisible();
    await expect(page.getByRole("button", { name: "एजेंटिक फॉर्म भरना शुरू करें" })).toBeVisible();

    // Verify localStorage has persisted 'hi'
    const storedLang = await page.evaluate(() => localStorage.getItem("app_language"));
    expect(storedLang).toBe("hi");

    // Click Marathi switch
    const mrBtn = page.getByTestId("lang-switch-mr");
    await mrBtn.click();
    await expect(page.getByRole("button", { name: "एजेंटिक फॉर्म भरणे सुरू करा" })).toBeVisible();

    // Click back to English
    const enBtn = page.getByTestId("lang-switch-en");
    await enBtn.click();

    await expect(page.getByRole("heading", { name: "Multilingual Agentic Form Filler" })).toBeVisible();
    await expect(page.getByRole("heading", { name: "Required Supporting Documents" })).toBeVisible();
  });

  test("3. Upload form updates session, checklist and unlocks agent runner", async ({ page }) => {
    // Intercept /api/v1/upload/form with mocked response
    await page.route("**/api/v1/upload/form", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          session_id: "e2e-session-123",
          filename: "sample_pan_form.pdf",
          display_name: "PAN Card Application (Form 49A)",
          total_pages: 2,
          schema_source: "registry",
          required_docs: [
            {
              doc_type: "poi_doc",
              display_name: "Proof of Identity",
              reason: "Required under IT Rules 114 to confirm applicant identity.",
            },
            {
              doc_type: "poa_doc",
              display_name: "Proof of Address",
              reason: "Required under IT Rules 114 to verify communication address.",
            },
          ],
        }),
      });
    });

    // Upload a dummy PDF
    const fileInput = page.locator('input[type="file"]').first();
    await fileInput.setInputFiles({
      name: "sample_pan_form.pdf",
      mimeType: "application/pdf",
      buffer: Buffer.from("%PDF-1.4 sample pdf"),
    });

    // Verify form uploaded banner and session state
    await expect(page.getByText(/PAN Card Application \(Form 49A\)/i)).toBeVisible();
    await expect(page.getByText(/2 page\(s\) detected/i)).toBeVisible();

    // Verify "Preview Form Layout" button is unlocked
    const previewBtn = page.getByTestId("open-layout-preview-btn");
    await expect(previewBtn).toBeVisible();
  });

  test("4. Document upload marks checklist item uploaded with green badge and progress update", async ({ page }) => {
    // Seed session in sessionStorage
    await page.evaluate(() => {
      sessionStorage.setItem("form_session_id", "e2e-session-123");
      sessionStorage.setItem("target_form_name", "PAN Application");
      sessionStorage.setItem("total_pages", "1");
      sessionStorage.setItem(
        "required_docs",
        JSON.stringify([
          {
            doc_type: "aadhaar",
            display_name: "Aadhaar Card",
            reason: "Identity proof",
            uploaded: false,
          },
          {
            doc_type: "pan",
            display_name: "PAN Card",
            reason: "Tax KYC",
            uploaded: false,
          },
        ])
      );
    });

    await page.reload();

    // Intercept document upload
    await page.route("**/api/v1/upload/e2e-session-123/document", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          status: "success",
          filename: "my_aadhaar.pdf",
          doc_type: "aadhaar",
        }),
      });
    });

    // Upload aadhaar file in checklist
    const aadhaarRow = page.getByTestId("doc-row-aadhaar");
    const docInput = aadhaarRow.locator('input[type="file"]');
    await docInput.setInputFiles({
      name: "my_aadhaar.pdf",
      mimeType: "application/pdf",
      buffer: Buffer.from("%PDF-1.4 aadhaar content"),
    });

    // Verify green check and badge
    await expect(page.getByTestId("doc-status-aadhaar")).toHaveText("✓");
    await expect(aadhaarRow.getByText(/Uploaded/i)).toBeVisible();
    await expect(page.getByTestId("upload-count-badge")).toHaveText(/1 of 2 Uploaded/);
  });

  test("5. Run process triggers orchestrator and renders results, confidence audit and route history", async ({ page }) => {
    // Seed session
    await page.evaluate(() => {
      sessionStorage.setItem("form_session_id", "e2e-session-123");
    });
    await page.reload();

    // Mock auth token
    await page.route("**/api/v1/auth/token", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ access_token: "mock-jwt-token", token_type: "bearer" }),
      });
    });

    // Mock jobs/submit so E2E exercises /process/run fallback cleanly
    await page.route("**/api/v1/jobs/submit", async (route) => {
      await route.fulfill({ status: 404, body: JSON.stringify({ detail: "fallback" }) });
    });

    // Mock process run
    await page.route("**/api/v1/process/run", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          session_id: "e2e-session-123",
          target_form: "PAN_APPLICATION",
          schema_source: "registry",
          route_history: ["form_type_agent", "schema_inference_agent", "map_agent", "verify_agent"],
          human_review_flags: [],
          output_pdf_url: "/api/v1/process/download/e2e-session-123",
          manifest_url: "/api/v1/process/manifest/e2e-session-123",
          manifest: [
            {
              field_name: "applicant_name",
              value: "Aarav Sharma",
              source_doc: "aadhaar.pdf",
              confidence: 0.96,
            },
            {
              field_name: "father_name",
              value: "Vikram Sharma",
              confidence: 0.82,
            },
            {
              field_name: "income_source",
              value: "Business",
              confidence: 0.58,
            },
          ],
        }),
      });
    });

    // Click run button
    const runBtn = page.getByRole("button", { name: /Run Agentic Form Filler/i });
    await runBtn.click();

    // Verify success banner and download buttons
    await expect(page.getByRole("heading", { name: "Application Form Filled Successfully" })).toBeVisible();
    await expect(page.getByRole("button", { name: "Download Filled PDF" })).toBeVisible();
    await expect(page.getByRole("button", { name: "View Manifest JSON" })).toBeVisible();

    // Verify route history
    await expect(page.getByText("4 nodes executed")).toBeVisible();
    await expect(page.getByRole("list").getByText("form_type_agent")).toBeVisible();
    await expect(page.getByText("verify_agent", { exact: true })).toBeVisible();

    // Verify Confidence Summary component
    await expect(page.getByRole("heading", { name: "Field Confidence & Extraction Accuracy" })).toBeVisible();
    await expect(page.getByTestId("badge-applicant_name")).toHaveText("High (96%)");
    await expect(page.getByTestId("badge-father_name")).toHaveText("Medium (82%)");
    await expect(page.getByTestId("badge-income_source")).toHaveText("Low (58%)");
  });

  test("6. Human review flow displays guidance and allows user to correct field and resume", async ({ page }) => {
    // Seed session
    await page.evaluate(() => {
      sessionStorage.setItem("form_session_id", "e2e-session-123");
    });
    await page.reload();

    // Mock jobs/submit so E2E exercises /process/run fallback cleanly
    await page.route("**/api/v1/jobs/submit", async (route) => {
      await route.fulfill({ status: 404, body: JSON.stringify({ detail: "fallback" }) });
    });

    // Mock process run returning human review flags
    await page.route("**/api/v1/process/run", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          session_id: "e2e-session-123",
          schema_source: "inferred",
          route_history: ["form_type_agent", "human_review_agent"],
          human_review_flags: [
            {
              severity: "blocking",
              field_name: "pan_number",
              message: "PAN validation failed against pattern [A-Z]{5}[0-9]{4}[A-Z]{1}",
              guidance: {
                summary: "The PAN provided does not match the 10-character official Income Tax format.",
                action_hint: "Enter your 10-character PAN exactly as printed on your physical PAN card.",
                term_help: "Permanent Account Number: 10-digit tax identification card issued by Income Tax Dept.",
              },
            },
          ],
        }),
      });
    });

    const runBtn = page.getByRole("button", { name: /Run Agentic Form Filler/i });
    await runBtn.click();

    // Verify ReviewScreen displays guidance
    await expect(page.getByRole("heading", { name: "Human Review & Verification Required" })).toBeVisible();
    await expect(page.getByText("The PAN provided does not match the 10-character official Income Tax format.")).toBeVisible();
    await expect(page.getByText("Enter your 10-character PAN exactly as printed on your physical PAN card.")).toBeVisible();

    // Expand term help
    const helpBtn = page.getByRole("button", { name: /Need help with this term\?/i });
    await helpBtn.click();
    await expect(page.getByText(/Permanent Account Number: 10-digit tax identification card/i)).toBeVisible();

    // Mock resume response
    await page.route("**/api/v1/review/resume", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          session_id: "e2e-session-123",
          route_history: ["human_review_agent", "render_agent", "verify_agent"],
          human_review_flags: [],
          output_pdf_url: "/api/v1/process/download/e2e-session-123",
        }),
      });
    });

    // Enter correction and resume
    const input = page.getByPlaceholder("Enter valid pan_number...");
    await input.fill("ABCDE1234F");

    const resumeBtn = page.getByRole("button", { name: "Save Corrections & Resume" });
    await resumeBtn.click();

    // Review screen disappears, output appears
    await expect(page.getByRole("heading", { name: "Application Form Filled Successfully" })).toBeVisible();
  });

  test("7. Layout preview modal opens, displays page image and inspects field metadata", async ({ page }) => {
    // Seed session
    await page.evaluate(() => {
      sessionStorage.setItem("form_session_id", "e2e-session-123");
      sessionStorage.setItem("total_pages", "2");
    });
    await page.reload();

    // Mock preview metadata
    await page.route("**/api/v1/process/preview-metadata/e2e-session-123", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          session_id: "e2e-session-123",
          total_pages: 2,
          fields: [
            {
              id: "applicant_name",
              page: 0,
              label_text: "Full Name",
              field_type: "comb",
              geometry: [50, 100, 250, 120],
              max_chars: 20,
              semantic_type: "person.full_name",
            },
          ],
        }),
      });
    });

    // Mock preview page image
    await page.route("**/api/v1/process/preview-page/e2e-session-123/0", async (route) => {
      // Return 1x1 transparent PNG
      const pngBuffer = Buffer.from(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==",
        "base64"
      );
      await route.fulfill({
        status: 200,
        contentType: "image/png",
        body: pngBuffer,
      });
    });

    // Open layout preview modal
    const openBtn = page.getByTestId("open-layout-preview-btn");
    await openBtn.click();

    await expect(page.getByTestId("layout-preview-modal")).toBeVisible();
    await expect(page.getByRole("heading", { name: "Form Layout & Geometry Inspector" })).toBeVisible();

    // Select field in sidebar
    const fieldItem = page.getByRole("button", { name: /applicant_name/i });
    await fieldItem.click();

    // Verify inspector card
    const card = page.getByTestId("field-inspector-card");
    await expect(card).toBeVisible();
    await expect(card.getByText("Full Name")).toBeVisible();
    await expect(card.getByText("20 chars")).toBeVisible();
    await expect(card.getByText("[50, 100, 250, 120]")).toBeVisible();

    // Close modal
    await page.getByRole("button", { name: "✕" }).click();
    await expect(page.getByTestId("layout-preview-modal")).not.toBeVisible();
  });
});
