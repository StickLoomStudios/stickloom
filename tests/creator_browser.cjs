
const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const path = require("node:path");
const puppeteer = require(process.env.STICKLOOM_PUPPETEER || "puppeteer");

const [url, evidence, fixture] = process.argv.slice(2);
if (!url || !evidence || !fixture) throw new Error("Provide Studio URL, evidence folder and the invalid fixture.");

(async () => {
  await fs.mkdir(evidence, {recursive:true});
  const browser = await puppeteer.launch({headless:true, executablePath:process.env.STICKLOOM_BROWSER,
    userDataDir:path.join(evidence, "test-profile"), defaultViewport:{width:1440, height:960}});
  const context = browser.defaultBrowserContext();
  const faults = [];
  const seen = [];
  const snapshot = async (page, name) => {
    await page.screenshot({path:path.join(evidence, name + ".png"), fullPage:true});
    seen.push(name);
  };
  const ready = async page => {
    page.on("pageerror", error => faults.push(error.message));
    page.on("console", message => { if (message.type() === "error") {
      const record = message.text();
      if (!record.includes("422")) faults.push(record + " " + (message.location().url || ""));
    }});
    await page.goto(url, {waitUntil:"domcontentloaded"});
    await page.waitForFunction(() => document.querySelectorAll("#gallery .example-open").length === 9);
  };
  const prompt = async (page, button, target, filename) => {
    await page.click(button);
    await page.waitForFunction(id => /copied|selected prompt/.test(document.getElementById(id).textContent), {}, target);
    const result = await page.evaluate(async () => {
      const fallback = [...document.querySelectorAll(".copy-fallback")].find(item => item.getClientRects().length);
      const text = fallback ? fallback.value : await navigator.clipboard.readText();
      return {text, delivery: fallback ? "manual clipboard fallback" : "browser clipboard"};
    });
    assert(result.text.length > 500);
    await fs.writeFile(path.join(evidence, filename), result.text);
    return result;
  };
  try {
    await context.overridePermissions(url, ["clipboard-read", "clipboard-sanitized-write"]);
    const page = await browser.newPage();
    await ready(page);
    await page.click("#nav-examples");
    await snapshot(page, "01-gallery-1440");
    await page.evaluate(() => { document.getElementById("search").value = "no-such-project"; document.getElementById("search").dispatchEvent(new Event("input")); });
    await page.waitForSelector("#no-results:not([hidden])");
    await snapshot(page, "02-gallery-empty");
    await page.click("#new");
    await page.waitForSelector("#creation:not([hidden])");
    await page.type("#idea", "A paper kite learns to ride the wind over a quiet town.");
    await snapshot(page, "03-create-default");
    const chatText = await prompt(page, "#copy-creation", "creation-status", "chat-creation.txt");
    assert.match(chatText.text, /A\. ROLE/);
    assert.match(chatText.text, /A paper kite learns to ride the wind/);
    assert.match(chatText.text, /G\. VALIDATED EXAMPLE/);
    assert.match(chatText.text, /"stickloom_mixed_v1"/);
    const agentText = await prompt(page, "#copy-coding-agent", "creation-status", "agent-creation.txt");
    assert.match(agentText.text, /stickloom validate PROJECT/);
    assert.match(agentText.text, /github.com\/StickLoomStudios\/stickloom/);
    await page.click(".creative-settings summary");
    await page.select("#brief-orientation", "Portrait");
    await page.select("#genre", "Cinematic illustrated story");
    await page.type("#style", "Cut-paper night skyline");
    await page.type("#duration", "18 seconds");
    const chatWithSettings = await prompt(page, "#copy-creation", "creation-status", "chat-with-settings.txt");
    const deepSeek = await prompt(page, "#copy-deepseek", "creation-status", "deepseek-creation.txt");
    const agentWithSettings = await prompt(page, "#copy-coding-agent", "creation-status", "agent-with-settings.txt");
    const standalone = /# STICKLOOM — STANDALONE ANIMATION AUTHORING MODE/;
    assert.match(deepSeek.text, standalone);
    assert.match(deepSeek.text, /Do not search the internet for StickLoom/);
    const normalize = text => text.replace(/\r\n/g, "\n");
    assert.equal(normalize(deepSeek.text).split("\n\nA. ROLE\n")[1],
      normalize(chatWithSettings.text).slice("A. ROLE\n".length));
    for (const item of [chatWithSettings, agentWithSettings, deepSeek]) {
      assert.match(item.text, /"orientation": "Portrait"/);
      assert.match(item.text, /"genre": "Cinematic illustrated story"/);
      assert.match(item.text, /"style": "Cut-paper night skyline"/);
      assert.match(item.text, /"duration": "18 seconds"/);
    }
    assert.doesNotMatch(chatWithSettings.text, standalone);
    assert.doesNotMatch(agentWithSettings.text, standalone);
    assert.equal(deepSeek.delivery, "browser clipboard");
    await snapshot(page, "04-create-settings");
    await page.click(".workflow-help summary");
    await snapshot(page, "05-create-help");
    const devTools = await page.createCDPSession();
    await devTools.send("Browser.setDownloadBehavior", {behavior:"allow", downloadPath:evidence});
    await page.click("#download-kit");
    await page.waitForFunction(() => document.getElementById("creation-status").textContent.includes("downloaded"));

    for (const [width,height] of [[1024,768],[390,844]]) {
      const narrow = await browser.newPage();
      await narrow.setViewport({width,height});
      await ready(narrow);
      assert.equal(await narrow.evaluate(() => document.documentElement.scrollWidth), width);
      await snapshot(narrow, "06-gallery-" + width);
      await narrow.click("#new");
      await narrow.waitForSelector("#creation:not([hidden])");
      assert.equal(await narrow.evaluate(() => document.documentElement.scrollWidth), width);
      await snapshot(narrow, "07-create-" + width);
      await narrow.close();
    }

    await page.click("#creation-blank");
    await page.waitForFunction(() => document.getElementById("title").textContent === "Untitled project" &&
      document.getElementById("art").naturalWidth > 0);
    await snapshot(page, "08-blank-project");
    const blank = await page.$eval("#source", el => el.value);
    assert(!blank.includes("float"));
    const fixtures = await page.$("#file");
    await fixtures.uploadFile(fixture);
    await page.waitForSelector("#repair:not([hidden])");
    assert.equal(await page.$eval("#source", el => el.value), blank);
    await snapshot(page, "09-invalid-import");
    await page.click("#repair");
    await page.waitForSelector("#ai-edit[open]");
    assert.equal(await page.$eval("#ai-diagnostics", el => el.children.length), 4);
    await snapshot(page, "10-repair");
    const repairText = await prompt(page, "#copy-edit", "edit-status", "repair.txt");
    assert.match(repairText.text, /Unsupported animation property/);
    assert.doesNotMatch(repairText.text, /synthetic-1/);
    await page.click("#include-source");
    const repairWithSource = await prompt(page, "#copy-edit", "edit-status", "repair-with-synthetic-source.txt");
    assert.match(repairWithSource.text, /synthetic-1/);
    await page.click("#ai-edit button[aria-label='Close AI workspace']");

    const contract = await (await fetch(url + "api/authoring-contract")).json();
    const example = structuredClone(contract.formats["2d"].example);
    for (const scene of example.scenes) delete scene.artwork.horizontal;
    const exampleFile = path.join(evidence, "valid-portrait.json");
    await fs.writeFile(exampleFile, JSON.stringify(example));
    await fixtures.uploadFile(exampleFile);
    await page.waitForFunction(() => document.getElementById("title").textContent === "Moving marker" &&
      document.getElementById("orientation").value === "vertical" && document.getElementById("art").naturalWidth > 0);
    await snapshot(page, "11-portrait-preview");
    await page.click("#revise");
    await page.type("#revision", "Make the marker journey more cinematic.");
    await snapshot(page, "12-revision");
    const revisionText = await prompt(page, "#copy-edit", "edit-status", "revision.txt");
    assert.match(revisionText.text, /Make the marker journey more cinematic/);
    assert.match(revisionText.text, /unaffected scenes/);
    await page.click("#ai-edit button[aria-label='Close AI workspace']");
    const previous = await page.$eval("#source", el => el.value);
    await page.click("#rename");
    const name = await page.$("#project-name");
    await name.focus();
    await page.keyboard.down("Control");
    await page.keyboard.press("a");
    await page.keyboard.up("Control");
    await name.type("A newly named project");
    assert.equal(await page.$eval("#project-name", el => el.value), "A newly named project");
    await page.click("#rename-form button.primary");
    await page.waitForFunction(() => document.getElementById("title").textContent === "A newly named project");
    await page.click("#restore-previous");
    await page.waitForFunction(() => document.getElementById("title").textContent === "Moving marker");
    assert.equal(await page.$eval("#source", el => el.value), previous);

    if (process.env.STICKLOOM_RENDER_CHECK === "1") {
      await page.select("#resolution","360p");
      const renderStarted = performance.now();
      await page.click("#render");
      await page.waitForSelector("#progress:not([hidden])");
      await snapshot(page, "13-render-progress");
      await page.waitForSelector("#download-video:not([hidden])", {timeout:120000});
      const seconds = (performance.now() - renderStarted) / 1000;
      await page.waitForFunction(() => document.getElementById("film").readyState >= 2);
      await page.$eval("#film", async video => { video.muted = true; await video.play(); });
      await page.waitForFunction(() => document.getElementById("film").currentTime > .25);
      await page.$eval("#film", video => video.pause());
      await snapshot(page, "14-finished-video");
      const media = await page.$eval("#download-video", link => link.href);
      const captions = await page.$eval("#download-captions", link => link.href);
      const mp4 = await fetch(media);
      assert.equal(mp4.headers.get("content-type"), "video/mp4");
      const expectedMp4 = Buffer.from(await mp4.arrayBuffer());
      const captionText = await (await fetch(captions)).text();
      assert(captionText.startsWith("WEBVTT"));
      const waitForDownload = async filename => {
        for (let retry = 0; retry < 60; retry++) {
          try { return await fs.readFile(path.join(evidence, filename)); }
          catch (error) {
            if (error.code !== "ENOENT") throw error;
            await new Promise(resolve => setTimeout(resolve, 100));
          }
        }
        throw new Error("Missing actual browser download: " + filename);
      };
      const mp4Name = await page.$eval("#download-video", link => link.download);
      const captionsName = await page.$eval("#download-captions", link => link.download);
      assert.match(mp4Name, /^moving-marker-[a-f0-9]{8}\.mp4$/);
      await page.click("#download-video");
      assert.deepEqual(await waitForDownload(mp4Name), expectedMp4);
      await page.click("#download-captions");
      assert.equal((await waitForDownload(captionsName)).toString(), captionText);
      await page.click("#download-project");
      assert.equal((await waitForDownload("moving-marker.json")).toString(), previous);
      await fs.writeFile(path.join(evidence,"render-observation.json"), JSON.stringify({seconds,media,captions},null,2));
    }
    assert.deepEqual(faults, []);
    const report = {screenshots:seen, clipboard:[chatText.delivery, agentText.delivery, repairText.delivery, revisionText.delivery],
      faults, fixtureErrors:4, release:contract.release, phase:"creation, import, repair, revision, portrait and version restore"};
    await fs.writeFile(path.join(evidence, "browser-results.json"), JSON.stringify(report, null, 2));
    console.log(report);
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
