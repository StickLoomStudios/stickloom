"""Edit the verified trial footage and production captures into two short documentaries."""
import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import textwrap
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from stickloom.media import executable, run
from showcase.magic.verify_media import verify

SIZE = (1280,720)
BASE = "#182236"
PAPER = "#faf0e1"
MUTED = "#b6c4cf"
GOLD = "#eab280"
MINT = "#d5e6ab"


@dataclass
class Segment:
    title: str
    note: str
    seconds: float
    image: Path | None = None
    movie: Path | None = None
    start: float = 0
    code: str = ""


def font(size, bold=False):
    try:
        return ImageFont.truetype("segoeuib.ttf" if bold else "segoeui.ttf",size)
    except OSError:
        return ImageFont.load_default(size=size)


def fit(picture, width, height):
    with Image.open(picture) as source:
        source = source.convert("RGB")
        source.thumbnail((width,height),Image.Resampling.LANCZOS)
        return source


def frame(card, output, label):
    page = Image.new("RGB",SIZE,BASE)
    draw = ImageDraw.Draw(page)
    draw.text((47,46),label,font=font(19,True),fill=MINT)
    draw.line((48,83,1232,83),fill="#48536a",width=1)
    two_column = card.image or card.movie
    if not two_column:
        draw.rounded_rectangle((540,106,1232,657),16,fill="#111a2b",outline="#4a5268")
    left = 48
    note_width = 28 if two_column else 26
    y = 131
    for row in textwrap.wrap(card.title,width=16 if two_column else 17):
        draw.text((left,y),row,font=font(61,True),fill=PAPER,stroke_width=0)
        y += 68
    y += 27
    for row in textwrap.wrap(card.note,width=note_width):
        draw.text((left,y),row,font=font(29),fill=MUTED)
        y += 38
    underline_y = min(660,y+23)
    draw.line((left,underline_y,left+75,underline_y),fill=GOLD,width=4)
    if card.image:
        area = fit(card.image,730,500)
        x,y = 486+(746-area.width)//2,110+(540-area.height)//2
        draw.rounded_rectangle((x-7,y-7,x+area.width+7,y+area.height+7),10,fill="#293950",outline="#495873")
        page.paste(area,(x,y))
    if card.code:
        lines = []
        for line in card.code.splitlines():
            lines.extend(textwrap.wrap(line,width=52,replace_whitespace=False,break_long_words=False,
                                       subsequent_indent="    ") or [""])
        for i,line in enumerate(lines[:13]):
            draw.text((568,137+i*34),line,font=font(22),fill=PAPER if i==0 else "#bed0d2")
    page.save(output)


def compose(ffmpeg, card, background, output):
    command = [ffmpeg,"-nostdin","-v","error","-loop","1","-framerate","30","-i",background]
    if card.movie:
        command += ["-ss",str(card.start),"-i",card.movie,"-filter_complex_threads","2","-filter_complex",
                    "[1:v]fps=30,scale=736:510:force_original_aspect_ratio=decrease:"
                    "force_divisible_by=2[clip];[0:v][clip]overlay=x=486+(746-overlay_w)/2:y=100+(520-overlay_h)/2"
                    ":eof_action=repeat[v]","-map","[v]"]
    else:
        command += ["-map","0:v:0"]
    run(command+["-an","-frames:v",str(round(card.seconds*30)),"-c:v","libx264","-threads","2",
                 "-preset","fast","-crf","18","-pix_fmt","yuv420p","-video_track_timescale","15360",output],150)


def overall(cards, output, label, soundtrack):
    ffmpeg = executable("ffmpeg")
    work = output.parent/output.stem
    work.mkdir(parents=True)
    frames = 0
    listing = []
    for i, card in enumerate(cards):
        still = work/f"card-{i:02}.png"
        frame(card,still,label)
        clip = work/f"segment-{i:02}.mp4"
        compose(ffmpeg,card,still,clip)
        count = round(card.seconds*30)
        frames += count
        listing.append(f"file '{clip.name}'\nduration {count/30:.9f}\n")
    cuts = work/"cards.txt"
    cuts.write_text("".join(listing),encoding="ascii")
    track = f"volume=0.72,afade=t=out:st={frames/30-1:.6f}:d=1"
    run([ffmpeg,"-nostdin","-v","error","-f","concat","-safe","1","-i",cuts,"-i",soundtrack,
         "-map","0:v:0","-map","1:a:0","-c:v","copy","-c:a","aac","-b:a","192k","-af",track,
         "-t",f"{frames/30:.8f}","-movflags","+faststart",output],180)
    receipt = verify(output,frames,SIZE)
    receipt["segments"] = [{"title":row.title,"seconds":row.seconds} for row in cards]
    (work/"verification.json").write_text(json.dumps(receipt,indent=2)+"\n",encoding="utf-8")


