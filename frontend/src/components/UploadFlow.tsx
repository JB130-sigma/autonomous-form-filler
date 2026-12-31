import React, { useState } from "react";

interface UploadFlowProps {
  onFormUploaded: (file: File) => void;
  isUploading?: boolean;
  uploadedFormName?: string;
  totalPages?: number;
  onRemoveForm?: () => void;
}

const SUPPORTED_CATEGORIES = [
  { label: "Identity & KYC", examples: "Aadhaar, PAN, CKYC, Passport" },
  { label: "Banking & Loans", examples: "Home Loan, Account Opening, NACH" },
  { label: "Government & Civic", examples: "Birth Certificate, Ration, Certificates" },
  { label: "Custom / Unknown", examples: "Any blank PDF or scanned photo" },
];

export const UploadFlow: React.FC<UploadFlowProps> = ({
  onFormUploaded,
  isUploading = false,
  uploadedFormName,
  totalPages,
  onRemoveForm,
}) => {
  const [dragOver, setDragOver] = useState(false);

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDragOver(false);
    if (isUploading) return;
    const file = e.dataTransfer.files?.[0];
    if (file) {
      onFormUploaded(file);
    }
  };

  return (
    <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm shrink-0">
      <div className="mb-3 flex items-start justify-between gap-2">
        <div>
          <h2 className="text-sm font-semibold text-slate-900 leading-tight">
            Step 1: Select or Upload Target Blank Form
          </h2>
          <p className="text-xs text-slate-500 mt-0.5">
            Upload any blank PDF, JPG, or PNG form — both known government forms and custom templates.
          </p>
        </div>
        <span className="text-[11px] font-medium px-2 py-0.5 rounded-full bg-slate-100 text-slate-600 border border-slate-200 shrink-0">
          PDF · Image · Any Form
        </span>
      </div>

      {!uploadedFormName ? (
        <div className="space-y-3">
          <label
            onDragOver={(e) => {
              e.preventDefault();
              setDragOver(true);
            }}
            onDragLeave={() => setDragOver(false)}
            onDrop={handleDrop}
            className={`block border-2 border-dashed rounded-xl py-5 px-4 text-center transition-colors cursor-pointer ${
              dragOver
                ? "border-blue-500 bg-blue-50"
                : "border-slate-300 hover:border-blue-400 bg-slate-50/70"
            }`}
          >
            <input
              type="file"
              accept=".pdf,.png,.jpg,.jpeg,.jfif,.webp,.gif,.bmp,.tif,.tiff,application/pdf,image/*"
              disabled={isUploading}
              aria-label="Upload blank target form"
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (file) onFormUploaded(file);
                e.target.value = "";
              }}
              className="sr-only"
            />
            <div className="mx-auto flex h-9 w-9 items-center justify-center rounded-full bg-blue-100 text-blue-600 mb-2">
              {isUploading ? (
                <svg className="animate-spin h-4 w-4" viewBox="0 0 24 24" fill="none">
                  <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                  <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z" />
                </svg>
              ) : (
                <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    strokeWidth="2"
                    d="M7 16a4 4 0 01-.88-7.903A5 5 0 1115.9 6L16 6a5 5 0 011 9.9M15 13l-3-3m0 0l-3 3m3-3v12"
                  />
                </svg>
              )}
            </div>
            <p className="text-xs font-medium text-slate-700">
              {isUploading ? "Analyzing uploaded form..." : "Drag and drop your blank form here, or"}{" "}
              {!isUploading && (
                <span className="font-semibold text-blue-600 hover:text-blue-700 underline">
                  browse files
                </span>
              )}
            </p>
            <p className="text-[11px] text-slate-400 mt-1">
              Supports any blank PDF (up to 100 pages) or image (JPG, PNG, WebP, TIFF, BMP, GIF) up to 25 MB.
            </p>
          </label>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
            {SUPPORTED_CATEGORIES.map((cat) => (
              <div
                key={cat.label}
                className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-2"
              >
                <div className="text-[11px] font-semibold text-slate-800">{cat.label}</div>
                <div className="text-[10px] text-slate-500 mt-0.5 leading-snug">{cat.examples}</div>
              </div>
            ))}
          </div>
        </div>
      ) : (
        <div className="bg-emerald-50 border border-emerald-200 rounded-xl p-3 flex items-center justify-between gap-3">
          <div className="flex items-center gap-3 min-w-0">
            <div className="h-8 w-8 rounded-full bg-emerald-600 flex items-center justify-center text-white font-bold text-sm shrink-0">
              ✓
            </div>
            <div className="min-w-0">
              <p className="text-sm font-semibold text-slate-900 truncate">{uploadedFormName}</p>
              <p className="text-xs text-emerald-700">
                {totalPages ? `${totalPages} page(s) detected` : "Target form ready"}
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2 shrink-0">
            <label className="cursor-pointer px-2.5 py-1.5 rounded-lg border border-slate-300 bg-white hover:bg-slate-50 text-xs font-medium text-slate-700">
              Replace
              <input
                type="file"
                accept=".pdf,.png,.jpg,.jpeg,.jfif,.webp,.gif,.bmp,.tif,.tiff,application/pdf,image/*"
                onChange={(e) => {
                  const file = e.target.files?.[0];
                  if (file) onFormUploaded(file);
                  e.target.value = "";
                }}
                className="sr-only"
              />
            </label>
            {onRemoveForm && (
              <button
                type="button"
                onClick={onRemoveForm}
                className="px-2.5 py-1.5 rounded-lg border border-slate-200 bg-white hover:bg-red-50 hover:text-red-700 hover:border-red-200 text-xs font-medium text-slate-600"
              >
                Clear
              </button>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
