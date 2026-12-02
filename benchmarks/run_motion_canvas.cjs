// Render the locally installed Motion Canvas exporter without UI click timing.
const assert = require("node:assert/strict");
const { spawn } = require("node:child_process");
const fs = require("node:fs/promises");
const path = require("node:path");
const puppeteer = require(process.env.STICKLOOM_PUPPETEER || "puppeteer");

(async () => {
  const launched = performance.now();
  const base = path.resolve(process.argv[2]);
  const run = spawn(process.execPath, [path.join(base,"node_modules/vite/bin/vite.js"),"--config","vite.config.mjs"],
    {cwd:base,windowsHide:true,stdio:["ignore","ignore","inherit"]});
  let browser;
  try {
    let page;
    const endpoint = "http://127.0.0.1:8791/bench.html";
    for (let i=0; i<60; i++){
      try { if ((await fetch(endpoint)).ok) break; } catch {}
      await new Promise(resolve => setTimeout(resolve,250));
    }
    browser = await puppeteer.launch({headless:true, executablePath:process.env.STICKLOOM_BROWSER});
    page = await browser.newPage();
    const logs = [];
    page.on("pageerror", e => logs.push(e.message));
    page.on("console", m => { if (m.type()==="error") logs.push(m.text()); });
    await page.goto(endpoint);
    await page.waitForFunction(() => typeof window.renderRail === "function", {timeout:22000}).catch(e=>{
      throw Error(logs.join("\n") || e.message);
    });
    const start = performance.now();
    await page.setDefaultTimeout(120000);
    const result = await page.evaluate(() => Promise.race([window.renderRail(), new Promise((_,reject) => setTimeout(() => reject(Error('Motion Canvas timed out')),120000))]));
    const elapsed = (performance.now()-start)/1000;
    assert.equal(result,0,logs.join("\n"));
    const evidence = {startup_seconds:(start-launched)/1000,elapsed,logs,
      renderer:"Motion Canvas browser renderer and FFmpeg exporter"};
    await fs.writeFile(path.join(base,"bench-result.json"),JSON.stringify(evidence,null,2));
    console.log(evidence);
  } finally {
    if (browser) await browser.close();
    run.kill();
  }
})().catch(error=>{console.error(error);process.exitCode=1});
