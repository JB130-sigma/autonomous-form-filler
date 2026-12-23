import React, { useEffect, useRef, useState } from "react";

interface GoogleSignInButtonProps {
  apiBase: string;
  onSuccess: (payload: { access_token: string; refresh_token?: string; username: string }) => void;
  onError: (msg: string) => void;
}

declare global {
  interface Window {
    google?: {
      accounts?: {
        id?: {
          initialize: (cfg: { client_id: string; callback: (resp: { credential?: string }) => void }) => void;
          renderButton: (el: HTMLElement, opts: Record<string, unknown>) => void;
        };
      };
    };
  }
}

export const GoogleSignInButton: React.FC<GoogleSignInButtonProps> = ({
  apiBase,
  onSuccess,
  onError,
}) => {
  const btnRef = useRef<HTMLDivElement | null>(null);
  const [clientId, setClientId] = useState<string | null>(
    (import.meta.env.VITE_GOOGLE_CLIENT_ID as string | undefined) || null
  );
  const [enabled, setEnabled] = useState<boolean>(Boolean(import.meta.env.VITE_GOOGLE_CLIENT_ID));
  const [checked, setChecked] = useState<boolean>(false);

  useEffect(() => {
    let cancelled = false;
    fetch(`${apiBase}/auth/google/config`)
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (!cancelled && data) {
          if (data.client_id) {
            setClientId(data.client_id);
            setEnabled(Boolean(data.enabled));
          } else {
            setEnabled(false);
          }
        }
      })
      .catch(() => {
        // leave env value if backend unreachable
      })
      .finally(() => {
        if (!cancelled) setChecked(true);
      });
    return () => {
      cancelled = true;
    };
  }, [apiBase]);

  useEffect(() => {
    if (!enabled || !clientId || !btnRef.current) return;

    const tryInit = () => {
      const gis = window.google?.accounts?.id;
      if (!gis || !btnRef.current) return false;
      gis.initialize({
        client_id: clientId,
        callback: async (response) => {
          if (!response?.credential) {
            onError("Google sign-in did not return a credential token.");
            return;
          }
          try {
            const resp = await fetch(`${apiBase}/auth/google`, {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ credential: response.credential }),
            });
            const data = await resp.json().catch(() => ({}));
            if (!resp.ok) {
              throw new Error(data.detail || "Google authentication failed");
            }
            const payloadPart = data.access_token.split(".")[1];
            let decodedUser = "google-user";
            try {
              const claims = JSON.parse(atob(payloadPart.replace(/-/g, "+").replace(/_/g, "/")));
              decodedUser = claims.username || claims.sub || decodedUser;
            } catch {
              // fallback
            }
            onSuccess({
              access_token: data.access_token,
              refresh_token: data.refresh_token,
              username: decodedUser,
            });
          } catch (err: unknown) {
            onError(err instanceof Error ? err.message : "Google authentication failed");
          }
        },
      });
      btnRef.current.innerHTML = "";
      gis.renderButton(btnRef.current, {
        theme: "filled_black",
        size: "medium",
        shape: "pill",
        text: "continue_with",
      });
      return true;
    };

    if (!tryInit()) {
      const timer = window.setInterval(() => {
        if (tryInit()) window.clearInterval(timer);
      }, 300);
      return () => window.clearInterval(timer);
    }
  }, [enabled, clientId, apiBase, onSuccess, onError]);

  if (enabled && clientId) {
    return <div ref={btnRef} data-testid="google-signin-button" className="flex items-center" />;
  }

  return (
    <button
      type="button"
      data-testid="google-signin-unconfigured"
      onClick={() =>
        onError("Google Auth is ready — add GOOGLE_CLIENT_ID to backend/.env (and restart backend) to activate live Google Sign-In.")
      }
      className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-slate-900 border border-slate-600 hover:border-cyan-400/60 text-slate-200 text-[11px] font-semibold transition-colors"
      title={checked ? "Set GOOGLE_CLIENT_ID in backend/.env to enable" : "Checking Google Auth config..."}
    >
      <svg className="w-3.5 h-3.5" viewBox="0 0 24 24" aria-hidden="true">
        <path fill="#EA4335" d="M12 10.2v3.9h5.4c-.2 1.2-.9 2.3-2 3l3.2 2.5c1.9-1.7 3-4.3 3-7.4 0-.7-.1-1.4-.2-2H12z" />
        <path fill="#34A853" d="M12 22c2.7 0 5-.9 6.6-2.4l-3.2-2.5c-.9.6-2 1-3.4 1-2.6 0-4.8-1.8-5.6-4.1H3.1v2.6C4.7 19.8 8.1 22 12 22z" />
        <path fill="#FBBC05" d="M6.4 14c-.2-.6-.3-1.3-.3-2s.1-1.4.3-2V7.4H3.1C2.4 8.8 2 10.3 2 12s.4 3.2 1.1 4.6L6.4 14z" />
        <path fill="#4285F4" d="M12 6c1.5 0 2.8.5 3.8 1.5l2.8-2.8C17 3.1 14.7 2 12 2 8.1 2 4.7 4.2 3.1 7.4L6.4 10C7.2 7.7 9.4 6 12 6z" />
      </svg>
      Continue with Google
    </button>
  );
};
