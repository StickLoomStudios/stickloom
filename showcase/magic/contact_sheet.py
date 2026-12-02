"""Compose a labelled comparison sheet from actual rendered stills."""
import argparse
from pathlib import Path

from PIL import Image, ImageDraw


def sheet(files, output, columns, thumb):
    if not files:
        raise ValueError("Supply at least one rendered image.")
    width, height = thumb
    border = 15
    caption = 26
    rows = (len(files)+columns-1)//columns
    result = Image.new("RGB",(border+columns*(width+border),border+rows*(height+border+caption)),"#172233")
    draw = ImageDraw.Draw(result)
    for i, path in enumerate(files):
        x = border+(i%columns)*(width+border)
        y = border+(i//columns)*(height+border+caption)
        with Image.open(path) as source:
            source.thumbnail((width,height),Image.Resampling.LANCZOS)
            result.paste(source,(x+(width-source.width)//2,y+(height-source.height)//2))
        draw.text((x,y+height+7),path.stem.replace("-"," "),fill="#e6e1d8",font_size=15)
    result.save(output)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("input",type=Path)
    cli.add_argument("output",type=Path)
    cli.add_argument("--portrait",action="store_true")
    args = cli.parse_args()
    columns,thumb = (7,(192,340)) if args.portrait else (4,(360,204))
    sheet(sorted(args.input.glob("*.png")),args.output,columns,thumb)


if __name__ == "__main__":
    main()
