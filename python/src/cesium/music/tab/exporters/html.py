"""Song -> standalone HTML page: alphaTab renders the alphaTex as one horizontal line
with a scrolling playback cursor and synth playback. Open the file in a browser."""

import html
import json
from string import Template

from cesium.music.tab.exporters import alphatex
from cesium.music.tab.models import Song

ALPHATAB = "https://cdn.jsdelivr.net/npm/@coderline/alphatab@1.9.0/dist"

PAGE = Template("""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>$title</title>
<script src="$alphatab/alphaTab.js"></script>
<style>
  body { margin: 0; font-family: system-ui, sans-serif; background: #fff; color: #111; }
  .controls { display: flex; flex-wrap: wrap; gap: 16px; align-items: center;
              padding: 10px 16px; border-bottom: 1px solid #ddd; }
  .controls h1 { font-size: 16px; margin: 0 8px 0 0; }
  button { font: inherit; padding: 4px 14px; }
  #status { color: #666; font-size: 14px; }
  #viewport { overflow-x: auto; overflow-y: hidden; }
  .at-cursor-bar { background: rgba(255, 242, 0, 0.25); }
  .at-selection div { background: rgba(64, 64, 255, 0.1); }
  .at-cursor-beat { background: rgba(64, 64, 255, 0.75); width: 3px; }
  .at-highlight * { fill: #0078ff; stroke: #0078ff; }
</style>
</head>
<body>
<div class="controls">
  <h1>$title</h1>
  <button id="play" disabled>Play</button>
  <button id="stop" disabled>Stop</button>
  <label>Speed <input id="speed" type="range" min="50" max="150" step="5" value="100">
    <span id="speed-value">100%</span></label>
  <label><input id="count-in" type="checkbox"> Count-in</label>
  <label><input id="metronome" type="checkbox"> Metronome</label>
  <span id="status">Loading player…</span>
</div>
<div id="viewport"><div id="tab"></div></div>
<script>
  const TEX = $tex;
  const $$ = (id) => document.getElementById(id);
  const viewport = $$("viewport");
  // Smooth horizontal scroll puts the cursor at scroll + scrollOffsetX, so a negative
  // offset holds the cursor this far in from the left edge.
  const CURSOR_AT = 0.33;  // fraction of the viewport width
  const cursorOffset = () => -Math.round(viewport.clientWidth * CURSOR_AT);
  const api = new alphaTab.AlphaTabApi($$("tab"), {
    display: { layoutMode: alphaTab.LayoutMode?.Horizontal ?? 1 },
    player: {
      playerMode: alphaTab.PlayerMode?.EnabledAutomatic ?? "enabledAutomatic",
      soundFont: "$alphatab/soundfont/sonivox.sf2",
      scrollElement: viewport,
      scrollMode: alphaTab.ScrollMode?.Smooth ?? 3,
      scrollOffsetX: cursorOffset(),
      positionUpdateIntervalInMilliseconds: 0,  // report position every ~3 ms (default 10)
    },
  });
  api.tex(TEX);
  window.addEventListener("resize", () => {
    api.settings.player.scrollOffsetX = cursorOffset();
    api.updateSettings();
  });

  const play = $$("play"), stop = $$("stop"), status = $$("status");
  const PLAYING = alphaTab.synth?.PlayerState?.Playing ?? 1;
  api.error.on((e) => { status.textContent = "Error: " + (e?.message ?? e); });
  api.playerReady.on(() => {
    play.disabled = stop.disabled = false;
    status.textContent = "Ready (space = play/pause)";
  });
  api.playerStateChanged.on((e) => {
    play.textContent = e.state === PLAYING ? "Pause" : "Play";
  });
  play.onclick = () => api.playPause();
  stop.onclick = () => api.stop();
  document.addEventListener("keydown", (e) => {
    if (e.code === "Space" && !play.disabled) { e.preventDefault(); api.playPause(); }
  });
  $$("speed").oninput = (e) => {
    api.playbackSpeed = e.target.value / 100;
    $$("speed-value").textContent = e.target.value + "%";
  };
  $$("count-in").onchange = (e) => { api.countInVolume = e.target.checked ? 1 : 0; };
  $$("metronome").onchange = (e) => { api.metronomeVolume = e.target.checked ? 1 : 0; };
</script>
</body>
</html>
""")


def render(song: Song) -> str:
    title = f"{song.title} - {song.artist}" if song.artist else song.title
    # JSON-encode the tex for the script; break up "</" so it can't close the tag.
    tex = json.dumps(alphatex.render(song)).replace("</", "<\\/")
    return PAGE.substitute(title=html.escape(title), alphatab=ALPHATAB, tex=tex)
