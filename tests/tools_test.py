# Convert / Compress pages and Explorer's right-click menu, end to end: HookNexa.exe --convert <format> / --compress <files>
# runs the real ffmpeg (FFMPEG_DIR, the same "master" build HookNexa installs on Windows). Checks every result with ffprobe,
# that the original file is never touched, that nothing temporary is left behind, and that names never clash.
# Run: FFMPEG_DIR=... python3 tests/tools_test.py   (after tests/build-mono.sh)
import glob, hashlib, json, os, shutil, subprocess, sys, tempfile, time, uuid
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from e2e import EXE, HOME, PROG, FFMPEG, FFPROBE, settings, app_env

W = os.path.join(tempfile.gettempdir(), "hooknexa-tools")
fails = 0
def ok(name, cond, extra=""):
    global fails
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "   " + str(extra))); fails += not cond

def ff(*a): subprocess.run([FFMPEG, "-hide_banner", "-loglevel", "error", "-y"] + list(a), check=True)
def probe(f):
    r = subprocess.run([FFPROBE, "-v", "error", "-count_packets", "-show_entries", "stream=codec_type,codec_name,width,height,nb_read_packets:stream_disposition=attached_pic:format=duration",
                        "-of", "json", f], capture_output=True, text=True)
    try: return json.loads(r.stdout)
    except ValueError: return {}
def vstream(f): return next((s for s in probe(f).get("streams", []) if s.get("codec_type") == "video" and not s.get("disposition", {}).get("attached_pic")), {})
def astream(f): return next((s for s in probe(f).get("streams", []) if s.get("codec_type") == "audio"), {})
def dur(f):
    try: return float(probe(f).get("format", {}).get("duration", 0))
    except ValueError: return 0.0
def md5(f): return hashlib.md5(open(f, "rb").read()).hexdigest()

