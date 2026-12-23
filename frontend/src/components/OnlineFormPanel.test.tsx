import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { OnlineFormPanel } from "./OnlineFormPanel";

describe("OnlineFormPanel", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("blocks submit until explicit user approval is checked after preview", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValueOnce({
      ok: true,
      json: async () => ({
        run_id: "run-123",
        status: "preview_ready",
        page_title: "Test Portal",
        filled_actions: [{ selector: "#name", label: "Name", action: "fill", value: "Rohan" }],
        skipped_actions: [{ selector: "#consent", reason: "Legal declaration requires explicit user approval" }],
        screenshot_url: null,
      }),
    } as Response);

    render(
      <OnlineFormPanel
        sessionId="sess-1"
        apiBase="http://localhost:8000/api/v1"
        buildAuthHeaders={async () => ({ Authorization: "Bearer tok" })}
        extractedFields={{ applicant_name: "Rohan" }}
      />
    );

    fireEvent.change(screen.getByLabelText("Target online form URL"), {
      target: { value: "http://127.0.0.1:9999/form" },
    });
    fireEvent.click(screen.getByText("Preview Fill"));

    await waitFor(() => {
      expect(screen.getByText(/Preview ready/i)).toBeInTheDocument();
    });

    const submitBtn = screen.getByText("Submit Online Form (Approved)") as HTMLButtonElement;
    expect(submitBtn.disabled).toBe(true);

    // Check explicit approval checkbox -> submit becomes enabled
    fireEvent.click(screen.getByText(/I reviewed the preview screenshot/i));
    expect(submitBtn.disabled).toBe(false);
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });
});
