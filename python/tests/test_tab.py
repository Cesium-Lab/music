import pytest

from cesium.music.tab.exporters.ascii import render, section_columns
from cesium.music.tab.models import Event
from cesium.music.tab.parser import parse_song

SONG = {
    "title": "T",
    "sections": {
        "verse": [{"shape": "E5", "offset": 3, "beats": 4, "rhythm": "eighth"}]
    },
    "arrangement": ["verse", "verse"],
}


def test_offset_moves_played_strings() -> None:
    song = parse_song(SONG)
    assert song.sections["verse"][0].frets == (3, 5, 5, None, None, None)


def test_root_resolves_offset() -> None:
    song = parse_song({"sections": {"v": [{"shape": "E5", "root": "G", "beats": 1}]}})
    assert song.sections["v"][0].frets == (3, 5, 5, None, None, None)


def test_single_note_string_numbering() -> None:
    song = parse_song({"sections": {"v": [{"string": 1, "fret": 7, "beats": 1}]}})
    assert song.sections["v"][0].frets == (None,) * 5 + (7,)


def test_rhythm_restrikes() -> None:
    cols = section_columns([Event((0, None, None, None, None, None), 1, "eighth")], 4)
    assert [c[0] for c in cols] == ["0", "-", "0", "-"]


def test_render_collapses_repeats_and_draws_bars() -> None:
    text = render(parse_song(SONG))
    assert "[Verse]" in text and "x2" in text
    assert "E|-3-3-3-3-3-3-3-3-|" in text
    assert text.count("[Verse]") == 1


def test_unknown_section_rejected() -> None:
    with pytest.raises(ValueError, match="unknown section"):
        parse_song({**SONG, "arrangement": ["chorus"]})


def test_bad_rhythm_rejected() -> None:
    with pytest.raises(ValueError, match="rhythm"):
        Event((0,) * 6, 1, "triplets")


def test_shapes_follow_tuning() -> None:
    v = [{"shape": "D5", "beats": 1}]
    drop = parse_song({"tuning": "drop_d", "sections": {"v": v}})
    std = parse_song({"tuning": "standard", "sections": {"v": v}})
    assert drop.sections["v"][0].frets == (0, 0, 0, None, None, None)
    assert std.sections["v"][0].frets == (None, None, 0, 2, 3, None)


def test_drop_d_root() -> None:
    song = parse_song(
        {
            "tuning": "drop_d",
            "sections": {"v": [{"shape": "D5", "root": "E", "beats": 1}]},
        }
    )
    assert song.sections["v"][0].frets == (2, 2, 2, None, None, None)


def test_unknown_shape_rejected() -> None:
    with pytest.raises(ValueError, match="unknown shape 'E5'"):
        parse_song(
            {"tuning": "drop_d", "sections": {"v": [{"shape": "E5", "beats": 1}]}}
        )


def test_mute_shows_x_on_played_strings() -> None:
    cols = section_columns(
        [Event((0, 0, 0, None, None, None), 1, "eighth", mute=True)], 4
    )
    assert cols[0][:6] == ["x", "x", "x", "-", "-", "-"]
    assert cols[1][:6] == ["-"] * 6


def test_rest_is_silent() -> None:
    song = parse_song(
        {"sections": {"v": [{"rest": 2}, {"string": 6, "fret": 0, "beats": 2}]}}
    )
    cols = section_columns(song.sections["v"], 4)
    assert all(c[:6] == ["-"] * 6 for c in cols[:8])
    assert cols[8][0] == "0"


def test_x_in_shape_stays_muted_under_offset() -> None:
    song = parse_song({"sections": {"v": [{"shape": "Eoct", "offset": 3, "beats": 1}]}})
    frets = song.sections["v"][0].frets
    assert frets == (3, "x", 5, None, None, None)
    assert section_columns(song.sections["v"], 1)[0][:3] == ["3", "x", "5"]


def test_root_skips_x() -> None:
    song = parse_song(
        {
            "tuning": "drop_d",
            "sections": {"v": [{"shape": "Doct", "root": "E", "beats": 1}]},
        }
    )
    assert song.sections["v"][0].frets == (2, "x", 2, None, None, None)


def test_bad_fret_string_rejected() -> None:
    with pytest.raises(ValueError, match="fret entries"):
        Event((0, "o", 2, None, None, None), 1)


def test_repeat_copies_section() -> None:
    song = parse_song(
        {
            "sections": {
                "chorus": [{"repeat": "intro"}, {"rest": 1}],
                "intro": [{"shape": "E5", "beats": 2}],
            }
        }
    )
    assert song.sections["chorus"][0] == song.sections["intro"][0]
    assert len(song.sections["chorus"]) == 2


