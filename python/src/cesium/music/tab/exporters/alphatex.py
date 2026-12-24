"""Song -> alphaTex (alphaTab 1.7+ syntax). Paste into https://alphatab.net to view/play.

Beats are quarter notes. Each strike becomes standard note values (dotted where possible,
tied otherwise) and is split and tied across barlines.
"""

from itertools import groupby

from cesium.music.tab.models import MUTED, OCTAVES, TUNINGS, Event, Song

INSTRUMENT = 30  # General MIDI distortion guitar
# (length in beats, note denominator, dotted), longest first.
NOTE_VALUES = [
    (4.0, 1, False), (3.0, 2, True), (2.0, 2, False), (1.5, 4, True), (1.0, 4, False),
    (0.75, 8, True), (0.5, 8, False), (0.375, 16, True), (0.25, 16, False),
    (0.125, 32, False),
]  # fmt: skip
EPS = 1e-9


def note_values(beats: float) -> list[tuple[int, bool]]:
    """Split a length into (denominator, dotted) pieces to be tied together."""
    pieces: list[tuple[int, bool]] = []
    for length, den, dotted in NOTE_VALUES:
        while beats >= length - EPS:
            pieces.append((den, dotted))
            beats -= length
    if beats > EPS:
        raise ValueError(
            f"length not expressible in 32nd notes (left over {beats:g} beats)"
        )
    return pieces


def beat(e: Event, den: int, dotted: bool, tied: bool) -> str:
    """One alphaTex beat: a chord/note/rest with its duration."""
    notes = []
    for i, f in enumerate(e.frets):
        if f is None:
            continue
        string = 6 - i  # alphaTex string 1 = high e
        if tied:
            notes.append(f"-.{string}")
            continue
        props = [
            p for p, on in (("x", f == MUTED or e.mute), ("pm", e.palm_mute)) if on
        ]
        fret = 0 if f == MUTED else f
        notes.append(f"{fret}.{string}" + (f"{{{' '.join(props)}}}" if props else ""))
    head = f"({' '.join(notes)})" if notes else "r"
    return f"{head}.{den}" + ("{d}" if dotted else "")


def section_bars(events: list[Event], bar_beats: float) -> list[list[str]]:
    """Beats grouped into bars; the last bar is padded with rests."""
    bars: list[list[str]] = [[]]
    pos = 0.0

    def place(e: Event, length: float) -> None:
        nonlocal pos
        tied = False
        while length > EPS:
            piece = min(length, bar_beats - pos)
            for den, dotted in note_values(piece):
                bars[-1].append(beat(e, den, dotted, tied))
                tied = True
            pos += piece
            length -= piece
            if pos >= bar_beats - EPS:
                bars.append([])
                pos = 0.0

    for e in events:
        strikes = round(e.beats / e.step)
        for _ in range(strikes):
            place(e, e.step)
    if pos > EPS:
        place(Event((None,) * 6, bar_beats - pos), bar_beats - pos)
    return [b for b in bars if b]


def quote(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def render(song: Song, expand_repeats: bool = False) -> str:
    """expand_repeats writes repeated sections out in full instead of repeat signs."""
    num, den = song.time_signature
    bar_beats = num * 4 / den
    tuning = " ".join(
        f"{n}{o}" for n, o in reversed(list(zip(TUNINGS[song.tuning], OCTAVES)))
    )
    lines = [f"\\title {quote(song.title)}"]
    if song.artist:
        lines.append(f"\\artist {quote(song.artist)}")
    if song.bpm:
        lines.append(f"\\tempo {song.bpm}")
    lines += [
        f'\\track ("Guitar" "Gtr.") {{ instrument {INSTRUMENT} }}',
        "\\staff {tabs}",
        f"\\tuning ({tuning})",
        f"\\ts {num} {den}",
    ]

    groups = (
        [(name, 1) for name in song.arrangement]
        if expand_repeats
        else [(name, len(list(g))) for name, g in groupby(song.arrangement)]
    )
    for name, count in groups:
        bars = section_bars(song.sections[name], bar_beats)
        for i, bar in enumerate(bars):
            meta = []
            if i == 0:
                meta.append(f"\\section {quote(name.replace('_', ' ').title())}")
                if count > 1:
                    meta.append("\\ro")
            if i == len(bars) - 1 and count > 1:
                meta.append(f"\\rc {count}")
            lines.append(" ".join([*meta, *bar, "|"]))
    lines[-1] = lines[-1].removesuffix(" |")  # no empty bar after the last one
    return "\n".join(lines) + "\n"
