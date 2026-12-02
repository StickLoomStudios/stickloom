// Exercise the review page and its bundled media on loopback.
const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const path = require("node:path");
const puppeteer = require(process.env.STICKLOOM_PUPPETEER || "puppeteer");
const [base, output] = process.argv.slice(2);

async function seek(page, position) {
  await page.$eval("video", (video, value) => {
    video.currentTime = value;
    if (!video.seeking && Math.abs(video.currentTime-value) < .1) return;
    return new Promise((resolve, reject) => {
      const cancel = setTimeout(() => reject(new Error("Video seek timed out.")), 9000);
      video.addEventListener("seeked", () => {clearTimeout(cancel); resolve();}, {once:true});
      video.addEventListener("error", () => {clearTimeout(cancel); reject(video.error);}, {once:true});
    });
  },position);
  await page.waitForFunction(value => { const video=document.querySelector("video");
    return video.readyState >= 2 && Math.abs(video.currentTime-value) < .11; },{},position);
}

async function main() {
  assert.match(base,/^http:\/\/127\.0\.0\.1:\d+$/);
  await fs.mkdir(output,{recursive:true});
  const browser = await puppeteer.launch({headless:true,executablePath:process.env.STICKLOOM_BROWSER,
    defaultViewport:{width:1440,height:980}});
  try {
    await browser.defaultBrowserContext().overridePermissions(base,["clipboard-read","clipboard-sanitized-write"]);
    const page = await browser.newPage();
    const errors = [];
    const external = [];
    page.on("pageerror",error => errors.push(error.message));
    page.on("request",request => {
      if (!request.url().startsWith(base+"/") && !request.url().startsWith("data:")) external.push(request.url());
    });
    await page.goto(base,{waitUntil:"networkidle0"});
    await page.waitForFunction(() => { const video=document.querySelector("video");
      return video.duration === 48 && video.readyState >= 2; });
    await page.screenshot({path:path.join(output,"desktop.png"),fullPage:true});
    const nav = await page.$$eval("header nav a",links => links.map(link => link.hash));
    assert.deepEqual(nav,["#create","#studio","#develop"]);
    await page.click("#copy");
    await page.waitForFunction(() => document.querySelector("#copy-status").textContent === "Prompt copied.");
    const copy = await page.evaluate(async () => [await navigator.clipboard.readText(),document.querySelector("#request").value]);
    assert(copy[0].includes("mechanical watch"));
    assert.equal(copy[0],copy[1]);
    const visited = await page.$$eval("main a[href]:not([href^='#'])",links => [...new Set(links.map(link => link.href))]);
    for (const url of visited) {
      const response = await fetch(url,{method:"HEAD"});
      assert.equal(response.status,200,url);
      assert(Number(response.headers.get("content-length")) > 0,url);
    }
    const track = await fetch(base+"/media/save-me-a-seat.vtt");
    assert((await track.text()).startsWith("WEBVTT"));
    const hashes = new Set();
    for (const pos of [.8,21.6,24.2,41.0]) {
      await seek(page,pos);
      hashes.add(await page.$eval("video", video => {
        const canvas=document.createElement("canvas");
        canvas.width=32; canvas.height=18;
        canvas.getContext("2d").drawImage(video,0,0,32,18);
        return canvas.toDataURL();
      }));
      await page.$("video").then(player => player.screenshot({path:path.join(output,"seek-"+pos+".png")}));
    }
    assert.equal(hashes.size,4);
    await page.$eval("video",async film => {film.scrollIntoView(); film.muted=true; await film.play();});
    await page.waitForFunction(() => document.querySelector("video").currentTime > 41.2);
    await page.$eval("video",film => film.pause());
    const mobile = await browser.newPage();
    await mobile.setViewport({width:390,height:844,isMobile:true,hasTouch:true,deviceScaleFactor:1});
    await mobile.goto(base,{waitUntil:"domcontentloaded"});
    assert.equal(await mobile.evaluate(() => document.documentElement.scrollWidth),390);
    await mobile.screenshot({path:path.join(output,"phone.png"),fullPage:true});
    assert.deepEqual(errors,[]);
    assert.deepEqual(external,[]);
    const report = {links:visited.length,walkthroughs:nav,clipboard:"exact text verified",
      video:{duration:48,played:true,seeks:[.8,21.6,24.2,41.0],caption_track:true},
      mobile_width:390,external_requests:external,page_errors:errors};
    await fs.writeFile(path.join(output,"site-verification.json"),JSON.stringify(report,null,2)+"\n");
    console.log(report);
  } finally {
    await browser.close();
  }
}
main().catch(err => {console.error(err);process.exitCode=1;});
