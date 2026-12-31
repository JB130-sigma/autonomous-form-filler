import React, { useState } from "react";

export interface ManifestEntryItem {
  field_name: string;
  value: string | null;
  source_doc?: string | null;
  confidence: number;
  schema_source?: string;
  page_number?: number | null;
  needs_review?: boolean;
  verified_by_user?: boolean;
}

interface ConfidenceSummaryProps {
  entries: ManifestEntryItem[];
  onEditField?: (fieldName: string, newValue: string) => void;
  onVerifyField?: (fieldName: string, verified: boolean) => void;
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
      badgeClass: "bg-emerald-50 text-emerald-700 border-emerald-200",
      percent,
    };
  } else if (percent >= 70) {
    return {
      tier: "medium",
      label: "Medium",
      badgeClass: "bg-amber-50 text-amber-800 border-amber-200",
      percent,
    };
  } else {
    return {
      tier: "low",
      label: "Low",
      badgeClass: "bg-red-50 text-red-700 border-red-200",
      percent,
    };
  }
}

export const ConfidenceSummary: React.FC<ConfidenceSummaryProps> = ({
  entries,
  onEditField,
  onVerifyField,
}) => {
  const [filterTier, setFilterTier] = useState<"all" | "high" | "medium" | "low" | "review" | "verified">("all");
  const [editingField, setEditingField] = useState<string | null>(null);
  const [draftValue, setDraftValue] = useState<string>("");

  if (!entries || entries.length === 0) return null;

  const stats = entries.reduce(
    (acc, entry) => {
      const tier = getConfidenceTier(entry.confidence).tier;
      acc[tier] += 1;
      if (entry.verified_by_user) acc.verified += 1;
      if (entry.needs_review || (!entry.verified_by_user && tier === "low")) acc.review += 1;
      return acc;
    },
    { high: 0, medium: 0, low: 0, review: 0, verified: 0 }
  );

  const filteredEntries = entries.filter((e) => {
    const tier = getConfidenceTier(e.confidence).tier;
    if (filterTier === "all") return true;
    if (filterTier === "verified") return Boolean(e.verified_by_user);
    if (filterTier === "review") return Boolean(e.needs_review || (!e.verified_by_user && tier === "low"));
    return tier === filterTier;
  });

  const startEdit = (entry: ManifestEntryItem) => {
    setEditingField(entry.field_name);
    setDraftValue(entry.value ?? "");
  };

  const commitEdit = (fieldName: string) => {
    onEditField?.(fieldName, draftValue);
    setEditingField(null);
  };

  return (
    <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm space-y-3 shrink-0">
      <div className="flex items-start justify-between gap-2 pb-2.5 border-b border-slate-100">
        <div>
          <h3 className="font-semibold text-sm text-slate-900 leading-tight">
            Field Confidence & Extraction Accuracy
          </h3>
          <p className="text-xs text-slate-500 mt-0.5">
            Verify important values before exporting. Low-confidence fields require manual confirmation.
          </p>
        </div>
        <span className="text-xs font-medium text-slate-700 bg-slate-100 border border-slate-200 px-2.5 py-0.5 rounded-full shrink-0">
          {entries.length} Fields
        </span>
      </div>

      {/* Summary Stat Pills */}
      <div className="grid grid-cols-3 gap-2" data-testid="confidence-stats-bar">
        <button
          type="button"
          onClick={() => setFilterTier(filterTier === "high" ? "all" : "high")}
          className={`p-2.5 rounded-lg border text-left transition-colors ${
            filterTier === "high"
              ? "bg-emerald-50 border-emerald-400 ring-1 ring-emerald-300"
              : "bg-slate-50 border-slate-200 hover:bg-emerald-50/40"
          }`}
        >
          <div className="text-[11px] font-medium text-emerald-700">High (≥90%)</div>
          <div className="text-lg font-bold text-slate-900 mt-0.5" data-testid="stat-high-count">
            {stats.high} <span className="text-xs font-normal text-slate-500">fields</span>
          </div>
        </button>

        <button
          type="button"
          onClick={() => setFilterTier(filterTier === "medium" ? "all" : "medium")}
          className={`p-2.5 rounded-lg border text-left transition-colors ${
            filterTier === "medium"
              ? "bg-amber-50 border-amber-400 ring-1 ring-amber-300"
              : "bg-slate-50 border-slate-200 hover:bg-amber-50/40"
          }`}
        >
          <div className="text-[11px] font-medium text-amber-800">Medium (70% - 89%)</div>
          <div className="text-lg font-bold text-slate-900 mt-0.5" data-testid="stat-medium-count">
            {stats.medium} <span className="text-xs font-normal text-slate-500">fields</span>
          </div>
        </button>

        <button
          type="button"
          onClick={() => setFilterTier(filterTier === "low" ? "all" : "low")}
          className={`p-2.5 rounded-lg border text-left transition-colors ${
            filterTier === "low"
              ? "bg-red-50 border-red-400 ring-1 ring-red-300"
              : "bg-slate-50 border-slate-200 hover:bg-red-50/40"
          }`}
        >
          <div className="text-[11px] font-medium text-red-700">Low / Review (&lt;70%)</div>
          <div className="text-lg font-bold text-slate-900 mt-0.5" data-testid="stat-low-count">
            {stats.low} <span className="text-xs font-normal text-slate-500">fields</span>
          </div>
        </button>
      </div>

      {/* Quick Filter Chips */}
      <div className="flex flex-wrap items-center gap-1.5 text-xs">
        {(
          [
            { id: "all", label: `All (${entries.length})` },
            { id: "review", label: `Needs Review (${stats.review})` },
            { id: "verified", label: `Verified (${stats.verified})` },
            { id: "low", label: `Low Confidence (${stats.low})` },
          ] as const
        ).map((f) => (
          <button
            key={f.id}
            type="button"
            onClick={() => setFilterTier(f.id)}
            className={`px-2.5 py-1 rounded-full border font-medium transition-colors ${
              filterTier === f.id
                ? "bg-blue-600 border-blue-600 text-white"
                : "bg-white border-slate-200 text-slate-600 hover:bg-slate-50"
            }`}
          >
            {f.label}
          </button>
        ))}
      </div>

      {/* Structured Field List */}
      <div className="max-h-72 overflow-y-auto divide-y divide-slate-100 rounded-lg border border-slate-200">
        {filteredEntries.length === 0 ? (
          <div className="p-4 text-center text-xs text-slate-500">
            No fields match the selected filter.
          </div>
        ) : (
          filteredEntries.map((entry, idx) => {
            const { label, badgeClass, percent } = getConfidenceTier(entry.confidence);
            const isEditing = editingField === entry.field_name;
            return (
              <div
                key={`${entry.field_name}-${idx}`}
                data-testid={`manifest-row-${entry.field_name}`}
                className="p-3 hover:bg-slate-50 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs transition-colors"
              >
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="font-semibold text-slate-900">
                      {entry.field_name}
                    </span>
                    {entry.verified_by_user && (
                      <span className="px-1.5 py-0.5 rounded-full text-[10px] font-medium bg-blue-50 text-blue-700 border border-blue-200">
                        Verified by user
                      </span>
                    )}
                    {!entry.verified_by_user && entry.needs_review && (
                      <span className="px-1.5 py-0.5 rounded-full text-[10px] font-medium bg-amber-50 text-amber-800 border border-amber-200">
                        Needs verification
                      </span>
                    )}
                  </div>

                  {isEditing ? (
                    <div className="mt-1.5 flex items-center gap-1.5">
                      <input
                        type="text"
                        value={draftValue}
                        onChange={(e) => setDraftValue(e.target.value)}
                        onKeyDown={(e) => {
                          if (e.key === "Enter") commitEdit(entry.field_name);
                          if (e.key === "Escape") setEditingField(null);
                        }}
                        aria-label={`Edit ${entry.field_name}`}
                        className="flex-1 text-xs px-2 py-1 border border-blue-400 rounded-md bg-white text-slate-900 focus:outline-none"
                        autoFocus
                      />
                      <button
                        type="button"
                        onClick={() => commitEdit(entry.field_name)}
                        className="px-2 py-1 rounded-md bg-blue-600 text-white text-[11px] font-medium hover:bg-blue-700"
                      >
                        Save
                      </button>
                      <button
                        type="button"
                        onClick={() => setEditingField(null)}
                        className="px-2 py-1 rounded-md border border-slate-200 bg-white text-slate-600 text-[11px]"
                      >
                        Cancel
                      </button>
                    </div>
                  ) : (
                    <div className="text-slate-600 mt-0.5 flex flex-wrap items-center gap-x-2">
                      <span className="text-slate-900 font-medium break-all">
                        {entry.value || "(blank)"}
                      </span>
                      {entry.source_doc && (
                        <span className="text-slate-400 text-[11px] truncate max-w-[200px]">
                          Source: {entry.source_doc}
                        </span>
                      )}
                    </div>
                  )}
                </div>

                <div className="flex items-center gap-1.5 shrink-0">
                  <span
                    data-testid={`badge-${entry.field_name}`}
                    className={`inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-semibold border ${badgeClass}`}
                  >
                    {label} ({percent}%)
                  </span>
                  {onEditField && !isEditing && (
                    <button
                      type="button"
                      onClick={() => startEdit(entry)}
                      className="px-2 py-1 rounded-md border border-slate-200 bg-white hover:bg-slate-100 text-[11px] font-medium text-slate-700"
                    >
                      Edit
                    </button>
                  )}
                  {onVerifyField && !isEditing && (
                    <button
                      type="button"
                      onClick={() => onVerifyField(entry.field_name, !entry.verified_by_user)}
                      className={`px-2 py-1 rounded-md border text-[11px] font-medium transition-colors ${
                        entry.verified_by_user
                          ? "bg-blue-50 border-blue-200 text-blue-700"
                          : "bg-white border-slate-200 text-slate-600 hover:bg-emerald-50 hover:text-emerald-700 hover:border-emerald-200"
                      }`}
                    >
                      {entry.verified_by_user ? "Verified" : "Verify"}
                    </button>
                  )}
                </div>
              </div>
            );
          })
        )}
      </div>
    </div>
  );
};
