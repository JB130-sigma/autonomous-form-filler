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
    setQuestions([]);
    setAnswers({});
    setCurrentIndex(0);
    setTermQuery("");
    setTermResults([]);
    setErrorMsg(null);
    setStatusMsg(null);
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
      <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm text-xs text-slate-600 leading-relaxed">
        <div className="font-semibold text-slate-900 mb-1">Voice Assistance Mode</div>
        Upload a blank form in Step 1 first. The assistant will interview you field by field, explain unfamiliar terms in English, Hindi, or Marathi, and fill the form directly without needing supporting documents.
      </div>
    );
  }

  const answeredCount = Object.values(answers).filter((v) => v && v.trim() !== "").length;
  const progressPct = questions.length > 0 ? Math.round(((currentIndex + 1) / questions.length) * 100) : 0;

  return (
    <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm space-y-3 shrink-0">
      <div className="flex flex-wrap items-center justify-between gap-2 pb-2.5 border-b border-slate-100">
        <div>
          <h3 className="text-sm font-semibold text-slate-900">
            Voice & Guided Assistant
          </h3>
          <p className="text-xs text-slate-500">
            Speak or type each answer. Click any term for a plain-language explanation.
          </p>
        </div>
        <div className="flex items-center gap-1.5 text-xs">
          <button
            type="button"
            onClick={() => setAutoSpeak((v) => !v)}
            className={`px-2.5 py-1 rounded-md border font-medium ${
              autoSpeak
                ? "bg-blue-50 border-blue-200 text-blue-700"
                : "bg-white border-slate-200 text-slate-600"
            }`}
          >
            Voice Out: {autoSpeak ? "ON" : "OFF"}
          </button>
          <button
            type="button"
            onClick={() => setHandsFree((v) => !v)}
            className={`px-2.5 py-1 rounded-md border font-medium ${
              handsFree
                ? "bg-emerald-50 border-emerald-200 text-emerald-700"
                : "bg-white border-slate-200 text-slate-600"
            }`}
          >
            Hands-Free: {handsFree ? "ON" : "OFF"}
          </button>
        </div>
      </div>

      {loading && <p className="text-xs text-blue-700">Scanning form fields...</p>}
      {errorMsg && <p className="text-xs text-red-700 bg-red-50 border border-red-200 rounded-lg px-3 py-2">{errorMsg}</p>}
      {statusMsg && <p className="text-xs text-slate-700 bg-slate-50 border border-slate-200 rounded-lg px-3 py-2">{statusMsg}</p>}

      {currentQ && (
        <div className="space-y-3">
          <div className="flex items-center justify-between text-xs text-slate-600">
            <span>
              Question {currentIndex + 1} of {questions.length} ({answeredCount} answered)
            </span>
            <span className="font-mono text-[11px] bg-slate-100 border border-slate-200 px-2 py-0.5 rounded text-slate-700">
              {currentQ.field_name}
            </span>
          </div>
          <div className="w-full h-1.5 bg-slate-100 rounded-full overflow-hidden">
            <div
              className="h-1.5 bg-blue-600 transition-all duration-300"
              style={{ width: `${progressPct}%` }}
            />
          </div>

          <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 space-y-2">
            <div className="flex items-center justify-between gap-2">
              <span className="text-[11px] font-semibold uppercase tracking-wide text-blue-700">
                {isSpeaking
                  ? "Speaking..."
                  : isListening
                  ? "Listening..."
                  : "Assistant Question"}
              </span>
              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  onClick={() => speakQuestion(currentQ, false)}
                  className="text-xs px-2.5 py-1 rounded-md bg-white border border-slate-200 text-slate-700 hover:bg-slate-100"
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
                  className="text-xs px-2.5 py-1 rounded-md bg-indigo-50 border border-indigo-200 text-indigo-700 font-medium hover:bg-indigo-100"
                >
                  Explain Aloud
                </button>
              </div>
            </div>
            <p className="text-sm font-semibold text-slate-900 leading-snug">{currentQ.question}</p>
            {currentQ.hint && <p className="text-xs text-slate-600">{currentQ.hint}</p>}
            {currentQ.example && (
              <p className="text-xs text-emerald-700 font-medium">Example: {currentQ.example}</p>
            )}

            {(currentQ.why_asked || currentQ.where_to_find || (currentQ.terms && currentQ.terms.length > 0)) && (
              <div className="pt-2 mt-2 border-t border-slate-200 space-y-1.5 text-xs">
                {currentQ.why_asked && (
                  <div className="text-slate-700 leading-relaxed">
                    <span className="font-semibold text-slate-900">Why asked: </span>
                    {currentQ.why_asked}
                  </div>
                )}
                {currentQ.where_to_find && (
                  <div className="text-slate-700 leading-relaxed">
                    <span className="font-semibold text-slate-900">Where to find: </span>
                    {currentQ.where_to_find}
                  </div>
                )}
                {currentQ.terms && currentQ.terms.length > 0 && (
                  <div className="space-y-1.5 pt-1">
                    {currentQ.terms.map((item, i) => (
                      <div
                        key={i}
                        className="p-2 rounded-lg bg-indigo-50 border border-indigo-200 text-indigo-900 leading-relaxed"
                      >
                        <span className="font-semibold">{item.term}: </span>
                        {item.meaning}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>

          {/* Interactive term dictionary lookup */}
          <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200 space-y-2">
            <div className="flex gap-2">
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
                className="flex-1 text-xs px-2.5 py-1.5 bg-white text-slate-900 border border-slate-300 rounded-md focus:outline-none focus:border-blue-500"
              />
              <button
                type="button"
                onClick={() => handleExplainTerm()}
                disabled={explainingTerm || !termQuery.trim()}
                className="px-3 py-1.5 text-xs font-medium rounded-md border border-indigo-200 bg-indigo-50 text-indigo-700 hover:bg-indigo-100 disabled:opacity-40"
              >
                {explainingTerm ? "..." : "Explain Term"}
              </button>
            </div>
            {termResults.length > 0 && (
              <div className="space-y-1.5 max-h-28 overflow-y-auto">
                {termResults.map((res, idx) => (
                  <div
                    key={idx}
                    className="text-xs p-2 rounded-md bg-indigo-50 border border-indigo-200 text-indigo-900 leading-relaxed"
                  >
                    <span className="font-semibold">{res.term}: </span>
                    {res.meaning}
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="flex gap-2">
            <input
              type="text"
              value={answers[currentQ.field_name] || ""}
              onChange={(e) =>
                setAnswers((prev) => ({ ...prev, [currentQ.field_name]: e.target.value }))
              }
              placeholder={`Answer for ${currentQ.label}...`}
              aria-label={`Answer for ${currentQ.field_name}`}
              className="flex-1 text-xs px-3 py-2.5 bg-white text-slate-900 border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500/30 focus:border-blue-500"
            />
            <button
              type="button"
              onClick={() =>
                isListening ? stopListening() : startListeningForField(currentQ.field_name, handsFree)
              }
              className={`px-4 py-2 text-xs font-semibold rounded-lg border transition-colors ${
                isListening
                  ? "bg-red-600 border-red-600 text-white"
                  : "bg-blue-600 border-blue-600 text-white hover:bg-blue-700"
              }`}
            >
              {isListening ? "Stop" : "Speak"}
            </button>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
            <div className="flex gap-1.5">
              <button
                type="button"
                onClick={() => setCurrentIndex((i) => Math.max(0, i - 1))}
                disabled={currentIndex === 0}
                className="px-3 py-1.5 text-xs font-medium rounded-lg border border-slate-200 bg-white text-slate-700 hover:bg-slate-50 disabled:opacity-40"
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
                className="px-3 py-1.5 text-xs font-medium rounded-lg border border-slate-200 bg-white text-slate-700 hover:bg-slate-50 disabled:opacity-40"
              >
                Skip
              </button>
              <button
                type="button"
                onClick={() => setCurrentIndex((i) => Math.min(questions.length - 1, i + 1))}
                disabled={currentIndex >= questions.length - 1}
                className="px-3 py-1.5 text-xs font-medium rounded-lg border border-blue-200 bg-blue-50 text-blue-700 hover:bg-blue-100 disabled:opacity-40"
              >
                Next
              </button>
            </div>
            <button
              type="button"
              onClick={handleGeneratePdf}
              disabled={submitting || answeredCount === 0}
              className="px-4 py-2 text-xs font-semibold rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white disabled:opacity-40"
            >
              {submitting ? "Filling PDF..." : "Generate Filled PDF"}
            </button>
          </div>
        </div>
      )}
    </div>
  );
};
