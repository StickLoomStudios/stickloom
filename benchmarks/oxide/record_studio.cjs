// Record the original Studio listener, gallery and first actual selected scene.
const {spawn}=require("node:child_process");
const {once}=require("node:events");
const fs=require("node:fs/promises");
const path=require("node:path");
const {performance}=require("node:perf_hooks");
const assert=require("node:assert/strict");
const puppeteer=require(process.env.STICKLOOM_PUPPETEER || "puppeteer");
const {screenClock}=require("./screen_clock.cjs");
const [runtime, output]=process.argv.slice(2);
const version=process.env.STICKLOOM_CAPTURE_VERSION || "0.1.0rc3";
const native=process.env.STICKLOOM_STUDIO_NATIVE;

async function listener(child){
  let data="";
  return new Promise((resolve,reject)=>{
    const timer=setTimeout(()=>reject(new Error("Studio listener timed out.")),18000);
    child.stdout.on("data",bytes=>{
      data+=bytes;
      const address=data.match(/^http:\/\/127\.0\.0\.1:\d+$/m);
      if(address){clearTimeout(timer);resolve(address[0]);}
    });
    child.once("exit",status=>{clearTimeout(timer);reject(new Error("Studio exited: "+status));});
  });
}

async function main(){
  await fs.mkdir(output);
  assert.match(version,/^\d+\.\d+\.\d+(?:rc\d+)?(?:\.dev\d+)?$/);
  const py=process.env.STICKLOOM_CAPTURE_PYTHON || path.join(runtime,"runtime","python","python.exe");
  const ffmpeg=path.join(runtime,"runtime","media","bin","ffmpeg.exe");
  const ffprobe=path.join(runtime,"runtime","media","bin","ffprobe.exe");
  const browser=await puppeteer.launch({headless:true,executablePath:process.env.STICKLOOM_BROWSER,
    args:["--disable-background-networking"],defaultViewport:{width:1920,height:1080}});
  let child,recorder,readScreenClock;
  try{
    const page=await browser.newPage();
    const label=native ? "Laravel Rust with local renderer" : "Qualified Python runtime";
    await page.setContent('<body style="margin:6vw;color:#f0ecdd;background:#111a2a;font:48px Segoe UI,sans-serif"><h1>StickLoom Studio startup</h1><p>'+label+' · '+version+'</p></body>');
    readScreenClock=screenClock(page);
    recorder=await page.screencast({path:path.join(output,"original.webm"),ffmpegPath:ffmpeg,fps:30,speed:1});
    const startedUtc=new Date().toISOString();
    const start=performance.now();
    child=spawn(py,["-I","-B","-m","stickloom.cli","studio","--workspace",path.join(output,"studio"),"--port","0"],
      {stdio:["ignore","pipe","inherit"],windowsHide:true,env:{...process.env,
        STICKLOOM_FFMPEG:ffmpeg,STICKLOOM_FFPROBE:ffprobe}});
    const base=await listener(child);
    const listenerMs=performance.now()-start;
    const external=[];
    await page.setRequestInterception(true);
    page.on("request",req=>{
      if(req.url().startsWith(base+"/")||req.url().startsWith("blob:")||req.url().startsWith("data:")) return req.continue();
      external.push(req.url());return req.abort();
    });
    await page.goto(base,{waitUntil:"domcontentloaded"});
    await page.waitForFunction(()=>document.querySelectorAll("#gallery button").length===9 &&
      document.querySelector(".hero-shot").naturalWidth>0);
    const galleryMs=performance.now()-start;
    await page.click("#featured");
    await page.waitForFunction(()=>document.querySelector("#title").textContent==="Lantern current" &&
      document.querySelector("#art").naturalWidth>0 && !document.querySelector("#art").hidden);
    const firstPreviewMs=performance.now()-start;
    assert.deepEqual(external,[]);
    await page.screenshot({path:path.join(output,"actual-studio.png")});
    await page.evaluate(({version,listenerMs,galleryMs,firstPreviewMs})=>{
      const box=document.createElement("aside");
      Object.assign(box.style,{position:"fixed",right:"22px",bottom:"24px",background:"#172235",
        color:"#d9eca6",border:"1px solid #405166",borderRadius:"10px",padding:"16px 22px",zIndex:100,
        font:"20px Segoe UI, sans-serif",whiteSpace:"pre-line",lineHeight:"1.5"});
      box.textContent=[version+" recorded startup","Listening "+(listenerMs/1000).toFixed(3)+" s",
        "Gallery ready "+(galleryMs/1000).toFixed(3)+" s",
        "Selected project ready "+(firstPreviewMs/1000).toFixed(3)+" s"].join("\n");
      document.body.append(box);
    },{version,listenerMs,galleryMs,firstPreviewMs});
    await new Promise(r=>setTimeout(r,4000));
    await fs.writeFile(path.join(output,"studio-startup.json"),JSON.stringify({
      version,backend:label,started_utc:startedUtc,listener_ms:listenerMs,gallery_ms:galleryMs,usable_project_ms:firstPreviewMs,
      checked_example:"Lantern current",external_requests:external
    },null,2)+"\n");
  }finally{
    if(recorder)await recorder.stop();
    if(readScreenClock)await fs.writeFile(path.join(output,"frame-clock.json"),
      JSON.stringify(readScreenClock(),null,2)+"\n");
    if(child && child.exitCode===null){child.kill();await once(child,"exit");}
    await browser.close();
  }
}
main().catch(err=>{console.error(err);process.exitCode=1;});
