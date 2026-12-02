"""Create an editable repeating tabletop motion from the flagship's toy."""
import argparse
from pathlib import Path

from showcase.illustration import scene, story
from showcase.magic.artwork import motion
from showcase.magic.projects import write_json
from showcase.magic.shots import illustration


def dance(width,height):
    art,_ = illustration(1,width,height)
    return art, [
        motion("dancer-top","rotate",(0,-9),(.16,-9),(.24,8),(.37,-9),(.56,-9),(.64,8),(.77,-9),(1,-9)),
        motion("dancer-top","translate_y",(0,0),(.16,0),(.24,-8),(.37,0),(.56,0),(.64,-8),(.77,0),(1,0)),
        motion("dancer-key","rotate",(0,4),(1,364),easing="linear"),
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination",type=Path)
    args = parser.parse_args()
    folder = args.destination.parent
    folder.mkdir(parents=True,exist_ok=True)
    shots = [
        scene("One little dance","The tabletop bird lifts its wings and taps twice.",2.5,dance),
        scene("The same beat returns","The keeper's favorite repeats its bright wooden rhythm.",2.5,dance),
    ]
    if args.destination.exists():
        raise FileExistsError(args.destination)
    write_json(folder,args.destination.name,story("A little dance","The wind-up toy repeats its move.",shots,fiction=True))


if __name__ == "__main__":
    main()
