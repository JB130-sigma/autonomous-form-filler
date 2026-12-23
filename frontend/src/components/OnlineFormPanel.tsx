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
  const [filledActions, setFilledActions] = useState<FillAction[]>([]);
  const [skippedActions, setSkippedActions] = useState<SkippedAction[]>([]);
  const [screenshotApiPath, setScreenshotApiPath] = useState<string | null>(null);
  const [screenshotBlobUrl, setScreenshotBlobUrl] = useState<string | null>(null);
  const [explicitApproved, setExplicitApproved] = useState<boolean>(false);
  const [legalApproved, setLegalApproved] = useState<boolean>(false);
  const [submitted, setSubmitted] = useState<boolean>(false);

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
        }),
      });
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.detail || "Inspection failed");
      setDiscovered(data.discovered_fields || []);
      setStatusMsg(`Inspected "${data.page_title || targetUrl}" (${(data.discovered_fields || []).length} controls found).`);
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
    <div className="astra-panel astra-enter rounded-xl border border-indigo-400/40 p-3 space-y-2 shrink-0">
      <div className="flex items-center justify-between">
        <h3 className="text-xs font-bold text-indigo-200 font-mono">
          Online Website Form Automation (Playwright)
        </h3>
        <span className="text-[10px] px-1.5 py-0.5 rounded bg-indigo-500/20 text-indigo-200 font-mono font-semibold border border-indigo-400/40">
          Approval Required
        </span>
      </div>

      <div className="flex gap-1.5">
        <input
          type="url"
          value={targetUrl}
          onChange={(e) => setTargetUrl(e.target.value)}
          placeholder="https://authorized-portal.example/form"
          aria-label="Target online form URL"
          className="flex-1 text-xs px-2.5 py-1.5 bg-slate-950 text-slate-100 border border-slate-600 rounded-md focus:outline-none focus:border-cyan-400"
        />
        <button
          type="button"
          onClick={handleInspect}
          disabled={!sessionId || !targetUrl.trim() || loading}
          className="px-2.5 py-1.5 text-[11px] font-semibold rounded-md border border-slate-600 bg-slate-800 text-slate-100 hover:bg-slate-700 disabled:opacity-50"
        >
          Inspect
        </button>
        <button
          type="button"
          onClick={handlePreviewFill}
          disabled={!sessionId || !targetUrl.trim() || loading}
          className="astra-btn-cyber px-3 py-1.5 text-[11px] font-bold rounded-md text-slate-950 disabled:opacity-50"
        >
          Preview Fill
        </button>
      </div>

      {errMsg && <p className="text-[11px] text-rose-200 bg-rose-950/60 border border-rose-400/40 rounded px-2 py-1">{errMsg}</p>}
      {statusMsg && <p className="text-[11px] text-cyan-200 bg-cyan-950/50 border border-cyan-400/35 rounded px-2 py-1 font-mono">{statusMsg}</p>}

      {discovered.length > 0 && (
        <div className="text-[10px] text-slate-200 max-h-20 overflow-y-auto bg-slate-950/75 p-1.5 rounded border border-slate-700/70 font-mono">
          Discovered fields: {discovered.map((d) => d.label || d.name || d.selector).join(", ")}
        </div>
      )}

      {filledActions.length > 0 && (
        <div className="space-y-1 text-[10px]">
          <div className="font-semibold text-slate-200 font-mono">Planned / Populated Fields:</div>
          <div className="grid grid-cols-2 gap-1 max-h-24 overflow-y-auto">
            {filledActions.map((a, idx) => (
              <div key={idx} className="bg-emerald-950/55 border border-emerald-400/35 rounded px-1.5 py-0.5 truncate text-emerald-100 font-mono">
                <span className="font-semibold text-emerald-300">{a.label || a.selector}:</span> {String(a.value ?? "")}
              </div>
            ))}
          </div>
          {skippedActions.length > 0 && (
            <div className="text-amber-200 bg-amber-950/40 border border-amber-400/30 rounded px-1.5 py-0.5">
              Guarded/Skipped: {skippedActions.map((s) => s.reason).join("; ")}
            </div>
          )}
        </div>
      )}

      {screenshotBlobUrl && (
        <img
          src={screenshotBlobUrl}
          alt="Playwright preview capture"
          className="w-full max-h-40 object-contain rounded border border-cyan-500/30 bg-slate-950"
        />
      )}

      {runId && !submitted && (
        <div className="pt-1 border-t border-slate-700/70 space-y-1.5">
          <label className="flex items-center gap-1.5 text-[11px] text-slate-200 cursor-pointer">
            <input
              type="checkbox"
              checked={legalApproved}
              onChange={(e) => setLegalApproved(e.target.checked)}
            />
            I accept any legal declarations / terms shown on the page
          </label>
          <label className="flex items-center gap-1.5 text-[11px] font-semibold text-slate-100 cursor-pointer">
            <input
              type="checkbox"
              checked={explicitApproved}
              onChange={(e) => setExplicitApproved(e.target.checked)}
            />
            I reviewed the preview screenshot and explicitly approve final submission
          </label>
          <button
            type="button"
            onClick={handleSubmitApproved}
            disabled={!explicitApproved || loading}
            className="w-full py-1.5 px-3 bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-bold text-xs rounded-md disabled:opacity-40 transition-colors"
          >
            Submit Online Form (Approved)
          </button>
        </div>
      )}
    </div>
  );
};
