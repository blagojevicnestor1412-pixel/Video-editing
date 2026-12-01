"""1) pakuje medije za Premiere (premiere/media)  2) pravi FCP7 XML sa sekvencom "PERSONAL PORTFOLIO"
3) sklapa finalni MP4 2160x3840 30 fps (isti raspored kao u XML-u).
python3 finish.py [media] [xml] [final]   (bez argumenata: sve)"""
import os, sys, json, subprocess
from xml.sax.saxutils import escape
from config import *

PR = os.path.join(ROOT, "premiere"); MED = os.path.join(PR, "media")
os.makedirs(MED, exist_ok=True)
FR = B("frames")
steps = set(sys.argv[1:]) or {"media", "xml", "final"}

def run(cmd):
    print(" ".join(cmd[:8]), "...", flush=True); subprocess.run(cmd, check=True)

typo = json.load(open(B("layers_typo.json"))); demos = json.load(open(B("layers_demos.json")))
def _avail(a, b):   # skrati opseg na frejmove koji su stvarno renderovani (render prekinut)
    e = a
    while e < b and os.path.exists(os.path.join(FR, "f_%04d.png" % e)): e += 1
    return e
RR = [(a, _avail(a, b)) for a, b in RENDER_RANGES]
V1 = [dict(track="V1", start=RR[0][0], end=RR[0][1], name="V1_3D_S1-S3", src=RENDER_RANGES[0][0],
           desc="3D: VIDEO EDITING -> BJJ -> montazni prostor"),
      dict(track="V1", start=RR[1][0], end=RR[1][1], name="V1_3D_S4-S5", src=RR[1][0],
           desc="3D: klipovi -> prica -> linija svetla")]
UPS = "scale=%d:%d:flags=lanczos,unsharp=5:5:0.45:5:5:0.0" % (W, H)

# ------------------------------------------------------------------ 1) mediji
items = []   # (track, start, end, media_file, in, desc, alpha)
for v in V1:
    out = os.path.join(MED, v["name"] + ".mp4")
    if "media" in steps:
        run(["ffmpeg", "-y", "-v", "error", "-framerate", str(FPS), "-start_number", str(v["src"]), "-i",
             os.path.join(FR, "f_%04d.png"), "-frames:v", str(v["end"] - v["start"]), "-vf", UPS + ",format=yuv420p",
             "-c:v", "libx264", "-preset", "slow", "-crf", "15", "-profile:v", "high", "-r", str(FPS), out])
    items.append(dict(track="V1", start=v["start"], end=v["end"], file=out, desc=v["desc"], alpha=False))
for c in demos + typo:
    src = os.path.join(ROOT, c["file"]); base = os.path.splitext(os.path.basename(src))[0]
    alpha = not (c["track"] == "V2" and not base.startswith("D4"))
    out = os.path.join(MED, ("%s_%s" % (c["track"], base)) + (".mov" if alpha else ".mp4"))
    if "media" in steps:
        if alpha:   # PNG u MOV: alfa kanal, mali fajlovi za tekst
            run(["ffmpeg", "-y", "-v", "error", "-i", src, "-c:v", "png", "-pix_fmt", "rgba", out])
        else:
            run(["ffmpeg", "-y", "-v", "error", "-i", src, "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "slow",
                 "-crf", "15", out])
    items.append(dict(track=c["track"], start=c["start"], end=c["end"], file=out, desc=c["desc"], alpha=alpha))
AUD = B("audio")
if "media" in steps:
    for n in ("vo_clean", "music", "sfx"):
        run(["ffmpeg", "-y", "-v", "error", "-i", os.path.join(AUD, n + ".wav"), "-c:a", "pcm_s24le", os.path.join(MED, n + ".wav")])
json.dump(items, open(os.path.join(PR, "edit_list.json"), "w"), indent=1, ensure_ascii=False)

