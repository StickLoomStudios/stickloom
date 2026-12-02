
const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const path = require("node:path");
const puppeteer = require(process.env.STICKLOOM_PUPPETEER || "puppeteer");
const [url, folder] = process.argv.slice(2);
(async () => {
  const browser = await puppeteer.launch({headless:true, executablePath:process.env.STICKLOOM_BROWSER,
    userDataDir:path.join(folder, "repair-browser")});
  try {
    await browser.defaultBrowserContext().overridePermissions(url, ["clipboard-read", "clipboard-sanitized-write"]);
    const page = await browser.newPage();
    await page.goto(url, {waitUntil:"domcontentloaded"});
    await (await page.$("#file")).uploadFile(path.join(folder, "attempt-1.json"));
    await page.waitForSelector("#repair:not([hidden])");
    await page.click("#repair");
    await page.click("#include-source");
    await page.click("#copy-edit");
    await page.waitForFunction(() => document.querySelector("#edit-status").textContent === "Prompt copied.");
    const prompt = await page.evaluate(() => navigator.clipboard.readText());
    assert.match(prompt, /ACTUAL VALIDATION ERRORS/);
    assert.match(prompt, /Field required/);
    await fs.writeFile(path.join(folder, "repair-prompt.txt"), prompt);
    console.log("Captured", Buffer.byteLength(prompt), "bytes from Studio's repair clipboard.");
  } finally { await browser.close(); }
})().catch(error => { console.error(error);process.exitCode=1; });
