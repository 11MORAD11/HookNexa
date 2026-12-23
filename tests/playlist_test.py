# A whole playlist through the real app and the real yt-dlp: a local RSS feed of three clips (one of them missing, 404)
# is a list for yt-dlp's generic extractor. Checks that the saved items land in the list's folder, that a list with one
# failed item ends "done" (an honest summary, not an error), that starting it again downloads nothing, and that the
# "make videos smaller" setting does not lose the list's files.
# Run (Linux): bash tests/build-mono.sh && xvfb-run -a python3 tests/playlist_test.py
import os, sys, subprocess, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import e2e

fails = 0
def ok(name, cond, extra=""):
    global fails
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "   " + str(extra)), flush=True); fails += not cond

e2e.serve()
for n in ("p1", "p3"):
    clip = os.path.join(e2e.ASSETS, n + ".mp4")
    if not os.path.exists(clip):
        subprocess.run([e2e.FFMPEG, "-loglevel", "error", "-y", "-f", "lavfi", "-i", "testsrc=size=160x120:rate=10", "-t", "1",
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", clip], check=True)
items = [("First", "p1.mp4", "g1"), ("Second", "gone.mp4", "g2"), ("Third", "p3.mp4", "g3")]
open(os.path.join(e2e.ASSETS, "list.xml"), "w", encoding="utf-8").write(
    '<?xml version="1.0"?><rss version="2.0"><channel><title>Test list</title><link>%s/</link>' % e2e.BASE
    + "".join('<item><title>%s</title><link>%s/%s</link><guid>%s</guid><enclosure url="%s/%s" type="video/mp4"/></item>'
              % (t, e2e.BASE, f, g, e2e.BASE, f) for t, f, g in items) + "</channel></rss>")
open(os.path.join(e2e.ASSETS, "good.xml"), "w", encoding="utf-8").write(   # the same list without the missing item
    open(os.path.join(e2e.ASSETS, "list.xml"), encoding="utf-8").read().replace("gone.mp4", "p3.mp4").replace("Second", "Third"))
URL = e2e.BASE + "/list.xml"
base = dict(subs="off", gif="1", noaudio="0", vq="best", thumb="0", popup="1", lang="en", compress="0", vf="mp4", af="best", ab="best")
want = ["Test list/001 - First.mp4", "Test list/003 - Third.mp4"]
dest = os.path.join(e2e.tempfile.gettempdir(), "hooknexa-test-list")
log = os.path.join(e2e.CFG, "hooknexa.log")

def logsize():
    try: return os.path.getsize(log)
    except OSError: return 0

def since(pos):
    try:
        with open(log, "rb") as f: f.seek(pos); return f.read().decode("utf-8", "replace")
    except OSError: return ""

# 1) a list with one missing item: the two others are saved, numbered, in the list's folder; the run ends "done"
r = e2e.run(URL, "list", dest=dest, **base)
ok("list: 2 of 3 saved in the list's folder, ends done (not an error)", r["state"] == "done" and r["files"] == want and not r["leftovers"], r)
first_mtimes = {f: os.path.getmtime(os.path.join(dest, f)) for f in r["files"]}

# 2) the same list again, files still there: nothing downloaded again, and still "done"
pos = logsize()
r2 = e2e.run(URL, "list", dest=dest, fresh=False, **base)
ok("the same list again: nothing downloaded again, ends done", r2["state"] == "done" and r2["files"] == want
   and all(os.path.getmtime(os.path.join(dest, f)) == first_mtimes[f] for f in want), r2)
ok("the same list again: the summary says 2 already there, 1 failed (not 'failed' for the items on disk)",
   "2 already there, 1 failed" in since(pos), since(pos)[-800:])

# 3) with "make videos smaller" on: the list's files must reach the download folder (they are finished in the job folder,
#    which is deleted at the end) - a list where every item comes down, and one with a failed item
r3 = e2e.run(e2e.BASE + "/good.xml", "list", dest=dest + "-c", **dict(base, compress="1"))
ok("list + compress, every item saved: the files reach the download folder", r3["state"] == "done" and len(r3["files"]) == 3
   and all(f.startswith("Test list/") for f in r3["files"]) and not r3["leftovers"], r3)
r4 = e2e.run(URL, "list", dest=dest + "-c", **dict(base, compress="1"))
ok("list + compress, one item failed: the saved files reach the download folder", r4["state"] == "done" and r4["files"] == want and not r4["leftovers"], r4)

print("ALL PASS" if fails == 0 else "%d FAILED" % fails)
sys.exit(1 if fails else 0)
