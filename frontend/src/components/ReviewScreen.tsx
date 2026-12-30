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
    rec.lang = i18n.language?.startsWith("hi")
      ? "hi-IN"
      : i18n.language?.startsWith("mr")
      ? "mr-IN"
      : "en-IN";
    rec.interimResults = false;
    rec.maxAlternatives = 1;
    setListeningField(fieldName);
    rec.onresult = (event: any) => {
      const transcript = event?.results?.[0]?.[0]?.transcript || "";
      if (transcript) handleInputChange(fieldName, transcript.trim());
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
    setCorrections((prev) => ({ ...prev, [fieldName]: value }));
  };

  const toggleHelp = (index: number) => {
    setExpandedHelp((prev) => ({ ...prev, [index]: !prev[index] }));
  };

  const hasBlocking = flags.some((f) => f.severity === "blocking");

  const getJargonHelp = (flag: ReviewFlagItem): string | null => {
    if (flag.guidance?.term_help) return flag.guidance.term_help;
    const textToScan = `${flag.field_name || ""} ${flag.message || ""}`.toLowerCase();
    for (const [key, def] of Object.entries(COMMON_JARGON)) {
      if (textToScan.includes(key)) return def;
    }
    return null;
  };

  return (
    <div className="bg-white border border-amber-300 rounded-xl p-4 shadow-sm space-y-3 shrink-0">
      <div className="flex items-start justify-between gap-2 pb-2.5 border-b border-slate-100">
        <div className="flex items-center gap-2.5">
          <div className="h-7 w-7 rounded-full bg-amber-100 text-amber-700 flex items-center justify-center font-bold text-sm shrink-0">
            !
          </div>
          <div>
            <h2 className="text-sm font-semibold text-slate-900 leading-tight">
              {t("review_title")}
            </h2>
            <p className="text-xs text-slate-500 mt-0.5">
              {t("review_subtitle")}
            </p>
          </div>
        </div>
        <SchemaSourceBadge schemaSource={schemaSource} />
      </div>

      <div className="space-y-2.5 max-h-72 overflow-y-auto pr-1">
        {flags.map((flag, idx) => {
          const isBlocking = flag.severity === "blocking";
          const field = flag.field_name || `field_${idx}`;
          const termHelp = getJargonHelp(flag);
          const isHelpOpen = !!expandedHelp[idx];

          return (
            <div
              key={idx}
              className={`p-3 rounded-lg border ${
                isBlocking
                  ? "bg-red-50/70 border-red-200"
                  : "bg-amber-50/60 border-amber-200"
              }`}
            >
              <div className="space-y-1.5">
                <div className="flex items-center gap-2 flex-wrap">
                  <span
                    className={`text-[10px] uppercase font-semibold px-2 py-0.5 rounded-full border ${
                      isBlocking
                        ? "bg-red-100 text-red-700 border-red-200"
                        : "bg-amber-100 text-amber-800 border-amber-200"
                    }`}
                  >
                    {flag.severity}
                  </span>
                  {flag.field_name && (
                    <span className="text-xs font-medium text-slate-800">
                      Field:{" "}
                      <code className="bg-white border border-slate-200 text-slate-900 px-1.5 py-0.5 rounded text-[11px]">
                        {flag.field_name}
                      </code>
                    </span>
                  )}
                </div>

                <p className="text-xs text-slate-800 leading-relaxed">{flag.message}</p>

                {flag.guidance?.summary && (
                  <div className="text-xs bg-white p-2 rounded-md border border-slate-200 text-slate-700">
                    <div className="font-semibold text-slate-900 mb-0.5">
                      {t("why_review_needed")}
                    </div>
                    <p>{flag.guidance.summary}</p>
                  </div>
                )}

                {flag.guidance?.action_hint && (
                  <div className="text-xs bg-emerald-50 p-2 rounded-md border border-emerald-200 text-emerald-900">
                    <span className="font-semibold">{t("what_to_enter")} </span>
                    {flag.guidance.action_hint}
                  </div>
                )}

                {termHelp && (
                  <div>
                    <button
                      type="button"
                      onClick={() => toggleHelp(idx)}
                      className="text-xs text-blue-600 hover:text-blue-700 font-medium inline-flex items-center gap-1"
                    >
                      <span>{isHelpOpen ? "▾" : "▸"}</span>
                      <span>{t("need_term_help")}</span>
                    </button>
                    {isHelpOpen && (
                      <div
                        data-testid={`term-help-${idx}`}
                        className="mt-1.5 p-2 bg-indigo-50 border border-indigo-200 rounded-md text-xs text-indigo-900 leading-relaxed"
                      >
                        <div className="font-semibold mb-0.5">{t("term_explanation")}</div>
                        <div>{termHelp}</div>
                      </div>
                    )}
                  </div>
                )}
              </div>

              {flag.field_name && (
                <div className="mt-2.5 pt-2 border-t border-slate-200/80">
                  <div className="flex items-center justify-between mb-1 gap-2 flex-wrap">
                    <label className="text-xs font-medium text-slate-700">
                      {t("provide_value_for")}{" "}
                      <span className="font-semibold text-slate-900">{flag.field_name}</span>:
                    </label>
                    <div className="flex items-center gap-1.5">
                      {typeof window !== "undefined" && "speechSynthesis" in window && (
                        <button
                          type="button"
                          onClick={() => speakPrompt(flag.guidance?.action_hint || flag.message)}
                          className="text-[11px] px-2 py-0.5 rounded-md bg-white hover:bg-slate-100 border border-slate-200 text-slate-700"
                          title="Read question aloud"
                        >
                          Listen
                        </button>
                      )}
                      {SpeechRecognitionCtor && (
                        <button
                          type="button"
                          onClick={() => startVoiceInput(field)}
                          className={`text-[11px] px-2 py-0.5 rounded-md border font-medium ${
                            listeningField === field
                              ? "bg-red-50 border-red-300 text-red-700"
                              : "bg-white border-slate-200 text-slate-700 hover:bg-slate-100"
                          }`}
                          title="Dictate answer by voice"
                        >
                          {listeningField === field ? "Listening..." : "Dictate"}
                        </button>
                      )}
                      <button
                        type="button"
                        onClick={() => handleInputChange(field, "N/A")}
                        className="text-[11px] px-2 py-0.5 rounded-md bg-white hover:bg-slate-100 border border-slate-200 text-slate-700"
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
                    className="w-full text-xs px-3 py-2 border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500/30 focus:border-blue-500 bg-white text-slate-900"
                  />
                </div>
              )}
            </div>
          );
        })}
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2 pt-2.5 border-t border-slate-100">
        <span className="text-xs text-slate-500">
          {hasBlocking
            ? "Provide corrections for blocking items above to continue."
            : "Review items, edit if needed, or proceed."}
        </span>
        <button
          type="button"
          onClick={() => onResolve(corrections)}
          disabled={isResuming}
          className="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold disabled:opacity-50"
        >
          {isResuming ? t("resuming") : t("save_and_resume")}
        </button>
      </div>
    </div>
  );
};
