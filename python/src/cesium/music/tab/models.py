"""Song data model. Frets are ordered low string -> high string."""

from dataclasses import dataclass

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
OCTAVES = (2, 2, 3, 3, 3, 4)  # octave of each open string, low -> high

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
        for name in ("mute", "palm_mute"):
            if not isinstance(getattr(self, name), bool):
                raise TypeError(f"{name} must be true or false (write `{name}: true`)")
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
