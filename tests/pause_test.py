# Pause and Continue of a video, with the real HookNexa and the real engine against a slow local server:
#   the engine stops, the pieces stay, Continue asks only for the missing bytes (also after HookNexa was closed), the saved
#   file is the same as the original, and Cancel on a paused card leaves nothing behind.
import os, sys, json, time, glob, struct, hashlib, shutil, signal, subprocess, threading, tempfile, http.server
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import e2e
from e2e import EXE, PROG, CFG, app_env

fails = 0
def ok(what, good, extra=""):
    global fails
    print(("ok   " if good else "FAIL ") + what + ("" if good else "  " + str(extra)), flush=True)
    fails += 0 if good else 1

e2e.make_site()
CLIP = os.path.join(tempfile.gettempdir(), "hooknexa-pause.mp4")
if not os.path.exists(CLIP):
    subprocess.run([e2e.FFMPEG, "-loglevel", "error", "-y", "-f", "lavfi", "-i", "testsrc2=size=640x360:rate=25,noise=alls=12:allf=t+u", "-f", "lavfi", "-i", "sine=frequency=330",
                    "-t", "20", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", "-movflags", "+faststart", CLIP], check=True)
DATA = open(CLIP, "rb").read()
RATE = max(200 * 1024, len(DATA) // 14)   # the whole file takes about 14 s
asked, sent = [], [0]

class H(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass
    def do_HEAD(self): self.do_GET(True)
    def do_GET(self, head=False):
        if not self.path.startswith("/clip.mp4"):
            b = b'<!doctype html><html><head><title>Pause clip</title></head><body><video src="clip.mp4"></video></body></html>'
            self.send_response(200); self.send_header("Content-Type", "text/html"); self.send_header("Content-Length", str(len(b))); self.end_headers()
            if not head: self.wfile.write(b)
            return
        start, end, r = 0, len(DATA) - 1, self.headers.get("Range")
        if r: a, b = r.split("=")[1].split("-"); start = int(a or 0); end = int(b) if b else end
        if start >= len(DATA): self.send_response(416); self.send_header("Content-Length", "0"); self.end_headers(); return
        self.send_response(206 if r else 200); self.send_header("Content-Type", "video/mp4"); self.send_header("Accept-Ranges", "bytes")
        if r: self.send_header("Content-Range", "bytes %d-%d/%d" % (start, end, len(DATA)))
        self.send_header("Content-Length", str(end - start + 1)); self.end_headers()
        if head: return
        asked.append(start)
        try:
            for i in range(start, end + 1, 16384):
                c = DATA[i:min(i + 16384, end + 1)]; self.wfile.write(c); sent[0] += len(c); time.sleep(len(c) / RATE)
        except OSError: pass

srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H); srv.daemon_threads = True
threading.Thread(target=srv.serve_forever, daemon=True).start()
PAGE = "http://127.0.0.1:%d/page.html" % srv.server_port

def card():
    try: return json.load(open(PROG, encoding="utf-8"))
    except Exception: return {}
def until(f, secs):
    t0 = time.time()
    while time.time() - t0 < secs:
        if f(): return True
        time.sleep(0.1)
    return False
def host(**msg):   # a button of the page card, as the extension sends it
    b = json.dumps(msg).encode()
    r = subprocess.run(["mono", EXE, "chrome-extension://ijcahpgjmjnpbfjbinekcabnedhoiegp/"], input=struct.pack("<I", len(b)) + b, stdout=subprocess.PIPE, env=app_env(), timeout=60)
    return json.loads(r.stdout[4:]) if len(r.stdout) > 4 else {}
def pieces(d): return [f for f in glob.glob(d + "/.hooknexa-temp/**", recursive=True) if os.path.isfile(f)]
def engines(d): return [p for p in glob.glob("/proc/[0-9]*/cmdline") if d.encode() in (open(p, "rb").read() if os.path.exists(p) else b"") and b"yt-dlp" in open(p, "rb").read()]
def begin(name, at):
    d = os.path.join(tempfile.gettempdir(), "hooknexa-pause-" + name); shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    e2e.settings(dir=d, lang="en", subs="off", vq="best")
    for f in (PROG, os.path.join(CFG, "jobs.json"), os.path.join(CFG, "jobs.json.bak")):   # (.bak: HookNexa takes the list back from it)
        if os.path.exists(f): os.remove(f)
    asked.clear(); sent[0] = 0
    p = subprocess.Popen(["mono", EXE, "--portable", "--background", "--dir", d, "--start", "video", PAGE], env=app_env(HOOKNEXA_PAUSE_AT=at), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ok(name + ": the card offers Pause while it downloads", until(lambda: card().get("state") == "downloading" and card().get("canpause") is True, 90), card())
    ok(name + ": it is paused, and the card keeps its percentage", until(lambda: card().get("state") == "paused", 40) and 25 <= card().get("pct", 0) < 90, card())
    return d, p, card().get("job")
def saved_whole(d):
    # HookNexa writes the title and other tags into the file, so the picture and the sound are compared, not the bytes
    v = [f for f in glob.glob(d + "/*.mp4")]
    if len(v) != 1: return False
    md5 = lambda f: subprocess.run([e2e.FFMPEG, "-loglevel", "error", "-i", f, "-map", "0:v:0", "-map", "0:a:0", "-c", "copy", "-f", "md5", "-"], capture_output=True, text=True).stdout.strip()
    return md5(v[0]) == md5(CLIP) != ""

# 1. Pause, wait, Continue in the same HookNexa
d, p, job = begin("same", "30,6")
time.sleep(1.5); had = sent[0]; before = len(asked); size = sum(os.path.getsize(f) for f in pieces(d)); time.sleep(2)
ok("...the engine has stopped, nothing more is asked for, and the pieces stay (%d KB)" % (size // 1024), sent[0] == had and size > 100000 and not engines(d) and p.poll() is None, (sent[0], had, engines(d)))
fin = until(lambda: card().get("state") in ("done", "error"), 90)
ok("Continue: it asks only for the missing part (from byte %s of %d), on the same card" % (asked[before:], len(DATA)), fin and card().get("state") == "done" and card().get("job") == job and max(asked[before:] or [0]) > 100000, (card(), asked))
ok("...and the saved video is whole; no pieces left", saved_whole(d) and until(lambda: not pieces(d), 10), (os.listdir(d), pieces(d)))
p.kill(); p.wait()

# 2. Pause, HookNexa closes, Continue on the card starts it again
d, p, job = begin("restart", "30")
time.sleep(1); p.send_signal(signal.SIGKILL); p.wait(); before = len(asked)
r = host(cmd="resume", job=job)
fin = until(lambda: card().get("state") in ("done", "error"), 120)
ok("after HookNexa was closed, Continue on the card starts it and goes on from byte %s" % asked[before:], r.get("ok") and fin and card().get("state") == "done" and max(asked[before:] or [0]) > 100000, (card(), asked))
ok("...and the saved video is whole", saved_whole(d), os.listdir(d))
subprocess.run(["pkill", "-f", "HookNexa.exe --background --resume"]); time.sleep(1)

# 3. Cancel on a paused card after HookNexa was closed
# (with HookNexa open, the window check "a paused download stays in its own row" has it)
for name in ("cancel-closed",):
    d, p, job = begin(name, "30"); time.sleep(1); p.kill(); p.wait()
    r = host(cmd="cancel", job=job)
    jobs = lambda: json.load(open(os.path.join(CFG, "jobs.json"), encoding="utf-8")) if os.path.exists(os.path.join(CFG, "jobs.json")) else []
    ok("Cancel on a paused card after HookNexa was closed: its pieces and its place in the list go",
       r.get("ok") and until(lambda: not pieces(d) and not jobs(), 15), (r, pieces(d), jobs()))
print("pause: %s" % ("all passed" if not fails else "%d failed" % fails)); sys.exit(1 if fails else 0)
