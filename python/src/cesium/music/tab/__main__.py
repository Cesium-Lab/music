"""python -m cesium.music.tab song.yaml [--scroll] [-o out.txt]"""

import argparse
from pathlib import Path

from cesium.music.tab.ascii import render
from cesium.music.tab.parser import load_song


def main() -> None:
    p = argparse.ArgumentParser(description="Render a YAML song as ASCII guitar tab.")
    p.add_argument("song", type=Path)
    p.add_argument(
        "--scroll", action="store_true", help="each section on one long line"
    )
    p.add_argument("--measures-per-line", type=int, default=4)
    p.add_argument("-o", "--output", type=Path)
    args = p.parse_args()

    text = render(load_song(args.song), None if args.scroll else args.measures_per_line)
    if args.output:
        args.output.write_text(text + "\n")
    else:
        print(text)


if __name__ == "__main__":
    main()
