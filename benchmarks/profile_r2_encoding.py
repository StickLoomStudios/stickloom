"""Compare the CPU and NVENC encode stages using the same decoded source."""
import json
from pathlib import Path
import re
from statistics import median
import subprocess
import sys
from time import perf_counter

from stickloom.media import executable

ENCODERS = {"x264":["-c:v","libx264","-threads","2","-preset","fast","-crf","18"],
            "nvenc":["-c:v","h264_nvenc","-preset","p5","-tune","hq","-rc","vbr","-cq","18","-b:v","0"]}


def main():
    source, output = map(Path, sys.argv[1:])
    output.mkdir()
    ffmpeg = executable("ffmpeg")
    count="180"
    common=[ffmpeg,"-nostdin","-v","error","-xerror","-threads","1","-i",source,"-map","0:v:0",
            "-frames:v",count,"-an","-pix_fmt","yuv420p"]
    outcomes=[]
    for i in range(3):
        modes=list(ENCODERS) if i%2==0 else list(reversed(ENCODERS))
        for mode in modes:
            path=output/f"{mode}-{i}.mp4"
            t=perf_counter()
            run=subprocess.run(common+ENCODERS[mode]+[path],capture_output=True,timeout=90)
            row={"encoder":mode,"trial":i,"seconds":perf_counter()-t,"exit":run.returncode}
            if not run.returncode:
                verify=subprocess.run([ffmpeg,"-nostdin","-v","info","-threads","1","-i",source,
                    "-threads","1","-i",path,"-lavfi","[0:v][1:v]ssim=shortest=1","-frames:v",count,
                    "-an","-f","null","-"],capture_output=True,check=True,timeout=90)
                report=verify.stderr.decode(errors="replace")
                item=re.search(r"All:([0-9][0-9.]+)",report)
                row["ssim"]=float(item[1]) if item else None
                row["bytes"]=path.stat().st_size
            else:
                row["error"]=run.stderr.decode(errors="replace").strip()
            outcomes.append(row)
            (output/"results.json").write_text(json.dumps(outcomes,indent=2)+"\n")
            print(row,flush=True)
    print({m:median([r["seconds"] for r in outcomes if r["encoder"]==m and r["exit"]==0])
           for m in ENCODERS if any(r["encoder"]==m and r["exit"]==0 for r in outcomes)})


if __name__=="__main__":
    main()
