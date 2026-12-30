/**
 * playwright_runner.js
 * --------------------
 * Bounded, safety-gated Playwright Chromium automation runner for online forms.
 * Rules:
 * - Never bypasses CAPTCHA / MFA / access controls (aborts cleanly if detected).
 * - Never clicks legal declaration checkboxes or submit buttons without explicit approval flags.
 * - Captures screenshots for human verification before submission.
 */

const fs = require("fs");
const path = require("path");

function resolvePlaywright() {
  const candidates = [
    process.env.PLAYWRIGHT_NODE_PATH,
    path.resolve(__dirname, "../../../frontend/node_modules/playwright"),
    "playwright",
  ].filter(Boolean);
  for (const cand of candidates) {
    try {
      return require(cand);
    } catch (_) {
      // try next candidate
    }
  }
  throw new Error("Playwright Node runtime could not be resolved.");
}

async function detectSafetyBlocks(page) {
  return await page.evaluate(() => {
    const html = (document.body ? document.body.innerText : "") || "";
    const lower = html.toLowerCase();
    const captchaSelectors = [
      "iframe[src*='recaptcha']",
      "iframe[src*='hcaptcha']",
      "iframe[src*='turnstile']",
      ".g-recaptcha",
      ".h-captcha",
      ".cf-turnstile",
      "[id*='captcha' i]",
      "[name*='captcha' i]",
    ];
    for (const sel of captchaSelectors) {
      if (document.querySelector(sel)) {
        return { blocked: true, reason: `CAPTCHA detected (${sel})` };
      }
    }
    if (
      lower.includes("verify you are human") ||
      lower.includes("enter one-time password") ||
      lower.includes("two-factor authentication")
    ) {
      return { blocked: true, reason: "Human verification / MFA challenge detected on target page" };
    }
    return { blocked: false, reason: null };
  });
}

async function inspectDomFields(page) {
  return await page.evaluate(() => {
    const fields = [];
    const seen = new Set();
    const els = document.querySelectorAll("input, select, textarea, button");
    els.forEach((el, idx) => {
      const tag = el.tagName.toLowerCase();
      const type = (el.getAttribute("type") || (tag === "select" ? "select" : tag === "textarea" ? "textarea" : "text")).toLowerCase();
      if (type === "hidden") return;
      const id = el.getAttribute("id") || "";
      const name = el.getAttribute("name") || "";
      const placeholder = el.getAttribute("placeholder") || "";
      const aria = el.getAttribute("aria-label") || "";
      let labelText = "";
      if (id) {
        const lbl = document.querySelector(`label[for="${CSS.escape(id)}"]`);
        if (lbl) labelText = (lbl.innerText || "").trim();
      }
      if (!labelText) {
        const parentLbl = el.closest("label");
        if (parentLbl) labelText = (parentLbl.innerText || "").trim();
      }
      if (!labelText && tag === "button") {
        labelText = (el.innerText || "").trim();
      }
      const selector = id
        ? `#${CSS.escape(id)}`
        : type === "radio" && name && el.getAttribute("value") !== null
        ? `input[type="radio"][name="${CSS.escape(name)}"][value="${CSS.escape(el.getAttribute("value") || "")}"]`
        : name
        ? `${tag}[name="${CSS.escape(name)}"]`
        : `${tag}:nth-of-type(${idx + 1})`;
      if (seen.has(selector)) return;
      seen.add(selector);

      const options = [];
      if (tag === "select") {
        el.querySelectorAll("option").forEach((o) => {
          if (o.value || o.textContent) {
            options.push({ value: o.value, label: (o.textContent || "").trim() });
          }
        });
      }
      const combinedLabel = `${labelText} ${name} ${id}`.toLowerCase();
      const isLegal = /(declaration|terms|conditions|consent|certify|agree)/i.test(combinedLabel);
      const isPayment = /(card.?number|cvv|payment|upi|netbanking)/i.test(combinedLabel);
      fields.push({
        tag,
        type,
        id,
        name,
        label: labelText || placeholder || aria || name || id,
        value_attr: el.getAttribute("value") || "",
        required: el.hasAttribute("required"),
        selector,
        options,
        is_legal_declaration: isLegal,
        is_payment_field: isPayment,
      });
    });
    return fields;
  });
}

