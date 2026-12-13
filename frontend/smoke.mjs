import { chromium } from "playwright-core";
import assert from "node:assert/strict";
const {
  STUDIO_URL = "http://localhost:5173",
  STUDIO_EMAIL,
  STUDIO_PASSWORD,
  BROWSER_CHANNEL = "msedge",
} = process.env;
const url = new URL(STUDIO_URL);
assert(
  ["localhost", "127.0.0.1"].includes(url.hostname),
  "Use a local studio server",
);
const browser = await chromium.launch({ channel: BROWSER_CHANNEL });
try {
  const page = await browser.newPage();
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("response", (response) => {
    if (response.status() >= 400)
      errors.push(response.status() + " " + response.url());
  });
  await page.goto(url.origin);
  await page.locator("#email").waitFor();
  if (STUDIO_EMAIL && STUDIO_PASSWORD) {
    await page.locator("#email").fill(STUDIO_EMAIL);
    await page.locator("#password").fill(STUDIO_PASSWORD);
    await page.getByRole("button", { name: "Sign in", exact: true }).click();
    await page.locator(".hero").waitFor();
  }
  for (const width of [1440, 820, 375]) {
    await page.setViewportSize({ width, height: 815 });
    const check = async () => {
      await page.waitForLoadState("networkidle");
      assert(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
        "Overflow at " + width + " on " + page.url(),
      );
    };
    await check();
    await page.getByLabel("Toggle theme").click();
    if (!STUDIO_EMAIL || !STUDIO_PASSWORD) continue;
    for (const name of [
      "Overview",
      "AI Studio",
      "Topic Research",
      "Script Editor",
      "Video Generator",
      "Media Library",
      "Content Calendar",
      "Publishing",
      "Analytics",
      "Settings",
    ]) {
      if (width < 1024) await page.getByLabel("Open navigation").click();
      await page
        .locator("nav:visible")
        .getByRole("link", { name, exact: true })
        .click();
      await check();
      assert(await page.locator("main h1").first().isVisible());
    }
  }
  if (STUDIO_EMAIL && STUDIO_PASSWORD)
    await page
      .locator("main")
      .getByRole("button", { name: "Sign out", exact: true })
      .click();
  assert.deepEqual(errors, []);
  console.log(
    STUDIO_EMAIL && STUDIO_PASSWORD
      ? "Workspace checks passed"
      : "Sign-in layout passed. Set STUDIO_EMAIL and STUDIO_PASSWORD for workspace navigation checks.",
  );
} finally {
  await browser.close();
}
