# Ordinary files, end to end: the real HookNexa.exe (under mono) downloads from a local server (tests/files_server.py) that
# misbehaves on purpose. Every saved file is checked byte for byte (SHA-256 against the server's own bytes).
# Run: python3 tests/files_test.py   (after tests/build-mono.sh). Prints the measured numbers; exit 0 = all passed.
import glob, hashlib, json, os, re, shutil, signal, subprocess, sys, tempfile, time, urllib.parse, urllib.request, uuid
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import files_server as fs
from e2e import EXE, app_env
# its own home (settings, files.json, progress.json), so the other end-to-end tests never see what this one changed
HOME = os.path.join(tempfile.gettempdir(), "hooknexa-files-home")
PRIV = os.path.join(HOME, ".local", "share", "HookNexa", "private")   # where the host writes cookie files (current user only)
CFG = os.path.join(HOME, ".config", "HookNexa")
PROG = os.path.join(CFG, "progress.json")
def settings(**kv):
    os.makedirs(CFG, exist_ok=True)
    open(os.path.join(CFG, "settings.ini"), "w", encoding="utf-8").write("".join(k + "=" + v + "\n" for k, v in kv.items()))

W = os.path.join(tempfile.gettempdir(), "hooknexa-files")
srv = fs.start(0)
BASE = "http://127.0.0.1:%d" % srv.server_address[1]
fails = 0
def ok(name, cond, extra=""):
    global fails
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "   " + str(extra))); sys.stdout.flush(); fails += not cond

def url(name, **q):
    q.setdefault("key", uuid.uuid4().hex[:8])
    return BASE + "/file/" + urllib.parse.quote(name) + "?" + urllib.parse.urlencode(q), q["key"]
def expect(q, ver=0):
    size = int(q.get("newsize", q.get("size", 1000))) if ver else int(q.get("size", 1000))
    return fs.sha256(fs.data(int(q.get("seed", 1)) + 1000 * ver, size))
def sha(f): return hashlib.sha256(open(f, "rb").read()).hexdigest()
def st(key): return fs.stats(key)
def fresh(name):
    d = os.path.join(W, name); shutil.rmtree(d, ignore_errors=True); os.makedirs(d); return d
def saved(d): return sorted(f for f in glob.glob(d + "/*") if os.path.isfile(f))
def leftovers(d): return glob.glob(d + "/.hooknexa-temp/**", recursive=True)

def fetch(links, d, *extra, timeout=120):
    if isinstance(links, str): links = [links]
    t0 = time.time()
    p = subprocess.run(["mono", EXE, "--fetch"] + links + ["--dir", d] + [str(x) for x in extra], capture_output=True, text=True, timeout=timeout,
                       env=app_env(HOME))
    out = p.stdout
    info = {"rc": p.returncode, "out": out, "secs": time.time() - t0}
    for line in out.splitlines():
        w = line.split()
        if w and w[0] == "max-running": info.update(running=int(w[1]), conns=int(w[3]), secs_inside=float(w[5]))
        if w and w[0] == "parts": info.update(parts=int(w[1]), restarts=int(w[3]))
        if w[:2] == ["net", "read"]: info.update(net_read=int(w[2]), net_written=int(w[4]))   # the app's own count, this run
    return info

shutil.rmtree(W, ignore_errors=True); os.makedirs(W); shutil.rmtree(HOME, ignore_errors=True)
MB = 1 << 20

# ---------------------------------------------------------------- 1. several connections, measured
# T-1 (audit r7): the speed is timed by the server (first to last body byte for that file), so starting the program and
# connecting don't count, and compared with what one connection must take at the server's own limit: 8 MB at 512 KB/s = 16 s.
# Eight connections need about 2 s; they must stay under a third of the 16 s. "No byte asked twice" is the app's own count of
# what it read and wrote: what the server pushed into the sockets includes bytes the app never read (a part cut short because
# another connection took its end), more of them on a loaded machine; that figure is only printed.
q = dict(size=8 * MB, rate=512 * 1024, seed=11)
ONE = q["size"] / q["rate"]
u1, k1 = url("big.bin", **q)
d = fresh("one")
r1 = fetch(u1, d, "--connections", 1)
u8, k8 = url("big.bin", **q)
d8 = fresh("eight")
r8 = fetch(u8, d8, "--connections", 8)
f1, f8 = saved(d), saved(d8)
def server_secs(k): return st(k).get("t1", 0) - st(k).get("t0", 0)
t1, t8 = server_secs(k1), server_secs(k8)
ok("one connection: the file is right", r1["rc"] == 0 and len(f1) == 1 and sha(f1[0]) == expect(q), r1["out"][-400:])
ok("eight connections: the file is right", r8["rc"] == 0 and len(f8) == 1 and sha(f8[0]) == expect(q), r8["out"][-400:])
ok("eight connections: the server saw several at once (max %d), every part asked by range (%d)" % (st(k8)["max"], st(k8)["ranged"]),
   st(k8)["max"] >= 6 and st(k8)["ranged"] == st(k8)["requests"])
nr8, nw8 = r8.get("net_read", -1), r8.get("net_written", -1)
ok("eight connections: no byte asked twice: every byte written once (%d of %d), at most one 64 KB buffer read beyond that per connection (%d)" % (nw8, q["size"], nr8 - nw8),
   nw8 == q["size"] and 0 <= nr8 - nw8 <= 8 * 65536, r8["out"][-400:])
print("   measured by the server: %d bytes at 512 KB/s per connection: 1 connection %.2f s (at least %.0f), 8 connections %.2f s; it pushed %d bytes for the eight" % (q["size"], t1, ONE, t8, st(k8)["bytes"]))
ok("one connection is held to the server's limit (%.2f s of %.0f)" % (t1, ONE), t1 >= ONE * 0.9)
ok("eight connections are faster when the server limits each one (%.2f s, a third of one connection's %.0f s is %.2f)" % (t8, ONE, ONE / 3), 0 < t8 < ONE / 3)
ok("nothing temporary is left behind", not leftovers(d) and not leftovers(d8), leftovers(d8))

# ---------------------------------------------------------------- 2. no byte ranges: one clean connection
q = dict(size=3 * MB, ranges=0, seed=12); u, k = url("noranges.bin", **q); d = fresh("noranges"); r = fetch(u, d)
ok("no byte ranges: one connection, right file", r["rc"] == 0 and sha(saved(d)[0]) == expect(q) and st(k)["max"] == 1 and st(k)["ranged"] == 0, r["out"][-300:])
q = dict(size=3 * MB, ranges=0, drop=MB, drops=1, seed=13); u, k = url("noranges-drop.bin", **q); d = fresh("noranges-drop"); r = fetch(u, d)
ok("no byte ranges + a dropped connection: starts again from zero, right file (%d requests)" % st(k)["requests"],
   r["rc"] == 0 and sha(saved(d)[0]) == expect(q) and st(k)["requests"] == 2, r["out"][-300:])
