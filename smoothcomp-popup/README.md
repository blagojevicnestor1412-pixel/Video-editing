# Smoothcomp – cinematic pop-up animacija

Gotova animacija Smoothcomp ikonice za BJJ vlog. Sve je napravljeno kodom (vektorska rekonstrukcija ikonice, render, motion blur, glow i zvuk) i spremno je za direktno ubacivanje u Adobe Premiere Pro.

## Fajlovi (`out/`)

| Fajl | Šta je |
|---|---|
| `Smoothcomp_PopUp_ProRes4444_Alpha_2160x2160_25p.mov` | Glavni fajl: Apple ProRes 4444, pravi alpha kanal (16-bit), 2160 × 2160, 25 fps, 47 frejmova (1,88 s), Rec.709 |
| `Smoothcomp_PopUp_SFX_48k24.wav` | Zvučni efekti: 48 kHz / 24-bit stereo, iste dužine kao video (1,88 s) |
| `Smoothcomp_PopUp_PREVIEW.mp4` | Samo za pregled: animacija preko tamne i svetle podloge, sa zvukom (nije za montažu) |

## Ubacivanje u Premiere Pro

1. Importuj MOV i WAV (File > Import). Premiere sam prepoznaje alpha kanal, pa pozadina ostaje providna.
2. MOV stavi na **V2** (iznad snimka), a WAV na slobodnu audio traku ispod govora. **Oba klipa moraju da počinju na istom frejmu.** Možeš da ih selektuješ i povežeš (desni klik > Link) da se pomeraju zajedno.
3. **Sinhronizacija sa rečju „Smoothcomp“:** početak klipa stavi **6 frejmova pre** nego što počne reč „Smoothcomp“ (pre glasa „S“). Tada se ikonica raširi do punog udara (108 % + bass impact) tačno kad reč krene. Ako želiš da udar padne na naglašeni deo „SMOOTH-“, pomeri oba klipa još 2–3 frejma udesno.
4. Veličina: u Effect Controls > Motion > Scale.
   - 1080p sekvenca: oko **30–40 %** za centar kadra, **18–25 %** za ugao.
   - 4K sekvenca (3840 × 2160): oko **60–80 %** za centar.

   Ikonica je u fajlu široka 1000 px, a oko nje ima mesta za glow, pa se ništa ne odseca.
5. Blend mode ostavi na **Normal**. Glow je napravljen tako da izgleda ispravno u Normal modu i preko tamnog i preko svetlog snimka.
6. **Ne dodaji** motion blur ni glow u Premiere-u, već su ugrađeni u render.

Ako se ikad pojavi crna pozadina umesto providne: desni klik na klip u Project panelu > Modify > Interpret Footage > Alpha Channel. „Ignore Alpha Channel“ treba da bude isključeno, a „Invert Alpha Channel“ takođe. Fajl koristi *straight* (nepremultiplikovan) alpha.

## Tajming (25 fps)

| Frejm | Vreme | Šta se dešava |
|---|---|---|
| 00 | 0,00 s | Start: kreće whoosh, ikonica izranja iz centra (65 %) uz directional motion blur |
| 06 | 0,24 s | **Pun udar: 108 %**, bass impact, kratak puls svetlosti |
| 11 | 0,44 s | Smiruje se na 100 % (smooth overshoot, ease-out) |
| 12–39 | 0,48–1,56 s | Stabilan prikaz, blag breathing glow |
| 15–34 | 0,58–1,38 s | Light sweep prelazi preko ikonice (s leva na desno), uz diskretan shimmer koji prati sweep u stereo slici |
| 40 | 1,60 s | Kreće izlazak: mali „udah“ (101 %), zatim ubrzani scale-down |
| 46 | 1,84 s | Kraj: ikonica nestaje, svetlost se gasi poslednja |

## Zvuk

- **Soft whoosh** (0–0,3 s): filtrirani „vazduh“ koji raste prema udaru.
- **Bass impact** na 0,245 s: sub od 95 do 42 Hz, ispod osnovne frekvencije glasa, pa ne prekriva govor. Ima i blage harmonike da se čuje na telefonu.
- **Digitalni shimmer** (0,3–1,5 s): veoma tihe visoke iskre koje se kreću levo→desno zajedno sa light sweep-om.
- Nivo: peak −12 dBFS, oko −25 LUFS, što je otprilike 10 dB ispod tipičnog govora u vlogu (−14 LUFS). Po potrebi podesi Clip Gain za ±3 dB.

## Kako je napravljeno

- **Oblik:** ikonica je rekonstruisana kao precizan vektor (dva stroke-ovana zaobljena kvadrata) i fitovana na originalni fajl sa prosečnim odstupanjem od 0,5 %. Proporcije, debljine linija i radijusi uglova odgovaraju originalu, a ivice su oštre na 2160 px.
- **Motion blur:** pravi temporalni blur (180° shutter, centriran kao u After Effects-u), sa do 128 pod-frejmova po frejmu u brzim delovima.
- **Glow:** bloom na četiri nivoa (uski beli halo → široko hladnoplavo rasipanje), računat u linearnom svetlu.
- **Easing:** cubic-bezier krive kao keyframe influence u AE-u.

Ponovni render svih fajlova: `./build.sh` (Python 3 + numpy, scipy, opencv-python-headless; ffmpeg sa prores_ks). Parametri izgleda su u `src/render.py`, a tajming u `src/timing.py`.
