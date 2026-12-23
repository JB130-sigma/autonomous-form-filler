import React, { useState } from "react";
import { useTranslation } from "react-i18next";
import { SchemaSourceBadge } from "./SchemaSourceBadge";

export interface ReviewFlagItem {
  severity: "blocking" | "non_blocking" | string;
  field_name?: string;
  doc_type?: string;
  message: string;
  schema_source?: string;
  guidance?: {
    summary?: string;
    action_hint?: string;
    term_help?: string;
  };
}

interface ReviewScreenProps {
  flags: ReviewFlagItem[];
  schemaSource: string;
  onResolve: (corrections: Record<string, string>) => void;
  isResuming?: boolean;
}

// Built-in glossary lookup for common government jargon
const COMMON_JARGON: Record<string, string> = {
  pan: "Permanent Account Number: 10-digit alphanumeric tax identifier issued by the Income Tax Department.",
  aadhaar: "12-digit unique identity number issued by UIDAI, verified via Verhoeff algorithm.",
  ifsc: "Indian Financial System Code: 11-character code identifying bank branches for NEFT/RTGS.",
  kyc: "Know Your Customer: mandatory customer verification process under RBI/SEBI guidelines.",
  micr: "Magnetic Ink Character Recognition: 9-digit code printed on cheques to identify bank branch.",
  tan: "Tax Deduction and Collection Account Number: 10-digit alphanumeric code for tax deductors.",
  uan: "Universal Account Number: 12-digit permanent account number for EPF members.",
  ppo: "Pension Payment Order: unique 12-digit number for central/state government pensioners.",
  khasra: "Agricultural land parcel/plot survey number in revenue land records.",
  khata: "Account assessment number indicating legal ownership and tax liability of a property.",
  khatian: "Record of Rights (RoR) document detailing land possession, tenancy, and ownership status.",
  nri: "Non-Resident Indian: citizen of India holding an Indian passport residing outside India.",
};

