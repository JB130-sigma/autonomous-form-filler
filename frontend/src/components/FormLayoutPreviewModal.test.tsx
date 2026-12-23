import { render, screen, fireEvent, waitFor, within } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { FormLayoutPreviewModal } from "./FormLayoutPreviewModal";

describe("FormLayoutPreviewModal component", () => {
  const originalFetch = globalThis.fetch;

  beforeEach(() => {
    // mock globalThis.fetch
    globalThis.fetch = vi.fn((url: RequestInfo | URL) => {
      const urlStr = url.toString();
      if (urlStr.includes("preview-metadata")) {
        return Promise.resolve({
          ok: true,
          json: () =>
            Promise.resolve({
              session_id: "sess_1",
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
        } as Response);
      }
      if (urlStr.includes("preview-page")) {
        return Promise.resolve({
          ok: true,
          blob: () => Promise.resolve(new Blob(["fake png"], { type: "image/png" })),
        } as Response);
      }
      return Promise.reject(new Error("Unknown URL"));
    });

    // Mock URL.createObjectURL
    globalThis.URL.createObjectURL = vi.fn(() => "blob:http://localhost/fake-blob");
    globalThis.URL.revokeObjectURL = vi.fn();
  });

  afterEach(() => {
    globalThis.fetch = originalFetch;
  });

  it("renders layout inspector and displays field details when clicked", async () => {
    const handleClose = vi.fn();

    render(
      <FormLayoutPreviewModal
        sessionId="sess_1"
        isOpen={true}
        onClose={handleClose}
        totalPages={2}
      />
    );

    expect(screen.getByTestId("layout-preview-modal")).toBeInTheDocument();
    expect(screen.getByText("Form Layout & Geometry Inspector")).toBeInTheDocument();

    // Wait for metadata and field list to appear
    await waitFor(() => {
      expect(screen.getByText("applicant_name")).toBeInTheDocument();
    });

    // Click on applicant_name field to inspect
    fireEvent.click(screen.getByText("applicant_name"));

    // Check that inspector card is shown
    const inspectorCard = screen.getByTestId("field-inspector-card");
    expect(inspectorCard).toBeInTheDocument();
    expect(within(inspectorCard).getByText(/Full Name/)).toBeInTheDocument();
    expect(within(inspectorCard).getByText(/20 chars/)).toBeInTheDocument();

    // Check zoom controls
    const zoomInBtn = screen.getByRole("button", { name: "+" });
    fireEvent.click(zoomInBtn);
    expect(screen.getByText("125%")).toBeInTheDocument();

    // Check close button
    const closeBtn = screen.getByRole("button", { name: "✕" });
    fireEvent.click(closeBtn);
    expect(handleClose).toHaveBeenCalled();
  });
});
