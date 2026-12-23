import React, { useState } from "react";

export interface ManifestEntryItem {
  field_name: string;
  value: string | null;
  source_doc?: string | null;
  confidence: number;
  schema_source?: string;
  page_number?: number | null;
  needs_review?: boolean;
}

interface ConfidenceSummaryProps {
  entries: ManifestEntryItem[];
}

export function getConfidenceTier(conf: number): {
  tier: "high" | "medium" | "low";
  label: string;
  badgeClass: string;
  percent: number;
} {
  const percent = conf <= 1.0 ? Math.round(conf * 100) : Math.round(conf);
  if (percent >= 90) {
    return {
      tier: "high",
      label: "High",
      badgeClass: "bg-emerald-500/20 text-emerald-200 border-emerald-400/50",
      percent,
    };
  } else if (percent >= 70) {
    return {
      tier: "medium",
      label: "Medium",
      badgeClass: "bg-amber-500/20 text-amber-200 border-amber-400/50",
      percent,
    };
  } else {
    return {
      tier: "low",
      label: "Low",
      badgeClass: "bg-rose-500/20 text-rose-200 border-rose-400/50",
      percent,
    };
  }
}

export const ConfidenceSummary: React.FC<ConfidenceSummaryProps> = ({ entries }) => {
  const [filterTier, setFilterTier] = useState<"all" | "high" | "medium" | "low">("all");

  if (!entries || entries.length === 0) return null;

  const stats = entries.reduce(
    (acc, entry) => {
      const tier = getConfidenceTier(entry.confidence).tier;
      acc[tier] += 1;
      return acc;
    },
    { high: 0, medium: 0, low: 0 }
  );

  const filteredEntries = filterTier === "all"
    ? entries
    : entries.filter((e) => getConfidenceTier(e.confidence).tier === filterTier);

  return (
    <div className="astra-panel astra-enter rounded-xl p-3 space-y-2 shrink-0">
      <div className="flex items-center justify-between pb-1.5 border-b border-slate-700/70">
        <div>
          <h3 className="font-bold text-xs text-cyan-200 leading-tight font-mono tracking-wide">
            Field Confidence & Extraction Accuracy
          </h3>
          <p className="text-[10px] text-slate-300 leading-tight">
            Audit scores evaluated against OCR, document provenance, and rule validators.
          </p>
        </div>
        <span className="text-[10px] font-mono font-semibold text-cyan-200 bg-cyan-500/15 border border-cyan-400/40 px-2 py-0.5 rounded-full shrink-0">
          {entries.length} Fields
        </span>
      </div>

      {/* Summary Stat Pills */}
      <div className="grid grid-cols-3 gap-2" data-testid="confidence-stats-bar">
        <button
          type="button"
          onClick={() => setFilterTier(filterTier === "high" ? "all" : "high")}
          className={`p-2 rounded-lg border text-left transition-all ${
            filterTier === "high"
              ? "bg-emerald-500/25 border-emerald-400 ring-1 ring-emerald-300/60"
              : "bg-emerald-950/50 border-emerald-500/35 hover:bg-emerald-500/15"
          }`}
        >
          <div className="text-[9px] font-mono font-semibold text-emerald-300 uppercase tracking-wider truncate">
            High (≥90%)
          </div>
          <div className="text-base font-bold text-emerald-100 mt-0.5" data-testid="stat-high-count">
            {stats.high} <span className="text-[10px] font-normal text-emerald-300">fields</span>
          </div>
        </button>

        <button
          type="button"
          onClick={() => setFilterTier(filterTier === "medium" ? "all" : "medium")}
          className={`p-2 rounded-lg border text-left transition-all ${
            filterTier === "medium"
              ? "bg-amber-500/25 border-amber-400 ring-1 ring-amber-300/60"
              : "bg-amber-950/50 border-amber-500/35 hover:bg-amber-500/15"
          }`}
        >
          <div className="text-[9px] font-mono font-semibold text-amber-300 uppercase tracking-wider truncate">
            Medium (70% - 89%)
          </div>
          <div className="text-base font-bold text-amber-100 mt-0.5" data-testid="stat-medium-count">
            {stats.medium} <span className="text-[10px] font-normal text-amber-300">fields</span>
          </div>
        </button>

        <button
          type="button"
          onClick={() => setFilterTier(filterTier === "low" ? "all" : "low")}
          className={`p-2 rounded-lg border text-left transition-all ${
            filterTier === "low"
              ? "bg-rose-500/25 border-rose-400 ring-1 ring-rose-300/60"
              : "bg-rose-950/50 border-rose-500/35 hover:bg-rose-500/15"
          }`}
        >
          <div className="text-[9px] font-mono font-semibold text-rose-300 uppercase tracking-wider truncate">
            Low / Review (&lt;70%)
          </div>
          <div className="text-base font-bold text-rose-100 mt-0.5" data-testid="stat-low-count">
            {stats.low} <span className="text-[10px] font-normal text-rose-300">fields</span>
          </div>
        </button>
      </div>

      {/* Field List */}
      <div className="max-h-40 overflow-y-auto divide-y divide-slate-800/90 rounded-lg border border-slate-700/70 bg-slate-950/60">
        {filteredEntries.map((entry, idx) => {
          const { label, badgeClass, percent } = getConfidenceTier(entry.confidence);
          return (
            <div
              key={idx}
              data-testid={`manifest-row-${entry.field_name}`}
              className="p-2 hover:bg-cyan-500/10 flex items-center justify-between text-[11px] transition-colors"
            >
              <div className="min-w-0 pr-2">
                <div className="font-semibold text-slate-100 font-mono truncate">
                  {entry.field_name}
                </div>
                <div className="text-slate-300 truncate mt-0.5 text-[10px]">
                  Value: <span className="font-mono text-cyan-200">{entry.value || "(blank)"}</span>
                  {entry.source_doc && (
                    <span className="ml-1.5 text-slate-400 text-[9px]">
                      via {entry.source_doc}
                    </span>
                  )}
                </div>
              </div>

              <div className="flex items-center gap-1 shrink-0">
                <span
                  data-testid={`badge-${entry.field_name}`}
                  className={`inline-flex items-center px-1.5 py-0.5 rounded-full text-[10px] font-mono font-bold border ${badgeClass}`}
                >
                  {label} ({percent}%)
                </span>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};
