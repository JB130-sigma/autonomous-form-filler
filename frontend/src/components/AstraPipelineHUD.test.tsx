import { render, screen } from "@testing-library/react";
import { describe, it, expect } from "vitest";
import { AstraPipelineHUD } from "./AstraPipelineHUD";

describe("AstraPipelineHUD", () => {
  it("highlights the currently working agent with flashing beacon and ON badge", () => {
    render(
      <AstraPipelineHUD
        routeHistory={["form_type_agent", "schema_inference_agent"]}
        isProcessing={true}
        currentPhase="Running OCR on page 1..."
        executionMode="offline"
        extractedCount={4}
        reviewCount={0}
      />
    );

    const ocrNode = screen.getByTestId("agent-node-ocr_agent");
    expect(ocrNode.getAttribute("data-working")).toBe("true");
    expect(ocrNode.className).toContain("astra-agent-working");
    expect(screen.getByText("ON")).toBeTruthy();

    const formTypeNode = screen.getByTestId("agent-node-form_type_agent");
    expect(formTypeNode.getAttribute("data-working")).toBe("false");
  });
});