def hooknexa(*args, timeout=240):
    env = app_env()
    t0 = time.time()
    p = subprocess.run(["mono", EXE, "--portable", "--background"] + list(args), env=env, timeout=timeout, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return round(time.time() - t0, 1)

shutil.rmtree(W, ignore_errors=True); os.makedirs(W)
settings(lang="ar")
src = lambda n: os.path.join(W, n)
ff("-f", "lavfi", "-i", "testsrc2=size=640x360:rate=25:duration=4", "-f", "lavfi", "-i", "sine=frequency=330:duration=4", "-c:v", "libx264", "-c:a", "aac", "-shortest", src("trip.mov"))
ff("-f", "lavfi", "-i", "testsrc2=size=320x240:rate=25:duration=3", "-f", "lavfi", "-i", "sine=frequency=500:duration=3", "-c:v", "libvpx-vp9", "-c:a", "libopus", "-shortest", src("clip.webm"))
ff("-f", "lavfi", "-i", "sine=frequency=440:duration=4", "-c:a", "libmp3lame", "-q:a", "4", src("plain.mp3"))
ff("-i", src("plain.mp3"), "-i", os.path.join(os.path.dirname(EXE), "..", "..", "docs", "icon.png"), "-map", "0", "-map", "1", "-c", "copy", "-id3v2_version", "3", "-disposition:v:0", "attached_pic", src("talk.mp3"))
ff("-f", "lavfi", "-i", "sine=frequency=220:duration=3", src("voice.wav"))
ff("-f", "lavfi", "-i", "color=c=red@0.0:s=64x48,format=rgba", "-vf", "drawbox=x=16:y=12:w=32:h=24:color=blue@1:t=fill", "-frames:v", "1", src("logo.png"))
ff("-f", "lavfi", "-i", "testsrc2=size=120x90:rate=10:duration=1.5", "-loop", "0", "-c:v", "libwebp_anim", "-q:v", "70", src("sticker.webp"))
ff("-f", "lavfi", "-i", "testsrc2=size=100x80:rate=10:duration=1", "-loop", "0", src("dance.gif"))
ff("-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=30:duration=5", "-vf", "noise=alls=30:allf=t", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "20", src("hd.mp4"))
ff("-f", "lavfi", "-i", "testsrc2=size=640x360:rate=30:duration=8", "-f", "lavfi", "-i", "sine=frequency=300:duration=8", "-vf", "noise=alls=60:allf=t+u",
   "-c:v", "libx264", "-preset", "ultrafast", "-crf", "6", "-c:a", "aac", "-b:a", "320k", "-shortest", src("big.mp4"))   # over 10 MB
# a phone photo: quality 95, stored sideways with an "turn it" note (EXIF orientation 6) and a date taken
from PIL import Image
im = Image.new("RGB", (1600, 1200)); px = im.load()
import random; random.seed(3)
for y in range(0, 1200, 4):
    for x in range(0, 1600, 4):
        c = ((x * 255) // 1600, (y * 255) // 1200, random.randint(60, 200))
        for dy in range(4):
            for dx in range(4): px[x + dx, y + dy] = c
ex = Image.Exif(); ex[0x0112] = 6; ex[0x0132] = "2026:07:01 10:20:30"
im.save(src("phone.jpg"), quality=95, subsampling=0, exif=ex.tobytes())
shot = Image.new("RGB", (900, 600), (246, 246, 248))
from PIL import ImageDraw
d = ImageDraw.Draw(shot)
for i in range(18): d.rectangle([30, 20 + i * 32, 600, 40 + i * 32], fill=(40 + i * 9, 90, 170)); d.text((620, 22 + i * 32), "Item %d" % i, fill=(10, 10, 10))
shot.save(src("screen.png"), compress_level=1)
import docx
doc = docx.Document(); doc.add_heading("Trip report", 0); doc.add_paragraph("Photos from the trip."); doc.add_picture(src("phone.jpg"))
doc.save(src("report.docx"))
before = {f: (md5(f), os.path.getmtime(f)) for f in glob.glob(W + "/*")}

took = hooknexa("--convert", "mp4", src("trip.mov"))
o = src("trip.mp4")
ok("MOV -> MP4: same H.264 picture copied (no quality loss), sound AAC, same length (%ss)" % took,
   vstream(o).get("codec_name") == "h264" and astream(o).get("codec_name") == "aac" and abs(dur(o) - 4) < 0.3, probe(o))
hooknexa("--convert", "mp4", src("clip.webm"))
o = src("clip.mp4")
ok("WebM (VP9/Opus) -> MP4 that plays everywhere (H.264/AAC)", vstream(o).get("codec_name") == "h264" and astream(o).get("codec_name") == "aac", probe(o))
hooknexa("--convert", "mp3", src("trip.mov"))
o = src("trip.mp3")
ok("video -> MP3: sound only, full length", astream(o).get("codec_name") == "mp3" and not vstream(o) and abs(dur(o) - 4) < 0.3, probe(o))
hooknexa("--convert", "gif", src("trip.mov"))
o = src("trip.gif"); v = vstream(o)
ok("video -> animated GIF (480 px wide at most, many frames)", v.get("codec_name") == "gif" and int(v.get("width", 0)) <= 480 and int(v.get("nb_read_packets", 0)) > 20, v)
hooknexa("--convert", "mp4v", src("talk.mp3"))
o = src("talk.mp4"); v = vstream(o)
ok("sound with a cover -> MP4 video showing the cover, same length", v.get("codec_name") == "h264" and astream(o).get("codec_name") == "aac" and abs(dur(o) - dur(src("talk.mp3"))) < 0.7, probe(o))
hooknexa("--convert", "mp4v", src("voice.wav"))
o = src("voice.mp4"); v = vstream(o)
ok("sound without a cover -> MP4 with a moving sound wave (1280x720)", v.get("codec_name") == "h264" and v.get("width") == 1280, v)
hooknexa("--convert", "m4a", src("talk.mp3"))
o = src("talk.m4a")
ok("MP3 -> M4A keeps the cover picture", astream(o).get("codec_name") == "aac" and any(s.get("disposition", {}).get("attached_pic") for s in probe(o).get("streams", [])), probe(o))
hooknexa("--convert", "jpg", src("logo.png"))
o = src("logo.jpg")
px = subprocess.run([FFMPEG, "-v", "error", "-i", o, "-vf", "crop=1:1:0:0", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
ok("see-through PNG -> JPG on white (not black)", vstream(o).get("codec_name") == "mjpeg" and len(px) == 3 and min(px) > 230, list(px))
hooknexa("--convert", "gif", src("sticker.webp"))
o = src("sticker.gif"); v = vstream(o)
ok("animated WebP sticker -> GIF that moves (all 15 frames)", v.get("codec_name") == "gif" and int(v.get("nb_read_packets", 0)) == 15, v)
hooknexa("--convert", "mp4", src("sticker.webp"))
o = src("sticker.mp4"); v = vstream(o)
ok("animated WebP -> MP4 video", v.get("codec_name") == "h264" and int(v.get("nb_read_packets", 0)) == 15, v)
hooknexa("--convert", "webp", src("dance.gif"))
o = src("dance.webp"); v = vstream(o)
ok("GIF -> animated WebP", v.get("codec_name") in ("webp_anim", "webp") and os.path.getsize(o) > 0 and open(o, "rb").read(64).find(b"ANIM") > 0, v)
took = hooknexa("--compress", src("hd.mp4"))
o = src("hd (مضغوط).mp4"); v = vstream(o)
ok("Compress: a new AV1 file, clearly smaller (%d%%), named '(مضغوط)' (%ss)" % (100 - os.path.getsize(o) * 100 // os.path.getsize(src("hd.mp4")) if os.path.exists(o) else 0, took),
   v.get("codec_name") == "av1" and os.path.getsize(o) < os.path.getsize(src("hd.mp4")) * 0.9, probe(o))
n = len(glob.glob(W + "/*"))
hooknexa("--compress", o)
ok("Compress an AV1 video again: nothing new (already the smallest kind)", len(glob.glob(W + "/*")) == n, sorted(os.listdir(W)))
took = hooknexa("--compress-to", "small", src("hd.mp4"))
o = src("hd (مضغوط) (2).mp4")
ok("Compress 'as small as possible': AV1, smaller than 'same quality' (%ss)" % took,
   vstream(o).get("codec_name") == "av1" and os.path.getsize(o) < os.path.getsize(src("hd (مضغوط).mp4")), probe(o))
took = hooknexa("--compress-to", "t10", src("big.mp4"), timeout=600)
o = src("big (مضغوط).mp4"); v = vstream(o)
ok("Compress to 10 MB: %.1f MB -> %.2f MB (at most 10), H.264 + AAC that play everywhere (%ss)" % (os.path.getsize(src("big.mp4")) / 1e6, os.path.getsize(o) / 1e6 if os.path.exists(o) else 0, took),
   os.path.exists(o) and 5e6 < os.path.getsize(o) <= 10e6 and v.get("codec_name") == "h264" and astream(o).get("codec_name") == "aac" and abs(dur(o) - 8) < 0.5, probe(o))
ok("...and x264's notes between the two passes are gone", not glob.glob(os.path.join(tempfile.gettempdir(), "hooknexa-2pass-*")))
n = len(glob.glob(W + "/*"))
hooknexa("--compress-to", "t10", src("trip.mov"))
ok("Compress to 10 MB a file already under it: nothing new", len(glob.glob(W + "/*")) == n)
hooknexa("--compress", src("voice.wav"))
o = src("voice (مضغوط).flac")
ok("Compress WAV: FLAC, the same sound without loss, smaller", astream(o).get("codec_name") == "flac" and abs(dur(o) - 3) < 0.2 and os.path.getsize(o) < os.path.getsize(src("voice.wav")), probe(o))
n = len(glob.glob(W + "/*"))
hooknexa("--compress", src("talk.mp3"))
ok("Compress an MP3 at a modest rate: left as it is (with the reason in Details)", len(glob.glob(W + "/*")) == n)
hooknexa("--compress", src("phone.jpg"))
o = src("phone (مضغوط).jpg")
oi = Image.open(o) if os.path.exists(o) else None
ok("Compress a phone photo: much smaller (%d%%), upright, date taken kept" % (100 - os.path.getsize(o) * 100 // os.path.getsize(src("phone.jpg")) if oi else 0),
   oi is not None and os.path.getsize(o) < os.path.getsize(src("phone.jpg")) * 0.7 and oi.size == (1200, 1600) and oi.getexif().get(0x0112) == 1 and oi.getexif().get(0x0132) == "2026:07:01 10:20:30",
   (oi.size, dict(oi.getexif())) if oi else None)
hooknexa("--compress", src("screen.png"))
o = src("screen (مضغوط).png")
raw = lambda f: subprocess.run([FFMPEG, "-v", "error", "-i", f, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
ok("Compress a screenshot: a palette PNG, smaller, every pixel exactly the same", os.path.exists(o) and os.path.getsize(o) < os.path.getsize(src("screen.png")) and raw(o) == raw(src("screen.png")))
took = hooknexa("--compress", src("report.docx"))
o = src("report (مضغوط).docx")
okdoc = False
try: okdoc = len(docx.Document(o).inline_shapes) == 1 and "Trip report" in docx.Document(o).paragraphs[0].text
except Exception as e: okdoc = str(e)
ok("Compress a Word file: its photo made smaller, the document still opens with the same text (%ss)" % took,
   okdoc is True and os.path.getsize(o) < os.path.getsize(src("report.docx")) * 0.7, (okdoc, os.path.getsize(o) if os.path.exists(o) else 0))
hooknexa("--convert", "pdf", src("phone.jpg"), src("screen.png"), src("logo.png"))
pdfs = glob.glob(W + "/phone*.pdf")
pages = subprocess.run(["qpdf", "--show-npages", pdfs[0]], capture_output=True, text=True).stdout.strip() if pdfs else ""
chk = subprocess.run(["qpdf", "--check", pdfs[0]], capture_output=True, text=True).returncode if pdfs else 1
ok("3 pictures -> ONE PDF with 3 pages that checks clean", len(pdfs) == 1 and pages == "3" and chk == 0, (pdfs, pages, chk))
if pdfs:
    subprocess.run(["pdftoppm", "-r", "20", "-f", "1", "-l", "1", "-png", pdfs[0], src("page")], check=False)
    pg = glob.glob(src("page*.png"))
    ok("...the photo's page is portrait (it was turned upright)", bool(pg) and Image.open(pg[0]).size[1] > Image.open(pg[0]).size[0], pg)
    for f in pg: os.remove(f)
if shutil.which("soffice"):
    took = hooknexa("--convert", "pdf", src("report.docx"), timeout=300)
    o = src("report.pdf")
    ok("Word file -> PDF (LibreOffice here; Microsoft Office on a PC that has it) (%ss)" % took,
       os.path.exists(o) and subprocess.run(["qpdf", "--check", o], capture_output=True).returncode == 0, o)
else:
    print("SKIP Word file -> PDF (LibreOffice isn't installed here)")
hooknexa("--convert", "mp4", src("trip.mov"))
ok("same conversion twice: 'trip (2).mp4', the first one kept", os.path.exists(src("trip (2).mp4")) and os.path.exists(src("trip.mp4")))
hooknexa("--convert", "mp3", src("clip.webm"), src("voice.wav"))
ok("several files at once (like a multi-select in Explorer)", astream(src("clip.mp3")).get("codec_name") == "mp3" and astream(src("voice.mp3")).get("codec_name") == "mp3")
hooknexa("--convert", "png", "/etc/passwd", src("nope.mov"))
ok("not media / missing files: nothing happens", not glob.glob(W + "/passwd*") and not glob.glob(W + "/nope*"))
ok("originals never changed", all(md5(f) == m and os.path.getmtime(f) == t for f, (m, t) in before.items()), [f for f, (m, t) in before.items() if md5(f) != m])
ok("nothing temporary left behind", not glob.glob(W + "/~hooknexa-*"), glob.glob(W + "/~hooknexa-*"))

# a picture the extension read from a page (blob:, e.g. a WhatsApp Web sticker): the host writes <private folder>\hooknexa_in_<id>.webp
dest = os.path.join(W, "downloads"); os.makedirs(dest)
settings(dir=dest, gif="1")
_priv = os.path.join(HOME, ".local", "share", "HookNexa", "private"); os.makedirs(_priv, exist_ok=True)   # the host's private folder
inf = os.path.join(_priv, "hooknexa_in_" + uuid.uuid4().hex + ".webp")
shutil.copy(src("sticker.webp"), inf)
if os.path.exists(PROG): os.remove(PROG)
p = subprocess.Popen(["mono", EXE, "--portable", "--background", "--in-file", inf], env=app_env(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
state, t0 = None, time.time()
while time.time() - t0 < 60:
    time.sleep(0.25)
    try: prog = json.load(open(PROG, encoding="utf-8")); state = prog.get("state")
    except Exception: continue
    if state in ("done", "error"): break
p.kill(); p.wait()
got = glob.glob(dest + "/*")
ok("sticker from a page: saved in the download folder as a moving GIF, the card points at it",
   state == "done" and len(got) == 1 and got[0].endswith(".gif") and int(vstream(got[0]).get("nb_read_packets", 0)) == 15 and prog.get("file") == got[0], (state, got))
ok("...and the temporary copy is gone", not os.path.exists(inf))
print("ALL PASSED" if not fails else "%d FAILED" % fails)
sys.exit(1 if fails else 0)
