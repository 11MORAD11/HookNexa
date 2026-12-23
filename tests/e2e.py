# End-to-end helper: runs the real HookNexa (built by build-mono.sh, under mono) against a local web server.
#   run(url, mode, settings) -> state, saved files, leftovers, handles HookNexa still holds, the file the card points at
import os, sys, json, time, glob, shutil, subprocess, threading, http.server, functools, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
EXE = os.environ.get("HOOKNEXA_EXE", os.path.join(HERE, "out", "HookNexa.exe"))
HOME = os.environ.get("HOOKNEXA_TEST_HOME", os.path.join(tempfile.gettempdir(), "hooknexa-test-home"))
CFG = os.path.join(HOME, ".config", "HookNexa")
# the same ffmpeg build the tests run HookNexa with (tests/build-mono.sh, FFMPEG_DIR)
FFPROBE = os.path.join(os.environ["FFMPEG_DIR"], "ffprobe") if os.environ.get("FFMPEG_DIR") else "ffprobe"
FFMPEG = os.path.join(os.environ["FFMPEG_DIR"], "ffmpeg") if os.environ.get("FFMPEG_DIR") else "ffmpeg"
PROG = os.path.join(CFG, "progress.json")
# The environment HookNexa runs with in the tests: its HOME, and the XDG folders inside it. mono puts the app's data
# (settings.ini, progress.json) under XDG_CONFIG_HOME and its private folder under XDG_DATA_HOME when they are set, so an
# exported value would send the app elsewhere than the test reads (CFG, PROG, the private folder).
def app_env(home=None, **extra):
    h = home or HOME
    return dict(os.environ, HOME=h, XDG_CONFIG_HOME=os.path.join(h, ".config"), XDG_DATA_HOME=os.path.join(h, ".local", "share"), **extra)
ASSETS = os.path.join(tempfile.gettempdir(), "hooknexa-test-site")
PORT = int(os.environ.get("HOOKNEXA_TEST_PORT", "8799"))
BASE = "http://127.0.0.1:%d" % PORT

def make_site():
    """A tiny public test site: a page with a video and Arabic + English subtitle tracks."""
    os.makedirs(ASSETS, exist_ok=True)
    av = os.path.join(ASSETS, "av.mp4")
    if not os.path.exists(av):
        subprocess.run([FFMPEG, "-loglevel", "error", "-y", "-f", "lavfi", "-i", "testsrc=size=640x360:rate=25", "-f", "lavfi",
                        "-i", "sine=frequency=440:sample_rate=44100", "-t", "6", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                        "-c:a", "aac", "-shortest", av], check=True)
    open(os.path.join(ASSETS, "ar.vtt"), "w", encoding="utf-8").write("WEBVTT\n\n00:00:00.500 --> 00:00:03.000\nمرحبا\n")
    open(os.path.join(ASSETS, "en.vtt"), "w", encoding="utf-8").write("WEBVTT\n\n00:00:00.500 --> 00:00:03.000\nHello\n")
    open(os.path.join(ASSETS, "subs.html"), "w", encoding="utf-8").write(
        '<!doctype html><html><head><title>Sub test | وش داخل الصندوق؟ 👀</title></head><body><video controls src="av.mp4">'
        '<track kind="subtitles" srclang="ar" src="ar.vtt"><track kind="subtitles" srclang="en" src="en.vtt"></video></body></html>')
    open(os.path.join(ASSETS, "photo.jpg"), "wb").write(os.urandom(200000))
    cover = os.path.join(ASSETS, "cover.jpg")
    if not os.path.exists(cover):
        subprocess.run([FFMPEG, "-loglevel", "error", "-y", "-f", "lavfi", "-i", "testsrc=size=480x360", "-frames:v", "1", cover], check=True)
    page = open(os.path.join(ASSETS, "subs.html"), encoding="utf-8").read()
    open(os.path.join(ASSETS, "cover.html"), "w", encoding="utf-8").write(
        page.replace("<head>", '<head><meta property="og:image" content="%s/cover.jpg">' % BASE))   # a thumbnail -> cover art
    open(os.path.join(ASSETS, "two.html"), "w", encoding="utf-8").write(
        '<!doctype html><html><head><title>Two clips</title></head><body><video src="av.mp4"></video><video src="av2.mp4"></video></body></html>')
    if not os.path.exists(os.path.join(ASSETS, "av2.mp4")): shutil.copy(av, os.path.join(ASSETS, "av2.mp4"))
    # 720p H.264 at a phone camera's high bit rate, with real detail (noise): what Compress is for.
    # (An already tightly encoded clip may not get 10% smaller - then HookNexa rightly keeps the original.)
    hd = os.path.join(ASSETS, "hd.mp4")
    if not os.path.exists(hd):
        subprocess.run([FFMPEG, "-loglevel", "error", "-y", "-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=30,noise=alls=6:allf=t+u", "-f", "lavfi",
                        "-i", "sine=frequency=330:sample_rate=44100", "-t", "4", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "16", "-pix_fmt", "yuv420p",
                        "-c:a", "aac", "-b:a", "128k", "-shortest", hd], check=True)
    open(os.path.join(ASSETS, "hd.html"), "w", encoding="utf-8").write('<!doctype html><html><head><title>HD clip</title></head><body><video src="hd.mp4"></video></body></html>')
    av1 = os.path.join(ASSETS, "av1.mp4")   # a video that already is AV1 (Compress must leave it alone)
    if not os.path.exists(av1):
        subprocess.run([FFMPEG, "-loglevel", "error", "-y", "-i", av, "-c:v", "libsvtav1", "-preset", "10", "-crf", "40", "-c:a", "copy", av1], check=True)
    open(os.path.join(ASSETS, "badsubs.html"), "w", encoding="utf-8").write(   # its subtitle file is missing (404)
        '<!doctype html><html><head><title>Broken subtitles</title></head><body><video controls src="av.mp4">'
        '<track kind="subtitles" srclang="en" src="missing.vtt"></video></body></html>')

