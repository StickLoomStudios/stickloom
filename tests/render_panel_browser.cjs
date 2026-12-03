const assert = require("node:assert/strict");
const {spawn} = require("node:child_process");
const {once} = require("node:events");
const fs = require("node:fs/promises");
const path = require("node:path");
const puppeteer = require(process.env.STICKLOOM_PUPPETEER || "puppeteer");

const root = path.resolve(process.env.STICKLOOM_RENDER_QA);
const runtime = path.resolve(process.env.STICKLOOM_INSTALLED_RUNTIME);
const projectFolder = path.join(root, "projects");
const title = "The two-format concert";
const baseline = process.argv.includes("--baseline");
const localSource = process.argv.includes("--local-source");
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));

const env = Object.fromEntries(Object.entries(process.env).filter(([name]) => !/^(STICKLOOM_|FONTCONFIG_|PYTHON|PIP_)/i.test(name)));
Object.assign(env, {
  STICKLOOM_FFMPEG: path.join(runtime, "media/bin/ffmpeg.exe"),
  STICKLOOM_FFPROBE: path.join(runtime, "media/bin/ffprobe.exe"),
  STICKLOOM_RASTER_NATIVE: path.join(runtime, "native/stickloom-svg-probe.exe"),
  USERPROFILE: path.join(root, "profile"), APPDATA: path.join(root, "profile/roaming"),
  LOCALAPPDATA: path.join(root, "profile/local"), TMP: path.join(root, "tmp"), TEMP: path.join(root, "tmp"),
});
if (process.env.STICKLOOM_RENDER_STUDIO) env.STICKLOOM_STUDIO_NATIVE = process.env.STICKLOOM_RENDER_STUDIO;

function project() {
  function scene(i, blue) {
    const artwork = (w, h) => ({svg:`<svg viewBox="0 0 ${w} ${h}"><rect width="${w}" height="${h}" fill="${blue ? "#14344d" : "#263747"}"/><rect x="${w*.08}" y="${h*.3}" width="${w*.84}" height="${h*.4}" fill="#0d1822" rx="28"/><circle id="beat" cx="${w*.25}" cy="${h*.5}" r="65" fill="${blue ? "#d5f892" : "#ffd48c"}"/></svg>`,
      animations:[{target:"beat", property:"cx", keyframes:[{at:0, value:w*.25}, {at:1, value:w*.75}]}]});
    return {title:`Musical beat ${i}`, line:"The beat moves through the hall.", explanation:"Follow the beat across the stage.",
      duration_frames:115, renderer:"fframes", artwork:{horizontal:artwork(1280,720), vertical:artwork(720,1280)}};
  }
  return {format:"stickloom_mixed_v1", composition:"full_canvas", title, summary:"Two musical beats move across a dark stage.",
    scenes:[scene(1,true),scene(2,false),scene(3,true),scene(4,false)]};
}

let studio, browser, page, origin;
const receipt = {browserErrors:[]};
async function start() {
  const app = ["studio", "--workspace", projectFolder, "--port", "0"];
  const code = "import runpy,sys; sys.path.insert(0,sys.argv.pop(1)); runpy.run_module('stickloom.cli',run_name='__main__')";
  const program = localSource ? ["-c", code, path.resolve(__dirname, "../src")] : ["-m", "stickloom.cli"];
  studio = spawn(path.join(runtime, "python/python.exe"), ["-I", "-B", "-u", ...program, ...app],
    {env, cwd:root, windowsHide:true, stdio:["ignore", "pipe", "inherit"]});
  const [line] = await Promise.race([once(studio.stdout,"data"), once(studio,"exit").then(([code]) => {throw Error("Studio exited " + code);})]);
  origin = String(line).trim().split(/\r?\n/)[0];
  assert.match(origin, /^http:\/\/127\.0\.0\.1:\d+$/);
  await page.goto(origin,{waitUntil:"domcontentloaded"});
  await page.waitForFunction(() => document.querySelectorAll("#home-gallery .card").length > 0);
}

