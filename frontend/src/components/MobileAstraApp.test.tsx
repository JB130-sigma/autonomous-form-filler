import { render, screen, fireEvent } from "@testing-library/react";
import { describe, it, expect, vi } from "vitest";
import { MobileAstraApp } from "./MobileAstraApp";

describe("MobileAstraApp (9:16 View)", () => {
  it("renders inside dedicated 9:16 frame and switches between bottom tabs", () => {
    const onSwitchToDesktop = vi.fn();

    render(
      <MobileAstraApp
        apiBase="http://localhost:8000/api/v1"
        language="en"
        sessionId="sess-123"
        targetFormName="PAN Card Form"
        totalPages={2}
        schemaSource="registry"
        requiredDocs={[
          {
            doc_type: "aadhaar",
            display_name: "Aadhaar Card",
            reason: "Identity proof",
            optional: false,
            uploaded: false,
          },
        ]}
        routeHistory={["form_type_agent"]}
        reviewFlags={[]}
        extractedFields={{ full_name: "Aarav Sharma" }}
        outputPdfUrl={null}
        manifestUrl={null}
        isProcessing={true}
        currentPhase="Running OCR on page 1..."
        executionMode="offline"
        errorMsg={null}
        authUser="demo_user"
        vaultDocs={[]}
        vaultProfile={{}}
        vaultForms={[]}
        buildAuthHeaders={async () => ({})}
        onSwitchToDesktop={onSwitchToDesktop}
        onDismissError={() => {}}
        onFormUpload={() => {}}
        onDocUpload={() => {}}
        onChangeMode={() => {}}
        onRunProcess={() => {}}
        onResolveReview={() => {}}
        onDownloadFile={() => {}}
        onAttachVaultDoc={() => {}}
        onDeleteVaultDoc={() => {}}
        onDeleteProfileField={() => {}}
        onOpenSession={() => {}}
        onAuthSuccess={() => {}}
        onLogout={() => {}}
        onAssistFilled={() => {}}
      />
    );

    expect(screen.getByTestId("mobile-9-16-frame")).toBeTruthy();

    fireEvent.click(screen.getByTestId("mobile-tab-agents"));
    const ocrNode = screen.getByTestId("mobile-agent-node-ocr_agent");
    expect(ocrNode.className).toContain("astra-agent-working");

    fireEvent.click(screen.getByTestId("switch-to-desktop-btn"));
    expect(onSwitchToDesktop).toHaveBeenCalledTimes(1);
  });
});