async function main() {
  const payloadPath = process.argv[2];
  if (!payloadPath) throw new Error("Missing payload JSON file path.");
  const req = JSON.parse(fs.readFileSync(payloadPath, "utf-8"));
  const playwright = resolvePlaywright();

  const browser = await playwright.chromium.launch({ headless: true });
  const context = await browser.newContext({ viewport: { width: 1280, height: 840 } });
  const page = await context.newPage();

  const result = {
    status: "ok",
    url: req.url,
    page_title: "",
    discovered_fields: [],
    filled_actions: [],
    skipped_actions: [],
    screenshot_path: null,
    submitted: false,
    error: null,
  };

  try {
    await page.goto(req.url, { waitUntil: "domcontentloaded", timeout: 20000 });
    result.page_title = await page.title();

    const safety = await detectSafetyBlocks(page);
    if (safety.blocked) {
      result.status = "blocked_captcha_or_mfa";
      result.error = safety.reason;
      if (req.screenshot_path) {
        fs.mkdirSync(path.dirname(req.screenshot_path), { recursive: true });
        await page.screenshot({ path: req.screenshot_path, fullPage: true });
        result.screenshot_path = req.screenshot_path;
      }
      process.stdout.write(JSON.stringify(result));
      return;
    }

    const stepMax = Number(req.max_steps || 3);
    const filledSet = new Set();
    for (let step = 0; step < stepMax; step++) {
      const fields = await inspectDomFields(page);
      for (const f of fields) {
        if (!result.discovered_fields.some((d) => d.selector === f.selector)) {
          result.discovered_fields.push(f);
        }
      }

      if (req.action === "fill_preview" || req.action === "submit_approved") {
        for (const item of req.mappings || []) {
          const sel = item.selector;
          if (!sel || filledSet.has(sel)) continue;
          const loc = page.locator(sel).first();
          if ((await loc.count()) === 0) continue;
          if (!(await loc.isVisible().catch(() => false))) continue;

          // Block password/legal/payment fields unless safe/approved
          if (item.field_type === "password" || item.is_payment_field) {
            result.skipped_actions.push({ selector: sel, reason: "Sensitive password/payment field blocked from auto-fill" });
            filledSet.add(sel);
            continue;
          }
          if (item.is_legal_declaration && !(req.explicit_user_approval && req.legal_declaration_approved)) {
            result.skipped_actions.push({ selector: sel, reason: "Legal declaration requires explicit user approval" });
            filledSet.add(sel);
            continue;
          }

          try {
            if (item.field_type === "select") {
              await loc.selectOption({ label: String(item.value) }).catch(async () => {
                await loc.selectOption(String(item.value));
              });
              result.filled_actions.push({ selector: sel, label: item.label, action: "select", value: item.value });
            } else if (item.field_type === "checkbox") {
              const truthy = ["true", "yes", "1", "on", "checked"].includes(String(item.value).toLowerCase());
              if (truthy) {
                await loc.check();
                result.filled_actions.push({ selector: sel, label: item.label, action: "check", value: true });
              }
            } else if (item.field_type === "radio") {
              await loc.check();
              result.filled_actions.push({ selector: sel, label: item.label, action: "radio", value: item.value });
            } else if (item.field_type === "file" && item.file_path) {
              await loc.setInputFiles(item.file_path);
              result.filled_actions.push({ selector: sel, label: item.label, action: "upload", value: path.basename(item.file_path) });
            } else if (item.value !== undefined && item.value !== null && String(item.value) !== "") {
              let fillVal = String(item.value);
              if (item.field_type === "date") {
                const dm = fillVal.match(/^(\d{2})[\/\-](\d{2})[\/\-](\d{4})$/);
                if (dm) fillVal = `${dm[3]}-${dm[2]}-${dm[1]}`;
              }
              await loc.fill(fillVal);
              result.filled_actions.push({ selector: sel, label: item.label, action: "fill", value: fillVal });
            }
            filledSet.add(sel);
          } catch (fieldErr) {
            result.skipped_actions.push({
              selector: sel,
              reason: `Could not fill ${item.label || sel}: ${String(fieldErr && fieldErr.message ? fieldErr.message : fieldErr).slice(0, 120)}`,
            });
          }
        }
      }

      if (req.multi_step_next_selector && step < stepMax - 1) {
        const nextBtn = page.locator(req.multi_step_next_selector).first();
        if ((await nextBtn.count()) > 0 && (await nextBtn.isVisible())) {
          await nextBtn.click();
          await page.waitForTimeout(200);
          continue;
        }
      }
      break;
    }

    if (req.action === "submit_approved") {
      if (!req.explicit_user_approval) {
        result.status = "approval_required";
        result.error = "Submission blocked: explicit_user_approval is false.";
      } else {
        const subBtn = page.locator(req.submit_selector || "button[type='submit'], input[type='submit']").first();
        if ((await subBtn.count()) > 0) {
          await subBtn.click();
          await page.waitForLoadState("domcontentloaded", { timeout: 10000 }).catch(() => {});
          result.submitted = true;
          result.page_title = await page.title();
          result.url = page.url();
          result.status = "submitted";
        } else {
          result.status = "error";
          result.error = "No submit button found on page.";
        }
      }
    } else if (req.action === "fill_preview") {
      result.status = "preview_ready";
    } else {
      result.status = "inspected";
    }

    if (req.screenshot_path) {
      fs.mkdirSync(path.dirname(req.screenshot_path), { recursive: true });
      await page.screenshot({ path: req.screenshot_path, fullPage: true });
      result.screenshot_path = req.screenshot_path;
    }
  } catch (err) {
    result.status = "error";
    result.error = String(err && err.message ? err.message : err);
  } finally {
    await browser.close();
  }

  process.stdout.write(JSON.stringify(result));
}

main().catch((err) => {
  process.stdout.write(JSON.stringify({ status: "error", error: String(err && err.message ? err.message : err) }));
  process.exit(1);
});
