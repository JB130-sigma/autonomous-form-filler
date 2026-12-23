import React, { useState, useEffect, useCallback } from "react";
import { UploadFlow } from "./components/UploadFlow";
import { ChecklistWithReasons, RequiredDocItem } from "./components/ChecklistWithReasons";
import { ReviewScreen, ReviewFlagItem } from "./components/ReviewScreen";
import { SchemaSourceBadge } from "./components/SchemaSourceBadge";
import { ConfidenceSummary, ManifestEntryItem } from "./components/ConfidenceSummary";
import { FormLayoutPreviewModal } from "./components/FormLayoutPreviewModal";
import { OnlineFormPanel } from "./components/OnlineFormPanel";
import { AuditTrailPanel } from "./components/AuditTrailPanel";
import { AstraPipelineHUD } from "./components/AstraPipelineHUD";
import { GoogleSignInButton } from "./components/GoogleSignInButton";
import { AstraLogo } from "./components/AstraLogo";
import { SimpleStepGuide } from "./components/SimpleStepGuide";
import { FullAssistanceMode } from "./components/FullAssistanceMode";
import { UserVaultPanel, VaultDocument, VaultFilledForm } from "./components/UserVaultPanel";
import { MobileAstraApp } from "./components/MobileAstraApp";
import { API_BASE, resolveApiUrl } from "./config";
import { useTranslation } from "react-i18next";
import { changeLanguage } from "./i18n";

const DEFAULT_DOCS: RequiredDocItem[] = [
  {
    doc_type: "aadhaar",
    display_name: "Aadhaar Card / Identity Proof",
    reason: "Establishes applicant identity and citizenship under official guidelines.",
    optional: false,
    uploaded: false,
  },
  {
    doc_type: "pan",
    display_name: "PAN Card",
    reason: "Mandatory for KYC identification and tax compliance per RBI/SEBI norms.",
    optional: false,
    uploaded: false,
  },
];