q = dict(size=2 * MB, nolen=1, seed=14); u, k = url("nolength", **q); d = fresh("nolen"); r = fetch(u, d)
ok("no Content-Length: the end of the connection is the end of the file", r["rc"] == 0 and len(saved(d)) == 1 and sha(saved(d)[0]) == expect(q), r["out"][-300:])
q = dict(size=2 * MB, ranges=0, short=5000, shorts=1, seed=15); u, k = url("short.bin", **q); d = fresh("short"); r = fetch(u, d)
ok("an answer shorter than it promised is never saved as the file", r["rc"] == 0 and sha(saved(d)[0]) == expect(q) and st(k)["requests"] == 2, r["out"][-300:])

# ---------------------------------------------------------------- 3. bad networks
q = dict(size=4 * MB, drop=300000, drops=6, seed=21); u, k = url("drops.bin", **q); d = fresh("drops"); r = fetch(u, d, "--connections", 4)
ok("six dropped connections: retried, right file (%d requests)" % st(k)["requests"], r["rc"] == 0 and sha(saved(d)[0]) == expect(q), r["out"][-500:])
q = dict(size=4 * MB, stall=500000, stalls=1, rate=2 * MB, seed=22); u, k = url("stall.bin", **q); d = fresh("stall")
r = fetch(u, d, "--connections", 4, "--stall", 2)
ok("a silent connection is replaced after 2 s, right file (%.1f s)" % r["secs_inside"],
   r["rc"] == 0 and sha(saved(d)[0]) == expect(q) and "stalled" in r["out"] and r["secs_inside"] < 15, r["out"][-500:])
# the connection that replaces a silent one is slow to answer (a loaded server or PC): the reconnect itself must not be
# taken for another silent connection (it has its own time limit), or every retry is cut and the back-off grows
q = dict(size=4 * MB, stall=500000, stalls=1, rate=2 * MB, slow=3, slows="2-9", seed=24); u, k = url("stallslow.bin", **q); d = fresh("stallslow")
r = fetch(u, d, "--connections", 1, "--stall", 2)
ok("a silent connection is replaced once, and its slow replacement is waited for, not cut again (%d 'stalled', %.1f s)" % (r["out"].count("stalled"), r["secs_inside"]),
   r["rc"] == 0 and sha(saved(d)[0]) == expect(q) and r["out"].count("stalled") == 1, r["out"][-600:])
q = dict(size=4 * MB, maxconn=2, rate=2 * MB, seed=23); u, k = url("maxconn.bin", **q); d = fresh("maxconn"); r = fetch(u, d, "--connections", 8)
ok("a server that allows 2 connections: HookNexa settles on fewer, right file (refused %d)" % st(k)["refused"],
   r["rc"] == 0 and sha(saved(d)[0]) == expect(q) and st(k)["max"] <= 2, r["out"][-500:])
q = dict(size=4 * MB, wholeafter=2, rate=2 * MB, seed=24); u, k = url("whole.bin", **q); d = fresh("whole"); r = fetch(u, d, "--connections", 4)
ok("a server that stops honouring ranges: finished anyway, right file (%.1f s)" % r["secs_inside"],
   r["rc"] == 0 and sha(saved(d)[0]) == expect(q) and r["secs_inside"] < 30, r["out"][-500:])
q = dict(size=4 * MB, short=7000, shorts=3, seed=25); u, k = url("rshort.bin", **q); d = fresh("rshort"); r = fetch(u, d, "--connections", 4)
ok("parts that end early are asked again, right file", r["rc"] == 0 and sha(saved(d)[0]) == expect(q), r["out"][-500:])
u, k = url("missing.zip", status=404); d = fresh("404"); r = fetch(u, d)
ok("404: fails at once (%.1f s, %d request), nothing saved, nothing left" % (r["secs_inside"], st(k)["requests"]),
   r["rc"] == 1 and not saved(d) and not leftovers(d) and st(k)["requests"] == 1, (r["out"][-300:], leftovers(d)))
u, k = url("report.pdf", size=3000, ct="text/html; charset=utf-8"); d = fresh("html"); r = fetch(u, d)
ok("a .pdf link that answers with a web page (a sign-in page): not saved as report.pdf, says why", r["rc"] == 1 and not saved(d) and not leftovers(d) and "web page" in r["out"], r["out"][-300:])
u, k = url("gone.zip", status=500); d = fresh("500"); r = fetch(u, d, "--retry-unit", 100)
ok("500 every time: gives up after retries with back-off (%d requests, %.0f s)" % (st(k)["requests"], r["secs_inside"]), r["rc"] == 1 and not saved(d) and st(k)["requests"] >= 5)

# ---------------------------------------------------------------- 4. the file changes on the server: never stitched
for label, extra in (("ETag", {}), ("Last-Modified only", {"etag": 0}), ("size only", {"etag": 0, "lm": 0, "newsize": 4 * MB + 12345})):
    q = dict(size=4 * MB, change=3, rate=MB, seed=31, **extra); u, k = url("changes.bin", **q); d = fresh("change"); r = fetch(u, d, "--connections", 4)
    ok("file changed during the download (%s): started again, the saved file is the new version whole" % label,
       r["rc"] == 0 and len(saved(d)) == 1 and sha(saved(d)[0]) == expect(q, 1) and r.get("restarts") == 1, r["out"][-500:])

# ---------------------------------------------------------------- 5. continue after a crash (killed), and after a change
def killed_then_continue(q, name, flip=False):
    u, k = url(name, **q); d = fresh("resume-" + name); jid = uuid.uuid4().hex[:12]
    p = subprocess.Popen(["mono", EXE, "--fetch", u, "--dir", d, "--id", jid, "--connections", "4"], stdout=subprocess.PIPE, text=True, env=app_env(HOME))
    got = 0   # what the app says it has saved ("kept N": state.json is on the disk): killed right after such a save, not at a
    for line in p.stdout:   # percentage on the screen - how far the screen is ahead depends on the disk, not on HookNexa's promise
        if line.startswith("kept "): got = int(line.split()[1])
        if got > int(q["size"]) * 0.4: break
    p.send_signal(signal.SIGKILL); p.wait()
    before = st(k)["bytes"]
    if flip: fs.flip(k)
    r = fetch(u, d, "--id", jid, "--connections", 4)
    return r, d, got, st(k)["bytes"] - before, k
