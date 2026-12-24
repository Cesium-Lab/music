"""Raw song data -> models: resolve shapes, offsets/roots, and section repeats."""

from cesium.music.tab.models import NOTES, TUNINGS, Event, Frets, Song


def load_shapes(raw: dict) -> dict[str, Frets]:
    return {name: tuple(spec["frets"]) for name, spec in raw.items()}


def compile_event(
    raw: dict, shapes: dict[str, Frets], strings: tuple[str, ...]
) -> Event:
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
        raw.get("mute", False),
        raw.get("palm_mute", False),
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


def compile_song(data: dict, builtin: dict[str, dict[str, Frets]]) -> Song:
    """Raw song data -> Song. `builtin` maps tuning -> shape name -> frets."""
    tuning = data.get("tuning", "standard")
    strings = TUNINGS[tuning]
    shapes = builtin.get(tuning, {}) | load_shapes(data.get("shapes", {}))
    raw = data["sections"]
    sections = {
        name: [compile_event(e, shapes, strings) for e in expand_section(raw, name)]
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
