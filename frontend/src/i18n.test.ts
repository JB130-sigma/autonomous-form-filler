import { describe, it, expect, beforeEach } from "vitest";
import i18n, { changeLanguage } from "./i18n";

describe("i18n internationalization configuration", () => {
  beforeEach(async () => {
    localStorage.clear();
    await i18n.changeLanguage("en");
  });

  it("loads English strings by default", () => {
    expect(i18n.t("app_title")).toBe("Multilingual Agentic Form Filler");
    expect(i18n.t("run_button")).toBe("Run Agentic Form Filler");
    expect(i18n.t("checklist_title")).toBe("Required Supporting Documents");
  });

  it("switches language to Hindi and persists preference in localStorage", async () => {
    changeLanguage("hi");
    expect(localStorage.getItem("app_language")).toBe("hi");
    expect(i18n.language).toBe("hi");

    expect(i18n.t("app_title")).toBe("बहुभाषी एजेंटिक फॉर्म भरण प्रणाली");
    expect(i18n.t("run_button")).toBe("एजेंटिक फॉर्म भरना शुरू करें");
    expect(i18n.t("checklist_title")).toBe("आवश्यक सहायक दस्तावेज");
    expect(i18n.t("preview_layout")).toBe("फॉर्म लेआउट पूर्वावलोकन");
  });

  it("switches back to English cleanly", async () => {
    changeLanguage("hi");
    expect(i18n.t("run_button")).toBe("एजेंटिक फॉर्म भरना शुरू करें");

    changeLanguage("en");
    expect(localStorage.getItem("app_language")).toBe("en");
    expect(i18n.t("run_button")).toBe("Run Agentic Form Filler");
  });

  it("switches to Marathi and persists preference in localStorage", async () => {
    changeLanguage("mr");
    expect(localStorage.getItem("app_language")).toBe("mr");
    expect(i18n.language).toBe("mr");
    expect(i18n.t("run_button")).toBe("एजेंटिक फॉर्म भरणे सुरू करा");
    expect(i18n.t("checklist_title")).toBe("आवश्यक सहाय्यक कागदपत्रे");
  });
});
