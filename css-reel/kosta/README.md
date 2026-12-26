# Kosta, CSS Grand Prix announcement

Four edits of one 26.28 s clip (1314 frames, 50 fps). Footage, stills, sound and rendered videos are not in the repository.

| Edit | Graphics | Edit list / captions | Compositor | Sound |
|---|---|---|---|---|
| V1, V2 | `graphics.py` | `tl.py`, `captions.json` | `render.py` | `audio.py` |
| A, 3D | `a3d.py` | `seq.py`, `captions_a.json` | `render_ab.py a` | copied from V1 |
| B, ticket | `ticket.py` | `seq.py`, `captions_b.json` | `render_ab.py b` | `audio_b.py` |
| A Axope | `axope.py`, `axotype.py` | `axope_seq.py`, `captions_axope.json` | `render_axope.py` | `audio_axope.py` |

Order of work for A and B, with `WORK/fr/%05d.png` holding the clip's frames:

```
python3 matte.py ...                  # person mattes, see the file
python3 track.py ...                  # wall and mat tracking, see the file
python3 slow.py WORK                  # B only: slowed back shot
python3 seq.py                        # writes captions_a.json and captions_b.json
python3 render_ab.py b WORK --frames 40,200,300 --sheet sheet.png
python3 render_ab.py b WORK --uhd --range 0 100 --out PARTS/p_0000.mp4 > PARTS/p_0000.log
python3 audio_b.py SOURCE.mp4 SOUND
python3 finish_ab.py b PARTS SOUND/mix.wav OUT.mp4
```

`finish_ab.py` stops if a frame is missing or if captions and graphics share a frame.

Fonts in `fonts/` are under the SIL Open Font License; the licence texts are next to them.
`Archivo-ExtraCondensedBlack.ttf` is a fixed instance (weight 900, width 62) of the Archivo variable font.

## A Axope

The signs of A set in Axope, the introduction and the competition line as captions, HALA SLODES in one hit with a short shake.
Axope is free for personal use only and may not be passed on, so it is not in this repository: get it from its author and point `AXOPE_DIR` at the folder with `AXOPE.otf`.
`CLIP4K` is the 2160x3840 clip. Where it is covered by another shot, the 720p frame is enlarged by `sharpen.py`, a small filter fitted to pairs of frames of the same clip.

```
python3 axope_seq.py                                                        # writes captions_axope.json
python3 sharpen.py train WORK 95
python3 render_axope.py WORK --frames 40,1240 --sheet sheet.png
python3 render_axope.py WORK --uhd --range 0 100 --out PARTS/0000.mp4 > PARTS/0000.log
python3 audio_axope.py SOURCE.mp4 SOUND
python3 finish_axope.py PARTS SOUND/mix.wav OUT.mp4
```

`render_new.py` and `audio_new.py` put the same signs and captions, with the calm ending of version A, on the new clip itself (`CLIP4K`): its shots, zooms, length and sound stay, and no part of it is enlarged.
Same steps as above with these two files and `python3 finish_axope.py PARTS SOUND/mix.wav OUT.mp4 1344`.
