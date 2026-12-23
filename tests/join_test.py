# Merge, end to end: the real HookNexa (--merge-now, the page's own code) with the real ffmpeg and qpdf, on files made here.
# Every result is measured from outside the app: picture packets, frame counts, a flash and a beep in every clip (is the
# sound still with the picture at every join?), sound samples, PDF pages compared picture by picture, links, bookmarks,
# forms; the originals stay byte for byte; nothing is left behind after a failure, Cancel or a kill.
# Run: FFMPEG_DIR=... QPDF_DIR=... xvfb-run -a python3 tests/join_test.py [part of a section's name]   (after tests/build-mono.sh)
import glob, hashlib, json, math, os, random, re, shutil, signal, subprocess, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pikepdf
from PIL import Image, ImageDraw
from reportlab.pdfgen import canvas
from e2e import EXE, HOME, CFG, FFMPEG, FFPROBE, settings, app_env

W = os.path.join(tempfile.gettempdir(), "hooknexa-join")
ONLY = sys.argv[1] if len(sys.argv) > 1 else ""
fails = 0
def ok(name, cond, extra=""):
    global fails
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "   " + str(extra)[:900]), flush=True); fails += not cond
def section(name):
    if ONLY and ONLY not in name: return False
    print("---- " + name, flush=True); return True

def ff(*a): subprocess.run([FFMPEG, "-hide_banner", "-loglevel", "error", "-y"] + [str(x) for x in a], check=True)
def raw(*a): return subprocess.run([FFMPEG, "-hide_banner", "-loglevel", "error"] + [str(x) for x in a], capture_output=True).stdout
def probe(f): return json.loads(subprocess.run([FFPROBE, "-v", "error", "-show_streams", "-show_format", "-of", "json", "file:" + f], capture_output=True, text=True).stdout or "{}")
def stream(f, kind): return next((s for s in probe(f).get("streams", []) if s["codec_type"] == kind), {})
def dur(f): return float(probe(f).get("format", {}).get("duration", 0))
def sha(f): return hashlib.sha256(open(f, "rb").read()).hexdigest()
def folder(name):
    d = os.path.join(W, name); os.makedirs(d); return d

