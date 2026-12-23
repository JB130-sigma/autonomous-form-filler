const _rawApiBase = (
  (import.meta.env.VITE_API_BASE as string | undefined) ||
  "http://localhost:8000/api/v1"
)
  .trim()
  .replace(/\/+$/, "");

// Auto-append /api/v1 if user entered only the backend origin (e.g. https://xxx.onrender.com)
export const API_BASE = /\/api\/v1$/i.test(_rawApiBase)
  ? _rawApiBase
  : `${_rawApiBase}/api/v1`;

export const API_ORIGIN = API_BASE.replace(/\/api\/v1\/?$/i, "");

export function resolveApiUrl(pathOrUrl: string): string {
  if (!pathOrUrl) return "";
  if (/^https?:\/\//i.test(pathOrUrl)) return pathOrUrl;
  return `${API_ORIGIN}${pathOrUrl.startsWith("/") ? "" : "/"}${pathOrUrl}`;
}
