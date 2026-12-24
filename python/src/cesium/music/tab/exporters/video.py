"""Song -> MP4 of the alphaTab tab strip scrolling under a steady playhead.

Headless WebKit (Playwright) renders the alphaTab page with the player off. For each
frame the script places the scroll exactly (interpolating between alphaTab's beat
positions), screenshots the strip and pipes it into ffmpeg, together with the audio
from alphaTab's offline synth export. Needs `pip install playwright`,
`playwright install webkit` and ffmpeg on PATH.
"""

import base64
import json
import math
import subprocess
import tempfile
import threading
import time
import wave
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from string import Template
from typing import TYPE_CHECKING

from cesium.music.tab.exporters import alphatex
from cesium.music.tab.exporters.html import ALPHATAB
from cesium.music.tab.models import Song

if TYPE_CHECKING:
    from playwright.sync_api import Page

PLAYHEAD_AT = 0.33  # fraction of the frame width
TAIL_SECONDS = 1.0  # extra frames after the last beat
SAMPLE_RATE = 44100

PAGE = Template("""<!doctype html>
<html><head><meta charset="utf-8">
<script src="$alphatab/alphaTab.js"></script>
<style>
  html, body { margin: 0; background: #fff; overflow: hidden; }
  #frame { position: relative; width: 100vw; }
  #viewport { overflow: hidden; width: 100vw; }
  #tab { width: 100vw; }  /* the rendered strip overflows this and is slid with a transform */
  #playhead { position: absolute; top: 0; bottom: 0; left: ${playhead}px; width: 3px;
              margin-left: -1px; background: rgba(10, 108, 255, 0.8); }
</style></head>
<body>
<div id="frame"><div id="viewport"><div id="tab"></div></div>
<div id="playhead"></div></div>
<script>
  const TEX = $tex, BPM = $bpm, SAMPLE_RATE = $sample_rate;
  const SOUNDFONT = "$alphatab/soundfont/sonivox.sf2";
  const PLAYHEAD = $playhead;
  const tab = document.getElementById("tab");
  const api = new alphaTab.AlphaTabApi(tab, {
    core: { enableLazyLoading: false },
    display: { layoutMode: alphaTab.LayoutMode.Horizontal },
    player: { playerMode: alphaTab.PlayerMode.Disabled },
  });
  window.rendered = new Promise((resolve, reject) => {
    api.postRenderFinished.on(resolve);
    api.error.on((e) => reject(String(e?.message ?? e)));
  });
  api.tex(TEX);

  // Beat start times (ms) and x positions; the scroll is interpolated between them.
  const beats = [];
  window.setup = () => {
    const msPerTick = 60000 / (BPM * 960);
    let tick = 0, last = null;
    for (const bar of api.score.tracks[0].staves[0].bars) {
      for (const beat of bar.voices[0].beats) {
        last = api.boundsLookup.findBeat(beat);
        beats.push({ ms: tick * msPerTick, x: last.onNotesX });
        tick += beat.playbackDuration;
      }
    }
    const end = last.barBounds.masterBarBounds.realBounds;
    beats.push({ ms: tick * msPerTick, x: end.x + end.w });
    return { durationMs: tick * msPerTick, height: document.getElementById("frame").offsetHeight };
  };
  let i = 0;
  window.seek = (ms) => {
    while (i > 0 && beats[i].ms > ms) i--;
    while (i < beats.length - 2 && beats[i + 1].ms <= ms) i++;
    const a = beats[i], b = beats[i + 1];
    const f = Math.min(1, Math.max(0, (ms - a.ms) / (b.ms - a.ms)));
    tab.style.transform = `translateX($${PLAYHEAD - (a.x + (b.x - a.x) * f)}px)`;
  };

  let pcm = null;
  window.exportAudio = async () => {
    const sf = new Uint8Array(await (await fetch(SOUNDFONT)).arrayBuffer());
    const options = new alphaTab.synth.AudioExportOptions();
    options.soundFonts = [sf];
    options.sampleRate = SAMPLE_RATE;
    const exporter = await api.exportAudio(options);
    const parts = [];
    let first = null, lastEnd = 0;
    for (;;) {
      const chunk = await exporter.render(1000);
      if (!chunk || chunk.samples.length === 0) break;
      first ??= chunk.currentTime;
      lastEnd = chunk.endTime;
      parts.push(chunk.samples);
    }
    exporter.destroy();
    const total = parts.reduce((n, p) => n + p.length, 0);
    pcm = new Int16Array(total);
    let o = 0;
    for (const p of parts) for (let k = 0; k < p.length; k++) {
      pcm[o++] = Math.max(-32768, Math.min(32767, Math.round(p[k] * 32767)));
    }
    const seconds = (lastEnd - first) / 1000;
    return { length: total, channels: Math.max(1, Math.round(total / (seconds * SAMPLE_RATE))) };
  };
  window.audioSlice = (start, end) => {
    const bytes = new Uint8Array(pcm.buffer, start * 2, (end - start) * 2);
    let s = "";
    for (let k = 0; k < bytes.length; k += 0x8000) s += String.fromCharCode(...bytes.subarray(k, k + 0x8000));
    return btoa(s);
  };
</script>
</body></html>
""")


