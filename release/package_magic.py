"""Assemble the local Project Magic companion and a loopback-ready review site."""
import argparse
from pathlib import Path
import re
import shutil
import zipfile

from stickloom.media import sha256

RC3_WIN = "stickloom-0.1.0rc3-windows-x64.zip"
RC3_SHA = "13dea56f327c370270461aa4bdffa45c066288b3d0d3c3d91732d28dbb8eabb5"
BASE_COMMIT = "b843cbee2995c0f02c3497492067ab927d710a0d"
BRIEFS = ("CREATIVE_RESEARCH","CAMPAIGN_ANALYSIS","ORIGINAL_CONCEPTS","CONCEPT_SELECTION","CREATIVE_DIRECTION",
          "ART_DIRECTION_BIBLE","STORY_BEATS","SHOT_LIST","CREATIVE_REVIEW","REVISION_LOG","ASSET_PROVENANCE",
          "REPRODUCTION_GUIDE")
FILM = ("save-me-a-seat.mp4","save-me-a-seat-portrait.mp4","save-me-a-seat.vtt")


def copy(source, destination):
    destination.parent.mkdir(parents=True,exist_ok=True)
    shutil.copy2(source,destination)


def tree(source, destination, patterns):
    found = set(path for pattern in patterns for path in source.rglob(pattern) if path.is_file())
    if not found:
        raise ValueError(f"No production files matched in {source.name}.")
    for file in sorted(found):
        copy(file,destination/file.relative_to(source))


def manifest(directory):
    files = sorted(path for path in directory.rglob("*") if path.is_file() and
                   path.relative_to(directory).as_posix() != "SHA256SUMS")
    sums = "".join(f"{sha256(path)}  {path.relative_to(directory).as_posix()}\n" for path in files)
    (directory/"SHA256SUMS").write_text(sums,encoding="ascii")


def archive(directory, archive_file):
    with zipfile.ZipFile(archive_file,"x",zipfile.ZIP_DEFLATED,compresslevel=5) as target:
        for path in sorted(directory.rglob("*")):
            if path.is_file():
                target.write(path,path.relative_to(directory).as_posix())
    with zipfile.ZipFile(archive_file) as target:
        if target.testzip() is not None:
            raise ValueError(f"{archive_file.name} failed ZIP checksum verification.")


def creative(ops, checkout, output, revision):
    source = ops/"creative"
    output.mkdir()
    for name in BRIEFS:
        copy(source/(name+".md"),output/(name+".md"))
    copy(checkout/"LICENSES"/"Apache-2.0.txt",output/"LICENSE.txt")
    copy(checkout/"NOTICE",output/"NOTICE")
    (output/"SOURCE_COMMIT").write_text(revision+"\n",encoding="ascii")
    (output/"RC3_BASELINE").write_text(BASE_COMMIT+"\n",encoding="ascii")
    for file in FILM:
        copy(source/"FINAL_FILMS"/file,output/"FINAL_FILMS"/file)
    tree(source/"FINAL_FILMS"/"receipts",output/"FINAL_FILMS"/"receipts",("*.json","*.log","*.txt","*.jpg"))
    for orientation in ("landscape","portrait"):
        copy(source/"FINAL_FILMS"/f"picture-{orientation}"/"receipt.json",
             output/"FINAL_FILMS"/"receipts"/f"{orientation}-native-picture.json")
    tree(source/"STYLEFRAMES"/"final",output/"STYLEFRAMES",("*.png","*.json"))
    for layout in ("landscape","portrait"):
        copy(source/"STYLEFRAMES"/f"final-{layout}.jpg",output/"STYLEFRAMES"/f"{layout}-contact.jpg")
    tree(source/"STORYBOARD",output/"STORYBOARD",("*.md","*.jpg"))
    tree(source/"MOTION_TESTS"/"review-v3",output/"MOTION_TESTS",("*.mp4","*.json"))
    tree(source/"AUDIO_STEMS"/"final",output/"AUDIO_STEMS",("*.wav","*.json"))
    tree(source/"EDITABLE_PROJECTS"/"production-v3",output/"EDITABLE_PROJECTS",("*.json",))
    copy(source/"SOCIAL_CUTS"/"loop-project"/"little-dance.json",output/"EDITABLE_PROJECTS"/"little-dance.json")
    tree(source/"SOCIAL_CUTS"/"final",output/"SOCIAL_CUTS",("*.mp4","*.json"))
    tree(source/"PRESS_ASSETS",output/"PRESS_ASSETS",("*.jpg","*.webp","*.gif"))
    for name in ("v1","v3"):
        for item in ("animatic.mp4","sequence.jpg"):
            copy(source/"ANIMATIC"/name/item,output/"ANIMATIC"/name/item)
    for folder,file in (("technical","technical-demo"),("behind-the-scenes","making-of")):
        copy(source/"MAKING_OF"/folder/(file+".mp4"),output/"MAKING_OF"/(file+".mp4"))
        copy(source/"MAKING_OF"/folder/file/"verification.json",output/"MAKING_OF"/(file+"-receipt.json"))
    manifest(output)