const App: React.FC = () => {
  const { t, i18n } = useTranslation();
  const [sessionId, setSessionId] = useState<string | null>(() => {
    return sessionStorage.getItem("form_session_id");
  });
  const [targetFormName, setTargetFormName] = useState<string | null>(() => {
    return sessionStorage.getItem("target_form_name");
  });
  const [totalPages, setTotalPages] = useState<number>(() => {
    const p = sessionStorage.getItem("total_pages");
    return p ? parseInt(p, 10) : 0;
  });
  const [schemaSource, setSchemaSource] = useState<string>(() => {
    return sessionStorage.getItem("schema_source") || "unknown";
  });
  const [requiredDocs, setRequiredDocs] = useState<RequiredDocItem[]>(() => {
    const saved = sessionStorage.getItem("required_docs");
    if (saved) {
      try {
        return JSON.parse(saved);
      } catch {
        // fallback
      }
    }
    return DEFAULT_DOCS;
  });
  const [reviewFlags, setReviewFlags] = useState<ReviewFlagItem[]>([]);
  const [routeHistory, setRouteHistory] = useState<string[]>([]);
  const [manifestEntries, setManifestEntries] = useState<ManifestEntryItem[]>([]);
  const [outputPdfUrl, setOutputPdfUrl] = useState<string | null>(null);
  const [manifestUrl, setManifestUrl] = useState<string | null>(null);
  const [isProcessing, setIsProcessing] = useState<boolean>(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [authToken, setAuthToken] = useState<string | null>(() => {
    return typeof window !== "undefined" ? sessionStorage.getItem("auth_token") : null;
  });
  const [authUser, setAuthUser] = useState<string | null>(() => {
    return typeof window !== "undefined" ? sessionStorage.getItem("auth_user") : null;
  });
  const [loginUsername, setLoginUsername] = useState<string>("");
  const [loginPassword, setLoginPassword] = useState<string>("");
  const [authMode, setAuthMode] = useState<"login" | "register">("login");
  const [isAuthOpen, setIsAuthOpen] = useState<boolean>(false);
  const [isPreviewOpen, setIsPreviewOpen] = useState<boolean>(false);
  const [extractedFields, setExtractedFields] = useState<Record<string, any>>({});
  const [historySessions, setHistorySessions] = useState<any[]>([]);
  const [vaultDocs, setVaultDocs] = useState<VaultDocument[]>([]);
  const [vaultProfile, setVaultProfile] = useState<Record<string, any>>({});
  const [vaultForms, setVaultForms] = useState<VaultFilledForm[]>([]);
  const [currentAgentPhase, setCurrentAgentPhase] = useState<string | null>(null);
  const [executionMode, setExecutionMode] = useState<"offline" | "online" | "assist">("offline");
  const [auditRefreshKey, setAuditRefreshKey] = useState<number>(0);
  const [viewMode, setViewMode] = useState<"desktop" | "mobile">(() => {
    if (typeof window === "undefined") return "desktop";
    const params = new URLSearchParams(window.location.search);
    if (params.get("view") === "mobile") return "mobile";
    return sessionStorage.getItem("astra_view_mode") === "mobile" ? "mobile" : "desktop";
  });

  useEffect(() => {
    if (typeof window !== "undefined") {
      sessionStorage.setItem("astra_view_mode", viewMode);
    }
  }, [viewMode]);

  useEffect(() => {
    if (sessionId) sessionStorage.setItem("form_session_id", sessionId);
    if (targetFormName) sessionStorage.setItem("target_form_name", targetFormName);
    if (totalPages) sessionStorage.setItem("total_pages", totalPages.toString());
    if (schemaSource) sessionStorage.setItem("schema_source", schemaSource);
    sessionStorage.setItem("required_docs", JSON.stringify(requiredDocs));
  }, [sessionId, targetFormName, totalPages, schemaSource, requiredDocs]);

  const buildAuthHeaders = useCallback(async (): Promise<Record<string, string>> => {
    const token = authToken || (typeof window !== "undefined" ? sessionStorage.getItem("auth_token") : null);
    if (token) return { Authorization: `Bearer ${token}` };
    return {};
  }, [authToken]);

  const handleAuthSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    if (!loginUsername.trim() || !loginPassword) {
      setErrorMsg("Please enter both username and password.");
      return;
    }
    try {
      if (authMode === "register") {
        const regResp = await fetch(`${API_BASE}/auth/register`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ username: loginUsername.trim(), password: loginPassword }),
        });
        if (!regResp.ok) {
          const err = await regResp.json().catch(() => ({}));
          throw new Error(err.detail || "Registration failed");
        }
      }
      const resp = await fetch(`${API_BASE}/auth/token`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username: loginUsername.trim(), password: loginPassword }),
      });
      if (!resp.ok) {
        const err = await resp.json().catch(() => ({}));
        throw new Error(err.detail || "Invalid username or password");
      }
      const data = await resp.json();
      setAuthToken(data.access_token);
      setAuthUser(loginUsername.trim());
      sessionStorage.setItem("auth_token", data.access_token);
      sessionStorage.setItem("auth_user", loginUsername.trim());
      setLoginPassword("");
      setIsAuthOpen(false);
    } catch (err: any) {
      setErrorMsg(err.message || "Authentication failed");
    }
  };

  const handleLogout = async () => {
    try {
      const headers = await buildAuthHeaders();
      if (headers.Authorization) {
        await fetch(`${API_BASE}/auth/logout`, {
          method: "POST",
          headers: { "Content-Type": "application/json", ...headers },
          body: JSON.stringify({}),
        });
      }
    } catch {
      // non-fatal client signout
    }
    setAuthToken(null);
    setAuthUser(null);
    sessionStorage.removeItem("auth_token");
    sessionStorage.removeItem("auth_user");
  };

  const handleDeleteSession = async (targetSid: string) => {
    try {
      const headers = await buildAuthHeaders();
      const resp = await fetch(`${API_BASE}/applications/${targetSid}`, {
        method: "DELETE",
        headers,
      });
      if (resp.ok) {
        if (sessionId === targetSid) {
          setSessionId(null);
          setTargetFormName(null);
        }
        fetchHistory();
      }
    } catch {
      // ignore non-fatal delete error
    }
  };

  const fetchHistory = async () => {
    const headers = await buildAuthHeaders();
    if (!headers.Authorization) return;
    try {
      const resp = await fetch(`${API_BASE}/process/history`, { headers });
      if (resp.ok) {
        const data = await resp.json();
        setHistorySessions(data.sessions || []);
      }
    } catch {
      // non-fatal
    }
  };

  const fetchVault = useCallback(async () => {
    const headers = await buildAuthHeaders();
    if (!headers.Authorization) return;
    try {
      const resp = await fetch(`${API_BASE}/vault`, { headers });
      if (resp.ok) {
        const data = await resp.json();
        setVaultDocs(data.documents || []);
        setVaultProfile(data.profile_fields || {});
        setVaultForms(data.filled_forms || []);
      }
    } catch {
      // non-fatal
    }
  }, [buildAuthHeaders]);

  const handleAttachVaultDoc = async (doc: VaultDocument) => {
    if (!sessionId) {
      setErrorMsg("Please upload a blank form first to reuse a saved document.");
      return;
    }
    setErrorMsg(null);
    try {
      const headers = await buildAuthHeaders();
      const qs = doc.doc_type ? `?doc_type=${encodeURIComponent(doc.doc_type)}` : "";
      const resp = await fetch(`${API_BASE}/vault/documents/${doc.doc_id}/attach/${sessionId}${qs}`, {
        method: "POST",
        headers,
      });
      if (!resp.ok) {
        const err = await resp.json().catch(() => ({}));
        throw new Error(err.detail || "Failed to reuse saved document");
      }
      setRequiredDocs((prev) =>
        prev.map((d) =>
          d.doc_type === doc.doc_type || (!doc.doc_type && !d.uploaded)
            ? { ...d, uploaded: true, filename: doc.filename }
            : d
        )
      );
    } catch (err: any) {
      setErrorMsg(err.message || "Failed to reuse saved document");
    }
  };

  const handleDeleteVaultDoc = async (docId: string) => {
    try {
      const headers = await buildAuthHeaders();
      const resp = await fetch(`${API_BASE}/vault/documents/${docId}`, {
        method: "DELETE",
        headers,
      });
      if (resp.ok) fetchVault();
    } catch {
      // non-fatal
    }
  };

  const handleDeleteProfileField = async (fieldKey: string) => {
    try {
      const headers = await buildAuthHeaders();
      const resp = await fetch(`${API_BASE}/vault/profile/${encodeURIComponent(fieldKey)}`, {
        method: "DELETE",
        headers,
      });
      if (resp.ok) {
        const data = await resp.json();
        setVaultProfile(data.profile_fields || {});
      }
    } catch {
      // non-fatal
    }
  };

  useEffect(() => {
    if (authToken) {
      fetchHistory();
      fetchVault();
    }
  }, [authToken, fetchVault]);

  // 1. Upload Target Form
  const handleFormUpload = async (file: File) => {
    setErrorMsg(null);
    try {
      const formData = new FormData();
      formData.append("file", file);
      const authHeaders = await buildAuthHeaders();

      const resp = await fetch(`${API_BASE}/upload/form`, {
        method: "POST",
        headers: authHeaders,
        body: formData,
      });

      if (resp.status === 401) {
        setAuthToken(null);
        setAuthUser(null);
        sessionStorage.removeItem("auth_token");
        sessionStorage.removeItem("auth_user");
        setIsAuthOpen(true);
        throw new Error("Session expired — please sign in again to upload a form.");
      }
      if (!resp.ok) {
        const err = await resp.json().catch(() => ({}));
        throw new Error(err.detail || "Failed to upload form");
      }
      const data = await resp.json();

      setSessionId(data.session_id);
      setTargetFormName(data.display_name || data.filename);
      setTotalPages(data.total_pages);
      if (data.schema_source) {
        setSchemaSource(data.schema_source);
      }
      if (data.required_docs && data.required_docs.length > 0) {
        setRequiredDocs(
          data.required_docs.map((d: any) => ({
            doc_type: d.doc_type,
            display_name: d.display_name || d.doc_type,
            reason: d.reason || "Required supporting document for form processing.",
            optional: false,
            uploaded: false,
          }))
        );
      }
      fetchHistory();
    } catch (err: any) {
      setErrorMsg(err.message || "Failed to upload form");
    }
  };

  // 2. Upload Supporting Document
  const handleDocUpload = async (docType: string, file: File) => {
    if (!sessionId) {
      setErrorMsg("Please upload the target form first to start a session.");
      return;
    }
    setErrorMsg(null);
    try {
      const formData = new FormData();
      formData.append("file", file);
      formData.append("doc_type", docType);
      const authHeaders = await buildAuthHeaders();

      const resp = await fetch(`${API_BASE}/upload/${sessionId}/document`, {
        method: "POST",
        headers: authHeaders,
        body: formData,
      });

      if (resp.status === 401) {
        setAuthToken(null);
        setAuthUser(null);
        sessionStorage.removeItem("auth_token");
        sessionStorage.removeItem("auth_user");
        setIsAuthOpen(true);
        throw new Error("Session expired — please sign in again to upload supporting documents.");
      }
      if (!resp.ok) {
        const err = await resp.json().catch(() => ({}));
        throw new Error(err.detail || "Failed to upload document");
      }

      setRequiredDocs((prev) =>
        prev.map((d) =>
          d.doc_type === docType
            ? { ...d, uploaded: true, filename: file.name }
            : d
        )
      );
      fetchVault();
    } catch (err: any) {
      setErrorMsg(err.message || "Failed to upload supporting document");
    }
  };

  const applyProcessPayload = (data: any) => {
    setRouteHistory(data.route_history || []);
    setSchemaSource(data.schema_source || "unknown");
    setReviewFlags(data.human_review_flags || []);
    if (data.extracted_fields) {
      setExtractedFields(data.extracted_fields);
    }
    if (data.manifest) {
      setManifestEntries(data.manifest);
    }
    if (data.output_pdf_url) {
      setOutputPdfUrl(resolveApiUrl(data.output_pdf_url));
    }
    if (data.manifest_url) {
      setManifestUrl(resolveApiUrl(data.manifest_url));
    }
    fetchHistory();
    fetchVault();
  };

  // 3. Trigger LangGraph Process via real async job polling (with /process/run fallback)
  const handleRunProcess = async () => {
    if (!sessionId) return;
    setIsProcessing(true);
    setCurrentAgentPhase("Submitting job to backend orchestrator...");
    setErrorMsg(null);

    try {
      const authHeaders = await buildAuthHeaders();
      const submitResp = await fetch(`${API_BASE}/jobs/submit`, {
        method: "POST",
        headers: { "Content-Type": "application/json", ...authHeaders },
        body: JSON.stringify({ session_id: sessionId, stub_mode: false }),
      });

      if (submitResp.status === 401) {
        setAuthToken(null);
        setAuthUser(null);
        sessionStorage.removeItem("auth_token");
        sessionStorage.removeItem("auth_user");
        setIsAuthOpen(true);
        throw new Error("Session expired — please sign in again before running form processing.");
      }

      if (submitResp.ok) {
        const jobInfo = await submitResp.json();
        const jobId = jobInfo.job_id;
        setCurrentAgentPhase("Queued...");
        let finished = false;
        while (!finished) {
          await new Promise((r) => setTimeout(r, 800));
          const stResp = await fetch(`${API_BASE}/jobs/status/${jobId}`, { headers: authHeaders });
          if (!stResp.ok) throw new Error("Failed to poll job status");
          const stData = await stResp.json();
          setCurrentAgentPhase(stData.progress_note || `Status: ${stData.status}`);
          if (stData.status === "error") {
            throw new Error(stData.error_detail || "Background job failed");
          }
          if (stData.status === "done") {
            finished = true;
            const resResp = await fetch(`${API_BASE}/jobs/result/${jobId}`, { headers: authHeaders });
            if (!resResp.ok) throw new Error("Failed to retrieve completed job result");
            const resData = await resResp.json();
            applyProcessPayload(resData);
          }
        }
        return;
      }

      // Direct /process/run fallback if /jobs/submit is unavailable
      setCurrentAgentPhase("Running backend pipeline...");
      const resp = await fetch(`${API_BASE}/process/run`, {
        method: "POST",
        headers: { "Content-Type": "application/json", ...authHeaders },
        body: JSON.stringify({ session_id: sessionId, stub_mode: false }),
      });
      if (!resp.ok) throw new Error("Process run failed");
      const data = await resp.json();
      applyProcessPayload(data);
    } catch (err: any) {
      setErrorMsg(err.message || "Execution error during form filling");
    } finally {
      setIsProcessing(false);
      setCurrentAgentPhase(null);
    }
  };

  // Helper: authenticated file download (browsers can't send headers on <a href>)
  const downloadAuthFile = async (url: string, filename: string) => {
    try {
      const authHeaders = await buildAuthHeaders();
      const resp = await fetch(url, { headers: authHeaders });
      if (!resp.ok) throw new Error(`Download failed: ${resp.status} ${resp.statusText}`);
      const blob = await resp.blob();
      const blobUrl = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = blobUrl;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      setTimeout(() => { URL.revokeObjectURL(blobUrl); document.body.removeChild(a); }, 1000);
    } catch (err: any) {
      setErrorMsg(err.message || "Download failed");
    }
  };

  // 4. Resolve Human Review
  const handleResolveReview = async (corrections: Record<string, string>) => {
    if (!sessionId) return;
    setIsProcessing(true);
    try {
      const authHeaders = await buildAuthHeaders();
      const resp = await fetch(`${API_BASE}/review/resume`, {
        method: "POST",
        headers: { "Content-Type": "application/json", ...authHeaders },
        body: JSON.stringify({ session_id: sessionId, corrections }),
      });

      if (!resp.ok) throw new Error("Resume failed");
      const data = await resp.json();

      setRouteHistory(data.route_history || []);
      setReviewFlags(data.human_review_flags || []);
      if (data.output_pdf_url) {
        setOutputPdfUrl(resolveApiUrl(data.output_pdf_url));
      }
      fetchHistory();
    } catch (err: any) {
      setErrorMsg(err.message || "Failed to resume after review");
    } finally {
      setIsProcessing(false);
    }
  };

  if (viewMode === "mobile") {
    return (
      <MobileAstraApp
        apiBase={API_BASE}
        language={i18n.language || "en"}
        sessionId={sessionId}
        targetFormName={targetFormName}
        totalPages={totalPages}
        schemaSource={schemaSource}
        requiredDocs={requiredDocs}
        routeHistory={routeHistory}
        reviewFlags={reviewFlags}
        extractedFields={extractedFields}
        outputPdfUrl={outputPdfUrl}
        manifestUrl={manifestUrl}
        isProcessing={isProcessing}
        currentPhase={currentAgentPhase}
        executionMode={executionMode}
        errorMsg={errorMsg}
        authUser={authUser}
        vaultDocs={vaultDocs}
        vaultProfile={vaultProfile}
        vaultForms={vaultForms}
        buildAuthHeaders={buildAuthHeaders}
        onSwitchToDesktop={() => setViewMode("desktop")}
        onDismissError={() => setErrorMsg(null)}
        onFormUpload={handleFormUpload}
        onDocUpload={handleDocUpload}
        onChangeMode={setExecutionMode}
        onRunProcess={() => {
          handleRunProcess().finally(() => setAuditRefreshKey((k) => k + 1));
        }}
        onResolveReview={handleResolveReview}
        onDownloadFile={downloadAuthFile}
        onAttachVaultDoc={handleAttachVaultDoc}
        onDeleteVaultDoc={handleDeleteVaultDoc}
        onDeleteProfileField={handleDeleteProfileField}
        onOpenSession={(sid, ftype) => {
          setSessionId(sid);
          setTargetFormName(ftype);
          setAuditRefreshKey((k) => k + 1);
        }}
        onAuthSuccess={(token, uname) => {
          setAuthToken(token);
          setAuthUser(uname);
          sessionStorage.setItem("auth_token", token);
          sessionStorage.setItem("auth_user", uname);
          setErrorMsg(null);
        }}
        onLogout={handleLogout}
        onAssistFilled={(res) => {
          setOutputPdfUrl(res.output_pdf_url);
          setManifestUrl(res.manifest_url);
          setManifestEntries(res.manifest);
          setExtractedFields(res.extracted_fields);
          setRouteHistory(res.route_history);
          setReviewFlags([]);
          setAuditRefreshKey((k) => k + 1);
          fetchHistory();
          fetchVault();
        }}
      />
    );
  }

  return (
    <div className="h-screen max-h-screen flex flex-col astra-grid-bg text-slate-100 overflow-hidden font-sans select-none">
      {/* Ambient floating holographic orbs */}
      <div className="astra-orb w-80 h-80 bg-cyan-500 -top-24 -left-24" />
      <div className="astra-orb w-96 h-96 bg-indigo-600 -bottom-32 -right-24" style={{ animationDelay: "-6s" }} />
      {/* Header */}
      <header className="relative bg-slate-950/85 backdrop-blur-md border-b border-cyan-500/25 shrink-0 z-30 h-12">
        <div className="max-w-7xl mx-auto px-4 h-full flex items-center justify-between gap-2">
          <div className="flex items-center gap-2.5 min-w-0">
            <AstraLogo size={34} animated={isProcessing} />
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <h1 className="text-sm font-bold text-slate-100 leading-none truncate">
                  {t("app_title")}
                </h1>
                <span className="hidden md:inline-block text-[9px] font-mono px-1.5 py-0.5 rounded bg-cyan-500/15 border border-cyan-400/40 text-cyan-300 tracking-wider">
                  ASTRA v6
                </span>
              </div>
              <p className="text-[10px] text-slate-400 leading-none mt-0.5 truncate font-mono">
                {t("app_subtitle")}
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2 shrink-0">
            {/* Language Switcher */}
            <div className="flex items-center bg-slate-900/90 rounded-md p-0.5 border border-slate-700/80 text-[11px]">
              <button
                type="button"
                data-testid="lang-switch-en"
                onClick={() => changeLanguage("en")}
                className={`px-2 py-0.5 rounded font-semibold transition-all ${
                  i18n.language === "en" || (!i18n.language?.startsWith("hi") && !i18n.language?.startsWith("mr"))
                    ? "bg-cyan-500/20 text-cyan-300 border border-cyan-400/40"
                    : "text-slate-400 hover:text-slate-200"
                }`}
              >
                EN
              </button>
              <button
                type="button"
                data-testid="lang-switch-hi"
                onClick={() => changeLanguage("hi")}
                className={`px-2 py-0.5 rounded font-semibold transition-all ${
                  i18n.language && i18n.language.startsWith("hi")
                    ? "bg-cyan-500/20 text-cyan-300 border border-cyan-400/40"
                    : "text-slate-400 hover:text-slate-200"
                }`}
              >
                हिन्दी
              </button>
              <button
                type="button"
                data-testid="lang-switch-mr"
                onClick={() => changeLanguage("mr")}
                className={`px-2 py-0.5 rounded font-semibold transition-all ${
                  i18n.language && i18n.language.startsWith("mr")
                    ? "bg-cyan-500/20 text-cyan-300 border border-cyan-400/40"
                    : "text-slate-400 hover:text-slate-200"
                }`}
              >
                मराठी
              </button>
            </div>

            {authUser ? (
              <button
                type="button"
                onClick={handleLogout}
                className="px-2 py-1 rounded-md border border-slate-700 bg-slate-900/90 hover:border-cyan-400/50 text-[11px] font-mono text-slate-200"
                title="Sign out"
              >
                {authUser} • Sign out
              </button>
            ) : (
              <button
                type="button"
                onClick={() => setIsAuthOpen((v) => !v)}
                className="px-2.5 py-1 rounded-md border border-cyan-400/40 bg-cyan-500/15 hover:bg-cyan-500/25 text-[11px] font-semibold text-cyan-300"
              >
                Sign In
              </button>
            )}

            {sessionId && (
              <button
                type="button"
                data-testid="open-layout-preview-btn"
                onClick={() => setIsPreviewOpen(true)}
                className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md border border-indigo-400/40 bg-indigo-500/15 hover:bg-indigo-500/25 text-indigo-200 text-xs font-semibold transition-colors"
              >
                <span>◫</span> {t("preview_layout")}
              </button>
            )}
            <button
              type="button"
              data-testid="switch-to-mobile-btn"
              onClick={() => setViewMode("mobile")}
              className="px-2 py-1 rounded-md border border-cyan-400/40 bg-cyan-500/15 hover:bg-cyan-500/25 text-[11px] font-mono text-cyan-200"
              title="Open dedicated 9:16 mobile view"
            >
              Mobile 9:16
            </button>
            <SchemaSourceBadge schemaSource={schemaSource} />
          </div>
        </div>
      </header>

      {/* Main Container: Full remaining viewport height without outer page scroll */}
      <main className="relative z-10 flex-1 min-h-0 max-w-7xl w-full mx-auto px-3 sm:px-4 lg:px-6 py-2 flex flex-col overflow-hidden">
        {/* Kid-friendly futuristic 4-step guide */}
        <SimpleStepGuide
          hasForm={Boolean(sessionId)}
          uploadedDocsCount={requiredDocs.filter((d) => d.uploaded).length}
          isProcessing={isProcessing}
          hasReview={reviewFlags.length > 0}
          hasOutput={Boolean(outputPdfUrl)}
        />

        {/* Live Autonomous Agent Pipeline HUD */}
        <AstraPipelineHUD
          routeHistory={routeHistory}
          isProcessing={isProcessing}
          currentPhase={currentAgentPhase}
          executionMode={executionMode}
          extractedCount={Object.keys(extractedFields).length}
          reviewCount={reviewFlags.length}
        />

        {isAuthOpen && !authToken && (
          <form onSubmit={handleAuthSubmit} className="mb-2 p-2.5 rounded-lg astra-panel border border-cyan-400/40 shrink-0 flex flex-wrap items-center gap-2">
            <span className="text-xs font-semibold font-mono text-cyan-300">{authMode === "login" ? "Sign In:" : "Register:"}</span>
            <input
              type="text"
              value={loginUsername}
              onChange={(e) => setLoginUsername(e.target.value)}
              placeholder="Username"
              className="text-xs px-2 py-1 bg-slate-900/90 text-slate-100 border border-slate-600 rounded focus:outline-none focus:border-cyan-400"
            />
            <input
              type="password"
              value={loginPassword}
              onChange={(e) => setLoginPassword(e.target.value)}
              placeholder="Password (min 6 chars)"
              className="text-xs px-2 py-1 bg-slate-900/90 text-slate-100 border border-slate-600 rounded focus:outline-none focus:border-cyan-400"
            />
            <button type="submit" className="px-3 py-1 bg-cyan-500 hover:bg-cyan-400 text-slate-950 text-xs font-bold rounded transition-colors">
              {authMode === "login" ? "Login" : "Create Account"}
            </button>
            <button
              type="button"
              onClick={() => setAuthMode(authMode === "login" ? "register" : "login")}
              className="text-xs text-cyan-300 underline"
            >
              {authMode === "login" ? "Need an account? Register" : "Have an account? Sign In"}
            </button>
            <div className="h-4 w-px bg-slate-700 mx-1 hidden sm:block" />
            <GoogleSignInButton
              apiBase={API_BASE}
              onSuccess={({ access_token, username }) => {
                setAuthToken(access_token);
                setAuthUser(username);
                sessionStorage.setItem("auth_token", access_token);
                sessionStorage.setItem("auth_user", username);
                setIsAuthOpen(false);
                setErrorMsg(null);
              }}
              onError={(msg) => setErrorMsg(msg)}
            />
          </form>
        )}
        {errorMsg && (
          <div className="mb-2 p-2 rounded-lg bg-red-950/70 border border-red-500/40 text-red-200 text-xs shrink-0 flex items-center justify-between font-mono">
            <span>{errorMsg}</span>
            <button onClick={() => setErrorMsg(null)} className="font-bold ml-2 text-red-300 hover:text-white">×</button>
          </div>
        )}

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-3 flex-1 min-h-0 h-full overflow-hidden">
          {/* Left Column: Form & Docs Upload (Fits vertically) */}
          <div className="lg:col-span-7 flex flex-col min-h-0 h-full gap-2 overflow-hidden">
            <UploadFlow
              onFormUploaded={handleFormUpload}
              uploadedFormName={targetFormName || undefined}
              totalPages={totalPages}
            />

            <ChecklistWithReasons
              docs={requiredDocs}
              onUploadDoc={handleDocUpload}
              disabled={!sessionId || isProcessing}
            />

            <div className="shrink-0 space-y-1.5 pt-0.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="inline-flex rounded-lg border border-slate-700/80 bg-slate-900/90 p-0.5 text-[11px] font-mono">
                  <button
                    type="button"
                    onClick={() => setExecutionMode("offline")}
                    className={`px-2.5 py-1 rounded-md font-semibold transition-all ${
                      executionMode === "offline"
                        ? "bg-cyan-500/20 text-cyan-300 border border-cyan-400/40"
                        : "text-slate-400 hover:text-slate-200"
                    }`}
                  >
                    Offline PDF / Image
                  </button>
                  <button
                    type="button"
                    onClick={() => setExecutionMode("online")}
                    className={`px-2.5 py-1 rounded-md font-semibold transition-all ${
                      executionMode === "online"
                        ? "bg-indigo-500/25 text-indigo-200 border border-indigo-400/40"
                        : "text-slate-400 hover:text-slate-200"
                    }`}
                  >
                    Online Website (Playwright)
                  </button>
                  <button
                    type="button"
                    data-testid="mode-full-assist"
                    onClick={() => setExecutionMode("assist")}
                    className={`px-2.5 py-1 rounded-md font-semibold transition-all ${
                      executionMode === "assist"
                        ? "bg-emerald-500/25 text-emerald-200 border border-emerald-400/45"
                        : "text-slate-400 hover:text-slate-200"
                    }`}
                  >
                    Full Voice Assistant
                  </button>
                </div>
                <button
                  onClick={() => {
                    handleRunProcess().finally(() => setAuditRefreshKey((k) => k + 1));
                  }}
                  disabled={!sessionId || isProcessing}
                  className="astra-btn-cyber w-full sm:w-auto px-5 py-2 text-slate-950 font-bold text-xs rounded-lg disabled:opacity-40 flex items-center justify-center gap-2 cursor-pointer"
                >
                  {isProcessing ? (
                    <>
                      <svg className="animate-spin h-3.5 w-3.5 text-slate-950" viewBox="0 0 24 24" fill="none">
                        <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                        <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z"></path>
                      </svg>
                      {t("running_orchestrator")}
                    </>
                  ) : (
                    t("run_button")
                  )}
                </button>
              </div>

              {/* Live agent phase status indicator */}
              {isProcessing && currentAgentPhase && (
                <div className="bg-cyan-950/60 border border-cyan-400/40 rounded-lg p-2 flex items-center gap-2.5">
                  <div className="h-2 w-2 rounded-full bg-cyan-400 animate-ping shrink-0"></div>
                  <p className="text-[11px] font-semibold text-cyan-200 font-mono truncate">
                    {currentAgentPhase}
                  </p>
                </div>
              )}
            </div>
          </div>

          {/* Right Column: Live Telemetry, Review Screen & Output (Scrollable column) */}
          <div className="lg:col-span-5 flex flex-col min-h-0 h-full gap-2.5 overflow-y-auto pr-1">
            {executionMode === "assist" && (
              <FullAssistanceMode
                sessionId={sessionId}
                apiBase={API_BASE}
                buildAuthHeaders={buildAuthHeaders}
                onFilled={(res) => {
                  setOutputPdfUrl(res.output_pdf_url);
                  setManifestUrl(res.manifest_url);
                  setManifestEntries(res.manifest);
                  setExtractedFields(res.extracted_fields);
                  setRouteHistory(res.route_history);
                  setReviewFlags([]);
                  setAuditRefreshKey((k) => k + 1);
                  fetchHistory();
                }}
              />
            )}
            {executionMode === "online" && (
              <OnlineFormPanel
                sessionId={sessionId}
                apiBase={API_BASE}
                buildAuthHeaders={buildAuthHeaders}
                extractedFields={extractedFields}
              />
            )}
            {/* Review Screen if active flags */}
            {reviewFlags.length > 0 && (
              <ReviewScreen
                flags={reviewFlags}
                schemaSource={schemaSource}
                onResolve={handleResolveReview}
                isResuming={isProcessing}
              />
            )}

            {/* Output Download Box */}
            {outputPdfUrl && (
              <div className="bg-emerald-950/50 backdrop-blur-md rounded-xl border border-emerald-400/40 p-3.5 shadow-[0_0_20px_-6px_rgba(16,185,129,0.5)] shrink-0">
                <div className="flex items-center gap-2.5 mb-2">
                  <div className="h-6 w-6 rounded-full bg-emerald-500/20 border border-emerald-400/50 flex items-center justify-center text-emerald-300 font-bold text-xs shrink-0">
                    ✓
                  </div>
                  <div>
                    <h3 className="font-bold text-xs text-emerald-200 leading-tight font-mono">{t("success_title")}</h3>
                    <p className="text-[10px] text-emerald-300/80 leading-tight">{t("success_subtitle")}</p>
                  </div>
                </div>
                <div className="flex gap-2 mt-2.5">
                  <button
                    type="button"
                    onClick={() => downloadAuthFile(outputPdfUrl, `filled_form_${sessionId?.slice(0, 8)}.pdf`)}
                    className="flex-1 text-center py-1.5 px-3 bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-bold text-xs rounded-lg transition-colors"
                  >
                    {t("download_pdf")}
                  </button>
                  {manifestUrl && (
                    <button
                      type="button"
                      onClick={() => downloadAuthFile(manifestUrl, `manifest_${sessionId?.slice(0, 8)}.json`)}
                      className="text-center py-1.5 px-3 bg-slate-900/90 border border-emerald-400/40 hover:bg-emerald-950 text-emerald-300 font-semibold text-xs rounded-lg transition-colors"
                    >
                      {t("view_manifest")}
                    </button>
                  )}
                </div>
              </div>
            )}

            {/* Extracted Information Telemetry Matrix */}
            {Object.keys(extractedFields).length > 0 && (
              <div className="astra-panel rounded-xl p-3 shrink-0">
                <div className="flex items-center justify-between mb-1.5">
                  <h3 className="text-xs font-bold text-cyan-200 font-mono">
                    Extracted Information ({Object.keys(extractedFields).length})
                  </h3>
                  <span className="text-[9px] font-mono text-emerald-300 bg-emerald-500/15 border border-emerald-400/30 px-1.5 py-0.5 rounded">
                    LIVE STREAM
                  </span>
                </div>
                <div className="max-h-36 overflow-y-auto grid grid-cols-2 gap-1 text-[10px] font-mono">
                  {Object.entries(extractedFields).map(([k, v]) => (
                    <div key={k} className="truncate bg-slate-900/80 px-1.5 py-1 rounded border border-slate-700/70 hover:border-cyan-400/40 transition-colors">
                      <span className="font-semibold text-cyan-400">{k}:</span>{" "}
                      <span className="text-slate-100">{String(v)}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Confidence Visualization & Manifest Audit */}
            {manifestEntries.length > 0 && (
              <ConfidenceSummary entries={manifestEntries} />
            )}

            {/* Processing History */}
            <UserVaultPanel
              documents={vaultDocs}
              profileFields={vaultProfile}
              filledForms={vaultForms}
              activeSessionId={sessionId}
              onAttachDoc={handleAttachVaultDoc}
              onDeleteDoc={handleDeleteVaultDoc}
              onDeleteProfileField={handleDeleteProfileField}
              onDownloadPdf={downloadAuthFile}
              onOpenSession={(sid, ftype) => {
                setSessionId(sid);
                setTargetFormName(ftype);
                setAuditRefreshKey((k) => k + 1);
              }}
            />

            {historySessions.length > 0 && (
              <div className="astra-panel rounded-xl p-3 shrink-0">
                <h3 className="text-xs font-bold text-slate-100 mb-1.5 font-mono">Recent Sessions</h3>
                <div className="max-h-24 overflow-y-auto space-y-1 text-[10px] font-mono">
                  {historySessions.slice(0, 5).map((s: any) => (
                    <div
                      key={s.session_id}
                      className="w-full flex items-center justify-between px-2 py-1 rounded bg-slate-900/75 hover:bg-cyan-950/50 border border-slate-700/60 gap-1"
                    >
                      <button
                        type="button"
                        onClick={() => { setSessionId(s.session_id); setTargetFormName(s.form_type || s.session_id.slice(0, 8)); setAuditRefreshKey((k) => k + 1); }}
                        className="flex-1 text-left flex items-center justify-between truncate text-slate-200"
                      >
                        <span className="truncate">{s.form_type || s.session_id.slice(0, 8)}</span>
                        <span className="text-cyan-400 ml-1">{s.status}</span>
                      </button>
                      <button
                        type="button"
                        onClick={() => handleDeleteSession(s.session_id)}
                        title="Delete application"
                        className="text-slate-500 hover:text-red-400 font-bold px-1"
                      >
                        ×
                      </button>
                    </div>
                  ))}
                </div>
              </div>
            )}

            <AuditTrailPanel
              sessionId={sessionId}
              apiBase={API_BASE}
              buildAuthHeaders={buildAuthHeaders}
              refreshKey={auditRefreshKey}
            />

            {/* Dynamic Route History Tracker */}
            <div className="astra-panel rounded-xl p-3">
              <h3 className="text-xs font-bold text-cyan-200 mb-2 flex items-center justify-between font-mono">
                <span>{t("route_history_title")}</span>
                <span className="text-[10px] font-normal text-slate-400">
                  {routeHistory.length} {t("nodes_executed")}
                </span>
              </h3>
              {routeHistory.length === 0 ? (
                <p className="text-[11px] text-slate-500 italic font-mono">
                  Run the pipeline to observe dynamic node routing decisions in real time.
                </p>
              ) : (
                <ol className="relative border-l border-cyan-500/40 ml-2 space-y-1.5 max-h-40 overflow-y-auto pr-1">
                  {routeHistory.map((node, i) => (
                    <li key={i} className="ml-3.5">
                      <div className="absolute -left-1 mt-1.5 h-2 w-2 rounded-full border border-slate-950 bg-cyan-400 shadow-[0_0_8px_rgba(34,211,238,0.8)]"></div>
                      <span className="text-[11px] font-semibold text-slate-200 font-mono">
                        {node}
                      </span>
                    </li>
                  ))}
                </ol>
              )}
            </div>
          </div>
        </div>
      </main>

      {/* Form Layout Annotated Preview Modal */}
      {sessionId && (
        <FormLayoutPreviewModal
          sessionId={sessionId}
          isOpen={isPreviewOpen}
          onClose={() => setIsPreviewOpen(false)}
          totalPages={totalPages}
          authToken={authToken}
        />
      )}
    </div>
  );
};

export default App;