q = dict(size=8 * MB, rate=MB, seed=41)
r, d, got, after, k = killed_then_continue(q, "crash.bin")
# Judged by the app's own numbers, never by what the server pushed into the socket (on a loaded machine the system buffers
# bytes the app never read): "kept" is what it found on disk when it continued (state.json promises only bytes that were
# flushed before the kill); then every missing byte is written exactly once, and what it read beyond that is at most one
# read buffer (64 KB) for each of its 4 connections (a part handed to another connection, the last read of a part).
kept = int(r["out"].split("continuing: ")[1].split()[0]) if "continuing: " in r["out"] else 0
missing = q["size"] - kept
nr, nw = r.get("net_read", -1), r.get("net_written", -1)
ok("killed after the app had saved %.0f%%: %.0f%% was safely on disk and kept; the app wrote the %.2f MB missing once (%.2f MB written) and read %.0f KB more than that, right file"
   % (got * 100.0 / q["size"], kept * 100.0 / q["size"], missing / MB, nw / MB, (nr - nw) / 1024.0),
   r["rc"] == 0 and sha(saved(d)[0]) == expect(q) and kept >= got and kept >= q["size"] * 0.25 and nw == missing and 0 <= nr - nw <= 4 * 64 * 1024, r["out"][-500:])
q = dict(size=8 * MB, rate=MB, seed=42)
r, d, got, after, k = killed_then_continue(q, "crash-change.bin", flip=True)
ok("killed, then the file changed on the server: not stitched, starts from zero, the new version whole",
   r["rc"] == 0 and sha(saved(d)[0]) == expect(q, 1) and r.get("restarts") == 1, r["out"][-500:])

# ---------------------------------------------------------------- 6. names, never overwriting
def name_of(cd=None, path="x.bin", **kv):
    q = dict(size=1000, seed=51, **kv)
    if cd: q["cd"] = cd
    u, k = url(path, **q); d = fresh("names"); r = fetch(u, d)
    f = saved(d)
    return os.path.basename(f[0]) if r["rc"] == 0 and len(f) == 1 else ("<rc %d, %s>" % (r["rc"], f))
n = name_of("attachment; filename=\"fallback.zip\"; filename*=UTF-8''%D9%85%D9%84%D9%81%20%D8%AA%D8%AC%D8%B1%D9%8A%D8%A8%D9%8A.zip")
ok("RFC 5987 name (Arabic): %s" % n, n == "ملف تجريبي.zip", n)
n = name_of("attachment; filename=\"تقرير السنة.pdf\"")
ok("raw UTF-8 bytes in filename=: %s" % n, n == "تقرير السنة.pdf", n)
n = name_of("attachment; filename=\"a<b>:c?|*.txt\"")
ok("illegal characters replaced: %s" % n, n == "a_b__c___.txt", n)
n = name_of("attachment; filename=\"../../../evil.exe\"")
ok("a path in the name cannot leave the folder: %s" % n, n == "evil.exe" and not os.path.exists(os.path.join(W, "evil.exe")), n)
n = name_of("attachment; filename=\"CON.txt\"")
ok("reserved Windows name: %s" % n, n == "_CON.txt", n)
n = name_of(None, "My Report ✓.pdf")
ok("percent-encoded link: %s" % n, n == "My Report ✓.pdf", n)
n = name_of(None, "download", ct="application/zip")
ok("no name anywhere: named from the type: %s" % n, n == "download.zip", n)
q = dict(size=4 * MB, rate=MB, seed=55); u, k = url("mirror.bin", **q)
d = fresh("mirrors"); rm = fetch(BASE + "/m/file/mirror.bin?" + u.split("?", 1)[1], d, "--connections", 4)
ok("a link that sends each visit to another mirror: every connection stays on the first one (%d visits to the link), right file" % st("mirrors:" + k)["requests"],
   rm["rc"] == 0 and rm.get("restarts") == 0 and sha(saved(d)[0]) == expect(q) and st(k)["max"] >= 3, rm["out"][-400:])
q = dict(size=5000, seed=52); u, k = url("setup.exe", **q)
r = BASE + "/r/3/file/setup.exe?" + u.split("?", 1)[1]
d = fresh("redirect"); rr = fetch(r, d)
ok("three redirects: right file, named from the final link", rr["rc"] == 0 and [os.path.basename(x) for x in saved(d)] == ["setup.exe"] and sha(saved(d)[0]) == expect(q), rr["out"][-300:])
d = fresh("twice"); open(os.path.join(d, "same.bin"), "wb").write(b"mine")
q = dict(size=7000, seed=53); u, k = url("same.bin", **q); fetch(u, d); u, k = url("same.bin", **q); fetch(u, d)
names = [os.path.basename(x) for x in saved(d)]
ok("never over an existing file: %s, the user's own file untouched" % names,
   names == ["same (2).bin", "same (3).bin", "same.bin"] and open(os.path.join(d, "same.bin"), "rb").read() == b"mine" and sha(os.path.join(d, "same (3).bin")) == expect(q))
q = dict(size=3000, seed=54); u, k = url("x.bin", **q); d = fresh("suggested"); fetch(u, d, "--name", "Browser name.iso")
ok("the browser's suggested name wins", [os.path.basename(x) for x in saved(d)] == ["Browser name.iso"])

# ---------------------------------------------------------------- 7. the list: a cap on downloads at once, a speed limit
qs = [dict(size=2 * MB, rate=MB, seed=60 + i) for i in range(4)]
us = [url("many-%d.bin" % i, **q)[0] for i, q in enumerate(qs)]
d = fresh("many"); r = fetch(us, d, "--at-once", 2, "--connections", 2)
f = saved(d)
ok("four links, two at a time: max %d running, all four right" % r.get("running", -1),
   r["rc"] == 0 and r.get("running") == 2 and len(f) == 4 and all(sha(os.path.join(d, "many-%d.bin" % i)) == expect(q) for i, q in enumerate(qs)), r["out"][-300:])
q = dict(size=3 * MB, seed=70); u, k = url("limited.bin", **q); d = fresh("limit"); r = fetch(u, d, "--limit", 1024, "--connections", 4)
rate = 3 * 1024 / r["secs_inside"]
fb = re.search(r"first-bytes-at ([0-9.]+)", r["out"]); flowing = r["secs_inside"] - (float(fb.group(1)) if fb else 0)
rate_data = 3 * 1024 / flowing if flowing > 0 else 0
print("   measured: speed limit 1024 KB/s, 4 connections: %.0f KB/s on average, %.0f KB/s while data flowed" % (rate, rate_data))
# never above the limit, counted from the start (connecting included: the strict side); not far below it while data flows
# (starting the program and connecting are not the limiter's doing: on a loaded machine they took 1.5 s, load run 5)
ok("the overall speed limit holds (%.0f KB/s from the start, %.0f KB/s while data flowed, for a 1024 KB/s limit), right file" % (rate, rate_data),
   r["rc"] == 0 and rate < 1100 and 700 < rate_data < 1100 and sha(saved(d)[0]) == expect(q), r["out"][-300:])

q = dict(size=6 * MB, rate=MB, seed=71); u, k = url("pause.bin", **q); d = fresh("pause"); r = fetch(u, d, "--connections", 4, "--pause-at", 2 * MB)
# "bytes kept" is judged by what HookNexa had on disk when it stopped and what it found again when it continued - not by
# the bytes the server pushed into the socket: on a loaded machine the system buffers megabytes the app never read, and
# a test that counted those failed 1 time in 5 (load run 1) although nothing was lost.
def kept(out, word):
    m = re.search(r"state while " + word + r": \d+, bytes (\d+)", out); c = re.findall(r"continuing: (\d+) of", out)
    return (int(m.group(1)) if m else -1), (int(c[-1]) if c else -1)
