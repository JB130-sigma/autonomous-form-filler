import React, { useState } from "react";
import { AstraLogo } from "./AstraLogo";
import { RequiredDocItem } from "./ChecklistWithReasons";
import { ReviewFlagItem, ReviewScreen } from "./ReviewScreen";
import { FullAssistanceMode } from "./FullAssistanceMode";
import { UserVaultPanel, VaultDocument, VaultFilledForm } from "./UserVaultPanel";
import { GoogleSignInButton } from "./GoogleSignInButton";
import { SupportedFormsModal } from "./SupportedFormsModal";
import { changeLanguage } from "../i18n";

const MOBILE_STAGES: { id: string; code: string; label: string }[] = [
  { id: "form_type_agent", code: "01", label: "form_type_agent" },
  { id: "schema_inference_agent", code: "02", label: "schema_inference_agent" },
  { id: "document_guidance_agent", code: "03", label: "document_guidance_agent" },
  { id: "ocr_agent", code: "04", label: "ocr_agent" },
  { id: "doc_classify_agent", code: "05", label: "doc_classify_agent" },
  { id: "extract_agent", code: "06", label: "extract_agent" },
  { id: "translate_agent", code: "07", label: "translate_agent" },
  { id: "validate_agent", code: "08", label: "validate_agent" },
  { id: "decision_agent", code: "09", label: "decision_agent" },
  { id: "map_agent", code: "10", label: "map_agent" },
];

function inferWorkingStage(
  isProcessing: boolean,
  currentPhase: string | null,
  routeHistory: string[]
): string | null {
  if (!isProcessing) return null;
  const p = (currentPhase || "").toLowerCase();
  if (p.includes("map")) return "map_agent";
  if (p.includes("decision") || p.includes("confidence")) return "decision_agent";
  if (p.includes("validat")) return "validate_agent";
  if (p.includes("translat")) return "translate_agent";
  if (p.includes("extract")) return "extract_agent";
  if (p.includes("classif")) return "doc_classify_agent";
  if (p.includes("ocr") || p.includes("scan") || p.includes("reading")) return "ocr_agent";
  if (p.includes("guid")) return "document_guidance_agent";
  if (p.includes("schema") || p.includes("infer")) return "schema_inference_agent";
  if (p.includes("form_type") || p.includes("form type")) return "form_type_agent";
  const done = new Set(routeHistory);
  return MOBILE_STAGES.find((s) => !done.has(s.id))?.id || "map_agent";
}

export interface MobileAstraAppProps {
  apiBase: string;
  language: string;
  sessionId: string | null;
  targetFormName: string | null;
  totalPages: number;
  schemaSource: string;
  requiredDocs: RequiredDocItem[];
  routeHistory: string[];
  reviewFlags: ReviewFlagItem[];
  extractedFields: Record<string, any>;
  outputPdfUrl: string | null;
  manifestUrl: string | null;
  isProcessing: boolean;
  currentPhase: string | null;
  executionMode: "offline" | "online" | "assist";
  errorMsg: string | null;
  authUser: string | null;
  vaultDocs: VaultDocument[];
  vaultProfile: Record<string, any>;
  vaultForms: VaultFilledForm[];
  buildAuthHeaders: () => Promise<Record<string, string>>;
  onSwitchToDesktop: () => void;
  onDismissError: () => void;
  onFormUpload: (file: File) => void;
  onDocUpload: (docType: string, file: File) => void;
  onChangeMode: (mode: "offline" | "online" | "assist") => void;
  onRunProcess: () => void;
  onResolveReview: (corrections: Record<string, string>) => void;
  onDownloadFile: (url: string, filename: string) => void;
  onAttachVaultDoc: (doc: VaultDocument) => void;
  onDeleteVaultDoc: (docId: string) => void;
  onDeleteProfileField: (fieldKey: string) => void;
  onOpenSession: (sessionId: string, formType: string) => void;
  onAuthSuccess: (accessToken: string, username: string) => void;
  onLogout: () => void;
  onAssistFilled: (res: any) => void;
}

