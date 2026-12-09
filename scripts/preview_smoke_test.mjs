import { chromium } from "playwright";

const url = process.env.PREVIEW_URL;
if (!url || !/^https:\/\//i.test(url)) throw new Error("PREVIEW_URL must be HTTPS.");

const browser = await chromium.launch({ headless: true });
const page = await browser.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 1 });
const errors = [];
page.on("pageerror", error => errors.push(error.message));
page.on("console", message => { if (message.type() === "error") errors.push(message.text()); });

try {
  const response = await page.goto(url, { waitUntil: "domcontentloaded", timeout: 30000 });
  if (!response || response.status() >= 400) throw new Error("Preview returned an unsuccessful HTTP status.");
  const facts = await page.evaluate(() => {
    const nav = performance.getEntriesByType("navigation")[0];
    const viewport = document.querySelector('meta[name="viewport"]');
    return {
      title: document.title,
      hasMain: Boolean(document.querySelector("main")),
      hasH1: Boolean(document.querySelector("h1")),
      hasViewport: Boolean(viewport),
      hasHorizontalOverflow: document.documentElement.scrollWidth > window.innerWidth,
      ttfbMs: nav ? nav.responseStart - nav.requestStart : null
    };
  });
  if (!facts.title || !facts.hasMain || !facts.hasH1 || !facts.hasViewport) throw new Error("Preview failed semantic/mobile viewport checks.");
  if (facts.hasHorizontalOverflow) throw new Error("Preview has horizontal overflow at 390px mobile width.");
  if (facts.ttfbMs === null || facts.ttfbMs >= 200) throw new Error(`Preview TTFB gate failed: ${facts.ttfbMs}ms (target <200ms).`);
  if (errors.length) throw new Error("Browser errors: " + errors.slice(0, 5).join(" | "));
  console.log(JSON.stringify({ status: "PASS", ...facts, browserErrors: 0 }));
} finally {
  await browser.close();
}
