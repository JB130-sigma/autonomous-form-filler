import React from "react";

interface SchemaSourceBadgeProps {
  schemaSource: "registry" | "inferred" | "unknown" | string;
  confidence?: number;
}

export const SchemaSourceBadge: React.FC<SchemaSourceBadgeProps> = ({
  schemaSource,
  confidence,
}) => {
  const isRegistry = schemaSource.toLowerCase() === "registry";
  const isInferred = schemaSource.toLowerCase() === "inferred";

  if (isRegistry) {
    return (
      <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-mono font-semibold bg-emerald-500/15 text-emerald-300 border border-emerald-400/40 shadow-[0_0_14px_-4px_rgba(16,185,129,0.5)]">
        <svg className="w-3.5 h-3.5 text-emerald-400" fill="currentColor" viewBox="0 0 20 20">
          <path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zm3.707-9.293a1 1 0 00-1.414-1.414L9 10.586 7.707 9.293a1 1 0 00-1.414 1.414l2 2a1 1 0 001.414 0l4-4z" clipRule="evenodd" />
        </svg>
        Registry Verified Schema
      </span>
    );
  }

  if (isInferred) {
    return (
      <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-mono font-semibold bg-amber-500/15 text-amber-300 border border-amber-400/40 shadow-[0_0_14px_-4px_rgba(245,158,11,0.5)]">
        <svg className="w-3.5 h-3.5 text-amber-400 animate-pulse" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M13 10V3L4 14h7v7l9-11h-7z" />
        </svg>
        AI Inferred Schema {confidence ? `(${(confidence * 100).toFixed(0)}% conf)` : ""}
      </span>
    );
  }

  return (
    <span className="inline-flex items-center px-2.5 py-1 rounded-full text-[11px] font-mono font-medium bg-slate-800/80 text-slate-300 border border-slate-600/60">
      Unknown Schema
    </span>
  );
};
