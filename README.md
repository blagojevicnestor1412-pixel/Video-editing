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

Premiere package (every graphic and every SFX as its own clip):

```bash
python3 src/sound.py /tmp/mix.wav PKG/media          # music + one WAV per SFX, audio.json
python3 src/render.py x --layers PKG --mattes /tmp/mattes
python3 src/premiere_xml.py PKG "BJJ promo - layers"
```

## Cinematic intro (`src/cinematic.py`, `src/cinematic_sound.py`)

A second, standalone cut of the same footage on its own soundtrack:
flash-forward cold open (slow-motion scramble, freeze) → the day rewinds to the
morning street → 2.39:1 letterboxed arrival with captions living in the bars →
walk-out under the rig (light rays, anamorphic streaks, haze) → one black beat → the bars snap open on the
drop and we are back in the cold-open moment → victory isolation with the name →
end card. Split-toned black-and-white grade, bloom, grain.

```bash
python3 src/cinematic_sound.py /tmp/cmix.wav
python3 src/cinematic.py output/cinematic_intro_4k.mp4 --audio /tmp/cmix.wav
```
Edit decisions: `CLIPS` at the top of `cinematic.py` (output time ↔ source range,
speed ramp, camera move, grade, light FX).

### Premiere package (editable layers)

```bash
python3 src/cinematic_sound.py /tmp/cmix.wav PKG/media          # + stems A1 music, A2 sfx, A3 typing
python3 src/cinematic.py x --layers PKG                          # footage per clip + alpha graphics
python3 src/premiere_xml.py PKG "Cinematic intro - layers"       # FCP7 XML for File > Import
```
V1 footage per timeline clip (grade and effects baked, no bars/text), V2 the
name behind the athlete (already cut out by his matte), V3 letterbox, V4/V5
captions, V6 end card; graphics are QuickTime Animation with alpha. Each
graphic is drawn over black and over white to recover its exact alpha.
