# An option HookNexa hands to an engine proves nothing by being there: yt-dlp, for one, says nothing about an option it doesn't use. Each
# one that safety, privacy or a sentence in the documents rests on is judged here by what happens - with a control beside it that shows
# the danger is real without it (a check that can't fail proves nothing). ffmpeg's limits: hostile_site_test.py and manifest_test.py;
# qpdf's --decrypt and --encrypt: join_test.py; one .srt, no sound, no leftovers: matrix_test.py.
# Run: FFMPEG_DIR=... xvfb-run -a python3 tests/engine_options_test.py   (after tests/build-mono.sh; needs yt-dlp; gallery-dl, deno and
# LibreOffice each for their part, and it says which are missing. DENO=path of a deno)
import glob, http.server, importlib.util, json, os, re, shutil, subprocess, sys, tempfile, threading, time, uuid
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
W = os.path.join(tempfile.gettempdir(), "hooknexa-options"); shutil.rmtree(W, ignore_errors=True); os.makedirs(W + "/app/engine"); os.makedirs(W + "/site")
import e2e
from e2e import FFMPEG, HOME, app_env, streams
fails = 0
def ok(name, cond, extra=""):
    global fails
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "   " + str(extra)[-1500:])); sys.stdout.flush(); fails += not cond
def info(t): print("INFO " + t)
def missing(t):   # CI has them: there a part that is skipped is a failure
    global fails; info(t); fails += bool(os.environ.get("CI"))
def put(f, text): os.makedirs(os.path.dirname(f), exist_ok=True); open(f, "w").write(text)
def gone(*fs):
    for f in fs:
        if os.path.exists(f): os.remove(f)

# the app in a folder of its own, whose yt-dlp and gallery-dl are the real ones, noting how they were started
src = e2e.EXE; e2e.EXE = W + "/app/HookNexa.exe"; shutil.copy(src, e2e.EXE)
for f in ("ffmpeg", "ffprobe", "qpdf"): shutil.copy(os.path.dirname(src) + "/engine/" + f, W + "/app/engine/" + f, follow_symlinks=False)
GDL, LIBS = importlib.util.find_spec("gallery_dl") is not None, os.pathsep.join(p for p in sys.path if p)
for exe, mod in (("yt-dlp.exe", "yt_dlp"), ("gallery-dl.exe", "gallery_dl")):   # (over 1 MB: the app takes a smaller one for a broken download)
    if mod == "gallery_dl" and not GDL: continue
    open(W + "/app/engine/" + exe, "w").write("#!%s\nimport json, os, sys\njson.dump([sys.argv[1:], dict(os.environ)], open(%r, 'w'))\nsys.path[:0] = %r.split(os.pathsep)\nos.execve(sys.executable, [sys.executable, '-m', %r] + sys.argv[1:], dict(os.environ, PYTHONPATH=%r))\n" % (sys.executable, W + "/" + mod + ".json", LIBS, mod, LIBS) + "#" * 1100000)
    os.chmod(W + "/app/engine/" + exe, 0o755)
def started(mod): return json.load(open(W + "/" + mod + ".json"))
def engine(mod, args, env): return subprocess.run([sys.executable, "-m", mod] + args, env=dict(env, PYTHONPATH=LIBS), capture_output=True, text=True, timeout=180)

