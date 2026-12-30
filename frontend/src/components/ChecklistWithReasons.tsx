import React from "react";
import { useTranslation } from "react-i18next";

export interface RequiredDocItem {
  doc_type: string;
  display_name: string;
  reason: string;
  optional?: boolean;
  uploaded?: boolean;
  filename?: string;
  fileSize?: number;
}

interface ChecklistWithReasonsProps {
  docs: RequiredDocItem[];
  onUploadDoc: (docType: string, file: File) => void;
  onRemoveDoc?: (docType: string) => void;
  disabled?: boolean;
}

function formatFileSize(bytes?: number): string | null {
  if (!bytes || bytes <= 0) return null;
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export const ChecklistWithReasons: React.FC<ChecklistWithReasonsProps> = ({
  docs,
  onUploadDoc,
  onRemoveDoc,
  disabled = false,
}) => {
  const { t } = useTranslation();
  const uploadedCount = docs.filter((d) => d.uploaded).length;
  const totalCount = docs.length;
  const progressPercent = totalCount > 0 ? Math.round((uploadedCount / totalCount) * 100) : 0;

  return (
    <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm flex flex-col">
      <div className="flex items-start justify-between gap-3 mb-3 pb-3 border-b border-slate-100">
        <div>
          <h2 className="text-sm font-semibold text-slate-900 leading-tight">
            {t("checklist_title")}
          </h2>
          <p className="text-xs text-slate-500 mt-0.5">
            {t("checklist_subtitle")}
          </p>
        </div>
        <span
          data-testid="upload-count-badge"
          className={`text-xs font-medium px-2.5 py-1 rounded-full shrink-0 border ${
            uploadedCount === totalCount && totalCount > 0
              ? "bg-emerald-50 text-emerald-700 border-emerald-200"
              : "bg-slate-100 text-slate-700 border-slate-200"
          }`}
        >
          {uploadedCount} of {totalCount} {t("checklist_uploaded_badge")}
        </span>
      </div>

      {/* Progress Bar */}
      <div className="mb-3">
        <div className="flex justify-between text-xs text-slate-600 mb-1">
          <span>{t("checklist_readiness")}</span>
          <span className="font-semibold text-slate-900">{progressPercent}%</span>
        </div>
        <div className="w-full bg-slate-100 rounded-full h-2 overflow-hidden">
          <div
            data-testid="upload-progress-bar"
            className="bg-blue-600 h-2 rounded-full transition-all duration-300 ease-out"
            style={{ width: `${progressPercent}%` }}
          />
        </div>
      </div>

      <div className="space-y-2.5">
        {docs.map((doc, idx) => {
          const isUploaded = !!doc.uploaded;
          const sizeLabel = formatFileSize(doc.fileSize);
          return (
            <div
              key={doc.doc_type || idx}
              data-testid={`doc-row-${doc.doc_type}`}
              className={`p-3 rounded-lg border transition-colors ${
                isUploaded
                  ? "bg-emerald-50/50 border-emerald-200"
                  : "bg-slate-50/70 border-slate-200 hover:border-slate-300"
              }`}
            >
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-start gap-2.5 min-w-0">
                  <div className="mt-0.5 shrink-0">
                    {isUploaded ? (
                      <span
                        data-testid={`doc-status-${doc.doc_type}`}
                        className="flex h-5 w-5 items-center justify-center rounded-full bg-emerald-600 text-white text-[11px] font-bold"
                      >
                        ✓
                      </span>
                    ) : (
                      <span
                        data-testid={`doc-status-${doc.doc_type}`}
                        className="flex h-5 w-5 items-center justify-center rounded-full border-2 border-slate-300 text-transparent text-[11px]"
                      >
                        ○
                      </span>
                    )}
                  </div>
                  <div className="min-w-0">
                    <div className="flex items-center gap-1.5 flex-wrap">
                      <span className="font-semibold text-sm text-slate-900">
                        {doc.display_name}
                      </span>
                      {doc.optional ? (
                        <span className="text-[10px] uppercase font-medium text-slate-600 bg-slate-200/80 px-1.5 py-0.5 rounded">
                          {t("optional")}
                        </span>
                      ) : !isUploaded ? (
                        <span className="text-[10px] font-medium text-amber-800 bg-amber-50 border border-amber-200 px-1.5 py-0.5 rounded">
                          Required
                        </span>
                      ) : null}
                      {isUploaded && (
                        <span className="inline-flex items-center gap-0.5 text-[10px] font-semibold text-emerald-700 bg-emerald-100 border border-emerald-200 px-1.5 py-0.5 rounded-full">
                          <span>✓</span> {t("checklist_uploaded_badge")}
                        </span>
                      )}
                    </div>

                    <p className="mt-1 text-xs text-slate-600 leading-relaxed">
                      <span className="font-medium text-slate-800">{t("why_needed")} </span>
                      {doc.reason}
                    </p>

                    {doc.filename && (
                      <p className="mt-1.5 text-xs text-emerald-800 flex items-center gap-1.5">
                        <span className="font-medium">{t("file_attached")}</span>
                        <span className="truncate font-mono text-[11px] bg-white border border-emerald-200 px-1.5 py-0.5 rounded">
                          {doc.filename}
                        </span>
                        {sizeLabel && <span className="text-slate-500 text-[11px]">({sizeLabel})</span>}
                      </p>
                    )}
                  </div>
                </div>

                <div className="flex items-center gap-1.5 shrink-0">
                  <label
                    className={`cursor-pointer inline-flex items-center px-3 py-1.5 border text-xs font-medium rounded-lg transition-colors ${
                      isUploaded
                        ? "border-slate-300 bg-white text-slate-700 hover:bg-slate-50"
                        : "border-blue-600 bg-blue-600 text-white hover:bg-blue-700"
                    } ${disabled ? "opacity-50 cursor-not-allowed pointer-events-none" : ""}`}
                  >
                    <span>{isUploaded ? t("replace") : t("upload")}</span>
                    <input
                      type="file"
                      className="sr-only"
                      disabled={disabled}
                      accept=".pdf,.png,.jpg,.jpeg"
                      aria-label={`Upload ${doc.display_name}`}
                      onChange={(e) => {
                        const file = e.target.files?.[0];
                        if (file) {
                          onUploadDoc(doc.doc_type, file);
                        }
                        e.target.value = "";
                      }}
                    />
                  </label>
                  {isUploaded && onRemoveDoc && (
                    <button
                      type="button"
                      disabled={disabled}
                      onClick={() => onRemoveDoc(doc.doc_type)}
                      title="Remove attached document"
                      className="px-2 py-1.5 rounded-lg border border-slate-200 bg-white text-xs text-slate-500 hover:text-red-700 hover:border-red-200 hover:bg-red-50 disabled:opacity-40"
                    >
                      Remove
                    </button>
                  )}
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};
