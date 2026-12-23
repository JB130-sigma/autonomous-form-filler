import React, { useState } from "react";

interface UploadFlowProps {
  onFormUploaded: (file: File) => void;
  isUploading?: boolean;
  uploadedFormName?: string;
  totalPages?: number;
}

export const UploadFlow: React.FC<UploadFlowProps> = ({
  onFormUploaded,
  isUploading = false,
  uploadedFormName,
  totalPages,
}) => {
  const [dragOver, setDragOver] = useState(false);

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDragOver(false);
    const file = e.dataTransfer.files?.[0];
    if (file) {
      onFormUploaded(file);
    }
  };

  return (
    <div className="astra-panel rounded-xl p-3 shrink-0">
      <div className="mb-1.5 flex items-center justify-between">
        <div>
          <h2 className="text-xs font-bold text-slate-100 leading-tight font-mono tracking-wide">
            Step 1: Upload Target Blank Form
          </h2>
          <p className="text-[10px] text-slate-400 leading-tight">
            Accepts any blank form (PDF or JPG/PNG), known registry or custom.
          </p>
        </div>
        <span className="text-[9px] font-mono px-1.5 py-0.5 rounded bg-cyan-500/10 border border-cyan-500/30 text-cyan-300">
          INPUT NODE
        </span>
      </div>

      {!uploadedFormName ? (
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragOver(true);
          }}
          onDragLeave={() => setDragOver(false)}
          onDrop={handleDrop}
          className={`border border-dashed rounded-lg py-2.5 px-3 text-center transition-all ${
            dragOver
              ? "border-cyan-400 bg-cyan-500/15 shadow-[0_0_16px_-4px_rgba(34,211,238,0.6)]"
              : "border-slate-600/80 hover:border-cyan-400/60 bg-slate-900/60"
          }`}
        >
          <div className="mx-auto flex h-7 w-7 items-center justify-center rounded-full bg-cyan-500/15 border border-cyan-400/40 text-cyan-300 mb-1">
            <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M7 16a4 4 0 01-.88-7.903A5 5 0 1115.9 6L16 6a5 5 0 011 9.9M15 13l-3-3m0 0l-3 3m3-3v12" />
            </svg>
          </div>
          <p className="text-[11px] font-medium text-slate-300 leading-tight">
            Drag & drop target application form here, or{" "}
            <label className="inline">
              <span className="cursor-pointer text-[11px] font-semibold text-cyan-400 hover:text-cyan-300 underline">
                browse files
              </span>
              <input
                type="file"
                accept=".pdf,.png,.jpg,.jpeg"
                disabled={isUploading}
                onChange={(e) => {
                  const file = e.target.files?.[0];
                  if (file) onFormUploaded(file);
                }}
                className="sr-only"
              />
            </label>
          </p>
        </div>
      ) : (
        <div className="bg-emerald-500/10 border border-emerald-400/40 rounded-lg py-1.5 px-2.5 flex items-center justify-between">
          <div className="flex items-center gap-2 min-w-0">
            <div className="h-6 w-6 rounded-full bg-emerald-500/20 border border-emerald-400/50 flex items-center justify-center text-emerald-300 font-bold text-xs shrink-0">
              ✓
            </div>
            <div className="min-w-0">
              <p className="text-xs font-semibold text-emerald-200 truncate">{uploadedFormName}</p>
              <p className="text-[10px] text-emerald-400/90 leading-tight font-mono">
                {totalPages ? `${totalPages} page(s) detected and segmented` : "Target form uploaded"}
              </p>
            </div>
          </div>
          <label className="cursor-pointer text-xs font-semibold text-cyan-300 hover:underline shrink-0 ml-2">
            Replace
            <input
              type="file"
              accept=".pdf,.png,.jpg,.jpeg"
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (file) onFormUploaded(file);
              }}
              className="sr-only"
            />
          </label>
        </div>
      )}
    </div>
  );
};
