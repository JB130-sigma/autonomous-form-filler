import i18n from "i18next";
import { initReactI18next } from "react-i18next";

const initialLanguage = (typeof window !== "undefined" && localStorage.getItem("app_language")) || "en";

export const resources = {
  en: {
    translation: {
      app_title: "Multilingual Agentic Form Filler",
      app_subtitle: "Offline-First LangGraph Orchestration • Explainable Validation • 20+ Page Support",
      preview_layout: "Preview Form Layout",
      run_button: "Run Agentic Form Filler",
      running_orchestrator: "Orchestrator Running Agents...",
      checklist_title: "Required Supporting Documents",
      checklist_subtitle: "Every document requirement is accompanied by the official regulatory or institutional reason.",
      checklist_readiness: "Documentation Readiness",
      checklist_uploaded_badge: "Uploaded",
      why_needed: "Why needed:",
      file_attached: "File attached:",
      upload: "Upload",
      replace: "Replace",
      optional: "Optional",
      review_title: "Human Review & Verification Required",
      review_subtitle: "The agent paused because an issue requires human confirmation or correction.",
      why_review_needed: "Why review is needed:",
      what_to_enter: "What to enter:",
      need_term_help: "Need help with this term?",
      term_explanation: "Government Form Term Explanation:",
      provide_value_for: "Provide or correct value for",
      save_and_resume: "Save Corrections & Resume",
      resuming: "Resuming Pipeline...",
      success_title: "Application Form Filled Successfully",
      success_subtitle: "All pages assembled in original sequence with structured manifest.",
      download_pdf: "Download Filled PDF",
      view_manifest: "View Manifest JSON",
      route_history_title: "Orchestrator Route History",
      nodes_executed: "nodes executed",
    },
  },
  hi: {
    translation: {
      app_title: "बहुभाषी एजेंटिक फॉर्म भरण प्रणाली",
      app_subtitle: "ऑफलाइन-प्रथम लैंगग्राफ ऑर्केस्ट्रेशन • स्पष्टीकरण योग्य सत्यापन • 20+ पृष्ठ समर्थन",
      preview_layout: "फॉर्म लेआउट पूर्वावलोकन",
      run_button: "एजेंटिक फॉर्म भरना शुरू करें",
      running_orchestrator: "ऑर्केस्ट्रेटर एजेंट निष्पादन में है...",
      checklist_title: "आवश्यक सहायक दस्तावेज",
      checklist_subtitle: "प्रत्येक दस्तावेज की आवश्यकता के साथ आधिकारिक नियामक या संस्थागत कारण दिया गया है।",
      checklist_readiness: "दस्तावेज पूर्णता",
      checklist_uploaded_badge: "अपलोड किया गया",
      why_needed: "आवश्यकता का कारण:",
      file_attached: "संलग्न फाइल:",
      upload: "अपलोड करें",
      replace: "बदलें",
      optional: "वैकल्पिक",
      review_title: "मानवीय समीक्षा और सत्यापन आवश्यक",
      review_subtitle: "एजेंट रुका हुआ है क्योंकि किसी समस्या के लिए मानवीय पुष्टि या सुधार की आवश्यकता है।",
      why_review_needed: "समीक्षा क्यों आवश्यक है:",
      what_to_enter: "क्या दर्ज करें:",
      need_term_help: "क्या आपको इस शब्द में सहायता चाहिए?",
      term_explanation: "सरकारी फॉर्म शब्दावली विवरण:",
      provide_value_for: "इसके लिए सही मान दर्ज करें",
      save_and_resume: "सुधार सहेजें और आगे बढ़ें",
      resuming: "पाइपलाइन पुनः प्रारंभ की जा रही है...",
      success_title: "आवेदन पत्र सफलतापूर्वक भरा गया",
      success_subtitle: "सभी पृष्ठ मूल क्रम में संरचित मैनिफेस्ट के साथ संकलित किए गए हैं।",
      download_pdf: "भरा हुआ पीडीएफ डाउनलोड करें",
      view_manifest: "मैनिफेस्ट JSON देखें",
      route_history_title: "ऑर्केस्ट्रेटर रूट इतिहास",
      nodes_executed: "नोड्स निष्पादित",
    },
  },
  mr: {
    translation: {
      app_title: "बहुभाषिक एजेंटिक फॉर्म भरण प्रणाली",
      app_subtitle: "ऑफलाइन-प्रथम लँगग्राफ ऑर्केस्ट्रेशन • स्पष्टीकरणात्मक पडताळणी • 30 पृष्ठे समर्थन",
      preview_layout: "फॉर्म लेआउट पूर्वावलोकन",
      run_button: "एजेंटिक फॉर्म भरणे सुरू करा",
      running_orchestrator: "ऑर्केस्ट्रेटर एजंट्स कार्यरत आहेत...",
      checklist_title: "आवश्यक सहाय्यक कागदपत्रे",
      checklist_subtitle: "प्रत्येक कागदपत्रासाठी अधिकृत वैधानिक किंवा संस्थात्मक कारण दिले आहे.",
      checklist_readiness: "कागदपत्र पूर्णता",
      checklist_uploaded_badge: "अपलोड केले",
      why_needed: "आवश्यकतेचे कारण:",
      file_attached: "जोडलेली फाइल:",
      upload: "अपलोड करा",
      replace: "बदला",
      optional: "ऐच्छिक",
      review_title: "मानवी पुनरावलोकन आणि पडताळणी आवश्यक",
      review_subtitle: "एजंट थांबला आहे कारण एका क्षेत्रासाठी मानवी पुष्टी किंवा दुरुस्ती आवश्यक आहे.",
      why_review_needed: "पुनरावलोकन का आवश्यक आहे:",
      what_to_enter: "काय प्रविष्ट करावे:",
      need_term_help: "या संज्ञेबद्दल मदत हवी आहे का?",
      term_explanation: "सरकारी फॉर्म संज्ञा स्पष्टीकरण:",
      provide_value_for: "यासाठी योग्य मूल्य प्रविष्ट करा",
      save_and_resume: "दुरुस्त्या जतन करा आणि पुढे जा",
      resuming: "पाइपलाइन पुन्हा सुरू होत आहे...",
      success_title: "अर्ज यशस्वीरित्या भरला गेला",
      success_subtitle: "सर्व पृष्ठे मूळ क्रमाने संरचित मॅनिफेस्टसह तयार केली आहेत.",
      download_pdf: "भरलेला PDF डाउनलोड करा",
      view_manifest: "मॅनिफेस्ट JSON पहा",
      route_history_title: "ऑर्केस्ट्रेटर मार्ग इतिहास",
      nodes_executed: "नोड्स पूर्ण",
    },
  },
};

i18n
  .use(initReactI18next)
  .init({
    resources,
    lng: initialLanguage,
    fallbackLng: "en",
    interpolation: {
      escapeValue: false,
    },
  });

export const changeLanguage = (lng: string) => {
  i18n.changeLanguage(lng);
  if (typeof window !== "undefined") {
    localStorage.setItem("app_language", lng);
  }
};

export default i18n;
