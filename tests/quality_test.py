# "Which quality do you want?", with the real HookNexa and the real engine against a local server (an HLS video in three qualities):
# the qualities are read once, the chosen one is what is saved, Continue keeps it, and closing the question leaves nothing.
import os, sys, json, time, glob, shutil, subprocess, threading, tempfile, http.server, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import e2e
from e2e import EXE, PROG, CFG, app_env

fails = 0
def ok(what, good, extra=""):
    global fails
    print(("ok   " if good else "FAIL ") + what + ("" if good else "  " + str(extra)), flush=True); fails += 0 if good else 1

e2e.make_site()
SITE = os.path.join(tempfile.gettempdir(), "hooknexa-quality-site"); os.makedirs(SITE, exist_ok=True)
SIZES = ((640, 360, 900000), (426, 240, 400000), (256, 144, 150000))
if not os.path.exists(os.path.join(SITE, "master.m3u8")):
    for w, h, b in SIZES:
        subprocess.run([e2e.FFMPEG, "-loglevel", "error", "-y", "-f", "lavfi", "-i", "testsrc2=size=%dx%d:rate=25" % (w, h), "-f", "lavfi", "-i", "sine=frequency=330", "-t", "12", "-c:v", "libx264",
                        "-preset", "ultrafast", "-g", "25", "-pix_fmt", "yuv420p", "-c:a", "aac", "-hls_time", "1", "-hls_playlist_type", "vod", "-hls_segment_filename", os.path.join(SITE, "%d_%%02d.ts" % h),
                        os.path.join(SITE, "%d.m3u8" % h)], check=True)
    open(os.path.join(SITE, "master.m3u8"), "w").write("#EXTM3U\n" + "".join('#EXT-X-STREAM-INF:BANDWIDTH=%d,RESOLUTION=%dx%d,CODECS="avc1.42c01e,mp4a.40.2"\n%d.m3u8\n' % (b, w, h, h) for w, h, b in SIZES))
hits = collections.Counter(); slow = [0.0]
class H(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=SITE, **k)
    def log_message(self, *a): pass
    def do_GET(self):
        hits[self.path.lstrip("/")] += 1
        if self.path.endswith(".ts"): time.sleep(slow[0])
        super().do_GET()
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H); srv.daemon_threads = True
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = "http://127.0.0.1:%d/master.m3u8" % srv.server_port

def card():
    try: return json.load(open(PROG, encoding="utf-8"))
    except Exception: return {}
def log():
    p = os.path.join(CFG, "hooknexa.log")
    return open(p, encoding="utf-8-sig", errors="replace").read() if os.path.exists(p) else ""
def run(name, pick, want=("done", "error", "cancelled"), **env):
    d = os.path.join(tempfile.gettempdir(), "hooknexa-quality-" + name); shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    e2e.settings(dir=d, lang="en", subs="off", vq="best")
    for f in (PROG, os.path.join(CFG, "jobs.json"), os.path.join(CFG, "jobs.json.bak"), os.path.join(CFG, "hooknexa.log")):
        if os.path.exists(f): os.remove(f)
    hits.clear()
    e = dict(env); e.update({"HOOKNEXA_PICK": pick} if pick else {})
    p = subprocess.Popen(["mono", EXE, "--portable", "--background", "--dir", d, "--start", "video", URL], env=app_env(**e), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    t0 = time.time()
    while time.time() - t0 < 90 and card().get("state") not in want: time.sleep(0.2)
    time.sleep(1.5); st = card().get("state"); p.kill(); p.wait()
    return d, st
def height(d):
    v = glob.glob(d + "/*.mp4")
    return subprocess.run([e2e.FFPROBE, "-v", "error", "-select_streams", "v", "-show_entries", "stream=height", "-of", "csv=p=0", v[0]], capture_output=True, text=True).stdout.strip() if len(v) == 1 else "%d files" % len(v)
left = lambda d: [f for f in glob.glob(d + "/.hooknexa-temp/**", recursive=True) if os.path.isfile(f)]

d, st = run("240", "240p"); q = [l for l in log().splitlines() if "Qualities:" in l]
ok("the site's own qualities are offered, the best first (%s)" % (q[0].split("Qualities: ")[1] if q else "none"), q and [x.split()[0] for x in q[0].split("Qualities: ")[1].split(", ")] == ["360p", "240p", "144p"], log()[-1500:])
ok("the chosen quality is what is saved (240 lines: %s)" % height(d), st == "done" and height(d) == "240" and not left(d), (st, os.listdir(d), left(d)))
asked_with = hits["master.m3u8"]; only = not any(k.startswith(("360_", "144_")) for k in hits)
d, st = run("top", "360p"); ok("the first line is the best one (%s)" % height(d), st == "done" and height(d) == "360", st)
d, st = run("none", "no such"); ok("the question closed: nothing is downloaded and nothing stays", st == "cancelled" and not os.path.exists(d + "/.hooknexa-temp") and os.listdir(d) == [] and not any(k.endswith(".ts") for k in hits), (st, os.listdir(d), dict(hits)))
d, st = run("browser", None); ok("without the question (a download from the browser): the best quality (%s)" % height(d), st == "done" and height(d) == "360" and "Qualities:" not in log(), st)
ok("the question costs no second reading of the link (%d requests with it, %d without)" % (asked_with, hits["master.m3u8"]), asked_with == hits["master.m3u8"] and only)
slow[0] = 6.0   # 16 pieces at once
d, st = run("pause", "144p", HOOKNEXA_PAUSE_AT="1,2"); ok("Pause and Continue keep the chosen quality (%s)" % height(d), st == "done" and height(d) == "144" and "Resume " in log() and not any(k.startswith(("360_", "240_")) for k in hits), (st, dict(hits), log()[-1200:]))
print("quality: %s" % ("all passed" if not fails else "%d failed" % fails)); sys.exit(1 if fails else 0)
