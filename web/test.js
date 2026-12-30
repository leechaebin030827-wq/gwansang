import { chromium } from "playwright";
import assert from "node:assert/strict";
import { mkdirSync } from "node:fs";
mkdirSync("test-output", { recursive: true });
const browser = await chromium.launch({
  channel: "chrome",
  args: [
    "--use-fake-device-for-media-stream",
    "--use-fake-ui-for-media-stream",
  ],
});
try {
  for (const [width, height] of [
    [1366, 840],
    [390, 844],
  ]) {
    const p = await browser.newPage({ viewport: { width, height } });
    p.on("pageerror", console.error);
    p.on("console", (m) => {
      if (m.type() === "error") console.error(m.text());
    });
    await p.goto("http://127.0.0.1:4173/");
    await p.evaluate(() => document.fonts.ready);
    assert(await p.evaluate(() => document.body.scrollWidth <= innerWidth));
    await p.screenshot({
      path: "test-output/" + width + ".png",
      fullPage: true,
    });
    await p.click("#topics button:nth-child(2)");
    await p.click("#demo");
    await p.waitForSelector("#result:visible,#error:not(:empty)", {
      timeout: 15000,
    });
    assert.equal(await p.innerText("#error"), "");
    assert.match(await p.innerText("#result small"), /인연운/);
    await p.screenshot({
      path: "test-output/result" + width + ".png",
      fullPage: true,
    });
    const file = p.waitForEvent("download", { timeout: 5000 });
    await p.click("#save");
    assert.match((await file).suggestedFilename(), /png$/);
    await p.click("#result .back");
    await p.setInputFiles("input", "assets/sample.jpg");
    await p.waitForSelector("#result");
    await p.click("#result .back");
    await p.click("#open");
    await p.click("#snap", { timeout: 5000 });
    await p.waitForSelector("#error:not(:empty)", { timeout: 5000 });
    assert(await p.evaluate(() => !document.querySelector("video").srcObject));
    await p.close();
  }
} finally {
  await browser.close();
}
