import React from "react";
import { useTranslation } from "react-i18next";

export interface RequiredDocItem {
  doc_type: string;
  display_name: string;
  reason: string;
  optional?: boolean;
  uploaded?: boolean;
  filename?: string;
}

interface ChecklistWithReasonsProps {
  docs: RequiredDocItem[];
  onUploadDoc: (docType: string, file: File) => void;
  disabled?: boolean;
}

export const ChecklistWithReasons: React.FC<ChecklistWithReasonsProps> = ({
  docs,
  onUploadDoc,
  disabled = false,
}) => {
  const { t } = useTranslation();
  const uploadedCount = docs.filter((d) => d.uploaded).length;
  const totalCount = docs.length;
  const progressPercent = totalCount > 0 ? Math.round((uploadedCount / totalCount) * 100) : 0;

  return (
    <div className="astra-panel rounded-xl p-3 flex-1 min-h-0 flex flex-col overflow-hidden">
      <div className="flex items-center justify-between mb-1.5 pb-1.5 border-b border-slate-700/70 shrink-0">
        <div>
          <h2 className="text-xs font-bold text-slate-100 leading-tight font-mono tracking-wide">
            {t("checklist_title")}
          </h2>
          <p className="text-[10px] text-slate-400 leading-tight">
            {t("checklist_subtitle")}
          </p>
        </div>
        <span
          data-testid="upload-count-badge"
          className="text-[11px] font-mono font-semibold text-emerald-300 bg-emerald-500/15 border border-emerald-400/40 px-2 py-0.5 rounded-full shrink-0"
        >
          {uploadedCount} of {totalCount} {t("checklist_uploaded_badge")}
        </span>
      </div>

      {/* Progress Bar */}
      <div className="mb-2 shrink-0">
        <div className="flex justify-between text-[10px] text-slate-400 mb-0.5 font-mono">
          <span>{t("checklist_readiness")}</span>
          <span className="font-semibold text-cyan-300">{progressPercent}%</span>
        </div>
        <div className="w-full bg-slate-800/90 rounded-full h-1.5 overflow-hidden border border-slate-700/70">
          <div
            data-testid="upload-progress-bar"
            className="bg-gradient-to-r from-cyan-400 to-emerald-400 h-1.5 rounded-full transition-all duration-300 ease-out shadow-[0_0_10px_rgba(34,211,238,0.6)]"
            style={{ width: `${progressPercent}%` }}
          />
        </div>
      </div>

      <div className="space-y-1.5 flex-1 min-h-0 overflow-y-auto pr-1">
        {docs.map((doc, idx) => {
          const isUploaded = !!doc.uploaded;
          return (
            <div
              key={doc.doc_type || idx}
              data-testid={`doc-row-${doc.doc_type}`}
              className={`p-2 rounded-lg border transition-all ${
                isUploaded
                  ? "bg-emerald-500/10 border-emerald-400/40"
                  : "bg-slate-900/65 border-slate-700/70 hover:border-cyan-400/50"
              }`}
            >
              <div className="flex items-start justify-between gap-2.5">
                <div className="flex items-start gap-2 min-w-0">
                  <div className="mt-0.5 shrink-0">
                    {isUploaded ? (
                      <span
                        data-testid={`doc-status-${doc.doc_type}`}
                        className="flex h-3.5 w-3.5 items-center justify-center rounded-full bg-emerald-400 text-slate-950 text-[9px] font-bold"
                      >
                        ✓
                      </span>
                    ) : (
                      <span
                        data-testid={`doc-status-${doc.doc_type}`}
                        className="flex h-3.5 w-3.5 items-center justify-center rounded-full border border-slate-500 text-transparent text-[9px]"
                      >
                        ○
                      </span>
                    )}
                  </div>
                  <div className="min-w-0">
                    <div className="flex items-center gap-1 flex-wrap">
                      <span className="font-semibold text-xs text-slate-100 truncate">
                        {doc.display_name}
                      </span>
                      {doc.optional && (
                        <span className="text-[9px] uppercase font-bold text-slate-300 bg-slate-700/80 px-1 py-0.2 rounded">
                          {t("optional")}
                        </span>
                      )}
                      {isUploaded && (
                        <span className="inline-flex items-center gap-0.5 text-[9px] font-semibold text-emerald-200 bg-emerald-500/20 border border-emerald-400/40 px-1.5 py-0.5 rounded-full">
                          <span>✓</span> {t("checklist_uploaded_badge")}
                        </span>
                      )}
                    </div>

                    {/* Plain language reason */}
                    <div className="mt-1 flex items-start gap-1 text-[10px] text-slate-200 bg-slate-950/75 p-1.5 rounded border border-slate-700/70 leading-snug">
                      <span className="font-semibold text-cyan-300 whitespace-nowrap">{t("why_needed")}</span>
                      <span>{doc.reason}</span>
                    </div>

                    {doc.filename && (
                      <p className="mt-1 text-[10px] text-emerald-300 font-medium flex items-center gap-1 font-mono">
                        <span className="font-semibold">{t("file_attached")}</span> {doc.filename}
                      </p>
                    )}
                  </div>
                </div>

                <div className="shrink-0">
                  <label
                    className={`cursor-pointer inline-flex items-center px-2.5 py-1 border border-cyan-400/40 text-[11px] font-semibold rounded-md text-cyan-200 bg-cyan-500/15 hover:bg-cyan-500/25 transition-all ${
                      disabled ? "opacity-50 cursor-not-allowed" : ""
                    }`}
                  >
                    <span>{isUploaded ? t("replace") : t("upload")}</span>
                    <input
                      type="file"
                      className="sr-only"
                      disabled={disabled}
                      accept=".pdf,.png,.jpg,.jpeg"
                      onChange={(e) => {
                        const file = e.target.files?.[0];
                        if (file) {
                          onUploadDoc(doc.doc_type, file);
                        }
                      }}
                    />
                  </label>
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};
