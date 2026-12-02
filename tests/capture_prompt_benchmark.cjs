
const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const path = require("node:path");
const puppeteer = require(process.env.STICKLOOM_PUPPETEER || "puppeteer");

const briefs = [
  ["cinematic-kite","Cinematic illustrated story","Portrait","12 seconds","2d","Silent with captions",
    "A torn paper kite catches a second gust and clears an apartment roof just as the first lights come on. Use clearly readable paper silhouettes, a restrained dusk palette, and a deliberate conclusion."],
  ["explain-shadows","Educational explainer","Landscape","12 seconds","2d","Silent with captions",
    "Explain why a shadow gets longer as a desk lamp moves down. Show a consistent side-view setup and make the cause-and-effect obvious for a ten-year-old."],
  ["zipper-mechanism","Everyday technology","Landscape","10 seconds","2d","Silent with captions",
    "Show how a zipper slider interlocks teeth while rising. Reveal the two rows before the slider moves and make the closing action readable without relying on long labels."],
  ["eccentric-pump","Mechanical engineering","Landscape","8 seconds","3d","Silent with captions",
    "Explain one cycle of an eccentric-driven piston pump: distinguish the rotating shaft, connecting rod and piston, then show the change between intake and discharge with a simple cutaway or an honest simplified alternative."],
  ["abstract-drift","Motion graphics","Landscape","8 seconds","2d","Silent with captions",
    "Animate a few rectangular bars drifting out of a shared rhythm, then arriving back in phase. No text on the artwork. Find a warm, expressive composition that makes synchronization easy to see."],
  ["portable-lantern","Industrial product demonstration","Landscape","12 seconds","2d","Silent with captions",
    "Show a compact camping lantern being opened, set on a flat rock and used for reading a map. Keep the product silhouette consistent and show why opening the diffuser helps."],
  ["mixing-diagram","Animated diagram","Landscape","12 seconds","2d","Silent with captions",
    "Make an animated diagram of a dye entering a water channel, then show how stirring spreads the dye. Use clean geometry, large labels only if needed, and a bounded teaching diagram."],
  ["portrait-bicycle","Social media video","Portrait","9 seconds","2d","Silent with captions",
    "Make a phone-first animation about topping up bicycle tire pressure. Open with an underinflated tire, show the valve and pump interaction clearly, and end with a simple comparison."],
  ["landscape-water-cycle","Scientific explanation","Landscape","18 seconds","2d","Silent with captions",
    "Describe the water cycle with one continuous landscape using a reservoir, upward evaporation, clouds and a rain return. Distinguish the processes through motion and guide the eye without overloading labels."],
  ["narrated-seed","Educational explainer","Landscape","14 seconds","2d","Narrated if supported",
    "Use a clear Puck narration line per scene to explain why a seed sends its root down first. Keep spoken English easy to read aloud, with time to breathe between scenes."],
  ["long-lesson","Longer educational film","Landscape","42 seconds","2d","Silent with captions",
    "Create a multi-scene lesson about how a river meander changes over time. Start with flow, show outer-bank erosion and inner-bank deposition, then show an oxbow as a possible result. Give each scene a clear teaching job."],
  ["unusual-lost-minute","AI decides","Both","12 seconds","2d","Silent with captions",
    "A train station loses one minute, and a determined pigeon helps the clocks find it. Choose an original visual metaphor and make the ending feel inevitable. Recompose artwork for both aspects rather than turning the landscape art sideways."]
];

const [url, output] = process.argv.slice(2);
if (!url || !output) throw Error("Provide a running Studio URL and a new benchmark output directory.");

(async () => {
  await fs.mkdir(output, {recursive:true});
  const browser = await puppeteer.launch({headless:true, executablePath:process.env.STICKLOOM_BROWSER,
    userDataDir:path.join(output,"test-browser"),defaultViewport:{width:1200,height:900}});
  try {
    await browser.defaultBrowserContext().overridePermissions(url, ["clipboard-read", "clipboard-sanitized-write"]);
    const page = await browser.newPage();
    await page.goto(url, {waitUntil:"domcontentloaded"});
    await page.click("#new");
    await page.waitForSelector("#creation:not([hidden])");
    await page.click(".creative-settings summary");
    const results = [];
    for (const [slug,genre,orientation,duration,engine,narration,idea] of briefs) {
      const fields = {idea,duration};
      for (const [field,value] of Object.entries(fields)) {
        await page.$eval("#"+field,(element,content) => {element.value=content;},value);
      }
      await page.select("#genre", genre === "AI decides" ? "auto" : genre);
      await page.select("#authoring-engine",engine);
      await page.select("#brief-orientation",orientation);
      await page.select("#brief-narration",narration);
      await page.click("#copy-creation");
      await page.waitForFunction(() => document.querySelector("#creation-status").textContent === "Prompt copied.");
      const prompt = await page.evaluate(() => navigator.clipboard.readText());
      assert(prompt.includes(idea), "The clipboard must contain the active draft verbatim.");
      const directory = path.join(output, slug);
      await fs.mkdir(directory);
      await fs.writeFile(path.join(directory,"prompt.txt"),prompt);
      results.push({slug,genre,orientation,duration,engine,narration,idea,promptBytes:Buffer.byteLength(prompt),capture:"browser clipboard"});
    }
    await fs.writeFile(path.join(output,"briefs.json"),JSON.stringify(results,null,2));
    console.log("Captured " + results.length + " complete prompts copied by the working Studio.");
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode=1; });
