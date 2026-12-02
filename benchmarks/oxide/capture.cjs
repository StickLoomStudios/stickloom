// Record only the isolated benchmark tab at original wall-clock speed.
const fs = require("node:fs/promises");
const path = require("node:path");
const assert = require("node:assert/strict");
const {performance} = require("node:perf_hooks");
const puppeteer = require(process.env.STICKLOOM_PUPPETEER || "puppeteer");
const {screenClock} = require("./screen_clock.cjs");
const [url, directory, ffmpeg] = process.argv.slice(2);

async function main(){
  assert.match(url,/^http:\/\/127\.0\.0\.1:\d+$/);
  const browser = await puppeteer.launch({
    headless:true,executablePath:process.env.STICKLOOM_BROWSER,
    // The render supervisor owns the process deadline. Keep Chrome's in-flight
    // wait alive over a complete long film, including independent verification.
    protocolTimeout:1900000,
    args:["--autoplay-policy=no-user-gesture-required","--disable-background-networking"],
    defaultViewport:{width:1920,height:1080,deviceScaleFactor:1},
  });
  let recorder, readScreenClock;
  const events=[];
  const clock=performance.now();
  const note=(name, values={})=>events.push({name,utc:new Date().toISOString(),elapsedMs:performance.now()-clock,...values});
  try{
    const page=await browser.newPage();
    await page.setRequestInterception(true);
    page.on("request",req=>req.url().startsWith(url+"/") ? req.continue() : req.abort());
    await page.goto(url,{waitUntil:"domcontentloaded"});
    await page.waitForFunction(()=>!!document.body.dataset.state);
    readScreenClock=screenClock(page);
    recorder=await page.screencast({path:path.join(directory,"original.webm"),ffmpegPath:ffmpeg,
      fps:30,format:"webm",speed:1,quality:30});
    note("screencast started");
    await fs.writeFile(path.join(directory,"recorder-ready.json"),JSON.stringify(events[0]));
    await page.waitForFunction(()=>["verified","failed"].includes(document.body.dataset.state),
      {timeout:0,polling:120});
    const status=await page.evaluate(()=>document.body.dataset.state);
    if(status==="verified"){
      await page.waitForFunction(()=>document.querySelector("video").currentTime>=4 ||
        (!document.querySelector("#studio").hidden && document.querySelector("#studio").naturalWidth>0),
        {timeout:25000});
      const playback=await page.$eval("video",video=>video.currentTime);
      note("verified screen and playback", {playback});
      await page.screenshot({path:path.join(directory,"completed.png")});
      await new Promise(resolve=>setTimeout(resolve,900));
    }
    note("screencast stopping",{status});
  } finally {
    if(recorder) await recorder.stop();
    if(readScreenClock) await fs.writeFile(path.join(directory,"frame-clock.json"),
      JSON.stringify(readScreenClock(),null,2)+"\n");
    await fs.writeFile(path.join(directory,"capture-events.json"),JSON.stringify(events,null,2)+"\n");
    await browser.close();
  }
}
main().catch(error=>{console.error(error);process.exitCode=1;});