held, again = kept(r["out"], "paused")
ok("Pause, then Continue: paused for real (%s), continued from all %d bytes it had (%d), right file, no restart" % (r["out"].split("state while paused: ")[-1].split(",")[0], held, again),
   r["rc"] == 0 and "state while paused: 2" in r["out"] and sha(saved(d)[0]) == expect(q) and held > 0 and again >= held and r.get("restarts") == 0, r["out"][-400:])
q = dict(size=6 * MB, rate=MB, seed=72); u, k = url("place.bin", **q); d = fresh("place"); r = fetch(u, d, "--connections", 4, "--at-once", 1, "--video-at", 2 * MB)
held, again = kept(r["out"], "the video ran")
ok("Downloads at once = 1 and a video starts: the file waits (all %d bytes kept: continued from %d), then continues by itself, right file, no restart" % (held, again),
   r["rc"] == 0 and "state while the video ran: 0" in r["out"] and sha(saved(d)[0]) == expect(q) and held > 0 and again >= held and r.get("restarts") == 0, r["out"][-400:])
q = dict(size=6 * MB, rate=MB, seed=73); u, k = url("cancel.bin", **q); d = fresh("cancel"); r = fetch(u, d, "--connections", 4, "--cancel-at", MB)
ok("Cancel: nothing saved, its hidden folder deleted, the download folder clean", r["rc"] == 1 and not saved(d) and not os.path.exists(os.path.join(d, ".hooknexa-temp")) and "folder left: False" in r["out"], r["out"][-300:])

# ---------------------------------------------------------------- 8. through the app: any link, no mode to choose; the browser hand-off
def forget_list():
    """A new empty file list: files.json with its .bak and any temporary copies (HookNexa reads the .bak when the file is
    missing, since it never deletes the list itself)."""
    for n in (os.listdir(CFG) if os.path.isdir(CFG) else []):
        if n == "files.json" or n == "files.json.bak" or (n.startswith("files.json.") and n.endswith(".tmp")):
            os.remove(os.path.join(CFG, n))

