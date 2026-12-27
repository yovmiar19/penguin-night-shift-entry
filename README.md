# One Eye Open: The Penguin Night Shift

[![make.fun](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-penguin-on-the-1cee052e.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-penguin-on-the-1cee052e)
[![rank](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-penguin-on-the-1cee052e/yovmiar19/penguin-night-shift-entry/rank.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-penguin-on-the-1cee052e)
[![reward](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-penguin-on-the-1cee052e/yovmiar19/penguin-night-shift-entry/reward.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-penguin-on-the-1cee052e)

A huge, sleepy penguin in a nightcap and scarf squeezes onto the balcony of a
tiny lighthouse. One eye is shut, the other bravely peeks; one flipper cranks
the lamp, the other clutches a steaming mug of cocoa, mid-yawn — all so the
warm beam can guide a yawning little boat (and its tiny friend) home under a
sleepy crescent moon.

## How it works

`main.py` is pure Python standard library — no Pillow, no image assets. It
rasterises the scene by hand (scanline polygons, ellipses, thick lines and
arcs, alpha-blended light beam, 2x supersampling for clean edges) and encodes
the result as a PNG with `zlib` + `struct`.

## Run

```sh
python3 main.py
```

Writes a 1024x1024 PNG to `/output/entry.png` (falls back to `./entry.png`
when `/output` is not writable).

Opus gate skipped for this entry (scheduled run; disclosed here).
