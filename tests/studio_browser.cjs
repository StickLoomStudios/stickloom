// Use the local studio wrapper and exercise the same routes as a creator.
const assert = require("node:assert/strict");
const {once} = require("node:events");
const {execFileSync, spawn} = require("node:child_process");
const path = require("node:path");
const fs = require("node:fs/promises");
const puppeteer = require(process.env.STICKLOOM_PUPPETEER || "puppeteer");

const [python, workspace, input, extra] = process.argv.slice(2);
if (!python || !workspace || !input) throw Error("Supply Python, workspace, and a JPEG-free project JSON path.");

(async () => {
  await fs.mkdir(workspace);
  const started = performance.now();
  const command = ["-B", "-m", "stickloom.cli", "studio", "--workspace", workspace, "--port", "0"];
  if (process.env.STICKLOOM_MODELS) command.push("--models", process.env.STICKLOOM_MODELS);
  const studio = spawn(python, command, {windowsHide: true, stdio: ["ignore", "pipe", "inherit"]});
  let browser;
  try {
    const [head] = await once(studio.stdout, "data");
    const url = String(head).trim();
    assert.match(url, /^http:\/\/127\.0\.0\.1:\d+$/);
    const launch = performance.now() - started;
    const external = await fetch(url + "/api/inspect", {
      method:"POST", headers: {"Content-Type":"application/json", Origin:"http://other.local"},
      body:"{}",
    });
    assert.equal(external.status, 403);
    browser = await puppeteer.launch({headless: true, executablePath: process.env.STICKLOOM_BROWSER,
      defaultViewport: {width: 1430, height: 950}});
    const page = await browser.newPage();
    const faults = [];
    page.on("pageerror", e => faults.push(e.message));
    await page.goto(url, {waitUntil:"domcontentloaded"});
    await page.waitForFunction(() => document.querySelectorAll("#gallery .example-open").length === 9);
    await page.waitForSelector("#home-import .import-zone", {visible:true});
    await page.click("#nav-examples");
    const welcomeMs = performance.now() - started;
    await page.screenshot({path:path.join(workspace, "studio-welcome.png"), fullPage:true});
    await page.focus("#search");
    await page.keyboard.type("mechanical");
    await page.waitForFunction(() => document.querySelectorAll("#gallery .example-open").length === 3);
    await page.keyboard.type(" unavailable");
    await page.waitForFunction(() => !document.querySelector("#no-results").hidden);
    await page.$eval("#search", input => {input.value = ""; input.dispatchEvent(new Event("input"));});
    const phone = await browser.newPage();
    await phone.setViewport({width:390,height:844,isMobile:true,hasTouch:true});
    await phone.goto(url, {waitUntil:"domcontentloaded"});
    await phone.waitForSelector("#home-gallery .example-open");
    assert.equal(await phone.evaluate(() => document.documentElement.scrollWidth), 390);
    await phone.screenshot({path:path.join(workspace, "studio-phone.png"), fullPage:true});
    await phone.close();
    const exampleStarted = performance.now();
    await page.click('[aria-label="Why the Moon changes shape"]');
    await page.waitForFunction(() => document.querySelector("#title").textContent === "Why the Moon changes shape" &&
      document.querySelectorAll(".scene").length === 6 && document.querySelector("#art").naturalWidth > 0);
    const openExampleMs = performance.now() - exampleStarted;
    await page.click("#new");
    await page.waitForSelector("#creation:not([hidden])");
    await page.click("#creation-blank");
    await page.waitForFunction(() => document.querySelector("#title").textContent === "Untitled project" &&
      document.querySelector("#art").naturalWidth > 0 && document.querySelector("#loading").hidden);
    await page.focus("#check");
    await page.keyboard.press("Enter");
    await page.waitForFunction(() => document.querySelector("#status").textContent.includes("passed validation"))
      .catch(async error => {
        await page.screenshot({path:path.join(workspace, "validation-failure.png"), fullPage:true});
        throw new Error((await page.$eval("#error", el => el.textContent)) || error.message);
      });
    await (await page.$("#file")).uploadFile(input);
    await page.waitForFunction(() => !document.querySelector("#art").hidden);
    await page.waitForFunction(() => document.querySelectorAll(".scene").length === 3 && document.querySelector("#art").naturalWidth > 0);
    await page.focus(".scene");
    await page.keyboard.press("ArrowRight");
    await page.waitForFunction(() => document.querySelector("#art").alt === "The channel fills");
    assert.equal(await page.evaluate(() => document.activeElement.getAttribute("aria-pressed")), "true");
    await page.screenshot({path:path.join(workspace, "studio-storyboard.png"), fullPage:true});
    await page.click("#render");
    await page.waitForFunction(() => !document.querySelector("#cancel").hidden, {timeout:15000});
    assert.equal(await page.$eval("#progress", item => item.hidden), false);
    await page.click("#cancel");
    await page.waitForFunction(() => !document.querySelector("#recover").hidden, {timeout:12000});
    await new Promise(r => setTimeout(r,1500));
    await page.click("#recover");
    await page.waitForFunction(() => !document.querySelector("#download-video").hidden, {timeout:120000});
    const video = await page.$eval("#download-video", el => el.href);
    const media = await fetch(video, {headers:{Range:"bytes=0-63"}});
    assert.equal(media.status,206);
    assert.equal((await media.arrayBuffer()).byteLength,64);
    const vtt = await page.$eval("#download-captions", item => ({url:item.href, visible:!item.hidden}));
    assert(vtt.visible);
    assert((await (await fetch(vtt.url)).text()).startsWith("WEBVTT"));
    await page.waitForFunction(() => document.querySelector("#film").readyState >= 2, {timeout:20000});
    const duration = await page.$eval("#film", media => media.duration);
    assert.equal(duration, 15);
    await page.$eval("#film",async media => {media.muted=true; await media.play();});
    await page.waitForFunction(() => document.querySelector("#film").currentTime > .35);
    await page.$eval("#film", media => media.pause());
    await page.click("#scene-view");
    await page.waitForFunction(() => !document.querySelector("#art").hidden);
    assert.equal(await page.$eval("#download-video", item => item.href), video);
    await page.click("#film-view");
    await page.screenshot({path:path.join(workspace, "studio-export.png"), fullPage:true});
    assert.deepEqual(faults, []);
    const report = {launch_ms:launch, welcome_including_browser_ms:welcomeMs, open_showcase_ms:openExampleMs, duration,
      checks:["same-origin enforcement", "gallery", "new project", "import", "validation", "storyboard",
        "scene preview", "render", "cancel", "resume", "playback", "MP4 range export",
        "gallery artwork and editable showcases", "gallery search and empty state", "390px layout", "storyboard keyboard navigation",
        "progress indicator", "caption export", "scene and film switching"]};
    if (extra === "--extra") {
      for (const [title, narrated] of [["Cam and follower",false],["Illustrative float motion",true]]) {
        await page.click("#nav-examples");
        await page.evaluate(title => [...document.querySelectorAll("#gallery .example-open")]
          .find(item => item.getAttribute("aria-label") === title).click(), title);
        await page.waitForFunction(title => document.querySelector("#title").textContent === title, {}, title);
        if (narrated) await page.click("#speak");
        await page.click("#render");
        await page.waitForFunction(() => !document.querySelector("#download-video").hidden, {timeout:120000});
        const mediaURL = await page.$eval("#download-video", el => el.href);
        assert.notEqual(mediaURL, video);
        const file = path.join(workspace, narrated ? "narrated.mp4" : "blender.mp4");
        const response = await fetch(mediaURL);
        await fs.writeFile(file, Buffer.from(await response.arrayBuffer()));
        const streams = JSON.parse(execFileSync(process.env.STICKLOOM_FFPROBE,
          ["-v","error","-show_streams","-of","json",file])).streams;
        assert.equal(streams.some(stream => stream.codec_type === "audio"), narrated);
        await page.waitForFunction(() => document.querySelector("#film").readyState >= 2, {timeout:15000});
        report.checks.push(narrated ? "Puck narration and playable MP4" : "Blender project and playable MP4");
      }
    }
    await fs.writeFile(path.join(workspace,"browser.json"),JSON.stringify(report,null,2));
    console.log(report);
  } finally {
    if (browser) await browser.close();
    studio.kill();
  }
})().catch(error => { console.error(error); process.exitCode=1; });
