const assert = require("node:assert/strict");
const {spawn} = require("node:child_process");
const fs = require("node:fs/promises");
const path = require("node:path");
const {once} = require("node:events");
const puppeteer = require(process.env.STICKLOOM_PUPPETEER || "puppeteer");

const root = process.env.STICKLOOM_USABILITY_ROOT || path.resolve(__dirname,"../..");
const selected = process.argv[2] || "polished";
const runName = selected + (process.argv[3] ? "-" + process.argv[3] : "");
const evidence = path.join(root, "evidence", runName);
const runtime = path.join(root, "runtimes", selected === "python" ? "polished" : selected);
const workspace = path.join(root, "projects", runName + "-browser");
const modes = new Set(["before", "polished", "python"]);
assert(modes.has(selected));
const optional = process.env.STICKLOOM_USABILITY_EXTRAS;
const env = Object.fromEntries(Object.entries(process.env)
  .filter(([key]) => !/^(STICKLOOM_|FONTCONFIG_|PYTHON|PIP_|BLENDER_USER_|PHONEMIZER_)/i.test(key)));
Object.assign(env, {
  TEMP: path.join(root, "temp"), TMP: path.join(root, "temp"),
  APPDATA: path.join(root, "profiles", "roaming"), LOCALAPPDATA: path.join(root, "profiles", "local"),
  USERPROFILE: path.join(root, "profiles"),
  STICKLOOM_FFMPEG: path.join(runtime, "media/bin/ffmpeg.exe"),
  STICKLOOM_FFPROBE: path.join(runtime, "media/bin/ffprobe.exe"),
  STICKLOOM_RASTER_NATIVE: path.join(runtime, "native/stickloom-svg-probe.exe"),
  BLENDER_USER_CONFIG: path.join(root, "profiles/blender-config"),
  BLENDER_USER_SCRIPTS: path.join(root, "profiles/blender-scripts"),
  BLENDER_USER_DATAFILES: path.join(root, "profiles/blender-data"),
  BLENDER_USER_EXTENSIONS: path.join(root, "profiles/blender-extensions"),
  PYTHONNOUSERSITE:"1", PYTHONDONTWRITEBYTECODE:"1",
});
if (optional) env.STICKLOOM_BLENDER = path.join(optional,"blender/blender.exe");
if (selected !== "python") env.STICKLOOM_STUDIO_NATIVE = path.join(runtime, "native/stickloom-studio.exe");
const receipt = {mode:selected, checks:[], screenshots:[], jobs:[]};
let studio, browser, page, origin;
const faults = [];
const pause = ms => new Promise(resolve => setTimeout(resolve, ms));

async function launchStudio() {
  const child = spawn(path.join(runtime, "python/python.exe"),
     ["-I","-B","-u","-m","stickloom.cli","studio","--workspace",workspace,"--port","0",
      ...(optional ? ["--models",path.join(optional,"kokoro")] : [])], {env,cwd:root,windowsHide:true,stdio:["ignore","pipe","pipe"]});
  studio = child;
  child.stderr.on("data", bytes => process.stderr.write(bytes));
  const headline = await Promise.race([
    once(child.stdout, "data").then(([bytes]) => String(bytes).trim().split(/\r?\n/)[0]),
    once(child, "exit").then(([code]) => {throw Error("Studio exited " + code);}),
    pause(18000).then(() => {throw Error("Studio start timed out");}),
  ]);
  assert.match(headline, /^http:\/\/127\.0\.0\.1:\d+$/);
  origin = headline;
  const response = await fetch(origin);
  assert.equal(response.status, 200);
  await response.text();
  console.log("Studio", selected, origin);
}
async function stopStudio() {
  if (!studio || studio.exitCode !== null || studio.signalCode !== null) return;
  const stopped = once(studio,"exit");
  studio.kill();
  await stopped;
}
async function observe(target) {
  target.on("pageerror", error => faults.push(error.message));
  await target.goto(origin, {waitUntil:"domcontentloaded"});
  await target.waitForFunction(() => document.querySelectorAll("#gallery .card").length === 9 ||
     document.querySelector("#empty-projects")?.textContent.includes("get started"));
}
async function screenshot(name, all=false) {
  await page.screenshot({path:path.join(evidence,name+".png"), fullPage:all});
  receipt.screenshots.push(name+".png");
}
const readyTitle = (expected, image=true) => page.waitForFunction((name, requireImage) => {
  const project = document.querySelector("#project");
  const art = document.querySelector("#art");
  return !project.hidden && document.querySelector("#title").textContent === name &&
    document.querySelector("#loading").hidden && (!requireImage || !art.hidden && art.naturalWidth);
}, {timeout:16000}, expected, image);