def page_html(song: Song, width: int) -> str:
    tex = json.dumps(alphatex.render(song, expand_repeats=True)).replace("</", "<\\/")
    return PAGE.substitute(
        alphatab=ALPHATAB,
        tex=tex,
        bpm=song.bpm or 120,
        sample_rate=SAMPLE_RATE,
        playhead=round(width * PLAYHEAD_AT),
    )


def serve(directory: Path) -> tuple[ThreadingHTTPServer, str]:
    """Serve a directory on a free localhost port (workers can be blocked on file://)."""

    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self, *args: object) -> None:
            pass

    server = ThreadingHTTPServer(
        ("127.0.0.1", 0), partial(Quiet, directory=str(directory))
    )
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


def render(
    song: Song,
    output: Path,
    width: int = 1920,
    height: int = 1080,
    fps: int = 60,
    scale: int = 2,
) -> None:
    """Write an MP4: the tab strip centred on white in a width x height frame."""
    from playwright.sync_api import sync_playwright

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        (tmp_dir / "index.html").write_text(page_html(song, width))
        server, url = serve(tmp_dir)
        try:
            with sync_playwright() as pw:
                browser = pw.webkit.launch()
                page = browser.new_page(
                    viewport={"width": width, "height": height},
                    device_scale_factor=scale,
                )
                print("rendering score…", flush=True)
                page.goto(f"{url}/index.html")
                page.evaluate("window.rendered")
                info = page.evaluate("window.setup()")

                wav = tmp_dir / "audio.wav"
                print("exporting audio…", flush=True)
                write_audio(page, wav)

                frames = math.ceil((info["durationMs"] / 1000 + TAIL_SECONDS) * fps)
                strip_h = info["height"]
                ffmpeg = subprocess.Popen(
                    [
                        "ffmpeg", "-y", "-loglevel", "error",
                        "-f", "image2pipe", "-framerate", str(fps), "-i", "-",
                        "-i", str(wav),
                        "-vf", f"scale={width}:-2,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:white",
                        "-c:v", "libx264", "-preset", "medium", "-crf", "18",
                        "-pix_fmt", "yuv420p", "-af", "apad", "-c:a", "aac", "-b:a", "192k",
                        "-shortest", str(output),
                    ],
                    stdin=subprocess.PIPE,
                )  # fmt: skip
                assert ffmpeg.stdin is not None
                clip = {"x": 0, "y": 0, "width": width, "height": strip_h}
                started = time.monotonic()
                for n in range(frames):
                    page.evaluate("ms => window.seek(ms)", n * 1000 / fps)
                    ffmpeg.stdin.write(page.screenshot(clip=clip, type="png"))
                    if n % 10 == 0 or n == frames - 1:
                        progress(n + 1, frames, time.monotonic() - started)
                ffmpeg.stdin.close()
                if ffmpeg.wait() != 0:
                    raise RuntimeError("ffmpeg failed")
                print(f"\nencoding done: wrote {output} ({frames} frames)")
                browser.close()
        finally:
            server.shutdown()


def progress(done: int, total: int, elapsed: float, width: int = 30) -> None:
    """One-line progress bar with ETA, redrawn in place."""
    filled = round(width * done / total)
    eta = elapsed / done * (total - done)
    print(
        f"\rframes [{'#' * filled}{'-' * (width - filled)}] {done / total:4.0%} "
        f"{done}/{total}  {clock(elapsed)} elapsed, {clock(eta)} left ",
        end="",
        flush=True,
    )


def clock(seconds: float) -> str:
    m, s = divmod(round(seconds), 60)
    return f"{m}:{s:02d}"


def write_audio(page: "Page", path: Path) -> None:
    """Pull alphaTab's exported 16-bit PCM out of the page in slices and write a WAV."""
    meta = page.evaluate("window.exportAudio()")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(meta["channels"])
        w.setsampwidth(2)
        w.setframerate(SAMPLE_RATE)
        step = 1 << 20
        for start in range(0, meta["length"], step):
            end = min(start + step, meta["length"])
            data = page.evaluate("([a, b]) => window.audioSlice(a, b)", [start, end])
            w.writeframes(base64.b64decode(data))
