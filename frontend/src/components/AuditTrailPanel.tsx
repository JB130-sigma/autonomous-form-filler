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

  const loadAudit = useCallback(async () => {
    if (!sessionId) return;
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
    loadAudit();
  }, [loadAudit, refreshKey]);

  if (!sessionId) return null;

  return (
    <div className="astra-panel rounded-xl p-3 shrink-0">
      <div className="flex items-center justify-between mb-1.5">
        <h3 className="text-xs font-bold text-cyan-200 font-mono tracking-wide">
          Model & Agent Audit Trail ({events.length})
        </h3>
        <button
          type="button"
          onClick={loadAudit}
          disabled={loading}
          className="text-[10px] font-mono text-cyan-400 hover:text-cyan-300 hover:underline disabled:opacity-50"
        >
          {loading ? "Syncing…" : "Refresh"}
        </button>
      </div>
      {events.length === 0 ? (
        <p className="text-[10px] text-slate-500 italic font-mono">
          No persisted audit events yet for this session.
        </p>
      ) : (
        <div className="max-h-36 overflow-y-auto space-y-1 text-[10px]">
          {events.map((ev) => (
            <div key={ev.id} className="px-2 py-1 rounded bg-slate-900/75 border border-slate-700/70 flex flex-col gap-0.5">
              <div className="flex items-center justify-between">
                <span className="font-mono font-semibold text-slate-100">{ev.agent_name}</span>
                <span
                  className={`px-1.5 rounded font-mono font-semibold ${
                    ev.execution_status === "failed" || ev.execution_status === "blocked"
                      ? "bg-red-500/20 text-red-300 border border-red-400/30"
                      : ev.execution_status === "review_required"
                      ? "bg-amber-500/20 text-amber-300 border border-amber-400/30"
                      : "bg-emerald-500/20 text-emerald-300 border border-emerald-400/30"
                  }`}
                >
                  {ev.execution_status}
                </span>
              </div>
              <div className="text-slate-400 flex justify-between font-mono">
                <span>{ev.model_identifier || "system"}</span>
                <span>
                  {ev.confidence_score != null ? `conf ${Math.round(ev.confidence_score * 100)}%` : ""}
                  {ev.duration_ms != null ? ` • ${ev.duration_ms}ms` : ""}
                </span>
              </div>
              {ev.human_decision && (
                <div className="text-cyan-300 truncate font-mono">Decision: {ev.human_decision}</div>
              )}
              {ev.error_details && (
                <div className="text-red-300 truncate font-mono">Error: {ev.error_details}</div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