async function inspectLayout(orientation) {
  return page.evaluate(expected => {
    const canvas = document.querySelector("#screen").getBoundingClientRect();
    const art = document.querySelector("#art").getBoundingClientRect();
    const d = Math.abs(canvas.x + canvas.width/2 - art.x - art.width/2);
    return {centerDistance:d, ratio:art.width/art.height, expected};
  },orientation);
}
async function captureFilm(name) {
  await page.waitForFunction(() => document.querySelector("#film").readyState >= 2, {timeout:17000});
  await page.$eval("#film", async video => {video.muted = true; await video.play();});
  await page.waitForFunction(() => document.querySelector("#film").currentTime > .15);
  const proof = await page.$eval("#film", video => {
    video.pause();
    return {time:video.currentTime, width:video.videoWidth,height:video.videoHeight};
  });
  await screenshot(name);
  return proof;
}
async function clickText(selector, name) {
  for (let attempt = 0; attempt < 12; attempt++) {
    const items = await page.$$(selector);
    for (const item of items) {
      if (await item.evaluate((node, expected) => node.textContent.trim() === expected ||
        node.getAttribute("aria-label") === expected, name)) {
        try {
          await item.click();
          return;
        } catch (error) {
          if (!/detached|not clickable/.test(error.message)) throw error;
        }
      }
    }
    await pause(100);
  }
  throw Error("Could not find " + name + " for " + selector);
}
async function paste(text) {
  await page.click("#paste-project");
  await page.waitForSelector("#paste-dialog[open]");
  await page.evaluate(value => navigator.clipboard.writeText(value), text);
  await page.focus("#pasted-json");
  await page.keyboard.down("Control");
  await page.keyboard.press("v");
  await page.keyboard.up("Control");
  assert.equal(await page.$eval("#pasted-json", node => node.value), text);
  await page.click("#paste-form button[type=submit]");
}
async function drop(file, selector) {
  await page.$eval(selector, node => node.scrollIntoView({block:"center"}));
  const center = await page.$eval(selector, node => {
    const box = node.getBoundingClientRect();
    return {x:Math.round(box.x + box.width/2), y:Math.round(box.y + box.height/2)};
  });
  const cdp = await page.createCDPSession();
  const data = {items:[], files:[file],dragOperationsMask:1};
  try {
    for (const type of ["dragEnter","dragOver","drop"]) {
      await cdp.send("Input.dispatchDragEvent",{type,...center,data});
    }
  } finally {
    await cdp.detach();
  }
  assert.equal(new URL(page.url()).origin, origin);
}
async function render(orientation, capture, cancellation=false) {
  await page.select("#orientation", orientation);
  await page.select("#resolution","360p");
  await page.waitForFunction(() => document.querySelector("#screen").getAttribute("aria-busy")==="false");
  await page.click("#render");
  await page.waitForSelector("#progress:not([hidden])", {timeout:12000});
  if (cancellation) {
    await page.click("#cancel");
    await page.waitForSelector("#recover:not([hidden])",{timeout:15000});
    await pause(1500);
    await page.click("#recover");
  }
  if (capture) await screenshot("06-render-progress");
  await page.waitForSelector("#download-video:not([hidden])", {timeout:90000});
  const url = await page.$eval("#download-video", item => item.href);
  assert.equal((await fetch(url,{headers:{Range:"bytes=0-63"}})).status,206);
  const captions = await page.$eval("#download-captions", item => item.href);
  assert.match(await (await fetch(captions)).text(),/^WEBVTT/);
  const proof = await captureFilm((orientation === "vertical" ? "08-portrait-playback" : "07-landscape-playback"));
  assert(orientation === "vertical" ? proof.height > proof.width : proof.width > proof.height);
  const id = url.split("/").at(-2);
  receipt.jobs.push({id, orientation,...proof});
}
async function runBefore() {
  await screenshot("01-home", true);
  await page.click("#start-ai");
  await page.type("#idea","An illustrated float rises as the channel fills.");
  await screenshot("02-create",true);
  await (await page.$("#file")).uploadFile(path.join(root,"source/src/stickloom/examples/native-reference.json"));
  await readyTitle("Illustrative float motion");
  await screenshot("03-landscape",true);
  await page.select("#orientation","vertical");
  await page.waitForFunction(() => document.querySelector("#screen").classList.contains("portrait") &&
    document.querySelector("#screen").getAttribute("aria-busy")==="false");
  await screenshot("04-portrait",true);
}
async function runPolished() {
  const example = await (await fetch(origin + "/api/examples/native-reference")).json();
  for (const scene of example.scenes) scene.duration_frames = 225;
  const input = path.join(evidence,"source-for-test.json");
  await fs.writeFile(input, JSON.stringify(example, null, 2));
  const invalid = path.join(root,"source/tests/fixtures/founder-import-errors.json");
  await page.browserContext().overridePermissions(origin,["clipboard-read", "clipboard-sanitized-write"]);
  await page.waitForFunction(() => document.querySelector(".hero-shot").naturalWidth > 0 &&
    document.querySelectorAll("#home-gallery .card").length === 9);
  assert.equal(await page.$eval("#home-title", node => node.innerText.replace(/\s+/g," ")),
    "Make motion with StickLoom.");
  assert.equal(await page.$eval("#continue-creating", node => node.hidden),true);
  assert.equal(await page.$eval("#empty-projects", node => node.getClientRects().length),0);
  assert.equal(await page.$eval("#render-history", node => node.getClientRects().length),0);
  assert.equal(await page.$eval(".hero-shot", node => new URL(node.src).pathname),"/lantern-hero.webp");
  await screenshot("01-cinematic-home",true);
  await page.click("#nav-examples");
  await page.waitForSelector("#examples:not([hidden])");
  assert.equal(await page.$eval("#nav-examples", node => node.getAttribute("aria-current")),"page");
  assert.equal(await page.$$("#gallery .card").then(nodes => nodes.length),9);
  await page.goBack();
  await page.waitForSelector("#home:not([hidden])");
  await page.click("#start-ai");
  await page.type("#idea","An illustrated float rises as the channel fills.");
  await page.click("#copy-creation");
  await page.waitForSelector(".return-ready");
  assert.match(await page.evaluate(() => navigator.clipboard.readText()), /An illustrated float rises/);
  await screenshot("02-create");
  const fullBrief = "\n  Keep the leading and trailing space.\n" + " \tصوت · 間 · 🌿\n".repeat(1000) + "  \n";
  await page.$eval("#idea", (node, value) => { node.value = value; }, fullBrief);
  for (const id of ["copy-creation", "copy-deepseek", "copy-coding-agent"]) {
    await page.evaluate(() => navigator.clipboard.writeText(""));
    await page.click("#" + id);
    await page.waitForFunction(async () => (await navigator.clipboard.readText()).includes("NARRATION AUTHORING STANDARD"));
    // Windows clipboard text may represent the same line breaks as CRLF.
    const copied = (await page.evaluate(() => navigator.clipboard.readText())).replace(/\r\n/g, "\n");
    assert.ok(copied.includes("==== BEGIN CREATOR BRIEF 1 ====\n" + fullBrief + "\n==== END CREATOR BRIEF 1 ===="));
  }
  await paste(JSON.stringify(example, null, 2));
  await readyTitle("Illustrative float motion");
  assert((await inspectLayout("landscape")).centerDistance < 1);
  assert(Math.abs((await inspectLayout("landscape")).ratio - 16/9) < .04);
  await screenshot("03-landscape",true);
  const beforeInvalid = await page.$eval("#source", node => node.value);
  await drop(invalid,"#render-heading");
  await page.waitForSelector("#repair:not([hidden])");
  assert.equal(await page.$eval("#source", node => node.value),beforeInvalid);
  await page.click("#repair");
  await page.waitForSelector("#ai-edit[open]");
  assert.equal(await page.$eval("#ai-diagnostics", node => node.children.length),4);
  await page.click("#ai-edit .dialog-header button");
  await screenshot("05-invalid-import");
  await drop(input, "#project-importer");
  await readyTitle("Illustrative float motion");
  const revise = {...example,title:"Revised float motion"};
  await page.click("#revise");
  await page.type("#revision","Keep the artwork and give the float a clearer title.");
  await page.click("#copy-edit");
  await page.waitForFunction(() => document.querySelector("#edit-status").textContent.includes("Prompt copied"));
  assert.match(await page.evaluate(() => navigator.clipboard.readText()),/give the float a clearer title/);
  await page.click("#reimport");
  const fence = String.fromCharCode(96).repeat(3);
  await paste("Here is the updated project.\n\n" + fence + "json\n" + JSON.stringify(revise,null,2) + "\n" + fence);
  await readyTitle("Revised float motion");
  await page.click("#restore-previous");
  await readyTitle("Illustrative float motion");
  assert.equal(await page.$eval("#source", node => node.value),beforeInvalid);
  await page.select("#orientation","vertical");
  await page.waitForFunction(() => document.querySelector("#screen").classList.contains("portrait") &&
    document.querySelector("#screen").getAttribute("aria-busy")==="false");
  assert((await inspectLayout("portrait")).centerDistance < 1);
  assert(Math.abs((await inspectLayout("portrait")).ratio - 9/16) < .04);
  await page.focus(".scene");
  await page.keyboard.press("ArrowRight");
  await page.waitForFunction(() => document.querySelector("#art").alt === "Water level falls");
  assert.equal(await page.$eval(".scene[aria-pressed=true]", node =>
    node.querySelector(".current-scene").getClientRects().length),1);
  await screenshot("04-portrait",true);
  await render("horizontal",true,true);
  await render("vertical",false);
  await page.click("#nav-projects");
  await page.waitForSelector("#render-history li:nth-child(2)");
  assert.match(await page.$eval("#user-projects", node => node.textContent),/15 s · Rendered/);
  await screenshot("09-home-projects",true);
  const downloads = path.join(root, "exports", runName);
  await fs.mkdir(downloads,{recursive:true});
  const downloadClient = await page.createCDPSession();
  await downloadClient.send("Browser.setDownloadBehavior",{behavior:"allow",downloadPath:downloads});
  const latestExport = await page.$eval(".history-item:first-child a", node =>
    ({url:node.href,name:node.download}));
  await page.click(".history-item:first-child a");
  const expectedVideo = Buffer.from(await (await fetch(latestExport.url)).arrayBuffer());
  let downloaded;
  for (let attempt = 0; attempt < 40 && !downloaded; attempt++) {
    downloaded = await fs.readFile(path.join(downloads,latestExport.name)).catch(() => null);
    if (!downloaded) await pause(150);
  }
  assert.deepEqual(downloaded,expectedVideo);
  await clickText(".history-item button","Play");
  await page.waitForFunction(() => document.querySelector("#history-video").currentTime > .14);
  await screenshot("10-history-playback");
  await page.click("#history-player .dialog-header button");
  await clickText(".history-item button","Output location");
  const exportPath = await page.$eval("#output-path", node => node.value);
  assert(path.relative(workspace,exportPath).startsWith("exports" + path.sep));
  await fs.access(exportPath);
  await page.click("#copy-output-path");
  const copiedPath = await page.evaluate(() => navigator.clipboard.readText());
  assert.equal(copiedPath,exportPath);
  await page.click("#output-location .dialog-header button");
  await fs.rename(exportPath, exportPath+".qa-offline");
  const refreshed = await (await fetch(origin + "/api/history")).json();
  const missing = refreshed.renders[0].output;
  assert(path.relative(workspace,missing).startsWith("jobs" + path.sep));
  await fs.rename(missing, missing+".qa-offline");
  await page.click("#nav-projects");
  await page.waitForFunction(() => document.querySelector("#render-history").textContent.includes("Video missing"));
  await screenshot("11-missing-output");
  await clickText(".history-item:first-child button","Open project");
  await readyTitle("Illustrative float motion");
  await page.click("#nav-projects");
  await clickText("#user-projects button","Duplicate Illustrative float motion");
  await page.click("#library-action-submit");
  await page.waitForFunction(() => document.querySelector("#user-projects").textContent.includes("Illustrative float motion copy"));
  await clickText("#user-projects button","Rename Illustrative float motion copy");
  await page.$eval("#library-name", input => { input.value = "Personal variation"; });
  await page.click("#library-action-submit");
  await page.waitForFunction(() => document.querySelector("#user-projects").textContent.includes("Personal variation"));
  const savedJSON = path.join(evidence,"selection-fixture.json");
  await fs.writeFile(savedJSON, JSON.stringify({...example,title:"Selected file project"},null,2));
  const [chooser] = await Promise.all([page.waitForFileChooser(),page.click("#browse-files")]);
  await chooser.accept([savedJSON]);
  await readyTitle("Selected file project");
  await page.click("#nav-examples");
  await page.waitForSelector("#examples:not([hidden])");
  await clickText("#gallery article:first-child .card-actions button","Hide");
  await page.waitForFunction(() => document.querySelectorAll("#gallery .card").length === 8);
  await page.click("#hide-all-examples");
  await page.waitForSelector("#no-examples:not([hidden])");
  await page.waitForFunction(async () => (await (await fetch("/api/library")).json()).preferences.enabled === false);
  const previousOrigin = origin;
  await stopStudio();
  await launchStudio();
  assert.notEqual(origin,previousOrigin);
  page = await browser.newPage();
  await observe(page);
  await page.waitForFunction(() => document.querySelectorAll("#continue-projects li").length === 3 &&
    document.querySelectorAll("#render-history li").length === 2 && document.querySelector("#home-examples").hidden);
  assert.equal(await page.$$("#continue-projects img").then(nodes => nodes.length),3);
  assert.equal(await page.$eval("#featured", node => node.hidden),true);
  await screenshot("14-home-after-restart",true);
  await clickText("#continue-projects button","Open Illustrative float motion");
  await readyTitle("Illustrative float motion",false);
  assert.equal(await page.$eval("#restore-previous", node => node.hidden),false);
  assert.equal(await page.$eval("#film-view", node => node.getAttribute("aria-pressed")),"true");
  await page.waitForFunction(() => document.querySelector("#film").readyState >= 2);
  await page.click("#nav-settings");
  await page.waitForSelector("#settings:not([hidden])");
  const individual = await page.$eval("#hidden-examples button", node => node.textContent);
  assert.match(individual,/Restore /);
  await screenshot("15-settings",true);
  await page.click("#hidden-examples button");
  await page.waitForFunction(() => document.querySelectorAll("#gallery .card").length === 9);
  await page.click("#expand-home-examples");
  await page.waitForFunction(() => !document.querySelector("#home-examples").open);
  await page.click("#browse");
  assert.equal(await page.$eval("#home-examples", node => node.open),false);
  await page.click("#home-examples summary");
  await page.waitForFunction(async () => (await (await fetch("/api/library")).json()).preferences.expanded);
  await page.click("#nav-examples");
  await page.waitForSelector("#examples:not([hidden])");
  await screenshot("12-examples-restored",true);
  await clickText("#gallery article:first-child .card-actions button","Duplicate");
  await readyTitle(example.title === "Lantern current" ? example.title + " copy" : "Lantern current copy");
  await page.click("#nav-projects");
  await page.waitForFunction(() => document.querySelectorAll("#user-projects li").length === 4);
  await clickText("#user-projects button","Remove Illustrative float motion");
  assert.match(await page.$eval("#library-action-description", node => node.textContent),/export/i);
  await page.click("#library-action-submit");
  await page.waitForFunction(() => document.querySelectorAll("#user-projects li").length === 3 &&
    document.querySelectorAll("#render-history li").length === 2);
  await fs.access(input);
  await fs.access(missing+".qa-offline");
  await fs.access(exportPath+".qa-offline");
  const remaining = receipt.jobs[0];
  const partial = await fetch(origin+"/api/jobs/"+remaining.id+"/video",{headers:{Range:"bytes=0-63"}});
  assert.equal(partial.status,206);
  assert.equal((await partial.arrayBuffer()).byteLength,64);
  const snapshot = await fetch(origin+"/api/jobs/"+remaining.id+"/project");
  assert.equal(snapshot.status,200);
  assert.equal((await snapshot.json()).title,example.title);
  const offline = await fetch(origin+"/api/jobs/"+receipt.jobs[1].id+"/video");
  assert.equal(offline.status,404);
  await offline.text();
  await page.click("#browse");
  await page.setViewport({width:390,height:844,isMobile:true,hasTouch:true});
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth),390);
  assert.equal(await page.$$("#studio-nav [data-page]").then(nodes => nodes.length),4);
  await screenshot("13-phone-home",true);
  receipt.checks = ["real clipboard keyboard paste: raw and fenced JSON","browser file chooser","Chromium file drag and drop",
    "invalid drop preserves current source without navigation","AI creation, repair and revision prompts","previous version restore",
    "centered landscape and portrait scene","thumbnail and keyboard active scene","render progress, cancel and resume",
    "portrait and landscape MP4 playback and range/caption export","versioned history with source and locations",
    "missing output recovery view","rename, duplicate and remove","restart on a new port preserves projects, history and preferences",
    "hide individual/all examples, restore and duplicate","390px workspace",
    "original Lantern hero and full home gallery with empty library/history off Home",
    "four navigable screens, active nav and browser Back",
    "three latest personal project thumbnails and home gallery visibility across restart"];
}

