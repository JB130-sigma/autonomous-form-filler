import React, { useState, useEffect } from "react";

interface DiscoveredField {
  tag: string;
  type: string;
  name: string;
  label: string;
  selector: string;
  is_legal_declaration?: boolean;
}

interface FillAction {
  selector: string;
  label: string;
  action: string;
  value?: unknown;
}

interface SkippedAction {
  selector: string;
  reason: string;
}

interface OnlineFormPanelProps {
  sessionId: string | null;
  apiBase: string;
  buildAuthHeaders: () => Promise<Record<string, string>>;
  extractedFields: Record<string, unknown>;
}

export const OnlineFormPanel: React.FC<OnlineFormPanelProps> = ({
  sessionId,
  apiBase,
  buildAuthHeaders,
  extractedFields,
}) => {
  const [targetUrl, setTargetUrl] = useState<string>("");
  const [loading, setLoading] = useState<boolean>(false);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errMsg, setErrMsg] = useState<string | null>(null);
  const [runId, setRunId] = useState<string | null>(null);
  const [discovered, setDiscovered] = useState<DiscoveredField[]>([]);
  const [suggestedMappings, setSuggestedMappings] = useState<FillAction[]>([]);
  const [filledActions, setFilledActions] = useState<FillAction[]>([]);
  const [skippedActions, setSkippedActions] = useState<SkippedAction[]>([]);
  const [screenshotApiPath, setScreenshotApiPath] = useState<string | null>(null);
  const [screenshotBlobUrl, setScreenshotBlobUrl] = useState<string | null>(null);
  const [explicitApproved, setExplicitApproved] = useState<boolean>(false);
  const [legalApproved, setLegalApproved] = useState<boolean>(false);
  const [submitted, setSubmitted] = useState<boolean>(false);
  const [nextSelector, setNextSelector] = useState<string>("");
  const [submitSelector, setSubmitSelector] = useState<string>("");
  const [showAdvanced, setShowAdvanced] = useState<boolean>(false);

  // Clear stale run state when active application/session changes
  useEffect(() => {
    setRunId(null);
    setDiscovered([]);
    setSuggestedMappings([]);
    setFilledActions([]);
    setSkippedActions([]);
    setScreenshotApiPath(null);
    setScreenshotBlobUrl(null);
    setExplicitApproved(false);
    setLegalApproved(false);
    setSubmitted(false);
    setStatusMsg(null);
    setErrMsg(null);
  }, [sessionId]);

  useEffect(() => {
    let activeUrl: string | null = null;
    if (!screenshotApiPath) {
      setScreenshotBlobUrl(null);
      return;
    }
    (async () => {
      try {
        const headers = await buildAuthHeaders();
        const origin = apiBase.replace(/\/api\/v1$/, "");
        const resp = await fetch(`${origin}${screenshotApiPath}`, { headers });
        if (resp.ok) {
          const blob = await resp.blob();
          activeUrl = URL.createObjectURL(blob);
          setScreenshotBlobUrl(activeUrl);
        }
      } catch {
        // non-fatal preview fetch
      }
    })();
    return () => {
      if (activeUrl) URL.revokeObjectURL(activeUrl);
    };
  }, [screenshotApiPath, apiBase, buildAuthHeaders]);

  const handleInspect = async () => {
    if (!sessionId || !targetUrl.trim()) return;
    setLoading(true);
    setErrMsg(null);
    setStatusMsg(null);
    setSubmitted(false);
    try {
      const headers = await buildAuthHeaders();
      const resp = await fetch(`${apiBase}/online-form/inspect`, {
        method: "POST",
        headers: { "Content-Type": "application/json", ...headers },
        body: JSON.stringify({
          session_id: sessionId,
          target_url: targetUrl.trim(),
          field_overrides: extractedFields,
          multi_step_next_selector: nextSelector.trim() || undefined,
        }),
      });
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.detail || "Inspection failed");
      setDiscovered(data.discovered_fields || []);
      setSuggestedMappings(data.suggested_mappings || []);
      setStatusMsg(
        `Inspected "${data.page_title || targetUrl}" (${(data.discovered_fields || []).length} controls, ${(data.suggested_mappings || []).length} auto-mapped).`
      );
    } catch (e: unknown) {
      setErrMsg(e instanceof Error ? e.message : "Failed to inspect target website.");
    } finally {
      setLoading(false);
    }
  };

  const handlePreviewFill = async () => {
    if (!sessionId || !targetUrl.trim()) return;
    setLoading(true);
    setErrMsg(null);
    setStatusMsg(null);
    setExplicitApproved(false);
    setSubmitted(false);
    try {
      const headers = await buildAuthHeaders();
      const resp = await fetch(`${apiBase}/online-form/preview-fill`, {
        method: "POST",
        headers: { "Content-Type": "application/json", ...headers },
        body: JSON.stringify({
          session_id: sessionId,
          target_url: targetUrl.trim(),
          field_overrides: extractedFields,
          multi_step_next_selector: nextSelector.trim() || undefined,
        }),
      });
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.detail || "Preview failed");
      if (data.status === "blocked_captcha_or_mfa") {
        setErrMsg(data.error || "Paused: CAPTCHA/MFA detected on target page. Manual completion required.");
        return;
      }
      setRunId(data.run_id || null);
      setFilledActions(data.filled_actions || []);
      setSkippedActions(data.skipped_actions || []);
      setScreenshotApiPath(data.screenshot_url || null);
      setStatusMsg(`Preview ready: ${(data.filled_actions || []).length} field(s) populated (not submitted).`);
    } catch (e: unknown) {
      setErrMsg(e instanceof Error ? e.message : "Online form preview failed.");
    } finally {
      setLoading(false);
    }
  };

  const handleSubmitApproved = async () => {
    if (!runId || !explicitApproved) return;
    setLoading(true);
    setErrMsg(null);
    try {
      const headers = await buildAuthHeaders();
      const resp = await fetch(`${apiBase}/online-form/submit`, {
        method: "POST",
        headers: { "Content-Type": "application/json", ...headers },
        body: JSON.stringify({
          run_id: runId,
          explicit_user_approval: explicitApproved,
          legal_declaration_approved: legalApproved,
          multi_step_next_selector: nextSelector.trim() || undefined,
          submit_selector: submitSelector.trim() || undefined,
        }),
      });
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.detail || "Submit blocked");
      if (data.screenshot_url) setScreenshotApiPath(data.screenshot_url);
      setSubmitted(Boolean(data.submitted));
      setStatusMsg(data.submitted ? `Form submitted (${data.page_title || "Confirmed"}).` : (data.error || "Submission incomplete."));
    } catch (e: unknown) {
      setErrMsg(e instanceof Error ? e.message : "Approved submit failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm space-y-3 shrink-0">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold text-slate-900">
            Online Website Form Automation (Playwright)
          </h3>
          <p className="text-xs text-slate-500">
            Preview mappings and screenshot before granting explicit submission approval.
          </p>
        </div>
        <span className="text-[11px] px-2.5 py-0.5 rounded-full bg-amber-50 text-amber-800 font-medium border border-amber-200">
          Approval Required
        </span>
      </div>

      <div className="flex flex-col sm:flex-row gap-2">
        <input
          type="url"
          value={targetUrl}
          onChange={(e) => setTargetUrl(e.target.value)}
          placeholder="https://authorized-portal.example/form"
          aria-label="Target online form URL"
          className="flex-1 text-xs px-3 py-2 bg-white text-slate-900 border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500/30 focus:border-blue-500"
        />
        <div className="flex gap-2">
          <button
            type="button"
            onClick={handleInspect}
            disabled={!sessionId || !targetUrl.trim() || loading}
            className="px-3 py-2 text-xs font-medium rounded-lg border border-slate-300 bg-white text-slate-700 hover:bg-slate-50 disabled:opacity-50"
          >
            Inspect
          </button>
          <button
            type="button"
            onClick={handlePreviewFill}
            disabled={!sessionId || !targetUrl.trim() || loading}
            className="px-3.5 py-2 text-xs font-semibold rounded-lg bg-blue-600 hover:bg-blue-700 text-white disabled:opacity-50"
          >
            Preview Fill
          </button>
        </div>
      </div>

      <div>
        <button
          type="button"
          onClick={() => setShowAdvanced((v) => !v)}
          className="text-[11px] font-medium text-slate-500 hover:text-slate-800 underline"
        >
          {showAdvanced ? "Hide multi-step & submit selectors" : "Advanced: multi-step & submit selectors"}
        </button>
        {showAdvanced && (
          <div className="mt-2 grid grid-cols-1 sm:grid-cols-2 gap-2">
            <input
              type="text"
              value={nextSelector}
              onChange={(e) => setNextSelector(e.target.value)}
              placeholder="Next step button selector (e.g., #next-btn)"
              aria-label="Multi-step next selector"
              className="text-[11px] px-2.5 py-1.5 bg-slate-50 border border-slate-200 rounded-lg text-slate-800 focus:outline-none focus:border-blue-500"
            />
            <input
              type="text"
              value={submitSelector}
              onChange={(e) => setSubmitSelector(e.target.value)}
              placeholder="Submit button selector (optional)"
              aria-label="Submit button selector"
              className="text-[11px] px-2.5 py-1.5 bg-slate-50 border border-slate-200 rounded-lg text-slate-800 focus:outline-none focus:border-blue-500"
            />
          </div>
        )}
      </div>

      {errMsg && <p className="text-xs text-red-700 bg-red-50 border border-red-200 rounded-lg px-3 py-2">{errMsg}</p>}
      {statusMsg && <p className="text-xs text-blue-800 bg-blue-50 border border-blue-200 rounded-lg px-3 py-2">{statusMsg}</p>}

      {discovered.length > 0 && (
        <div className="text-xs text-slate-700 max-h-24 overflow-y-auto bg-slate-50 p-2.5 rounded-lg border border-slate-200">
          <span className="font-semibold">Discovered fields:</span>{" "}
          {discovered.map((d) => d.label || d.name || d.selector).join(", ")}
        </div>
      )}

      {suggestedMappings.length > 0 && filledActions.length === 0 && (
        <div className="text-xs space-y-1 bg-blue-50/50 border border-blue-100 rounded-lg p-2.5">
          <div className="font-semibold text-blue-900">
            Suggested Mappings ({suggestedMappings.length}) — click Preview Fill to populate:
          </div>
          <div className="flex flex-wrap gap-1.5">
            {suggestedMappings.map((m, i) => (
              <span key={i} className="px-2 py-0.5 rounded bg-white border border-blue-200 text-slate-700">
                <span className="font-medium">{m.label || m.selector}:</span> {String(m.value ?? "")}
              </span>
            ))}
          </div>
        </div>
      )}

      {filledActions.length > 0 && (
        <div className="space-y-1.5 text-xs">
          <div className="font-semibold text-slate-800">Planned / Populated Fields:</div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-1.5 max-h-32 overflow-y-auto">
            {filledActions.map((a, idx) => (
              <div key={idx} className="bg-emerald-50 border border-emerald-200 rounded-md px-2 py-1 truncate text-emerald-900">
                <span className="font-semibold">{a.label || a.selector}:</span> {String(a.value ?? "")}
              </div>
            ))}
          </div>
          {skippedActions.length > 0 && (
            <div className="text-amber-800 bg-amber-50 border border-amber-200 rounded-md px-2.5 py-1.5">
              Guarded/Skipped: {skippedActions.map((s) => s.reason).join("; ")}
            </div>
          )}
        </div>
      )}

      {screenshotBlobUrl && (
        <img
          src={screenshotBlobUrl}
          alt="Playwright preview capture"
          className="w-full max-h-48 object-contain rounded-lg border border-slate-200 bg-slate-50"
        />
      )}

      {runId && !submitted && (
        <div className="pt-2 border-t border-slate-100 space-y-2">
          <label className="flex items-start gap-2 text-xs text-slate-700 cursor-pointer">
            <input
              type="checkbox"
              className="mt-0.5"
              checked={legalApproved}
              onChange={(e) => setLegalApproved(e.target.checked)}
            />
            <span>I accept any legal declarations / terms shown on the page</span>
          </label>
          <label className="flex items-start gap-2 text-xs font-semibold text-slate-900 cursor-pointer">
            <input
              type="checkbox"
              className="mt-0.5"
              checked={explicitApproved}
              onChange={(e) => setExplicitApproved(e.target.checked)}
            />
            <span>I reviewed the preview screenshot and explicitly approve final submission</span>
          </label>
          <button
            type="button"
            onClick={handleSubmitApproved}
            disabled={!explicitApproved || loading}
            className="w-full py-2 px-3 bg-emerald-600 hover:bg-emerald-700 text-white font-semibold text-xs rounded-lg disabled:opacity-40 transition-colors"
          >
            Submit Online Form (Approved)
          </button>
        </div>
      )}
    </div>
  );
};
