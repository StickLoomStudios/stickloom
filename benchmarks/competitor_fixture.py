"""Build one equivalent two-scene vector workload in the isolated competitor installs."""
import json
from pathlib import Path
import shutil
import sys

WIDTH, HEIGHT, FPS = 1280, 720, 30
BG = "#142637"
RAIL = "#5b798a"
CARRIER = "#e6bd67"
MARKS = "#426575"
STOPS = (210, 640, 1070)
TICKS = tuple(range(170, 1111, 40))


def svg(carrier=""):
    marks = "".join(f'<rect x="{x}" y="391" width="4" height="27" fill="{MARKS}"/>' for x in TICKS)
    return (f'<svg viewBox="0 0 {WIDTH} {HEIGHT}" width="{WIDTH}" height="{HEIGHT}" xmlns="http://www.w3.org/2000/svg">'
            f'<rect width="{WIDTH}" height="{HEIGHT}" fill="{BG}"/>'
            f'<rect x="138" y="352" width="1004" height="16" fill="{RAIL}"/>{marks}{carrier}</svg>')


def carrier(x=0, id="carrier"):
    return f'<rect id="{id}" x="{x-28}" y="305" width="56" height="66" fill="{CARRIER}"/>'


def stickloom(root):
    story = {"format":"stickloom_mixed_v1","composition":"full_canvas","title":"Rail marker",
             "summary":"Two equal scenes measure the uniform motion of a carriage.","scenes":[]}
    for i in range(2):
        story["scenes"].append({"renderer":"fframes","title":f"Rail segment {i+1}",
            "line":"The carriage moves over fixed markers along the rail.",
            "explanation":"The rail and baseline marks remain fixed as the carriage moves.",
            "duration_frames":225,"artwork":{"horizontal":{"svg":svg(carrier()),"animations":[
                {"target":"carrier","property":"translate_x","easing":"linear",
                 "keyframes":[{"at":0,"value":STOPS[i]},{"at":1,"value":STOPS[i+1]}]}]}}})
    (root/"rail-project.json").write_text(json.dumps(story,indent=2)+"\n")


def hyperframes(root):
    package = root/"hyperframes/node_modules/hyperframes"
    vendor = next((package/"dist/vendor/npm").glob("gsap@*/dist/gsap.min.js"))
    location = root/"hyperframes/rail"
    location.mkdir(exist_ok=True)
    shutil.copy2(vendor, location/"gsap.min.js")
    html=(
        '<!doctype html><meta charset="utf-8"><style>html,body{margin:0;background:#142637}</style>'
        '<script src="./gsap.min.js"></script><div data-composition-id="root" data-start="0" '
        'data-duration="15" data-fps="30" data-width="1280" data-height="720">'
        +svg(carrier(x=STOPS[0]))+'</div>'
        '<script>window.__timelines={root:gsap.timeline({paused:true})};'
         'window.__timelines.root.to("#carrier",{attr:{x:612},ease:"none",duration:7.466666667},0);'
        'window.__timelines.root.to("#carrier",{attr:{x:1042},ease:"none",duration:7.466666667},7.5);'
        'window.__timelines.root.to({},{duration:15},0);</script>')
    (location/"index.html").write_text(html,encoding="utf-8")


