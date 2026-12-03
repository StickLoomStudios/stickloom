const path = require("node:path");
const {pathToFileURL} = require("node:url");
const {launch} = require(process.env.STICKLOOM_PUPPETEER || "puppeteer");

const repo = path.resolve(__dirname,"..");
const review = path.resolve(process.argv[2]);
const svg = repo+"/docs/assets/social/github-social.svg";
const targets = [
  [svg,repo+"/docs/assets/social/github-social.png",1280,640],
  [review+"/three-concepts.svg",review+"/three-concepts.png",1440,954],
  [review+"/source-card.svg",review+"/source-card.jpg",1920,1080],
  [review+"/end-card.svg",review+"/end-card.jpg",1920,1080],
];

(async()=>{
  const browser=await launch({headless:true,executablePath:process.env.STICKLOOM_CHROME,
    userDataDir:path.join(review,"art-chrome"),args:["--disable-background-networking","--disable-sync"]});
  try {
    const page=await browser.newPage();
    for(const [source,destination,width,height] of targets) {
      await page.setViewport({width,height});
      await page.goto(pathToFileURL(source).href,{waitUntil:"load",timeout:15000});
      await page.evaluate(()=>document.fonts.ready);
      await page.screenshot({path:destination,...(destination.endsWith(".jpg")?{quality:92}:{})});
    }
  } finally {await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
