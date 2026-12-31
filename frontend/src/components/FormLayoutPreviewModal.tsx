import React, { useState, useEffect } from "react";
import { API_BASE } from "../config";

export interface FieldMeta {
  id: string;
  page: number;
  label_text?: string;
  field_type: string;
  geometry: [number, number, number, number];
  max_chars?: number | null;
  is_protected?: boolean;
  semantic_type?: string | null;
}

interface FormLayoutPreviewModalProps {
  sessionId: string;
  isOpen: boolean;
  onClose: () => void;
  totalPages?: number;
  authToken?: string | null;
}

export const FormLayoutPreviewModal: React.FC<FormLayoutPreviewModalProps> = ({
  sessionId,
  isOpen,
  onClose,
  totalPages = 1,
  authToken,
}) => {
  const [currentPage, setCurrentPage] = useState<number>(0);
  const [zoomLevel, setZoomLevel] = useState<number>(100);
  const [fields, setFields] = useState<FieldMeta[]>([]);
  const [selectedField, setSelectedField] = useState<FieldMeta | null>(null);
  const [imageUrl, setImageUrl] = useState<string | null>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  // Fetch metadata once when opened
  useEffect(() => {
    if (!isOpen || !sessionId) return;
    const fetchMetadata = async () => {
      try {
        const headers: Record<string, string> = {};
        if (authToken) headers["Authorization"] = `Bearer ${authToken}`;

        const res = await fetch(`${API_BASE}/process/preview-metadata/${sessionId}`, { headers });
        if (res.ok) {
          const data = await res.json();
          setFields(data.fields || []);
        }
      } catch (err) {
        console.warn("Could not fetch preview metadata", err);
      }
    };
    fetchMetadata();
  }, [isOpen, sessionId, authToken]);

  // Fetch page image blob when page changes
  useEffect(() => {
    if (!isOpen || !sessionId) return;
    setLoading(true);
    setError(null);
    setSelectedField(null);

    const fetchPageImage = async () => {
      try {
        const headers: Record<string, string> = {};
        if (authToken) headers["Authorization"] = `Bearer ${authToken}`;

        const res = await fetch(`${API_BASE}/process/preview-page/${sessionId}/${currentPage}`, { headers });
        if (!res.ok) throw new Error(`Failed to load page ${currentPage + 1} layout preview`);
        const blob = await res.blob();
        const objectUrl = URL.createObjectURL(blob);
        setImageUrl(objectUrl);
      } catch (e: any) {
        setError(e.message || "Failed to load page preview");
      } finally {
        setLoading(false);
      }
    };

    fetchPageImage();

    return () => {
      if (imageUrl) URL.revokeObjectURL(imageUrl);
    };
  }, [isOpen, sessionId, currentPage, authToken]);

  if (!isOpen) return null;

  const pageFields = fields.filter((f) => f.page === currentPage);
  const maxPages = totalPages > 0 ? totalPages : 1;

  return (
    <div
      data-testid="layout-preview-modal"
      className="fixed inset-0 z-50 bg-black/60 backdrop-blur-xs flex items-center justify-center p-4 sm:p-6"
    >
      <div className="bg-white rounded-2xl shadow-2xl border border-gray-200 w-full max-w-6xl h-[90vh] flex flex-col overflow-hidden">
        {/* Modal Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-gray-200 bg-gray-50/80">
          <div className="flex items-center gap-3">
            <div className="h-8 w-8 rounded-lg bg-indigo-600 text-white flex items-center justify-center font-bold text-sm">
              ◫
            </div>
            <div>
              <h2 className="text-base font-bold text-gray-900">
                Form Layout & Geometry Inspector
              </h2>
              <p className="text-xs text-gray-500">
                Visual overlay showing detected field boxes, comb cells, and coordinates
              </p>
            </div>
          </div>

          {/* Controls: Page navigation, zoom & close */}
          <div className="flex items-center gap-4">
            <div className="flex items-center gap-1.5 bg-white border border-gray-300 rounded-lg px-2 py-1 text-xs">
              <button
                type="button"
                disabled={currentPage <= 0}
                onClick={() => setCurrentPage((p) => Math.max(0, p - 1))}
                className="px-2 py-0.5 font-bold hover:bg-gray-100 rounded disabled:opacity-30"
              >
                ◀
              </button>
              <span className="font-semibold text-gray-700">
                Page {currentPage + 1} of {maxPages}
              </span>
              <button
                type="button"
                disabled={currentPage >= maxPages - 1}
                onClick={() => setCurrentPage((p) => Math.min(maxPages - 1, p + 1))}
                className="px-2 py-0.5 font-bold hover:bg-gray-100 rounded disabled:opacity-30"
              >
                ▶
              </button>
            </div>

            <div className="flex items-center gap-1 bg-white border border-gray-300 rounded-lg px-2 py-1 text-xs">
              <button
                type="button"
                onClick={() => setZoomLevel((z) => Math.max(50, z - 25))}
                className="px-2 py-0.5 font-bold hover:bg-gray-100 rounded"
              >
                -
              </button>
              <span className="w-12 text-center font-semibold text-gray-700">{zoomLevel}%</span>
              <button
                type="button"
                onClick={() => setZoomLevel((z) => Math.min(200, z + 25))}
                className="px-2 py-0.5 font-bold hover:bg-gray-100 rounded"
              >
                +
              </button>
              <button
                type="button"
                onClick={() => setZoomLevel(100)}
                className="ml-1 text-[10px] text-gray-500 hover:text-gray-900 underline"
              >
                Reset
              </button>
            </div>

            <button
              type="button"
              onClick={onClose}
              className="text-gray-400 hover:text-gray-700 font-bold text-lg p-1"
            >
              ✕
            </button>
          </div>
        </div>

        {/* Modal Body: Left: Canvas Image / Right: Field Inspector Sidebar */}
        <div className="flex-1 flex overflow-hidden">
          {/* Main Viewer Area */}
          <div className="flex-1 overflow-auto bg-gray-100 p-6 flex items-center justify-center">
            {loading && (
              <div className="text-gray-500 text-xs flex items-center gap-2">
                <span className="animate-spin text-indigo-600 font-bold text-base">◌</span>
                Rendering annotated layout preview...
              </div>
            )}
            {error && (
              <div className="bg-red-50 border border-red-200 text-red-700 text-xs p-4 rounded-lg">
                {error}
              </div>
            )}
            {!loading && !error && imageUrl && (
              <div
                style={{ transform: `scale(${zoomLevel / 100})`, transformOrigin: "center top" }}
                className="transition-transform duration-150 ease-out shadow-lg rounded border border-gray-300 bg-white"
              >
                <img
                  data-testid="annotated-page-img"
                  src={imageUrl}
                  alt={`Page ${currentPage + 1} layout preview`}
                  className="max-w-none block"
                />
              </div>
            )}
          </div>

          {/* Right Sidebar: Field Inspector */}
          <div className="w-80 border-l border-gray-200 bg-white flex flex-col overflow-hidden">
            <div className="p-4 border-b border-gray-100 bg-gray-50">
              <h3 className="font-bold text-xs uppercase tracking-wider text-gray-700">
                Detected Fields ({pageFields.length})
              </h3>
              <p className="text-[11px] text-gray-500 mt-0.5">
                Click any field below to inspect bounding geometry and constraints.
              </p>
            </div>

            {/* Selected Field Inspector Card */}
            {selectedField ? (
              <div
                data-testid="field-inspector-card"
                className="p-4 bg-indigo-50/70 border-b border-indigo-100 text-xs space-y-2"
              >
                <div className="flex items-center justify-between">
                  <span className="font-bold text-indigo-950 font-mono">{selectedField.id}</span>
                  <span className="px-1.5 py-0.5 bg-indigo-200 text-indigo-800 rounded font-semibold text-[10px] uppercase">
                    {selectedField.field_type}
                  </span>
                </div>
                {selectedField.label_text && (
                  <div className="text-gray-700">
                    <span className="font-semibold text-gray-600">Label: </span>
                    {selectedField.label_text}
                  </div>
                )}
                {selectedField.semantic_type && (
                  <div className="text-gray-700">
                    <span className="font-semibold text-gray-600">Ontology: </span>
                    <code className="text-[11px] text-indigo-700">{selectedField.semantic_type}</code>
                  </div>
                )}
                <div className="text-gray-600 font-mono text-[11px]">
                  BBox: [{selectedField.geometry.map((n) => Math.round(n)).join(", ")}]
                </div>
                {selectedField.max_chars != null && (
                  <div className="text-gray-700">
                    <span className="font-semibold text-gray-600">Capacity: </span>
                    {selectedField.max_chars} chars
                  </div>
                )}
                {selectedField.is_protected && (
                  <div className="text-red-700 font-semibold text-[11px] bg-red-100 px-2 py-0.5 rounded inline-block">
                    Protected (Never Overwritten)
                  </div>
                )}
              </div>
            ) : (
              <div className="p-3 text-[11px] text-gray-400 italic bg-gray-50/50 border-b border-gray-100">
                Select a field below to view metadata.
              </div>
            )}

            {/* Scrollable list of fields */}
            <div className="flex-1 overflow-y-auto divide-y divide-gray-100">
              {pageFields.length === 0 ? (
                <div className="p-4 text-xs text-gray-400 italic text-center">
                  No fields detected on this page.
                </div>
              ) : (
                pageFields.map((f) => (
                  <button
                    key={f.id}
                    type="button"
                    onClick={() => setSelectedField(f)}
                    className={`w-full text-left p-3 text-xs transition-colors hover:bg-indigo-50/40 flex items-center justify-between ${
                      selectedField?.id === f.id ? "bg-indigo-50 border-l-4 border-indigo-600" : ""
                    }`}
                  >
                    <div className="min-w-0 pr-2">
                      <div className="font-semibold text-gray-900 truncate">{f.id}</div>
                      <div className="text-[11px] text-gray-500 truncate">
                        {f.label_text || f.semantic_type || "Unlabeled Field"}
                      </div>
                    </div>
                    <span className="text-[10px] font-mono font-medium px-1.5 py-0.5 bg-gray-100 text-gray-600 rounded shrink-0">
                      {f.field_type}
                    </span>
                  </button>
                ))
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