# ------------------------------------------------------------------ 2) XML (Final Cut Pro 7 XML / xmeml v4)
def rate(): return "<rate><timebase>%d</timebase><ntsc>FALSE</ntsc></rate>" % FPS
fid = {}
def file_el(path, dur, kind, alpha=False, ch=2):
    rel = os.path.relpath(path, PR)
    if path in fid:
        return '<file id="%s"/>' % fid[path]
    fid[path] = "file-%d" % (len(fid) + 1)
    url = "file://localhost/" + rel.replace(os.sep, "/")
    if kind == "video":
        media = ("<media><video><samplecharacteristics>%s<width>%d</width><height>%d</height>"
                 "<anamorphic>FALSE</anamorphic><pixelaspectratio>square</pixelaspectratio><fielddominance>none</fielddominance>"
                 "</samplecharacteristics></video></media>") % (rate(), W, H)
    else:
        media = ("<media><audio><samplecharacteristics><depth>24</depth><samplerate>48000</samplerate></samplecharacteristics>"
                 "<channelcount>%d</channelcount></audio></media>") % ch
    return ('<file id="%s"><name>%s</name><pathurl>%s</pathurl>%s<duration>%d</duration>%s</file>'
            % (fid[path], escape(os.path.basename(path)), escape(url), rate(), dur, media))

def clipitem(cid, name, start, end, inp, path, fdur, kind, desc=""):
    return ('<clipitem id="%s"><name>%s</name><enabled>TRUE</enabled><duration>%d</duration>%s<start>%d</start><end>%d</end>'
            '<in>%d</in><out>%d</out>%s%s</clipitem>'
            % (cid, escape(name), fdur, rate(), start, end, inp, inp + (end - start), file_el(path, fdur, kind),
               ("<comments><mastercomment1>%s</mastercomment1></comments>" % escape(desc)) if desc else ""))

if "xml" in steps:
    vtracks = {}
    for i, it in enumerate(items):
        vtracks.setdefault(it["track"], []).append(
            clipitem("v%d" % i, os.path.splitext(os.path.basename(it["file"]))[0], it["start"], it["end"], 0, it["file"],
                     it["end"] - it["start"], "video", it["desc"]))
    TRACK_NAMES = {"V1": "3D ANIMACIJA", "V2": "VIDEO PLACEHOLDERI / DEMO", "V3": "TIPOGRAFIJA", "V4": "TITULA", "V5": "KONTAKT"}
    vxml = ""
    for tn in ("V1", "V2", "V3", "V4", "V5"):
        vxml += "<track><!-- %s -->%s<enabled>TRUE</enabled><locked>FALSE</locked></track>" % (TRACK_NAMES[tn], "".join(vtracks.get(tn, [])))
    # A1: VO kao 5 isecaka originalnog (ociscenog) snimka -> sinhronizacija se lako pomera
    vo_path = os.path.join(MED, "vo_clean.wav")
    vo_dur = int(float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", vo_path],
                                      capture_output=True, text=True).stdout) * FPS)
    a1 = ""
    for i, (rs, re_, ts) in enumerate(VO_SEGS):
        st = int(round(ts * FPS)); ln = int(round((re_ - rs) * FPS))
        a1 += clipitem("a1_%d" % i, "VO_%d" % (i + 1), st, st + ln, int(round(rs * FPS)), vo_path, vo_dur, "audio",
                       "Voice-over segment %d" % (i + 1))
    a2 = clipitem("a2", "MUZIKA", 0, NF, 0, os.path.join(MED, "music.wav"), NF, "audio", "Originalna muzika (sinteza)")
    a3 = clipitem("a3", "ZVUCNI_EFEKTI", 0, NF, 0, os.path.join(MED, "sfx.wav"), NF, "audio", "Zvucni efekti")
    axml = "".join("<track>%s<enabled>TRUE</enabled><locked>FALSE</locked></track>" % c for c in (a1, a2, a3))
    markers = "".join("<marker><name>%s</name><comment></comment><in>%d</in><out>-1</out></marker>" % (n, fr)
                      for n, fr in (("S1 VIDEO EDITING", 0), ("S2 JIU-JITSU", S2[0]), ("S3 MONTAZNI PROSTOR", 300),
                                    ("DEMO KOLOR", DEMO["grade"][0]), ("DEMO PRACENJE", DEMO["track"][0]),
                                    ("DEMO BRZINA", DEMO["speed"][0]), ("DEMO MASKA", DEMO["mask"][0]),
                                    ("S4 PRICA", S4[0]), ("S5 TEK POCETAK", S5[0])))
    xml = ('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE xmeml>\n<xmeml version="4"><project><name>PERSONAL PORTFOLIO</name>'
           '<children><sequence id="sequence-1"><name>PERSONAL PORTFOLIO</name><duration>%d</duration>%s'
           '<timecode>%s<string>00:00:00:00</string><frame>0</frame><displayformat>NDF</displayformat></timecode>%s'
           '<media><video><format><samplecharacteristics>%s<width>%d</width><height>%d</height><anamorphic>FALSE</anamorphic>'
           '<pixelaspectratio>square</pixelaspectratio><fielddominance>none</fielddominance><colordepth>24</colordepth>'
           '</samplecharacteristics></format>%s</video><audio><numOutputChannels>2</numOutputChannels>'
           '<format><samplecharacteristics><depth>24</depth><samplerate>48000</samplerate></samplecharacteristics></format>%s'
           '</audio></media></sequence></children></project></xmeml>\n'
           % (NF, rate(), rate(), markers, rate(), W, H, vxml, axml))
    open(os.path.join(PR, "PERSONAL_PORTFOLIO.xml"), "w").write(xml)
    import xml.dom.minidom
    xml.dom.minidom.parse(os.path.join(PR, "PERSONAL_PORTFOLIO.xml"))
    print("XML ok")

