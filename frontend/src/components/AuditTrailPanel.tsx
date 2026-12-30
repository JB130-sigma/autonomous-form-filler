import React, { useState, useEffect, useCallback } from "react";

export interface AuditEventItem {
  id: number;
  execution_id: string;
  agent_name: string;
  model_identifier?: string | null;
  execution_status: string;
  confidence_score?: number | null;
  duration_ms?: number | null;
  human_decision?: string | null;
  error_details?: string | null;
  timestamp?: string | null;
}

interface AuditTrailPanelProps {
  sessionId: string | null;
  apiBase: string;
  buildAuthHeaders: () => Promise<Record<string, string>>;
  refreshKey?: number;
}

export const AuditTrailPanel: React.FC<AuditTrailPanelProps> = ({
  sessionId,
  apiBase,
  buildAuthHeaders,
  refreshKey = 0,
}) => {
  const [events, setEvents] = useState<AuditEventItem[]>([]);
  const [loading, setLoading] = useState<boolean>(false);
  const [open, setOpen] = useState<boolean>(false);

  const loadAudit = useCallback(async () => {
    if (!sessionId) {
      setEvents([]);
      return;
    }
    const headers = await buildAuthHeaders();
    if (!headers.Authorization) return;
    setLoading(true);
    try {
      const resp = await fetch(`${apiBase}/audit/${sessionId}`, { headers });
      if (resp.ok) {
        const data = await resp.json();
        setEvents(data.events || []);
      }
    } catch {
      // non-fatal
    } finally {
      setLoading(false);
    }
  }, [sessionId, apiBase, buildAuthHeaders]);

  useEffect(() => {
    setEvents([]);
    loadAudit();
  }, [loadAudit, refreshKey]);

  if (!sessionId) return null;

  return (
    <div className="bg-white border border-slate-200 rounded-xl shadow-sm shrink-0 overflow-hidden">
      <div className="px-4 py-2.5 flex items-center justify-between gap-2">
        <button
          type="button"
          onClick={() => setOpen((v) => !v)}
          className="flex items-center gap-2 text-left text-xs font-semibold text-slate-800 hover:text-slate-950"
        >
          <span>{open ? "▾" : "▸"}</span>
          <span>Technical Audit Log ({events.length})</span>
        </button>
        <button
          type="button"
          onClick={loadAudit}
          disabled={loading}
          className="text-xs font-medium text-blue-600 hover:text-blue-700 disabled:opacity-50"
        >
          {loading ? "Syncing..." : "Refresh"}
        </button>
      </div>
      {open && (
        <div className="px-4 pb-3 border-t border-slate-100 pt-2">
          {events.length === 0 ? (
            <p className="text-xs text-slate-500">
              No execution audit events recorded yet for this application.
            </p>
          ) : (
            <div className="max-h-48 overflow-y-auto space-y-1.5 text-xs">
              {events.map((ev) => (
                <div
                  key={ev.id}
                  className="px-2.5 py-2 rounded-lg bg-slate-50 border border-slate-200 flex flex-col gap-0.5"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-[11px] font-semibold text-slate-900 truncate">
                      {ev.agent_name}
                    </span>
                    <span
                      className={`px-2 py-0.5 rounded-full text-[10px] font-semibold ${
                        ev.execution_status === "failed" || ev.execution_status === "blocked"
                          ? "bg-red-50 text-red-700 border border-red-200"
                          : ev.execution_status === "review_required"
                          ? "bg-amber-50 text-amber-800 border border-amber-200"
                          : "bg-emerald-50 text-emerald-700 border border-emerald-200"
                      }`}
                    >
                      {ev.execution_status}
                    </span>
                  </div>
                  <div className="text-[11px] text-slate-500 flex justify-between">
                    <span>{ev.model_identifier || "system"}</span>
                    <span>
                      {ev.confidence_score != null
                        ? `${Math.round(ev.confidence_score * 100)}% conf`
                        : ""}
                      {ev.duration_ms != null ? ` · ${ev.duration_ms}ms` : ""}
                    </span>
                  </div>
                  {ev.human_decision && (
                    <div className="text-[11px] text-blue-700 truncate">
                      Decision: {ev.human_decision}
                    </div>
                  )}
                  {ev.error_details && (
                    <div className="text-[11px] text-red-700 truncate">
                      Error: {ev.error_details}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
};
