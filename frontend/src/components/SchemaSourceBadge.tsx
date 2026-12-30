import React from "react";

interface SchemaSourceBadgeProps {
  schemaSource: "registry" | "inferred" | "unknown" | string;
  confidence?: number;
}

export const SchemaSourceBadge: React.FC<SchemaSourceBadgeProps> = ({
  schemaSource,
  confidence,
}) => {
  const src = (schemaSource || "unknown").toLowerCase();
  const isRegistry = src === "registry";
  const isInferred = src.includes("inferred");

  if (isRegistry) {
    return (
      <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium bg-emerald-50 text-emerald-700 border border-emerald-200">
        <svg className="w-3.5 h-3.5 text-emerald-600" fill="currentColor" viewBox="0 0 20 20">
          <path
            fillRule="evenodd"
            d="M10 18a8 8 0 100-16 8 8 0 000 16zm3.707-9.293a1 1 0 00-1.414-1.414L9 10.586 7.707 9.293a1 1 0 00-1.414 1.414l2 2a1 1 0 001.414 0l4-4z"
            clipRule="evenodd"
          />
        </svg>
        Verified Template
      </span>
    );
  }

  if (isInferred) {
    return (
      <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium bg-amber-50 text-amber-800 border border-amber-200">
        <svg className="w-3.5 h-3.5 text-amber-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M13 10V3L4 14h7v7l9-11h-7z" />
        </svg>
        AI Inferred {confidence ? `(${(confidence * 100).toFixed(0)}%)` : ""}
      </span>
    );
  }

  return (
    <span className="inline-flex items-center px-2.5 py-1 rounded-full text-xs font-medium bg-slate-100 text-slate-600 border border-slate-200">
      Custom Form
    </span>
  );
};
