# PERSONAL PORTFOLIO – video editor & content creator

Vertikalni portfolio video, 28 s, 2160×3840, 30 fps, srpski (latinica).

**Finalni video:** `output/PERSONAL_PORTFOLIO_2160x3840_30fps.mp4`
**Premiere Pro:** `premiere/PERSONAL_PORTFOLIO.xml` + folder `premiere/media/`

## Otvaranje u Premiere Pro
1. File › Import › `premiere/PERSONAL_PORTFOLIO.xml`. Pojavljuje se sekvenca **PERSONAL PORTFOLIO** (2160×3840, 30 fps).
2. Ako Premiere pita za medije (Link Media), pokaži mu jedan fajl u `premiere/media/`. Ostale nalazi sam.

| Traka | Sadržaj |
|---|---|
| V1 – 3D ANIMACIJA | Blender render (scene 1–3 i 4–5) |
| V2 – VIDEO PLACEHOLDERI / DEMO | demonstracije: kolor korekcija, praćenje pokreta, promena brzine, maska (alfa) |
| V3 – TIPOGRAFIJA | svaka reč/natpis je zaseban klip sa alfa kanalom |
| V4 – TITULA | VIDEO EDITOR & CONTENT CREATOR |
| V5 – KONTAKT | placeholder za kontakt |
| A1 | voice-over: 5 isečaka tvog (očišćenog) snimka – pomeri ih po želji |
| A2 | muzika (originalna, sintetizovana – bez licenci trećih strana) |
| A3 | zvučni efekti |

Markeri na sekvenci označavaju scene i demonstracije.

## Ubacivanje tvojih pravih klipova
YouTube blokira preuzimanje videa sa servera na kom je ovo rađeno („Sign in to confirm you're not a bot“). Zato su kao materijal upotrebljeni **thumbnail-i sa kanala 10thplanetbelgrade**, dakle tvoji kadrovi, ali kao fotografije sa blagim pokretom kamere.

- **Najbrže, u Premiere-u:** na V2 zameni `V2_D1…D3` svojim klipovima (desni klik › Replace With Clip). Tekst na V3 ostaje.
- **Kroz skripte, da i 3D ekrani i demonstracije koriste pravi video:** stavi `assets/clips/clip_01.mp4 … clip_08.mp4` (vidi `assets/clips/clips.json` za raspored), pa pokreni ponovo `make_demos.py` i `finish.py`.

## Promena imena / titule / kontakta
Izmeni `scripts/config.py` (`NAME`, `TITLE`, `CONTACT_1`, `CONTACT_2`), zatim pokreni:

```bash
cd scripts && python3 make_typo.py T12_IME T13_TITULA T14_KONTAKT && python3 finish.py
```

## Struktura i redosled
```bash
cd scripts
python3 make_clips.py        # placeholder kadrovi iz thumbnail-a
python3 make_textures.py     # graded/flat verzije, pravi skopovi, talasni oblik VO
blender -b -P build_portfolio.py                                   # -> build/portfolio.blend (3D)
blender -b ../build/portfolio.blend -P render.py -- 100 10 ../build/frames all
python3 make_typo.py         # V3–V5 tipografija (ProRes 4444 alfa)
python3 make_demos.py        # V2 demonstracije
python3 make_audio.py        # VO montaža, muzika, efekti, miks −14 LUFS
python3 finish.py            # mediji za Premiere + XML + finalni MP4
```

## Scene (30 fps)
| Vreme | Scena |
|---|---|
| 0:00–5:10 | 3D kinetička tipografija VIDEO / EDITING, laser i udar u prvoj sekundi, kamera prolazi kroz slovo „O“ („bolje je da ti pokažem“) |
| 5:10–10:10 | BJJ tatami, bullet-time bacanje preko ramena (likovi bez lica), 16 GODINA / DISCIPLINA / KREATIVNOST; tatami se smanjuje i postaje slika u monitoru |
| 10:00–13:15 | 3D montažni prostor: timeline, keyframe-ovi, pravi skopovi, Reels kartice, cinematic panel, ulazak u monitor |
| 13:15–18:16 | demonstracije: kolor korekcija PRE/POSLE, praćenje pokreta, promena brzine, maska koja otkriva 3D |
| 18:00–25:00 | razbacani klipovi se okreću i slažu u jednu sliku: UMETNOST PRIČANJA PRIČE; priča se sažima u liniju svetla |
| 25:00–28:00 | linija svetla postaje horizont: ime, titula, kontakt |

## Ograničenja
- **Premiere Pro** ne postoji na serveru, a nema ni MCP konekcije ka njemu. Zato je projekat isporučen kao FCP7 XML, koji Premiere uvozi kao sekvencu. Efekti su već „upečeni“ u klipove. Tekst je slika sa alfa kanalom, ne Essential Graphics, pa se menja kroz `config.py`.
- **After Effects** nije dostupan. Sva animacija je urađena u Blenderu (3D) i Pythonu (2D).
- **3D render:** 3D je renderovan u 1080×1920 (EEVEE, CPU) i skaliran na 2160×3840. Render u punoj 4K rezoluciji na CPU-u trajao bi oko 12 h. Sva tipografija i demonstracije su urađene direktno u 4K.
- **Glas:** originalni snimak je 16 kHz (telefon). Očišćen je (filter niskih frekvencija, uklanjanje šuma, EQ, kompresija), ali ne može zvučati kao studijski mikrofon.
- **Ime:** „NESTOR BLAGOJEVIĆ“ je preuzeto iz naziva GitHub naloga. Proveri ga i po potrebi promeni u `config.py`.
