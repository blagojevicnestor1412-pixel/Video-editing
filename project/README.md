# KupiMotor – 3D reklama (9:16, 30 s, 30 fps)

Kompletna produkcija u Blenderu (EEVEE) + Python + FFmpeg. Sve je proceduralno:
scena, modeli, animacija, kamere, svetla, muzika i zvučni efekti nastaju iz skripti,
pa nema materijala trećih strana sa nejasnom licencom.

## Struktura
| Putanja | Šta je |
|---|---|
| `scripts/build_scene.py` | gradi `build/kupimotor.blend` (garaža, hero motor, salon sa 44 motora/kvada i 42 kacige, telefon, završna kartica, kamere, animacija, color grade) |
| `scripts/make_audio.py` | muzika (120 BPM, D-mol), SFX (motor, mehanika, udari, riseri, UI) i naracija → `build/audio/mix.wav` |
| `scripts/captions.ass` | titlovi naracije (Montserrat) |
| `scripts/render_anim.py` | render frejmova (može da nastavi posle prekida) |
| `scripts/finish.sh` | frejmovi + zvuk + titlovi → `output/KupiMotor_9x16_30s.mp4` (H.264, AAC, −14 LUFS) |
| `scripts/make_placeholders.py` | privremene, jasno označene zamene dok ne stignu originalni materijali |
| `assets/` | **ovde idu originalni materijali** (vidi ispod) |

## Originalni materijali (obavezno pre finalne verzije)
- `assets/logo/logo.png` – originalni KupiMotor logo, PNG sa providnom pozadinom (≥1400 px širine)
- `assets/app/01.png`, `02.png`, `03.png` – originalni ekrani aplikacije (portret, npr. 1170×2532); smenjuju se na 22.0 s, 23.5 s i 24.8 s
- `assets/badges/1_appstore.png`, `2_googleplay.png` – **zvanični** bedževi (Apple Marketing Resources / Google Play badge generator), PNG
- `assets/voice/line1.wav`, `line2.wav` – snimljena naracija (opciono; inače se koristi privremeni TTS samo kao vodič za tajming)

Kada ubaciš fajlove, ponovo pokreni build + render (ispod). Ništa u kodu ne treba menjati.

## Pokretanje (Linux/Windows, Blender 4.0+)
```bash
python3 scripts/make_placeholders.py
blender -b --factory-startup -P scripts/build_scene.py
python3 scripts/make_audio.py
blender -b build/kupimotor.blend -P scripts/render_anim.py -- 100 8 1 build/frames
scripts/finish.sh build/frames output/KupiMotor_9x16_30s.mp4
```
Na računaru sa GPU-om render traje nekoliko minuta. U cloud kontejneru (samo CPU) traje ~7 h.
Za jaču sliku: povećaj uzorke (`8` → `32`) ili u `build_scene.py` stavi `r.engine = "CYCLES"`.

## Režija (frejmovi @30 fps)
| Vreme | Frejmovi | Kadar |
|---|---|---|
| 0–4 s | 1–120 | mračna garaža, far se pali, makro kamera preko detalja; naracija 1 |
| 4–10 s | 121–300 | udar na 4.0 s: paneli zidova i plafona eksplodiraju napolje, kran-kamera otkriva salon koji se pali u talasima na bit |
| 10–16 s | 301–480 | 3 reza na bit: sport red, adventure + kvadovi, kacige |
| 16–22 s | 481–660 | nadgled → telefon uleće, ceo salon se usisava u ekran (20.0 s), flash, UI aplikacije |
| 22–26 s | 661–780 | hero telefon, smena ekrana; naracija 2 |
| 26–30 s | 781–900 | logo + sweep odsjaj, „Ceo moto svet u tvom džepu.“, „Preuzmi KupiMotor.“, bedževi |
