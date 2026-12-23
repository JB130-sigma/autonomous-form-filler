import React from "react";

interface AstraPipelineHUDProps {
  routeHistory: string[];
  isProcessing: boolean;
  currentPhase: string | null;
  executionMode: "offline" | "online" | "assist";
  extractedCount: number;
  reviewCount: number;
}

const PIPELINE_STAGES: { id: string; label: string; code: string }[] = [
  { id: "form_type_agent", label: "form_type_agent", code: "01" },
  { id: "schema_inference_agent", label: "schema_inference_agent", code: "02" },
  { id: "document_guidance_agent", label: "document_guidance_agent", code: "03" },
  { id: "ocr_agent", label: "ocr_agent", code: "04" },
  { id: "doc_classify_agent", label: "doc_classify_agent", code: "05" },
  { id: "extract_agent", label: "extract_agent", code: "06" },
  { id: "translate_agent", label: "translate_agent", code: "07" },
  { id: "validate_agent", label: "validate_agent", code: "08" },
  { id: "decision_agent", label: "decision_agent", code: "09" },
  { id: "map_agent", label: "map_agent", code: "10" },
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

  // Fallback: highlight the next stage after the last executed one, or stage 01 on startup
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
}) => {
  const executedSet = new Set(routeHistory);
  const lastExecuted = routeHistory.length > 0 ? routeHistory[routeHistory.length - 1] : null;
  const workingStageId = inferWorkingStageId(isProcessing, currentPhase, routeHistory);
  const activeCount = PIPELINE_STAGES.filter((s) => executedSet.has(s.id)).length;

  return (
    <div className={`astra-panel rounded-xl px-3 py-2 mb-2 shrink-0 ${isProcessing ? "astra-panel-active" : ""}`}>
      <div className="flex flex-wrap items-center justify-between gap-2 mb-1.5">
        <div className="flex items-center gap-2 min-w-0">
          <span className="relative flex h-2.5 w-2.5 shrink-0">
            <span
              className={`absolute inline-flex h-full w-full rounded-full opacity-75 ${
                isProcessing ? "animate-ping bg-cyan-400" : reviewCount > 0 ? "bg-amber-400" : "bg-emerald-400"
              }`}
            />
            <span
              className={`relative inline-flex rounded-full h-2.5 w-2.5 ${
                isProcessing ? "bg-cyan-400" : reviewCount > 0 ? "bg-amber-400" : "bg-emerald-400"
              }`}
            />
          </span>
          <span className="text-[10px] font-mono font-bold tracking-[0.18em] uppercase text-cyan-300">
            ASTRA Autonomous Core
          </span>
          <span className="text-[10px] font-mono text-slate-300 hidden sm:inline truncate">
            {isProcessing
              ? `// LIVE: ${workingStageId || "agent"} • ${currentPhase || "Executing live agent pipeline..."}`
              : routeHistory.length > 0
              ? `// ${lastExecuted} • ${activeCount}/${PIPELINE_STAGES.length} stages active`
              : "// Standby — upload blank form & documents to engage"}
          </span>
        </div>
        <div className="flex items-center gap-2 text-[10px] font-mono shrink-0">
          <span className="px-1.5 py-0.5 rounded bg-slate-900/90 border border-cyan-500/30 text-cyan-300">
            MODE: {executionMode === "online" ? "PLAYWRIGHT" : executionMode === "assist" ? "VOICE-ASSIST" : "PDF-ENGINE"}
          </span>
          <span className="px-1.5 py-0.5 rounded bg-slate-900/90 border border-emerald-500/30 text-emerald-300">
            FIELDS: {extractedCount}
          </span>
          {reviewCount > 0 && (
            <span className="px-1.5 py-0.5 rounded bg-amber-950/80 border border-amber-400/40 text-amber-300">
              REVIEW: {reviewCount}
            </span>
          )}
        </div>
      </div>

      {/* Live neural progress scanline */}
      {isProcessing && (
        <div className="relative h-0.5 w-full bg-slate-800 rounded-full overflow-hidden mb-2 astra-scan-bar" />
      )}

      {/* Agent Node Chain */}
      <div className="grid grid-cols-2 sm:grid-cols-5 gap-1.5">
        {PIPELINE_STAGES.map((stage) => {
          const isDone = executedSet.has(stage.id);
          const isHumanWait = stage.id === "map_agent" && reviewCount > 0 && !isDone;
          const isWorking = workingStageId === stage.id;

          return (
            <div
              key={stage.id}
              title={isWorking ? `${stage.id} — currently working` : stage.id}
              data-testid={`agent-node-${stage.id}`}
              data-working={isWorking ? "true" : "false"}
              className={`rounded-md px-2 py-1 border text-left transition-all font-mono flex items-center justify-between gap-1.5 ${
                isWorking
                  ? "astra-agent-working border-cyan-300 text-cyan-100"
                  : isDone
                  ? "bg-emerald-500/15 border-emerald-400/45 text-emerald-300"
                  : isHumanWait
                  ? "bg-amber-500/15 border-amber-400/45 text-amber-300"
                  : "bg-slate-900/75 border-slate-700/70 text-slate-300"
              }`}
            >
              <div className="flex items-center gap-1.5 min-w-0 relative z-10">
                <span className="relative flex h-2 w-2 shrink-0">
                  {isWorking ? (
                    <>
                      <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-cyan-300 opacity-90" />
                      <span className="astra-beacon-flash relative inline-flex rounded-full h-2 w-2 bg-white shadow-[0_0_8px_#22d3ee]" />
                    </>
                  ) : isDone ? (
                    <span className="inline-flex rounded-full h-2 w-2 bg-emerald-400 shadow-[0_0_6px_rgba(52,211,153,0.7)]" />
                  ) : isHumanWait ? (
                    <span className="animate-pulse inline-flex rounded-full h-2 w-2 bg-amber-400" />
                  ) : (
                    <span className="inline-flex rounded-full h-2 w-2 bg-slate-600" />
                  )}
                </span>
                <span className="text-[9px] opacity-80 shrink-0">{stage.code}</span>
                <span className="text-[9.5px] font-semibold truncate">{stage.label}</span>
              </div>
              {isWorking && (
                <span className="relative z-10 text-[7.5px] font-bold px-1 py-0.2 rounded bg-cyan-300/25 border border-cyan-200/70 text-cyan-100 tracking-wider shrink-0">
                  ON
                </span>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
};