# ---- the site: 127.0.0.1 is the site with the account, "localhost" somebody else's server
def ff(*a): subprocess.run([FFMPEG, "-hide_banner", "-loglevel", "error", "-y"] + list(a), check=True)
S = W + "/site"
ff("-f", "lavfi", "-i", "testsrc2=s=320x180:r=25:d=4", "-f", "lavfi", "-i", "sine=d=4", "-c:v", "libx264", "-g", "25", "-c:a", "aac", "-shortest", S + "/v.mp4")
ff("-i", S + "/v.mp4", "-c", "copy", "-hls_time", "1", "-hls_playlist_type", "vod", S + "/v.m3u8")
ff("-f", "lavfi", "-i", "testsrc2=s=640x480", "-frames:v", "1", S + "/p.jpg")
OTHER = "http://localhost:%d" % e2e.PORT; seen = []
class Site(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        path = self.path.split("?")[0]; seen.append((self.headers.get("Host", "").split(":")[0], path, self.headers.get("Cookie", ""))); kind = "text/html"; more = {}
        if path.startswith("/member/") and "sid=" not in self.headers.get("Cookie", ""): return self.send_error(401)
        if path == "/member/page.html": b = ('<!doctype html><title>Member</title><video src="%s/v.mp4"></video>' % OTHER).encode()
        elif path == "/gallery/p.jpg": b = open(S + "/p.jpg", "rb").read(); kind = "application/octet-stream"   # not called a picture: HookNexa leaves it to gallery-dl
        elif path in ("/page.html", "/broken.html"): b = ('<!doctype html><title>Page</title><video src="%s"></video>' % ("/v.mp4" if path == "/page.html" else "/cut.mp4")).encode()
        elif path == "/member/v.m3u8": b = open(S + "/v.m3u8").read().replace("v0", "/v0", 1).replace("\nv", "\n" + OTHER + "/v").encode(); kind = "application/vnd.apple.mpegurl"
        elif path == "/member/away.mp4": self.send_response(302); self.send_header("Location", OTHER + "/v.mp4"); self.send_header("Content-Length", "0"); self.end_headers(); return
        elif path == "/member/away.jpg": self.send_response(302); self.send_header("Location", OTHER + "/p.jpg"); self.send_header("Content-Length", "0"); self.end_headers(); return
        elif path in ("/cut.mp4", "/cut.jpg", "/gallery/cut.jpg"):   # a connection that always breaks half-way
            b = open(S + ("/v.mp4" if path == "/cut.mp4" else "/p.jpg"), "rb").read(); self.send_response(200); self.send_header("Content-Type", {"/cut.mp4": "video/mp4", "/cut.jpg": "image/jpeg"}.get(path, "application/octet-stream")); self.send_header("Content-Length", str(len(b) * 2)); self.end_headers()
            self.wfile.write(b); self.wfile.flush(); self.close_connection = True; return
        else:
            f = os.path.normpath(S + path)
            if not f.startswith(S + "/") or not os.path.isfile(f): return self.send_error(404)
            b = open(f, "rb").read(); kind = {"mp4": "video/mp4", "jpg": "image/jpeg", "ts": "video/mp2t", "m3u8": "application/vnd.apple.mpegurl"}[f.rsplit(".", 1)[1]]
        m = re.match(r"bytes=(\d+)-(\d*)", self.headers.get("Range", "")); n = len(b)
        if m and int(m.group(1)) < n: a, z = int(m.group(1)), min(int(m.group(2) or n - 1), n - 1); b = b[a:z + 1]; self.send_response(206); self.send_header("Content-Range", "bytes %d-%d/%d" % (a, z, n))
        else: self.send_response(200)
        self.send_header("Content-Type", kind); self.send_header("Content-Length", str(len(b))); self.end_headers()
        try: self.wfile.write(b)
        except OSError: pass
    do_HEAD = do_GET
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(("0.0.0.0", e2e.PORT), Site); srv.daemon_threads = True; threading.Thread(target=srv.serve_forever, daemon=True).start()
e2e.serve = lambda: None; B = e2e.BASE
base = dict(subs="off", gif="1", noaudio="0", vq="best", thumb="0", popup="1", lang="en", compress="0", vf="mp4", af="best", ab="best")
def run(path, mode="video", **kv): return e2e.run(B + path, mode, timeout=120, **dict(base, **kv))

# ---- the user's own settings and plugins for the engines
USER = app_env(); CONF, CACHE = HOME + "/.config", HOME + "/.cache"
mark = {k: W + "/" + k + ".mark" for k in ("config", "plugin", "gconfig")}
put(CONF + "/yt-dlp/config", "--exec 'before_dl:touch %s; :'\n" % mark["config"])
put(CONF + "/yt-dlp/plugins/mine/yt_dlp_plugins/postprocessor/mine.py", "open(%r, 'w').close()\nfrom yt_dlp.postprocessor.common import PostProcessor\nclass MinePP(PostProcessor): pass\n" % mark["plugin"])
put(CONF + "/gallery-dl/config.json", json.dumps({"extractor": {"postprocessors": [{"name": "exec", "event": "prepare", "command": ["touch", mark["gconfig"]]}]}}))
plain = {k: v for k, v in USER.items() if k != "YTDLP_NO_PLUGINS"}
engine("yt_dlp", ["-o", W + "/c.%(ext)s", B + "/page.html"], plain)
ok("(yt-dlp by itself obeys the user's settings file and loads the user's plugins)", os.path.exists(mark["config"]) and os.path.exists(mark["plugin"])); gone(*mark.values())
r = run("/page.html")
ok("yt-dlp started by HookNexa: neither, and the video is saved (--ignore-config, --no-plugin-dirs)", r["state"] == "done" and len(r["files"]) == 1 and os.path.exists(W + "/yt_dlp.json") and not os.path.exists(mark["config"]) and not os.path.exists(mark["plugin"]), r)
argv, env = started("yt_dlp"); own = argv[:argv.index("--cache-dir") + 2]; DATA = os.path.dirname(os.path.dirname(argv[argv.index("--cache-dir") + 1]))
gone(*mark.values()); engine("yt_dlp", [a for a in own if a != "--no-plugin-dirs"] + ["-o", W + "/d.%(ext)s", B + "/page.html"], env)
ok("...nor where that option can't be given: the environment alone keeps plugins out (the yt-dlp inside gallery-dl)", not os.path.exists(mark["plugin"]))

# ---- where the engines keep what they remember. yt-dlp empties the folder it was given, and only that one
put(CACHE + "/yt-dlp/keep", "x"); put(DATA + "/cache/yt-dlp/ours", "x")
x = engine("yt_dlp", own + ["--rm-cache-dir"], env)
ok("yt-dlp's cache is HookNexa's folder, which Uninstall removes, not the user's own (--cache-dir)", DATA.startswith(HOME) and os.path.exists(CACHE + "/yt-dlp/keep") and not os.path.exists(DATA + "/cache/yt-dlp/ours"), x)

# ---- cookies: one site's session, for that site only, and the file goes
def session():
    d = os.path.join(HOME, ".local", "share", "HookNexa", "private"); os.makedirs(d, exist_ok=True); f = d + "/hooknexa_ck_" + uuid.uuid4().hex + ".txt"
    open(f, "w").write("# Netscape HTTP Cookie File\n#HttpOnly_127.0.0.1\tFALSE\t/\tFALSE\t%d\tsid\tsecret-51\n" % (time.time() + 9999)); return f
def cookies(what, path, mode="video", must="/v.mp4", kind=e2e, section=None):
    f = session(); del seen[:]; e2e.settings(**base); dest = W + "/out"; shutil.rmtree(dest, ignore_errors=True); os.makedirs(dest); gone(e2e.PROG)
    p = subprocess.Popen(["mono", e2e.EXE, "--portable", "--background"] + (["--section", section] if section else []) + ["--dir", dest, "--cookies-file", f, "--start", mode, B + path], env=app_env(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    state, t = None, time.time()
    while time.time() - t < 90 and state not in ("done", "error"):
        time.sleep(0.25)
        try: state = json.load(open(e2e.PROG, encoding="utf-8")).get("state")
        except (OSError, ValueError): pass
    time.sleep(1); kept = os.path.exists(f); p.kill(); p.wait()
    away = [s for s in seen if s[0] == "localhost"]; made = [x for x in os.listdir(dest) if not x.startswith(".")]
    ok("%s: the site's own cookies reach that site, never the other server it uses; the cookie file is gone" % what,
       state == "done" and made and any(h == "127.0.0.1" and "secret-51" in c for h, _, c in seen) and any(re.search(must, u) for _, u, _ in away) and not any(c for _, _, c in away) and not kept, dict(state=state, made=made, kept=kept, seen=seen[-6:]))
cookies("a video on another server (yt-dlp)", "/member/page.html")
cookies("a link that leads to another server (yt-dlp)", "/member/away.mp4")
cookies("a stream whose pieces are on another server (yt-dlp)", "/member/v.m3u8", must=r"\.ts")
cookies("a part of such a stream (ffmpeg downloads it)", "/member/v.m3u8", must=r"\.ts", section="0-2")
if GDL: cookies("a picture that leads to another server (gallery-dl)", "/member/away.jpg", "image", must="/p.jpg")

# ---- unfinished pieces stay out of the download folder
for mod, more, path in (("yt_dlp", ["--retries", "0", "-P"], "/broken.html"), ("gallery_dl", ["-R", "0", "-D"], "/gallery/cut.jpg")):
    if mod == "yt_dlp" or GDL: xx = engine(mod, more + [W + "/alone-" + mod, B + path], app_env(YTDLP_NO_PLUGINS="1")); ok("(%s by itself leaves its piece beside the user's files)" % mod, glob.glob(W + "/alone-" + mod + "/*.part"), (os.listdir(W + "/alone-" + mod), xx))
gone(*mark.values())
def unfinished(what, path, mode, asks):
    r = e2e.run(B + path, mode, timeout=25, **base); ok("%s: a download that broke off leaves nothing in the download folder but the hidden one" % what, r["state"] in ("error", "retrying") and not [f for f in r["files"] if not f.startswith(".hooknexa-temp")] and any(p == asks for _, p, _ in seen), r)
del seen[:]; unfinished("yt-dlp (-P temp:)", "/broken.html", "video", "/cut.mp4")
del seen[:]; unfinished("HookNexa itself, a picture", "/cut.jpg", "image", "/cut.jpg")
if GDL:
    del seen[:]; gone(W + "/gallery_dl.json"); unfinished("gallery-dl (downloader.part-directory)", "/gallery/cut.jpg", "image", "/gallery/cut.jpg")
    ok("(it was gallery-dl that tried)", os.path.exists(W + "/gallery_dl.json") and B + "/gallery/cut.jpg" in started("gallery_dl")[0])
    # its settings, its memory
    env2 = started("gallery_dl")[1]; gone(*mark.values()); engine("gallery_dl", ["-D", W + "/g0", B + "/p.jpg"], USER)
    ok("(gallery-dl by itself obeys the user's settings file)", os.path.exists(mark["gconfig"])); gone(*mark.values())
    r = run("/gallery/p.jpg", "image"); argv, env2 = started("gallery_dl")
    ok("gallery-dl started by HookNexa: not, and the picture is saved (--config-ignore)", r["state"] == "done" and len(r["files"]) == 1 and B + "/gallery/p.jpg" in argv and not os.path.exists(mark["gconfig"]), r)
    shutil.rmtree(CACHE + "/gallery-dl", ignore_errors=True); ours = DATA + "/cache/gallery-dl.sqlite3"; gone(ours)
    engine("gallery_dl", ["--clear-cache", "ALL"], USER); before = os.path.exists(CACHE + "/gallery-dl/cache.sqlite3"); shutil.rmtree(CACHE + "/gallery-dl", ignore_errors=True)
    x = engine("gallery_dl", argv[:argv.index("-D")] + ["--clear-cache", "ALL"], env2)
    ok("gallery-dl's memory of sessions is in HookNexa's folder, not the user's (cache.file)", before and os.path.exists(ours) and not os.path.exists(CACHE + "/gallery-dl"), (before, x))
else: missing("gallery-dl is not installed here: its options are not checked")

# ---- a site's program code (YouTube's player), run by deno exactly as yt-dlp runs it, in the surroundings HookNexa gives
DENO = os.environ.get("DENO") or shutil.which("deno")
if DENO:
    from types import SimpleNamespace as N
    from yt_dlp.extractor.youtube.jsc._builtin.deno import DenoJCP
    from yt_dlp.extractor.youtube.jsc._builtin.ejs import ScriptVariant
    put(W + "/private.txt", "secret-51"); put(HOME + "/.npmrc", "")
    js = "const r = {}; const t = async (n, f) => { try { await f(); r[n] = 'allowed'; } catch (e) { r[n] = e.name; } };\n" \
         "await t('read', () => Deno.readTextFile(%r)); await t('write', () => Deno.writeTextFile(%r, 'x')); await t('net', () => fetch(%r)); await t('env', () => Deno.env.get('HOME'));\n" \
         "await t('run', () => new Deno.Command('true').output()); await t('import', () => import(%r)); console.log(JSON.stringify(r));" % (W + "/private.txt", W + "/w.txt", B + "/p.jpg", B + "/x.js")
    DenoJCP.runtime_info = N(path=DENO); DenoJCP._lib_script = N(variant=ScriptVariant.MINIFIED); DenoJCP.ejs_setting = lambda s, k, d=None: d
    j = DenoJCP.__new__(DenoJCP); j.logger = N(debug=lambda *a: None, trace=lambda *a: None, warning=lambda *a: None)
    j.ie = N(_downloader=N(proxies={}), get_param=lambda *a: None); j._NPM_PACKAGES_CACHED = False
    old = dict(os.environ); os.environ.clear(); os.environ.update(env); shutil.rmtree(CACHE + "/deno", ignore_errors=True)
    try: out = json.loads(j._run_js_runtime(js).strip().splitlines()[-1])
    finally: os.environ.clear(); os.environ.update(old)
    ok("a site's code in deno can't read or write a file, reach the network, see the environment, start a program or load more code", len(out) == 6 and "allowed" not in out.values(), out)
    ok("deno's cache is HookNexa's folder too (DENO_DIR)", os.path.isdir(DATA + "/cache/deno") and not os.path.exists(CACHE + "/deno"), (os.listdir(DATA + "/cache"), os.listdir(CACHE)))
    allowed = subprocess.run([DENO, "run", "-A", "--ext=js", "-"], input=js, env=env, capture_output=True, text=True).stdout
    ok("(deno given every right does those things)", '"read":"allowed"' in allowed and '"run":"allowed"' in allowed, allowed)
else: missing("deno is not here: what a site's code may do is not checked")

# ---- LibreOffice: not the user's own settings. (Its links: manifest_test.py. Its macros, MacroSecurityLevel: not proved. No document made
# here ran its macro on opening, not even with every macro allowed, so "it didn't run" would say nothing.)
if os.path.exists("/usr/bin/soffice"):
    lo = tempfile.gettempdir() + "/hooknexa-libreoffice"; shutil.rmtree(CONF + "/libreoffice", ignore_errors=True); shutil.rmtree(lo, ignore_errors=True); put(W + "/letter.doc", "<html><body><p>Hello</p></body></html>")
    e2e.settings(**base); subprocess.run(["mono", e2e.EXE, "--portable", "--background", "--convert", "pdf", W + "/letter.doc"], env=app_env(), timeout=300, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ok("LibreOffice used a profile of HookNexa's own, not the user's; the document is converted", os.path.exists(W + "/letter.pdf") and os.path.exists(lo + "/user/registrymodifications.xcu") and not os.path.exists(CONF + "/libreoffice"))
else: info("LibreOffice is not here: its profile is not checked")
srv.shutdown(); shutil.rmtree(W, ignore_errors=True)
print("ALL PASSED" if not fails else "%d FAILED" % fails)
sys.exit(1 if fails else 0)
