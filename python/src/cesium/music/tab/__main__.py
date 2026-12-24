"""python -m cesium.music.tab song.yaml [--format ascii|alphatex|html|video] [--scroll] [-o out]"""

import argparse
from pathlib import Path

from cesium.music.tab.exporters import alphatex, ascii, html, video
from cesium.music.tab.parser import load_song


def main() -> None:
    p = argparse.ArgumentParser(description="Render a YAML song as guitar tab.")
    p.add_argument("song", type=Path)
    p.add_argument(
        "--format", choices=["ascii", "alphatex", "html", "video"], default="ascii"
    )
    p.add_argument(
        "--scroll", action="store_true", help="ascii: each section on one long line"
    )
    p.add_argument("--measures-per-line", type=int, default=4, help="ascii only")
    p.add_argument("-o", "--output", type=Path)
    p.add_argument("--width", type=int, default=1920, help="video only")
    p.add_argument("--height", type=int, default=1080, help="video only")
    p.add_argument("--fps", type=int, default=60, help="video only")
    args = p.parse_args()

    song = load_song(args.song)
    if args.format == "video":
        if not args.output:
            p.error("--format video needs -o out.mp4")
        video.render(song, args.output, args.width, args.height, args.fps)
        return
    if args.format == "html":
        text = html.render(song)
    elif args.format == "alphatex":
        text = alphatex.render(song)
    else:
        text = (
            ascii.render(song, None if args.scroll else args.measures_per_line) + "\n"
        )
    if args.output:
        args.output.write_text(text)
    else:
        print(text, end="")


if __name__ == "__main__":
    main()