export const MobileAstraApp: React.FC<MobileAstraAppProps> = ({
  apiBase,
  language,
  sessionId,
  targetFormName,
  totalPages,
  requiredDocs,
  routeHistory,
  reviewFlags,
  extractedFields,
  outputPdfUrl,
  manifestUrl,
  isProcessing,
  currentPhase,
  executionMode,
  errorMsg,
  authUser,
  vaultDocs,
  vaultProfile,
  vaultForms,
  buildAuthHeaders,
  onSwitchToDesktop,
  onDismissError,
  onFormUpload,
  onDocUpload,
  onChangeMode,
  onRunProcess,
  onResolveReview,
  onDownloadFile,
  onAttachVaultDoc,
  onDeleteVaultDoc,
  onDeleteProfileField,
  onOpenSession,
  onAuthSuccess,
  onLogout,
  onAssistFilled,
}) => {
  const [activeTab, setActiveTab] = useState<"home" | "agents" | "assist" | "vault">("home");
  const [isSupportedFormsOpen, setIsSupportedFormsOpen] = useState<boolean>(false);
  const [authMode, setAuthMode] = useState<"login" | "register">("login");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [authError, setAuthError] = useState<string | null>(null);

  const doneSet = new Set(routeHistory);
  const workingId = inferWorkingStage(isProcessing, currentPhase, routeHistory);
  const uploadedCount = requiredDocs.filter((d) => d.uploaded).length;

  const handleMobileAuth = async (e: React.FormEvent) => {
    e.preventDefault();
    setAuthError(null);
    if (!username.trim() || !password) {
      setAuthError("Enter username and password.");
      return;
    }
    try {
      if (authMode === "register") {
        const regResp = await fetch(`${apiBase}/auth/register`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ username: username.trim(), password }),
        });
        if (!regResp.ok) {
          const err = await regResp.json().catch(() => ({}));
          throw new Error(err.detail || "Registration failed");
        }
      }
      const resp = await fetch(`${apiBase}/auth/token`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username: username.trim(), password }),
      });
      if (!resp.ok) {
        const err = await resp.json().catch(() => ({}));
        throw new Error(err.detail || "Invalid credentials");
      }
      const data = await resp.json();
      setPassword("");
      onAuthSuccess(data.access_token, username.trim());
    } catch (err: any) {
      setAuthError(err.message || "Sign in failed");
    }
  };

  return (
    <div
      className="min-h-screen w-full astra-grid-bg flex items-center justify-center p-0 sm:p-4 overflow-hidden"
      data-testid="mobile-9-16-shell"
    >
      {/* Dedicated 9:16 Phone Frame */}
      <div
        className="w-full h-screen sm:h-[min(92vh,844px)] sm:w-auto sm:aspect-[9/16] sm:max-w-[430px] bg-slate-950/95 sm:rounded-[34px] sm:border-[3px] sm:border-cyan-500/40 sm:shadow-[0_0_50px_-10px_rgba(34,211,238,0.45)] flex flex-col overflow-hidden relative"
        data-testid="mobile-9-16-frame"
      >
        {/* Phone Speaker Notch (visible on larger screens) */}
        <div className="hidden sm:flex justify-center pt-2 pb-1 bg-slate-950 shrink-0">
          <div className="w-20 h-1.5 rounded-full bg-slate-800 border border-slate-700/60" />
        </div>

        {/* Mobile Header */}
        <header className="px-3 py-2 bg-slate-950/90 border-b border-cyan-500/25 flex items-center justify-between gap-2 shrink-0">
          <div className="flex items-center gap-2 min-w-0">
            <AstraLogo size={28} animated={isProcessing} />
            <div className="min-w-0">
              <div className="text-xs font-bold text-slate-100 leading-none truncate">ASTRA Mobile</div>
              <div className="text-[9px] font-mono text-cyan-300 leading-none mt-0.5">9:16 MODE</div>
            </div>
          </div>
          <div className="flex items-center gap-1.5 shrink-0">
            <div className="flex bg-slate-900 rounded p-0.5 border border-slate-700 text-[9px] font-mono">
              {(["en", "hi", "mr"] as const).map((lng) => (
                <button
                  key={lng}
                  type="button"
                  onClick={() => changeLanguage(lng)}
                  className={`px-1.5 py-0.5 rounded uppercase font-bold ${
                    language.startsWith(lng) ? "bg-cyan-500/25 text-cyan-200" : "text-slate-400"
                  }`}
                >
                  {lng}
                </button>
              ))}
            </div>
            <button
              type="button"
              data-testid="switch-to-desktop-btn"
              onClick={onSwitchToDesktop}
              className="px-2 py-1 rounded border border-indigo-400/40 bg-indigo-500/15 text-[9.5px] font-mono font-bold text-indigo-200"
            >
              Desktop
            </button>
          </div>
        </header>

        {/* Live Active Agent Ticker */}
        <div
          className={`px-3 py-1.5 border-b border-slate-800 flex items-center justify-between gap-2 text-[10px] font-mono shrink-0 ${
            isProcessing ? "bg-cyan-950/60 text-cyan-200" : "bg-slate-900/70 text-slate-300"
          }`}
        >
          <div className="flex items-center gap-1.5 min-w-0">
            <span className="relative flex h-2 w-2 shrink-0">
              {isProcessing ? (
                <>
                  <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-cyan-300 opacity-85" />
                  <span className="astra-beacon-flash relative inline-flex rounded-full h-2 w-2 bg-white" />
                </>
              ) : (
                <span className={`inline-flex rounded-full h-2 w-2 ${outputPdfUrl ? "bg-emerald-400" : "bg-cyan-500/70"}`} />
              )}
            </span>
            <span className="truncate">
              {isProcessing
                ? `${workingId || "agent"}: ${currentPhase || "working..."}`
                : targetFormName
                ? `${targetFormName} (${totalPages}p)`
                : "Ready — Upload a form"}
            </span>
          </div>
          {authUser && <span className="text-[9px] text-emerald-300 shrink-0 truncate max-w-[70px]">{authUser}</span>}
        </div>

        {/* Error Banner */}
        {errorMsg && (
          <div className="mx-3 mt-2 p-2 rounded-lg bg-red-950/80 border border-red-500/40 text-red-200 text-[10.5px] font-mono flex items-center justify-between gap-2 shrink-0">
            <span className="truncate">{errorMsg}</span>
            <button type="button" onClick={onDismissError} className="font-bold text-red-300">×</button>
          </div>
        )}

        {/* Scrollable 9:16 Body */}
        <main className="flex-1 min-h-0 overflow-y-auto px-3 py-3 space-y-3">
          {activeTab === "home" && (
            <>
              {/* Step 1: Upload Blank Form */}
              <section className="astra-panel rounded-xl p-3 space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <h2 className="text-xs font-bold text-cyan-200 font-mono">1. Blank Form</h2>
                  <div className="flex items-center gap-1.5">
                    <button
                      type="button"
                      onClick={() => setIsSupportedFormsOpen(true)}
                      className="text-[9.5px] font-mono px-2 py-0.5 rounded bg-cyan-500/20 text-cyan-200 border border-cyan-400/40"
                    >
                      Supported Forms
                    </button>
                    {sessionId && (
                      <span className="text-[9px] font-mono px-1.5 py-0.5 rounded bg-emerald-500/20 text-emerald-300 border border-emerald-400/40">
                        READY
                      </span>
                    )}
                  </div>
                </div>
                <label className="block w-full py-3 px-3 rounded-lg border border-dashed border-cyan-400/50 bg-slate-900/70 text-center cursor-pointer active:scale-[0.99] transition-transform">
                  <input
                    type="file"
                    accept=".pdf,.png,.jpg,.jpeg"
                    className="hidden"
                    onChange={(e) => {
                      const f = e.target.files?.[0];
                      if (f) onFormUpload(f);
                    }}
                  />
                  <div className="text-xs font-semibold text-slate-100 truncate">
                    {targetFormName || "Tap to upload PDF / Photo"}
                  </div>
                  <div className="text-[10px] text-slate-400 mt-0.5">
                    {sessionId ? `${totalPages} page(s) detected` : "Supports PDF, PNG, JPG"}
                  </div>
                </label>
              </section>

              {/* Step 2: Required Supporting Documents */}
              <section className="astra-panel rounded-xl p-3 space-y-2">
                <div className="flex items-center justify-between">
                  <h2 className="text-xs font-bold text-cyan-200 font-mono">2. Documents</h2>
                  <span className="text-[9.5px] font-mono text-slate-300">
                    {uploadedCount}/{requiredDocs.length}
                  </span>
                </div>
                <div className="space-y-1.5">
                  {requiredDocs.map((doc) => (
                    <div
                      key={doc.doc_type}
                      className="flex items-center justify-between gap-2 p-2 rounded-lg bg-slate-900/80 border border-slate-700/80"
                    >
                      <div className="min-w-0">
                        <div className="text-[11px] font-semibold text-slate-100 truncate">
                          {doc.display_name}
                        </div>
                        <div className="text-[9px] text-slate-400 truncate">
                          {doc.uploaded ? doc.filename || "Uploaded" : doc.reason}
                        </div>
                      </div>
                      <label
                        className={`shrink-0 px-2.5 py-1 rounded-md text-[10px] font-bold cursor-pointer ${
                          doc.uploaded
                            ? "bg-emerald-500/20 border border-emerald-400/50 text-emerald-300"
                            : "bg-cyan-500/20 border border-cyan-400/50 text-cyan-200"
                        }`}
                      >
                        <input
                          type="file"
                          accept=".pdf,.png,.jpg,.jpeg"
                          className="hidden"
                          disabled={!sessionId || isProcessing}
                          onChange={(e) => {
                            const f = e.target.files?.[0];
                            if (f) onDocUpload(doc.doc_type, f);
                          }}
                        />
                        {doc.uploaded ? "Done" : "Upload"}
                      </label>
                    </div>
                  ))}
                </div>
              </section>

              {/* Step 3: Mode & Run */}
              <section className="astra-panel rounded-xl p-3 space-y-2.5">
                <h2 className="text-xs font-bold text-cyan-200 font-mono">3. Fill Mode</h2>
                <div className="grid grid-cols-3 gap-1.5 text-[10px] font-mono">
                  <button
                    type="button"
                    onClick={() => onChangeMode("offline")}
                    className={`py-1.5 rounded-lg border font-bold ${
                      executionMode === "offline"
                        ? "bg-cyan-500/25 border-cyan-400 text-cyan-100"
                        : "bg-slate-900 border-slate-700 text-slate-400"
                    }`}
                  >
                    PDF
                  </button>
                  <button
                    type="button"
                    onClick={() => onChangeMode("online")}
                    className={`py-1.5 rounded-lg border font-bold ${
                      executionMode === "online"
                        ? "bg-indigo-500/25 border-indigo-400 text-indigo-100"
                        : "bg-slate-900 border-slate-700 text-slate-400"
                    }`}
                  >
                    Online
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      onChangeMode("assist");
                      setActiveTab("assist");
                    }}
                    className={`py-1.5 rounded-lg border font-bold ${
                      executionMode === "assist"
                        ? "bg-emerald-500/25 border-emerald-400 text-emerald-100"
                        : "bg-slate-900 border-slate-700 text-slate-400"
                    }`}
                  >
                    Voice
                  </button>
                </div>

                <button
                  type="button"
                  disabled={!sessionId || isProcessing}
                  onClick={() => {
                    onRunProcess();
                    setActiveTab("agents");
                  }}
                  className="astra-btn-cyber w-full py-2.5 rounded-xl text-slate-950 font-bold text-xs disabled:opacity-40"
                >
                  {isProcessing ? "Agents Working..." : "Fill My Form"}
                </button>
              </section>

              {/* Output Download Card */}
              {outputPdfUrl && (
                <section className="rounded-xl p-3 bg-emerald-950/60 border border-emerald-400/50 space-y-2">
                  <div className="text-xs font-bold text-emerald-200 font-mono">Filled Form Ready</div>
                  <div className="flex gap-2">
                    <button
                      type="button"
                      onClick={() => onDownloadFile(outputPdfUrl, `filled_${sessionId?.slice(0, 8)}.pdf`)}
                      className="flex-1 py-2 rounded-lg bg-emerald-500 text-slate-950 font-bold text-xs"
                    >
                      Download PDF
                    </button>
                    {manifestUrl && (
                      <button
                        type="button"
                        onClick={() => onDownloadFile(manifestUrl, `manifest_${sessionId?.slice(0, 8)}.json`)}
                        className="px-3 py-2 rounded-lg bg-slate-900 border border-emerald-400/40 text-emerald-200 font-bold text-xs"
                      >
                        JSON
                      </button>
                    )}
                  </div>
                </section>
              )}
            </>
          )}

          {activeTab === "agents" && (
            <>
              <section className="astra-panel rounded-xl p-3 space-y-2">
                <div className="flex items-center justify-between">
                  <h2 className="text-xs font-bold text-cyan-200 font-mono">Live Agent Hub</h2>
                  <span className="text-[9.5px] font-mono text-slate-300">
                    {routeHistory.filter((r) => MOBILE_STAGES.some((s) => s.id === r)).length}/10
                  </span>
                </div>
                <div className="space-y-1.5">
                  {MOBILE_STAGES.map((stage) => {
                    const isDone = doneSet.has(stage.id);
                    const isWorking = workingId === stage.id;
                    return (
                      <div
                        key={stage.id}
                        data-testid={`mobile-agent-node-${stage.id}`}
                        className={`px-2.5 py-2 rounded-lg border font-mono flex items-center justify-between text-[11px] ${
                          isWorking
                            ? "astra-agent-working border-cyan-300 text-cyan-100"
                            : isDone
                            ? "bg-emerald-500/15 border-emerald-400/45 text-emerald-300"
                            : "bg-slate-900/80 border-slate-700/70 text-slate-300"
                        }`}
                      >
                        <div className="flex items-center gap-2 min-w-0 relative z-10">
                          <span className="relative flex h-2 w-2 shrink-0">
                            {isWorking ? (
                              <>
                                <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-cyan-300 opacity-90" />
                                <span className="astra-beacon-flash relative inline-flex rounded-full h-2 w-2 bg-white" />
                              </>
                            ) : isDone ? (
                              <span className="inline-flex rounded-full h-2 w-2 bg-emerald-400" />
                            ) : (
                              <span className="inline-flex rounded-full h-2 w-2 bg-slate-600" />
                            )}
                          </span>
                          <span className="text-[9.5px] opacity-75">{stage.code}</span>
                          <span className="truncate font-semibold">{stage.label}</span>
                        </div>
                        {isWorking && (
                          <span className="relative z-10 text-[8.5px] font-bold px-1.5 py-0.5 rounded bg-cyan-300/25 border border-cyan-200/70 text-cyan-100">
                            ON
                          </span>
                        )}
                      </div>
                    );
                  })}
                </div>
              </section>

              {reviewFlags.length > 0 && (
                <ReviewScreen
                  flags={reviewFlags}
                  schemaSource="mobile"
                  onResolve={onResolveReview}
                  isResuming={isProcessing}
                />
              )}

              {Object.keys(extractedFields).length > 0 && (
                <section className="astra-panel rounded-xl p-3 space-y-1.5">
                  <h3 className="text-xs font-bold text-cyan-200 font-mono">
                    Extracted ({Object.keys(extractedFields).length})
                  </h3>
                  <div className="space-y-1 max-h-40 overflow-y-auto text-[10px] font-mono">
                    {Object.entries(extractedFields).map(([k, v]) => (
                      <div key={k} className="px-2 py-1 rounded bg-slate-900/80 border border-slate-700/70 truncate">
                        <span className="text-cyan-400 font-semibold">{k}:</span>{" "}
                        <span className="text-slate-100">{String(v)}</span>
                      </div>
                    ))}
                  </div>
                </section>
              )}
            </>
          )}

          {activeTab === "assist" && (
            <FullAssistanceMode
              sessionId={sessionId}
              apiBase={apiBase}
              buildAuthHeaders={buildAuthHeaders}
              onFilled={onAssistFilled}
            />
          )}

          {activeTab === "vault" && (
            <div className="space-y-3">
              {!authUser ? (
                <form onSubmit={handleMobileAuth} className="astra-panel rounded-xl p-3 space-y-2">
                  <h2 className="text-xs font-bold text-cyan-200 font-mono">
                    {authMode === "login" ? "Sign In to Vault" : "Create Account"}
                  </h2>
                  {authError && <p className="text-[10px] text-red-300 font-mono">{authError}</p>}
                  <input
                    type="text"
                    value={username}
                    onChange={(e) => setUsername(e.target.value)}
                    placeholder="Username"
                    className="w-full text-xs px-2.5 py-2 rounded-lg bg-slate-900 border border-slate-700 text-slate-100"
                  />
                  <input
                    type="password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="Password (min 6 chars)"
                    className="w-full text-xs px-2.5 py-2 rounded-lg bg-slate-900 border border-slate-700 text-slate-100"
                  />
                  <button type="submit" className="w-full py-2 rounded-lg bg-cyan-500 text-slate-950 font-bold text-xs">
                    {authMode === "login" ? "Sign In" : "Register"}
                  </button>
                  <button
                    type="button"
                    onClick={() => setAuthMode(authMode === "login" ? "register" : "login")}
                    className="w-full text-[10.5px] text-cyan-300 underline"
                  >
                    {authMode === "login" ? "Need an account? Register" : "Already have an account? Sign In"}
                  </button>
                  <div className="pt-1 flex justify-center">
                    <GoogleSignInButton
                      apiBase={apiBase}
                      onSuccess={({ access_token, username: u }) => onAuthSuccess(access_token, u)}
                      onError={(msg) => setAuthError(msg)}
                    />
                  </div>
                </form>
              ) : (
                <div className="astra-panel rounded-xl p-3 flex items-center justify-between text-xs font-mono">
                  <span className="text-emerald-300 truncate">Signed in: {authUser}</span>
                  <button
                    type="button"
                    onClick={onLogout}
                    className="px-2 py-1 rounded bg-slate-900 border border-slate-700 text-slate-200 text-[10px]"
                  >
                    Sign Out
                  </button>
                </div>
              )}

              <UserVaultPanel
                documents={vaultDocs}
                profileFields={vaultProfile}
                filledForms={vaultForms}
                activeSessionId={sessionId}
                onAttachDoc={(doc) => {
                  onAttachVaultDoc(doc);
                  setActiveTab("home");
                }}
                onDeleteDoc={onDeleteVaultDoc}
                onDeleteProfileField={onDeleteProfileField}
                onDownloadPdf={onDownloadFile}
                onOpenSession={(sid, ftype) => {
                  onOpenSession(sid, ftype);
                  setActiveTab("home");
                }}
              />

              {authUser && vaultDocs.length === 0 && vaultForms.length === 0 && Object.keys(vaultProfile).length === 0 && (
                <div className="astra-panel rounded-xl p-3 text-[11px] font-mono text-slate-300 text-center">
                  Your uploaded documents, extracted profile fields, and filled PDFs will appear here automatically.
                </div>
              )}
            </div>
          )}
        </main>

        {/* Bottom 9:16 Navigation Bar */}
        <nav className="grid grid-cols-4 bg-slate-950/95 border-t border-cyan-500/25 shrink-0">
          {(
            [
              { id: "home", label: "Home" },
              { id: "agents", label: "Agents" },
              { id: "assist", label: "Assist" },
              { id: "vault", label: "Vault" },
            ] as const
          ).map((item) => {
            const active = activeTab === item.id;
            return (
              <button
                key={item.id}
                type="button"
                data-testid={`mobile-tab-${item.id}`}
                onClick={() => setActiveTab(item.id)}
                className={`py-2.5 text-[10.5px] font-mono font-bold transition-colors border-t-2 ${
                  active
                    ? "border-cyan-400 text-cyan-200 bg-cyan-500/10"
                    : "border-transparent text-slate-400 hover:text-slate-200"
                }`}
              >
                {item.label}
              </button>
            );
          })}
        </nav>

        {/* Home Indicator Bar */}
        <div className="hidden sm:flex justify-center py-1.5 bg-slate-950 shrink-0">
          <div className="w-24 h-1 rounded-full bg-slate-700" />
        </div>
      </div>

      <SupportedFormsModal
        isOpen={isSupportedFormsOpen}
        onClose={() => setIsSupportedFormsOpen(false)}
        apiBase={apiBase}
      />
    </div>
  );
};
