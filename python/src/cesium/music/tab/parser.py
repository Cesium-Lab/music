"""YAML song file -> dataclasses. Frets are ordered low string -> high string."""

from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path

import yaml

TUNINGS: dict[str, tuple[str, ...]] = {
    "standard": ("E", "A", "D", "G", "B", "E"),
    "drop_d": ("D", "A", "D", "G", "B", "E"),
}
RHYTHMS: dict[str, float] = {
    "whole": 4.0,
    "half": 2.0,
    "quarter": 1.0,
    "eighth": 0.5,
    "sixteenth": 0.25,
}
NOTES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

MUTED = "x"  # fret entry for a dead string, shown as x on every strike
Frets = tuple[int | str | None, ...]


@dataclass(frozen=True)
class Event:
    frets: Frets
    beats: float
    rhythm: str | int | None = (
        None  # name or note number (8 = eighth); None = single hit
    )
    mute: bool = False  # played strings shown as x
    palm_mute: bool = False  # * under each strike

    def __post_init__(self) -> None:
        if any(isinstance(f, str) and f != MUTED for f in self.frets):
            raise ValueError(
                f"fret entries must be ints, {MUTED!r}, or null: {self.frets}"
            )
        if self.beats <= 0:
            raise ValueError(f"beats must be positive, got {self.beats}")
        if isinstance(self.rhythm, int):
            if self.rhythm <= 0:
                raise ValueError(
                    f"rhythm note number must be positive, got {self.rhythm}"
                )
        elif self.rhythm is not None and self.rhythm not in RHYTHMS:
            raise ValueError(
                f"rhythm must be a note number or one of {list(RHYTHMS)}, got {self.rhythm!r}"
            )

    @property
    def step(self) -> float:
        """Beats between strikes."""
        if self.rhythm is None:
            return self.beats
        if isinstance(self.rhythm, int):
            return 4 / self.rhythm  # 4 = quarter = 1 beat
        return RHYTHMS[self.rhythm]


@dataclass(frozen=True)
class Song:
    title: str
    artist: str
    bpm: int | None
    time_signature: tuple[int, int]
    tuning: str
    sections: dict[str, list[Event]]
    arrangement: list[str]
    chars_per_beat: int = 4

    def __post_init__(self) -> None:
        if self.tuning not in TUNINGS:
            raise ValueError(
                f"tuning must be one of {list(TUNINGS)}, got {self.tuning!r}"
            )
        for name in self.arrangement:
            if name not in self.sections:
                raise ValueError(f"arrangement references unknown section {name!r}")


def load_shapes(raw: dict) -> dict[str, Frets]:
    return {name: tuple(spec["frets"]) for name, spec in raw.items()}


def builtin_shapes(tuning: str) -> dict[str, Frets]:
    """Built-in shapes for one tuning (a top-level block of shapes.yaml)."""
    text = files(__package__).joinpath("shapes.yaml").read_text()
    return load_shapes(yaml.safe_load(text).get(tuning, {}))


def flag(raw: dict, key: str) -> bool:
    """On if the key is present (bare `{..., key}` parses as null), unless explicitly false."""
    return key in raw and raw[key] is not False


def parse_event(raw: dict, shapes: dict[str, Frets], strings: tuple[str, ...]) -> Event:
    if "rest" in raw:
        return Event((None,) * 6, raw["rest"])
    if "shape" in raw:
        if raw["shape"] not in shapes:
            raise ValueError(
                f"unknown shape {raw['shape']!r} for this tuning; "
                f"available: {', '.join(shapes)}"
            )
        base = shapes[raw["shape"]]
        offset = raw.get("offset", 0)
        if "root" in raw:
            # Root is the shape's lowest played string.
            i = next(i for i, f in enumerate(base) if isinstance(f, int))
            current = NOTES.index(strings[i]) + base[i]
            offset = (NOTES.index(raw["root"]) - current) % 12
        frets = tuple(f + offset if isinstance(f, int) else f for f in base)
    else:
        # string 1 = high e = last index.
        frets = tuple(raw["fret"] if i == 6 - raw["string"] else None for i in range(6))
    return Event(
        frets,
        raw["beats"],
        raw.get("rhythm"),
        flag(raw, "mute"),
        flag(raw, "palm_mute"),
    )


def expand_section(
    raw: dict[str, list[dict]], name: str, seen: tuple[str, ...] = ()
) -> list[dict]:
    """A section's raw events, with `{repeat: other}` entries replaced by other's events."""
    if name not in raw:
        raise ValueError(f"repeat references unknown section {name!r}")
    if name in seen:
        raise ValueError(f"repeat cycle: {' -> '.join((*seen, name))}")
    events: list[dict] = []
    for e in raw[name]:
        if "repeat" in e:
            events += expand_section(raw, e["repeat"], (*seen, name))
        else:
            events.append(e)
    return events


def parse_song(data: dict) -> Song:
    tuning = data.get("tuning", "standard")
    strings = TUNINGS[tuning]
    shapes = builtin_shapes(tuning) | load_shapes(data.get("shapes", {}))
    raw = data["sections"]
    sections = {
        name: [parse_event(e, shapes, strings) for e in expand_section(raw, name)]
        for name in raw
    }
    return Song(
        title=data.get("title", "Untitled"),
        artist=data.get("artist", ""),
        bpm=data.get("bpm"),
        time_signature=tuple(data.get("time_signature", [4, 4])),
        tuning=tuning,
        sections=sections,
        arrangement=data.get("arrangement", list(sections)),
        chars_per_beat=data.get("chars_per_beat", 4),
    )


def load_song(path: str | Path) -> Song:
    return parse_song(yaml.safe_load(Path(path).read_text()))
