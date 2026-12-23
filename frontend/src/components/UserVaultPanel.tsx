import React, { useState } from "react";
import { resolveApiUrl } from "../config";

export interface VaultDocument {
  doc_id: string;
  doc_type: string;
  filename: string;
  total_pages: number;
  exists: boolean;
  created_at?: string | null;
  updated_at?: string | null;
}

export interface VaultFilledForm {
  session_id: string;
  form_type: string;
  status: string;
  total_pages: number;
  has_output_pdf: boolean;
  output_pdf_url?: string | null;
  manifest_url?: string | null;
  updated_at?: string | null;
}

interface UserVaultPanelProps {
  documents: VaultDocument[];
  profileFields: Record<string, any>;
  filledForms: VaultFilledForm[];
  activeSessionId: string | null;
  onAttachDoc: (doc: VaultDocument) => void;
  onDeleteDoc: (docId: string) => void;
  onDeleteProfileField: (fieldKey: string) => void;
  onDownloadPdf: (url: string, filename: string) => void;
  onOpenSession: (sessionId: string, formType: string) => void;
}

export const UserVaultPanel: React.FC<UserVaultPanelProps> = ({
  documents,
  profileFields,
  filledForms,
  activeSessionId,
  onAttachDoc,
  onDeleteDoc,
  onDeleteProfileField,
  onDownloadPdf,
  onOpenSession,
}) => {
  const [tab, setTab] = useState<"docs" | "forms" | "profile">("docs");
  const profileEntries = Object.entries(profileFields || {});
  const completedForms = (filledForms || []).filter((f) => f.has_output_pdf);

  if (documents.length === 0 && profileEntries.length === 0 && completedForms.length === 0) {
    return null;
  }

  return (
    <div className="astra-panel rounded-xl p-3 shrink-0" data-testid="user-vault-panel">
      <div className="flex items-center justify-between gap-2 mb-2">
        <h3 className="text-xs font-bold text-cyan-200 font-mono">Saved User Vault</h3>
        <div className="flex items-center gap-1 text-[9.5px] font-mono">
          <button
            type="button"
            onClick={() => setTab("docs")}
            className={`px-2 py-0.5 rounded border transition-colors ${
              tab === "docs"
                ? "bg-cyan-500/20 border-cyan-400/50 text-cyan-200"
                : "bg-slate-900/70 border-slate-700 text-slate-400 hover:text-slate-200"
            }`}
          >
            Docs ({documents.length})
          </button>
          <button
            type="button"
            onClick={() => setTab("forms")}
            className={`px-2 py-0.5 rounded border transition-colors ${
              tab === "forms"
                ? "bg-emerald-500/20 border-emerald-400/50 text-emerald-200"
                : "bg-slate-900/70 border-slate-700 text-slate-400 hover:text-slate-200"
            }`}
          >
            Forms ({completedForms.length})
          </button>
          <button
            type="button"
            onClick={() => setTab("profile")}
            className={`px-2 py-0.5 rounded border transition-colors ${
              tab === "profile"
                ? "bg-indigo-500/20 border-indigo-400/50 text-indigo-200"
                : "bg-slate-900/70 border-slate-700 text-slate-400 hover:text-slate-200"
            }`}
          >
            Profile ({profileEntries.length})
          </button>
        </div>
      </div>

      {tab === "docs" && (
        <div className="max-h-28 overflow-y-auto space-y-1 text-[10px] font-mono">
          {documents.length === 0 ? (
            <p className="text-slate-400 py-1">No saved documents yet. Uploaded documents auto-save here.</p>
          ) : (
            documents.map((doc) => (
              <div
                key={doc.doc_id}
                className="flex items-center justify-between gap-1.5 px-2 py-1 rounded bg-slate-900/80 border border-slate-700/70 hover:border-cyan-400/40"
              >
                <div className="min-w-0 flex-1">
                  <div className="truncate text-slate-100 font-semibold">{doc.filename}</div>
                  <div className="text-[9px] text-slate-400">
                    {doc.doc_type || "document"} • {doc.total_pages}p
                  </div>
                </div>
                <div className="flex items-center gap-1 shrink-0">
                  <button
                    type="button"
                    disabled={!activeSessionId || !doc.exists}
                    onClick={() => onAttachDoc(doc)}
                    title={activeSessionId ? "Reuse this saved document in current form" : "Upload a blank form first"}
                    className="px-1.5 py-0.5 rounded bg-cyan-500/20 border border-cyan-400/40 text-cyan-200 hover:bg-cyan-500/35 disabled:opacity-40"
                  >
                    Reuse
                  </button>
                  <button
                    type="button"
                    onClick={() => onDeleteDoc(doc.doc_id)}
                    title="Delete from vault"
                    className="px-1 text-slate-500 hover:text-red-400 font-bold"
                  >
                    ×
                  </button>
                </div>
              </div>
            ))
          )}
        </div>
      )}

      {tab === "forms" && (
        <div className="max-h-28 overflow-y-auto space-y-1 text-[10px] font-mono">
          {completedForms.length === 0 ? (
            <p className="text-slate-400 py-1">Completed PDFs are automatically saved here.</p>
          ) : (
            completedForms.map((form) => (
              <div
                key={form.session_id}
                className="flex items-center justify-between gap-1.5 px-2 py-1 rounded bg-slate-900/80 border border-slate-700/70 hover:border-emerald-400/40"
              >
                <button
                  type="button"
                  onClick={() => onOpenSession(form.session_id, form.form_type)}
                  className="min-w-0 flex-1 text-left truncate text-slate-100 hover:text-cyan-200"
                >
                  {form.form_type}
                </button>
                <div className="flex items-center gap-1 shrink-0">
                  {form.output_pdf_url && (
                    <button
                      type="button"
                      onClick={() => onDownloadPdf(resolveApiUrl(form.output_pdf_url!), `filled_${form.session_id.slice(0, 8)}.pdf`)}
                      className="px-1.5 py-0.5 rounded bg-emerald-500/20 border border-emerald-400/40 text-emerald-200 hover:bg-emerald-500/35"
                    >
                      PDF
                    </button>
                  )}
                  {form.manifest_url && (
                    <button
                      type="button"
                      onClick={() => onDownloadPdf(resolveApiUrl(form.manifest_url!), `manifest_${form.session_id.slice(0, 8)}.json`)}
                      className="px-1.5 py-0.5 rounded bg-slate-800 border border-slate-600 text-slate-200 hover:border-cyan-400/40"
                    >
                      JSON
                    </button>
                  )}
                </div>
              </div>
            ))
          )}
        </div>
      )}

      {tab === "profile" && (
        <div className="max-h-28 overflow-y-auto grid grid-cols-1 sm:grid-cols-2 gap-1 text-[10px] font-mono">
          {profileEntries.length === 0 ? (
            <p className="text-slate-400 py-1 col-span-2">Verified details extracted from your forms are saved here.</p>
          ) : (
            profileEntries.map(([k, v]) => (
              <div
                key={k}
                className="flex items-center justify-between gap-1 bg-slate-900/80 px-1.5 py-1 rounded border border-slate-700/70"
              >
                <span className="truncate">
                  <span className="text-indigo-300 font-semibold">{k}:</span>{" "}
                  <span className="text-slate-100">{String(v)}</span>
                </span>
                <button
                  type="button"
                  onClick={() => onDeleteProfileField(k)}
                  title="Remove saved field"
                  className="text-slate-500 hover:text-red-400 font-bold shrink-0"
                >
                  ×
                </button>
              </div>
            ))
          )}
        </div>
      )}
    </div>
  );
};
