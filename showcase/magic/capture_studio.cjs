// Capture real, local RC3 Studio screens for the workflow film.
const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const path = require("node:path");
const puppeteer = require(process.env.STICKLOOM_PUPPETEER || "puppeteer");
const [url, input, output] = process.argv.slice(2);

async function main() {
  assert.match(url, /^http:\/\/127\.0\.0\.1:\d+$/);
  await fs.mkdir(output, {recursive:true});
  const browser = await puppeteer.launch({headless:true,executablePath:process.env.STICKLOOM_BROWSER,
    defaultViewport:{width:1440,height:900,deviceScaleFactor:1}});
  try {
    const page = await browser.newPage();
    const errors = [];
    page.on("pageerror", e => errors.push(e.message));
    await page.goto(url,{waitUntil:"domcontentloaded"});
    await page.waitForFunction(() => document.querySelectorAll("#gallery button").length === 9);
    await page.waitForFunction(() => document.querySelector(".hero-shot").naturalWidth > 0);
    const save = name => page.screenshot({path:path.join(output,name+".png")});
    await save("01-gallery");
    await (await page.$("#file")).uploadFile(path.resolve(input));
    await page.waitForFunction(() => document.querySelectorAll(".scene").length === 3 &&
      document.querySelector("#art").naturalWidth > 0 && !document.querySelector("#art").hidden);
    await page.click("#check");
    await page.waitForFunction(() => document.querySelector("#status").textContent.includes("passed validation"));
    await save("02-validation");
    await page.click("#next-scene");
    await page.waitForFunction(() => document.querySelector("#art").alt === "The channel fills");
    await save("03-scene-two");
    await page.select("#resolution","360p");
    await page.click("#render");
    await page.waitForFunction(() => !document.querySelector("#cancel").hidden,{timeout:20000});
    await save("04-rendering");
    await page.waitForFunction(() => !document.querySelector("#download-video").hidden,{timeout:160000});
    const uri = await page.$eval("#download-video",item => item.href);
    const response = await fetch(uri);
    assert.equal(response.status,200);
    await fs.writeFile(path.join(output,"studio-render.mp4"),Buffer.from(await response.arrayBuffer()));
    await page.waitForFunction(() => document.querySelector("#film").readyState >= 2,{timeout:15000});
    await save("05-export-ready");
    await page.$eval("#film",async film => {film.muted=true; await film.play();});
    for (let frame=0;frame<32;frame++) {
      await save("play-"+String(frame).padStart(3,"0"));
      await new Promise(resolve => setTimeout(resolve,90));
    }
    await save("06-playing");
    assert.deepEqual(errors,[]);
    const duration = await page.$eval("#film",film => film.duration);
    await fs.writeFile(path.join(output,"capture.json"),JSON.stringify({
      workflow:["gallery","import","validation","storyboard","render","MP4 export","recorded playback"],
      duration,frames_captured:32,source:path.basename(input),errors,
    },null,2)+"\n");
  } finally {
    await browser.close();
  }
}
main().catch(error => {console.error(error);process.exitCode=1;});
