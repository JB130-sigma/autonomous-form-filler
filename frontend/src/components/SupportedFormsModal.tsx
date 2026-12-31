import React, { useEffect, useMemo, useState } from "react";

export interface SupportedFormItem {
  form_type: string;
  display_name: string;
  domain: string;
  tier: number;
  required_doc_count: number;
  key_field_count: number;
  official_url: string;
  url_type?: "pdf" | "download_page" | "online_only";
  download_note?: string;
}

interface SupportedFormsModalProps {
  isOpen: boolean;
  onClose: () => void;
  apiBase: string;
}

export const SupportedFormsModal: React.FC<SupportedFormsModalProps> = ({
  isOpen,
  onClose,
  apiBase,
}) => {
  const [forms, setForms] = useState<SupportedFormItem[]>([]);
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState<string>("");
  const [domainFilter, setDomainFilter] = useState<string>("All");

  useEffect(() => {
    if (!isOpen) return;
    let cancelled = false;
    setLoading(true);
    setError(null);
    fetch(`${apiBase}/forms/supported`)
      .then(async (resp) => {
        if (!resp.ok) throw new Error(`Failed to load supported forms (${resp.status})`);
        return resp.json();
      })
      .then((data) => {
        if (!cancelled) {
          setForms(Array.isArray(data.forms) ? data.forms : []);
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Could not load supported forms.");
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [isOpen, apiBase]);

  const domains = useMemo(() => {
    const unique = Array.from(new Set(forms.map((f) => f.domain))).sort();
    return ["All", ...unique];
  }, [forms]);

  const filteredForms = useMemo(() => {
    const q = search.trim().toLowerCase();
    return forms.filter((f) => {
      if (domainFilter !== "All" && f.domain !== domainFilter) return false;
      if (!q) return true;
      return (
        f.display_name.toLowerCase().includes(q) ||
        f.form_type.toLowerCase().includes(q) ||
        f.domain.toLowerCase().includes(q)
      );
    });
  }, [forms, search, domainFilter]);

  if (!isOpen) return null;

  return (
    <div
      className="fixed inset-0 z-50 bg-slate-900/50 backdrop-blur-xs flex items-center justify-center p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="supported-forms-title"
      data-testid="supported-forms-modal"
    >
      <div className="bg-white border border-slate-200 rounded-2xl shadow-xl w-full max-w-4xl max-h-[85vh] flex flex-col overflow-hidden">
        {/* Header */}
        <div className="px-5 py-4 border-b border-slate-200 flex items-start justify-between gap-3 shrink-0">
          <div>
            <h2 id="supported-forms-title" className="text-base font-bold text-slate-900">
              Supported Offline Forms ({forms.length})
            </h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Verified templates registered in the agentic system with official portal links. Any custom or unknown PDF/image form is also supported via AI & OCR.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close supported forms dialog"
            className="px-2.5 py-1 rounded-lg border border-slate-200 text-slate-500 hover:text-slate-900 hover:bg-slate-100 text-sm font-semibold"
          >
            ✕
          </button>
        </div>

        {/* Search & Domain Filter */}
        <div className="px-5 py-3 bg-slate-50 border-b border-slate-200 flex flex-col sm:flex-row gap-2.5 shrink-0">
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search forms by name, code, or domain (e.g., PAN, ITR, Loan, RTO)..."
            aria-label="Search supported forms"
            className="flex-1 text-xs px-3 py-2 bg-white border border-slate-300 rounded-lg text-slate-900 focus:outline-none focus:border-blue-500"
          />
          <select
            value={domainFilter}
            onChange={(e) => setDomainFilter(e.target.value)}
            aria-label="Filter by domain"
            className="text-xs px-3 py-2 bg-white border border-slate-300 rounded-lg text-slate-900 focus:outline-none focus:border-blue-500"
          >
            {domains.map((d) => (
              <option key={d} value={d}>
                {d === "All" ? `All Domains (${forms.length})` : d}
              </option>
            ))}
          </select>
        </div>

        {/* Body */}
        <div className="flex-1 overflow-y-auto p-5">
          {loading && (
            <div className="py-10 text-center text-xs text-slate-500">
              Loading registered forms...
            </div>
          )}
          {error && (
            <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-red-700 text-xs">
              {error}
            </div>
          )}
          {!loading && !error && filteredForms.length === 0 && (
            <div className="py-10 text-center text-xs text-slate-500">
              No registered forms match "{search}". You can still upload any custom blank PDF or image directly in Step 1.
            </div>
          )}
          {!loading && !error && filteredForms.length > 0 && (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {filteredForms.map((form) => (
                <div
                  key={form.form_type}
                  className="p-3.5 rounded-xl border border-slate-200 bg-white hover:border-blue-300 transition-colors flex flex-col gap-2"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <h3 className="text-xs font-semibold text-slate-900 leading-snug">
                        {form.display_name}
                      </h3>
                      <div className="text-[10px] font-mono text-slate-400 mt-0.5 truncate">
                        {form.form_type}
                      </div>
                    </div>
                    <span className="shrink-0 text-[10px] font-medium px-2 py-0.5 rounded-full bg-slate-100 text-slate-600 border border-slate-200">
                      Tier {form.tier}
                    </span>
                  </div>

                  <div className="flex flex-wrap items-center gap-2 text-[11px] text-slate-600">
                    <span className="px-2 py-0.5 rounded bg-blue-50 text-blue-700 border border-blue-100 font-medium">
                      {form.domain}
                    </span>
                    <span
                      className={
                        form.url_type === "pdf"
                          ? "px-2 py-0.5 rounded bg-emerald-50 text-emerald-700 border border-emerald-200 font-medium"
                          : form.url_type === "online_only"
                            ? "px-2 py-0.5 rounded bg-slate-100 text-slate-600 border border-slate-200 font-medium"
                            : "px-2 py-0.5 rounded bg-amber-50 text-amber-700 border border-amber-200 font-medium"
                      }
                    >
                      {form.download_note ||
                        (form.url_type === "pdf"
                          ? "Direct PDF"
                          : form.url_type === "online_only"
                            ? "Online Portal Only"
                            : "Official Download Page")}
                    </span>
                    <span>{form.required_doc_count} docs</span>
                    <span>·</span>
                    <span>{form.key_field_count} fields</span>
                  </div>

                  <a
                    href={form.official_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="mt-auto inline-flex items-center gap-1 text-[11px] font-medium text-blue-600 hover:text-blue-700 hover:underline truncate"
                  >
                    <span className="truncate">
                      {form.url_type === "pdf"
                        ? "Open Form PDF"
                        : form.url_type === "online_only"
                          ? "Open Portal"
                          : "Open Download Page"}
                    </span>
                    <span aria-hidden="true">↗</span>
                  </a>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="px-5 py-3 border-t border-slate-200 bg-slate-50 flex items-center justify-between text-xs text-slate-600 shrink-0">
          <span>
            Showing {filteredForms.length} of {forms.length} registered offline forms
          </span>
          <button
            type="button"
            onClick={onClose}
            className="px-3.5 py-1.5 rounded-lg bg-slate-900 text-white font-medium hover:bg-slate-800"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
};
