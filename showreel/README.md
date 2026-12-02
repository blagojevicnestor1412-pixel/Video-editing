# PORTFOLIO_SHOWREEL: source project

A 34-second 4K/30 fps showreel. All picture and sound is generated in code: no stock footage, samples or presets, so there are no licensing restrictions.

## Folder layout
| Path | Contents |
|---|---|
| `src/lib.js` | Motion toolkit: easing curves, springs, motion blur, typography, 3D projection, texture mapping |
| `src/s1_hook.js` … `src/s6_outro.js` | One file per scene (the timing table is in `docs/SCENE_BREAKDOWN.md`) |
| `src/timeline.js` | Master timeline, transitions, vignette, global fades |
| `src/render.js`, `render_all.sh` | Parallel renderer that streams raw frames into ffmpeg |
| `audio/build_audio.py` | Score (120 BPM, D minor) and the full sound design, with frame-accurate cues |
| `premiere/make_xml.py` | Builds `PORTFOLIO_SHOWREEL.xml` (FCP7 XML) for Adobe Premiere Pro |
| `finalize.sh` | Adds film grain and writes the 4K and 1080p exports, the scene clips, the stems and the XML |

The finished files go to `../PORTFOLIO_SHOWREEL/` (EXPORT, SCENES, AUDIO, PREMIERE).

## Re-render
```bash
npm install
```
```bash
python3 audio/build_audio.py
```
```bash
SCALE=2 ./render_all.sh renders_tmp/4k 4
```
```bash
./finalize.sh renders_tmp/4k/video_master.mkv ../PORTFOLIO_SHOWREEL
```
To put your own name on the end card, set `BRAND_NAME="YOUR NAME"` before the render step.
For a fast low-res preview, use `SCALE=0.5`. For a contact sheet of stills, run `node src/preview.js out.png 1.5 4.2 …`.

## Opening it in Premiere Pro
1. Go to File > Import and choose `PORTFOLIO_SHOWREEL/PREMIERE/PORTFOLIO_SHOWREEL.xml`.
2. This creates the `PORTFOLIO_SHOWREEL` sequence (3840×2160, 30 fps). V1 holds the six scene clips. A1–A6 hold the music, SFX and ambience stems as L/R pairs. Every section and hero hit has a marker.
3. If Premiere asks to locate media, select any one file in `SCENES/` or `AUDIO/`. It will relink the rest.
