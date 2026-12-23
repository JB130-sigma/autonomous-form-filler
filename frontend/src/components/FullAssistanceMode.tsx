import React, { useState, useEffect, useCallback, useRef } from "react";
import { resolveApiUrl } from "../config";
import { useTranslation } from "react-i18next";

export interface TermExplanation {
  term: string;
  meaning: string;
}

export interface AssistQuestion {
  index: number;
  field_name: string;
  label: string;
  question: string;
  hint?: string;
  example?: string;
  why_asked?: string;
  where_to_find?: string;
  terms?: TermExplanation[];
}

interface FullAssistanceModeProps {
  sessionId: string | null;
  apiBase: string;
  buildAuthHeaders: () => Promise<Record<string, string>>;
  onFilled: (payload: {
    output_pdf_url: string;
    manifest_url: string;
    manifest: any[];
    extracted_fields: Record<string, any>;
    route_history: string[];
  }) => void;
}

export const FullAssistanceMode: React.FC<FullAssistanceModeProps> = ({
  sessionId,
  apiBase,
  buildAuthHeaders,
  onFilled,
}) => {
  const { i18n } = useTranslation();
  const [questions, setQuestions] = useState<AssistQuestion[]>([]);
  const [currentIndex, setCurrentIndex] = useState<number>(0);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState<boolean>(false);
  const [submitting, setSubmitting] = useState<boolean>(false);
  const [autoSpeak, setAutoSpeak] = useState<boolean>(true);
  const [handsFree, setHandsFree] = useState<boolean>(false);
  const [isListening, setIsListening] = useState<boolean>(false);
  const [isSpeaking, setIsSpeaking] = useState<boolean>(false);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [termQuery, setTermQuery] = useState<string>("");
  const [termResults, setTermResults] = useState<TermExplanation[]>([]);
  const [explainingTerm, setExplainingTerm] = useState<boolean>(false);
  const recognitionRef = useRef<any>(null);

  const langCode = i18n.language?.startsWith("hi")
    ? "hi"
    : i18n.language?.startsWith("mr")
    ? "mr"
    : "en";
  const speechLocale = langCode === "hi" ? "hi-IN" : langCode === "mr" ? "mr-IN" : "en-IN";

  const SpeechRecognitionCtor =
    typeof window !== "undefined"
      ? (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition
      : null;

  const stopListening = useCallback(() => {
    try {
      recognitionRef.current?.stop();
    } catch {
      // ignore
    }
    setIsListening(false);
  }, []);

  const loadQuestions = useCallback(async () => {
    if (!sessionId) return;
    setLoading(true);
    setErrorMsg(null);
    setStatusMsg("Loading form questions...");
    try {
      const headers = await buildAuthHeaders();
      const resp = await fetch(`${apiBase}/assist/${sessionId}/questions?lang=${langCode}`, { headers });
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.detail || "Could not load form questions");
      setQuestions(data.questions || []);
      setCurrentIndex(0);
      setStatusMsg(`Ready: ${data.total_questions || 0} question(s) detected from your form.`);
    } catch (e: unknown) {
      setErrorMsg(e instanceof Error ? e.message : "Failed to load questions.");
      setStatusMsg(null);
    } finally {
      setLoading(false);
    }
  }, [sessionId, apiBase, langCode, buildAuthHeaders]);

  useEffect(() => {
    if (sessionId) {
      loadQuestions();
    }
  }, [sessionId, loadQuestions]);

  const currentQ = questions[currentIndex];

  const startListeningForField = useCallback(
    (fieldName: string, advanceAfter = false) => {
      if (!SpeechRecognitionCtor) {
        setErrorMsg("Browser voice recognition is not supported here. You can type your answer below.");
        return;
      }
      stopListening();
      setErrorMsg(null);
      const rec = new SpeechRecognitionCtor();
      rec.lang = speechLocale;
      rec.interimResults = false;
      rec.maxAlternatives = 1;
      recognitionRef.current = rec;
      setIsListening(true);
      setStatusMsg("Listening to your voice... speak clearly.");

      rec.onresult = (event: any) => {
        const transcript = (event?.results?.[0]?.[0]?.transcript || "").trim();
        if (transcript) {
          const low = transcript.toLowerCase();
          if (low === "skip" || low === "next" || low === "pass") {
            setAnswers((prev) => ({ ...prev, [fieldName]: "" }));
            setStatusMsg(`Skipped ${fieldName}.`);
          } else {
            setAnswers((prev) => ({ ...prev, [fieldName]: transcript }));
            setStatusMsg(`Heard: "${transcript}"`);
          }
          if (advanceAfter) {
            setCurrentIndex((idx) => (idx < questions.length - 1 ? idx + 1 : idx));
          }
        }
        setIsListening(false);
      };
      rec.onerror = () => {
        setIsListening(false);
        setStatusMsg("Did not catch that. Tap Listen Again or type your answer.");
      };
      rec.onend = () => {
        setIsListening(false);
      };
      try {
        rec.start();
      } catch {
        setIsListening(false);
      }
    },
    [SpeechRecognitionCtor, speechLocale, questions.length, stopListening]
  );

  const speakQuestion = useCallback(
    (q: AssistQuestion, listenAfter = false) => {
      if (typeof window === "undefined" || !("speechSynthesis" in window)) {
        if (listenAfter) startListeningForField(q.field_name, handsFree);
        return;
      }
      try {
        window.speechSynthesis.cancel();
        const utt = new SpeechSynthesisUtterance(q.question);
        utt.lang = speechLocale;
        setIsSpeaking(true);
        utt.onend = () => {
          setIsSpeaking(false);
          if (listenAfter) {
            startListeningForField(q.field_name, handsFree);
          }
        };
        utt.onerror = () => setIsSpeaking(false);
        window.speechSynthesis.speak(utt);
      } catch {
        setIsSpeaking(false);
      }
    },
    [speechLocale, handsFree, startListeningForField]
  );

  useEffect(() => {
    if (!currentQ || !autoSpeak) return;
    const timer = window.setTimeout(() => {
      speakQuestion(currentQ, handsFree);
    }, 250);
    return () => {
      window.clearTimeout(timer);
    };
  }, [currentQ, autoSpeak, handsFree, speakQuestion]);

  useEffect(() => {
    return () => {
      stopListening();
      if (typeof window !== "undefined" && "speechSynthesis" in window) {
        window.speechSynthesis.cancel();
      }
    };
  }, [stopListening]);

  const speakText = useCallback(
    (text: string) => {
      if (!text || typeof window === "undefined" || !("speechSynthesis" in window)) return;
      try {
        window.speechSynthesis.cancel();
        const utt = new SpeechSynthesisUtterance(text);
        utt.lang = speechLocale;
        setIsSpeaking(true);
        utt.onend = () => setIsSpeaking(false);
        utt.onerror = () => setIsSpeaking(false);
        window.speechSynthesis.speak(utt);
      } catch {
        setIsSpeaking(false);
      }
    },
    [speechLocale]
  );

  const handleExplainTerm = async (overrideTerm?: string) => {
    const query = (overrideTerm ?? termQuery).trim();
    if (!query) return;
    setExplainingTerm(true);
    try {
      const headers = await buildAuthHeaders();
      const resp = await fetch(
        `${apiBase}/assist/explain?term=${encodeURIComponent(query)}&lang=${langCode}`,
        { headers }
      );
      const data = await resp.json();
      if (resp.ok && Array.isArray(data.explanations)) {
        setTermResults(data.explanations);
        if (autoSpeak && data.explanations[0]?.meaning) {
          speakText(data.explanations[0].meaning);
        }
      }
    } catch {
      // ignore transient lookup error
    } finally {
      setExplainingTerm(false);
    }
  };

  const handleGeneratePdf = async () => {
    if (!sessionId) return;
    stopListening();
    if (typeof window !== "undefined" && "speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
    setSubmitting(true);
    setErrorMsg(null);
    setStatusMsg("Validating your answers and filling the PDF...");
    try {
      const headers = await buildAuthHeaders();
      const resp = await fetch(`${apiBase}/assist/${sessionId}/fill`, {
        method: "POST",
        headers: { "Content-Type": "application/json", ...headers },
        body: JSON.stringify({ answers, lang: langCode }),
      });
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.detail || "Failed to generate filled PDF");
      setStatusMsg(`Filled ${data.filled_count} field(s) directly from your voice interview.`);
      onFilled({
        output_pdf_url: resolveApiUrl(data.output_pdf_url),
        manifest_url: resolveApiUrl(data.manifest_url),
        manifest: data.manifest || [],
        extracted_fields: data.extracted_fields || {},
        route_history: data.route_history || ["voice_assistance_agent", "map_agent"],
      });
    } catch (e: unknown) {
      setErrorMsg(e instanceof Error ? e.message : "Could not generate filled PDF.");
    } finally {
      setSubmitting(false);
    }
  };

  if (!sessionId) {
    return (
      <div className="astra-panel astra-enter rounded-xl border border-cyan-400/40 p-3 text-xs text-slate-200 font-mono">
        Upload a blank form in Step 1 first, then Full Voice Assistant will interview you field by field and fill the form directly without needing supporting documents.
      </div>
    );
  }

  const answeredCount = Object.values(answers).filter((v) => v && v.trim() !== "").length;
  const progressPct = questions.length > 0 ? Math.round(((currentIndex + 1) / questions.length) * 100) : 0;

  return (
    <div className="astra-panel astra-enter rounded-xl border border-cyan-400/45 p-3 space-y-2.5 shrink-0">
      <div className="flex flex-wrap items-center justify-between gap-2 pb-1.5 border-b border-slate-700/70">
        <div>
          <h3 className="text-xs font-bold text-cyan-200 font-mono tracking-wide">
            Full Voice Assistance Mode
          </h3>
          <p className="text-[10px] text-slate-300">
            No documents required. Speak or type each answer like a guided interview.
          </p>
        </div>
        <div className="flex items-center gap-1.5 text-[10px] font-mono">
          <button
            type="button"
            onClick={() => setAutoSpeak((v) => !v)}
            className={`px-2 py-0.5 rounded border ${
              autoSpeak
                ? "bg-cyan-500/20 border-cyan-400/50 text-cyan-200"
                : "bg-slate-900 border-slate-700 text-slate-400"
            }`}
          >
            Voice Out: {autoSpeak ? "ON" : "OFF"}
          </button>
          <button
            type="button"
            onClick={() => setHandsFree((v) => !v)}
            className={`px-2 py-0.5 rounded border ${
              handsFree
                ? "bg-emerald-500/20 border-emerald-400/50 text-emerald-200"
                : "bg-slate-900 border-slate-700 text-slate-400"
            }`}
          >
            Hands-Free: {handsFree ? "ON" : "OFF"}
          </button>
        </div>
      </div>

      {loading && <p className="text-[11px] font-mono text-cyan-300">Scanning form fields...</p>}
      {errorMsg && <p className="text-[11px] text-rose-200 bg-rose-950/60 border border-rose-400/40 rounded px-2 py-1">{errorMsg}</p>}
      {statusMsg && <p className="text-[11px] text-cyan-200 bg-cyan-950/50 border border-cyan-400/35 rounded px-2 py-1 font-mono">{statusMsg}</p>}

      {currentQ && (
        <div className="space-y-2">
          <div className="flex items-center justify-between text-[10px] font-mono text-slate-300">
            <span>
              Question {currentIndex + 1} of {questions.length} ({answeredCount} answered)
            </span>
            <span className="text-cyan-300">{currentQ.field_name}</span>
          </div>
          <div className="w-full h-1.5 bg-slate-800 rounded-full overflow-hidden">
            <div
              className="h-1.5 bg-gradient-to-r from-cyan-400 to-emerald-400 transition-all duration-300"
              style={{ width: `${progressPct}%` }}
            />
          </div>

          <div className="p-2.5 rounded-lg bg-slate-950/85 border border-cyan-500/35 space-y-1.5">
            <div className="flex items-center justify-between gap-2">
              <span className="text-[10px] font-mono uppercase tracking-wider text-cyan-400">
                Assistant Asks {isSpeaking ? "(Speaking...)" : ""}
              </span>
              <div className="flex items-center gap-1">
                <button
                  type="button"
                  onClick={() => speakQuestion(currentQ, false)}
                  className="text-[10px] font-mono px-2 py-0.5 rounded bg-slate-800 border border-slate-600 text-slate-200 hover:border-cyan-400"
                >
                  Repeat
                </button>
                <button
                  type="button"
                  onClick={() => {
                    const parts = [
                      currentQ.question,
                      currentQ.why_asked ? `Why it is asked: ${currentQ.why_asked}` : "",
                      currentQ.where_to_find ? `Where to find it: ${currentQ.where_to_find}` : "",
                      ...(currentQ.terms || []).map((t) => t.meaning),
                    ].filter(Boolean);
                    speakText(parts.join(" "));
                  }}
                  className="text-[10px] font-mono px-2 py-0.5 rounded bg-indigo-500/20 border border-indigo-400/50 text-indigo-200 hover:bg-indigo-500/30"
                >
                  Explain Aloud
                </button>
              </div>
            </div>
            <p className="text-sm font-semibold text-slate-100 leading-snug">{currentQ.question}</p>
            {currentQ.hint && <p className="text-[10px] text-slate-300">{currentQ.hint}</p>}
            {currentQ.example && (
              <p className="text-[10px] font-mono text-emerald-300">Example: {currentQ.example}</p>
            )}

            {/* Expert explanation block: why asked, where to find, terminology */}
            {(currentQ.why_asked || currentQ.where_to_find || (currentQ.terms && currentQ.terms.length > 0)) && (
              <div className="pt-1.5 mt-1.5 border-t border-slate-800 space-y-1 text-[10px]">
                {currentQ.why_asked && (
                  <div className="text-cyan-100 leading-snug">
                    <span className="font-mono font-bold text-cyan-400">Why asked: </span>
                    {currentQ.why_asked}
                  </div>
                )}
                {currentQ.where_to_find && (
                  <div className="text-slate-200 leading-snug">
                    <span className="font-mono font-bold text-emerald-400">Where to find: </span>
                    {currentQ.where_to_find}
                  </div>
                )}
                {currentQ.terms && currentQ.terms.length > 0 && (
                  <div className="space-y-1 pt-0.5">
                    {currentQ.terms.map((item, i) => (
                      <div
                        key={i}
                        className="p-1.5 rounded bg-indigo-950/60 border border-indigo-400/35 text-indigo-100 leading-snug"
                      >
                        <span className="font-mono font-bold text-indigo-300">{item.term}: </span>
                        {item.meaning}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>

          {/* Interactive term dictionary lookup */}
          <div className="p-2 rounded-lg bg-slate-900/75 border border-slate-700/70 space-y-1.5">
            <div className="flex gap-1.5">
              <input
                type="text"
                value={termQuery}
                onChange={(e) => setTermQuery(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter") {
                    e.preventDefault();
                    handleExplainTerm();
                  }
                }}
                placeholder="Ask meaning of any term (PAN, IFSC, NACH, Gross, KYC...)"
                aria-label="Explain form term"
                className="flex-1 text-[11px] px-2 py-1 bg-slate-950 text-slate-100 border border-slate-600 rounded focus:outline-none focus:border-indigo-400"
              />
              <button
                type="button"
                onClick={() => handleExplainTerm()}
                disabled={explainingTerm || !termQuery.trim()}
                className="px-2.5 py-1 text-[10px] font-mono font-semibold rounded border border-indigo-400/50 bg-indigo-500/20 text-indigo-200 hover:bg-indigo-500/30 disabled:opacity-40"
              >
                {explainingTerm ? "..." : "Explain Term"}
              </button>
            </div>
            {termResults.length > 0 && (
              <div className="space-y-1 max-h-24 overflow-y-auto">
                {termResults.map((res, idx) => (
                  <div
                    key={idx}
                    className="text-[10px] p-1.5 rounded bg-indigo-950/70 border border-indigo-400/35 text-indigo-100 leading-snug"
                  >
                    <span className="font-mono font-bold text-indigo-300">{res.term}: </span>
                    {res.meaning}
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="flex gap-1.5">
            <input
              type="text"
              value={answers[currentQ.field_name] || ""}
              onChange={(e) =>
                setAnswers((prev) => ({ ...prev, [currentQ.field_name]: e.target.value }))
              }
              placeholder={`Answer for ${currentQ.label}...`}
              aria-label={`Answer for ${currentQ.field_name}`}
              className="flex-1 text-xs px-2.5 py-2 bg-slate-950 text-slate-100 border border-slate-600 rounded-md focus:outline-none focus:border-cyan-400"
            />
            <button
              type="button"
              onClick={() =>
                isListening ? stopListening() : startListeningForField(currentQ.field_name, handsFree)
              }
              className={`px-3 py-1.5 text-[11px] font-mono font-bold rounded-md border transition-all ${
                isListening
                  ? "bg-rose-500/30 border-rose-400 text-rose-100 animate-pulse"
                  : "bg-cyan-500/20 border-cyan-400/50 text-cyan-200 hover:bg-cyan-500/30"
              }`}
            >
              {isListening ? "Stop" : "Speak"}
            </button>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-1.5 pt-1">
            <div className="flex gap-1.5">
              <button
                type="button"
                onClick={() => setCurrentIndex((i) => Math.max(0, i - 1))}
                disabled={currentIndex === 0}
                className="px-2.5 py-1 text-[11px] font-mono rounded border border-slate-600 bg-slate-800 text-slate-200 disabled:opacity-40"
              >
                Back
              </button>
              <button
                type="button"
                onClick={() => {
                  setAnswers((prev) => ({ ...prev, [currentQ.field_name]: "" }));
                  setCurrentIndex((i) => Math.min(questions.length - 1, i + 1));
                }}
                disabled={currentIndex >= questions.length - 1}
                className="px-2.5 py-1 text-[11px] font-mono rounded border border-slate-600 bg-slate-800 text-slate-200 disabled:opacity-40"
              >
                Skip
              </button>
              <button
                type="button"
                onClick={() => setCurrentIndex((i) => Math.min(questions.length - 1, i + 1))}
                disabled={currentIndex >= questions.length - 1}
                className="px-3 py-1 text-[11px] font-mono font-semibold rounded border border-cyan-400/50 bg-cyan-500/20 text-cyan-100 hover:bg-cyan-500/30 disabled:opacity-40"
              >
                Next
              </button>
            </div>
            <button
              type="button"
              onClick={handleGeneratePdf}
              disabled={submitting || answeredCount === 0}
              className="astra-btn-cyber px-3.5 py-1.5 text-[11px] font-bold rounded-md text-slate-950 disabled:opacity-40"
            >
              {submitting ? "Filling PDF..." : "Generate Filled PDF"}
            </button>
          </div>
        </div>
      )}
    </div>
  );
};
