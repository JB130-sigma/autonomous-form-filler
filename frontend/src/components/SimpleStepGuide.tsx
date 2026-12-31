import React from "react";

export type PipelineStatus =
  | "idle"
  | "uploading"
  | "running"
  | "review_required"
  | "completed"
  | "failed";

interface SimpleStepGuideProps {
  hasForm: boolean;
  uploadedDocsCount: number;
  isProcessing: boolean;
  hasReview: boolean;
  hasOutput: boolean;
  pipelineStatus?: PipelineStatus;
  onStepClick?: (step: number) => void;
}

export const SimpleStepGuide: React.FC<SimpleStepGuideProps> = ({
  hasForm,
  uploadedDocsCount,
  isProcessing,
  hasReview,
  hasOutput,
  pipelineStatus,
  onStepClick,
}) => {
  const status: PipelineStatus =
    pipelineStatus ||
    (isProcessing
      ? "running"
      : hasReview
      ? "review_required"
      : hasOutput
      ? "completed"
      : "idle");

  const activeStep = !hasForm
    ? 1
    : uploadedDocsCount === 0 && status === "idle"
    ? 2
    : status === "running" || status === "review_required"
    ? 3
    : status === "completed"
    ? 4
    : 3;

  const hintText =
    status === "failed"
      ? "Processing failed. Review the error message below and retry."
      : !hasForm
      ? "Step 1: Select or upload the blank form you want to fill."
      : status === "uploading"
      ? "Uploading and analyzing your document..."
      : status === "running"
      ? "Processing documents and mapping fields to your form..."
      : status === "review_required"
      ? "Action required: Review and verify the flagged fields before exporting."
      : status === "completed"
      ? "Ready for export: Preview your filled document and download when verified."
      : uploadedDocsCount === 0
      ? "Upload the required supporting documents listed below to improve accuracy."
      : "Ready to run: Start document extraction and field mapping.";

  const steps = [
    { num: 1, title: "Select Form", sub: "Upload PDF or image" },
    { num: 2, title: "Upload Documents", sub: "ID & supporting files" },
    { num: 3, title: "Review Fields", sub: "Verify extracted data" },
    { num: 4, title: "Fill & Export", sub: "Preview & download" },
  ];

  return (
    <div className="bg-white border border-slate-200 rounded-xl px-4 py-3 shadow-sm shrink-0">
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-2.5">
        {steps.map((s) => {
          const isDone =
            (activeStep > s.num && status !== "failed") ||
            (s.num === 4 && status === "completed");
          const isCurrent = activeStep === s.num && !isDone;
          const isError = status === "failed" && s.num === 3;
          return (
            <button
              key={s.num}
              type="button"
              onClick={() => onStepClick?.(s.num)}
              className={`rounded-lg px-3 py-2 border flex items-center gap-2.5 text-left transition-colors ${
                isError
                  ? "bg-red-50 border-red-300 text-red-900"
                  : isCurrent
                  ? "bg-blue-50 border-blue-300 text-blue-900"
                  : isDone
                  ? "bg-emerald-50/70 border-emerald-200 text-emerald-900"
                  : "bg-slate-50 border-slate-200 text-slate-600 hover:bg-slate-100"
              }`}
            >
              <span
                className={`h-6 w-6 rounded-full text-xs font-semibold flex items-center justify-center shrink-0 ${
                  isError
                    ? "bg-red-600 text-white"
                    : isDone
                    ? "bg-emerald-600 text-white"
                    : isCurrent
                    ? "bg-blue-600 text-white"
                    : "bg-slate-200 text-slate-600"
                }`}
              >
                {isDone ? "✓" : isError ? "!" : s.num}
              </span>
              <div className="min-w-0">
                <div className="text-xs font-semibold leading-tight truncate">
                  {s.title}
                </div>
                <div className="text-[11px] text-slate-500 leading-tight truncate">
                  {s.sub}
                </div>
              </div>
            </button>
          );
        })}
      </div>
      <div className="mt-2 pt-2 border-t border-slate-100 flex items-center justify-between gap-2">
        <p
          className={`text-xs flex items-center gap-2 truncate ${
            status === "failed"
              ? "text-red-700 font-medium"
              : status === "review_required"
              ? "text-amber-800 font-medium"
              : status === "completed"
              ? "text-emerald-800 font-medium"
              : "text-slate-600"
          }`}
        >
          <span
            className={`inline-block h-2 w-2 rounded-full shrink-0 ${
              status === "failed"
                ? "bg-red-500"
                : status === "running" || status === "uploading"
                ? "bg-blue-600 animate-pulse"
                : status === "review_required"
                ? "bg-amber-500"
                : status === "completed"
                ? "bg-emerald-500"
                : "bg-slate-400"
            }`}
          />
          <span className="truncate">{hintText}</span>
        </p>
      </div>
    </div>
  );
};
