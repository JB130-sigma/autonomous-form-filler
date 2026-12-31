import React, { useState } from "react";
import { AstraLogo } from "./AstraLogo";
import { RequiredDocItem } from "./ChecklistWithReasons";
import { ReviewFlagItem, ReviewScreen } from "./ReviewScreen";
import { FullAssistanceMode } from "./FullAssistanceMode";
import { UserVaultPanel, VaultDocument, VaultFilledForm } from "./UserVaultPanel";
import { GoogleSignInButton } from "./GoogleSignInButton";
import { SupportedFormsModal } from "./SupportedFormsModal";
import { OnlineFormPanel } from "./OnlineFormPanel";
import { changeLanguage } from "../i18n";

const MOBILE_STAGES: { id: string; code: string; label: string }[] = [
  { id: "form_type_agent", code: "01", label: "Form Type Classifier" },
  { id: "schema_inference_agent", code: "02", label: "Schema Inference" },
  { id: "document_guidance_agent", code: "03", label: "Document Guidance" },
  { id: "ocr_agent", code: "04", label: "OCR Reader" },
  { id: "doc_classify_agent", code: "05", label: "Document Classifier" },
  { id: "extract_agent", code: "06", label: "Field Extractor" },
  { id: "translate_agent", code: "07", label: "Translator (HI/MR)" },
  { id: "validate_agent", code: "08", label: "Validator" },
  { id: "decision_agent", code: "09", label: "Decision Gate" },
  { id: "map_agent", code: "10", label: "PDF Field Mapper" },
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
  const [showAuthCard, setShowAuthCard] = useState<boolean>(false);
  const [loginUser, setLoginUser] = useState<string>("");
  const [loginPass, setLoginPass] = useState<string>("");
  const [authMode, setAuthMode] = useState<"login" | "register">("login");
  const [authErr, setAuthErr] = useState<string | null>(null);

  const completed = new Set(routeHistory);
  const workingId = inferWorkingStage(isProcessing, currentPhase, routeHistory);
  const uploadedCount = requiredDocs.filter((d) => d.uploaded).length;

  const handleAuthSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setAuthErr(null);
    if (!loginUser.trim() || !loginPass) {
      setAuthErr("Enter username and password.");
      return;
    }
    try {
      if (authMode === "register") {
        const reg = await fetch(`${apiBase}/auth/register`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ username: loginUser.trim(), password: loginPass }),
        });
        if (!reg.ok) {
          const d = await reg.json().catch(() => ({}));
          throw new Error(d.detail || "Registration failed");
        }
      }
      const resp = await fetch(`${apiBase}/auth/token`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username: loginUser.trim(), password: loginPass }),
      });
      if (!resp.ok) {
        const d = await resp.json().catch(() => ({}));
        throw new Error(d.detail || "Invalid credentials");
      }
      const data = await resp.json();
      setLoginPass("");
      setShowAuthCard(false);
      onAuthSuccess(data.access_token, loginUser.trim());
    } catch (err: any) {
      setAuthErr(err.message || "Auth failed");
    }
  };

  return (
    <div className="min-h-screen w-full bg-slate-100 flex items-center justify-center p-0 sm:p-4">
      {/* Dedicated 9:16 Portrait Mobile Shell matching Home SaaS UI */}
      <div
        data-testid="mobile-9-16-frame"
        className="w-full h-screen sm:h-[812px] sm:w-[456px] sm:aspect-[9/16] bg-slate-50 text-slate-900 flex flex-col overflow-hidden sm:rounded-[28px] sm:border sm:border-slate-300 sm:shadow-2xl relative"
      >
        {/* Top Clean Header matching Home */}
        <header className="px-3 py-2.5 bg-white border-b border-slate-200 flex items-center justify-between gap-2 shrink-0">
          <div className="flex items-center gap-2 min-w-0">
            <AstraLogo size={26} animated={isProcessing} />
            <div className="min-w-0">
              <div className="text-xs font-bold text-slate-900 leading-tight truncate">
                Autonomous Form Filler
              </div>
              <div className="text-[10px] text-slate-500 leading-tight truncate">
                EN · HI · MR
              </div>
            </div>
          </div>
          <div className="flex items-center gap-1.5 shrink-0">
            <div className="flex items-center bg-slate-100 rounded-md p-0.5 border border-slate-200 text-[10px]">
              {[
                { code: "en", label: "EN" },
                { code: "hi", label: "हि" },
                { code: "mr", label: "म" },
              ].map((l) => (
                <button
                  key={l.code}
                  type="button"
                  onClick={() => changeLanguage(l.code)}
                  className={`px-1.5 py-0.5 rounded font-medium ${
                    language.startsWith(l.code)
                      ? "bg-white text-slate-900 shadow-sm"
                      : "text-slate-500 hover:text-slate-900"
                  }`}
                >
                  {l.label}
                </button>
              ))}
            </div>
            <button
              type="button"
              onClick={() => setIsSupportedFormsOpen(true)}
              className="px-2 py-1 rounded-md border border-blue-200 bg-blue-50 hover:bg-blue-100 text-blue-700 text-[10px] font-semibold"
            >
              Forms
            </button>
            <button
              type="button"
              data-testid="switch-to-desktop-btn"
              onClick={onSwitchToDesktop}
              className="px-2 py-1 rounded-md border border-slate-200 bg-white hover:bg-slate-100 text-slate-700 text-[10px] font-medium"
              title="Switch to Desktop View"
            >
              Desktop
            </button>
          </div>
        </header>

        {/* Live Status Strip */}
        <div className="px-3 py-1.5 bg-white border-b border-slate-200 flex items-center justify-between gap-2 text-[10.5px] shrink-0">
          <div className="flex items-center gap-2 min-w-0 text-slate-700">
            <span className="relative flex h-2 w-2 shrink-0">
              {isProcessing ? (
                <>
                  <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-blue-500 opacity-75" />
                  <span className="relative inline-flex rounded-full h-2 w-2 bg-blue-600" />
                </>
              ) : (
                <span className={`inline-flex rounded-full h-2 w-2 ${outputPdfUrl ? "bg-emerald-500" : "bg-slate-300"}`} />
              )}
            </span>
            <span className="truncate font-medium">
              {isProcessing
                ? `${workingId || "agent"}: ${currentPhase || "Processing..."}`
                : targetFormName
                ? `${targetFormName} (${totalPages}p)`
                : "Ready — Upload a form"}
            </span>
          </div>
          {authUser ? (
            <button
              type="button"
              onClick={onLogout}
              className="text-[10px] text-slate-500 hover:text-slate-800 shrink-0 truncate max-w-[90px]"
              title="Sign out"
            >
              {authUser} · Out
            </button>
          ) : (
            <button
              type="button"
              onClick={() => setShowAuthCard((v) => !v)}
              className="text-[10px] font-medium text-blue-600 hover:underline shrink-0"
            >
              Sign In
            </button>
          )}
        </div>

        {/* Optional Inline Auth Card */}
        {showAuthCard && !authUser && (
          <form onSubmit={handleAuthSubmit} className="mx-3 mt-2 p-2.5 bg-white border border-blue-200 rounded-xl shadow-sm space-y-2 shrink-0">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-semibold text-slate-900">
                {authMode === "login" ? "Sign In (Optional)" : "Create Account"}
              </span>
              <button type="button" onClick={() => setShowAuthCard(false)} className="text-slate-400 text-xs">✕</button>
            </div>
            <input
              type="text"
              value={loginUser}
              onChange={(e) => setLoginUser(e.target.value)}
              placeholder="Username"
              className="w-full text-xs px-2.5 py-1.5 bg-white border border-slate-300 rounded-lg"
            />
            <input
              type="password"
              value={loginPass}
              onChange={(e) => setLoginPass(e.target.value)}
              placeholder="Password"
              className="w-full text-xs px-2.5 py-1.5 bg-white border border-slate-300 rounded-lg"
            />
            {authErr && <p className="text-[10px] text-red-600">{authErr}</p>}
            <div className="flex items-center justify-between gap-2">
              <button type="submit" className="px-3 py-1.5 bg-blue-600 text-white text-xs font-semibold rounded-lg">
                {authMode === "login" ? "Login" : "Register"}
              </button>
              <button
                type="button"
                onClick={() => setAuthMode(authMode === "login" ? "register" : "login")}
                className="text-[10.5px] text-blue-600 hover:underline"
              >
                {authMode === "login" ? "Need account?" : "Have account?"}
              </button>
            </div>
            <GoogleSignInButton
              apiBase={apiBase}
              onSuccess={({ access_token, username }) => {
                setShowAuthCard(false);
                onAuthSuccess(access_token, username);
              }}
              onError={(msg) => setAuthErr(msg)}
            />
          </form>
        )}

        {/* Error Banner */}
        {errorMsg && (
          <div className="mx-3 mt-2 p-2.5 rounded-xl bg-red-50 border border-red-200 text-red-800 text-[11px] flex items-center justify-between gap-2 shrink-0">
            <span className="truncate">{errorMsg}</span>
            <button type="button" onClick={onDismissError} className="font-bold text-red-600 px-1">×</button>
          </div>
        )}

        {/* Scrollable 9:16 Body */}
        <main className="flex-1 min-h-0 overflow-y-auto px-3 py-3 space-y-3">
          {activeTab === "home" && (
            <>
              {/* Separate Offline / Online Switcher matching Home */}
              <div className="bg-white border border-slate-200 rounded-xl p-1 flex text-[11px] shadow-sm">
                <button
                  type="button"
                  onClick={() => onChangeMode("offline")}
                  className={`flex-1 py-1.5 rounded-lg font-semibold transition-colors ${
                    executionMode !== "online"
                      ? "bg-blue-600 text-white shadow-sm"
                      : "text-slate-600 hover:text-slate-900"
                  }`}
                >
                  Offline Form
                </button>
                <button
                  type="button"
                  onClick={() => onChangeMode("online")}
                  className={`flex-1 py-1.5 rounded-lg font-semibold transition-colors ${
                    executionMode === "online"
                      ? "bg-blue-600 text-white shadow-sm"
                      : "text-slate-600 hover:text-slate-900"
                  }`}
                >
                  Online Form
                </button>
              </div>

              {executionMode === "online" ? (
                <OnlineFormPanel
                  sessionId={sessionId}
                  apiBase={apiBase}
                  buildAuthHeaders={buildAuthHeaders}
                  extractedFields={extractedFields}
                />
              ) : (
                <>
                  {/* Step 1: Upload Blank Form */}
                  <section className="bg-white border border-slate-200 rounded-xl p-3 shadow-sm space-y-2">
                    <div className="flex items-center justify-between gap-2">
                      <h2 className="text-xs font-semibold text-slate-900">1. Upload Blank Form</h2>
                      {sessionId && (
                        <span className="text-[10px] font-semibold px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200">
                          Ready
                        </span>
                      )}
                    </div>
                    <label className="block w-full py-3.5 px-3 rounded-xl border-2 border-dashed border-slate-300 hover:border-blue-400 bg-slate-50 text-center cursor-pointer transition-colors">
                      <input
                        type="file"
                        accept=".pdf,.png,.jpg,.jpeg,.jfif,.webp,.gif,.bmp,.tif,.tiff,application/pdf,image/*"
                        className="sr-only"
                        onChange={(e) => {
                          const f = e.target.files?.[0];
                          if (f) onFormUpload(f);
                          e.target.value = "";
                        }}
                      />
                      <div className="text-xs font-semibold text-slate-800 truncate">
                        {targetFormName || "Tap to upload any PDF or Photo"}
                      </div>
                      <div className="text-[10.5px] text-slate-500 mt-0.5">
                        {sessionId ? `${totalPages} page(s) detected` : "PDF, JPG, PNG, WebP, TIFF (up to 100 pages)"}
                      </div>
                    </label>
                  </section>

                  {/* Step 2: Required Supporting Documents */}
                  <section className="bg-white border border-slate-200 rounded-xl p-3 shadow-sm space-y-2">
                    <div className="flex items-center justify-between">
                      <h2 className="text-xs font-semibold text-slate-900">2. Supporting Documents</h2>
                      <span className="text-[10.5px] font-medium text-slate-500">
                        {uploadedCount}/{requiredDocs.length}
                      </span>
                    </div>
                    <div className="space-y-1.5">
                      {requiredDocs.map((doc) => (
                        <div
                          key={doc.doc_type}
                          className="flex items-center justify-between gap-2 p-2.5 rounded-lg bg-slate-50 border border-slate-200"
                        >
                          <div className="min-w-0">
                            <div className="text-[11px] font-semibold text-slate-900 truncate">
                              {doc.display_name}
                            </div>
                            <div className="text-[10px] text-slate-500 truncate">
                              {doc.uploaded ? doc.filename || "Uploaded" : doc.reason}
                            </div>
                          </div>
                          <label
                            className={`shrink-0 px-2.5 py-1 rounded-lg text-[10.5px] font-semibold cursor-pointer ${
                              doc.uploaded
                                ? "bg-emerald-50 border border-emerald-200 text-emerald-700"
                                : "bg-blue-600 text-white hover:bg-blue-700"
                            } ${!sessionId || isProcessing ? "opacity-50 pointer-events-none" : ""}`}
                          >
                            <input
                              type="file"
                              accept=".pdf,.png,.jpg,.jpeg,.jfif,.webp,.gif,.bmp,.tif,.tiff,application/pdf,image/*"
                              className="sr-only"
                              disabled={!sessionId || isProcessing}
                              onChange={(e) => {
                                const f = e.target.files?.[0];
                                if (f) onDocUpload(doc.doc_type, f);
                                e.target.value = "";
                              }}
                            />
                            {doc.uploaded ? "Done" : "Upload"}
                          </label>
                        </div>
                      ))}
                    </div>
                  </section>

                  {/* Primary Run Button */}
                  <button
                    type="button"
                    onClick={onRunProcess}
                    disabled={!sessionId || isProcessing}
                    className="w-full py-2.5 px-4 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold shadow-sm disabled:opacity-40 transition-colors"
                  >
                    {isProcessing ? "Processing Form..." : "Run AI Form Filler"}
                  </button>

                  {/* Review Screen */}
                  {reviewFlags.length > 0 && (
                    <ReviewScreen
                      flags={reviewFlags}
                      schemaSource="registry"
                      onResolve={onResolveReview}
                      isResuming={isProcessing}
                    />
                  )}

                  {/* Completed Output Banner */}
                  {outputPdfUrl && (
                    <div className="bg-emerald-50 border border-emerald-200 rounded-xl p-3 space-y-2">
                      <div className="text-xs font-semibold text-emerald-900">
                        Filled PDF Ready
                      </div>
                      <div className="flex gap-2">
                        <button
                          type="button"
                          onClick={() => onDownloadFile(outputPdfUrl, `filled_form_${sessionId?.slice(0, 8)}.pdf`)}
                          className="flex-1 py-2 px-3 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold"
                        >
                          Download PDF
                        </button>
                        {manifestUrl && (
                          <button
                            type="button"
                            onClick={() => onDownloadFile(manifestUrl, `manifest_${sessionId?.slice(0, 8)}.json`)}
                            className="py-2 px-3 rounded-lg bg-white border border-emerald-300 text-emerald-800 text-xs font-medium"
                          >
                            Manifest
                          </button>
                        )}
                      </div>
                    </div>
                  )}
                </>
              )}
            </>
          )}

          {activeTab === "agents" && (
            <section className="bg-white border border-slate-200 rounded-xl p-3 shadow-sm space-y-2">
              <div className="flex items-center justify-between">
                <h2 className="text-xs font-semibold text-slate-900">AI Agent Pipeline</h2>
                <span className="text-[10px] text-slate-500">
                  {routeHistory.length} / {MOBILE_STAGES.length} done
                </span>
              </div>
              <div className="space-y-1.5">
                {MOBILE_STAGES.map((stage) => {
                  const isWorking = workingId === stage.id;
                  const isDone = completed.has(stage.id);
                  return (
                    <div
                      key={stage.id}
                      data-testid={`mobile-agent-node-${stage.id}`}
                      className={`p-2.5 rounded-lg border flex items-center justify-between gap-2 text-xs ${
                        isWorking
                          ? "astra-agent-working bg-blue-50 border-blue-400 text-blue-900"
                          : isDone
                          ? "bg-emerald-50 border-emerald-200 text-emerald-900"
                          : "bg-slate-50 border-slate-200 text-slate-600"
                      }`}
                    >
                      <div className="flex items-center gap-2 min-w-0">
                        <span className="text-[10px] font-mono text-slate-400">{stage.code}</span>
                        <span className="font-medium truncate">{stage.label}</span>
                      </div>
                      <span className="text-[10px] font-semibold shrink-0">
                        {isWorking ? "Running" : isDone ? "Done" : "Pending"}
                      </span>
                    </div>
                  );
                })}
              </div>
            </section>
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
            <UserVaultPanel
              documents={vaultDocs}
              profileFields={vaultProfile}
              filledForms={vaultForms}
              activeSessionId={sessionId}
              onAttachDoc={onAttachVaultDoc}
              onDeleteDoc={onDeleteVaultDoc}
              onDeleteProfileField={onDeleteProfileField}
              onDownloadPdf={onDownloadFile}
              onOpenSession={onOpenSession}
              showWhenEmpty
            />
          )}
        </main>

        {/* Clean Bottom Tab Bar */}
        <nav className="grid grid-cols-4 bg-white border-t border-slate-200 shrink-0">
          {(
            [
              { id: "home", label: "Home" },
              { id: "agents", label: "Agents" },
              { id: "assist", label: "Voice" },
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
                className={`py-2.5 text-[11px] font-semibold transition-colors border-t-2 ${
                  active
                    ? "border-blue-600 text-blue-700 bg-blue-50/50"
                    : "border-transparent text-slate-500 hover:text-slate-900"
                }`}
              >
                {item.label}
              </button>
            );
          })}
        </nav>

        {/* Home Indicator Bar */}
        <div className="hidden sm:flex justify-center py-1.5 bg-white shrink-0">
          <div className="w-24 h-1 rounded-full bg-slate-300" />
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
