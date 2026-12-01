# KupiMotor — „MA, SAMO GLEDAM.“ (9:16, 1080×1920, 60 fps, 34,2 s)

## Isporuka
| Fajl | Opis |
|---|---|
| `KupiMotor_MaSamoGledam_9x16_60fps.mp4` | Finalni spot: H.264 High, CRF 16, AAC 320 kbps, −14 LUFS / −1 dBTP |
| `KupiMotor_premiere_timeline.xml` | Premiere Pro sekvenca 1080×1920 @ 60p: V1 slika, A1 VO, A2 muzika, A3 SFX, markeri na svaku VO repliku |
| `../project/stems/voiceover.wav` | Čist VO, postavljen na timeline (počinje na 0,40 s) |
| `../project/stems/music.wav` | Originalna muzika (sintetizovana u ovom projektu) |
| `../project/stems/sfx.wav` | Originalni zvučni efekti (sintetizovani u ovom projektu) |
| `../project/stems/mix.wav` | Finalni miks |
| `../project/*.py` | Izvorni projekat: `timing.py` (sav tajming), `engine.py` (3D engine), `scenes.py` (scene), `audio.py` (muzika/SFX) |
| `../assets/` | Organizovani izvorni materijali (brand, ui, appstore, fonts, raw) |

Ponovni render: `cd project && python3 scenes.py 0 2052 out.mp4`; zvuk: `python3 audio.py`.

## VO cue sheet (vreme na timeline-u)
| Vreme | Replika |
|---|---|
| 0,40 | Ma, samo gledam. |
| 2,94 | Tako uvek počinje. |
| 5,59 | Pet minuta kasnije već znaš cenu sledećeg motora, |
| 9,34 | koliko ima kilometara i kome ćeš prvo da pošalješ oglas. |
| 14,23 | A kad odlučiš da prodaš svoj? |
| 17,23 | Samo izdiktiraš opis, a AI ti pomogne da sastaviš oglas. |
| 22,19 | Motori, kvadovi, oprema i servisi. Sve na jednom mestu. |
| 27,40 | KupiMotor. Preuzmi aplikaciju. |
| 30,76 | Znamo da ćeš samo da gledaš. |

## Izvori materijala i licence
| Materijal | Izvor | Prava |
|---|---|---|
| Logo KupiMotor | priloženi fajl = `Logo/kupi-motor-logo-1-plavobeli.png` sa zvaničnog Drive-a | vlasništvo KupiMotor |
| Brand boje #0089FF / #000000 | `Logo/kupi motor color code.pdf` (Drive) | vlasništvo KupiMotor |
| Ekrani aplikacije (feed, ATV/Quad, oprema, usluge, oglas za motocikl, omiljeni) | zvanični App Store screenshotovi (id6814258909, 10 kom.) | vlasništvo KupiMotor |
| Oglasi (Ducati Multistrada V4 22.800 EUR / 6.700 km; BMW R 1250 GS 22.500 EUR / 18.000 km; Yamaha Tmax 560 Tech 22.560 EUR; Triumph Speed Four 4.800 EUR; SYM JET 14 EVO 200 2.990 EUR) | isečeni iz App Store screenshotova, bez izmena | vlasništvo KupiMotor / oglašivača |
| Diktiranje, „Poboljšajte opis uz AI“, „AI predlog opisa“, red za deljenje (Viber/WhatsApp/link) | zvanični snimci ekrana sa Drive-a (`Objavljivanje-16-9.mp4`, `postavljanjeOglasa.mp4`) | vlasništvo KupiMotor |
| „Download on the App Store“ bedž | developer.apple.com (zvanični bedž) | Apple Marketing Guidelines |
| „Get it on Google Play“ bedž | play.google.com/intl/en_us/badges | Google Play Brand Guidelines |
| Font Unbounded | Google Fonts (github.com/google/fonts) | SIL OFL 1.1 — komercijalno dozvoljeno |
| Font Inter Display | sistemski (rsms/inter) | SIL OFL 1.1 — komercijalno dozvoljeno |
| Muzika i SFX (uklj. zvuk motora) | sintetizovano u ovom projektu (`audio.py`), bez tuđih semplova | originalno delo, nema licenci trećih lica |
| Voiceover | ElevenLabs engine preko Higgsfield-a (`text2speech_v2`, glas „Marcus“), job 36a34c51-b5d7-4ecb-a0b5-78d1ef9b0317 | **PROVERITI pre plaćene kampanje** — vidi napomenu |

### ⚠️ Napomena o glasu
VO je generisan sa Higgsfield naloga na **besplatnom planu**. Komercijalna prava za AI glas zavise od uslova Higgsfield-a i ElevenLabs-a za taj plan. Pre plaćene kampanje i takmičenja proverite da plan dozvoljava komercijalnu upotrebu, ili generišite isti tekst na plaćenom planu (ElevenLabs Starter+ uključuje komercijalnu licencu). Timeline je pripremljen tako da se novi VO samo zameni na A1.

### Napomene
- Tekst titlova prati odobreni scenario („A kad odlučiš…“); glas izgovara „A kada odlučiš…“.
- Ništa u spotu nije izmišljeno: svi UI elementi, oglasi, cene i kilometraže su iz zvaničnih materijala. Animirane oznake („22.800 EUR“, „6.700 km“, „POSLATO“) su reklamna grafika, ne UI aplikacije.
- Izgovor glasa proveren je automatski (Whisper transkripcija, 12% WER, uglavnom razdvajanje reči); obavezno ga preslušajte pre slanja.

---

