"""Create a review poster, banner and thumbnails from the actual film frames."""
import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

from showcase.magic.companion import font


def source_at(source, size, centering=(.5,.5)):
    with Image.open(source) as image:
        return ImageOps.fit(image.convert("RGB"),size,Image.Resampling.LANCZOS,centering=centering)


def glaze(image, direction, portion):
    w,h = image.size
    tint = Image.new("RGBA",image.size,(19,29,47,255))
    if direction == "top":
        values = bytes(round(247*max(0,1-y/(h*portion))**1.2) for y in range(h))
        alpha = Image.frombytes("L",(1,h),values).resize((w,h))
    else:
        values = bytes(round(255*max(0,1-x/(w*portion))**1.3) for x in range(w))
        alpha = Image.frombytes("L",(w,1),values).resize((w,h))
    return Image.composite(tint.convert("RGB"),image,alpha)


def poster(styles, output):
    portrait = glaze(source_at(styles/"portrait"/"10-warm-wedge.png",(1080,1620),(.5,.71)),"top",.49)
    draw = ImageDraw.Draw(portrait)
    draw.text((79,97),"Save Me",font=font(123,True),fill="#f9eddb")
    draw.text((79,231),"a Seat",font=font(123,True),fill="#f9eddb")
    draw.line((84,391,222,391),fill="#edac81",width=4)
    draw.text((86,431),"An animated short made with StickLoom",font=font(31),fill="#f7d8ad")
    portrait.save(output/"save-me-a-seat-poster.jpg",quality=94,optimize=True)
    banner = glaze(source_at(styles/"landscape"/"10-warm-wedge.png",(1500,500),(.67,.65)),"left",.70)
    draw = ImageDraw.Draw(banner)
    draw.text((65,146),"Save Me a Seat",font=font(80,True),fill="#f9eddb")
    draw.text((68,255),"An animated short made with StickLoom",font=font(25),fill="#f0d0aa")
    banner.save(output/"save-me-a-seat-banner.jpg",quality=94,optimize=True)


def thumbs(styles, output):
    scenes = {"window":"01-first-contact","choice":"06-grasp","shelter":"10-warm-wedge"}
    for key,name in scenes.items():
        image = source_at(styles/"landscape"/(name+".png"),(960,540))
        base = glaze(image,"left",.42)
        draw = ImageDraw.Draw(base)
        draw.text((29,462),"Save Me a Seat",font=font(32,True),fill="#f9eddb",stroke_width=1,stroke_fill="#25304b")
        base.save(output/f"thumbnail-{key}.jpg",quality=92,optimize=True)
    source_at(styles/"landscape"/"10-warm-wedge.png",(1280,720)).save(output/"film-poster.jpg",quality=94,optimize=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("styleframes",type=Path)
    parser.add_argument("output",type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True)
    poster(args.styleframes,args.output)
    thumbs(args.styleframes,args.output)


if __name__ == "__main__":
    main()