export const ReviewScreen: React.FC<ReviewScreenProps> = ({
  flags,
  schemaSource,
  onResolve,
  isResuming = false,
}) => {
  const { t, i18n } = useTranslation();
  const [corrections, setCorrections] = useState<Record<string, string>>({});
  const [expandedHelp, setExpandedHelp] = useState<Record<number, boolean>>({});
  const [listeningField, setListeningField] = useState<string | null>(null);

  const SpeechRecognitionCtor =
    typeof window !== "undefined"
      ? (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition
      : null;

  const startVoiceInput = (fieldName: string) => {
    if (!SpeechRecognitionCtor) return;
    const rec = new SpeechRecognitionCtor();
    const langCode = i18n.language?.startsWith("hi")
      ? "hi-IN"
      : i18n.language?.startsWith("mr")
      ? "mr-IN"
      : "en-IN";
    rec.lang = langCode;
    rec.interimResults = false;
    rec.maxAlternatives = 1;
    setListeningField(fieldName);
    rec.onresult = (event: any) => {
      const transcript = event?.results?.[0]?.[0]?.transcript || "";
      if (transcript) {
        handleInputChange(fieldName, transcript.trim());
      }
      setListeningField(null);
    };
    rec.onerror = () => setListeningField(null);
    rec.onend = () => setListeningField(null);
    try {
      rec.start();
    } catch {
      setListeningField(null);
    }
  };

  const speakPrompt = (text: string) => {
    if (typeof window === "undefined" || !("speechSynthesis" in window)) return;
    try {
      const utt = new SpeechSynthesisUtterance(text);
      utt.lang = i18n.language?.startsWith("hi")
        ? "hi-IN"
        : i18n.language?.startsWith("mr")
        ? "mr-IN"
        : "en-IN";
      window.speechSynthesis.cancel();
      window.speechSynthesis.speak(utt);
    } catch {
      // text remains visible
    }
  };

  const handleInputChange = (fieldName: string, value: string) => {
    setCorrections((prev) => ({
      ...prev,
      [fieldName]: value,
    }));
  };

  const toggleHelp = (index: number) => {
    setExpandedHelp((prev) => ({
      ...prev,
      [index]: !prev[index],
    }));
  };

  const hasBlocking = flags.some((f) => f.severity === "blocking");

  const getJargonHelp = (flag: ReviewFlagItem): string | null => {
    if (flag.guidance?.term_help) return flag.guidance.term_help;
    const textToScan = `${flag.field_name || ""} ${flag.message || ""}`.toLowerCase();
    for (const [key, def] of Object.entries(COMMON_JARGON)) {
      if (textToScan.includes(key)) {
        return def;
      }
    }
    return null;
  };

  return (
    <div className="astra-panel astra-enter rounded-xl border border-amber-400/45 p-3 space-y-2 shrink-0">
      <div className="flex items-center justify-between pb-2 border-b border-slate-700/70">
        <div className="flex items-center gap-2">
          <div className="h-6 w-6 rounded-full bg-rose-500/20 border border-rose-400/50 flex items-center justify-center text-rose-300 font-bold text-xs shrink-0 animate-pulse">
            !
          </div>
          <div>
            <h2 className="text-xs font-bold text-slate-100 leading-tight font-mono">
              {t("review_title")}
            </h2>
            <p className="text-[10px] text-slate-300 leading-tight">
              {t("review_subtitle")}
            </p>
          </div>
        </div>
        <SchemaSourceBadge schemaSource={schemaSource} />
      </div>

      <div className="space-y-2 max-h-56 overflow-y-auto pr-1">
        {flags.map((flag, idx) => {
          const isBlocking = flag.severity === "blocking";
          const field = flag.field_name || `field_${idx}`;
          const termHelp = getJargonHelp(flag);
          const isHelpOpen = !!expandedHelp[idx];

          return (
            <div
              key={idx}
              className={`p-2.5 rounded-lg border ${
                isBlocking
                  ? "bg-rose-950/55 border-rose-400/40"
                  : "bg-amber-950/50 border-amber-400/40"
              }`}
            >
              <div className="flex items-start justify-between gap-2.5">
                <div className="w-full">
                  <div className="flex items-center gap-1.5 mb-0.5 flex-wrap">
                    <span
                      className={`text-[9px] font-mono uppercase font-bold px-1.5 py-0.5 rounded border ${
                        isBlocking
                          ? "bg-rose-500/25 text-rose-200 border-rose-400/40"
                          : "bg-amber-500/25 text-amber-200 border-amber-400/40"
                      }`}
                    >
                      {flag.severity}
                    </span>
                    {flag.field_name && (
                      <span className="font-semibold text-xs text-slate-100">
                        Field: <code className="bg-slate-900 border border-cyan-500/30 text-cyan-200 px-1.5 py-0.5 rounded text-[10px]">{flag.field_name}</code>
                      </span>
                    )}
                  </div>
                  <p className="text-[11px] text-slate-200 mt-1 leading-snug">
                    {flag.message}
                  </p>

                  {/* Plain-English Guidance Explanations */}
                  {flag.guidance?.summary && (
                    <div className="mt-1.5 text-[10px] bg-slate-950/80 p-1.5 rounded border border-cyan-500/30 text-cyan-100">
                      <div className="font-semibold flex items-center gap-1 text-cyan-300 mb-0.5">
                        <span>ℹ️ {t("why_review_needed")}</span>
                      </div>
                      <p>{flag.guidance.summary}</p>
                    </div>
                  )}

                  {flag.guidance?.action_hint && (
                    <div className="mt-1 text-[10px] bg-emerald-950/60 p-1.5 rounded border border-emerald-400/35 text-emerald-100">
                      <span className="font-semibold text-emerald-300">{t("what_to_enter")} </span>
                      {flag.guidance.action_hint}
                    </div>
                  )}

                  {/* Expandable "Need help with this term?" */}
                  {termHelp && (
                    <div className="mt-1">
                      <button
                        type="button"
                        onClick={() => toggleHelp(idx)}
                        className="text-[10px] text-cyan-300 hover:text-cyan-200 font-medium inline-flex items-center gap-0.5 focus:outline-hidden"
                      >
                        <span>{isHelpOpen ? "▾" : "▸"}</span>
                        <span>{t("need_term_help")}</span>
                      </button>
                      {isHelpOpen && (
                        <div
                          data-testid={`term-help-${idx}`}
                          className="mt-1 p-1.5 bg-indigo-950/75 border border-indigo-400/40 rounded text-[10px] text-indigo-100 leading-snug"
                        >
                          <div className="font-semibold text-indigo-200 mb-0.5">{t("term_explanation")}</div>
                          <div>{termHelp}</div>
                        </div>
                      )}
                    </div>
                  )}
                </div>
              </div>

              {flag.field_name && (
                <div className="mt-2 pt-1.5 border-t border-slate-700/70">
                  <div className="flex items-center justify-between mb-1 gap-1 flex-wrap">
                    <label className="block text-[10px] font-medium text-slate-200">
                      {t("provide_value_for")} <span className="font-semibold text-cyan-200 font-mono">{flag.field_name}</span>:
                    </label>
                    <div className="flex items-center gap-1">
                      {typeof window !== "undefined" && "speechSynthesis" in window && (
                        <button
                          type="button"
                          onClick={() => speakPrompt(flag.guidance?.action_hint || flag.message)}
                          className="text-[10px] px-1.5 py-0.5 rounded bg-slate-800 hover:bg-slate-700 border border-slate-600 text-slate-100"
                          title="Read question aloud"
                        >
                          🔊
                        </button>
                      )}
                      {SpeechRecognitionCtor && (
                        <button
                          type="button"
                          onClick={() => startVoiceInput(field)}
                          className={`text-[10px] px-1.5 py-0.5 rounded border ${
                            listeningField === field
                              ? "bg-rose-500/30 border-rose-400 text-rose-100 animate-pulse"
                              : "bg-cyan-500/15 border-cyan-400/40 text-cyan-200 hover:bg-cyan-500/25"
                          }`}
                          title="Dictate answer by voice"
                        >
                          {listeningField === field ? "Listening…" : "🎤 Voice"}
                        </button>
                      )}
                      <button
                        type="button"
                        onClick={() => handleInputChange(field, "N/A")}
                        className="text-[10px] px-1.5 py-0.5 rounded bg-slate-800 hover:bg-slate-700 border border-slate-600 text-slate-200"
                      >
                        Mark N/A
                      </button>
                    </div>
                  </div>
                  <input
                    type="text"
                    value={corrections[field] || ""}
                    onChange={(e) => handleInputChange(field, e.target.value)}
                    placeholder={`Enter valid ${flag.field_name}...`}
                    className="w-full text-xs px-2.5 py-1.5 border border-slate-600 rounded-md focus:outline-none focus:ring-1 focus:ring-cyan-400 focus:border-cyan-400 bg-slate-950 text-slate-100"
                  />
                </div>
              )}
            </div>
          );
        })}
      </div>

      <div className="flex items-center justify-between pt-2 border-t border-slate-700/70">
        <span className="text-[10px] text-slate-300 truncate mr-2">
          {hasBlocking
            ? "Provide corrections for blocking items above to continue."
            : "Review items, edit if needed, or proceed."}
        </span>
        <button
          onClick={() => onResolve(corrections)}
          disabled={isResuming}
          className="astra-btn-cyber inline-flex items-center px-3.5 py-1.5 text-slate-950 text-[11px] font-bold rounded-md disabled:opacity-50 shrink-0 cursor-pointer"
        >
          {isResuming ? t("resuming") : t("save_and_resume")}
        </button>
      </div>
    </div>
  );
};