# v2 — BRZA VERZIJA (22,0 s, 60 fps, 140 BPM)

| Fajl | Opis |
|---|---|
| `KupiMotor_v2_FAST_9x16_60fps.mp4` | Finalni brzi spot, 1080×1920, 60 fps, −14 LUFS / −1 dBTP |
| `KupiMotor_v2_premiere_timeline.xml` | Premiere sekvenca: V1 slika, A1 VO, A2 muzika, A3 SFX, marker na **svaku izgovorenu reč** |
| `../v2/stems/voiceover.wav · music.wav · sfx.wav · mix.wav` | Odvojeni stemovi |
| `../v2/scenes_v2.py · audio_v2.py · vo_build.py · vo_cues.json` | Izvorni projekat v2 (koristi isti engine i asete iz `../project`, `../assets`) |

Ponovni render: `cd v2 && python3 vo_build.py && python3 audio_v2.py && python3 scenes_v2.py 0 1320 out.mp4`

**VO v2** (ElevenLabs engine preko Higgsfield-a, glas „Marcus“, job 8a0fa70f-b4eb-410e-b130-de60be565041), postavljen na beat grid od 140 BPM:
„Ma, samo gledam. A već biraš sledeći motor. Kupuješ? Prodaješ? Izdiktiraj opis, a AI ti pomogne da napraviš oglas. Motori. Kvadovi. Oprema. Servisi. Ceo moto svet. Jedna aplikacija. KupiMotor. Preuzmi odmah.“
Reči „Motori / Kvadovi / Oprema / Servisi“ i „KupiMotor“ pomerene su ≤0,07 s da padnu tačno na udarac.

| Vreme | Šta se dešava |
|---|---|
| 0,25–1,5 | „MA, / SAMO / GLEDAM.“: 3D slam na svaku reč, udar + svetlo + shake; telefon uleće uz whip |
| 1,6–5,6 | Pravi oglasi izleću iz ekrana u spiralu (speed ramp); na „motor.“ Ducati 22.800 EUR / 6.700 km; „KUPUJEŠ?“ flip na BMW R 1250 GS; „PRODAJEŠ?“ telefon se okreće na formu |
| 5,8–9,6 | „IZDIKTIRAJ / OPIS“: pravi ekran diktiranja, talas od pravog glasa, reči uleću; ogroman 3D „AI“; Kapović→Akrapovič, dijete→dete; pravi AI predlog |
| 9,9–13,1 | Whip-pan na svaki udarac: MOTORI · KVADOVI · OPREMA · SERVISI + prave kartice i pločice iz aplikacije |
| 13,4–16,1 | „CEO MOTO SVET.“ orbita svih elemenata → „JEDNA APLIKACIJA.“ implozija u jedan telefon + blic |
| 16,3–22,0 | Logo (originalni) se sklapa, „PREUZMI KUPIMOTOR“, App Store / Google Play; ekrani aplikacije se smenjuju na svaki takt |

Ista napomena o licenci glasa važi i za v2 (Higgsfield besplatan plan, proveriti pre plaćene kampanje).

---

# v4 — „VOŽNJA KROZ APLIKACIJU“ (23,46 s, 60 fps, 3D Blender)

Potpuno nov koncept animacije, iste grafike kao v3 i isti zvuk (VO, muzika, SFX iz `../v3/stems/`). Kamera vozi niz noćni put kroz jedan neprekinuti 3D svet.

| Fajl | Opis |
|---|---|
| `KupiMotor_v4_VOZNJA_9x16_60fps.mp4` | Master, H.264 CRF 15, AAC 320 kbps (nije u gitu, ~360 MB) |
| `KupiMotor_v4_VOZNJA_9x16_60fps_web.mp4` | Lakša kopija za slanje/pregled, CRF 21 (~18 MB) |
| `scene_stills_v4/` | 13 ključnih kadrova |
| `../v4/ride.py` | Ceo 3D projekat (scena, kamera, animacija, materijali) |
| `../v4/finish.sh` | Spajanje frejmova sa zvukom (vinjeta, grain, fade-in) |
| `../v4/tex/`, `../v4/env.json` | Teksture (UI, oglasi, logo, bedževi) i envelopa glasa za talas |

Ponovni render (Blender 4.2, EEVEE): `cd v4 && xvfb-run -a blender -b -P ride.py -- 0 1408 8 && ./finish.sh`

| Vreme | Šta se dešava |
|---|---|
| 0–2 | „MA, / SAMO / GLEDAM.“ ispisano na asfaltu, kamera se spušta na put |
| 2–4 | Billboard aleja pravih oglasa; Ducati se okreće na „motor“ i pada |
| 4–6 | Promena traka: BMW + „KUPUJEŠ?“, telefon sa formom + „PRODAJEŠ?“ |
| 6–10 | Put postaje talas glasa; „IZDIKTIRAJ OPIS“, ogromno 3D „AI“, telefon sa AI predlogom |
| 10–14 | Četiri kapije-telefona: MOTORI · KVADOVI · OPREMA · SERVISI |
| 14–17,8 | Kamera se diže iznad mozaika ekrana: „CEO MOTO SVET.“ → „JEDNA APLIKACIJA.“ |
| 17,8–23,5 | Blic, originalni logo, „PREUZMI KUPIMOTOR“, App Store / Google Play, ekrani se smenjuju na takt |

**VO v4/v3:** ElevenLabs engine preko Higgsfield-a, glas „Gideon“, job 489e2c9c-c0a7-48f4-bf15-7c2676288180. Važi ista napomena o licenci glasa (proveriti plan pre plaćene kampanje).
