import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { FullAssistanceMode } from "./FullAssistanceMode";

describe("FullAssistanceMode", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("loads form questions, accepts answer, and calls fill endpoint without supporting docs", async () => {
    const onFilled = vi.fn();
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          total_questions: 2,
          questions: [
            { index: 0, field_name: "applicant_name", label: "Applicant Name", question: "What is your full legal name?" },
            { index: 1, field_name: "mobile", label: "Mobile", question: "What is your 10-digit mobile number?" },
          ],
        }),
      } as Response)
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          filled_count: 1,
          output_pdf_url: "/api/v1/process/download/s1",
          manifest_url: "/api/v1/process/manifest/s1",
          manifest: [],
          extracted_fields: { applicant_name: "Rohan Verma" },
          route_history: ["voice_assistance_agent", "map_agent"],
        }),
      } as Response);

    render(
      <FullAssistanceMode
        sessionId="s1"
        apiBase="http://localhost:8000/api/v1"
        buildAuthHeaders={async () => ({ Authorization: "Bearer tok" })}
        onFilled={onFilled}
      />
    );

    await waitFor(() => {
      expect(screen.getByText("What is your full legal name?")).toBeInTheDocument();
    });

    fireEvent.change(screen.getByLabelText("Answer for applicant_name"), {
      target: { value: "Rohan Verma" },
    });
    fireEvent.click(screen.getByText("Generate Filled PDF"));

    await waitFor(() => {
      expect(onFilled).toHaveBeenCalledTimes(1);
    });
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });
});