(async () => {
  await fs.mkdir(evidence,{recursive:true});
  await fs.mkdir(path.join(root,"profiles/local"),{recursive:true});
  await fs.mkdir(path.join(root,"profiles/roaming"),{recursive:true});
  try {
    await launchStudio();
    browser = await puppeteer.launch({headless:"shell",
      executablePath:process.env.STICKLOOM_BROWSER || path.join(root,"cache/browser/chrome-headless-shell-win64/chrome-headless-shell.exe"),
      userDataDir:path.join(root,"profiles/browser-"+runName),
      defaultViewport:{width:1440,height:1000},args:["--disable-background-networking","--disable-component-update","--disable-sync"]});
    page = await browser.newPage();
    await observe(page);
    if (selected === "before") await runBefore();
    else await runPolished();
    assert.deepEqual(faults,[]);
    receipt.browser = await browser.version();
    receipt.status = "passed";
    console.log(receipt.checks);
  } catch(error) {
    receipt.status = "failed";
    receipt.error = String(error.stack || error);
    if (page) await screenshot("last-state-on-failure",true).catch(() => {});
    throw error;
  } finally {
    receipt.pageErrors = faults;
    await fs.writeFile(path.join(evidence,"browser-receipt.json"),JSON.stringify(receipt,null,2));
    if (browser) await browser.close();
    await stopStudio();
  }
})().catch(error => {console.error(error);process.exitCode=1;});
