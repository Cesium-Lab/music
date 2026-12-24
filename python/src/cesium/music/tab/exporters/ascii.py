"""Song -> ASCII guitar tab."""

from itertools import groupby

from cesium.music.tab.models import MUTED, TUNINGS, Event, Song

WIDTH = 66


PM_ROW = 6  # index of the palm-mute marker row in each column
PAD = ["-"] * 6 + [" "]  # filler per row: dashes for strings, space for the PM row


def cell(e: Event, f: int | str | None, hit: bool) -> str:
    if f is None or not hit:
        return "-"
    return "x" if e.mute or f == MUTED else str(f)


def section_columns(events: list[Event], chars_per_beat: int) -> list[list[str]]:
    """One column per grid slot: a cell per string (low -> high), then the PM marker."""
    columns: list[list[str]] = []
    for e in events:
        slots = round(e.beats * chars_per_beat)
        step = e.step * chars_per_beat
        if step < 1 or step != int(step):
            raise ValueError(
                f"rhythm {e.rhythm!r} doesn't fit a {chars_per_beat}-chars-per-beat grid; "
                "raise chars_per_beat (e.g. 8 for 32nds, 12 or 24 for triplets)"
            )
        step = int(step)
        for s in range(slots):
            hit = s % step == 0
            pm = "*" if hit and e.palm_mute else " "
            columns.append([cell(e, f, hit) for f in e.frets] + [pm])
    return columns


def render_section(
    song: Song, events: list[Event], measures_per_line: int | None
) -> list[str]:
    """Tab lines for one section; measures_per_line=None puts it all on one line."""
    columns = section_columns(events, song.chars_per_beat)
    num, den = song.time_signature
    per_measure = round(num * 4 / den * song.chars_per_beat)  # beats are quarters
    columns += [PAD] * (-len(columns) % per_measure)  # pad final measure

    # Each measure: leading filler, then columns padded to their widest cell.
    measures: list[list[str]] = []
    for m in range(0, len(columns), per_measure):
        rows = list(PAD)
        for col in columns[m : m + per_measure]:
            w = max(len(c) for c in col)
            rows = [r + c.ljust(w, pad) for r, c, pad in zip(rows, col, PAD)]
        measures.append(rows)

    labels = [s.lower() if i == 5 else s for i, s in enumerate(TUNINGS[song.tuning])]
    step = measures_per_line or len(measures)
    lines: list[str] = []
    for start in range(0, len(measures), step):
        chunk = measures[start : start + step]
        for i in reversed(range(6)):  # high e on top
            lines.append(f"{labels[i]}|" + "|".join(m[i] for m in chunk) + "|")
        pm = " " * (len(labels[0]) + 1) + " ".join(m[PM_ROW] for m in chunk)
        if "*" in pm:
            lines.append(pm.rstrip())
        lines.append("")
    return lines


def render(song: Song, measures_per_line: int | None = 4) -> str:
    title = f"{song.title} - {song.artist}" if song.artist else song.title
    tuning = song.tuning.replace("_", " ").title()
    out = ["-" * WIDTH, title.upper().center(WIDTH).rstrip(), "-" * WIDTH, ""]
    out.append(f"Tuning: {tuning} ({' '.join(TUNINGS[song.tuning])})")
    if song.bpm:
        out.append(f"BPM: {song.bpm}")
    out += [f"Time: {song.time_signature[0]}/{song.time_signature[1]}", "", ""]

    for name, group in groupby(song.arrangement):
        count = len(list(group))
        lines = render_section(song, song.sections[name], measures_per_line)
        out.append(f"[{name.title()}]")
        out += lines
        if count > 1:
            out[-1] = f"x{count}".rjust(max(len(l) for l in lines))
            out.append("")
    return "\n".join(out)