async function get(route) {
  const response = await fetch(origin + route);
  assert.equal(response.status, 200);
  return response.json();
}

async function stop() {
  if (!studio || studio.exitCode !== null) return;
  const exited = once(studio,"exit");
  studio.kill();
  await exited;
}

async function paste(source) {
  const text = JSON.stringify(source);
  await page.click("#paste-project");
  await page.waitForSelector("#pasted-json", {visible:true});
  await page.$eval("#pasted-json", (field,value) => {field.value=value;}, text);
  await page.click("#paste-form button[type=submit]");
  await page.waitForFunction(value => document.querySelector("#source").value === value, {}, text);
  await page.waitForSelector("#render:enabled");
}

async function exportURL() {
  return page.$eval("#download-video", node => node.hidden ? null : node.getAttribute("href"));
}

async function rendered(orientation, observeTimer = false, control = "#render") {
  await page.select("#orientation", orientation);
  await page.select("#resolution", "1080p");
  await page.waitForSelector("#render:enabled");
  const response = page.waitForResponse(result => result.url() === origin + "/api/render" && result.request().method() === "POST");
  await page.click(control);
  const job = await (await response).json();
  const url = "/api/jobs/" + job.id + "/video";
  if (observeTimer) {
    await page.waitForFunction(() => !document.querySelector("#job-elapsed").hidden &&
      /Elapsed 0:0[1-9]/.test(document.querySelector("#job-elapsed").textContent), {timeout:30000});
    await page.screenshot({path:path.join(root,"elapsed-progress.png")});
  }
  await page.waitForFunction(expected => {
    const link = document.querySelector("#download-video");
    return !link.hidden && link.getAttribute("href") === expected;
  },{timeout:120000},url);
  return job.id;
}

async function expectVariant(id, portrait) {
  await page.waitForFunction(job => {
    const link=document.querySelector("#download-video");
    return !link.hidden && link.getAttribute("href") === "/api/jobs/" + job + "/video";
  },{},id);
  await page.click("#film-view");
  await page.waitForFunction(expected => {
    const film=document.querySelector("#film");
    return !film.hidden && film.videoWidth && (film.videoHeight>film.videoWidth) === expected;
  },{},portrait);
  const dimensions=await page.$eval("#film",film=>[film.videoWidth,film.videoHeight]);
  assert.deepEqual(dimensions,portrait?[1080,1920]:[1920,1080]);
}

async function playSaved(id) {
  assert.equal(await page.$eval("#render", node => node.textContent), "Play saved video");
  await page.click("#scene-view");
  await page.click("#render");
  await page.waitForFunction(() => {
    const film = document.querySelector("#film");
    return !film.hidden && !film.paused && film.currentTime > .25;
  });
  await page.$eval("#film", node => node.pause());
  assert.equal(await exportURL(), "/api/jobs/" + id + "/video");
}

