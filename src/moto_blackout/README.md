# Motorcycle blackout (vehicle concealment)

Near-black, tracked silhouette over the main motorcycle; rider, shadow,
background bike and environment untouched. Paths point at the session
scratch folder (`moto/`: `in/orig.mov`, `fr/` frames).

1. `crops.py` - zoomed, bike-following 1024x1024 crops of every unique frame
   (the clip repeats every third frame; duplicates reuse the previous matte).
2. `run_crop.py K TAG BIKE_PTS RIDER_PTS [MAX] [MIN]` - SAM 2.1-L video
   tracking of bike and rider in the crops, from key frame K both ways.
   Used: key 60 for the whole clip, key 75 (rider's legs) for 60-78.
3. `composite.py "k60,k75:60-78" --out FILE` - bike minus rider, 1 px grow,
   orange-livery edge cleanup, slight motion blur and feather; blended in the
   source's YUV planes so pixels outside the matte pass through unchanged;
   original audio copied. Optional per-frame fixes in `fix/` (r/b/x PNGs).
4. `review.py` - overlay contact sheets for frame-by-frame review.

## Optical-illusion fill (`--pattern`)

5. `pattern.py T0` - cleans the illusion from the reference screen recording
   (`ill/ref2.mp4`): crops the pattern field (no borders/overlays), picks
   60 fps frames for an even stripe advance (the recording's pacing is
   uneven; T0=10.733 s is the steadiest stretch) and removes the red dot by
   sampling each covered pixel one or more stripe periods out along its ray.
6. `composite.py "k60,k75:60-78" --pattern --out FILE` - the illusion fills
   the same matte instead of black: centred on the bike's smoothed centroid,
   fitted to its outline with a fixed aspect, scaled with the tracked size;
   small enclosed matte holes are filled so nothing shows through.
