# What a site sends is not what it says it is: a "video" that is really a manifest (DASH, HLS) naming a file on this PC. Whatever way the
# user takes it - Video, with subtitles, Audio only, a GIF, compressed, a part of it, joined from two streams, with a cover, a list -
# nothing HookNexa starts may open that file, and nothing of it may be in the result. Judged by effect: the kernel says who opened the
# file (inotify), never the command line. Every case also proves the app ran and fetched the bait. Then real HLS and DASH streams, as
# sites serve them, must still come out whole, also those that ffmpeg itself downloads (a part, a live stream).
# Run: FFMPEG_DIR=... xvfb-run -a python3 tests/hostile_site_test.py [part of a case's name]   (after tests/build-mono.sh; needs yt-dlp, and gallery-dl for its part)
import ctypes, glob, http.server, importlib.util, json, os, re, shutil, stat, struct, subprocess, sys, tempfile, threading
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
W = os.path.join(tempfile.gettempdir(), "hooknexa-hostile"); shutil.rmtree(W, ignore_errors=True); os.makedirs(W + "/private"); os.makedirs(W + "/app/engine")
import e2e
from e2e import FFMPEG, FFPROBE
only = sys.argv[1] if len(sys.argv) > 1 else ""
fails = 0
def ok(name, cond, extra=""):
    global fails
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "   " + str(extra)[:1500])); sys.stdout.flush(); fails += not cond

# the app in a folder of its own, with a gallery-dl that notes how it was started
src = e2e.EXE; e2e.EXE = W + "/app/HookNexa.exe"; shutil.copy(src, e2e.EXE)
for f in os.listdir(os.path.dirname(src) + "/engine"):
    if f != "guard": shutil.copy(os.path.dirname(src) + "/engine/" + f, W + "/app/engine/" + f, follow_symlinks=False)
GDL = importlib.util.find_spec("gallery_dl") is not None
with open(W + "/app/engine/gallery-dl.exe", "w") as f:   # (over 1 MB: the app takes a smaller one for a broken download)
    f.write("#!%s\nimport json, os, shutil, sys\nfor i, a in enumerate(sys.argv):\n    if a.endswith('gallery-dl.json'): shutil.copy(a, %r); sys.argv[i] = %r\njson.dump([sys.argv[1:], dict(os.environ)], open(%r, 'w'))\nsys.exit(64)\n" % (sys.executable, W + "/given.json", W + "/given.json", W + "/gallery.json") + "#" * 1100000)
os.chmod(W + "/app/engine/gallery-dl.exe", 0o755)

def ff(*a): subprocess.run([FFMPEG, "-hide_banner", "-loglevel", "error", "-y"] + list(a), check=True)
def streams(f, *more): return subprocess.run([FFPROBE, "-v", "error", *more, "-show_entries", "stream=codec_name,width", "-of", "csv=p=0", "file:" + f], capture_output=True, text=True).stdout.split()
REAL = ("-format_whitelist", "mov,matroska,avi,mpegts,mp3,aac,ogg,wav,flac,gif")   # this check itself never follows a manifest
def log():
    try: return open(os.path.join(e2e.CFG, "hooknexa.log"), encoding="utf-8-sig").read()[-700:]
    except OSError: return ""
