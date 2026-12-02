"""Render explicit social cuts and preproduction picture tests."""
import argparse
from pathlib import Path

from stickloom.media import executable, run

CUTS = {
    "seat-30s": ((0,90),(129,255),(291,417),(486,615),(645,714),(747,873),(975,1059),(1182,1272),(1335,1395)),
    "seat-15s": ((0,66),(471,588),(651,711),(810,888),(1200,1275),(1350,1404)),
    "seat-hook-8s": ((0,90),(489,567),(669,723),(804,822)),
}
MOTION = {
    "01-window-strike": ((0,102),),
    "02-spring-choice": ((483,609),),
    "03-dimensional-latch": ((630,720),),
    "04-shutter-opening": ((720,864),),
    "05-echo-on-the-perch": ((1125,1305),),
}


def render_cut(ffmpeg, source, target, timing):
    selected = "+".join(f"between(n,{start},{end-1})" for start,end in timing)
    filters = [f"[0:v]select='{selected}',setpts=N/(30*TB)[video]"]
    for i,(start,end) in enumerate(timing):
        duration = (end-start)/30
        filters.append(f"[0:a]atrim=start_sample={start*1600}:end_sample={end*1600},"
                       f"asetpts=PTS-STARTPTS,afade=d=0.024,afade=t=out:st={duration-.035:.6f}:d=0.035[a{i}]")
    labels = "".join(f"[a{i}]" for i in range(len(timing)))
    filters.append(f"{labels}concat=n={len(timing)}:v=0:a=1[audio]")
    run([ffmpeg,"-nostdin","-v","error","-reinit_filter","0","-i",source,"-filter_complex_threads","2",
         "-filter_complex",";".join(filters),"-map","[video]","-map","[audio]","-r","30","-c:v","libx264",
         "-threads","2","-preset","fast","-crf","17","-pix_fmt","yuv420p","-video_track_timescale","15360",
         "-c:a","aac","-b:a","192k","-movflags","+faststart",target],240)


def ordered_edits(source, output, plan):
    ffmpeg = executable("ffmpeg")
    output.mkdir(parents=True)
    for name,timing in plan.items():
        render_cut(ffmpeg,source,output/f"{name}.mp4",timing)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--motion-tests",action="store_true")
    args = parser.parse_args()
    ordered_edits(args.source,args.output,MOTION if args.motion_tests else CUTS)


if __name__ == "__main__":
    main()
