import { render, screen, fireEvent } from "@testing-library/react";
import { describe, it, expect, vi } from "vitest";
import { ChecklistWithReasons, RequiredDocItem } from "./ChecklistWithReasons";

describe("ChecklistWithReasons component", () => {
  it("renders documents with upload status badges and progress bar", () => {
    const docs: RequiredDocItem[] = [
      {
        doc_type: "aadhaar",
        display_name: "Aadhaar Card",
        reason: "Required for identity proof",
        uploaded: true,
        filename: "my_aadhaar.pdf",
      },
      {
        doc_type: "pan",
        display_name: "PAN Card",
        reason: "Required for tax KYC",
        uploaded: false,
      },
    ];

    const mockUpload = vi.fn();

    render(<ChecklistWithReasons docs={docs} onUploadDoc={mockUpload} />);

    // Check progress count badge
    expect(screen.getByTestId("upload-count-badge")).toHaveTextContent("1 of 2 Uploaded");

    // Check progress bar percentage
    expect(screen.getByText("50%")).toBeInTheDocument();
    const progressBar = screen.getByTestId("upload-progress-bar");
    expect(progressBar).toHaveStyle({ width: "50%" });

    // Check uploaded status on Aadhaar
    expect(screen.getByTestId("doc-status-aadhaar")).toHaveTextContent("✓");
    expect(screen.getByText(/my_aadhaar\.pdf/)).toBeInTheDocument();

    // Check unuploaded status on PAN
    expect(screen.getByTestId("doc-status-pan")).toHaveTextContent("○");

    // Test file upload input trigger
    const panRow = screen.getByTestId("doc-row-pan");
    const fileInput = panRow.querySelector('input[type="file"]') as HTMLInputElement;
    expect(fileInput).toBeInTheDocument();

    const file = new File(["dummy content"], "pan_card.jpg", { type: "image/jpeg" });
    fireEvent.change(fileInput, { target: { files: [file] } });

    expect(mockUpload).toHaveBeenCalledWith("pan", file);
  });
});
