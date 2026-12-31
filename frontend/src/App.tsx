import React, { useState, useEffect, useCallback } from "react";
import { UploadFlow } from "./components/UploadFlow";
import { ChecklistWithReasons, RequiredDocItem } from "./components/ChecklistWithReasons";
import { ReviewScreen, ReviewFlagItem } from "./components/ReviewScreen";
import { ConfidenceSummary, ManifestEntryItem } from "./components/ConfidenceSummary";
import { FormLayoutPreviewModal } from "./components/FormLayoutPreviewModal";
import { OnlineFormPanel } from "./components/OnlineFormPanel";
import { AuditTrailPanel } from "./components/AuditTrailPanel";
import { AstraPipelineHUD } from "./components/AstraPipelineHUD";
import { GoogleSignInButton } from "./components/GoogleSignInButton";
import { AstraLogo } from "./components/AstraLogo";
import { SimpleStepGuide, PipelineStatus } from "./components/SimpleStepGuide";
import { FullAssistanceMode } from "./components/FullAssistanceMode";
import { UserVaultPanel, VaultDocument, VaultFilledForm } from "./components/UserVaultPanel";
import { MobileAstraApp } from "./components/MobileAstraApp";
import { SupportedFormsModal } from "./components/SupportedFormsModal";
import { API_BASE, resolveApiUrl } from "./config";
import { useTranslation } from "react-i18next";
import { changeLanguage } from "./i18n";

type NavSection = "dashboard" | "new" | "documents" | "history" | "voice" | "settings";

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

const NAV_ITEMS: { id: NavSection; label: string }[] = [
  { id: "new", label: "New Application" },
  { id: "dashboard", label: "Dashboard" },
  { id: "documents", label: "My Documents" },
  { id: "history", label: "Application History" },
  { id: "voice", label: "Voice Assistant" },
  { id: "settings", label: "Settings" },
];

