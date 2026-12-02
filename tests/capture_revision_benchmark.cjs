
const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const path = require("node:path");
const puppeteer = require(process.env.STICKLOOM_PUPPETEER || "puppeteer");
const [url, output] = process.argv.slice(2);
const requests = [
  ["explain-shadows","Give the opening scene two more seconds. Preserve the final two scenes exactly."],
  ["cinematic-kite","Make the final rooftop scene more cinematic by warming its window light. Keep the first two scenes unchanged."],
  ["zipper-mechanism","Create a portrait version for a phone. Keep the original landscape artwork unchanged and supply a portrait composition for every scene."]
];
(async () => {
  const browser = await puppeteer.launch({headless:true,executablePath:process.env.STICKLOOM_BROWSER,
    userDataDir:path.join(output,"revision-browser"),defaultViewport:{width:1200,height:900}});
  try {
    await browser.defaultBrowserContext().overridePermissions(url,["clipboard-read","clipboard-sanitized-write"]);
    const page = await browser.newPage();
    await page.goto(url,{waitUntil:"domcontentloaded"});
    for (const [slug,instructions] of requests) {
      const directory = path.join(output,slug);
      const source = path.join(directory,"attempt-1.json");
      const original = JSON.parse(await fs.readFile(source,"utf8"));
      await (await page.$("#file")).uploadFile(source);
      await page.waitForFunction(title => document.getElementById("title").textContent === title,{},original.title);
      await page.click("#revise");
      await page.type("#revision",instructions);
      await page.click("#include-source");
      await page.click("#copy-edit");
      await page.waitForFunction(() => document.querySelector("#edit-status").textContent === "Prompt copied.");
      const prompt=await page.evaluate(() => navigator.clipboard.readText());
      assert(prompt.includes(instructions));
      assert(prompt.includes(original.title));
      await fs.writeFile(path.join(directory,"revision-prompt.txt"),prompt);
      await page.click('#ai-edit button[aria-label="Close AI workspace"]');
    }
    console.log("Captured " + requests.length + " revision prompts from the Studio clipboard.");
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
