import React from "react";

interface SimpleStepGuideProps {
  hasForm: boolean;
  uploadedDocsCount: number;
  isProcessing: boolean;
  hasReview: boolean;
  hasOutput: boolean;
}

export const SimpleStepGuide: React.FC<SimpleStepGuideProps> = ({
  hasForm,
  uploadedDocsCount,
  isProcessing,
  hasReview,
  hasOutput,
}) => {
  const activeStep = !hasForm
    ? 1
    : uploadedDocsCount === 0
    ? 2
    : isProcessing
    ? 3
    : hasReview || hasOutput
    ? 4
    : 3;

  const hintText = !hasForm
    ? "Start here: upload your blank form in Step 1 below."
    : uploadedDocsCount === 0
    ? "Form detected. Upload your supporting documents, then run the agents."
    : isProcessing
    ? "Agents are running: extracting, validating, and mapping your form fields."
    : hasReview
    ? "Action needed: review and confirm the flagged items on the right."
    : hasOutput
    ? "Completed: download your filled PDF or inspect the manifest."
    : "Ready: click Run Agentic Form Filler to start the pipeline.";

  const steps = [
    { num: 1, code: "01", title: "Pick Form", sub: "Upload blank PDF or image" },
    { num: 2, code: "02", title: "Add Documents", sub: "ID and supporting docs" },
    { num: 3, code: "03", title: "Run Agents", sub: "Extract, validate & fill" },
    { num: 4, code: "04", title: "Review & Export", sub: "Verify and save PDF" },
  ];

  return (
    <div className="astra-panel astra-enter rounded-2xl px-3 py-2 mb-2 shrink-0">
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
        {steps.map((s) => {
          const isDone = activeStep > s.num || (s.num === 4 && hasOutput && !hasReview);
          const isCurrent = activeStep === s.num && !isDone;
          return (
            <div
              key={s.num}
              className={`rounded-xl px-2.5 py-1.5 border flex items-center gap-2 transition-all ${
                isCurrent
                  ? "bg-cyan-500/20 border-cyan-400 shadow-[0_0_16px_-4px_rgba(34,211,238,0.75)]"
                  : isDone
                  ? "bg-emerald-500/15 border-emerald-400/50"
                  : "bg-slate-900/60 border-slate-700/60 opacity-75"
              }`}
            >
              <span
                className={`h-6 w-6 rounded-lg font-mono text-[10px] font-bold flex items-center justify-center shrink-0 border ${
                  isDone
                    ? "bg-emerald-500/25 border-emerald-400/60 text-emerald-200"
                    : isCurrent
                    ? "bg-cyan-500/25 border-cyan-400 text-cyan-100"
                    : "bg-slate-800 border-slate-600 text-slate-300"
                }`}
              >
                {isDone ? "OK" : s.code}
              </span>
              <div className="min-w-0">
                <div
                  className={`text-[11px] font-bold leading-tight truncate ${
                    isCurrent ? "text-cyan-100" : isDone ? "text-emerald-200" : "text-slate-300"
                  }`}
                >
                  {s.num}. {s.title}
                </div>
                <div className="text-[9px] text-slate-300/80 leading-tight truncate">{s.sub}</div>
              </div>
            </div>
          );
        })}
      </div>
      <div className="mt-1.5 flex items-center justify-between gap-2 px-1">
        <p className="text-[11px] text-cyan-100 font-medium truncate flex items-center gap-1.5">
          <span className="inline-block h-2 w-2 rounded-full bg-cyan-400 animate-pulse shrink-0" />
          <span>{hintText}</span>
        </p>
      </div>
    </div>
  );
};
