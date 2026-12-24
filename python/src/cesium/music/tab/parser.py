"""Read song YAML and the built-in shapes file."""

from importlib.resources import files
from pathlib import Path

import yaml

from cesium.music.tab.compiler import compile_song, load_shapes
from cesium.music.tab.models import Frets, Song


def builtin_shapes() -> dict[str, dict[str, Frets]]:
    """shapes.yaml as tuning -> shape name -> frets."""
    raw = yaml.safe_load(files(__package__).joinpath("shapes.yaml").read_text())
    return {tuning: load_shapes(shapes) for tuning, shapes in raw.items()}


def parse_song(data: dict) -> Song:
    """Already-loaded YAML data -> Song, using the built-in shapes."""
    return compile_song(data, builtin_shapes())


def load_song(path: str | Path) -> Song:
    return parse_song(yaml.safe_load(Path(path).read_text()))
