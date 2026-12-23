# A file is judged by its content, not by its name: a small text called party.mp4 that lists other files (a DASH manifest, a playlist,
# an ffmpeg list) must never make HookNexa's engines open them - on Windows such a line can name a share on somebody's server.
# The real app converts, compresses and merges such files here; the second file is on this disk and on a local server, and nothing may
# read either. Then every format the app offers to open still opens, also with names FFmpeg takes for a numbered series.
# Run: FFMPEG_DIR=... xvfb-run -a python3 tests/manifest_test.py   (after tests/build-mono.sh)
import glob, http.server, os, re, shutil, subprocess, sys, tempfile, threading
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from e2e import CFG, EXE, FFMPEG, FFPROBE, app_env, settings

W = os.path.join(tempfile.gettempdir(), "hooknexa-manifest")
PORT = int(os.environ.get("HOOKNEXA_TEST_PORT", "8799"))
fails = 0
def ok(name, cond, extra=""):
    global fails
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "   " + str(extra)[:900])); fails += not cond
def ff(*a): subprocess.run([FFMPEG, "-hide_banner", "-loglevel", "error", "-y"] + list(a), check=True)
LOG = os.path.join(CFG, "hooknexa.log")
def app(*args):   # returns what the app wrote in its log: a run that never started returns nothing
    n = os.path.getsize(LOG) if os.path.exists(LOG) else 0
    subprocess.run(["mono", EXE, "--portable", "--background"] + list(args), env=app_env(), timeout=600, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try: b = open(LOG, "rb").read()
    except OSError: return ""
    return b[n if len(b) >= n else 0:].decode("utf-8", "replace")
def streams(f):
    return subprocess.run([FFPROBE, "-v", "error", "-show_entries", "stream=codec_name", "-of", "csv=p=0", "file:" + f], capture_output=True, text=True).stdout.split()

shutil.rmtree(W, ignore_errors=True); os.makedirs(W + "/private"); os.makedirs(W + "/in")
settings(lang="en")
secret = W + "/private/real.mp4"
ff("-f", "lavfi", "-i", "testsrc2=s=160x120:r=10:d=2", "-f", "lavfi", "-i", "sine=d=2", "-c:v", "libx264", "-g", "10", "-c:a", "aac", "-movflags", "+frag_keyframe+empty_moov+default_base_moof", secret)
asked = []
class Site(http.server.SimpleHTTPRequestHandler):
    def do_GET(self): asked.append(self.path); super().do_GET()
    def translate_path(self, path): return secret
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), Site); threading.Thread(target=srv.serve_forever, daemon=True).start()

def mpd(where):
    return ('<?xml version="1.0"?>\n<MPD xmlns="urn:mpeg:dash:schema:mpd:2011" type="static" mediaPresentationDuration="PT2S" minBufferTime="PT1S" profiles="urn:mpeg:dash:profile:isoff-on-demand:2011">'
            '<Period><AdaptationSet mimeType="video/mp4"><Representation id="1" bandwidth="100000" codecs="avc1.64000a" width="160" height="120"><BaseURL>%s</BaseURL></Representation></AdaptationSet></Period></MPD>' % where)
bad = {"DASH manifest, a file on this disk": mpd(secret), "DASH manifest, a server": mpd("http://127.0.0.1:%d/a.mp4" % PORT),
       "ffmpeg list": "ffconcat version 1.0\nfile real.mp4\n", "HLS playlist": "#EXTM3U\n#EXT-X-TARGETDURATION:2\n#EXTINF:2,\n%s\n#EXT-X-ENDLIST\n" % secret,
       "network description": "v=0\no=- 0 0 IN IP4 127.0.0.1\ns=x\nc=IN IP4 127.0.0.1\nt=0 0\nm=audio 5004 RTP/AVP 0\n"}
# the danger is real: ffmpeg without the list reads the other file (or this test proves nothing)
open(W + "/in/x.mp4", "w").write(bad["DASH manifest, a file on this disk"])
ok("(FFmpeg by itself opens what a manifest called .mp4 names)", "h264" in streams(W + "/in/x.mp4"), streams(W + "/in/x.mp4"))
os.remove(W + "/in/x.mp4")

shutil.copy(secret, W + "/in/real.mp4")   # beside them, for the list that names it relatively
for what, text in bad.items():
    for ext in ("mp4", "mkv", "mp3", "gif"):
        f = W + "/in/party." + ext
        open(f, "w").write(text); del asked[:]
        to = {"mp4": "mp3", "mkv": "mp4", "mp3": "wav", "gif": "png"}[ext]
        said = [app("--convert", to, f), app("--compress-to", "t10", f), app("--merge-now", "--", f, W + "/in/real.mp4")]
        seen = [bool(re.search(r"party\.%s\b.*(could not read|amaged|can't|not )" % ext, x)) for x in said]   # each run came as far as this file, and said why it stopped
        made = [os.path.basename(x) for x in glob.glob(W + "/in/*") if os.path.basename(x) not in ("party." + ext, "real.mp4")]
        ok("%s called .%s: nothing it names is opened, nothing is made (Convert, Compress, Merge)" % (what, ext), all(seen) and not made and not asked, (made, asked, seen, said))
        for x in made: os.remove(W + "/in/" + x)
        os.remove(f)