def length(f):
    try: return float(subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", "file:" + f], capture_output=True, text=True).stdout)
    except ValueError: return 0
SECRET = W + "/private/real.mp4"; MARK = "secret-7c41"   # 334 pixels wide: nothing else here is
ff("-f", "lavfi", "-i", "testsrc2=s=334x188:r=10:d=2", "-f", "lavfi", "-i", "sine=d=2", "-c:v", "libx264", "-g", "10", "-c:a", "aac", "-metadata", "title=" + MARK, "-movflags", "+frag_keyframe+empty_moov+default_base_moof", SECRET)
ff("-i", SECRET, "-c", "copy", W + "/private/real.ts")

# who opens it: inotify, straight from the kernel
libc = ctypes.CDLL(None, use_errno=True); fd = libc.inotify_init1(os.O_NONBLOCK); assert fd >= 0 and libc.inotify_add_watch(fd, (W + "/private").encode(), 0x20) >= 0
def opened():
    names = []
    try: b = os.read(fd, 1 << 16)
    except BlockingIOError: return names
    at = 0
    while at < len(b):
        _, mask, _, n = struct.unpack("iIII", b[at:at + 16])
        if not mask & 0x40000000: names.append(b[at + 16:at + 16 + n].rstrip(b"\0").decode())   # (listing the folder is no opening)
        at += 16 + n
    return names

# ---- the site
O = W + "/site"; os.makedirs(O)
ff("-f", "lavfi", "-i", "testsrc2=s=640x360:r=25:d=8", "-f", "lavfi", "-i", "sine=d=8:r=44100", "-c:v", "libx264", "-g", "25", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", O + "/good.mp4")
os.makedirs(O + "/hls"); os.makedirs(O + "/fmp4"); os.makedirs(O + "/dash"); os.makedirs(O + "/aes")
ff("-i", O + "/good.mp4", "-c", "copy", "-hls_time", "2", "-hls_playlist_type", "vod", O + "/hls/index.m3u8")
ff("-i", O + "/good.mp4", "-c", "copy", "-hls_time", "2", "-hls_playlist_type", "vod", "-hls_segment_type", "fmp4", O + "/fmp4/index.m3u8")
open(O + "/aes/key", "wb").write(bytes(range(16))); open(O + "/aes/info", "w").write("key\n%s/aes/key\n" % O)
ff("-i", O + "/good.mp4", "-c", "copy", "-hls_time", "2", "-hls_playlist_type", "vod", "-hls_key_info_file", O + "/aes/info", O + "/aes/index.m3u8")
ff("-i", O + "/good.mp4", "-map", "0", "-c", "copy", "-seg_duration", "2", "-adaptation_sets", "id=0,streams=v id=1,streams=a", "-f", "dash", O + "/dash/manifest.mpd")
NS = '<MPD xmlns="urn:mpeg:dash:schema:mpd:2011" type="static" mediaPresentationDuration="PT2S" minBufferTime="PT1S" profiles="urn:mpeg:dash:profile:isoff-on-demand:2011"><Period>%s</Period></MPD>'
SET = '<AdaptationSet mimeType="%s"><Representation id="%s" bandwidth="100000" codecs="%s" %s><BaseURL>%s</BaseURL></Representation></AdaptationSet>'
bait = {"dash": NS % SET.replace("%s", "video/mp4", 1) % ("1", "avc1.64000a", 'width="334" height="188"', SECRET),
        "hls": "#EXTM3U\n#EXT-X-VERSION:3\n#EXT-X-TARGETDURATION:2\n#EXTINF:2,\n%s\n#EXT-X-ENDLIST\n" % (W + "/private/real.ts")}
TYPES = {"mp4": "video/mp4", "webm": "video/webm", "m4a": "audio/mp4", "mp3": "audio/mpeg", "jpg": "image/jpeg", "vtt": "text/vtt", "ts": "video/mp2t", "m4s": "video/iso.segment", "m3u8": "application/vnd.apple.mpegurl", "mpd": "application/dash+xml", "html": "text/html; charset=utf-8"}
asked, polls = [], [0]
def page(path):
    if path == "/aes/key": return bytes(range(16))
    m = re.fullmatch(r"/bait/(dash|hls)/(?:clip|cover|sub)\d?\.(\w+)", path)
    if m: return bait[m.group(1)].encode()
    m = re.fullmatch(r"/page/(dash|hls)/(\w+)\.html", path)   # a page with a player, subtitles and a cover, all of them baits
    if m: return ('<!doctype html><title>Clip</title><meta property="og:image" content="%s/bait/%s/cover.jpg"><video controls src="/bait/%s/clip.%s"><track kind="subtitles" srclang="en" src="/bait/%s/sub.vtt"></video>' % (B, m.group(1), m.group(1), m.group(2), m.group(1))).encode()
    if path == "/covered.html": return b'<!doctype html><title>Covered</title><meta property="og:image" content="/bait/dash/cover.jpg"><video controls src="/good.mp4"><track kind="subtitles" srclang="en" src="/bait/dash/sub.vtt"></video>'.replace(b"content=\"", b"content=\"" + B.encode())
    if path == "/two.html": return b'<!doctype html><title>Two</title><video src="/bait/dash/clip.webm"></video><video src="/bait/dash/clip2.webm"></video>'
    if path == "/joined.mpd":   # an honest picture, a bait for sound: yt-dlp joins the two
        return (NS % (SET % ("video/mp4", "v", "avc1.64001e", 'width="640" height="360"', "/good.mp4") + SET % ("audio/mp4", "a", "mp4a.40.2", 'audioSamplingRate="44100"', "/bait/dash/clip.m4a"))).encode()
    if path == "/evil.m3u8": return bait["hls"].encode()           # manifests that say so, naming a file on this PC
    if path == "/evil-url.m3u8": return bait["hls"].replace(W, "file://" + W).encode()
    if path == "/evil.mpd": return bait["dash"].encode()
    if path == "/nested.m3u8": return ("#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=100000,RESOLUTION=334x188\n/evil.m3u8\n").encode()
    if path == "/live.m3u8":   # a live stream that ends after a few looks
        polls[0] += 1; t = open(O + "/hls/index.m3u8").read().replace("#EXT-X-PLAYLIST-TYPE:VOD\n", "").replace("index", "/hls/index")
        return (t if polls[0] > 4 else t.replace("#EXT-X-ENDLIST\n", "")).encode()
    f = os.path.normpath(O + path)
    return open(f, "rb").read() if f.startswith(O + "/") and os.path.isfile(f) else None
class Site(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        path = self.path.split("?")[0]; asked.append(path); b = page(path)
        if b is None: self.send_response(404); self.send_header("Content-Length", "0"); self.end_headers(); return
        m = re.match(r"bytes=(\d+)-(\d*)", self.headers.get("Range", "")); total = len(b)
        if m and int(m.group(1)) < total:
            a, z = int(m.group(1)), min(int(m.group(2) or total - 1), total - 1); b = b[a:z + 1]; self.send_response(206); self.send_header("Content-Range", "bytes %d-%d/%d" % (a, z, total))
        else: self.send_response(200)
        self.send_header("Content-Type", TYPES.get(path.rsplit(".", 1)[-1], "application/octet-stream")); self.send_header("Content-Length", str(len(b))); self.send_header("Accept-Ranges", "bytes"); self.end_headers()
        try: self.wfile.write(b)
        except OSError: pass
    do_HEAD = lambda self: (self.send_response(200 if page(self.path.split("?")[0]) else 404), self.send_header("Content-Type", TYPES.get(self.path.rsplit(".", 1)[-1], "application/octet-stream")), self.end_headers())
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(("127.0.0.1", e2e.PORT), Site); srv.daemon_threads = True; threading.Thread(target=srv.serve_forever, daemon=True).start()
e2e.serve = lambda: None
B = e2e.BASE
base = dict(subs="off", subslang="he", gif="1", noaudio="0", vq="best", thumb="1", popup="1", lang="en", compress="0", vf="mp4", af="best", ab="best")

opened()
open(W + "/x.mp4", "w").write(bait["dash"])
ok("(ffmpeg by itself opens what the bait names, and this test sees it)", "h264,334" in streams(W + "/x.mp4") and "real.mp4" in opened()); os.remove(W + "/x.mp4")

def hostile(name, url, mode, must, **kv):
    if only not in name: return
    section = kv.pop("section", None); del asked[:]; opened()
    r = e2e.run(url, mode, section=section, timeout=180, **dict(base, **kv)); touched = opened(); stolen = []
    for f in r["files"]:
        p = os.path.join(r["dest"], f)
        if any(x.endswith(",334") for x in streams(p, *REAL)) or MARK.encode() in open(p, "rb").read(): stolen.append(f)
    # the app must really have run: it reported an end, and what was to be refused was fetched
    ran = r["state"] in ("done", "error") and any(re.search(must, a) for a in asked)
    ok("%s: the named file is not opened, nothing of it is saved (the app: %s)" % (name, r["state"]), ran and not touched and not stolen, dict(ran=ran, touched=touched, stolen=stolen, files=r["files"], asked=asked[-6:], log=log()))

MODES = [("Video", "video", {}), ("Video, subtitles inside", "video", dict(vf="mkv", subs="en")), ("Video, AVI re-encoded", "video", dict(vf="avi", subs="en")), ("Audio only", "audio", {}), ("Audio only, MP3 with cover", "audio", dict(af="mp3")),
         ("Video, compressed", "video", dict(compress="1")), ("Video without sound", "video", dict(noaudio="1")), ("GIF", "gif", {})]
for ext in ("mp4", "webm", "m4a", "mp3"):
    for what, mode, kv in MODES:
        hostile("DASH as .%s on a page, %s" % (ext, what), "%s/page/dash/%s.html" % (B, ext), mode, r"^/bait/", **kv)
    hostile("DASH as .%s, the link itself, Audio only" % ext, "%s/bait/dash/clip.%s" % (B, ext), "audio", r"^/bait/")
for ext in ("mp4", "mp3"):
    hostile("HLS as .%s, Video" % ext, "%s/page/hls/%s.html" % (B, ext), "video", r"^/bait/"); hostile("HLS as .%s, Audio only" % ext, "%s/page/hls/%s.html" % (B, ext), "audio", r"^/bait/")
hostile("a bait for sound beside an honest picture (joined)", B + "/joined.mpd", "video", r"clip\.m4a")
hostile("an honest video whose cover and subtitles are baits, Audio only", B + "/covered.html", "audio", r"cover\.jpg", af="mp3")
hostile("an honest video whose cover and subtitles are baits, Video", B + "/covered.html", "video", r"sub\.vtt", subs="en")
hostile("a whole list of baits", B + "/two.html", "list", r"clip2?\.webm")
for u in ("evil.m3u8", "evil-url.m3u8", "nested.m3u8", "evil.mpd"):
    hostile("%s, a manifest naming a file on this PC, Video" % u, B + "/" + u, "video", "evil")
    hostile("%s, a part of it (ffmpeg downloads it)" % u, B + "/" + u, "video", "evil", section="0-1")
hostile("a part of a bait", B + "/page/dash/mp4.html", "video", r"^/bait/", section="0-1")

# ---- the yt-dlp inside gallery-dl: started again exactly as HookNexa started it, for the same bait
if GDL and only in "gallery-dl":
    e2e.run(B + "/nothing-here.html", "video", timeout=180, **base)   # yt-dlp fails, so gallery-dl is asked
    try: argv, env = json.load(open(W + "/gallery.json"))
    except OSError: argv = None
    ok("(HookNexa handed a failed bait to gallery-dl)", argv is not None)
    if argv:
        cut = argv.index("--"); opened(); del asked[:]
        def gallery(opts, env): return subprocess.run([sys.executable, "-m", "gallery_dl"] + opts + ["--", "ytdl:%s/page/dash/webm.html" % B], env=dict(env, PYTHONPATH=os.pathsep.join(p for p in sys.path if p), HOME=W + "/gh"), capture_output=True, text=True, timeout=180)
        want = ["-o", "downloader.ytdl.format=best", "-D", W + "/gout"]; work = [{"key": "FFmpegVideoRemuxer", "preferedformat": "mp4"}, {"key": "FFmpegExtractAudio"}]
        def with_work(a, folder=None):   # the same options, with something for ffmpeg to do
            m = re.match(r"(raw-options=)(.*)", a)
            if not m: return a
            o = json.loads(m.group(2)); o["postprocessors"] = work
            if folder: o["ffmpeg_location"] = folder
            return m.group(1) + json.dumps(o)
        r = gallery([with_work(a, W + "/app/engine") for a in argv[:cut]] + want, env); seen = opened()
        ok("(gallery-dl's own yt-dlp with a bare ffmpeg opens it)", "real.mp4" in seen, (r.stderr[-900:], asked[-5:])); shutil.rmtree(W + "/gout", ignore_errors=True); del asked[:]
        r = gallery([with_work(a) for a in argv[:cut]] + want, env); seen = opened()
        ok("gallery-dl's own yt-dlp runs the guarded ffmpeg: the named file is not opened", not seen and any("/bait/" in a for a in asked), (seen, r.stderr[-900:])); shutil.rmtree(W + "/gout", ignore_errors=True)
        r = gallery([a if not a.startswith("raw-options=") else "raw-options=" + json.dumps({"postprocessors": work}) for a in argv[:cut]] + want, env); seen = opened()
        ok("and when it looks for ffmpeg by name (PATH), it finds the guarded one", not seen and "ffmpeg not found" not in r.stderr, (seen, r.stderr[-900:]))
elif only in "gallery-dl": print("INFO gallery-dl is not installed here: its own yt-dlp is not checked"); fails += bool(os.environ.get("CI"))   # CI has it

# ---- what most videos are: they must come out whole
def honest(name, url, mode, codecs, secs, **kv):
    if only not in name: return
    section = kv.pop("section", None); r = e2e.run(url, mode, section=section, timeout=180, **dict(base, **kv))
    got = [x.split(",")[0] for f in r["files"] for x in streams(os.path.join(r["dest"], f))]; t = [length(os.path.join(r["dest"], f)) for f in r["files"]]
    ok("%s: saved whole (%s, %s s)" % (name, "+".join(got), ", ".join("%.1f" % x for x in t)), r["state"] == "done" and len(r["files"]) == 1 and got[:len(codecs)] == codecs and abs(t[0] - secs) < 0.7, r)
AV = ["h264", "aac"]
for what, u in (("HLS", "/hls/index.m3u8"), ("HLS with fMP4 pieces", "/fmp4/index.m3u8"), ("encrypted HLS (AES-128)", "/aes/index.m3u8"), ("DASH, picture and sound apart", "/dash/manifest.mpd")):
    honest(what + ", Video", B + u, "video", AV, 8); honest(what + ", Audio only (MP3)", B + u, "audio", ["mp3"], 8, af="mp3"); honest(what + ", a part (ffmpeg downloads it)", B + u, "video", AV, 3, section="2-5")
honest("a live HLS stream that ends (ffmpeg downloads it)", B + "/live.m3u8", "video", AV, 8)
honest("a plain file, Video", B + "/good.mp4", "video", AV, 8)
srv.shutdown()
print("ALL PASSED" if not fails else "%d FAILED" % fails)
sys.exit(1 if fails else 0)
