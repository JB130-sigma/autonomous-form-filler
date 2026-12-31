import React, { useState } from "react";

interface AstraPipelineHUDProps {
  routeHistory: string[];
  isProcessing: boolean;
  currentPhase: string | null;
  executionMode: "offline" | "online" | "assist";
  extractedCount: number;
  reviewCount: number;
  hasError?: boolean;
  defaultExpanded?: boolean;
}

const PIPELINE_STAGES: { id: string; label: string; purpose: string; code: string }[] = [
  { id: "form_type_agent", label: "form_type_agent", purpose: "Identifies the uploaded form type", code: "01" },
  { id: "schema_inference_agent", label: "schema_inference_agent", purpose: "Infers required fields & documents", code: "02" },
  { id: "document_guidance_agent", label: "document_guidance_agent", purpose: "Builds the supporting document checklist", code: "03" },
  { id: "ocr_agent", label: "ocr_agent", purpose: "Reads text from scanned PDFs and photos", code: "04" },
  { id: "doc_classify_agent", label: "doc_classify_agent", purpose: "Classifies each uploaded document", code: "05" },
  { id: "extract_agent", label: "extract_agent", purpose: "Extracts structured user details", code: "06" },
  { id: "translate_agent", label: "translate_agent", purpose: "Handles Hindi, Marathi, and English text", code: "07" },
  { id: "validate_agent", label: "validate_agent", purpose: "Checks formats and flags inconsistencies", code: "08" },
  { id: "decision_agent", label: "decision_agent", purpose: "Routes low-confidence items for review", code: "09" },
  { id: "map_agent", label: "map_agent", purpose: "Maps verified data onto the target form", code: "10" },
];

function inferWorkingStageId(
  isProcessing: boolean,
  currentPhase: string | null,
  routeHistory: string[]
): string | null {
  if (!isProcessing) return null;

  const p = (currentPhase || "").toLowerCase();
  if (p.includes("map")) return "map_agent";
  if (p.includes("decision") || p.includes("confidence")) return "decision_agent";
  if (p.includes("validat")) return "validate_agent";
  if (p.includes("translat")) return "translate_agent";
  if (p.includes("extract")) return "extract_agent";
  if (p.includes("classif")) return "doc_classify_agent";
  if (p.includes("ocr") || p.includes("scan") || p.includes("reading")) return "ocr_agent";
  if (p.includes("guid")) return "document_guidance_agent";
  if (p.includes("schema") || p.includes("infer")) return "schema_inference_agent";
  if (p.includes("form_type") || p.includes("form type")) return "form_type_agent";

  const executed = new Set(routeHistory);
  const nextStage = PIPELINE_STAGES.find((s) => !executed.has(s.id));
  if (nextStage) return nextStage.id;
  return PIPELINE_STAGES[PIPELINE_STAGES.length - 1].id;
}