LOG = os.path.join(CFG, "hooknexa.log")
def merge(*files, timeout=600, lang="en", extra=(), exe=None):
    """--merge-now with these files in this order; returns (new files in the first one's folder, what the log says, seconds)"""
    home = os.path.dirname(files[0]); had = set(os.listdir(home)); before = {f: sha(f) for f in set(files) if os.path.exists(f)}
    if os.path.exists(LOG): os.remove(LOG)
    t0 = time.time()
    subprocess.run(["mono", exe or EXE, "--portable", "--background", "--lang", lang] + list(extra) + ["--merge-now", "--"] + list(files), env=app_env(), timeout=timeout, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    took = time.time() - t0
    log = open(LOG, encoding="utf-8-sig", errors="replace").read() if os.path.exists(LOG) else ""
    new = sorted(set(os.listdir(home)) - had)
    if lang == "en" and re.search(r'": [a-z]', shown(log)): ok("a reason after a file's name starts like a sentence", False, shown(log))
    if any(sha(f) != h for f, h in before.items() if os.path.exists(f)): ok("the originals stay byte for byte", False, files)
    return [os.path.join(home, n) for n in new], log, took

def shown(log):
    """the line the window showed at the end (the app logs it)"""
    return next((l.split("shown: ", 1)[1] for l in log.splitlines() if "shown: " in l), "")
def told(log):
    """what the page said before the start"""
    return next((l.split("plan: ", 1)[1] for l in log.splitlines() if "plan: " in l), "")

# ---- clips with a flash and a beep that start at the same moment (0.5 s in)
def clip(path, d, size="320x240", fps=30, flash=0.5, v=("-c:v", "libx264", "-pix_fmt", "yuv420p"), a=("-c:a", "aac"), rate=44100, ch=1, adur=None, vf="", freq=1000):
    n = max(1, round(d * eval(str(fps).replace("/", "*1.0/")))); real = n / eval(str(fps).replace("/", "*1.0/"))
    i = ["-f", "lavfi", "-i", "color=c=0x203040:s=%s:r=%s:d=%.6f,drawbox=c=white:t=fill:enable='between(t,%.3f,%.3f)'%s" % (size, fps, real + 1, flash - 0.001, flash + 0.099, "," + vf if vf else "")]
    if a: i += ["-f", "lavfi", "-i", "sine=%d:r=%d:d=%.6f,volume='between(t,%.3f,%.3f)*4':eval=frame,aformat=channel_layouts=%s" % (freq, rate, adur or real, flash, flash + 0.1, {1: "mono", 2: "stereo", 6: "5.1"}[ch])]
    ff(*i, "-frames:v", n, *v, *(a or ()), path)
    return real
def length(f):
    """how long a clip plays, from its own streams: its picture, or its sound when that goes on for more than 0.1 s"""
    e = {}
    for s in probe(f)["streams"]:
        g = s.get("tags", {}).get("DURATION")
        e[s["codec_type"]] = float(s["start_time"]) + float(s["duration"]) if "duration" in s else sum(float(x) * k for x, k in zip(g.split(":"), (3600, 60, 1)))
    return e["audio"] if e.get("audio", 0) > e["video"] + 0.1 else e["video"]
def flashes(f):
    y = np.frombuffer(raw("-i", f, "-map", "0:v:0", "-vf", "scale=16:16:flags=area,format=gray", "-fps_mode", "passthrough", "-f", "rawvideo", "-"), np.uint8).reshape(-1, 256)
    t = [float(x) for x in subprocess.run([FFPROBE, "-v", "error", "-select_streams", "v:0", "-show_entries", "frame=pts_time", "-of", "csv=p=0", f], capture_output=True, text=True).stdout.replace(",", " ").split()]
    y = np.percentile(y, 82, axis=1); on = y > 140
    return [t[i] for i in range(len(on)) if on[i] and (i == 0 or not on[i - 1])], len(t)
def beeps(f, *flt):
    x = np.abs(np.frombuffer(raw("-i", f, "-map", "0:a:0", *flt, "-ac", 1, "-ar", 48000, "-f", "f32le", "-"), np.float32))
    e = np.convolve(x, np.ones(48) / 48, "same") > 0.03
    r = []
    for i in np.flatnonzero(e[1:] & ~e[:-1]) / 48000:
        if not r or i - r[-1] > 0.3: r.append(i)
    return r
def sync(name, f, want, tol=0.030):
    """every flash and every beep where the clips' lengths say; the sound with the picture at every join, also by plain sample count"""
    v, n = flashes(f)
    a = beeps(f, "-af", "aresample=async=1:first_pts=0"); b = beeps(f)   # b: a player that ignores time stamps
    if not (len(v) == len(want[0]) and len(a) == len(want[1]) and len(b) == len(want[1])): ok(name, False, ("flashes", len(v), len(want[0]), "beeps", len(a), len(b), len(want[1]), v[:9], a[:9])); return
    dv = max(abs(x - y) for x, y in zip(v, want[0])); da = max(abs(x - y) for x, y in zip(a, want[1])); dbx = max(abs(x - y) for x, y in zip(b, want[1]))
    drift = (a[-1] - want[1][-1]) - (a[0] - want[1][0])
    ok("%s (picture off by at most %.0f ms, sound %.0f ms, by sample count %.0f ms; drift over the list %.1f ms)" % (name, dv * 1000, da * 1000, dbx * 1000, drift * 1000),
       dv <= tol and da <= tol and dbx <= tol and abs(drift) < 0.010, (dv, da, dbx, drift))
def packets(f): return [l.split(",")[5].strip() for l in raw("-i", "file:" + f, "-map", "0:v:0", "-c", "copy", "-f", "framehash", "-hash", "md5", "-").decode().splitlines() if l and l[0] != "#"]
def plays(f): r = subprocess.run([FFMPEG, "-v", "error", "-i", f, "-f", "null", "-"], capture_output=True, text=True); return r.returncode == 0 and not r.stderr.strip()

shutil.rmtree(W, ignore_errors=True); os.makedirs(W); settings(lang="en")
random.seed(7)

if section("video quick"):
    d = folder("quick"); fs, at, w = [], 0.0, []
    for i in range(1, 41):
        f = os.path.join(d, "clip %d.mp4" % i); clip(f, random.uniform(1.0, 2.2), adur=None if i % 3 else 1.0 + random.random() / 3)
        fs.append(f)
    at, w = 0.0, []
    for f in fs: w.append(at + 0.5); at += length(f)
    new, log, took = merge(*fs); o = new[0] if new else ""
    ok("40 matching clips: one file, named after the first, copied (%.1f s for %.0f s of video)" % (took, at), [os.path.basename(x) for x in new] == ["clip 1 (merged).mp4"] and "(copied)" in log, (new, log))
    ok("...the picture is bit for bit the clips' own (%d packets)" % len(packets(o)), packets(o) == sum((packets(f) for f in fs), []))
    sync("...sound and picture together at all 40 joins", o, (w, w))
    ok("...length %.3f s = the clips' %.3f s; it plays without one error" % (dur(o), at), abs(dur(o) - at) < 0.05 and plays(o))
    new2, _, _ = merge(fs[0], fs[1])
    ok("...a second merge never overwrites the first", [os.path.basename(x) for x in new2] == ["clip 1 (merged) (2).mp4"], new2)

if section("video sound"):
    d = folder("sound"); p = lambda n: os.path.join(d, n); L = []
    L.append(clip(p("1.mp4"), 2)); L.append(clip(p("2.mp4"), 2, a=None)); L.append(clip(p("3.mp4"), 2, a=("-c:a", "libmp3lame"), rate=22050)); L.append(clip(p("4.mp4"), 2, a=("-c:a", "ac3"), rate=48000, ch=6)); L.append(clip(p("5.mp4"), 2, ch=2, rate=48000))
    new, log, _ = merge(*[p("%d.mp4" % i) for i in range(1, 6)]); o = new[0] if new else ""
    ok("clips whose sounds differ (none, MP3 22 kHz, 5.1, stereo): the picture is still copied", "(copied)" in log and len(packets(o)) == 300 and stream(o, "audio").get("codec_name") == "aac", log)
    sync("...each beep with its flash, the silent clip silent", o, ([0.5, 2.5, 4.5, 6.5, 8.5], [0.5, 4.5, 6.5, 8.5]))
    s = folder("silent"); a, b = os.path.join(s, "a.mp4"), os.path.join(s, "b.mp4"); clip(a, 1, a=None); clip(b, 1, a=None)
    new, log, _ = merge(a, b)
    ok("no clip has sound: a video without a sound track", new and not stream(new[0], "audio") and stream(new[0], "video")["nb_frames"] == "60", log)
    webm = folder("webm"); vs = [os.path.join(webm, "%d.webm" % i) for i in range(3)]
    for f in vs: clip(f, 1.5, v=("-c:v", "libvpx-vp9", "-deadline", "realtime", "-cpu-used", "8"), a=("-c:a", "libopus"), rate=48000)
    new, log, _ = merge(*vs); o = new[0] if new else ""
    ok("matching WebM clips (VP9): copied into one WebM", "(copied)" in log and o.endswith(".webm") and packets(o) == sum((packets(f) for f in vs), []), log)
    sync("...in sync", o, ([0.5, 2.0, 3.5], [0.5, 2.0, 3.5]))

if section("video slow"):
    d = folder("slow"); p = lambda n: os.path.join(d, n)
    box = "drawbox=x=(iw-ih/2)/2:y=ih/4:w=ih/2:h=ih/2:c=red:t=fill:enable='lt(t,0.4)'"   # a red square (half the height): is it still a square?
    X = [("1.mp4", dict(size="640x360", fps=30)), ("2.mov", dict(size="1280x720", fps=25)), ("3.webm", dict(size="640x360", fps=30, v=("-c:v", "libvpx-vp9", "-deadline", "realtime", "-cpu-used", "8"), a=("-c:a", "libopus"), rate=48000)),
         ("4.avi", dict(size="320x240", fps="30000/1001", v=("-c:v", "mpeg4", "-q:v", "3"), a=("-c:a", "libmp3lame"))), ("5.mp4", dict(size="640x360", fps=30, a=None)), ("6.mkv", dict(size="720x576", fps=25, v=("-c:v", "libx264", "-pix_fmt", "yuv420p", "-vf", "setsar=64/45"))),
         ("7.mp4", dict(size="1280x720", fps=60)), ("8.mp4", dict(size="640x360", fps=30))]
    for n, k in X: clip(p(n), 1.6 if n[0] != "7" else 4.0, vf="" if n[0] == "6" else box, **k)
    ff("-display_rotation", 90, "-i", p("8.mp4"), "-c", "copy", p("9.mp4")); os.remove(p("8.mp4")); names = [n for n, _ in X[:-1]] + ["9.mp4"]
    new, log, took = merge(*[p(n) for n in names]); o = new[0] if new else ""
    v = stream(o, "video"); L = [length(p(n)) for n in names]; total = sum(L)
    ok("eight different clips (sizes, 25/29.97/30/60 per second, H.264, VP9, MPEG-4, no sound, wide pixels, turned): one H.264 + AAC MP4 (%.0f s for %.0f s)" % (took, total),
       v.get("codec_name") == "h264" and stream(o, "audio").get("codec_name") == "aac" and "(re-encoded)" in log and v["pix_fmt"] == "yuv420p" and "|" not in shown(log), log)
    ok("...the shape most of the time has, at its largest size: %sx%s, %s per second" % (v.get("width"), v.get("height"), v.get("r_frame_rate")), (v["width"], v["height"], v["r_frame_rate"]) == (1280, 720, "60/1"), v)
    ok("...%s pictures for %.3f s" % (v.get("nb_frames"), total), abs(int(v["nb_frames"]) - total * 60) <= 1, total * 60)
    at, w, a = 0.0, [], []
    for n, l in zip(names, L): w.append(at + 0.5); a += [] if n == "5.mp4" else [at + 0.5]; at += l
    sync("...in sync at every join", o, (w, a), 0.045)
    ok("...it plays without one error", plays(o))
    bad, at = [], 0.0
    for n, l in zip(names, L):
        im = np.frombuffer(raw("-ss", at + 0.2, "-i", o, "-frames:v", 1, "-pix_fmt", "rgb24", "-f", "rawvideo", "-"), np.uint8).reshape(720, 1280, 3).astype(int); at += l
        if n[0] == "6": continue
        red = (im[:, :, 0] > 150) & (im[:, :, 1] < 90); ys, xs = np.flatnonzero(red.any(1)), np.flatnonzero(red.any(0))
        bw, bh = xs[-1] - xs[0] + 1, ys[-1] - ys[0] + 1
        lit = im.sum(2) > 60; wide = np.flatnonzero(lit.any(0)); shape = (wide[-1] - wide[0] + 1) / 720
        want = {"4.avi": 4 / 3, "9.mp4": 9 / 16}.get(n, 16 / 9)
        if abs(bw / bh - 1) > 0.02 or abs(shape / want - 1) > 0.02: bad.append((n, bw, bh, shape))
    ok("...no picture is stretched: a square stays a square in each, black bars beside the 4:3 and the turned one", not bad, bad)
    # upright phone clips (stored on their side, with a note to turn them) of two sizes
    clip(p("u1.mp4"), 1.5, size="640x360", vf=box); clip(p("u2.mp4"), 1.5, size="1280x720", vf=box)
    for n in ("u1", "u2"): ff("-display_rotation", 90, "-i", p(n + ".mp4"), "-c", "copy", p(n + "t.mp4"))
    new, log, _ = merge(p("u1t.mp4"), p("u2t.mp4")); o = new[0] if new else ""; v = stream(o, "video"); lit = []
    for at in (0.2, 1.7) if (v.get("width"), v.get("height")) == (720, 1280) else (): im = np.frombuffer(raw("-ss", at, "-i", o, "-frames:v", 1, "-pix_fmt", "rgb24", "-f", "rawvideo", "-"), np.uint8).reshape(1280, 720, 3).astype(int); lit.append(float((im.sum(2) > 60).mean()))
    ok("upright phone clips of different sizes: an upright 720x1280 video, no bars", len(lit) == 2 and min(lit) > 0.99 and not v.get("side_data_list"), (v.get("width"), v.get("height"), lit, log))
    # sound that goes on after the picture, and starts before it
    e = folder("edges"); q = lambda n: os.path.join(e, n)
    clip(q("a.mp4"), 1.5, size="640x360"); clip(q("b1.mp4"), 1.5); ff("-f", "lavfi", "-i", "sine=1000:r=44100:d=2.5,volume='between(t,0.5,0.6)*4':eval=frame", "-c:a", "aac", q("s.m4a")); ff("-i", q("b1.mp4"), "-i", q("s.m4a"), "-map", "0:v", "-map", "1:a", "-c", "copy", q("b0.mp4")); ff("-i", q("b0.mp4"), "-itsoffset", 0.4, "-i", q("b0.mp4"), "-map", "1:v", "-map", "0:a", "-c", "copy", q("b.mp4")); clip(q("c.mp4"), 1.5)
    new, log, _ = merge(q("a.mp4"), q("b.mp4"), q("c.mp4")); o = new[0] if new else ""
    sync("a clip whose picture starts 0.4 s late and whose sound ends 0.6 s later: nothing cut, the next clip still in sync", o, ([0.5, 1.5 + 0.9, 4.5], [0.5, 2.0, 4.5]), 0.045)

if section("video hdr"):
    d = folder("hdr"); p = lambda n: os.path.join(d, n)
    ff("-f", "lavfi", "-i", "color=c=gray:s=640x360:r=30:d=1", "-c:v", "libx264", "-pix_fmt", "yuv420p", p("sdr.mp4"))
    for n, trc, val in (("hlg", "arib-std-b67", 721), ("pq", "smpte2084", 573)):   # reference white (BT.2408): 75 % HLG, 58 % PQ, as 10-bit video levels
        ff("-f", "lavfi", "-i", "color=c=black:s=640x360:r=30:d=1,format=yuv420p10le,geq=lum=%d:cb=512:cr=512" % val, "-c:v", "libx265", "-x265-params", "log-level=error:colorprim=bt2020:transfer=%s:colormatrix=bt2020nc:range=limited" % trc,
           "-color_primaries", "bt2020", "-color_trc", trc, "-colorspace", "bt2020nc", "-tag:v", "hvc1", p(n + ".mp4"))
    new, log, _ = merge(p("hlg.mp4"), p("pq.mp4"), p("sdr.mp4")); o = new[0] if new else ""
    v = stream(o, "video"); y = [int(np.median(np.frombuffer(raw("-ss", t, "-i", o, "-frames:v", 1, "-vf", "format=gray", "-f", "rawvideo", "-"), np.uint8))) for t in (0.5, 1.5, 2.5)] if o else []
    ok("HDR (HLG and PQ) beside SDR: ordinary colours (bt709, 8 bit); HDR's reference white comes out bright (%s of 255), the SDR gray unchanged" % y[:2], v.get("color_transfer") == "bt709" and v.get("pix_fmt") == "yuv420p" and y and all(200 <= x <= 230 for x in y[:2]) and abs(y[2] - 128) < 4, (v, y, log))
    ff("-i", p("hlg.mp4"), "-c", "copy", p("hlg2.mp4")); new, log, _ = merge(p("hlg.mp4"), p("hlg2.mp4")); v = stream(new[0], "video") if new else {}
    ok("two matching HDR clips: copied, still HDR (HLG, 10 bit, hvc1)", "(copied)" in log and (v.get("color_transfer"), v.get("pix_fmt"), v.get("codec_tag_string")) == ("arib-std-b67", "yuv420p10le", "hvc1"), (v, log))

if section("video traps"):
    d = folder("traps"); p = lambda n: os.path.join(d, n)
    # an open group of pictures: the second clip starts in the middle of a scene
    ff("-f", "lavfi", "-i", "testsrc2=s=320x240:r=30:d=6", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-x264-params", "open-gop=1:keyint=30:min-keyint=30:bframes=3", p("whole.mp4"))
    ff("-ss", 2, "-i", p("whole.mp4"), "-c", "copy", p("cut.mp4")); ff("-t", 2, "-i", p("whole.mp4"), "-c", "copy", p("head.mp4"))
    new, log, _ = merge(p("head.mp4"), p("cut.mp4")); o = new[0] if new else ""
    ok("a clip cut in the middle of a scene: not copied (it would show broken pictures), and the result plays without one error", "(re-encoded)" in log and o and plays(o) and "head.mp4" not in shown(log), log)
    # phones: pictures at uneven times
    for i in (1, 2): ff("-f", "lavfi", "-i", "testsrc2=s=320x240:r=30:d=3", "-f", "lavfi", "-i", "sine=d=3", "-vf", "select='not(eq(mod(n,7),3))',settb=1/90000", "-fps_mode", "vfr", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-video_track_timescale", 90000, p("vfr%d.mp4" % i))
    new, log, _ = merge(p("vfr1.mp4"), p("vfr2.mp4")); o = new[0] if new else ""
    ok("uneven frame times (phone videos) that match: copied, every packet, both lengths (%.2f s)" % (dur(o) if o else 0), "(copied)" in log and packets(o) == packets(p("vfr1.mp4")) + packets(p("vfr2.mp4")) and abs(dur(o) - length(p("vfr1.mp4")) * 2) < 0.02, log)
    clip(p("good.mp4"), 3); clip(p("long.mp4"), 20, v=("-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart"))
    b = open(p("long.mp4"), "rb").read(); open(p("half.mp4"), "wb").write(b[:len(b) * 45 // 100])
    clip(p("other.mp4"), 2, size="640x360")
    for what, others in (("quick", [p("good.mp4")]), ("slow", [p("other.mp4")])):
        new, log, _ = merge(*(others + [p("half.mp4")]))
        ok("a half-downloaded video (%s): no result, and the message names it" % what, not new and "half.mp4" in log and "incomplete" in log and "Saved:" not in log, (new, log))
    open(p("junk.mp4"), "wb").write(os.urandom(50000)); open(p("empty.mp4"), "wb").close()
    for n, say in (("junk.mp4", "Damaged or incomplete"), ("empty.mp4", "The file is empty")):
        new, log, _ = merge(p("good.mp4"), p(n)); ok("%s: nothing made, a clear message" % n, not new and say in log, (new, log))
    # the last few pictures are missing: too little to notice by the length, and no sound that would complain
    clip(p("mute.mp4"), 3, a=None)
    clip(p("tail.mp4"), 3, a=None, v=("-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart")); at = [int(x.split(",")[0]) for x in subprocess.run([FFPROBE, "-v", "error", "-select_streams", "v", "-show_entries", "packet=pos", "-of", "csv=p=0", p("tail.mp4")], capture_output=True, text=True).stdout.split()]
    b = open(p("tail.mp4"), "rb").read(); open(p("tail.mp4"), "wb").write(b[:sorted(at)[-4]]); new, log, _ = merge(p("tail.mp4"), p("mute.mp4"))
    ok("a video that lost its last four pictures: not taken for whole (%s)" % shown(log), "tail.mp4" in shown(log) and ("damaged spots" in shown(log) or not new), (new, log))
    new, log, _ = merge(p("other.mp4"), p("tail.mp4")); ok("...nor when everything is re-encoded anyway (%s)" % shown(log), new and "tail.mp4" in shown(log), (new, log))
    new, log, _ = merge(p("good.mp4"), p("good.mp4")); ok("the same video twice: twice in the result", new and abs(dur(new[0]) - 6) < 0.05, log)

if section("names"):
    d = folder("names %d'%s [x] مجلد" % (100, "%TEMP%")); L = []
    names = ["it's 100% & \"quoted\" {a}.mp4", "رحلة إلى البحر 🌊👨‍👩‍👧.mp4", "-y -i x; $(x) `y`.mp4", "a%20b#1?x=2.mp4", "file: C.mp4", ("طويل " * 50)[:110] + ".mp4", "e" * 240 + ".mp4", " lead  two .mp4"]
    for n in names: L.append(clip(os.path.join(d, n), 1.0))
    new, log, _ = merge(*[os.path.join(d, n) for n in names])
    ok("quotes, percent signs, Arabic, emoji, option-like and very long names: all %d in one file" % len(names), len(new) == 1 and abs(dur(new[0]) - len(names)) < 0.05, (new, log))
    new, log, _ = merge(os.path.join(d, names[6]), os.path.join(d, names[1]), lang="ar")
    ok("a first name of 240 letters: the result's name is shortened, not refused (%d letters)" % (len(os.path.basename(new[0])) if new else 0), len(new) == 1 and new[0].endswith("e (مدموج).mp4"), (new, log))

    # a folder whose own path has 304 characters
    far = os.path.join(folder("far"), ""); far += "d" * 100 + os.sep; far += "e" * 100 + os.sep; far += "f" * (304 - len(far)); os.makedirs(far)
    for n in ("one", "two"): clip(os.path.join(far, n + ".mp4"), 1)
    new, log, _ = merge(os.path.join(far, "one.mp4"), os.path.join(far, "two.mp4")); ok("in a folder %d characters deep the result keeps its name" % len(far), [os.path.basename(x) for x in new] == ["one (merged).mp4"], (new, log))
    near = os.path.join(folder("near"), ""); near += "g" * (215 - len(near)); os.makedirs(near); long = "holiday " + "n" * 60; os.rename(os.path.join(far, "two.mp4"), os.path.join(near, long + ".mp4")); shutil.copy(os.path.join(far, "one.mp4"), near)
    new, log, _ = merge(os.path.join(near, long + ".mp4"), os.path.join(near, "one.mp4")); ok("...and in one of %d, with a long name, too" % len(near), [os.path.basename(x) for x in new] == [long + " (merged).mp4"], (new, log))

if section("many"):
    d = folder("many"); base = os.path.join(d, "0.mp4"); clip(base, 1.0, size="160x120"); fs = []
    for i in range(1, 301): f = os.path.join(d, "holiday clip with a rather long name number %d.mp4" % i); shutil.copy(base, f); fs.append(f)
    os.remove(base); new, log, took = merge(*fs); o = new[0] if new else ""
    ok("300 videos (their names alone are longer than a Windows command line): one of %.0f s in %.0f s" % (dur(o) if o else 0, took), o and abs(dur(o) - 300) < 0.1, log[-600:])
    w = [i + 0.5 for i in range(300)]; sync("...in sync at all 300", o, (w, w))

if section("video looks"):
    d = folder("looks"); p = lambda n: os.path.join(d, n)
    # A stream whose second scene starts with a picture that is no clean start (open GOP), split there: size, codec, settings
    # and the "key" mark all agree with the first part - only the picture itself tells.
    ff("-f", "lavfi", "-i", "testsrc2=s=320x240:r=30:d=4", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-x264-params", "open-gop=1:keyint=30:min-keyint=30:scenecut=0:bframes=2:b-adapt=0", "-f", "h264", p("all.h264"))
    b = open(p("all.h264"), "rb").read(); nal = [i for i in range(len(b) - 4) if b[i:i + 3] == b"\0\0\1"]; kind = lambda i: b[i + 3] & 31
    vcl = [i for i in nal if kind(i) in (1, 5)]; first = {}   # pictures by their first slice (first_mb_in_slice = 0)
    pics_ = [i for i in vcl if b[i + 4] & 0x80]; head = b[:pics_[0]]; intra = [i for i in pics_ if kind(i) == 1 and any(kind(j) == 6 and b[j + 4] == 6 for j in nal if i - 60 < j < i)]
    start = intra[0]; after = [i for i in pics_ if i > start]; skip = 0
    while b[after[skip] + 3] >> 5 == 0: skip += 1   # the pictures shown before it lean on the first part
    sps = b"".join(b[i:(nal + [len(b)])[k + 1]] for k, i in enumerate(nal) if kind(i) in (7, 8) and i < pics_[0])
    rec = max(j for j in nal if j < start and kind(j) == 6)
    open(p("h.h264"), "wb").write(b[:rec]); open(p("t.h264"), "wb").write(sps + b[rec:after[0]] + b[after[skip]:])
    for n in "ht": ff("-r", 30, "-i", p(n + ".h264"), "-c", "copy", "-bsf:v", "setts=ts=N", "-video_track_timescale", 15360, p(n + ".mp4"))
    s = [stream(p(n + ".mp4"), "video") for n in "ht"]; same = all(s[0].get(k) == s[1].get(k) for k in ("profile", "width", "time_base", "pix_fmt", "level", "extradata_size"))
    key = subprocess.run([FFPROBE, "-v", "error", "-read_intervals", "%+#1", "-show_entries", "packet=flags", "-of", "csv=p=0", p("t.mp4")], capture_output=True, text=True).stdout
    new, log, _ = merge(p("h.mp4"), p("t.mp4"))
    ok("a clip that agrees in everything, but whose first picture leans on earlier ones: found by the picture itself, re-encoded", same and key.startswith("K") and new and "(re-encoded)" in log and "middle of a scene" in told(log), (same, key, log))
    # colours: the same colour in an SD clip that says nothing (BT.601 by custom) and an HD clip (BT.709)
    rgb = (40, 170, 90)
    for n, size, m in (("sd.mp4", "320x240", "smpte170m"), ("hd.mp4", "1280x720", "bt709")):
        ff("-f", "lavfi", "-i", "color=c=0x%02x%02x%02x:s=%s:r=25:d=1,format=gbrp,scale=out_color_matrix=%s:out_range=tv,format=yuv420p,setparams=colorspace=unknown:color_primaries=unknown:color_trc=unknown" % (*rgb, size, m), "-c:v", "libx264", "-qp", 4, p(n))
    new, log, _ = merge(p("sd.mp4"), p("hd.mp4")); o = new[0] if new else ""
    got = [[int(np.median(np.frombuffer(raw("-ss", x, "-i", o, "-frames:v", 1, "-vf", "scale=in_color_matrix=bt709,format=gbrp", "-f", "rawvideo", "-"), np.uint8).reshape(3, -1)[c][200:-200])) if o else 0 for c in (2, 0, 1)] for x in (0.5, 1.5)]
    # (the SD clip is scaled up between black bars: its middle decides)
    ok("one colour, in an old SD clip and an HD clip, is one colour in the result: %s and %s of %s" % (got[0], got[1], list(rgb)), all(abs(a - c) <= 4 for g in got for a, c in zip(g, rgb)), (got, log))
    # interlaced: a bar that moves between the two halves of each picture must not come out as a comb
    ff("-f", "lavfi", "-i", "color=c=black:s=640x480:r=50:d=1.6,format=yuv420p", "-f", "lavfi", "-i", "color=c=white:s=60x480:r=50:d=1.6,format=yuv420p", "-filter_complex", "[0][1]overlay=x='mod(t*600,560)':eval=frame,tinterlace=interleave_top,setfield=tff",
       "-c:v", "libx264", "-flags", "+ildct+ilme", "-x264opts", "tff=1", "-qp", 10, "-pix_fmt", "yuv420p", p("i.mp4")); ff("-f", "lavfi", "-i", "color=c=gray:s=320x240:r=25:d=0.4", "-pix_fmt", "yuv420p", "-c:v", "libx264", p("j.mp4"))
    def comb(f): y = np.frombuffer(raw("-i", f, "-t", 1.4, "-vf", "format=gray", "-f", "rawvideo", "-"), np.uint8).reshape(-1, 480, 640).astype(int)[3:]; return float(np.mean(np.abs(2 * y[:, 1:-1] - y[:, :-2] - y[:, 2:]) > 150)) * 100
    new, log, _ = merge(p("i.mp4"), p("j.mp4")); o = new[0] if new else ""; was, now = comb(p("i.mp4")), comb(o) if o else 9
    ok("an interlaced clip: its two half-pictures are put together, no comb left (%.2f %% of the picture combed before, %.2f %% after)" % (was, now), was > 1 and now < was / 10, log)
    # damage in the middle of a clip: merged, and said by name
    clip(p("good.mp4"), 3); clip(p("scratch.mp4"), 6, v=("-c:v", "libx264", "-pix_fmt", "yuv420p", "-g", "15", "-x264-params", "bframes=0")); clip(p("other.mp4"), 1, size="640x360")
    b = bytearray(open(p("scratch.mp4"), "rb").read()); m = b.index(b"mdat") + (len(b) - b.index(b"mdat")) // 3; b[m:m + 900] = random.randbytes(900); open(p("scratch.mp4"), "wb").write(b)
    new, log, _ = merge(p("other.mp4"), p("scratch.mp4")); ok("a clip with a damaged spot: merged, and the window names it (%s)" % shown(log), new and "scratch.mp4" in shown(log) and "damaged spots" in shown(log), log)
    # what isn't carried over is said before the start, all of it
    clip(p("six.mp4"), 1, a=("-c:a", "ac3"), rate=48000, ch=6); open(p("s.srt"), "w").write("1\n00:00:00,100 --> 00:00:00,900\nhi\n")
    clip(p("one.mp4"), 1); ff("-i", p("one.mp4"), "-i", p("s.srt"), "-map", 0, "-map", "0:a", "-map", 1, "-c", "copy", "-c:s", "mov_text", p("subs.mp4"))
    new, log, _ = merge(p("six.mp4"), p("subs.mp4")); ok("surround audio, subtitles and a second audio track: one sentence names all three before the start", new and "Not carried over: surround audio, subtitles, extra audio tracks." in told(log), told(log))
    # mono stays mono, also when the kinds of sound differ
    clip(p("one.mp4"), 1); clip(p("one.mkv"), 1, a=("-c:a", "libmp3lame"), rate=48000); new, log, _ = merge(p("one.mp4"), p("one.mkv")); ok("two videos with mono sound of different kinds: still mono", new and stream(new[0], "audio").get("channels") == 1, (new and stream(new[0], "audio").get("channels"), log))
    # 5.1 that matches stays 5.1, each sound at its own speaker
    for i in (1, 2): ff("-f", "lavfi", "-i", "color=s=320x240:r=30:d=2", "-f", "lavfi", "-i", "aevalsrc=0.4*sin(2*PI*300*t)|0.4*sin(2*PI*500*t)|0.4*sin(2*PI*700*t)|0.2*sin(2*PI*60*t)|0.4*sin(2*PI*1100*t)|0.4*sin(2*PI*1300*t):c=5.1:s=48000:d=2", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "384k", p("ch%d.mp4" % i))
    new, log, _ = merge(p("ch1.mp4"), p("ch2.mp4")); o = new[0] if new else ""; a = stream(o, "audio") if o else {}
    x = np.frombuffer(raw("-i", o, "-map", "0:a", "-ar", 48000, "-f", "f32le", "-"), np.float32) if o else np.zeros(6); x = x[:len(x) // 6 * 6].reshape(-1, 6)[48000 * 2 + 9600:][:48000]
    top = [int(round(float(np.argmax(np.abs(np.fft.rfft(x[:, c])))) * 48000 / len(x))) for c in range(6)] if a.get("channels") == 6 else []
    ok("two videos with 5.1 sound: still 5.1, every channel in its place (%s Hz)" % top, a.get("channels") == 6 and all(abs(f - g) < 5 for f, g in zip(top, (300, 500, 700, 60, 1100, 1300))) and "surround" not in told(log), (a.get("channels"), told(log)))
    for i in (1, 2): ff("-i", p("ch%d.mp4" % i), "-c:v", "libvpx-vp9", "-deadline", "realtime", "-cpu-used", 8, "-c:a", "libopus", "-mapping_family", 1, p("ch%d.webm" % i))
    new, log, _ = merge(p("ch1.webm"), p("ch2.webm")); ok("...in WebM it becomes stereo, and the page says so before the start", new and stream(new[0], "audio").get("channels") == 2 and "Not carried over: surround audio." in told(log), told(log))
    # sound that goes on for two seconds after its picture, among clips that are re-encoded
    clip(p("m.mp4"), 1.5); ff("-f", "lavfi", "-i", "sine=1000:r=44100:d=3.5,volume='(between(t,0.5,0.6)+between(t,3,3.1))*4':eval=frame", "-c:a", "aac", p("m.m4a")); ff("-i", p("m.mp4"), "-i", p("m.m4a"), "-map", "0:v", "-map", "1:a", "-c", "copy", p("talks.mp4")); clip(p("wide.mp4"), 2, size="640x360")
    new, log, _ = merge(p("talks.mp4"), p("wide.mp4")); o = new[0] if new else ""
    ok("sound that outlasts its picture by two seconds: kept whole, the last picture stays, no complaint (%s)" % told(log), o and "(re-encoded)" in log and "Length: 0:06" in told(log) and "|" not in shown(log), log)
    if o: sync("...and the next clip still in sync", o, ([0.5, 4.0], [0.5, 3.0, 4.0]), 0.045)
    # an MPEG-2 video saved without any times
    for fps in (25, 50):
        clip(p("bare0.mp4"), 3, a=None, size="640x360", fps=fps); f = p("bare%d.mpg" % fps); ff("-i", p("bare0.mp4"), "-c:v", "mpeg2video", "-q:v", 3, "-bf", 0, "-f", "mpeg2video", f); new, log, _ = merge(f, f); o = new[0] if new else ""
        ok("a bare MPEG-2 .mpg, which holds no times, at %d pictures a second: merged at its own length and rate" % fps, o and "Length: 0:06" in told(log) and stream(o, "video").get("nb_frames") == str(6 * fps) and "|" not in shown(log), (log, o and stream(o, "video").get("nb_frames")))
        if o: v, _n = flashes(o); ok("...its pictures at the right moments", len(v) == 2 and abs(v[0] - 0.5) < 0.05 and abs(v[1] - 3.5) < 0.05, v)
    # a text file that lists other files is not a video, whatever it is called
    open(p("list.mp4"), "w").write("ffconcat version 1.0\nfile good.mp4\n"); new, log, _ = merge(p("good.mp4"), p("list.mp4")); ok("a list of files named .mp4: refused", not new and "Damaged or incomplete" in log, (new, log))
    for n, c in (("h.avi", ("-c:v", "mpeg4")), ("n.avi", ("-c:v", "mpeg4"))): clip(p(n), 20, v=c, a=("-c:a", "libmp3lame"))
    b = open(p("h.avi"), "rb").read(); open(p("h.avi"), "wb").write(b[:len(b) // 2])
    new, log, _ = merge(p("n.avi"), p("h.avi")); ok("half an AVI: not merged, the message names it and says how much is there", not new and "h.avi" in log and "is incomplete" in log and "of 0:20" in log, (new, log))
    new, log, _ = merge(p("n.avi"), p("good.mp4")); ok("...a whole AVI is merged", new and abs(dur(new[0]) - 23) < 0.1, log)

def tone(path, d, *codec, rate=44100, ch=2, f=440, seed=None):
    ff("-f", "lavfi", "-i", ("anoisesrc=d=%s:r=%d:a=0.3:seed=%d" % (d, rate, seed) if seed else "sine=%d:r=%d:d=%s" % (f, rate, d)), "-ac", ch, *codec, path)
def pcm(f, fmt="s16le", *x): return raw("-i", "file:" + f, *x, "-f", fmt, "-")

if section("audio"):
    d = folder("audio"); p = lambda n: os.path.join(d, n)
    for i in (1, 2, 3): tone(p("m%d.mp3" % i), 3, "-c:a", "libmp3lame", "-b:a", "192k", f=300 * i); tone(p("w%d.wav" % i), 2.345, "-c:a", "pcm_s16le", seed=i); tone(p("h%d.wav" % i), 1.111, "-c:a", "pcm_s24le", rate=48000, seed=i)
    new, log, _ = merge(p("m1.mp3"), p("m2.mp3"), p("m3.mp3")); o = new[0] if new else ""
    hs = lambda f: [l.split(",")[5] for l in raw("-i", f, "-map", "0:a", "-c", "copy", "-f", "framehash", "-hash", "md5", "-").decode().splitlines() if l and l[0] != "#"]
    ok("matching MP3s: copied frame for frame (%.2f s)" % (dur(o) if o else 0), o.endswith("m1 (merged).mp3") and "(copied)" in log and hs(o) == hs(p("m1.mp3")) + hs(p("m2.mp3")) + hs(p("m3.mp3")) and abs(dur(o) - 9) < 0.2, (new, log))
    new, log, _ = merge(p("w1.wav"), p("w2.wav"), p("w3.wav")); o = new[0] if new else ""
    ok("WAVs: one WAV, every sample exactly the same", o.endswith(".wav") and pcm(o) == pcm(p("w1.wav")) + pcm(p("w2.wav")) + pcm(p("w3.wav")), (new, log))
    ff("-i", p("h2.wav"), "-c:a", "flac", p("h2.flac"))
    new, log, _ = merge(p("h1.wav"), p("h2.flac"), p("h3.wav")); o = new[0] if new else ""
    ok("24-bit WAV and FLAC: one FLAC, every sample exactly the same", o.endswith(".flac") and pcm(o, "s32le") == pcm(p("h1.wav"), "s32le") + pcm(p("h2.wav"), "s32le") + pcm(p("h3.wav"), "s32le"), (new, log))
    tone(p("a.m4a"), 2, "-c:a", "aac", rate=48000); tone(p("b.opus"), 2.5, "-c:a", "libopus", ch=1); tone(p("c.ogg"), 1.5, "-c:a", "libvorbis"); tone(p("d.wma"), 2, "-c:a", "wmav2")
    new, log, _ = merge(p("a.m4a"), p("b.opus"), p("m1.mp3"), p("c.ogg"), p("d.wma"), p("w1.wav")); o = new[0] if new else ""
    ok("six different kinds of sound: one MP3 of the whole length (%.2f s)" % (dur(o) if o else 0), o.endswith(".mp3") and abs(dur(o) - (2 + 2.5 + 3 + 1.5 + 2 + 2.345)) < 0.15, (new, log))
    for i in (1, 2): tone(p("n%d.m4a" % i), 2, "-c:a", "aac", f=500 * i)
    new, log, _ = merge(p("n1.m4a"), p("n2.m4a")); o = new[0] if new else ""
    ok("matching M4As: copied into one M4A", o.endswith(".m4a") and "(copied)" in log and abs(dur(o) - 4) < 0.15 and plays(o), (new, log))
    # nothing is lost, whatever the samples are made of
    for i in (1, 2): tone(p("f%d.wav" % i), 1.3, "-af", "volume=1.7", "-c:a", "pcm_f32le", seed=i)   # (louder than full scale: only float holds it)
    fl = lambda f: raw("-i", "file:" + f, "-f", "f64le", "-c:a", "pcm_f64le", "-")
    new, log, _ = merge(p("f1.wav"), p("f2.wav")); o = new[0] if new else ""
    ok("32-bit float WAVs: one float WAV, every sample exactly the same", o.endswith(".wav") and stream(o, "audio")["codec_name"] == "pcm_f32le" and fl(o) == fl(p("f1.wav")) + fl(p("f2.wav")) and "no loss" in told(log), (new, log))
    tone(p("i1.wav"), 1.1, "-c:a", "pcm_s32le", seed=5); new, log, _ = merge(p("f1.wav"), p("i1.wav"), p("w1.wav")); o = new[0] if new else ""
    ok("float, 32-bit and 16-bit together: every sample still exactly the same", o and fl(o) == fl(p("f1.wav")) + fl(p("i1.wav")) + fl(p("w1.wav")), (new, log))
    ff("-f", "lavfi", "-i", "anoisesrc=d=2:r=48000:seed=1", "-af", "aeval=val(0)|val(0)*0.5|-val(0)|val(0)*0.25:c=quad", p("q1.wav")); ff("-i", p("q1.wav"), "-af", "volume=-1", p("q2.wav"))
    new, log, _ = merge(p("q1.wav"), p("q2.wav")); o = new[0] if new else ""
    ok("four channels stay four, every sample the same", o and stream(o, "audio")["channels"] == 4 and pcm(o) == pcm(p("q1.wav")) + pcm(p("q2.wav")), (new, log))
    ff("-f", "lavfi", "-i", "sine=d=2:r=48000", "-ac", 6, p("s6.flac")); new, log, _ = merge(p("s6.flac"), p("m1.mp3")); ok("5.1 with stereo: the page says before the start that surround audio isn't carried over", new and "Not carried over: surround audio." in told(log), told(log))
    tone(p("long.wav"), 30, "-c:a", "pcm_s16le"); b = open(p("long.wav"), "rb").read(); open(p("half.wav"), "wb").write(b[:len(b) // 2])
    new, log, _ = merge(p("w1.wav"), p("half.wav")); ok("half a WAV: not merged, and it says how much is there", not new and "half.wav" in log and "The file is incomplete: only 0:15 of 0:30" in log, (new, log))
    i = b.index(b"data"); open(p("live.wav"), "wb").write(b[:4] + b"\xff" * 4 + b[8:i + 4] + b"\xff" * 4 + b[i + 8:]); new, log, _ = merge(p("w1.wav"), p("live.wav"))
    ok("...a recorder's WAV that never got its length (no promise to break): merged whole", new and pcm(new[0]) == pcm(p("w1.wav")) + pcm(p("long.wav")), (new, log))
    b = open(p("w1.wav"), "rb").read(); open(p("cut.flac"), "wb").write(b"fLaC" + b[:3000])
    new, log, _ = merge(p("m1.mp3"), p("cut.flac")); ok("a damaged sound file: nothing made, a clear message", not new and "Damaged or incomplete" in log, (new, log))

def pdf(path, n, pages, size=(300, 400), form=True, outline=True):
    c = canvas.Canvas(path, pagesize=size, pageCompression=1)
    for i in range(1, pages + 1):
        c.setFont("Helvetica", 20); c.drawString(30, size[1] - 50, "%s page %d" % (n, i)); c.bookmarkPage("p%d" % i)
        c.setFillColorRGB((i * 37 % 100) / 100, (hash(n) % 7) / 7, 0.5); c.rect(30, 60, 40 + i * 9 % 200, 50, fill=1); c.setFillColorRGB(0, 0, 0)
        if outline: c.addOutlineEntry("%s chapter %d" % (n, i), "p%d" % i, 0 if i % 2 else 1)
        if i == 1:
            c.linkRect("", "p%d" % pages, (30, 200, 130, 220), relative=0)
            if form: c.acroForm.textfield(name="name", x=30, y=140, width=120, height=20, value="val " + n)
        c.showPage()
    c.save()
def by_name(path, stream=True, **kw):
    """turn its links and bookmarks into links by NAME, as LaTeX and Word write them; new files use object and xref streams"""
    q = pikepdf.open(path, allow_overwriting_input=True); names = []
    where = {pg.obj.objgen: i for i, pg in enumerate(q.pages)}
    for i, pg in enumerate(q.pages): names += [pikepdf.String("section.%d" % (i + 1)), pikepdf.Array([pg.obj, pikepdf.Name.XYZ, 0, 300, 0])]
    q.Root.Names = pikepdf.Dictionary(Dests=q.make_indirect(pikepdf.Dictionary(Names=pikepdf.Array(names))))
    for pg in q.pages:
        for a in pg.get("/Annots", []):
            if a.get("/Dest") is not None: k = where[a.Dest[0].objgen]; del a["/Dest"]; a.A = pikepdf.Dictionary(S=pikepdf.Name.GoTo, D=pikepdf.String("section.%d" % (k + 1)))
    with q.open_outline() as ol: pass
    q.save(path, object_stream_mode=pikepdf.ObjectStreamMode.generate if stream else pikepdf.ObjectStreamMode.disable, **kw)
def render(f): d = tempfile.mkdtemp(dir=W); subprocess.run(["pdftoppm", "-r", "50", "-png", f, os.path.join(d, "p")], capture_output=True); r = [hashlib.md5(open(x, "rb").read()).hexdigest() for x in sorted(glob.glob(d + "/*.png"))]; shutil.rmtree(d); return r
def links(q):
    where = {pg.obj.objgen: i for i, pg in enumerate(q.pages)}; r = []
    for i, pg in enumerate(q.pages):
        for a in pg.get("/Annots", []):
            if a.Subtype == "/Link":
                t = a.get("/Dest"); t = a.A.D if t is None else t
                r.append((i, str(t) if not isinstance(t, pikepdf.Array) else where.get(t[0].objgen) if isinstance(t[0], pikepdf.Object) else "page number %s" % t[0]))
    return r
def marks(q):
    where = {pg.obj.objgen: i for i, pg in enumerate(q.pages)}
    def go(o): return [(x.title, where.get(pikepdf.Array(x.destination)[0].objgen) if x.destination is not None else None, go(x.children)) for x in o]
    with q.open_outline() as ol: return go(ol.root)

if section("pdf"):
    d = folder("pdf"); p = lambda n: os.path.join(d, n)
    pdf(p("a.pdf"), "a", 3); pdf(p("كتاب ب.pdf"), "b", 4); by_name(p("كتاب ب.pdf")); pdf(p("c.pdf"), "c", 5); by_name(p("c.pdf"), False); pdf(p("d.pdf"), "d", 2, (500, 300), False, False)
    src = [p("a.pdf"), p("كتاب ب.pdf"), p("c.pdf"), p("d.pdf"), p("كتاب ب.pdf")]
    new, log, took = merge(*src); o = new[0] if new else ""
    want = sum((render(f) for f in src), [])
    ok("5 PDFs (old and new kinds of index, one twice): %d pages, each drawn exactly like its original, in order (%.1f s)" % (len(want), took), os.path.basename(o) == "a (merged).pdf" and render(o) == want and len(want) == 18, (new, log))
    chk = subprocess.run(["qpdf", "--check", o], capture_output=True, text=True); ok("...the file checks clean", chk.returncode == 0, chk.stdout + chk.stderr)
    q = pikepdf.open(o)
    ok("...every link goes to the page it meant in its own document (by name too)", links(q) == [(0, 2), (3, 6), (7, 11), (12, 13), (14, 17)], links(q))
    m = marks(q); flat = lambda x: sum(([(t, g)] + flat(k) for t, g, k in x), [])
    exp = []; at = 0
    for f, n, c in zip(src, "abcdb", (3, 4, 5, 2, 4)):
        exp.append((os.path.basename(f)[:-4], at)); exp += [] if n == "d" else [("%s chapter %d" % (n, i + 1), at + i) for i in range(c)]; at += c
    ok("...a bookmark for each file, its own bookmarks under it, each to its page", [x[0] for x in m] == [os.path.basename(f)[:-4] for f in src] and flat(m) == exp, (flat(m), exp))
    ff_ = sorted(str(x.V) for x in q.Root.AcroForm.Fields)
    ok("...the forms keep what was typed, no field took another's", ff_ == ["val a", "val b", "val b", "val c"] and len({str(x.T) for x in q.Root.AcroForm.Fields}) == 4, ff_)
    ok("...nothing of the first document claims the whole (title, author)", "/Title" not in q.docinfo and "/Author" not in q.docinfo, dict(q.docinfo))
    # pictures between PDFs
    Image.new("RGB", (400, 300), (200, 30, 30)).save(p("red.png")); Image.new("RGB", (300, 400), (30, 30, 200)).save(p("blue.jpg"))
    new, log, _ = merge(p("a.pdf"), p("red.png"), p("blue.jpg"), p("d.pdf"), p("red.png")); o = new[0] if new else ""
    r = render(o); q = pikepdf.open(o) if o else None
    ok("PDFs and pictures in one PDF: 3 + 2 + 2 + 1 pages in that order", len(r) == 8 and r[:3] == render(p("a.pdf")) and r[5:7] == render(p("d.pdf")) and r[3] == r[7] and [float(x) for x in q.pages[3].MediaBox][2] > 800, (len(r), log))
    new, log, _ = merge(p("red.png"), p("blue.jpg")); ok("pictures alone: one PDF with a page for each", new and len(render(new[0])) == 2, log)
    # attachments, layers
    q = pikepdf.open(p("d.pdf")); q.attachments["note.txt"] = b"hello"; q.save(p("att.pdf"))
    q = pikepdf.open(p("d.pdf")); g = q.make_indirect(pikepdf.Dictionary(Type=pikepdf.Name.OCG, Name=pikepdf.String("secret")))
    q.pages[0].Resources.Properties = pikepdf.Dictionary(L1=g); q.pages[0].contents_add(b"/OC /L1 BDC 1 0 0 rg 0 0 400 200 re f EMC")
    q.Root.OCProperties = pikepdf.Dictionary(OCGs=pikepdf.Array([g]), D=pikepdf.Dictionary(OFF=pikepdf.Array([g]), Order=pikepdf.Array([g]))); q.save(p("layer.pdf"))
    new, log, _ = merge(p("a.pdf"), p("att.pdf"), p("layer.pdf")); o = new[0] if new else ""; q = pikepdf.open(o) if o else None
    ok("an attached file comes along; a hidden layer stays hidden", o and [bytes(a.get_file().read_bytes()) for a in q.attachments.values()] == [b"hello"] and render(o) == render(p("a.pdf")) + render(p("att.pdf")) + render(p("layer.pdf")), log)

if section("pdf whole"):
    d = folder("pdfwhole"); p = lambda n: os.path.join(d, n); N = pikepdf.Name; D = pikepdf.Dictionary; A = pikepdf.Array
    for n in ("form", "att", "bad", "x", "y"): pdf(p(n + ".pdf"), n, 2)
    q = pikepdf.open(p("att.pdf"), allow_overwriting_input=True); q.attachments["note.txt"] = b"hello"; q.save(p("att.pdf"))
    def layer(name, base_off=False, deep=False, color="1 0 0"):
        """a page with a layer that starts hidden and one that shows; deep: the hidden one sits in a drawing used by the page, behind a membership dictionary"""
        pdf(p(name + ".pdf"), name, 1, form=False); q = pikepdf.open(p(name + ".pdf"), allow_overwriting_input=True)
        h, v = [q.make_indirect(D(Type=N.OCG, Name=pikepdf.String(name + x))) for x in (" hidden", " shown")]; pg = q.pages[0]; res = pg.Resources
        res.Properties = D(V=v); pg.contents_add(b"/OC /V BDC 0 0 1 rg 200 60 40 40 re f EMC")
        if deep:
            f = q.make_stream(b"/OC /M BDC %s rg 0 0 300 180 re f EMC" % color.encode()); f.Type = N.XObject; f.Subtype = N.Form; f.BBox = A([0, 0, 300, 400])
            f.Resources = D(Properties=D(M=q.make_indirect(D(Type=N.OCMD, OCGs=A([h]))))); res.XObject = D(F=f); pg.contents_add(b"/F Do")
        else: res.Properties.H = h; pg.contents_add(b"/OC /H BDC %s rg 0 0 300 180 re f EMC" % color.encode())
        q.Root.OCProperties = D(OCGs=A([h, v]), D=D(BaseState=N.OFF, ON=A([v]), Order=A([h, v])) if base_off else D(OFF=A([h]), Order=A([h, v]))); q.save(p(name + ".pdf"))
    layer("lay"); layer("lay2", base_off=True, color="0 1 0"); layer("lay3", deep=True, color="0 1 1")
    # 28 damaged bytes in the middle of what the first page draws, in an otherwise whole file
    import zlib
    q = pikepdf.open(p("bad.pdf"), allow_overwriting_input=True); z = bytearray(zlib.compress(q.pages[0].Contents.read_bytes() + b"".join(b"%d %d m %d 300 l S " % (i, i * 7 % 90, i) for i in range(200)))); m = len(z) // 2; z[m:m + 28] = bytes(range(200, 228))
    q.pages[0].Contents = q.make_stream(b""); q.pages[0].Contents.write(bytes(z), filter=N.FlateDecode); q.save(p("bad.pdf"))
    assert subprocess.run([os.path.join(os.environ["QPDF_DIR"], "bin", "qpdf") if os.environ.get("QPDF_DIR") else "qpdf", "--check", p("bad.pdf")], capture_output=True).returncode == 2
    src = [p(n + ".pdf") for n in ("form", "lay", "att", "bad")]; new, log, _ = merge(*src); o = new[0] if new else ""; q = pikepdf.open(o) if o else None
    ok("28 damaged bytes in one PDF: the others keep their bookmarks, attached file, form and hidden layer; every page drawn as its original",
       q and [x[0] for x in marks(q)] == ["form", "lay", "att", "bad"] and [x[0] for x in marks(q)[3][2]] and list(q.attachments) and render(o) == sum((render(f) for f in src), []) and len(q.Root.OCProperties.D.OFF) == 1, (log, q and marks(q)))
    ok("...and the window names the damaged file, and only that (%s)" % shown(log), "bad.pdf" in shown(log) and "damaged spots" in shown(log) and "weren't" not in shown(log), shown(log))
    src = [p(n + ".pdf") for n in ("x", "lay", "lay2", "lay3", "lay")]; new, log, _ = merge(*src); o = new[0] if new else ""; q = pikepdf.open(o) if o else None
    ok("hidden layers in several PDFs (one in a drawing, one hidden by default, one PDF twice): each stays hidden, each visible one shows", o and render(o) == sum((render(f) for f in src), []), log)
    oc = q.Root.OCProperties if q else None
    ok("...and all of them are in the list of layers, each under its document", oc and sorted(str(g.Name) for g in oc.OCGs) == sorted([n + x for n in ("lay", "lay2", "lay3", "lay") for x in (" hidden", " shown")]) and len(oc.D.OFF) == 4 and [str(g[0]) for g in oc.D.Order] == ["lay", "lay2", "lay3", "lay"], oc)
    # A hidden layer under every name a page can give it, or give the drawing or pattern that uses it: names that mean
    # something in a link or a note mean nothing here.
    def hidden(name, how, key, more=None):
        pdf(p(name), "h", 2, form=False); q = pikepdf.open(p(name), allow_overwriting_input=True); g = q.make_indirect(D(Type=N.OCG, Name=pikepdf.String("secret"))); pg = q.pages[0]; res = pg.Resources; red = b"1 0 0 rg 0 0 300 180 re f"
        if how == "layer": res.Properties = D(); res.Properties[key] = g; pg.contents_add(b"/OC %s BDC %s EMC" % (key.encode(), red))
        else:
            s = q.make_stream(b"/OC /MC0 BDC %s EMC" % red); s.Resources = D(Properties=D(MC0=g)); s.BBox = A([0, 0, 300, 400])
            if how == "drawing": s.Type = N.XObject; s.Subtype = N.Form; res.XObject = D(); res.XObject[key] = s; pg.contents_add(b"%s Do" % key.encode())
            else: s.Type = N.Pattern; s.PatternType = 1; s.PaintType = 1; s.TilingType = 1; s.XStep = 300; s.YStep = 400; res.Pattern = D(); res.Pattern[key] = s; pg.contents_add(b"/Pattern cs %s scn 0 0 300 400 re f" % key.encode())
        q.Root.OCProperties = D(OCGs=A([g]), D=D(OFF=A([g])))
        if more: more(q, g, res)
        q.save(p(name)); return p(name)
    bad = []
    for how in ("layer", "drawing", "pattern"):
        for key in ("/A", "/P", "/Dest", "/Parent", "/StructParent", "/Popup", "/Type0", "/MC0"):
            f = hidden("name.pdf", how, key); new, log, _ = merge(p("x.pdf"), f); q = pikepdf.open(new[0]) if new else None
            same = q and render(new[0]) == render(p("x.pdf")) + render(f); off = q and "/OCProperties" in q.Root and len(q.Root.OCProperties.D.OFF)
            if not same or off != 1: bad.append((how, key, same, off, shown(log)))
    ok("a hidden layer, or what draws it, under the names /A, /P, /Dest, /Parent…: hidden in the result, 24 ways", not bad, bad)
    def untyped(q, g, res): del g["/Type"]
    def unused(q, g, res):   # two pages share their resources; one drawing in them, on the hidden layer, is used by neither
        s = q.make_stream(b"0 0 9 9 re f"); s.Type = N.XObject; s.Subtype = N.Form; s.BBox = A([0, 0, 9, 9]); g2 = q.make_indirect(D(Type=N.OCG, Name=pikepdf.String("never used"))); s.OC = g2; res.XObject = D(Fm9=s); q.Root.OCProperties.OCGs.append(g2); q.Root.OCProperties.D.OFF.append(g2)
        one = q.make_indirect(res); q.pages[0].Resources = one; q.pages[1].Resources = one
    def button(q, g, res):   # a button that shows the layer, and a form field with a part on each page
        b = D(Type=N.Annot, Subtype=N.Widget, FT=N.Btn, Ff=65536, T=pikepdf.String("show"), Rect=A([0, 0, 9, 9]), A=D(S=N.SetOCGState, State=A([N.Toggle, g]))); b = q.make_indirect(b)
        f = q.make_indirect(D(FT=N.Tx, T=pikepdf.String("both"), V=pikepdf.String("v"), Kids=A([]))); kids = [q.make_indirect(D(Type=N.Annot, Subtype=N.Widget, Parent=f, P=q.pages[i].obj, Rect=A([20, 0, 60, 9]))) for i in (0, 1)]
        for k in reversed(kids): f.Kids.append(k)
        q.pages[0].Annots = A([b, kids[0]]); q.pages[1].Annots = A([kids[1]]); q.Root.AcroForm = D(Fields=A([b, f]), DA=pikepdf.String("/Helv 0 Tf 0 g"))
    for what, more in (("that doesn't say it is one", untyped), ("beside a drawing on another one that no page uses", unused), ("with a button that shows it, and a form spread over the pages", button)):
        f = hidden("more.pdf", "layer", "/MC0", more); new, log, _ = merge(p("x.pdf"), f, p("x.pdf")); q = pikepdf.open(new[0]) if new else None
        ok("a hidden layer %s: merged, and hidden" % what, q and render(new[0]) == render(p("x.pdf")) + render(f) + render(p("x.pdf")) and (more is not button or q.pages[2].Annots[0].A.State[1].objgen == q.Root.OCProperties.D.OFF[0].objgen), (log, q and q.Root.get("/OCProperties")))
    # notes in lists with empty places, as some programs leave them
    def gaps(q, g, res):
        note = lambda r, **k: q.make_indirect(D(Type=N.Annot, Subtype=N.Link, Rect=A(r), Border=A([0, 0, 0]), **k)); look = q.make_stream(b"0 1 0 rg 0 0 40 40 re f"); look.Type = N.XObject; look.Subtype = N.Form; look.BBox = A([0, 0, 40, 40]); look.OC = g
        q.pages[0].Annots = A([None, note([0, 0, 9, 9], A=D(S=N.SetOCGState, State=A([N.Toggle, g]))), None, note([9, 9, 19, 19], A=D(S=N.URI, URI=pikepdf.String("https://example.org"))), None, q.make_indirect(D(Type=N.Annot, Subtype=N.Stamp, Rect=A([50, 200, 90, 240]), AP=D(N=look)))])
    # places from which a page can reach a hidden layer but never draws it: no reason to refuse
    def page_action(q, g, res): g2 = off(q); q.pages[0].AA = D(O=D(S=N.SetOCGState, State=A([N.ON, g2])))
    def field_action(q, g, res):
        g2 = off(q); f = q.make_indirect(D(FT=N.Btn, Ff=65536, T=pikepdf.String("b"), AA=D(U=D(S=N.SetOCGState, State=A([N.ON, g2]))), Kids=A([]))); w = q.make_indirect(D(Type=N.Annot, Subtype=N.Widget, Parent=f, Rect=A([0, 0, 9, 9]))); f.Kids.append(w); q.pages[0].Annots = A([w]); q.Root.AcroForm = D(Fields=A([f]))
    def private(q, g, res):
        q.pages[0].PieceInfo = D(Prog=D(Private=D(L=off(q)))); s = q.make_stream(b"0 0 1 rg 200 300 9 9 re f"); s.Type = N.XObject; s.Subtype = N.Form; s.BBox = A([0, 0, 300, 400]); s.PieceInfo = D(Prog=D(Private=D(L=off(q)))); res.XObject = D(Fm7=s); q.pages[0].contents_add(b"/Fm7 Do")
    def no_page(q, g, res):
        look = q.make_stream(b"0 0 9 9 re f"); look.Type = N.XObject; look.Subtype = N.Form; look.BBox = A([0, 0, 9, 9]); look.OC = off(q); f = q.make_indirect(D(FT=N.Tx, T=pikepdf.String("b"), Kids=A([]))); w, lost = [q.make_indirect(D(Type=N.Annot, Subtype=N.Widget, Parent=f, Rect=A([0, 0, 9, 9]))) for _ in (0, 1)]; lost.AP = D(N=look); f.Kids.append(lost); f.Kids.append(w); q.pages[0].Annots = A([w]); q.Root.AcroForm = D(Fields=A([f]))
    def deleted(q, g, res): q.pages[0].Annots = A([q.make_indirect(D(Type=N.Annot, Subtype=N.Link, Rect=A([0, 0, 9, 9]), Border=A([0, 0, 0]), Dest=A([q.make_indirect(D(Type=N.Page, MediaBox=A([0, 0, 9, 9]), Resources=D(Properties=D(x=off(q))))), N.Fit])))])
    def off(q): g2 = q.make_indirect(D(Type=N.OCG, Name=pikepdf.String("other"))); q.Root.OCProperties.OCGs.append(g2); q.Root.OCProperties.D.OFF.append(g2); return g2
    bad = []
    for what, more in (("notes beside empty places", gaps), ("a page's opening action", page_action), ("a form field's action", field_action), ("a program's own data", private), ("a field's part on no page", no_page), ("a link to a deleted page", deleted)):
        f = hidden("more.pdf", "layer", "/MC0", more); new, log, _ = merge(p("x.pdf"), f)
        if not new or render(new[0]) != render(p("x.pdf")) + render(f): bad.append((what, shown(log)))
    ok("hidden layers beside empty places in the list of notes, or named where nothing is drawn (6 ways): merged, and hidden", not bad, bad)
    # layers of which only one shows at a time stay such a group
    def group(name):
        pdf(p(name), "g", 1, form=False); q = pikepdf.open(p(name), allow_overwriting_input=True); g = [q.make_indirect(D(Type=N.OCG, Name=pikepdf.String(name + x))) for x in "ab"]; q.pages[0].Resources.Properties = D(a=g[0], b=g[1])
        q.Root.OCProperties = D(OCGs=A(g), D=D(OFF=A([g[1]]), RBGroups=A([A(g)]), Locked=A([g[0]]), AS=A([D(Event=N.Print, Category=A([N.Print]), OCGs=A([g[1]]))]))); q.save(p(name)); return p(name)
    new, log, _ = merge(group("g1.pdf"), group("g2.pdf")); q = pikepdf.open(new[0]) if new else None; o = q.Root.OCProperties.D if q else {}
    ok("either/or groups and locked layers of each PDF go on", q and [[str(x.Name) for x in b] for b in o.get("/RBGroups", [])] == [["g1.pdfa", "g1.pdfb"], ["g2.pdfa", "g2.pdfb"]] and [str(x.Name) for x in o.get("/Locked", [])] == ["g1.pdfa", "g2.pdfa"], o)
    ok("...and what each says of printing its layers", q and [(str(x.Event), [str(y.Name) for y in x.OCGs]) for x in o.get("/AS", [])] == [("/Print", ["g1.pdfb"]), ("/Print", ["g2.pdfb"])], o)

    # ---- what the documents point to, wherever it is kept
    q = pikepdf.open(p("att.pdf")); q.Root.Names = q.make_indirect(q.Root.Names); q.save(p("att1.pdf")); new, log, _ = merge(p("att1.pdf"), p("x.pdf")); q = pikepdf.open(new[0]) if new else None
    ok("the first PDF's attached file, its list of names an object of its own: still there", q and [bytes(a.get_file().read_bytes()) for a in q.attachments.values()] == [b"hello"], log)
    q = pikepdf.open(p("x.pdf")); q.Root.Dests = q.make_indirect(D(intro=A([q.pages[1].obj, N.Fit]))); q.pages[0].Annots = A([q.make_indirect(D(Type=N.Annot, Subtype=N.Link, Rect=A([0, 0, 9, 9]), Dest=N.intro))]); q.save(p("old.pdf"))
    new, log, _ = merge(p("x.pdf"), p("old.pdf")); q = pikepdf.open(new[0]) if new else None; ok("links by name in an old PDF whose names are an object of their own: they lead there", q and [x for x in links(q) if x[0] == 2] == [(2, 3)], (q and links(q), log))
    pdf(p("yn.pdf"), "yn", 2); by_name(p("yn.pdf")); q = pikepdf.open(p("yn.pdf")); go = lambda: D(S=N.GoTo, D=pikepdf.String("section.2")); page = q.pages[0]; page.Annots = A([]); fields = A([])
    for k in (dict(A=q.make_indirect(go())), dict(A=D(S=N.Hide, T=pikepdf.String("z"), Next=q.make_indirect(A([D(S=N.Hide, T=pikepdf.String("z")), go()])))), dict(AA=D(U=go()))):
        w = q.make_indirect(D(Type=N.Annot, Subtype=N.Widget, FT=N.Btn, Ff=65536, T=pikepdf.String("b%d" % len(fields)), Rect=A([0, 0, 9, 9]), **k)); page.Annots.append(w); fields.append(w)
    q.Root.AcroForm = D(Fields=fields); q.save(p("btn.pdf")); new, log, _ = merge(p("x.pdf"), p("btn.pdf")); q = pikepdf.open(new[0]) if new else None; b = list(q.pages[2].Annots) if q else []
    got = [b[0].A.D, b[1].A.Next[1].D, b[2].AA.U.D] if b else []; ok("buttons that go to a page by name (an action of its own, one after another action, one for a press): each leads there", got and all(isinstance(g, pikepdf.Array) and g[0].objgen == q.pages[3].obj.objgen for g in got), (got, log))
    # the first PDF's form in Adobe's other format, which a reader would show in place of all pages; an Arabic book turns from the right
    q = pikepdf.open(p("x.pdf")); q.Root.AcroForm.XFA = q.make_stream(b"<xdp:xdp xmlns:xdp='http://ns.adobe.com/xdp/'/>"); q.Root.ViewerPreferences = D(Direction=N.R2L); q.save(p("xfa.pdf")); new, log, _ = merge(p("xfa.pdf"), p("y.pdf")); q = pikepdf.open(new[0]) if new else None
    ok("the first PDF's XFA form isn't kept (its ordinary fields are)", q and "/XFA" not in q.Root.AcroForm and len(q.Root.AcroForm.Fields) == 2, log)
    ok("an Arabic book still turns its pages from the right", q and q.Root.get("/ViewerPreferences", D()).get("/Direction") == "/R2L", log)
    # page numbers as printed (i, ii, 1…), and a bookmark's colour and weight
    q = pikepdf.open(p("x.pdf")); q.Root.PageLabels = D(Nums=A([0, D(S=N.r)]))
    first = q.Root.Outlines.First; first.C = A([1, 0, 0]); first.F = 3; q.save(p("lab.pdf")); q = pikepdf.open(p("x.pdf")); q.Root.PageLabels = D(Nums=A([0, D(S=N.D, St=7)])); q.save(p("lab7.pdf"))
    new, log, _ = merge(p("lab.pdf"), p("lab7.pdf")); q = pikepdf.open(new[0]) if new else None; ok("the page numbers each PDF shows go on (i, ii, 7, 8)", q and [str(x.label) for x in q.pages] == ["i", "ii", "7", "8"], (q and [str(x.label) for x in q.pages], log))
    k = q.Root.Outlines.First.First if q else {}; ok("a bookmark keeps its colour, bold and italic", q and [float(x) for x in k.get("/C", [])] == [1, 0, 0] and int(k.get("/F", 0)) == 3, k)

    # the way out when the result can't be read as a whole
    q = pikepdf.open(p("form.pdf"), allow_overwriting_input=True); js = lambda: D(S=N.JavaScript, JS=pikepdf.String("app.alert(1)")); names = q.Root.get("/Names", D())
    names.JavaScript = D(Names=A([pikepdf.String("s"), js()])); q.Root.Names = names; q.Root.OpenAction = js(); q.Root.AA = D(WC=js()); q.Root.PageMode = N.UseAttachments; q.save(p("js.pdf"))
    def quiet(q): return all(k not in q.Root for k in ("/OpenAction", "/AA", "/MarkInfo", "/StructTreeRoot")) and q.Root.get("/PageMode", N.UseNone) == N.UseNone and "/JavaScript" not in q.Root.get("/Names", {}) and "/Dests" not in q.Root.get("/Names", {}) and "/Dests" not in q.Root
    new, log, _ = merge(p("js.pdf"), p("x.pdf")); q = pikepdf.open(new[0]) if new else None; ok("the first PDF's opening action, scripts and names don't speak for the whole", q and quiet(q), log)
    by_name(p("y.pdf")); src = [p("js.pdf"), p("att.pdf"), p("y.pdf")]; new, log, _ = merge(*src, extra=("--merge-pdf-limit", "900")); o = new[0] if new else ""; q = pikepdf.open(o) if o else None
    ok("too many objects to read: every page and the attached file are there, no script, and no link jumps into another document", q and render(o) == sum((render(f) for f in src), []) and [x for x in q.attachments] and quiet(q) and all(isinstance(g, str) or g is None or (i // 2 == g // 2) for i, g in links(q)), log)
    ok("...and the window says what isn't (%s)" % shown(log), "Bookmarks and some links weren't carried over" in shown(log), shown(log))
    new, log, _ = merge(p("x.pdf"), p("lay.pdf"), extra=("--merge-pdf-limit", "900")); ok("...with a hidden layer among them: nothing saved rather than shown (%s)" % shown(log), not new and "lay.pdf" in shown(log) and "hidden" in shown(log), (new, log))
    q = pikepdf.open(p("y.pdf")); kids = q.Root.Pages.Kids; kids.append(kids[0]); q.Root.Pages.Count = 3; q.save(p("odd.pdf"))
    new, log, _ = merge(p("x.pdf"), p("odd.pdf"), p("att.pdf")); q = pikepdf.open(new[0]) if new else None; m = marks(q) if q else []
    ok("one PDF whose own page list can't be followed: its bookmarks stay behind and the window says so; the others keep theirs (%s)" % shown(log), q and [len(x[2]) for x in m][0] > 0 and [len(x[2]) for x in m][2] > 0 and "odd.pdf" in shown(log) and list(q.attachments), (m, log))
    # attached files that qpdf won't copy (a qpdf that refuses this one file's stands in): the others' still come along, and the window says so
    alt = folder("alt"); shutil.copy(EXE, alt); os.makedirs(os.path.join(alt, "engine")); eng = os.path.join(os.path.dirname(EXE), "engine")
    for n in os.listdir(eng): os.symlink(os.path.realpath(os.path.join(eng, n)), os.path.join(alt, "engine", n)) if n != "qpdf" else None
    open(os.path.join(alt, "engine", "qpdf"), "w").write('#!/bin/sh\ncase "$1" in @*) if grep -A1 -e --copy-attachments-from "${1#@}" | grep -q stuck.pdf; then echo "qpdf: stuck" >&2; exit 2; fi;; esac\nexec "%s" "$@"\n' % os.path.join(eng, "qpdf")); os.chmod(os.path.join(alt, "engine", "qpdf"), 0o755)
    shutil.copy(p("att.pdf"), p("stuck.pdf")); new, log, _ = merge(p("x.pdf"), p("stuck.pdf"), p("att.pdf"), exe=os.path.join(alt, "HookNexa.exe")); q = pikepdf.open(new[0]) if new else None
    ok("attached files that can't be copied from one PDF: the others' are there, bookmarks too, and the window names it (%s)" % shown(log), q and len(q.attachments) == 1 and len(marks(q)[1][2]) == 1 and "Attached files weren't carried over from \"stuck.pdf\"" in shown(log), log)
    # a hidden layer whose copy can't be told from the others (a qpdf that names it differently stands in): nothing saved, never shown
    open(os.path.join(alt, "engine", "qpdf"), "w").write('#!/bin/sh\ncase "$*" in *--json-stream-data=none*lay.pdf) "%s" "$@" | sed -e \'s#"/H": "#"/Hx": "#\'; exit 0;; esac\nexec "%s" "$@"\n' % ((os.path.join(eng, "qpdf"),) * 2))
    new, log, _ = merge(p("x.pdf"), p("lay.pdf"), exe=os.path.join(alt, "HookNexa.exe")); ok("a hidden layer that can't be followed: nothing saved rather than shown", not new and "lay.pdf" in shown(log) and "Its hidden layers" in shown(log), (new, log))
    # ...also when the walk over the pages misses it (a result in which it isn't where it should be stands in)
    open(os.path.join(alt, "engine", "qpdf"), "w").write('#!/bin/sh\ncase "$*" in *--json-stream-data=none*joined.pdf) "%s" "$@" | sed -e \'s#"/H": "[0-9]* 0 R"#"/H": null#\'; exit 0;; esac\nexec "%s" "$@"\n' % ((os.path.join(eng, "qpdf"),) * 2))
    new, log, _ = merge(p("x.pdf"), p("lay.pdf"), exe=os.path.join(alt, "HookNexa.exe")); ok("a hidden layer that went unnoticed in the result: nothing saved rather than shown", not new and "lay.pdf" in shown(log) and "Its hidden layers" in shown(log), (new, log))
    # every way a page can draw a hidden layer is seen by this second look alone (a result without its resources and notes stands in: nothing can be paired)
    open(os.path.join(alt, "engine", "qpdf"), "w").write('#!/bin/sh\ncase "$*" in *--json-stream-data=none*joined.pdf) "%s" "$@" | sed -e \'s#"/Resources": #"/Resourcez": #; s#"/Annots": #"/Annotz": #\'; exit 0;; esac\nexec "%s" "$@"\n' % ((os.path.join(eng, "qpdf"),) * 2))
    def form(q, data=b"0 0 9 9 re f", **k): s = q.make_stream(data); s.Type = N.XObject; s.Subtype = N.Form; s.BBox = A([0, 0, 300, 400]); [s.__setitem__("/" + a, b) for a, b in k.items()]; return s
    def on_note(**make): return lambda q, g, res: q.pages[0].__setattr__("Annots", A([None, q.make_indirect(D(Type=N.Annot, Subtype=N.Widget, FT=N.Btn, Rect=A([0, 0, 90, 90]), **{k: v(q, g) for k, v in make.items()}))]))
    uses = lambda q, g: form(q, b"/OC /PieceInfo BDC 0 0 9 9 re f EMC", Resources=D(Properties=D(PieceInfo=g)))
    ways = {"resources": lambda q, g, res: res.__setattr__("Properties", D(PieceInfo=g)), "a membership": lambda q, g, res: res.__setattr__("Properties", D(M=q.make_indirect(D(Type=N.OCMD, OCGs=A([g]))))), "an expression": lambda q, g, res: res.__setattr__("Properties", D(M=D(Type=N.OCMD, VE=A([N.Not, g])))),
            "a drawing": lambda q, g, res: res.__setattr__("XObject", D(PieceInfo=form(q, OC=g))), "a drawing in a drawing": lambda q, g, res: res.__setattr__("XObject", D(A=form(q, Resources=D(XObject=D(P=uses(q, g)))))), "a pattern": lambda q, g, res: res.__setattr__("Pattern", D(P=uses(q, g))),
            "a soft mask": lambda q, g, res: res.__setattr__("ExtGState", D(G=D(SMask=D(S=N.Alpha, G=uses(q, g))))), "a drawn font": lambda q, g, res: res.__setattr__("Font", D(F=D(Type=N.Font, Subtype=N.Type3, Resources=D(Properties=D(x=g))))), "resources of the page tree": lambda q, g, res: (q.Root.Pages.__setattr__("Resources", D(Properties=D(x=g))), q.pages[0].obj.__delitem__("/Resources")),
            "a note": on_note(OC=lambda q, g: g), "a note's look": on_note(AP=lambda q, g: D(N=uses(q, g))), "a note's look by state": on_note(AP=lambda q, g: D(N=D(Off=form(q), On=uses(q, g)))), "a button's picture": on_note(MK=lambda q, g: D(I=uses(q, g))), "a note's window": on_note(Popup=lambda q, g: q.make_indirect(D(Type=N.Annot, Subtype=N.Popup, Rect=A([0, 0, 9, 9]), OC=g)))}
    bad = []
    for what, way in ways.items():
        pdf(p("way.pdf"), "w", 2, form=False); q = pikepdf.open(p("way.pdf"), allow_overwriting_input=True); g = q.make_indirect(D(Type=N.OCG, Name=pikepdf.String("secret"))); q.Root.OCProperties = D(OCGs=A([g]), D=D(OFF=A([g]))); way(q, g, q.pages[0].Resources); q.save(p("way.pdf"))
        new, log, _ = merge(p("x.pdf"), p("way.pdf"), exe=os.path.join(alt, "HookNexa.exe"))
        if new or "Its hidden layers" not in shown(log): bad.append((what, shown(log)))
    ok("...and it sees every way to draw one (%d)" % len(ways), not bad, bad)
    # a form field with a part on each page, each on its own layer, in a result that lists the parts the other way round (stands in): each note is paired where it is, not through its field
    pdf(p("parts.pdf"), "f", 2, form=False); q = pikepdf.open(p("parts.pdf"), allow_overwriting_input=True); g = [q.make_indirect(D(Type=N.OCG, Name=pikepdf.String("part%d" % i))) for i in (0, 1)]; f = q.make_indirect(D(FT=N.Tx, T=pikepdf.String("both"), Kids=A([])))
    for i in (0, 1): w = q.make_indirect(D(Type=N.Annot, Subtype=N.Widget, Parent=f, Rect=A([20, 300, 60, 309]), AP=D(N=form(q, b"1 0 0 rg 0 0 300 400 re f", OC=g[i])))); f.Kids.append(w); q.pages[i].Annots = A([w])
    q.Root.AcroForm = D(Fields=A([f])); q.Root.OCProperties = D(OCGs=A(g), D=D(OFF=A([g[1]]))); q.save(p("parts.pdf"))
    open(os.path.join(alt, "turn.py"), "w").write("import json, sys\nd = json.load(sys.stdin)\nfor o in d['qpdf'][1].values():\n    v = o.get('value')\n    if isinstance(v, dict) and '/FT' in v and '/Kids' in v: v['/Kids'].reverse()\njson.dump(d, sys.stdout, indent=2)\n")
    open(os.path.join(alt, "engine", "qpdf"), "w").write('#!/bin/sh\ncase "$*" in *--json-stream-data=none*joined.pdf) "%s" "$@" | "%s" "%s"; exit 0;; esac\nexec "%s" "$@"\n' % (os.path.join(eng, "qpdf"), sys.executable, os.path.join(alt, "turn.py"), os.path.join(eng, "qpdf")))
    new, log, _ = merge(p("x.pdf"), p("parts.pdf"), exe=os.path.join(alt, "HookNexa.exe")); ok("a form spread over pages, its parts in another order in the result: merged, the right one hidden", new and render(new[0]) == render(p("x.pdf")) + render(p("parts.pdf")), log)
    # a page that goes missing in the last step (a qpdf that drops one stands in)
    open(os.path.join(alt, "engine", "qpdf"), "w").write('#!/bin/sh\n"%s" "$@"; r=$?\ncase "$1" in @*) f="${1#@}"; if grep -q -e --update-from-json "$f"; then o=$(tail -n 1 "$f"); "%s" "$o" --pages . 1-r2 -- "$o.x" && mv "$o.x" "$o"; fi;; esac\nexit $r\n' % ((os.path.join(eng, "qpdf"),) * 2))
    new, log, _ = merge(p("x.pdf"), p("att.pdf"), exe=os.path.join(alt, "HookNexa.exe")); ok("a page lost in the last step: noticed, nothing saved (%s)" % shown(log), not new and "The pages didn't add up" in shown(log), (new, log))
    # links by page number
    q = pikepdf.open(p("y.pdf")); q.pages.append(q.pages[1]); q.pages[0].Annots = A([q.make_indirect(D(Type=N.Annot, Subtype=N.Link, Rect=A([0, 0, 9, 9]), Border=A([0, 0, 0]), Dest=A([1, N.Fit]))), q.make_indirect(D(Type=N.Annot, Subtype=N.Link, Rect=A([9, 9, 19, 19]), Border=A([0, 0, 0]), A=D(S=N.GoTo, D=A([1, N.Fit]))))])
    del q.Root["/Outlines"]; it = q.make_indirect(D(Title=pikepdf.String("by number"), Dest=A([1, N.Fit]))); root = q.make_indirect(D(Type=N.Outlines, First=it, Last=it, Count=1)); it.Parent = root; q.Root.Outlines = root; q.save(p("num.pdf"))
    new, log, _ = merge(p("x.pdf"), p("num.pdf")); q = pikepdf.open(new[0]) if new else None
    ok("links and bookmarks that go by a page's number: counted in their own document", q and [x for x in links(q) if x[0] == 2] == [(2, 3), (2, 3)] and marks(q)[1][2] == [("by number", 3, [])], (q and links(q), q and marks(q), log))
    # one file twice, its link's action an object of its own
    q = pikepdf.open(p("y.pdf")); a = q.pages[0].Annots[0]; a.A = q.make_indirect(a.A); q.save(p("own.pdf")); new, log, _ = merge(p("own.pdf"), p("own.pdf")); q = pikepdf.open(new[0]) if new else None
    ok("one PDF twice: the links of each copy stay inside it", q and links(q) == [(0, 1), (2, 3)], (q and links(q), log))
    for i in (1, 2, 3): Image.new("RGB", (100 * i, 100), (0, 80 * i, 0)).save(p("s%d.png" % i))
    ims = [Image.new("RGB", (300 + 40 * i, 200), c) for i, c in enumerate(("red", "green", "blue"))]; ims[0].save(p("scan.tif"), save_all=True, append_images=ims[1:], compression="tiff_lzw")
    f = [x.convert("1") for x in ims[:2]]; f[0].save(p("fax.tiff"), save_all=True, append_images=f[1:], compression="group4")
    new, log, _ = merge(p("s1.png"), p("scan.tif"), p("s2.png"), p("x.pdf"), p("fax.tiff"), p("s3.png")); q = pikepdf.open(new[0]) if new else None; rr = subprocess.run(["pdftoppm", "-r", "20", "-png", new[0], p("r")]) if new else 0
    mid = [Image.open(x).convert("RGB").getpixel((40, 60)) for x in sorted(glob.glob(p("r-*.png")))]
    ok("a TIFF of three pages and a fax of two among pictures and a PDF: every page, in order, and a bookmark at each file's first page", q and len(q.pages) == 10 and [x[1] for x in marks(q)] == [0, 1, 4, 5, 7, 9] and "10 pages" in told(log)
       and mid[1][0] > 200 and mid[2][1] > 90 and mid[3][2] > 200, (mid, q and marks(q), log))
    small = Image.new("RGB", (30, 20), "red"); ims[1].save(p("prev.tif"), save_all=True, append_images=[small], compression="tiff_lzw"); b = bytearray(open(p("prev.tif"), "rb").read())
    import struct
    e = "<" if b[:2] == b"II" else ">"; at = struct.unpack(e + "I", b[4:8])[0]; at = struct.unpack(e + "I", b[at + 2 + struct.unpack(e + "H", b[at:at + 2])[0] * 12:][:4])[0]; n = struct.unpack(e + "H", b[at:at + 2])[0]
    b[4 + 0:8] = b[4:8]; tags = [bytes(b[at + 2 + i * 12:at + 14 + i * 12]) for i in range(n)]; new_at = len(b); b += struct.pack(e + "H", n + 1) + struct.pack(e + "HHII", 254, 4, 1, 1) + b"".join(tags) + struct.pack(e + "I", 0)   # the second picture says: a small preview
    first = struct.unpack(e + "I", b[4:8])[0]; nx = first + 2 + struct.unpack(e + "H", b[first:first + 2])[0] * 12; b[nx:nx + 4] = struct.pack(e + "I", new_at); open(p("prev.tif"), "wb").write(b)
    new, log, _ = merge(p("prev.tif"), p("s1.png")); ok("a TIFF with a small preview of itself: one page, not two", new and len(pikepdf.open(new[0]).pages) == 2 and "2 pages" in told(log), log)
    ims[0].save(p("big.tif"), big_tiff=True); new, log, _ = merge(p("s1.png"), p("big.tif")); ok("a BigTIFF: not called damaged, the reason is its format", not new and "BigTIFF" in log and "Damaged" not in log, (new, log))
    new, log, _ = merge(p("scan.tif"), p("s1.png")); ok("...the same in a PDF of pictures only", new and len(pikepdf.open(new[0]).pages) == 4, log)
    b = open(p("x.pdf"), "rb").read(); open(p("pad.pdf"), "wb").write(b + b"\0" * 5000); new, log, _ = merge(p("y.pdf"), p("pad.pdf")); ok("empty bytes after a PDF's end: not taken for damage", new and render(new[0]) == render(p("y.pdf")) + render(p("x.pdf")), log)

if section("pdf refused"):
    d = folder("pdfbad"); p = lambda n: os.path.join(d, n); pdf(p("a.pdf"), "a", 3)
    E = lambda **k: pikepdf.Encryption(R=6, **k)
    q = pikepdf.open(p("a.pdf")); q.save(p("pw.pdf"), encryption=E(user="x", owner="y")); q.save(p("no.pdf"), encryption=E(user="", owner="y", allow=pikepdf.Permissions(modify_assembly=False, modify_other=False))); q.save(p("open.pdf"), encryption=E(user="", owner="y", allow=pikepdf.Permissions(modify_assembly=True)))
    b = open(p("a.pdf"), "rb").read(); open(p("half.pdf"), "wb").write(b[:len(b) * 6 // 10]); i = b.rindex(b"xref\n0"); open(p("index.pdf"), "wb").write(b[:i + 40] + b"9" * 60 + b[i + 100:]); open(p("junk.pdf"), "wb").write(b"%PDF-1.7\n" + os.urandom(5000))
    pdf(p("big.pdf"), "g", 30); pb = pikepdf.open(p("big.pdf")); pb.save(p("lin.pdf"), linearize=True); b = open(p("lin.pdf"), "rb").read(); open(p("linhalf.pdf"), "wb").write(b[:len(b) // 2])
    for n, say in (("pw.pdf", "Password-protected"), ("no.pdf", "doesn't allow merging"), ("half.pdf", "Damaged or incomplete"), ("linhalf.pdf", "Damaged or incomplete"), ("junk.pdf", "Damaged or incomplete")):
        new, log, _ = merge(p("a.pdf"), p(n)); ok("%s: nothing made, a clear message (%s)" % (n, say), not new and say in log, (new, log))
    new, log, _ = merge(p("a.pdf"), p("open.pdf")); ok("an encrypted PDF that anyone may open and merge: merged, the result opens freely", new and not pikepdf.open(new[0]).is_encrypted and render(new[0]) == render(p("a.pdf")) * 2, log)
    q.save(p("noprint.pdf"), encryption=E(user="", owner="y", allow=pikepdf.Permissions(modify_assembly=True, print_lowres=False, print_highres=False, extract=False))); q.save(p("noform.pdf"), encryption=E(user="", owner="y", allow=pikepdf.Permissions(modify_assembly=True, modify_form=False)))
    new, log, _ = merge(p("a.pdf"), p("noprint.pdf"), p("noform.pdf")); z = pikepdf.open(new[0]) if new else None; al = z.allow if z else None
    ok("PDFs that may be merged, but one not printed or copied and one not filled in: the result keeps all three limits, and only those, and it is said before the start",
       z and z.is_encrypted and not (al.print_lowres or al.print_highres or al.extract or al.modify_form) and al.modify_assembly and al.accessibility and al.modify_annotation and "such as no printing" in told(log) and render(new[0]) == render(p("a.pdf")) * 3, (al, log))
    free = False
    for pw in ("y", "", "0", "owner", "HookNexa"):
        try: free = free or pikepdf.open(new[0], password=pw).owner_password_matched
        except pikepdf.PasswordError: pass
    ok("...and nobody can lift them with a known password", not free)
    new, log, _ = merge(p("a.pdf"), p("index.pdf")); ok("a PDF with a broken index: repaired in the result, all its pages there", new and render(new[0]) == render(p("a.pdf")) * 2, log)

if section("pdf many"):
    d = folder("pdfmany"); fs = []
    for i in range(1, 301): f = os.path.join(d, "invoice number %d for a customer with a long name.pdf" % i); pdf(f, "n%d" % i, 1 + i % 3, form=i % 5 == 0); fs.append(f)
    by_name(fs[1]); new, log, took = merge(*fs); o = new[0] if new else ""
    n = sum(1 + i % 3 for i in range(1, 301)); q = pikepdf.open(o) if o else None
    ok("300 PDFs: %d pages in %.0f s, the first and last page right, 300 bookmarks" % (n, took), q and len(q.pages) == n and len(marks(q)) == 300 and marks(q)[-1][1] == n - 1 - 300 % 3 and all(a[1] is not None for a in links(q)), log[-500:])

if section("stopped"):
    d = folder("stop"); p = lambda n: os.path.join(d, n); clip(p("a.mp4"), 40, size="1280x720"); clip(p("b.mp4"), 40, size="640x360"); clip(p("c.mp4"), 40, size="640x360"); clip(p("d.mp4"), 40, size="640x360")
    tmp = lambda: [x for x in os.listdir(d) if x.startswith("~")]
    journal = os.path.join(CFG, "merge.json")
    for what, fs, at in (("while re-encoding", ["a.mp4", "b.mp4"], 3), ("while copying", ["b.mp4", "c.mp4", "d.mp4"], 40)):
        new, log, took = merge(*[p(x) for x in fs], extra=("--merge-cancel-at", str(at)))
        ms = next((int(l.split("stopped ")[1].split()[0]) for l in log.splitlines() if "ms after Cancel" in l), 99999)
        ok("Cancel %s: stopped after %d ms, nothing left behind, no result" % (what, ms), ms < 3000 and not new and not tmp() and not os.path.exists(journal) and "Saved:" not in log, (new, log))
    # killed half-way: the working folder stays, and the next start removes it - and only it
    e = app_env(); os.makedirs(p("~hooknexa-0123456789ab")); open(p("~hooknexa-0123456789ab/mine.txt"), "w").write("not HookNexa's")
    k = subprocess.Popen(["mono", EXE, "--portable", "--background", "--merge-now", "--", p("a.mp4"), p("b.mp4")], env=e, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    for _ in range(300):
        if len(tmp()) > 1 and any(glob.glob(p(t) + "/s*.mp4") for t in tmp()): break
        time.sleep(0.1)
    time.sleep(1); os.killpg(k.pid, signal.SIGKILL); k.wait(); left = len(tmp())
    pdf(p("x.pdf"), "x", 1); pdf(p("y.pdf"), "y", 1); merge(p("x.pdf"), p("y.pdf"))
    ok("killed half-way: %d working folder left, removed at the next start; a folder of somebody else's stays" % (left - 1), left == 2 and tmp() == ["~hooknexa-0123456789ab"] and os.path.exists(p("~hooknexa-0123456789ab/mine.txt")) and not os.path.exists(journal), (left, tmp()))
    # an engine that is stopped, a working folder that is taken away: not the file's fault
    def meanwhile(act, *files):
        os.remove(LOG); had = set(os.listdir(d)); k = subprocess.Popen(["mono", EXE, "--portable", "--background", "--lang", "en", "--merge-now", "--"] + list(files), env=app_env(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(400):
            w = [x for x in tmp() if glob.glob(p(x) + "/s*.mp4")]
            if w: break
            time.sleep(0.05)
        time.sleep(0.3); act(p(w[0])); k.wait(timeout=200); return set(os.listdir(d)) - had, open(LOG, encoding="utf-8-sig").read()
    def stop(w):
        for q in glob.glob("/proc/[0-9]*/cmdline"):
            try:
                if os.path.basename(w).encode() in open(q, "rb").read(): os.kill(int(q.split("/")[2]), signal.SIGKILL)
            except OSError: pass
    for what, act in (("the engine is stopped from outside", stop), ("the working folder is taken away", lambda w: shutil.rmtree(w))):
        left, log = meanwhile(act, p("a.mp4"), p("b.mp4")); ok("%s: it says the merge stopped, and blames no file (%s)" % (what, shown(log)), not left and "stopped before it finished" in shown(log) and "Damaged" not in log, (left, log))
    # uninstalling after a merge that was cut off: its folder goes too, nobody else's does
    home = os.path.join(W, "gone"); cfg = os.path.join(home, ".config", "HookNexa"); os.makedirs(cfg); docs = folder("docs"); mine, other, link = [os.path.join(docs, "~hooknexa-%012x" % i) for i in (1, 2, 3)]
    for x in (mine, other): os.makedirs(x); open(os.path.join(x, "out.mp4"), "w").write("x")
    os.makedirs(os.path.join(docs, "real")); open(os.path.join(docs, "real", "out.mp4"), "w").write("mine"); os.symlink(os.path.join(docs, "real"), link)
    open(os.path.join(cfg, "merge.json"), "w").write(json.dumps([{"owner": "999999.t1", "dir": mine}, {"owner": "999999.t1", "dir": link}, {"owner": "999999.t1", "dir": docs}])); open(os.path.join(cfg, "settings.ini"), "w").write("lang=en\n")
    k = subprocess.Popen(["mono", EXE, "--uninstall"], env=app_env(home), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(60):
        if k.poll() is not None or not os.path.exists(cfg): break
        subprocess.run(["xdotool", "search", "--name", "^Remove HookNexa$", "mousemove", "--window", "%1", "20", "20", "click", "1"], capture_output=True); time.sleep(0.5)
    time.sleep(0.5); k.kill(); k.wait()
    ok("uninstalled after a merge that was cut off: its hidden folder goes, another folder of that kind, a link and the documents stay", not os.path.exists(cfg) and not os.path.exists(mine) and os.path.exists(os.path.join(other, "out.mp4")) and open(os.path.join(docs, "real", "out.mp4")).read() == "mine", (os.path.exists(cfg), os.listdir(docs)))
    # a file that goes away between adding and merging can't be timed here (--test does it); gone before:
    new, log, _ = merge(p("b.mp4"), p("not there.mp4")); ok("a file that isn't there: left out, and one file alone isn't merged", not new and "Add at least one more" in log, (new, log))
    new, log, _ = merge(p("b.mp4"), p("x.pdf")); ok("a video with a PDF: the PDF stays out", not new, (new, log))

if section("display scale"):
    for scale in ("1.25", "1.5"):
        for lang in ("ar", "en"):
            r = subprocess.run(["mono", EXE, "--portable", "--uitest", "--layout-only", "--lang", lang, "--test-scale", scale], env=app_env(), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300).stdout
            rows = [l for l in r.splitlines() if "layout, Merge" in l]; n = len(rows); bad = [l for l in rows if not l.startswith("PASS")]   # (Setup and the guide ask the display itself, which stays at 100 % here)
            ok("the Merge page as on a display at %d %%, %s: every state fits, nothing is cut (%d states)" % (float(scale) * 100, lang, n), n >= 24 and not bad, bad[:3])

if section("full disk"):
    m = folder("small"); r = subprocess.run(["mount", "-t", "tmpfs", "-o", "size=6m", "tmpfs", m], capture_output=True)
    if r.returncode != 0: print("INFO no small disk could be made here (needs root): not tested")
    else:
        try:
            for i in (1, 2): ff("-f", "lavfi", "-i", "testsrc2=s=640x360:r=30:d=4,noise=alls=40:allf=t", "-c:v", "libx264", "-b:v", "4M", "-pix_fmt", "yuv420p", os.path.join(m, "%d.mp4" % i))
            new, log, _ = merge(os.path.join(m, "1.mp4"), os.path.join(m, "2.mp4"))
            ok("a full disk: said plainly, nothing left behind", not new and "enough space" in log and len(os.listdir(m)) == 2, (os.listdir(m), log))
        finally: subprocess.run(["umount", m])

shutil.rmtree(W, ignore_errors=True)
print("ALL PASSED" if fails == 0 else "%d FAILED" % fails); sys.exit(1 if fails else 0)