SEEN = []   # every card state app() saw, in order
def app(link, *args, timeout=60, sub="app"):
    del SEEN[:]
    d = fresh(sub)
    if os.path.exists(PROG): os.remove(PROG)
    forget_list()
    fj = os.path.join(CFG, "files.json")
    settings(dir=d, lang="en")
    p = subprocess.Popen(["mono", EXE, "--portable", "--background", "--dir", d] + list(args) + [link], env=app_env(HOME),
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    state, prog, t0 = None, {}, time.time()
    while time.time() - t0 < timeout:
        time.sleep(0.25)
        try: prog = json.load(open(PROG, encoding="utf-8")); state = prog.get("state")
        except Exception: continue
        SEEN.append(prog)
        if state in ("done", "error", "cancelled"): break
    time.sleep(0.5)
    p.kill(); p.wait()
    files = json.load(open(fj, encoding="utf-8")) if os.path.exists(fj) else []
    return state, prog, d, files
q = dict(size=3 * MB, seed=80, cd="attachment; filename=\"tool.bin\""); u, k = url("get", **q)
state, prog, d, lst = app(u, "--start", "video")
ok("a link with no extension, sent as 'video': the server says it's a file -> the file list saves it (card: %s)" % state,
   state == "done" and [os.path.basename(x) for x in saved(d)] == ["tool.bin"] and sha(saved(d)[0]) == expect(q) and prog.get("file") == saved(d)[0] and len(lst) == 1)
q = dict(size=MB, seed=81); u, k = url("disk.iso", **q)
state, prog, d, lst = app(u, "--start", "video")
ok("a link ending in .iso goes straight to the file list (1 request: no extra question to the server)",
   state == "done" and sha(saved(d)[0]) == expect(q) and st(k)["requests"] <= 2, (state, st(k)["requests"]))
VERSION = re.search(r'public const string Version = "([^"]+)"', open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src", "HookNexa.cs"), encoding="utf-8-sig").read()).group(1)
HONEST = "HookNexa/" + VERSION + " (+https://github.com/11MORAD11/HookNexa)"
ok("F2: a link given to HookNexa is fetched with an honest User-Agent naming HookNexa and its page (%s)" % sorted(set(st(k)["agents"])),
   set(st(k)["agents"]) == {HONEST}, st(k)["agents"])
q = dict(size=MB, seed=97, needbrowser="1"); u, k = url("guarded.zip", **q)
state, prog, d, lst = app(u, "--start", "video")
ok("L-6: a server that refuses the honest User-Agent (403) gets one more try with a browser's, and the file is saved (%s)" % [a[:12] for a in st(k)["agents"]],
   state == "done" and sha(saved(d)[0]) == expect(q) and st(k)["agents"][0] == HONEST and any(a.startswith("Mozilla/") for a in st(k)["agents"]), (state, st(k)["agents"]))
state, prog, d, lst = app(BASE + "/page.html", "--start", "video", timeout=150)
ok("a web page still goes to the video engine, not to the file list (card: %s)" % state, state is not None and lst == [], (state, lst))
# the browser hand-off: link + referrer + suggested name + that site's cookies (the cookie file is HookNexa's own, deleted after use)
os.makedirs(PRIV, exist_ok=True); ck = os.path.join(PRIV, "hooknexa_ck_" + uuid.uuid4().hex + ".txt")
open(ck, "w").write("# Netscape HTTP Cookie File\n127.0.0.1\tFALSE\t/\tFALSE\t0\tsid\tS3cr3t\nother.example\tFALSE\t/\tFALSE\t0\tleak\tno\n")
q = dict(size=2 * MB, seed=82, cookie="S3cr3t", referer="https://shop.example/page"); u, k = url("dl", **q)
state, prog, d, lst = app(u, "--start", "file", "--name", "تقرير.pdf", "--cookies-file", ck, "--referer", "https://shop.example/page")
cks = set(st(k)["cookies"])
ok("F2: a browser hand-off keeps a browser User-Agent (the server was answering the browser) (%s)" % sorted(set(st(k)["agents"])),
   st(k)["agents"] and all(x.startswith("Mozilla/5.0 ") for x in st(k)["agents"]), st(k)["agents"])
ok("browser hand-off: suggested name, referrer and the site's cookie used; right file", state == "done" and [os.path.basename(x) for x in saved(d)] == ["تقرير.pdf"]
   and sha(saved(d)[0]) == expect(q), (state, saved(d), st(k)))
ok("browser hand-off: only this site's cookie went out (%s), the cookie file is deleted, none in files.json" % sorted(cks),
   cks == {"sid=S3cr3t"} and not os.path.exists(ck) and "sid=" not in open(os.path.join(CFG, "files.json"), encoding="utf-8").read())
REAL_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36"
q2 = dict(size=MB, seed=88); u2, k2 = url("handed.zip", **q2)
state2, prog2, d2, lst2 = app(u2, "--start", "file", "--ua", REAL_UA)
ok("hand-off: the browser's own User-Agent (sent by the extension) is used for that file, on every connection",
   state2 == "done" and set(st(k2)["agents"]) == {REAL_UA}, (state2, sorted(set(st(k2)["agents"]))))
# H-A: a browser hand-off is never saved when it turns out to be a program, installer, script, disk image or macro document:
# by the server's name (Content-Disposition), its type, or the first bytes (MZ); the card says "error", so the browser
# goes on with its own copy and its own checks. A link pasted by the user is the user's choice and is saved as asked.
for label, name, q in [("Content-Disposition names setup.exe", "dl", dict(size=MB, seed=91, cd='attachment; filename="setup.exe"')),
                       ("the type is application/x-msdownload", "dl", dict(size=MB, seed=92, ct="application/x-msdownload")),
                       ("Content-Disposition names a disk image (.vhdx)", "dl", dict(size=MB, seed=93, cd='attachment; filename="disk.vhdx"')),
                       ("Content-Disposition names a macro document (.docm)", "dl", dict(size=MB, seed=94, cd='attachment; filename="invoice.docm"')),
                       ("the first bytes are a Windows program (MZ)", "report.bin", dict(size=MB, seed=95, magic="4d5a90000300000004000000")),
                       ("an archive's name hides a Windows program (photos.zip starting with MZ)", "photos.zip", dict(size=MB, seed=98, magic="4d5a90000300000004000000")),
                       ("an archive's name hides a disk image (VHDX)", "backup.zip", dict(size=MB, seed=99, magic="7668647866696c65"))]:
    u, k = url(name, **q)
    state, prog, d, lst = app(u, "--start", "file")
    ok("H-A: a browser hand-off is refused and left to the browser when " + label + " (card: %s)" % state,
       state == "error" and saved(d) == [] and leftovers(d) == [], (state, saved(d), prog))
# S-2: in a long download folder the name is shortened for Windows' 260-character limit; an extension longer than 12
# characters is dropped then, and the name must not end at an inner dot ("x.hta.zzz..." must never be saved as "x.hta")
longsub = "long-" + "d" * max(1, 150 - len(os.path.join(W, "")) - 5)
q = dict(size=MB, seed=89, cd='attachment; filename="' + "x" * 90 + ".hta." + "z" * 20 + '"'); u, k = url("dl", **q)
state, prog, d, lst = app(u, "--start", "file", sub=longsub)
names = [os.path.basename(x) for x in saved(d)]
ok("S-2: a hand-off into a long folder: the shortened name never ends in a runnable extension (%s)" % [n[-10:] for n in names],
   state in ("done", "error") and len(d) >= 140 and not any(re.search(r"\.(hta|exe|js|vbs|bat|cmd)$", n, re.I) for n in names) and leftovers(d) == [], (state, names))
q = dict(size=MB, seed=96, cd='attachment; filename="tool-setup.exe"'); u, k = url("dl", **q)
state, prog, d, lst = app(u, "--start", "video")
ok("H-A: the same program from a link the user pasted is saved (the user's own choice), with its server name",
   state == "done" and [os.path.basename(x) for x in saved(d)] == ["tool-setup.exe"], (state, saved(d)))
# the extension keeps the browser's own copy paused until the card reports real bytes on disk ("bytes" > 0), then removes it
q = dict(size=3 * MB, rate=MB, seed=83); u, k = url("slow.bin", **q)
state, prog, d, lst = app(u, "--start", "file")
moving = [x.get("bytes") for x in SEEN if x.get("state") == "downloading" and isinstance(x.get("bytes"), int) and x.get("bytes") > 0]
ok("browser hand-off: the card reports the bytes on disk while it downloads (%d reports, first %s), the whole size when done (%s)" % (len(moving), moving[:1], prog.get("bytes")),
   state == "done" and moving and all(0 < b <= q["size"] for b in moving) and prog.get("bytes") == q["size"], (state, SEEN[-3:]))
# the browser's size: a hand-off is kept only when HookNexa got exactly the file the browser was downloading
q = dict(size=MB, seed=85); u, k = url("sized.bin", **q)
state, prog, d, lst = app(u, "--start", "file", "--size", str(q["size"]))
ok("browser hand-off with the browser's size: saved (%s)" % state, state == "done" and sha(saved(d)[0]) == expect(q))
q = dict(size=MB, seed=86); u, k = url("other.bin", **q)
state, prog, d, lst = app(u, "--start", "file", "--size", str(q["size"] + 1234))
ok("browser hand-off of another size than the browser expected: fails, nothing saved (the browser keeps its copy) (%s)" % state, state == "error" and not saved(d), (state, saved(d)))
def handoff_cookies(link):
    os.makedirs(PRIV, exist_ok=True); ck = os.path.join(PRIV, "hooknexa_ck_" + uuid.uuid4().hex + ".txt")
    open(ck, "w").write("# Netscape HTTP Cookie File\n127.0.0.1\tFALSE\t/\tFALSE\t0\tsid\tS3cr3t\n")
    return app(link, "--start", "file", "--cookies-file", ck)
q = dict(size=MB, seed=84); u, k = url("cdn.bin", **q)
state, prog, d, lst = handoff_cookies(BASE + "/x/" + u.split("/", 3)[3])
ok("a redirect to another host: the file comes, the site's cookie does not follow it (%s)" % sorted(set(st(k)["cookies"])),
   state == "done" and sha(saved(d)[0]) == expect(q) and set(st(k)["cookies"]) == {""}, (state, st(k)["cookies"]))
q = dict(size=MB, seed=85, cookie="S3cr3t"); u, k = url("same.bin", **q)
state, prog, d, lst = handoff_cookies(BASE + "/r/2/" + u.split("/", 3)[3])
ok("redirects on the same site keep its cookie", state == "done" and sha(saved(d)[0]) == expect(q) and set(st(k)["cookies"]) == {"sid=S3cr3t"}, (state, st(k)["cookies"]))
# M-1 (audit r6): a hand-off's watch follows only its own job. The app writes each stamped hand-off's progress to
# handoff/<stamp>.json with that stamp as "job"; the native host, asked to watch a hand-off ("own"), relays only that job -
# never progress.json's other downloads (another file's Cancel used to erase the browser's copy, its "done" to resume it).
def handoff_app(link, stamp, *args, timeout=60):
    d = fresh("handoff")
    forget_list()
    hp = os.path.join(CFG, "handoff", "%d.json" % stamp)
    if os.path.exists(hp): os.remove(hp)
    settings(dir=d, lang="en")
    p = subprocess.Popen(["mono", EXE, "--portable", "--background", "--dir", d, "--start", "file", "--stamp", str(stamp)] + list(args) + [link],
                         env=app_env(HOME), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    seen, t0 = [], time.time()
    while time.time() - t0 < timeout:
        time.sleep(0.25)
        try: pr = json.load(open(hp, encoding="utf-8"))
        except Exception: continue
        if not seen or seen[-1] != pr: seen.append(pr)
        if pr.get("state") in ("done", "error", "cancelled"): break
    time.sleep(0.5)
    p.kill(); p.wait()
    return seen, d
STAMP = 1766300000004321
q = dict(size=MB, seed=87); u, k = url("own.zip", **q)
if os.path.exists(PROG): os.remove(PROG)
seen, d = handoff_app(u, STAMP, "--size", str(q["size"]))
ok("M-1: a stamped hand-off writes its own progress, every message with its own stamp, and ends done (%s)" % [x.get("state") for x in seen][-3:],
   seen and seen[-1].get("state") == "done" and all(x.get("job") == STAMP for x in seen) and sha(saved(d)[0]) == expect(q)
   and not os.path.exists(PROG), (seen[-2:], os.path.exists(PROG)))
def frame(obj):
    b = json.dumps(obj).encode("utf-8"); return len(b).to_bytes(4, "little") + b
def read_frames(proc, until, limit=12):
    import select
    # what a call has read past its last whole frame stays for the next one (the host writes a frame's length and its text
    # separately: a call ending between the two threw the length away, and the next frames were read out of step)
    out, buf, t0 = [], getattr(proc, "left", b""), time.time()
    while time.time() - t0 < limit:
        r, _, _ = select.select([proc.stdout], [], [], 0.2)
        if r:
            chunk = os.read(proc.stdout.fileno(), 65536)
            if not chunk: break
            buf += chunk
        while len(buf) >= 4 and len(buf) >= 4 + int.from_bytes(buf[:4], "little"):
            n = int.from_bytes(buf[:4], "little"); out.append(json.loads(buf[4:4 + n])); buf = buf[4 + n:]
        if out and until(out[-1]): break
    proc.left = buf
    return out
os.makedirs(os.path.join(CFG, "handoff"), exist_ok=True)
S = 1766300000005555
hp = os.path.join(CFG, "handoff", "%d.json" % S)
if os.path.exists(hp): os.remove(hp)
json.dump({"job": S + 60000, "state": "cancelled", "by": "user", "bytes": 0}, open(PROG, "w"))   # another download's Cancel
host = subprocess.Popen(["mono", EXE, "chrome-extension://" + "ijcahpgjmjnpbfjbinekcabnedhoiegp" + "/"], env=app_env(HOME),
                        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
host.stdin.write(frame({"watch": True, "since": S, "handoff": True, "own": True})); host.stdin.flush()
def later():
    time.sleep(1.5)
    json.dump({"job": S, "state": "downloading", "bytes": 10, "pct": 1}, open(hp + ".tmp", "w")); os.replace(hp + ".tmp", hp)
    time.sleep(1.0)
    json.dump({"job": S + 70000, "state": "done", "bytes": 5}, open(PROG, "w"))                 # another download's "done"
    time.sleep(1.0)
    json.dump({"job": S, "state": "done", "bytes": 20, "pct": 100}, open(hp + ".tmp", "w")); os.replace(hp + ".tmp", hp)
import threading
w = threading.Thread(target=later); w.start()
got = read_frames(host, lambda m: m.get("job") == S and m.get("state") == "done" or m.get("state") == "cancelled")
w.join()
try: host.kill()
except Exception: pass
host.wait()
ok("M-1 host: a hand-off's watch relays only its own job, never another download's cancel or done (%s)" % [(m.get("job"), m.get("state")) for m in got],
   got and all(m.get("job") == S for m in got) and got[-1].get("state") == "done", got)
for f in (hp, PROG):
    if os.path.exists(f): os.remove(f)
# R7-3 / R7-2 (audit r7): the file of a running hand-off names its owner. A second HookNexa that starts beside it (under mono
# every copy runs by itself; on Windows only when the first can't be reached) leaves it alone; and when the owner is gone
# without a last word (killed here), the host tells the browser within seconds, not after hours.
STAMP2 = 1766300000006789
q = dict(size=32 * MB, seed=90, rate=48 * 1024); u, k = url("long.zip", **q)
d = fresh("owned"); settings(dir=d, lang="en"); forget_list()
hp = os.path.join(CFG, "handoff", "%d.json" % STAMP2)
if os.path.exists(hp): os.remove(hp)
first = subprocess.Popen(["mono", EXE, "--portable", "--background", "--dir", d, "--start", "file", "--stamp", str(STAMP2), u], env=app_env(HOME), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
host = subprocess.Popen(["mono", EXE, "chrome-extension://" + "ijcahpgjmjnpbfjbinekcabnedhoiegp" + "/"], env=app_env(HOME), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
host.stdin.write(frame({"watch": True, "since": STAMP2, "handoff": True, "own": True})); host.stdin.flush()
before = read_frames(host, lambda m: m.get("bytes", 0) > 0, limit=30)
crash = [os.path.join(tempfile.gettempdir(), n) for n in ("hooknexa-pdf-0a1b2c3d", "hooknexa-pdf-0a1b2c3e", "hooknexa-libreoffice")]   # audit r12 P-11
for x in crash: os.makedirs(x, exist_ok=True)
open(os.path.join(crash[0], "args.txt"), "w").write("x")
for x in (os.path.join(crash[0], "args.txt"), crash[0], crash[2]): os.utime(x, (time.time() - 90000,) * 2)
forget_list()   # the second copy finds no list: only its start-up sweep is looked at here
second = subprocess.Popen(["mono", EXE, "--portable", "--background"], env=app_env(HOME), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
during = read_frames(host, lambda m: m.get("state") in ("lost", "done", "error"), limit=8)
# audit r9 R9-1: a card that waits behind another download whose text doesn't change for long (paused, a question asked) says "queued" and
# never "lost" while the HookNexa that wrote it runs (the hand-off's, which leaves progress.json alone). The wait is 5 s here, not 90.
import re
owner1 = (re.search(r'"owner":"([^"]+)"', open(hp, encoding="utf-8").read()) or [None, ""])[1]; now = int(time.time() * 1000)
# audit r12 R12-2: a second page that asks 2 s after the first waits behind it: the first one's progress and its Cancel are not its own
n2 = int(time.time() * 1000)
json.dump({"job": n2 - 2000, "state": "downloading", "pct": 30, "owner": owner1}, open(PROG, "w"), separators=(",", ":"))
page2 = subprocess.Popen(["mono", EXE, "chrome-extension://" + "ijcahpgjmjnpbfjbinekcabnedhoiegp" + "/"], env=app_env(HOME), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
page2.stdin.write(frame({"watch": True, "since": n2})); page2.stdin.flush()
two = read_frames(page2, lambda m: True, limit=15)
json.dump({"job": n2 - 2000, "state": "cancelled", "act": "undo", "queued": 1, "owner": owner1}, open(PROG, "w"), separators=(",", ":"))
two += read_frames(page2, lambda m: m.get("state") == "cancelled", limit=2)
json.dump({"job": n2 + 20, "state": "downloading", "pct": 1, "owner": owner1}, open(PROG, "w"), separators=(",", ":"))
two += read_frames(page2, lambda m: m.get("job") == n2 + 20, limit=4); page2.kill(); page2.wait()
json.dump({"job": now - 60000, "state": "downloading", "pct": 20, "wait": "paused", "owner": owner1}, open(PROG, "w"), separators=(",", ":"))
wait = subprocess.Popen(["mono", EXE, "chrome-extension://" + "ijcahpgjmjnpbfjbinekcabnedhoiegp" + "/"], env=app_env(HOME, HOOKNEXA_HOST_WAIT="5000"), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
wait.stdin.write(frame({"watch": True, "since": now})); wait.stdin.flush()
queued = read_frames(wait, lambda m: m.get("state") == "lost", limit=14)
# audit r11 R11-1: then that older download is cancelled, under the number of when it was asked for: not this card's end, nor "lost" at
# once (it has waited longer than the 5 s already); the queue's word for it comes within the second
json.dump({"job": now - 60000, "state": "cancelled", "act": "undo", "queued": 1, "owner": owner1}, open(PROG, "w"), separators=(",", ":"))
ended = read_frames(wait, lambda m: m.get("state") != "sent", limit=2)
json.dump({"job": now + 300, "state": "sent", "pct": 0, "queued": 1, "owner": owner1}, open(PROG, "w"), separators=(",", ":"))
ended += read_frames(wait, lambda m: m.get("state") != "sent", limit=3)
running = first.poll() is None
second.kill(); second.wait()
first.send_signal(signal.SIGKILL); first.wait(); t0 = time.time()
after = read_frames(host, lambda m: m.get("state") in ("lost", "done", "error"), limit=30); told = time.time() - t0
gone = read_frames(wait, lambda m: m.get("state") == "lost", limit=20); wait.kill(); wait.wait(); os.remove(PROG)
ok("audit r9 R9-1: a card behind a paused download stays queued (%s), and is lost only when that HookNexa has gone (%s)" % ([(m.get("state"), m.get("queued")) for m in queued], [m.get("state") for m in gone]),
   owner1 and [(m.get("state"), m.get("queued")) for m in queued] == [("sent", 1)] and gone and gone[-1].get("state") == "lost" and not any("owner" in m for m in queued + gone), (queued, gone))
ok("audit r11 R11-1: the end of the download before it is not a waiting card's own, nor 'lost' (%s)" % [(m.get("state"), m.get("job")) for m in ended], [(m.get("state"), m.get("job")) for m in ended] == [("sent", now + 300)], ended)
ok("audit r12 R12-2: a page that asks 2 s after another one follows its own download only (%s)" % [(m.get("state"), m.get("job", 0) and m["job"] - n2) for m in two],
   [(m.get("state"), m.get("job", 0) and m["job"] - n2) for m in two] == [("sent", 0), ("downloading", 20)], two)
ok("audit r12 P-11: a start removes a day-old working folder with PDF paths; a new one and LibreOffice's settings stay", [os.path.isdir(x) for x in crash] == [False, True, True], crash)
for x in crash: shutil.rmtree(x, ignore_errors=True)
# audit r12 R12-1: whether a download's state holds a copy without a window open is written down for every state the source writes
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src", "HookNexa.cs"), encoding="utf-8-sig").read()
table = re.search(r"CardStates = new Dictionary<string, bool>\s*\{(.*?)\n    \};", src, re.S)
known = set(re.findall(r'\{ "(\w+)", (?:true|false) \}', table.group(1))) if table else set()
wrote = set(re.findall(r'\\"state\\":\\"(\w+)', src)) | {s for a in re.findall(r"\b(?:Progress|TellCard)\(([^;]*?)[,)]", src) for s in re.findall(r'"(\w+)"', a)}
ok("audit r12 R12-1: every state written for a page card is decided in CardStates (%d; missing: %s)" % (len(wrote), sorted(wrote - known) or "none"), len(wrote) >= 10 and not wrote - known, sorted(wrote - known))
host.kill(); host.wait()
ok("R7-3: a second HookNexa's start leaves a running hand-off alone (%d reports, all %s)" % (len(before + during), sorted({m.get("state") for m in before + during})),
   running and len(during) >= 2 and {m.get("state") for m in before + during} == {"downloading"} and not any("owner" in m for m in before + during + after), (before[-1:], during[-2:]))
ok("R7-2: the hand-off's HookNexa was killed: the browser is told 'lost' after %.1f s" % told, after and after[-1].get("state") == "lost" and told < 20, (after[-2:], host.left, host.returncode))
if os.path.exists(hp): os.remove(hp)
# S-1 (audit r3): a hand-off still waiting on a busy server (503) when HookNexa closes went back to the browser (the
# extension's watch ended with the port, so the browser resumed its own copy). On the next start it must not continue as a
# plain download (no name / type / first-bytes gate, no size check, a second copy): here the server then sends a program.
q = dict(size=MB, seed=87, busyfor=8, cd='attachment; filename="setup.exe"', magic="4d5a90000300000004000000"); u, k = url("dl", **q)
d = fresh("app3"); settings(dir=d, lang="en"); forget_list()
env = app_env(HOME); fj = os.path.join(CFG, "files.json")
p = subprocess.Popen(["mono", EXE, "--portable", "--background", "--dir", d, "--start", "file", "--name", "clip.mp4", u], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
t0 = time.time()
while time.time() - t0 < 30 and st(k)["requests"] < 2: time.sleep(0.2)
p.send_signal(signal.SIGKILL); p.wait()
asked = st(k)["requests"]
p = subprocess.Popen(["mono", EXE, "--portable", "--background"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try: p.wait(timeout=120); left = True   # a hidden copy leaves half a minute after nothing is left to do
except subprocess.TimeoutExpired: p.kill(); p.wait(); left = False
ok("audit r11 R11-2: a hidden HookNexa that finds nothing to do leaves by itself", left and p.returncode == 0, p.returncode)
lst = json.load(open(fj, encoding="utf-8")) if os.path.exists(fj) else []
ok("S-1: a hand-off unfinished when HookNexa closed is not continued as a plain download on the next start: nothing asked (%d -> %d requests), nothing saved or left behind"
   % (asked, st(k)["requests"]), asked >= 2 and st(k)["requests"] == asked and saved(d) == [] and leftovers(d) == []
   and [x.get("handoff") for x in lst] == [True], (saved(d), leftovers(d), lst))
# closed while downloading (killed), started again with no link: the download continues by itself
q = dict(size=8 * MB, seed=83, rate=256 * 1024); u, k = url("later.bin", **q)
d = fresh("app2"); settings(dir=d, lang="en")
forget_list()
env = app_env(HOME)
p = subprocess.Popen(["mono", EXE, "--portable", "--background", "--dir", d, "--start", "video", u], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
t0 = time.time()
while time.time() - t0 < 30 and st(k)["bytes"] < 2 * MB: time.sleep(0.2)
time.sleep(0.6)   # the state on disk is saved twice a second
p.send_signal(signal.SIGKILL); p.wait()
# What it promises: go on from the position it had saved, which is as old as the disk's last flush (audit r11: a slow disk, not HookNexa,
# broke a limit counted from the kill). So the position is read here, and the second start may fetch what is missing from it, and a
# quarter of a megabyte that connections cut at the end of a part had under way.
def position(d):
    """bytes missing after the saved position, as HookNexa looks for it: state.json, else a whole temporary copy, else .bak"""
    f = glob.glob(d + "/.hooknexa-temp/*/state.json*")
    for n in sorted(f, key=lambda n: (not n.endswith("state.json"), n.endswith(".bak"))):
        try: return sum(e - pos for _, e, pos in json.load(open(n, encoding="utf-8"))["parts"])
        except Exception: pass
time.sleep(0.5); missing = position(d); before = st(k)["bytes"]
p = subprocess.Popen(["mono", EXE, "--portable", "--background"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
t0 = time.time()
while time.time() - t0 < 60 and not saved(d): time.sleep(0.25)
time.sleep(0.5); p.kill(); p.wait(); fetched = st(k)["bytes"] - before
ok("app killed mid-download, opened again: the download continued by itself from its saved position (%.2f MB fetched, %.2f MB were missing), right file" % (fetched / MB, (missing or 0) / MB),
   len(saved(d)) == 1 and sha(saved(d)[0]) == expect(q) and missing and missing < q["size"] and missing <= fetched <= missing + MB // 4, (missing, before, fetched, saved(d)))

# r8-1: two copies at once (under mono every copy runs by itself; on Windows only when the first can't be reached). The second
# starts with a download of its own while the first has a plain file and a hand-off running: it touches neither, both lists stay
# in files.json, and when the first is killed the second takes its plain file over and finishes it from the saved position.
def entries(): 
    try: return {x["id"]: x for x in json.load(open(fj, encoding="utf-8"))}
    except Exception: return {}
STAMP3 = 1766300000007771
# 8 connections x 16 KB/s: over a minute, so it still runs when the second copy is up (at 11 seconds it had ended on a busy machine)
q1 = dict(size=8 * MB, seed=71, rate=16 * 1024); u1, k1 = url("first.bin", **q1)
q3 = dict(size=8 * MB, seed=73, rate=96 * 1024); u3, k3 = url("handed3.zip", **q3)
q2 = dict(size=40 * MB, seed=72, rate=24 * 1024); u2, k2 = url("second.bin", **q2)
d = fresh("two"); d2 = fresh("two-b"); settings(dir=d, lang="en"); forget_list()
hp = os.path.join(CFG, "handoff", "%d.json" % STAMP3)
if os.path.exists(hp): os.remove(hp)
first = subprocess.Popen(["mono", EXE, "--portable", "--background", "--dir", d, "--start", "video", u1], env=app_env(HOME), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
t0 = time.time()
while time.time() - t0 < 30 and st(k1)["bytes"] < 512 * 1024: time.sleep(0.1)
a0 = entries()
# the first copy's hand-off, as if it had come in there: an entry and pieces of its own (only one link fits on a command line)
owner = next(iter(a0.values()), {}).get("owner"); hid = "abcdef012345"
hdir = os.path.join(d, ".hooknexa-temp", hid); os.makedirs(hdir, exist_ok=True); open(os.path.join(hdir, "data.part"), "w").write("x" * 100)
lst = list(a0.values()); lst.append(dict(lst[0], id=hid, url=u3, handoff=True) if lst else {}); json.dump(lst, open(fj, "w", encoding="utf-8"))
second = subprocess.Popen(["mono", EXE, "--portable", "--background", "--dir", d2, "--start", "video", u2], env=app_env(HOME), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
t0 = time.time()
while time.time() - t0 < 30 and st(k2)["bytes"] < MB: time.sleep(0.1)
time.sleep(1)
both = entries(); asked = st(k1)["requests"]
own2 = {x.get("owner") for i, x in both.items() if x["url"] == u2}
ok("r8-1: a second copy leaves the first's file and hand-off alone, and files.json holds both copies' (%s)" % sorted((x["url"].split("/")[-1].split("?")[0], x.get("owner") == owner) for x in both.values()),
   owner and {x["url"] for x in both.values()} == {u1, u2, u3} and all((x.get("owner") == owner) == (x["url"] != u2) for x in both.values()) and own2 and None not in own2
   and st(k1)["bytes"] < q1["size"] and both[hid]["state"] == lst[-1]["state"] and os.path.exists(os.path.join(hdir, "data.part")) and first.poll() is None and st(k1)["max"] <= 8, (both, asked))
first.send_signal(signal.SIGKILL); first.wait(); t0 = time.time()
while time.time() - t0 < 300 and not any(sha(f) == expect(q1) for f in saved(d)): time.sleep(0.5)
after = entries()
ok("r8-1: once the first copy is gone the second takes its plain file over and finishes it (%.0f s; %d requests before), and the hand-off is returned, not continued" % (time.time() - t0, asked),
   [sha(f) for f in saved(d)] == [expect(q1)] and st(k1)["bytes"] < q1["size"] * 1.4 and st(k3)["requests"] == 0 and after.get(hid, {}).get("error") == "handoff" and not os.path.exists(hdir), (saved(d), after, st(k1)["bytes"]))
# audit r8 R8-4: the other order. A third copy, started last, adds a file of its own and is killed: the second, which started before it and
# still has its own file to do, takes that file over and finishes it
q4 = dict(size=4 * MB, seed=74, rate=48 * 1024); u4, k4 = url("later.bin", **q4); d4 = fresh("two-c")
third = subprocess.Popen(["mono", EXE, "--portable", "--background", "--dir", d4, "--start", "video", u4], env=app_env(HOME), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
t0 = time.time()
while time.time() - t0 < 60 and st(k4)["bytes"] < MB: time.sleep(0.1)
third.kill(); third.wait(); before4 = [x.get("owner") for x in entries().values() if x["url"] == u4]; t0 = time.time()
while time.time() - t0 < 90 and not any(sha(f) == expect(q4) for f in saved(d4)): time.sleep(0.5)
ok("audit r8 R8-4: copies that started first take over what a later one left when it was killed (%.0f s)" % (time.time() - t0),
   before4 and before4[0] not in (None, *own2) and [sha(f) for f in saved(d4)] == [expect(q4)], (before4, saved(d4), st(k4)))
second.kill(); second.wait()

print("ALL PASSED" if not fails else "%d FAILED" % fails)
os._exit(1 if fails else 0)
