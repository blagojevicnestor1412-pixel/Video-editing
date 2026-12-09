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

## Cinematic intro (`src/cinematic.py`, `src/cinematic_sound.py`)

A second, standalone cut of the same footage on its own soundtrack:
flash-forward cold open (slow-motion scramble, freeze) → the day rewinds to the
morning street → 2.39:1 letterboxed arrival with captions living in the bars →
walk-out under the rig (light rays, anamorphic streaks, haze) → a giant "60"
behind the athlete (BiRefNet matte) → one black beat → the bars snap open on the
drop and we are back in the cold-open moment → victory isolation with the name →
end card. Split-toned black-and-white grade, bloom, grain.

```bash
python3 src/matte.py /tmp/mattes60 496 524 800 2800     # athlete for the "60" shot
python3 src/cinematic_sound.py /tmp/cmix.wav
python3 src/cinematic.py output/cinematic_intro_4k.mp4 --audio /tmp/cmix.wav
```
Edit decisions: `CLIPS` at the top of `cinematic.py` (output time ↔ source range,
speed ramp, camera move, grade, light FX).
