# Video-editing
Claude AI Video Editing Projects.

## BJJ promo re-edit (`src/`)

Code-only pipeline that re-edits `source/intro_1.mp4` (4K/50p, ADCC Serbian Nationals teaser):

| step | file |
|---|---|
| athlete mattes for the hand-raise (BiRefNet via `rembg`) | `src/matte.py` |
| beat-synced retime, graphics, victory comp, grade, encode | `src/render.py` |
| synthesised sound design mixed under the original track | `src/sound.py` |

```bash
pip install opencv-python-headless scipy librosa rembg
python3 src/matte.py /tmp/mattes 1108 1186
python3 src/sound.py /tmp/mix.wav
python3 src/render.py output/bjj_promo_4k.mp4 --audio /tmp/mix.wav --mattes /tmp/mattes
# quick look: --width 960, or --start/--end, or --frames 12.85,22.94 to dump PNGs
```

Edit decisions live at the top of `render.py`: `CUTS` (output beat time ↔ source cut),
`RAMPS` (speed ramps), `Graphics.CARDS` (technique terms), `BigTitle` (full-screen title).
Fonts: Anton + Oswald (OFL, `assets/fonts`), JetBrains Mono (system).
