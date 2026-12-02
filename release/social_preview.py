"""Compose a repository preview using stills from films rendered by StickLoom."""
import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps


def place(card, source, box, radius=23):
    x,y,w,h = box
    with Image.open(source) as original:
        image = ImageOps.fit(original.convert("RGB"), (w,h), method=Image.Resampling.LANCZOS)
    mask = Image.new("L", (w,h))
    ImageDraw.Draw(mask).rounded_rectangle((0,0,w-1,h-1),radius,fill=255)
    card.paste(image,(x,y),mask)
    ImageDraw.Draw(card).rounded_rectangle((x,y,x+w-1,y+h-1),radius,outline="#526557",width=2)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("ferry",type=Path)
    cli.add_argument("gear",type=Path)
    cli.add_argument("destination",type=Path)
    cli.add_argument("--regular",type=Path,required=True)
    cli.add_argument("--bold",type=Path,required=True)
    args = cli.parse_args()
    image = Image.new("RGB",(1280,640),"#121b17")
    draw = ImageDraw.Draw(image)
    for y in range(0,640,2):
        v = y/640
        draw.line((0,y,1280,y),fill=(int(26-9*v),int(42-13*v),int(33-9*v)),width=2)
    for x in range(0,1280,44):
        draw.line((x,0,x,640),fill="#213129")
    place(image,args.ferry,(582,50,651,351))
    place(image,args.gear,(776,373,410,218))
    draw.rounded_rectangle((66,72,126,132),16,fill="#c8f099")
    logo = ImageFont.truetype(str(args.bold),38)
    title = ImageFont.truetype(str(args.bold),79)
    statement = ImageFont.truetype(str(args.regular),32)
    text_small = ImageFont.truetype(str(args.bold),21)
    draw.text((96,103),"S",font=logo,fill="#1a291b",anchor="mm")
    draw.text((65,198),"StickLoom",font=title,fill="#f5f3e5")
    draw.multiline_text((70,314),"Make motion.\nKeep the source.",font=statement,fill="#cfdfd3",spacing=8)
    draw.text((70,536),"EDITABLE 2D  /  MECHANICAL 3D",font=text_small,fill="#c8f099")
    image.save(args.destination,optimize=True)


if __name__ == "__main__":
    main()