# a document that shows a picture lying elsewhere: LibreOffice would fetch it (on Windows also from a share). Needs LibreOffice and pdfimages.
if os.path.exists("/usr/bin/soffice") and shutil.which("pdfimages"):
    ff("-f", "lavfi", "-i", "testsrc2=s=400x300", "-frames:v", "1", W + "/private/scan.png")
    open(W + "/in/letter.doc", "w").write('<html><body><p>Hello</p><img src="file://%s/private/scan.png"></body></html>' % W)
    app("--convert", "pdf", W + "/in/letter.doc")
    pics = subprocess.run(["pdfimages", "-list", W + "/in/letter.pdf"], capture_output=True, text=True)
    ok("a document's link to a picture elsewhere is not followed (LibreOffice), the document itself is converted", pics.returncode == 0 and len(pics.stdout.splitlines()) == 2, pics)
else: print("INFO no LibreOffice or pdfimages: a document's links are not checked here")

# every format the app offers (MainForm.VideoExts, AudioExts, ImageExts; .heic is read like .avif and can't be made here)
D = W + "/all"; os.makedirs(D)
clip = ["-f", "lavfi", "-i", "testsrc2=s=176x144:r=25:d=1", "-f", "lavfi", "-i", "sine=d=1:r=44100"]
video = {"mp4": [], "m4v": ["-f", "mp4"], "mkv": [], "webm": ["-c:v", "libvpx", "-c:a", "libopus"], "mov": [], "avi": [], "flv": ["-c:v", "flv"], "wmv": [], "3gp": ["-c:v", "h263", "-c:a", "aac"],
         "ts": [], "mpg": ["-c:v", "mpeg2video"], "mpeg": ["-c:v", "mpeg1video"]}
sound = {"mp3": [], "m4a": [], "aac": [], "opus": [], "ogg": ["-c:a", "libvorbis"], "oga": ["-c:a", "flac", "-f", "ogg"], "flac": [], "wav": [], "wma": []}
still = {"jpg": [], "jpeg": [], "png": [], "webp": [], "gif": [], "bmp": [], "tif": [], "tiff": [], "avif": []}
odd = "it's 100%d & {1,2} %03d سالم 日本 "   # a name FFmpeg reads as a pattern, and one from everywhere
for e, o in video.items(): ff(*clip, *o, "file:" + D + "/v-" + e + "." + e); shutil.copy(D + "/v-" + e + "." + e, D + "/" + odd + e + "v." + e)
for e, o in sound.items(): ff("-f", "lavfi", "-i", "sine=d=1:r=48000", *o, D + "/a-" + e + "." + e); shutil.copy(D + "/a-" + e + "." + e, D + "/" + odd + e + "a." + e)
for e, o in still.items(): ff("-f", "lavfi", "-i", "testsrc=s=1200x900", "-frames:v", "1", D + "/p-" + e + "." + e); shutil.copy(D + "/p-" + e + "." + e, D + "/" + odd + e + "p." + e)
for kind, exts, to, codec in (("v", video, "opus", "opus"), ("a", sound, "wav", "pcm_s16le"), ("p", still, "png", "png")):
    files = [f for f in glob.glob(glob.escape(D) + "/*") if os.path.basename(f).startswith(kind + "-") or os.path.basename(f).startswith(odd) and os.path.splitext(f)[0].endswith(kind)]
    have = set(os.listdir(D)); app("--convert", to, *[f for f in files if not f.endswith("." + to)])
    missing = []
    for f in files:
        if f.endswith("." + to): continue
        if codec not in streams(os.path.splitext(f)[0] + "." + to): missing.append(os.path.basename(f))
    ok("every %s format still opens, plain and odd names (%d files)" % ({"v": "video", "a": "sound", "p": "picture"}[kind], len(files)), files and not missing, missing)
# a picture whose name reads as a series ("scan%d") is that picture, not the numbered one beside it
for n, c in (("scan%d", "red"), ("scan1", "blue")): ff("-f", "lavfi", "-i", "color=%s:s=64x64" % c, "-frames:v", "1", "-update", "1", "-f", "image2", "-c:v", "png", W + "/in/tmp.png"); os.rename(W + "/in/tmp.png", W + "/in/" + n + ".png")
app("--convert", "bmp", W + "/in/scan%d.png")
px = subprocess.run([FFMPEG, "-v", "error", "-f", "bmp_pipe", "-i", W + "/in/scan%d.bmp", "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout[:3]
ok("scan%d.png is itself, not scan1.png beside it", len(px) == 3 and px[0] > 200 and px[2] < 50, list(px))
srv.shutdown()
shutil.rmtree(W, ignore_errors=True)
print("ALL PASSED" if not fails else "%d FAILED" % fails)
sys.exit(1 if fails else 0)
