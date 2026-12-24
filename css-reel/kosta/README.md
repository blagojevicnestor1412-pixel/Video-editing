# Kosta, CSS Grand Prix announcement

Three edits of one 26.28 s clip (1314 frames, 50 fps). Footage, stills, sound and rendered videos are not in the repository.

| Edit | Graphics | Edit list / captions | Compositor | Sound |
|---|---|---|---|---|
| V1, V2 | `graphics.py` | `tl.py`, `captions.json` | `render.py` | `audio.py` |
| A, 3D | `a3d.py` | `seq.py`, `captions_a.json` | `render_ab.py a` | copied from V1 |
| B, ticket | `ticket.py` | `seq.py`, `captions_b.json` | `render_ab.py b` | `audio_b.py` |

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