def waveform(path, target):
    with wave.open(str(path),"rb") as stream:
        data = np.frombuffer(stream.readframes(stream.getnframes()),"<i2").reshape(-1,2)
    image = Image.new("RGB",(850,460),"#202e46")
    draw = ImageDraw.Draw(image)
    for channel, y in enumerate((154,313)):
        draw.line((35,y,815,y),fill="#566985",width=1)
        for i, chunk in enumerate(np.array_split(data[:,channel],780)):
            peak = np.abs(chunk.astype(np.int32)).max()/32768
            draw.line((35+i,y-peak*112,35+i,y+peak*112),fill=MINT if channel==0 else GOLD)
        draw.text((38,y-115),("Left" if channel == 0 else "Right"),font=font(18,True),fill=PAPER)
    for value in range(0,49,8):
        x = 35+value*780/48
        draw.text((x,383),str(value)+" s",font=font(15),fill=MUTED,anchor="ma")
    image.save(target)


def create(root, output, making, final_picture):
    ffmpeg = executable("ffmpeg")
    production = root/"creative"
    staged = output/"source-evidence"
    staged.mkdir(parents=True)
    steam = production/"AUDIO_STEMS"/"final"
    studio = production/"MAKING_OF"/"studio-capture"
    if making:
        styles = production/"STYLEFRAMES"
        flat = styles/"final"/"landscape"
        tests = production/"MOTION_TESTS"/"review-v3"
        wave_image = staged/"actual-waveform.png"
        waveform(steam/"mix.wav",wave_image)
        project = production/"EDITABLE_PROJECTS"/"production-v3"/"before.json"
        shot = json.loads(project.read_bytes())["scenes"][0]
        sample = shot["artwork"]["horizontal"]["animations"][1]
        sample_text = json.dumps(sample,indent=2).splitlines()
        cards = [
            Segment("Save Me a Seat","The keeper needs one small part to make room for a bird.",5,flat/"01-first-contact.png"),
            Segment("Plan the return","The bird repeats an action first performed by the toy. The storyboard sets up both beats.",5.4,styles/"final-landscape.jpg"),
            Segment("Cut-paper motion","Scene JSON carries the original SVG and local keyframes. The warm and cold rooms use separate layouts.",5.4,
                    flat/"06-grasp.png"),
            Segment("The scene data","These are the actual first shot's keyframe properties. Each artwork track targets a local SVG ID.",5.5,
                    code=f'First shot · {shot["duration_frames"]} frames\n\n'+"\n".join(sample_text[:9])),
            Segment("Build the latch","Blender renders the brass gear, painted steel track and the spring that drives them.",5,
                    movie=tests/"03-dimensional-latch.mp4"),
            Segment("Look at the draft","48 seconds at 360p exposed floating feet and a missing perch. The fixes became part of the source.",6,
                    movie=production/"ANIMATIC"/"v1"/"animatic.mp4",start=37.5),
            Segment("Write the sound","The tap, rain and spring were synthesized as separate cues. This is the final PCM waveform.",5.4,wave_image),
            Segment("The last look","StickLoom rendered the final pictures. FFmpeg joined the music, effects and ambience.",6.8,
                    movie=final_picture,start=36.8),
        ]
        overall(cards,output/"making-of.mp4","MAKING OF",steam/"mix.wav")
    else:
        a = root/"trials"/"A"/"work"
        d = root/"trials"/"D"/"work"
        recording = staged/"studio-playback-recording.mp4"
        run([ffmpeg,"-nostdin","-v","error","-framerate","8","-start_number","0","-i",studio/"play-%03d.png",
             "-vf","fps=30","-threads","2","-c:v","libx264","-pix_fmt","yuv420p",recording],90)
        report = json.loads((d/"native-after-horizontal"/"receipt.json").read_bytes())
        cards = [
            Segment("Start with an idea","A fresh coding agent received this brief and the staged public release.",5,
                    code="The user requested\n\nUse this StickLoom release to make an original short educational animation showing why a shadow gets longer as a lamp gets lower.\n\nDeliver the editable project and MP4."),
            Segment("Author and validate","The agent authored two timed SVG scenes and validated the editable JSON.",5.3,
                    a/"preview-v1-review.png"),
            Segment("Preview and render","The real local Studio imports, validates and previews editable scene data.",6,
                    movie=recording),
            Segment("Inspect the export","The finished shadow lesson was checked against measured movement in actual frames.",5.3,
                    movie=a/"delivery"/"film.mp4",start=5),
            Segment("Revise one scene","A separate trial increased readability without editing the neighboring scenes.",5.4,d/"review-horizontal.png"),
            Segment("Reuse the pictures","The cache kept the prior lossless work. A separate cut-level encode preserved exact pixels.",6,
                    code=f"RC3 native render receipt\n\nreused_picture_scenes: {report['reused_picture_scenes']}\n"
                         f"reused_picture_frames: {report['reused_picture_frames']}\nrendered_frames: {report['rendered_frames']}\n\n"
                         "Final verified cut-level delivery\n266 unaffected frames match the original."),
            Segment("Deliver the film","Editable project, MP4, caption sidecar and verification evidence belong together.",5.8,
                    movie=d/"after-horizontal.mp4",start=3.9),
        ]
        overall(cards,output/"technical-demo.mp4","THE LOCAL WORKFLOW",steam/"mix.wav")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("operations",type=Path)
    cli.add_argument("output",type=Path)
    cli.add_argument("--making-of",type=Path,help="verified flagship master for making-of")
    args = cli.parse_args()
    create(args.operations,args.output,bool(args.making_of),args.making_of)


if __name__ == "__main__":
    main()
