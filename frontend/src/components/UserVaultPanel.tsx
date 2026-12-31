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
  initialTab?: "docs" | "forms" | "profile";
  showWhenEmpty?: boolean;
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
  initialTab = "docs",
  showWhenEmpty = false,
}) => {
  const [tab, setTab] = useState<"docs" | "forms" | "profile">(initialTab);
  const profileEntries = Object.entries(profileFields || {});
  const completedForms = (filledForms || []).filter((f) => f.has_output_pdf);

  if (
    !showWhenEmpty &&
    documents.length === 0 &&
    profileEntries.length === 0 &&
    completedForms.length === 0
  ) {
    return null;
  }

  return (
    <div
      className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm shrink-0"
      data-testid="user-vault-panel"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
        <div>
          <h3 className="text-sm font-semibold text-slate-900">Saved Documents & Vault</h3>
          <p className="text-xs text-slate-500">
            Reuse your previously uploaded documents across new applications.
          </p>
        </div>
        <div className="flex items-center gap-1 bg-slate-100 p-0.5 rounded-lg text-xs">
          <button
            type="button"
            onClick={() => setTab("docs")}
            className={`px-2.5 py-1 rounded-md font-medium transition-colors ${
              tab === "docs"
                ? "bg-white text-slate-900 shadow-sm"
                : "text-slate-600 hover:text-slate-900"
            }`}
          >
            Docs ({documents.length})
          </button>
          <button
            type="button"
            onClick={() => setTab("forms")}
            className={`px-2.5 py-1 rounded-md font-medium transition-colors ${
              tab === "forms"
                ? "bg-white text-slate-900 shadow-sm"
                : "text-slate-600 hover:text-slate-900"
            }`}
          >
            Forms ({completedForms.length})
          </button>
          <button
            type="button"
            onClick={() => setTab("profile")}
            className={`px-2.5 py-1 rounded-md font-medium transition-colors ${
              tab === "profile"
                ? "bg-white text-slate-900 shadow-sm"
                : "text-slate-600 hover:text-slate-900"
            }`}
          >
            Profile ({profileEntries.length})
          </button>
        </div>
      </div>

      {tab === "docs" && (
        <div className="max-h-60 overflow-y-auto space-y-2 text-xs">
          {documents.length === 0 ? (
            <p className="text-slate-500 py-4 text-center bg-slate-50 rounded-lg border border-dashed border-slate-200">
              No saved documents yet. Uploaded supporting documents are automatically stored here.
            </p>
          ) : (
            documents.map((doc) => (
              <div
                key={doc.doc_id}
                className="flex items-center justify-between gap-2 px-3 py-2 rounded-lg bg-slate-50 border border-slate-200"
              >
                <div className="min-w-0 flex-1">
                  <div className="truncate text-slate-900 font-medium">{doc.filename}</div>
                  <div className="text-[11px] text-slate-500">
                    {doc.doc_type || "document"} · {doc.total_pages} page(s)
                  </div>
                </div>
                <div className="flex items-center gap-1.5 shrink-0">
                  <button
                    type="button"
                    disabled={!activeSessionId || !doc.exists}
                    onClick={() => onAttachDoc(doc)}
                    title={
                      activeSessionId
                        ? "Reuse this saved document in current form"
                        : "Upload a blank form first"
                    }
                    className="px-2.5 py-1 rounded-md bg-blue-50 border border-blue-200 text-blue-700 font-medium hover:bg-blue-100 disabled:opacity-40"
                  >
                    Reuse
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      if (window.confirm(`Remove "${doc.filename}" from your saved vault?`)) {
                        onDeleteDoc(doc.doc_id);
                      }
                    }}
                    title="Delete from vault"
                    className="px-2 py-1 rounded-md text-slate-400 hover:text-red-700 hover:bg-red-50 font-semibold"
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
        <div className="max-h-60 overflow-y-auto space-y-2 text-xs">
          {completedForms.length === 0 ? (
            <p className="text-slate-500 py-4 text-center bg-slate-50 rounded-lg border border-dashed border-slate-200">
              Completed PDFs will appear here for easy re-download.
            </p>
          ) : (
            completedForms.map((form) => (
              <div
                key={form.session_id}
                className="flex items-center justify-between gap-2 px-3 py-2 rounded-lg bg-slate-50 border border-slate-200"
              >
                <button
                  type="button"
                  onClick={() => onOpenSession(form.session_id, form.form_type)}
                  className="min-w-0 flex-1 text-left truncate font-medium text-slate-900 hover:text-blue-700"
                >
                  {form.form_type}
                </button>
                <div className="flex items-center gap-1.5 shrink-0">
                  {form.output_pdf_url && (
                    <button
                      type="button"
                      onClick={() =>
                        onDownloadPdf(
                          resolveApiUrl(form.output_pdf_url!),
                          `filled_${form.session_id.slice(0, 8)}.pdf`
                        )
                      }
                      className="px-2.5 py-1 rounded-md bg-emerald-50 border border-emerald-200 text-emerald-700 font-medium hover:bg-emerald-100"
                    >
                      PDF
                    </button>
                  )}
                  {form.manifest_url && (
                    <button
                      type="button"
                      onClick={() =>
                        onDownloadPdf(
                          resolveApiUrl(form.manifest_url!),
                          `manifest_${form.session_id.slice(0, 8)}.json`
                        )
                      }
                      className="px-2.5 py-1 rounded-md bg-white border border-slate-200 text-slate-700 font-medium hover:bg-slate-100"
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
        <div className="max-h-60 overflow-y-auto grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs">
          {profileEntries.length === 0 ? (
            <p className="text-slate-500 py-4 text-center bg-slate-50 rounded-lg border border-dashed border-slate-200 col-span-2">
              Verified details extracted from your forms are saved here for reuse.
            </p>
          ) : (
            profileEntries.map(([k, v]) => (
              <div
                key={k}
                className="flex items-center justify-between gap-2 bg-slate-50 px-2.5 py-2 rounded-lg border border-slate-200"
              >
                <span className="truncate">
                  <span className="text-slate-500 font-medium">{k}:</span>{" "}
                  <span className="text-slate-900 font-semibold">{String(v)}</span>
                </span>
                <button
                  type="button"
                  onClick={() => onDeleteProfileField(k)}
                  title="Remove saved field"
                  className="text-slate-400 hover:text-red-700 font-bold shrink-0 px-1"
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
