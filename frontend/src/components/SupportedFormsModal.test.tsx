import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import { SupportedFormsModal } from "./SupportedFormsModal";

describe("SupportedFormsModal", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("fetches, filters, and renders supported forms with clickable URLs", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue({
      ok: true,
      json: async () => ({
        total: 2,
        forms: [
          {
            form_type: "AADHAAR_ENROLMENT_UPDATE",
            display_name: "Aadhaar Enrolment / Correction / Update Form (UIDAI)",
            domain: "Government",
            tier: 1,
            required_doc_count: 5,
            key_field_count: 24,
            official_url: "https://cdn.s3waas.gov.in/example/aadhaar.pdf",
            url_type: "pdf",
            download_note: "Direct PDF",
          },
          {
            form_type: "ITR_FORM_1",
            display_name: "ITR-1 (SAHAJ): Income Tax Return",
            domain: "Income Tax",
            tier: 1,
            required_doc_count: 5,
            key_field_count: 33,
            official_url: "https://www.incometax.gov.in/iec/foportal/downloads/income-tax-forms",
            url_type: "download_page",
            download_note: "Official Download Page",
          },
        ],
      }),
    } as Response);

    const onClose = vi.fn();
    render(
      <SupportedFormsModal
        isOpen={true}
        onClose={onClose}
        apiBase="http://localhost:8000/api/v1"
      />
    );

    await waitFor(() => {
      expect(screen.getByText("Supported Offline Forms (2)")).toBeTruthy();
    });

    expect(screen.getByText("Direct PDF")).toBeTruthy();
    expect(screen.getByText("Official Download Page")).toBeTruthy();
    expect(screen.getByRole("link", { name: /Open Form PDF/i }).getAttribute("href")).toBe(
      "https://cdn.s3waas.gov.in/example/aadhaar.pdf"
    );

    fireEvent.change(screen.getByLabelText("Search supported forms"), {
      target: { value: "ITR" },
    });

    expect(screen.queryByText("Direct PDF")).toBeNull();
    expect(screen.getByRole("link", { name: /Open Download Page/i }).getAttribute("href")).toBe(
      "https://www.incometax.gov.in/iec/foportal/downloads/income-tax-forms"
    );

    fireEvent.click(screen.getByRole("button", { name: "Close" }));
    expect(onClose).toHaveBeenCalledTimes(1);
  });
});
