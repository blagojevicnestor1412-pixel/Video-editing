TITL PROMPT - ANIMATED CAPTIONS, GREEN VERSION (Premiere Pro 27)
================================================================

WHAT IS IN THIS FOLDER
  Titl_Prompt_Captions_Green.xml             Premiere sequence (File > Import)
  Media/Titl_Prompt_Captions_Green_4K_ProRes4444_part1.mov   captions 1-26  (00:00:00:00 - 00:00:17:10)
  Media/Titl_Prompt_Captions_Green_4K_ProRes4444_part2.mov   captions 27-36 (00:00:17:10 - end)
                                             the caption layer: 2160x3840, 50 fps, transparent
                                             background (alpha), 24.78 s in total
  The layer is split in two only because one file would be over the 500 MB upload limit. The split
  sits in a pause (17.20 s) where no caption is on screen, and both parts are bit-exact pieces of
  one render. It comes as two ZIPs: unzip BOTH into the same place, they fill the same folder.
  Not included: your "titl prompt.mp4". Copy it into the Media folder yourself.

  Same look and timing as the red version, only the highlight colour changed: Inter Display
  ExtraBold, white #FFFFFF, highlighted words in sage green #A1B788 with a green glow,
  letter-spacing-in + slide-up + blur-to-sharp word entry, real motion blur, single line.

  THE GREEN: taken from the gym's floor mats (#424338 in the footage) and the Thunder Top Team
  logo (#1F2221). Copied 1:1 those colours are too dark to read on the black shirt (and vanish
  over the mats), so #A1B788 keeps their hue (the mats' olive-green, a little toward the logo's
  cooler green) and is only brighter, so it reads on the shirt and over the mats.

  This version has its own folder and file names, so it sits next to the red version and
  nothing of the red version is overwritten.


IMPORT
  1. Unpack so the paths are:
       C:\Titl_Prompt_Captions_Green\Titl_Prompt_Captions_Green.xml
       C:\Titl_Prompt_Captions_Green\Media\Titl_Prompt_Captions_Green_4K_ProRes4444_part1.mov
       C:\Titl_Prompt_Captions_Green\Media\Titl_Prompt_Captions_Green_4K_ProRes4444_part2.mov
       C:\Titl_Prompt_Captions_Green\Media\titl prompt.mp4      (your file)
     Then everything links by itself. If you put the folder somewhere else, Premiere asks for the
     files: click Locate and point it at the Media folder.
  2. Open your project and first do File > Save As under a new name. Your original stays untouched.
  3. File > Import > Titl_Prompt_Captions_Green.xml.
     You get a new sequence "Titl Prompt - Animated Captions (green)":
       V1  titl prompt.mp4 (picture)
       V2  Animated Captions - 36 clips, one per caption
       A1  titl prompt.mp4 (sound)
  4. File > Save. That is your .prproj.


PUTTING THE CAPTIONS OVER YOUR EDIT
  Option A (frame-exact): in the new sequence, delete the clip on V1/A1 and drag your own edit
  (the sequence) from the Project panel onto V1 at 00:00:00:00.
  Option B (paste into your sequence): in the caption sequence select all clips on V2, Ctrl+C.
  In your sequence target only V2, put the playhead on 00:00:00:20 (the first caption starts
  there) and press Ctrl+V. Check: "Ko hoće" starts at 00:00:00:20, "Ovo je brutalno" ends at the
  last frame.


EDITING IN PREMIERE
  Every caption is its own clip on V2, so per caption you can: move it in time, trim or extend it,
  delete it, and change Position / Scale / Opacity in Effect Controls (with your own keyframes).
  The animation travels with the clip.
  Text, font, colours and glow are part of the rendered layer: for those changes tell me the
  caption number and what to change, and I re-render.


IF SOMETHING LOOKS WRONG
  - Dark fringes around letters: select both .mov files in the Project panel, right-click > Modify >
    Interpret Footage > Alpha Channel: tick nothing (not Ignore, not Premultiplied). The files are
    straight alpha.
  - Slow playback in 4K: set Playback Resolution to 1/2 or 1/4. Export always uses full resolution.


CAPTION LIST (UPPER CASE = green highlight)
  CAP 01  00:00:00:20 - 00:00:00:35  Ko hoće
  CAP 02  00:00:00:39 - 00:00:01:00  da vidi
  CAP 03  00:00:01:02 - 00:00:01:25  PRAVO KLANJE
  CAP 04  00:00:01:29 - 00:00:02:12  za 500 EVRA
  CAP 05  00:00:02:14 - 00:00:02:33  neka dođe
  CAP 06  00:00:02:37 - 00:00:03:31  20. FEBRUARA
  CAP 07  00:00:03:35 - 00:00:03:44  ljudi
  CAP 08  00:00:03:46 - 00:00:04:22  Ja sam Aleksa
  CAP 09  00:00:04:26 - 00:00:04:45  Mišeljić
  CAP 10  00:00:04:49 - 00:00:05:19  i predstavljam
  CAP 11  00:00:05:23 - 00:00:06:10  THUNDER TOP TEAM
  CAP 12  00:00:06:14 - 00:00:06:31  Takmičim
  CAP 13  00:00:06:35 - 00:00:07:23  se u profesionalnoj
  CAP 14  00:00:07:27 - 00:00:08:00  kategoriji
  CAP 15  00:00:08:04 - 00:00:09:27  do 91 KILO
  CAP 16  00:00:09:43 - 00:00:10:11  CSS
  CAP 17  00:00:10:15 - 00:00:11:07  je GRAND PRIX
  CAP 18  00:00:11:11 - 00:00:11:40  takmičenje
  CAP 19  00:00:11:44 - 00:00:12:40  SUBMISSION ONLY
  CAP 20  00:00:12:44 - 00:00:13:16  round robin
  CAP 21  00:00:13:20 - 00:00:13:39  format
  CAP 22  00:00:13:43 - 00:00:14:20  znači imaš
  CAP 23  00:00:14:24 - 00:00:14:49  više borbi
  CAP 24  00:00:15:03 - 00:00:15:26  više prilike
  CAP 25  00:00:15:30 - 00:00:16:07  da pokažeš
  CAP 26  00:00:16:11 - 00:00:17:01  šta umeš
  CAP 27  00:00:17:21 - 00:00:18:02  Gledaoci ulaze
  CAP 28  00:00:18:06 - 00:00:19:01  BESPLATNO
  CAP 29  00:00:19:05 - 00:00:19:20  a prijave
  CAP 30  00:00:19:24 - 00:00:20:15  su na SMOOTHCOMP-U
  CAP 31  00:00:20:19 - 00:00:20:30  Vidimo
  CAP 32  00:00:20:34 - 00:00:21:41  se 20. FEBRUARA
  CAP 33  00:00:21:45 - 00:00:22:14  u hali
  CAP 34  00:00:22:18 - 00:00:22:46  Slodes
  CAP 35  00:00:23:00 - 00:00:23:31  Bam
  CAP 36  00:00:23:45 - 00:00:24:39  Ovo je BRUTALNO