def review(ops, checkout, source_zip, windows_directory, output):
    output.mkdir()
    for name in ("index.html","style.css","main.mjs","serve.py","README.md"):
        copy(checkout/"site"/name,output/name)
    windows = windows_directory/RC3_WIN
    if sha256(windows) != RC3_SHA:
        raise ValueError("The Windows artifact differs from the qualified RC3 bytes.")
    copy(windows,output/"downloads"/RC3_WIN)
    (output/"downloads"/"SHA256SUMS").write_text(f"{RC3_SHA}  {RC3_WIN}\n",encoding="ascii")
    with zipfile.ZipFile(source_zip) as source:
        for part in source.infolist():
            dest = (output/"source"/part.filename).resolve()
            if not dest.is_relative_to((output/"source").resolve()) or "\\" in part.filename:
                raise ValueError("The source snapshot contains an unsafe path.")
        source.extractall(output/"source")
    media = output/"media"
    for file in FILM:
        copy(ops/"creative"/"FINAL_FILMS"/file,media/file)
    copy(ops/"creative"/"PRESS_ASSETS"/"film-poster.jpg",media/"film-poster.jpg")
    copy(ops/"creative"/"MAKING_OF"/"studio-capture"/"03-scene-two.png",media/"studio.png")
    copy(ops/"creative"/"MAKING_OF"/"technical"/"technical-demo.mp4",media/"technical-demo.mp4")
    copy(ops/"creative"/"MAKING_OF"/"behind-the-scenes"/"making-of.mp4",media/"making-of.mp4")
    manifest(output)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("operations",type=Path)
    cli.add_argument("source_zip",type=Path)
    cli.add_argument("rc3",type=Path)
    cli.add_argument("output",type=Path)
    cli.add_argument("source_commit")
    args = cli.parse_args()
    if not re.fullmatch("[0-9a-f]{40}",args.source_commit):
        cli.error("Supply the full Project Magic source commit.")
    checkout = Path(__file__).resolve().parent.parent
    staging = args.output
    staging.mkdir(parents=True)
    creative(args.operations,checkout,staging/"creative",args.source_commit)
    review(args.operations,checkout,args.source_zip,args.rc3,staging/"review-site")
    copy(args.source_zip,staging/"project-magic-source.zip")
    archive(staging/"creative",staging/"project-magic-creative.zip")
    archive(staging/"review-site",staging/"project-magic-review-site.zip")
    sums = "".join(f"{sha256(path)}  {path.name}\n" for path in sorted(staging.glob("*.zip")))
    (staging/"SHA256SUMS").write_text(sums,encoding="ascii")


if __name__ == "__main__":
    main()