def explainroo(root):
    directory = root/"explainroo/rail"
    directory.mkdir(exist_ok=True)
    doc = {"title":"Rail marker","size":"1280x720","fps":30,"camera":"still","sfx":False,"music":False,
           "captions":False,"watermark":False,"motionBlur":False,"transition":"cut","targetSeconds":15,
           "end":0,"hold":0,"lead":0}
    (directory/"video.json").write_text(json.dumps(doc, indent=2)+"\n")
    (directory/"script.md").write_text("# Rail marker\n\n## first\n\n## second\n",encoding="utf-8")
    scene = f'''
const stops = {list(STOPS)}, ticks = {list(TICKS)};
function draw(s, index) {{
  s.draw({{at:0,dur:224/30,enter:"none",x:0,y:0}}, (ctx, life) => {{
    ctx.fillStyle = "{BG}"; ctx.fillRect(0, 0, 1280, 720);
    ctx.fillStyle = "{RAIL}"; ctx.fillRect(138, 352, 1004, 16);
    ctx.fillStyle = "{MARKS}"; for (const x of ticks) ctx.fillRect(x, 391, 4, 27);
    const at = life.p;
    const x = stops[index] + at * (stops[index + 1] - stops[index]);
    ctx.fillStyle = "{CARRIER}"; ctx.fillRect(x - 28, 305, 56, 66);
  }});
}}
export default {{first: s => draw(s, 0), second: s => draw(s, 1)}};
'''
    (directory/"scenes.js").write_text(scene,encoding="utf-8")
    runner = '''
import path from "node:path";
import {loadProject} from "./node_modules/explainroo/src/project.js";
import {buildTimeline} from "./node_modules/explainroo/src/timeline.js";
import {encodeVideo} from "./node_modules/explainroo/src/render.js";
const root=path.resolve("rail");
const project=loadProject(root);
const timeline=buildTimeline(project,{});
if(timeline.frames!==450 || timeline.width!==1280 || timeline.height!==720) throw Error(JSON.stringify(timeline));
const result=await encodeVideo(project,timeline,{format:"mp4",out:path.resolve(process.argv[2]),workers:2,log:console.log});
console.log(JSON.stringify(result));
'''
    (directory.parent/"run-rail.mjs").write_text(runner,encoding="utf-8")


def motion_canvas(root):
    project = root/"motion-canvas"
    content=project/"src"
    content.mkdir(exist_ok=True)
    (project/"vite.config.mjs").write_text("""
import {createRequire} from "node:module";
const require = createRequire(import.meta.url);
const motionCanvas = require("@motion-canvas/vite-plugin").default;
const ffmpeg = require("@motion-canvas/ffmpeg").default;
export default {plugins:[motionCanvas({project:"./src/project.ts"}),ffmpeg()],
                server:{host:"127.0.0.1",port:8791,strictPort:true}};
""",encoding="utf-8")
    (project/"bench.html").write_text('<!doctype html><script type="module" src="/src/benchmark.ts"></script>',encoding="utf-8")
    (content/"project.ts").write_text("""
import {makeProject} from "@motion-canvas/core";
import rail from "./scene?scene";
export default makeProject({scenes:[rail]});
""",encoding="utf-8")
    scene=f"""
import {{makeScene2D, Rect}} from "@motion-canvas/2d";
import {{createRef, linear, waitFor}} from "@motion-canvas/core";
export default makeScene2D(function* (view) {{
  const carriage = createRef<Rect>();
  view.add(<Rect size={{[1280,720]}} fill="{BG}"/>);
  view.add(<Rect x={{0}} y={{0}} width={{1004}} height={{16}} fill="{RAIL}"/>);
  for(const x of {list(TICKS)}) view.add(<Rect x={{x-638}} y={{44.5}} width={{4}} height={{27}} fill="{MARKS}"/>);
  view.add(<Rect ref={{carriage}} x={{-430}} y={{-22}} width={{56}} height={{66}} fill="{CARRIER}"/>);
  yield* carriage().x(0, 224/30, linear);
  yield* waitFor(1/30);
  yield* carriage().x(430, 224/30, linear);
  yield* waitFor(1/30);
}});
"""
    (content/"scene.tsx").write_text(scene,encoding="utf-8")
    (content/"benchmark.ts").write_text("""
import {Renderer, Vector2} from "@motion-canvas/core";
import project from "./project?project";
const renderer = new Renderer(project);
window.renderRail = async () => {
  const done = new Promise(resolve => renderer.onFinished.subscribe(result => resolve(result)));
  const settings = project.meta.getFullRenderingSettings();
  await renderer.render({ ...settings, name: "rail", range: [0,449/30], size: new Vector2(1280,720), fps:30,
    resolutionScale:1, exporter:{name:"@motion-canvas/ffmpeg", options:{includeAudio:false}} });
  return await done;
};
""",encoding="utf-8")


if __name__ == "__main__":
    root=Path(sys.argv[1]).resolve()
    stickloom(root)
    hyperframes(root)
    explainroo(root)
    motion_canvas(root)
