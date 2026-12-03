# The World in One Day — Thursday 3 December 2026

[make.fun](https://make.fun) — news-image-20261203 entry.

A one-page newspaper front page summing up the world news of Thursday
3 December 2026, drawn entirely by a Python program using only the
standard library (no Pillow, no numpy, no network, no external files).

## The day

- **Lead:** Russian drones hit Kyiv, damaging the German embassy —
  24 killed across Ukraine.
- **Top stories:** the US Senate passes the Epstein Files Transparency
  Act II; Xi Jinping hosts Kim Jong Un in Beijing; Estonia closes its
  border with Russia.
- **Plus 18 more stories** from 11 regions and 15 fields, all reported
  on 3 December 2026 (sources: Reuters, AP, BBC, NPR, The Hindu, AAP).

## How it works

`main.py` draws everything from scratch: an RGB framebuffer, span-based
rect / ellipse / polygon fills, a hand-made 5x7 bitmap font, and a
hand-written PNG encoder. It writes `/output/entry.png` — 1024x1024,
deterministic: two runs produce identical bytes.

## Run

```sh
python3 main.py   # writes $MAKEFUN_OUTPUT_DIR/entry.png (default /output/entry.png)
```

## License

MIT — see LICENSE.
