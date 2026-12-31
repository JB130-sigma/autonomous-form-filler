import { render, screen, fireEvent } from "@testing-library/react";
import { describe, it, expect } from "vitest";
import { ConfidenceSummary, ManifestEntryItem, getConfidenceTier } from "./ConfidenceSummary";

describe("ConfidenceSummary component", () => {
  it("computes confidence tiers correctly", () => {
    expect(getConfidenceTier(0.95).tier).toBe("high");
    expect(getConfidenceTier(0.95).label).toBe("High");
    expect(getConfidenceTier(95).percent).toBe(95);

    expect(getConfidenceTier(0.75).tier).toBe("medium");
    expect(getConfidenceTier(0.75).label).toBe("Medium");
    expect(getConfidenceTier(75).percent).toBe(75);

    expect(getConfidenceTier(0.45).tier).toBe("low");
    expect(getConfidenceTier(0.45).label).toBe("Low");
    expect(getConfidenceTier(45).percent).toBe(45);
  });

  it("renders summary statistics and color-coded field badges", () => {
    const entries: ManifestEntryItem[] = [
      {
        field_name: "applicant_name",
        value: "Rajesh Sharma",
        source_doc: "aadhaar.pdf",
        confidence: 0.98,
      },
      {
        field_name: "date_of_birth",
        value: "15/08/1985",
        source_doc: "pan.pdf",
        confidence: 0.82,
      },
      {
        field_name: "father_name",
        value: "K. Sharma",
        confidence: 0.55,
      },
    ];

    render(<ConfidenceSummary entries={entries} />);

    // Verify stat counts
    expect(screen.getByTestId("stat-high-count")).toHaveTextContent("1 fields");
    expect(screen.getByTestId("stat-medium-count")).toHaveTextContent("1 fields");
    expect(screen.getByTestId("stat-low-count")).toHaveTextContent("1 fields");

    // Verify badges
    expect(screen.getByTestId("badge-applicant_name")).toHaveTextContent("High (98%)");
    expect(screen.getByTestId("badge-date_of_birth")).toHaveTextContent("Medium (82%)");
    expect(screen.getByTestId("badge-father_name")).toHaveTextContent("Low (55%)");

    // Click filter to show only low confidence
    fireEvent.click(screen.getByRole("button", { name: /Low \/ Review/i }));
    expect(screen.queryByTestId("manifest-row-applicant_name")).toBeNull();
    expect(screen.getByTestId("manifest-row-father_name")).toBeInTheDocument();
  });
});