_server = None
def serve():
    global _server
    if _server: return
    make_site()
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    h = functools.partial(Quiet, directory=ASSETS)
    _server = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), h)
    threading.Thread(target=_server.serve_forever, daemon=True).start()

def settings(**kv):
    os.makedirs(CFG, exist_ok=True)
    p = os.path.join(CFG, "settings.ini"); d = {}
    if os.path.exists(p):
        for line in open(p, encoding="utf-8").read().splitlines():
            if "=" in line: k, v = line.split("=", 1); d[k] = v
    d.update(kv)
    open(p, "w", encoding="utf-8").write("".join(k + "=" + v + "\n" for k, v in d.items()))

def run(url, mode="video", dest=None, bg=True, timeout=120, settle=1.0, section=None, fresh=True, **kv):
    serve()
    dest = dest or os.path.join(tempfile.gettempdir(), "hooknexa-test-out")
    if fresh: shutil.rmtree(dest, ignore_errors=True)   # fresh=False: what is already there stays (a list started again)
    os.makedirs(dest, exist_ok=True)
    settings(**kv)
    if os.path.exists(PROG): os.remove(PROG)
    env = app_env()
    args = ["mono", EXE, "--portable"] + (["--background"] if bg else []) + ["--dir", dest, "--start", mode, url]
    if section: args[3:3] = ["--section", section]
    p = subprocess.Popen(args, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    state, prog, t0 = None, {}, time.time()
    while time.time() - t0 < timeout:
        time.sleep(0.25)
        try: prog = json.load(open(PROG, encoding="utf-8")); state = prog.get("state")
        except Exception: continue
        if state in ("done", "error", "cancelled"): break
    took = round(time.time() - t0, 1)
    # who has anything in dest open right now (any process: HookNexa, yt-dlp, ffmpeg)
    held_now = []
    for fd in glob.glob("/proc/[0-9]*/fd/*"):
        try:
            t = os.readlink(fd)
            if t.startswith(dest): held_now.append(t)
        except OSError: pass
    time.sleep(settle)
    files = sorted(os.path.relpath(f, dest) for f in glob.glob(dest + "/**", recursive=True) if os.path.isfile(f))
    hidden = sorted(os.path.relpath(f, dest) for f in glob.glob(dest + "/.*/**", recursive=True))
    p.kill(); p.wait()
    return dict(state=state, seconds=took, files=files, leftovers=hidden, held_at_done=held_now,
                file=prog.get("file"), files_n=prog.get("files"), title=prog.get("title"), dest=dest)

def duration(path):
    out = subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path], capture_output=True, text=True).stdout.strip()
    try: return float(out)
    except ValueError: return 0.0

def streams(path):
    out = subprocess.run([FFPROBE, "-v", "error", "-show_entries", "stream=codec_type,codec_name:stream_tags=language", "-of", "csv=p=0", path],
                         capture_output=True, text=True).stdout.split()
    return out
