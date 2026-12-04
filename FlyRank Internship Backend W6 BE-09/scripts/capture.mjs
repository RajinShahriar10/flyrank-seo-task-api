// Capture visual proof from a real browser using the locally installed Edge.
// Usage: node scripts/capture.mjs
// Requires `npm run dev` and `npm run inngest` to be running.

import { chromium } from "playwright-core";

const BASE_URL = process.argv[2] ?? "http://localhost:3000";
const EDGE_PATH =
  process.env.EDGE_PATH ??
  "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe";

const browser = await chromium.launch({
  executablePath: EDGE_PATH,
  headless: true,
  args: ["--no-sandbox", "--disable-gpu"],
});

try {
  const page = await browser.newPage({ viewport: { width: 1600, height: 950 } });
  await page.goto(BASE_URL, { waitUntil: "networkidle", timeout: 60000 });
  await page.waitForSelector(".react-flow__node", { timeout: 30000 });
  await page.waitForTimeout(900);
  await page.screenshot({ path: "docs/screenshots/01-editor.png" });
  console.log("Saved docs/screenshots/01-editor.png");

  await page.getByRole("button", { name: /Run flow/i }).click();
  await page.waitForTimeout(1200);
  await page.screenshot({ path: "docs/screenshots/02-running.png" });
  console.log("Saved docs/screenshots/02-running.png");

  await page.waitForFunction(
    () => {
      // Badges are styled uppercase, and innerText reflects that transform.
      const text = document.body.innerText.toUpperCase();
      return (
        (text.includes("COMPLETED") || text.includes("FAILED")) &&
        text.includes("DECISION TRACE")
      );
    },
    null,
    { timeout: 180000 },
  );
  await page.waitForTimeout(500);
  await page.screenshot({ path: "docs/screenshots/03-trace.png" });
  console.log("Saved docs/screenshots/03-trace.png");

  await page.getByRole("button", { name: /^History\b/i }).click();
  await page.waitForTimeout(500);
  await page.screenshot({ path: "docs/screenshots/04-history.png" });
  console.log("Saved docs/screenshots/04-history.png");
} finally {
  await browser.close();
}
