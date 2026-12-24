# tab

YAML song → guitar tab.

```
python -m cesium.music.tab song.yaml --format ascii|alphatex|html|video [-o out]
```

- `ascii`: text tab (`--scroll` = one line per section)
- `alphatex`: paste into alphatab.net
- `html`: alphaTab page with playback
- `video`: MP4 scrolling under a playhead (needs `pip install -e '.[video]'`, `playwright install webkit`, ffmpeg)
