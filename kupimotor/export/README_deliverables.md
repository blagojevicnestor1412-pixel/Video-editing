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