# ------------------------------------------------------------------ 3) finalni MP4
if "final" in steps:
    os.makedirs(os.path.join(ROOT, "output"), exist_ok=True)
    out = os.path.join(ROOT, "output", "PERSONAL_PORTFOLIO_2160x3840_30fps.mp4")
    ins = ["-f", "lavfi", "-i", "color=c=black:s=%dx%d:r=%d:d=%.3f" % (W, H, FPS, DUR)]
    graph = []; last = "[0:v]"; k = 1
    order = sorted(items, key=lambda it: ("V1", "V2", "V3", "V4", "V5").index(it["track"]))
    for it in order:
        if it["track"] == "V1":
            v = V1[0] if it["start"] == V1[0]["start"] else V1[1]
            ins += ["-framerate", str(FPS), "-start_number", str(v["src"]), "-i", os.path.join(FR, "f_%04d.png")]
            graph.append("[%d:v]trim=end_frame=%d,%s,format=rgba,setpts=PTS-STARTPTS+%d/(%d*TB)[s%d]"
                         % (k, it["end"] - it["start"], UPS, it["start"], FPS, k))
        else:
            src = [c for c in demos + typo if os.path.splitext(os.path.basename(c["file"]))[0] in it["file"]][0]
            ins += ["-i", os.path.join(ROOT, src["file"])]
            graph.append("[%d:v]format=rgba,setpts=PTS-STARTPTS+%d/(%d*TB)[s%d]" % (k, it["start"], FPS, k))
        graph.append("%s[s%d]overlay=eof_action=pass:format=auto[o%d]" % (last, k, k)); last = "[o%d]" % k; k += 1
    graph.append("%sformat=yuv420p[vout]" % last)
    ins += ["-i", os.path.join(AUD, "mix_norm.wav")]
    run(["ffmpeg", "-y", "-v", "error", "-stats"] + ins + ["-filter_complex", ";".join(graph), "-map", "[vout]", "-map", "%d:a" % k,
         "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-profile:v", "high", "-level", "5.2", "-pix_fmt", "yuv420p",
         "-r", str(FPS), "-c:a", "aac", "-b:a", "320k", "-t", "%.3f" % DUR, "-movflags", "+faststart", out])
    print(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,width,height,r_frame_rate:format=duration,size",
                          "-of", "compact", out], capture_output=True, text=True).stdout)
