// Exercise the local-only source workflow against a production Next server.
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { readFile } from "node:fs/promises";

const { chromium } = createRequire(import.meta.url)("playwright-core");
const browser = await chromium.launch({ channel: "chrome" });
try {
  for (const width of [1440, 390]) {
    const page = await browser.newPage({ viewport: { width, height: 960 } });
    const errors = [];
    page.on("pageerror", error => errors.push(error.message));
    const button = name => page.getByRole("button", { name, exact: true });
    const checkWidth = async () => {
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
      assert.ok(overflow <= 1, "Horizontal overflow at " + width + "px by " + overflow);
    };
    await page.goto("http://127.0.0.1:3000/compare");
    await button("Analyze design").waitFor();
    await checkWidth();
    await button(/Load 8 .*16-bit counter/).click();
    await button("Build and compare").click();
    await page.locator(".rtl-verdict-banner.rtl-verdict-pass").waitFor();
    await checkWidth();
    await button("Analyze one design").click();
    await page.locator(".rtl-verdict-banner").waitFor({ state: "hidden" });
    await page.getByPlaceholder("Detect automatically").fill("");
    await button("Analyze design").click();
    await page.getByRole("heading", { name: /counter .*PASS/ }).waitFor();
    await checkWidth();
    const pending = page.waitForEvent("download");
    await button("Download analysis").click();
    const download = await pending;
    const result = JSON.parse(await readFile(await download.path(), "utf8"));
    assert.equal(result.top, "counter");
    assert.equal(result.verdict, "PASS");
    await page.getByPlaceholder("Detect automatically").fill("another_top");
    await button("Download analysis").waitFor({ state: "hidden" });
    assert.deepEqual(errors, []);
    await page.close();
    console.log("Local editor passed at", width);
  }
} finally {
  await browser.close();
}
