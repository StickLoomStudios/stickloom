
const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const path = require("node:path");
const puppeteer = require(process.env.STICKLOOM_PUPPETEER || "puppeteer");
const [url, output, fixture] = process.argv.slice(2);

(async () => {
  assert(url && output && fixture);
  const health = await (await fetch(url + "health")).json();
  assert.equal(health.framework, "laravel-rust");
  await fs.mkdir(output, {recursive:true});
  const browser = await puppeteer.launch({headless:true, executablePath:process.env.STICKLOOM_BROWSER,
    userDataDir:path.join(output,"test-profile")});
  const states = [];
  try {
    for (const [width,height] of [[1440,960],[1024,768],[390,844]]) {
      const context = await browser.createBrowserContext();
      const page = await context.newPage();
      await page.setViewport({width,height});
      const save = async name => {
        const filename = name + "-" + width + ".png";
        await page.screenshot({path:path.join(output,filename),fullPage:true});
        states.push(filename);
      };
      await page.goto(url,{waitUntil:"domcontentloaded"});
      await page.waitForFunction(() => document.querySelectorAll("#gallery button").length === 9);
      await page.waitForFunction(() => document.querySelector(".hero-shot").naturalWidth > 0);
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth),width);
      await save("gallery");
      await page.click("#new");
      await page.waitForFunction(() => document.getElementById("title").textContent === "Untitled project" &&
        document.getElementById("art").naturalWidth > 0);
      await save("new-project");
      await (await page.$("#file")).uploadFile(fixture);
      await page.waitForFunction(() => document.getElementById("error").textContent.includes("Unsupported animation property"));
      await save("invalid-import");
      await context.close();
    }
    await fs.writeFile(path.join(output,"baseline-browser.json"),JSON.stringify({release:"0.1.0rc4",states,health},null,2));
    console.log(states);
  } finally { await browser.close(); }
})().catch(error => {console.error(error);process.exitCode=1;});