export const AstraPipelineHUD: React.FC<AstraPipelineHUDProps> = ({
  routeHistory,
  isProcessing,
  currentPhase,
  executionMode,
  extractedCount,
  reviewCount,
  hasError = false,
  defaultExpanded = true,
}) => {
  const [expanded, setExpanded] = useState<boolean>(defaultExpanded);
  const executedSet = new Set(routeHistory);
  const lastExecuted = routeHistory.length > 0 ? routeHistory[routeHistory.length - 1] : null;
  const workingStageId = inferWorkingStageId(isProcessing, currentPhase, routeHistory);
  const activeCount = PIPELINE_STAGES.filter((s) => executedSet.has(s.id)).length;

  const modeLabel =
    executionMode === "online"
      ? "Online Form"
      : executionMode === "assist"
      ? "Voice Assistant"
      : "Offline PDF";

  return (
    <div
      className={`bg-white border rounded-xl shadow-sm shrink-0 overflow-hidden transition-colors ${
        isProcessing
          ? "border-blue-300"
          : hasError
          ? "border-red-300"
          : "border-slate-200"
      }`}
    >
      <button
        type="button"
        onClick={() => setExpanded((v) => !v)}
        aria-expanded={expanded}
        className="w-full px-4 py-2.5 flex flex-wrap items-center justify-between gap-2 text-left hover:bg-slate-50 transition-colors"
      >
        <div className="flex items-center gap-2.5 min-w-0">
          <span
            className={`inline-block h-2.5 w-2.5 rounded-full shrink-0 ${
              hasError
                ? "bg-red-500"
                : isProcessing
                ? "bg-blue-600 animate-pulse"
                : reviewCount > 0
                ? "bg-amber-500"
                : activeCount > 0
                ? "bg-emerald-500"
                : "bg-slate-300"
            }`}
          />
          <span className="text-xs font-semibold text-slate-900">
            Agent Execution Pipeline
          </span>
          <span className="text-xs text-slate-500 truncate hidden sm:inline">
            {hasError
              ? "Execution stopped with an error"
              : isProcessing
              ? currentPhase || `Running ${workingStageId || "pipeline"}...`
              : routeHistory.length > 0
              ? `${activeCount} of ${PIPELINE_STAGES.length} stages completed (${lastExecuted})`
              : "Idle — upload a form and documents to begin"}
          </span>
        </div>

        <div className="flex items-center gap-2 text-[11px] shrink-0">
          <span className="px-2 py-0.5 rounded-full bg-slate-100 border border-slate-200 text-slate-700 font-medium">
            {modeLabel}
          </span>
          <span className="px-2 py-0.5 rounded-full bg-slate-100 border border-slate-200 text-slate-700 font-medium">
            {extractedCount} fields
          </span>
          {reviewCount > 0 && (
            <span className="px-2 py-0.5 rounded-full bg-amber-50 border border-amber-200 text-amber-800 font-medium">
              {reviewCount} review
            </span>
          )}
          <span className="text-slate-400 font-medium ml-1">
            {expanded ? "Hide" : "Details"}
          </span>
        </div>
      </button>

      {isProcessing && (
        <div className="relative h-0.5 w-full bg-slate-100 overflow-hidden astra-scan-bar" />
      )}

      {expanded && (
        <div className="px-4 pb-3 pt-2 border-t border-slate-100">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-2">
            {PIPELINE_STAGES.map((stage) => {
              const isDone = executedSet.has(stage.id);
              const isHumanWait = stage.id === "map_agent" && reviewCount > 0 && !isDone;
              const isWorking = workingStageId === stage.id;
              const isFailed = hasError && !isDone && isWorking;

              const statusText = isFailed
                ? "Failed"
                : isWorking
                ? "Running"
                : isDone
                ? "Completed"
                : isHumanWait
                ? "Waiting"
                : "Pending";

              return (
                <div
                  key={stage.id}
                  title={`${stage.label} — ${stage.purpose}`}
                  data-testid={`agent-node-${stage.id}`}
                  data-working={isWorking ? "true" : "false"}
                  className={`rounded-lg px-2.5 py-2 border text-left transition-colors ${
                    isFailed
                      ? "bg-red-50 border-red-300 text-red-900"
                      : isWorking
                      ? "astra-agent-working border-blue-400 text-blue-950"
                      : isDone
                      ? "bg-emerald-50/70 border-emerald-200 text-emerald-900"
                      : isHumanWait
                      ? "bg-amber-50 border-amber-200 text-amber-900"
                      : "bg-slate-50 border-slate-200 text-slate-600"
                  }`}
                >
                  <div className="flex items-center justify-between gap-1.5">
                    <div className="flex items-center gap-1.5 min-w-0">
                      <span
                        className={`inline-flex h-2 w-2 rounded-full shrink-0 ${
                          isFailed
                            ? "bg-red-500"
                            : isWorking
                            ? "astra-beacon-flash bg-blue-600"
                            : isDone
                            ? "bg-emerald-500"
                            : isHumanWait
                            ? "bg-amber-500"
                            : "bg-slate-300"
                        }`}
                      />
                      <span className="text-[10px] font-mono text-slate-400 shrink-0">
                        {stage.code}
                      </span>
                      <span className="text-[11px] font-medium truncate">
                        {stage.label}
                      </span>
                    </div>
                    {isWorking && (
                      <span className="text-[9px] font-bold px-1.5 py-0.5 rounded bg-blue-600 text-white shrink-0">
                        ON
                      </span>
                    )}
                  </div>
                  <div className="mt-1 flex items-center justify-between gap-1 text-[10px]">
                    <span className="text-slate-500 truncate">{stage.purpose}</span>
                    <span
                      className={`font-medium shrink-0 ${
                        isFailed
                          ? "text-red-700"
                          : isWorking
                          ? "text-blue-700"
                          : isDone
                          ? "text-emerald-700"
                          : isHumanWait
                          ? "text-amber-700"
                          : "text-slate-400"
                      }`}
                    >
                      {statusText}
                    </span>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
};