(async () => {
  for (const name of ["tmp", "profile/local", "profile/roaming"]) await fs.mkdir(path.join(root,name),{recursive:true});
  const regularChrome = process.env.STICKLOOM_REGULAR_CHROME === "1";
  const browserEnv = regularChrome ? {...process.env, TMP:env.TMP, TEMP:env.TEMP} : env;
  browser = await puppeteer.launch({headless:regularChrome ? true : "shell",
    executablePath:process.env.STICKLOOM_BROWSER,
    userDataDir:path.join(root,"chromium"),env:browserEnv,defaultViewport:{width:1380,height:920},
    args:["--disable-background-networking","--disable-sync","--no-first-run"]});
  page = await browser.newPage();
  page.on("pageerror", error => receipt.browserErrors.push(error.message));
  await start();
  const source=project();
  await paste(source);
  const landscape=await rendered("horizontal",!baseline);
  const portrait=await rendered("vertical");
  await page.select("#orientation","horizontal");
  if (baseline) {
    assert.equal(await exportURL(),"/api/jobs/"+portrait+"/video");
    receipt.reproduced = "Returning to Landscape still displays the Portrait render link";
  } else {
    await expectVariant(landscape,false);
    const started=await get("/api/jobs/"+landscape);
    assert(started.elapsed_seconds>=1);
    assert.match(await page.$eval("#job-elapsed",node=>node.textContent),/^Render time /);
    await page.screenshot({path:path.join(root,"saved-landscape.png")});
    await page.select("#orientation","vertical");
    await expectVariant(portrait,true);
    await page.select("#resolution","720p");
    assert.equal(await exportURL(),null);
    assert.match(await page.$eval("#status",node=>node.textContent),/No saved video/);
    await page.select("#resolution","1080p");
    await expectVariant(portrait,true);
    assert.equal((await get("/api/jobs/"+landscape)).elapsed_seconds,started.elapsed_seconds);
    assert.equal((await get("/api/history")).renders.length,2);
    const landscapeFile = started.output;
    const portraitFile = (await get("/api/jobs/" + portrait)).output;
    assert.match(landscapeFile, /exports[\\/].*-landscape-1080p-.*\.mp4$/i);
    assert.match(portraitFile, /exports[\\/].*-portrait-1080p-.*\.mp4$/i);
    const priorBytes = await fs.readFile(portraitFile);
    await playSaved(portrait);
    assert.equal((await get("/api/history")).renders.length,2);

    // Rewrite only scratch job metadata to mirror an RC5 render and make sure it reopens cleanly.
    await stop();
    const legacyFile=path.join(projectFolder,"jobs",landscape,"state.json");
    const legacy=JSON.parse(await fs.readFile(legacyFile,"utf8"));
    delete legacy.source_key;
    delete legacy.elapsed_seconds;
    await fs.writeFile(legacyFile,JSON.stringify(legacy));
    await fs.rename(landscapeFile, landscapeFile + ".qa-moved");
    await start();
    await page.click("#nav-projects");
    await page.waitForSelector(`#user-projects button[aria-label="Open ${title}"]`);
    await page.click(`#user-projects button[aria-label="Open ${title}"]`);
    await page.waitForSelector("#project:not([hidden])");
    await page.waitForSelector("#render:enabled");
    assert.equal(await page.$eval("#film-view", node => node.getAttribute("aria-pressed")), "true");
    await expectVariant(portrait,true);
    await playSaved(portrait);
    await page.select("#orientation","horizontal");
    await expectVariant(landscape,false);
    await playSaved(landscape);
    assert.equal(await page.$eval("#job-elapsed",node=>node.hidden),true);
    assert.match((await get("/api/jobs/"+landscape)).output, /jobs[\\/]/i);
    await page.select("#orientation","vertical");
    const repeated = await rendered("vertical", false, "#render-again");
    assert.notEqual(repeated, portrait);
    const repeatedFile = (await get("/api/jobs/" + repeated)).output;
    assert.notEqual(repeatedFile, portraitFile);
    assert.deepEqual(await fs.readFile(portraitFile), priorBytes);
    assert((await fs.stat(repeatedFile)).size > 0);
    await playSaved(repeated);
    const revision=project();
    revision.scenes[0].line="This changed project needs its own render.";
    await paste(revision);
    assert.equal(await exportURL(),null);
    assert.equal((await get("/api/history")).renders.length,3);
    receipt.verified = ["elapsed counter runs and then freezes", "landscape and portrait reuse their own MP4",
      "settings without a saved render keep Export hidden", "both outputs reappear after restart",
      "older jobs without timing metadata remain playable after moving an export", "new project version cannot use a stale render",
      "Play saved video advances the actual film without adding a render", "Render again keeps both MP4 versions"];
  }
  assert.deepEqual(receipt.browserErrors,[]);
  receipt.jobIds={landscape,portrait};
  console.log(JSON.stringify(receipt,null,2));
})().catch(error => {console.error(error); process.exitCode=1;}).finally(async () => {
  await fs.writeFile(path.join(root,"receipt.json"),JSON.stringify(receipt,null,2));
  if (browser) await browser.close();
  await stop();
});