const App: React.FC = () => {
  const { t, i18n } = useTranslation();
  const [activeNav, setActiveNav] = useState<NavSection>("new");
  const [mobileMenuOpen, setMobileMenuOpen] = useState<boolean>(false);

  const [sessionId, setSessionId] = useState<string | null>(() => sessionStorage.getItem("form_session_id"));
  const [targetFormName, setTargetFormName] = useState<string | null>(() => sessionStorage.getItem("target_form_name"));
  const [totalPages, setTotalPages] = useState<number>(() => {
    const p = sessionStorage.getItem("total_pages");
    return p ? parseInt(p, 10) : 0;
  });
  const [schemaSource, setSchemaSource] = useState<string>(() => sessionStorage.getItem("schema_source") || "unknown");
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
  const [isUploadingForm, setIsUploadingForm] = useState<boolean>(false);
  const [pipelineStatus, setPipelineStatus] = useState<PipelineStatus>("idle");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [authToken, setAuthToken] = useState<string | null>(() =>
    typeof window !== "undefined" ? sessionStorage.getItem("auth_token") : null
  );
  const [authUser, setAuthUser] = useState<string | null>(() =>
    typeof window !== "undefined" ? sessionStorage.getItem("auth_user") : null
  );
  const [loginUsername, setLoginUsername] = useState<string>("");
  const [loginPassword, setLoginPassword] = useState<string>("");
  const [authMode, setAuthMode] = useState<"login" | "register">("login");
  const [isAuthOpen, setIsAuthOpen] = useState<boolean>(false);
  const [isPreviewOpen, setIsPreviewOpen] = useState<boolean>(false);
  const [isSupportedFormsOpen, setIsSupportedFormsOpen] = useState<boolean>(false);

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
    else sessionStorage.removeItem("form_session_id");
    if (targetFormName) sessionStorage.setItem("target_form_name", targetFormName);
    else sessionStorage.removeItem("target_form_name");
    if (totalPages) sessionStorage.setItem("total_pages", totalPages.toString());
    else sessionStorage.removeItem("total_pages");
    if (schemaSource) sessionStorage.setItem("schema_source", schemaSource);
    sessionStorage.setItem("required_docs", JSON.stringify(requiredDocs));
  }, [sessionId, targetFormName, totalPages, schemaSource, requiredDocs]);

  // Helper: clear stale workflow/extraction state to prevent cross-application contamination
  const clearWorkflowState = useCallback(() => {
    setReviewFlags([]);
    setRouteHistory([]);
    setManifestEntries([]);
    setExtractedFields({});
    setOutputPdfUrl(null);
    setManifestUrl(null);
    setCurrentAgentPhase(null);
    setPipelineStatus("idle");
    setErrorMsg(null);
  }, []);

  const resetActiveSession = useCallback(() => {
    clearWorkflowState();
    setSessionId(null);
    setTargetFormName(null);
    setTotalPages(0);
    setSchemaSource("unknown");
    setRequiredDocs(DEFAULT_DOCS);
  }, [clearWorkflowState]);

  const buildAuthHeaders = useCallback(async (): Promise<Record<string, string>> => {
    const token = authToken || (typeof window !== "undefined" ? sessionStorage.getItem("auth_token") : null);
    if (token) return { Authorization: `Bearer ${token}` };
    return {};
  }, [authToken]);

  const handleUnauthorized = useCallback((message: string) => {
    setAuthToken(null);
    setAuthUser(null);
    sessionStorage.removeItem("auth_token");
    sessionStorage.removeItem("auth_user");
    setIsAuthOpen(true);
    setErrorMsg(message);
  }, []);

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
    // Prevent previous user's documents/data from persisting in memory
    setHistorySessions([]);
    setVaultDocs([]);
    setVaultProfile({});
    setVaultForms([]);
    resetActiveSession();
  };

  const fetchHistory = useCallback(async () => {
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
  }, [buildAuthHeaders]);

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

  useEffect(() => {
    if (authToken) {
      fetchHistory();
      fetchVault();
    }
  }, [authToken, fetchHistory, fetchVault]);

  const handleDeleteSession = async (targetSid: string) => {
    if (!window.confirm("Delete this application session and its generated files?")) return;
    try {
      const headers = await buildAuthHeaders();
      const resp = await fetch(`${API_BASE}/applications/${targetSid}`, {
        method: "DELETE",
        headers,
      });
      if (resp.ok) {
        if (sessionId === targetSid) {
          resetActiveSession();
        }
        fetchHistory();
        fetchVault();
      }
    } catch {
      setErrorMsg("Failed to delete session.");
    }
  };

  const handleOpenSession = (sid: string, formTypeLabel: string) => {
    if (sid !== sessionId) {
      clearWorkflowState();
    }
    setSessionId(sid);
    setTargetFormName(formTypeLabel);
    setAuditRefreshKey((k) => k + 1);
    setActiveNav("new");
  };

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
      setActiveNav("new");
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
      setErrorMsg("Failed to delete saved document.");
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

  // 1. Upload Target Form
  const handleFormUpload = async (file: File) => {
    setErrorMsg(null);
    setIsUploadingForm(true);
    setPipelineStatus("uploading");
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
        setPipelineStatus("failed");
        handleUnauthorized("Session expired — please sign in again to upload a form.");
        return;
      }
      if (!resp.ok) {
        const err = await resp.json().catch(() => ({}));
        throw new Error(err.detail || "Failed to upload form");
      }
      const data = await resp.json();

      // Clear previous application's stale extracted data before binding the new session
      clearWorkflowState();
      setSessionId(data.session_id);
      setTargetFormName(data.display_name || data.filename);
      setTotalPages(data.total_pages);
      setSchemaSource(data.schema_source || "unknown");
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
      } else {
        setRequiredDocs(DEFAULT_DOCS);
      }
      setPipelineStatus("idle");
      fetchHistory();
    } catch (err: any) {
      setPipelineStatus("failed");
      setErrorMsg(err.message || "Failed to upload form");
    } finally {
      setIsUploadingForm(false);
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
        handleUnauthorized("Session expired — please sign in again to upload supporting documents.");
        return;
      }
      if (!resp.ok) {
        const err = await resp.json().catch(() => ({}));
        throw new Error(err.detail || "Failed to upload document");
      }

      setRequiredDocs((prev) =>
        prev.map((d) =>
          d.doc_type === docType
            ? { ...d, uploaded: true, filename: file.name, fileSize: file.size }
            : d
        )
      );
      fetchVault();
    } catch (err: any) {
      setErrorMsg(err.message || "Failed to upload supporting document");
    }
  };

  const handleRemoveAttachedDoc = (docType: string) => {
    setRequiredDocs((prev) =>
      prev.map((d) =>
        d.doc_type === docType
          ? { ...d, uploaded: false, filename: undefined, fileSize: undefined }
          : d
      )
    );
  };

  const applyProcessPayload = (data: any) => {
    const flags = data.human_review_flags || [];
    setRouteHistory(data.route_history || []);
    setSchemaSource(data.schema_source || "unknown");
    setReviewFlags(flags);
    if (data.extracted_fields) {
      setExtractedFields(data.extracted_fields);
    }
    if (data.manifest) {
      setManifestEntries(data.manifest);
    }
    if (data.output_pdf_url) {
      setOutputPdfUrl(resolveApiUrl(data.output_pdf_url));
    } else {
      setOutputPdfUrl(null);
    }
    if (data.manifest_url) {
      setManifestUrl(resolveApiUrl(data.manifest_url));
    } else {
      setManifestUrl(null);
    }
    setPipelineStatus(
      flags.length > 0 ? "review_required" : data.output_pdf_url ? "completed" : "idle"
    );
    fetchHistory();
    fetchVault();
  };

  // 3. Trigger LangGraph Process via real async job polling (with /process/run fallback)
  const handleRunProcess = async () => {
    if (!sessionId) return;
    setIsProcessing(true);
    setPipelineStatus("running");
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
        setPipelineStatus("failed");
        handleUnauthorized("Session expired — please sign in again before running form processing.");
        return;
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
      setPipelineStatus("failed");
      setErrorMsg(err.message || "Execution error during form filling");
    } finally {
      setIsProcessing(false);
      setCurrentAgentPhase(null);
      setAuditRefreshKey((k) => k + 1);
    }
  };

  // Helper: authenticated file download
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
      setTimeout(() => {
        URL.revokeObjectURL(blobUrl);
        document.body.removeChild(a);
      }, 1000);
    } catch (err: any) {
      setErrorMsg(err.message || "Download failed");
    }
  };

  // 4. Resolve Human Review
  const handleResolveReview = async (corrections: Record<string, string>) => {
    if (!sessionId) return;
    setIsProcessing(true);
    setPipelineStatus("running");
    setErrorMsg(null);
    try {
      const authHeaders = await buildAuthHeaders();
      const resp = await fetch(`${API_BASE}/review/resume`, {
        method: "POST",
        headers: { "Content-Type": "application/json", ...authHeaders },
        body: JSON.stringify({ session_id: sessionId, corrections }),
      });

      if (!resp.ok) throw new Error("Resume failed");
      const data = await resp.json();

      const remainingFlags = data.human_review_flags || [];
      setRouteHistory(data.route_history || []);
      setReviewFlags(remainingFlags);
      if (data.output_pdf_url) {
        setOutputPdfUrl(resolveApiUrl(data.output_pdf_url));
      }
      setPipelineStatus(
        remainingFlags.length > 0 ? "review_required" : data.output_pdf_url ? "completed" : "idle"
      );
      fetchHistory();
      setAuditRefreshKey((k) => k + 1);
    } catch (err: any) {
      setPipelineStatus("failed");
      setErrorMsg(err.message || "Failed to resume after review");
    } finally {
      setIsProcessing(false);
    }
  };

  // Inline edit / verify on extracted fields inside ConfidenceSummary
  const handleEditManifestField = (fieldName: string, newValue: string) => {
    setExtractedFields((prev) => ({ ...prev, [fieldName]: newValue }));
    setManifestEntries((prev) =>
      prev.map((e) =>
        e.field_name === fieldName
          ? { ...e, value: newValue, verified_by_user: true, needs_review: false }
          : e
      )
    );
  };

  const handleVerifyManifestField = (fieldName: string, verified: boolean) => {
    setManifestEntries((prev) =>
      prev.map((e) =>
        e.field_name === fieldName ? { ...e, verified_by_user: verified } : e
      )
    );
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
        onRunProcess={handleRunProcess}
        onResolveReview={handleResolveReview}
        onDownloadFile={downloadAuthFile}
        onAttachVaultDoc={handleAttachVaultDoc}
        onDeleteVaultDoc={handleDeleteVaultDoc}
        onDeleteProfileField={handleDeleteProfileField}
        onOpenSession={handleOpenSession}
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
          setPipelineStatus("completed");
          setAuditRefreshKey((k) => k + 1);
          fetchHistory();
          fetchVault();
        }}
      />
    );
  }

  const completedCount = historySessions.filter((s: any) => s.status === "completed").length;
  const reviewPendingCount = reviewFlags.length;

  return (
    <div className="min-h-screen flex flex-col bg-slate-50 text-slate-900">
      {/* Clean SaaS Header */}
      <header className="sticky top-0 z-30 h-14 bg-white border-b border-slate-200 px-4 flex items-center justify-between gap-3">
        <div className="flex items-center gap-3 min-w-0">
          <button
            type="button"
            data-testid="nav-menu-toggle-btn"
            onClick={() => setMobileMenuOpen((v) => !v)}
            aria-label="Toggle navigation menu"
            aria-expanded={mobileMenuOpen}
            className="p-2 rounded-lg border border-slate-200 text-slate-700 hover:bg-slate-100 hover:text-slate-900 transition-colors"
            title="Menu"
          >
            <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              {mobileMenuOpen ? (
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M6 18L18 6M6 6l12 12" />
              ) : (
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M4 6h16M4 12h16M4 18h16" />
              )}
            </svg>
          </button>
          <AstraLogo size={32} animated={isProcessing} />
          <div className="min-w-0">
            <h1 className="text-sm font-bold text-slate-900 leading-tight truncate">
              {t("app_title")}
            </h1>
            <p className="text-[11px] text-slate-500 leading-tight truncate hidden sm:block">
              {t("app_subtitle")}
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2 shrink-0">
          {/* Language Switcher */}
          <div className="flex items-center bg-slate-100 rounded-lg p-0.5 border border-slate-200 text-xs">
            <button
              type="button"
              data-testid="lang-switch-en"
              onClick={() => changeLanguage("en")}
              className={`px-1.5 sm:px-2 py-1 rounded-md font-medium transition-colors ${
                i18n.language === "en" || (!i18n.language?.startsWith("hi") && !i18n.language?.startsWith("mr"))
                  ? "bg-white text-slate-900 shadow-sm"
                  : "text-slate-600 hover:text-slate-900"
              }`}
            >
              EN
            </button>
            <button
              type="button"
              data-testid="lang-switch-hi"
              onClick={() => changeLanguage("hi")}
              className={`px-1.5 sm:px-2 py-1 rounded-md font-medium transition-colors ${
                i18n.language && i18n.language.startsWith("hi")
                  ? "bg-white text-slate-900 shadow-sm"
                  : "text-slate-600 hover:text-slate-900"
              }`}
            >
              <span className="sm:hidden">हि</span>
              <span className="hidden sm:inline">हिन्दी</span>
            </button>
            <button
              type="button"
              data-testid="lang-switch-mr"
              onClick={() => changeLanguage("mr")}
              className={`px-1.5 sm:px-2 py-1 rounded-md font-medium transition-colors ${
                i18n.language && i18n.language.startsWith("mr")
                  ? "bg-white text-slate-900 shadow-sm"
                  : "text-slate-600 hover:text-slate-900"
              }`}
            >
              <span className="sm:hidden">म</span>
              <span className="hidden sm:inline">मराठी</span>
            </button>
          </div>

          <button
            type="button"
            data-testid="open-supported-forms-btn"
            onClick={() => setIsSupportedFormsOpen(true)}
            className="inline-flex items-center gap-1 px-2 sm:px-2.5 py-1.5 rounded-lg border border-blue-200 bg-blue-50 hover:bg-blue-100 text-blue-700 text-xs font-medium shrink-0 whitespace-nowrap"
          >
            <span className="sm:hidden">Forms</span>
            <span className="hidden sm:inline">Supported Forms</span>
          </button>

          {sessionId && (
            <button
              type="button"
              data-testid="open-layout-preview-btn"
              onClick={() => setIsPreviewOpen(true)}
              className="hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-slate-700 text-xs font-medium"
            >
              {t("preview_layout")}
            </button>
          )}

          <button
            type="button"
            data-testid="switch-to-mobile-btn"
            onClick={() => setViewMode("mobile")}
            className="hidden md:inline-flex px-2.5 py-1.5 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-xs font-medium text-slate-700"
            title="Open dedicated 9:16 mobile view"
          >
            Mobile 9:16
          </button>

          {authUser ? (
            <button
              type="button"
              onClick={handleLogout}
              className="px-2 sm:px-2.5 py-1.5 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-xs font-medium text-slate-700 max-w-[110px] sm:max-w-[160px] truncate"
              title="Sign out"
            >
              {authUser} · Sign out
            </button>
          ) : (
            <button
              type="button"
              onClick={() => setIsAuthOpen((v) => !v)}
              className="px-2 sm:px-3 py-1.5 rounded-lg border border-slate-300 bg-white hover:bg-slate-50 text-xs font-medium text-slate-700 whitespace-nowrap"
              title="Sign in is optional — upload and fill forms directly, or sign in to save your vault."
            >
              <span className="sm:hidden">Sign In</span>
              <span className="hidden sm:inline">Sign In (Optional)</span>
            </button>
          )}
        </div>
      </header>

      {/* Body: Collapsible Left Drawer + Main Content */}
      <div className="flex-1 flex min-h-0 relative">
        {/* Backdrop overlay when menu drawer is open */}
        {mobileMenuOpen && (
          <div
            className="fixed inset-x-0 top-14 bottom-0 z-30 bg-slate-900/25 backdrop-blur-[1px]"
            onClick={() => setMobileMenuOpen(false)}
            aria-hidden="true"
          />
        )}

        {/* Left Navigation Drawer (opened via 3-bar icon) */}
        <aside
          data-testid="nav-drawer"
          className={`${
            mobileMenuOpen ? "fixed inset-y-14 left-0 z-40 flex shadow-xl" : "hidden"
          } w-64 shrink-0 flex-col bg-white border-r border-slate-200 p-3 gap-1`}
        >
          {NAV_ITEMS.map((item) => {
            const active = activeNav === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => {
                  setActiveNav(item.id);
                  if (item.id === "voice") setExecutionMode("assist");
                  setMobileMenuOpen(false);
                }}
                className={`w-full text-left px-3 py-2 rounded-lg text-sm font-medium transition-colors ${
                  active
                    ? "bg-blue-50 text-blue-700"
                    : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                }`}
              >
                {item.label}
              </button>
            );
          })}

          <div className="mt-auto pt-3 border-t border-slate-100 space-y-2 text-xs text-slate-500 px-2">
            <div className="flex items-center justify-between">
              <span>Status</span>
              <span
                className={`font-medium ${
                  pipelineStatus === "failed"
                    ? "text-red-600"
                    : pipelineStatus === "running"
                    ? "text-blue-600"
                    : pipelineStatus === "review_required"
                    ? "text-amber-700"
                    : pipelineStatus === "completed"
                    ? "text-emerald-700"
                    : "text-slate-700"
                }`}
              >
                {pipelineStatus.replace("_", " ")}
              </span>
            </div>
            <div className="flex items-center justify-between">
              <span>Saved Docs</span>
              <span className="font-medium text-slate-700">{vaultDocs.length}</span>
            </div>
          </div>
        </aside>

        {/* Main Workspace */}
        <main className="flex-1 min-w-0 p-4 lg:p-5 overflow-y-auto">
          <div className="max-w-7xl mx-auto space-y-4">
            {/* Inline Auth Drawer */}
            {isAuthOpen && !authToken && (
              <form
                onSubmit={handleAuthSubmit}
                className="p-3.5 rounded-xl bg-white border border-blue-200 shadow-sm flex flex-wrap items-center gap-2.5"
              >
                <span className="text-xs font-semibold text-slate-900">
                  {authMode === "login" ? "Sign In:" : "Create Account:"}
                </span>
                <input
                  type="text"
                  value={loginUsername}
                  onChange={(e) => setLoginUsername(e.target.value)}
                  placeholder="Username"
                  className="text-xs px-3 py-1.5 bg-white text-slate-900 border border-slate-300 rounded-lg focus:outline-none focus:border-blue-500"
                />
                <input
                  type="password"
                  value={loginPassword}
                  onChange={(e) => setLoginPassword(e.target.value)}
                  placeholder="Password (min 6 chars)"
                  className="text-xs px-3 py-1.5 bg-white text-slate-900 border border-slate-300 rounded-lg focus:outline-none focus:border-blue-500"
                />
                <button
                  type="submit"
                  className="px-3.5 py-1.5 bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold rounded-lg"
                >
                  {authMode === "login" ? "Login" : "Register"}
                </button>
                <button
                  type="button"
                  onClick={() => setAuthMode(authMode === "login" ? "register" : "login")}
                  className="text-xs text-blue-600 hover:underline"
                >
                  {authMode === "login" ? "Need an account?" : "Have an account?"}
                </button>
                <div className="h-4 w-px bg-slate-200 mx-1 hidden sm:block" />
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

            {/* Global Error Banner */}
            {errorMsg && (
              <div
                role="alert"
                className="p-3 rounded-xl bg-red-50 border border-red-200 text-red-800 text-xs flex items-center justify-between gap-3"
              >
                <span>{errorMsg}</span>
                <button
                  type="button"
                  onClick={() => setErrorMsg(null)}
                  className="font-bold text-red-600 hover:text-red-900 px-1"
                  aria-label="Dismiss error"
                >
                  ×
                </button>
              </div>
            )}

            {/* ── Dashboard View ── */}
            {activeNav === "dashboard" && (
              <div className="space-y-4">
                <div>
                  <h2 className="text-lg font-bold text-slate-900">Dashboard</h2>
                  <p className="text-xs text-slate-500">
                    Overview of your form applications, saved documents, and review items.
                  </p>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                  <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
                    <div className="text-xs text-slate-500">Completed Applications</div>
                    <div className="text-2xl font-bold text-slate-900 mt-1">{completedCount}</div>
                  </div>
                  <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
                    <div className="text-xs text-slate-500">Saved Vault Documents</div>
                    <div className="text-2xl font-bold text-slate-900 mt-1">{vaultDocs.length}</div>
                  </div>
                  <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
                    <div className="text-xs text-slate-500">Pending Review Flags</div>
                    <div className="text-2xl font-bold text-amber-700 mt-1">{reviewPendingCount}</div>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => setActiveNav("new")}
                  className="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-sm font-semibold"
                >
                  Start New Application
                </button>
              </div>
            )}

            {/* ── My Documents View ── */}
            {activeNav === "documents" && (
              <div className="space-y-4">
                <div>
                  <h2 className="text-lg font-bold text-slate-900">My Documents</h2>
                  <p className="text-xs text-slate-500">
                    Manage your saved documents, completed forms, and reusable profile fields.
                  </p>
                </div>
                <UserVaultPanel
                  documents={vaultDocs}
                  profileFields={vaultProfile}
                  filledForms={vaultForms}
                  activeSessionId={sessionId}
                  onAttachDoc={handleAttachVaultDoc}
                  onDeleteDoc={handleDeleteVaultDoc}
                  onDeleteProfileField={handleDeleteProfileField}
                  onDownloadPdf={downloadAuthFile}
                  onOpenSession={handleOpenSession}
                  showWhenEmpty
                />
              </div>
            )}

            {/* ── Application History View ── */}
            {activeNav === "history" && (
              <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm space-y-3">
                <div>
                  <h2 className="text-lg font-bold text-slate-900">Application History</h2>
                  <p className="text-xs text-slate-500">
                    Re-open or delete previous form-filling sessions.
                  </p>
                </div>
                {historySessions.length === 0 ? (
                  <p className="text-xs text-slate-500 py-6 text-center bg-slate-50 rounded-lg border border-dashed border-slate-200">
                    No applications yet. Upload a blank form under New Application to begin.
                  </p>
                ) : (
                  <div className="divide-y divide-slate-100 border border-slate-200 rounded-lg">
                    {historySessions.map((s: any) => (
                      <div key={s.session_id} className="px-3.5 py-2.5 flex items-center justify-between gap-2 text-xs">
                        <button
                          type="button"
                          onClick={() => handleOpenSession(s.session_id, s.form_type || s.session_id.slice(0, 8))}
                          className="flex-1 text-left font-medium text-slate-900 hover:text-blue-700 truncate"
                        >
                          {s.form_type || s.session_id.slice(0, 8)}
                        </button>
                        <span className="px-2 py-0.5 rounded-full text-[11px] bg-slate-100 text-slate-700 border border-slate-200">
                          {s.status}
                        </span>
                        <button
                          type="button"
                          onClick={() => handleDeleteSession(s.session_id)}
                          className="px-2 py-1 text-slate-400 hover:text-red-700 hover:bg-red-50 rounded"
                          title="Delete application"
                        >
                          Delete
                        </button>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {/* ── Settings View ── */}
            {activeNav === "settings" && (
              <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm space-y-4 max-w-2xl">
                <div>
                  <h2 className="text-lg font-bold text-slate-900">Settings</h2>
                  <p className="text-xs text-slate-500">
                    Manage active session data and account preferences. Language and Mobile View controls live in the top bar.
                  </p>
                </div>
                <div className="space-y-3 text-xs">
                  <div className="flex items-center justify-between py-2 border-b border-slate-100">
                    <div>
                      <div className="font-semibold text-slate-900">Active Session</div>
                      <div className="text-slate-500">
                        {sessionId ? `Session ${sessionId.slice(0, 8)} (${targetFormName || "custom form"})` : "No active form loaded"}
                      </div>
                    </div>
                    {sessionId && (
                      <button
                        type="button"
                        onClick={resetActiveSession}
                        className="px-3 py-1.5 rounded-lg border border-slate-300 bg-white hover:bg-slate-50 font-medium text-slate-700"
                      >
                        Reset Session
                      </button>
                    )}
                  </div>
                  <div className="flex items-center justify-between py-2">
                    <div>
                      <div className="font-semibold text-slate-900">Account Status</div>
                      <div className="text-slate-500">
                        {authUser ? `Signed in as ${authUser}` : "Using guest mode (sign-in is optional)."}
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            )}

            {/* ── Dedicated Voice Assistant View ── */}
            {activeNav === "voice" && (
              <div className="space-y-4 max-w-3xl">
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
                    setPipelineStatus("completed");
                    setAuditRefreshKey((k) => k + 1);
                    fetchHistory();
                    fetchVault();
                  }}
                />
              </div>
            )}

            {/* ── Primary 4-Step Workflow View ── */}
            {/* ── Primary Application Workspace (Separate Offline & Online Modes) ── */}
            {activeNav === "new" && (
              <div className="space-y-4">
                {/* Single Minimal Mode Switcher */}
                <div className="bg-white border border-slate-200 rounded-xl p-2 shadow-sm flex flex-wrap items-center justify-between gap-2">
                  <div className="inline-flex rounded-lg bg-slate-100 p-0.5 text-xs">
                    <button
                      type="button"
                      data-testid="mode-offline-btn"
                      onClick={() => setExecutionMode("offline")}
                      className={`px-4 py-1.5 rounded-md font-semibold transition-colors ${
                        executionMode === "offline"
                          ? "bg-white text-slate-900 shadow-sm"
                          : "text-slate-600 hover:text-slate-900"
                      }`}
                    >
                      Offline Form Filling
                    </button>
                    <button
                      type="button"
                      data-testid="mode-online-btn"
                      onClick={() => setExecutionMode("online")}
                      className={`px-4 py-1.5 rounded-md font-semibold transition-colors ${
                        executionMode === "online"
                          ? "bg-white text-slate-900 shadow-sm"
                          : "text-slate-600 hover:text-slate-900"
                      }`}
                    >
                      Online Form Filling
                    </button>
                  </div>
                  <span className="text-[11px] text-slate-500 px-2">
                    {executionMode === "offline"
                      ? "Upload any blank PDF or image form and supporting documents."
                      : "Inspect, preview, and fill authorized web forms via Playwright."}
                  </span>
                </div>

                {/* ── OFFLINE MODE ── */}
                {executionMode !== "online" && (
                  <>
                    <SimpleStepGuide
                      hasForm={Boolean(sessionId)}
                      uploadedDocsCount={requiredDocs.filter((d) => d.uploaded).length}
                      isProcessing={isProcessing}
                      hasReview={reviewFlags.length > 0}
                      hasOutput={Boolean(outputPdfUrl)}
                      pipelineStatus={pipelineStatus}
                    />

                    <AstraPipelineHUD
                      routeHistory={routeHistory}
                      isProcessing={isProcessing}
                      currentPhase={currentAgentPhase}
                      executionMode={executionMode}
                      extractedCount={Object.keys(extractedFields).length}
                      reviewCount={reviewFlags.length}
                      hasError={pipelineStatus === "failed"}
                      defaultExpanded={false}
                    />

                    <div className="grid grid-cols-1 xl:grid-cols-12 gap-4 items-start">
                      {/* Left Main Column */}
                      <div className="xl:col-span-7 space-y-4">
                        <UploadFlow
                          onFormUploaded={handleFormUpload}
                          isUploading={isUploadingForm}
                          uploadedFormName={targetFormName || undefined}
                          totalPages={totalPages}
                          onRemoveForm={resetActiveSession}
                        />

                        <ChecklistWithReasons
                          docs={requiredDocs}
                          onUploadDoc={handleDocUpload}
                          onRemoveDoc={handleRemoveAttachedDoc}
                          disabled={!sessionId || isProcessing}
                        />

                        {/* Primary Run Bar */}
                        <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm space-y-3">
                          <div className="flex flex-wrap items-center justify-between gap-3">
                            <span className="text-xs text-slate-600">
                              {sessionId
                                ? "Ready to extract data and fill your blank form."
                                : "Upload a blank form above to start."}
                            </span>
                            <button
                              type="button"
                              onClick={handleRunProcess}
                              disabled={!sessionId || isProcessing}
                              className="astra-btn-cyber w-full sm:w-auto px-5 py-2 font-semibold text-xs rounded-lg disabled:opacity-40 flex items-center justify-center gap-2 cursor-pointer"
                            >
                              {isProcessing ? (
                                <>
                                  <svg className="animate-spin h-3.5 w-3.5 text-white" viewBox="0 0 24 24" fill="none">
                                    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                                    <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z" />
                                  </svg>
                                  {t("running_orchestrator")}
                                </>
                              ) : (
                                t("run_button")
                              )}
                            </button>
                          </div>

                          {isProcessing && currentAgentPhase && (
                            <div className="bg-blue-50 border border-blue-200 rounded-lg px-3 py-2 flex items-center gap-2">
                              <div className="h-2 w-2 rounded-full bg-blue-600 animate-pulse shrink-0" />
                              <p className="text-xs font-medium text-blue-800 truncate">{currentAgentPhase}</p>
                            </div>
                          )}
                        </div>
                      </div>

                      {/* Right Contextual Review & Export Column */}
                      <div className="xl:col-span-5 space-y-4">
                        {reviewFlags.length > 0 && (
                          <ReviewScreen
                            flags={reviewFlags}
                            schemaSource={schemaSource}
                            onResolve={handleResolveReview}
                            isResuming={isProcessing}
                          />
                        )}

                        {outputPdfUrl && (
                          <div className="bg-emerald-50 border border-emerald-200 rounded-xl p-4 shadow-sm">
                            <div className="flex items-center gap-3 mb-3">
                              <div className="h-8 w-8 rounded-full bg-emerald-600 flex items-center justify-center text-white font-bold text-sm shrink-0">
                                ✓
                              </div>
                              <div>
                                <h3 className="font-semibold text-sm text-emerald-950 leading-tight">
                                  {t("success_title")}
                                </h3>
                                <p className="text-xs text-emerald-800 mt-0.5">{t("success_subtitle")}</p>
                              </div>
                            </div>
                            <div className="flex flex-wrap gap-2">
                              <button
                                type="button"
                                onClick={() => downloadAuthFile(outputPdfUrl, `filled_form_${sessionId?.slice(0, 8)}.pdf`)}
                                className="flex-1 text-center py-2 px-3 bg-emerald-600 hover:bg-emerald-700 text-white font-semibold text-xs rounded-lg transition-colors"
                              >
                                {t("download_pdf")}
                              </button>
                              {manifestUrl && (
                                <button
                                  type="button"
                                  onClick={() => downloadAuthFile(manifestUrl, `manifest_${sessionId?.slice(0, 8)}.json`)}
                                  className="text-center py-2 px-3 bg-white border border-emerald-300 hover:bg-emerald-100 text-emerald-800 font-medium text-xs rounded-lg transition-colors"
                                >
                                  {t("view_manifest")}
                                </button>
                              )}
                            </div>
                          </div>
                        )}

                        {manifestEntries.length > 0 && (
                          <ConfidenceSummary
                            entries={manifestEntries}
                            onEditField={handleEditManifestField}
                            onVerifyField={handleVerifyManifestField}
                          />
                        )}

                        {Object.keys(extractedFields).length > 0 && (
                          <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
                            <div className="flex items-center justify-between mb-2">
                              <h3 className="text-sm font-semibold text-slate-900">
                                Extracted Information ({Object.keys(extractedFields).length})
                              </h3>
                            </div>
                            <div className="max-h-40 overflow-y-auto grid grid-cols-1 sm:grid-cols-2 gap-1.5 text-xs">
                              {Object.entries(extractedFields).map(([k, v]) => (
                                <div
                                  key={k}
                                  className="truncate bg-slate-50 px-2.5 py-1.5 rounded-md border border-slate-200"
                                >
                                  <span className="font-medium text-slate-500">{k}:</span>{" "}
                                  <span className="text-slate-900 font-medium">{String(v)}</span>
                                </div>
                              ))}
                            </div>
                          </div>
                        )}

                        <UserVaultPanel
                          documents={vaultDocs}
                          profileFields={vaultProfile}
                          filledForms={vaultForms}
                          activeSessionId={sessionId}
                          onAttachDoc={handleAttachVaultDoc}
                          onDeleteDoc={handleDeleteVaultDoc}
                          onDeleteProfileField={handleDeleteProfileField}
                          onDownloadPdf={downloadAuthFile}
                          onOpenSession={handleOpenSession}
                        />

                    {historySessions.length > 0 && (
                      <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
                        <h3 className="text-sm font-semibold text-slate-900 mb-2">Recent Sessions</h3>
                        <div className="max-h-32 overflow-y-auto space-y-1.5 text-xs">
                          {historySessions.slice(0, 5).map((s: any) => (
                            <div
                              key={s.session_id}
                              className="flex items-center justify-between px-2.5 py-1.5 rounded-lg bg-slate-50 hover:bg-slate-100 border border-slate-200 gap-2"
                            >
                              <button
                                type="button"
                                onClick={() =>
                                  handleOpenSession(s.session_id, s.form_type || s.session_id.slice(0, 8))
                                }
                                className="flex-1 text-left flex items-center justify-between truncate text-slate-800"
                              >
                                <span className="truncate font-medium">
                                  {s.form_type || s.session_id.slice(0, 8)}
                                </span>
                                <span className="text-slate-500 text-[11px] ml-2">{s.status}</span>
                              </button>
                              <button
                                type="button"
                                onClick={() => handleDeleteSession(s.session_id)}
                                title="Delete application"
                                className="text-slate-400 hover:text-red-700 font-bold px-1"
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

                    {/* Route History Timeline */}
                    <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
                      <h3 className="text-sm font-semibold text-slate-900 mb-2 flex items-center justify-between">
                        <span>{t("route_history_title")}</span>
                        <span className="text-xs font-normal text-slate-500">
                          {routeHistory.length} {t("nodes_executed")}
                        </span>
                      </h3>
                      {routeHistory.length === 0 ? (
                        <p className="text-xs text-slate-500">
                          Run the pipeline to inspect the exact execution order of backend agents.
                        </p>
                      ) : (
                        <ol className="relative border-l border-blue-200 ml-2 space-y-1.5 max-h-44 overflow-y-auto pr-1">
                          {routeHistory.map((node, i) => (
                            <li key={i} className="ml-3.5">
                              <div className="absolute -left-1 mt-1.5 h-2 w-2 rounded-full bg-blue-600" />
                              <span className="text-xs font-medium text-slate-800">{node}</span>
                            </li>
                          ))}
                        </ol>
                      )}
                    </div>
                  </div>
                </div>
                  </>
                )}

                {/* ── ONLINE MODE (Dedicated Web Form Workspace) ── */}
                {executionMode === "online" && (
                  <div className="grid grid-cols-1 xl:grid-cols-12 gap-4 items-start">
                    <div className="xl:col-span-8 space-y-4">
                      <OnlineFormPanel
                        sessionId={sessionId}
                        apiBase={API_BASE}
                        buildAuthHeaders={buildAuthHeaders}
                        extractedFields={extractedFields}
                      />
                    </div>
                    <div className="xl:col-span-4 space-y-4">
                      <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm space-y-2 text-xs text-slate-600">
                        <h3 className="text-sm font-semibold text-slate-900">How Online Mode Works</h3>
                        <ol className="list-decimal list-inside space-y-1">
                          <li>Paste an authorized portal URL (e.g., exam or application form).</li>
                          <li>Click <strong>Inspect</strong> to detect fields and auto-map your data.</li>
                          <li>Click <strong>Preview Fill</strong> to capture a screenshot without submitting.</li>
                          <li>Confirm declarations and approve final submission.</li>
                        </ol>
                      </div>

                      {Object.keys(extractedFields).length > 0 && (
                        <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
                          <h3 className="text-sm font-semibold text-slate-900 mb-2">
                            Active Profile Data ({Object.keys(extractedFields).length})
                          </h3>
                          <div className="max-h-48 overflow-y-auto space-y-1 text-xs">
                            {Object.entries(extractedFields).map(([k, v]) => (
                              <div key={k} className="truncate bg-slate-50 px-2.5 py-1 rounded border border-slate-200">
                                <span className="font-medium text-slate-500">{k}:</span>{" "}
                                <span className="text-slate-900">{String(v)}</span>
                              </div>
                            ))}
                          </div>
                        </div>
                      )}

                      <UserVaultPanel
                        documents={vaultDocs}
                        profileFields={vaultProfile}
                        filledForms={vaultForms}
                        activeSessionId={sessionId}
                        onAttachDoc={handleAttachVaultDoc}
                        onDeleteDoc={handleDeleteVaultDoc}
                        onDeleteProfileField={handleDeleteProfileField}
                        onDownloadPdf={downloadAuthFile}
                        onOpenSession={handleOpenSession}
                      />
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>
        </main>
      </div>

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

      <SupportedFormsModal
        isOpen={isSupportedFormsOpen}
        onClose={() => setIsSupportedFormsOpen(false)}
        apiBase={API_BASE}
      />
    </div>
  );
};

export default App;