def test_repeat_cycle_rejected() -> None:
    with pytest.raises(ValueError, match="cycle"):
        parse_song({"sections": {"a": [{"repeat": "b"}], "b": [{"repeat": "a"}]}})


def test_palm_mute_stars_under_strikes() -> None:
    song = parse_song(
        {
            "sections": {
                "v": [
                    {"shape": "E5", "beats": 1, "rhythm": "eighth", "palm_mute": True},
                    {"shape": "E5", "beats": 1, "rhythm": "eighth"},
                ]
            },
            "time_signature": [2, 4],
        }
    )
    text = render(song)
    assert "E|-0-0-0-0-|" in text
    assert "   * *" in text.splitlines()


def test_no_pm_line_without_palm_mute() -> None:
    assert "*" not in render(parse_song(SONG))


def test_bare_flag_rejected() -> None:
    import yaml

    events = yaml.safe_load("[{shape: E5, beats: 1, palm_mute}]")
    with pytest.raises(TypeError, match="palm_mute: true"):
        parse_song({"sections": {"v": events}})


@pytest.mark.parametrize(
    ("n", "name"),
    [(1, "whole"), (2, "half"), (4, "quarter"), (8, "eighth"), (16, "sixteenth")],
)
def test_note_number_matches_name(n: int, name: str) -> None:
    assert Event((0,) * 6, 4, n).step == Event((0,) * 6, 4, name).step


def test_bad_note_number_rejected() -> None:
    with pytest.raises(ValueError, match="positive"):
        Event((0,) * 6, 1, 0)


def test_rhythm_finer_than_grid_rejected() -> None:
    with pytest.raises(ValueError, match="chars_per_beat"):
        section_columns([Event((0,) * 6, 1, 32)], 4)
    assert len(section_columns([Event((0,) * 6, 1, 32)], 8)) == 8


def test_triplets_need_divisible_grid() -> None:
    with pytest.raises(ValueError, match="chars_per_beat"):
        section_columns([Event((0,) * 6, 1, 12)], 4)
    cols = section_columns([Event((0,) * 6, 1, 12)], 6)
    assert [c[0] for c in cols] == ["0", "-", "0", "-", "0", "-"]


def test_alphatex_note_values() -> None:
    from cesium.music.tab.exporters.alphatex import note_values

    assert note_values(1.5) == [(4, True)]
    assert note_values(5) == [(1, False), (4, False)]
    assert note_values(0.5) == [(8, False)]


def test_alphatex_render() -> None:
    from cesium.music.tab.exporters.alphatex import render as tex

    song = parse_song(
        {
            "title": "T",
            "bpm": 160,
            "tuning": "drop_d",
            "sections": {
                "verse": [
                    {"shape": "D5", "beats": 1, "rhythm": 8, "palm_mute": True},
                    {"shape": "Doct", "offset": 5, "beats": 2},
                    {"rest": 0.5},
                    {"string": 1, "fret": 12, "beats": 1.5},  # crosses the barline
                ]
            },
            "arrangement": ["verse", "verse"],
        }
    )
    out = tex(song)
    assert "\\tempo 160" in out
    assert "\\tuning (E4 B3 G3 D3 A2 D2)" in out
    first, second = out.strip().splitlines()[-2:]
    assert first.startswith('\\section "Verse" \\ro (0.6{pm} 0.5{pm} 0.4{pm}).8')
    assert "(5.6 0.5{x} 5.4).2 r.8 (12.1).8 |" in first
    assert second == "\\rc 2 (-.1).4 r.2{d}"


def test_html_embeds_alphatex() -> None:
    import json
    import re

    from cesium.music.tab.exporters import alphatex
    from cesium.music.tab.exporters.html import render as page

    song = parse_song({**SONG, "title": "A </script> & B"})
    out = page(song)
    assert "<title>A &lt;/script&gt; &amp; B</title>" in out
    tex = re.search(r"const TEX = (.*);\n", out).group(1)
    assert "</script" not in tex
    assert json.loads(tex.replace("<\\/", "</")) == alphatex.render(song)


def test_alphatex_expand_repeats() -> None:
    from cesium.music.tab.exporters.alphatex import render as tex

    out = tex(parse_song(SONG), expand_repeats=True)
    assert "\\ro" not in out and "\\rc" not in out
    assert out.count('\\section "Verse"') == 2


def test_video_page_embeds_song() -> None:
    from cesium.music.tab.exporters.video import page_html

    out = page_html(parse_song({**SONG, "bpm": 150}), width=1000)
    assert "BPM = 150" in out
    assert "left: 330px" in out  # playhead at a third of the width
    assert "\\\\ro" not in out  # repeats written out for a linear timeline
