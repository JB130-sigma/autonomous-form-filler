import { render, screen, fireEvent } from "@testing-library/react";
import { describe, it, expect, vi } from "vitest";
import { ReviewScreen, ReviewFlagItem } from "./ReviewScreen";

describe("ReviewScreen guidance integration", () => {
  it("renders plain-English guidance summary, action hint, and expandable term help", () => {
    const flags: ReviewFlagItem[] = [
      {
        severity: "blocking",
        field_name: "applicant_pan",
        message: "PAN validation failed against pattern [A-Z]{5}[0-9]{4}[A-Z]{1}",
        guidance: {
          summary: "The PAN provided does not match the 10-character official Income Tax format.",
          action_hint: "Enter your 10-character PAN exactly as printed on your physical PAN card.",
          term_help: "Permanent Account Number: 10-digit tax identification card issued by Income Tax Dept.",
        },
      },
    ];

    const mockResolve = vi.fn();

    render(
      <ReviewScreen
        flags={flags}
        schemaSource="registry"
        onResolve={mockResolve}
      />
    );

    // Verify summary is displayed
    expect(
      screen.getByText("The PAN provided does not match the 10-character official Income Tax format.")
    ).toBeInTheDocument();

    // Verify action hint is displayed
    expect(
      screen.getByText("Enter your 10-character PAN exactly as printed on your physical PAN card.")
    ).toBeInTheDocument();

    // Verify "Need help with this term?" button exists
    const helpBtn = screen.getByRole("button", { name: /Need help with this term\?/i });
    expect(helpBtn).toBeInTheDocument();

    // Click to expand term help
    fireEvent.click(helpBtn);
    expect(
      screen.getByText(/Permanent Account Number: 10-digit tax identification card/i)
    ).toBeInTheDocument();

    // Enter correction and resume
    const input = screen.getByPlaceholderText("Enter valid applicant_pan...");
    fireEvent.change(input, { target: { value: "ABCDE1234F" } });

    const resumeBtn = screen.getByRole("button", { name: /Save Corrections & Resume/i });
    fireEvent.click(resumeBtn);

    expect(mockResolve).toHaveBeenCalledWith({ applicant_pan: "ABCDE1234F" });
  });

  it("falls back to built-in jargon glossary when term_help is not in guidance", () => {
    const flags: ReviewFlagItem[] = [
      {
        severity: "non_blocking",
        field_name: "ifsc_code",
        message: "IFSC code requires confirmation",
      },
    ];

    render(
      <ReviewScreen
        flags={flags}
        schemaSource="inferred"
        onResolve={vi.fn()}
      />
    );

    const helpBtn = screen.getByRole("button", { name: /Need help with this term\?/i });
    fireEvent.click(helpBtn);

    expect(screen.getByText(/Indian Financial System Code: 11-character code/i)).toBeInTheDocument();
  });

  it("supports Mark N/A button for uncertain fields", () => {
    const flags: ReviewFlagItem[] = [
      {
        severity: "blocking",
        field_name: "spouse_name",
        message: "Spouse name missing",
      },
    ];
    const mockResolve = vi.fn();
    render(<ReviewScreen flags={flags} schemaSource="registry" onResolve={mockResolve} />);
    fireEvent.click(screen.getByRole("button", { name: /Mark N\/A/i }));
    fireEvent.click(screen.getByRole("button", { name: /Save Corrections & Resume/i }));
    expect(mockResolve).toHaveBeenCalledWith({ spouse_name: "N/A" });
  });
});
