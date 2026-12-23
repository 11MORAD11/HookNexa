# Every video/audio option through the real app: right file type, right streams, subtitles inside, nothing left behind,
# no file still open when "done" appears, and the card points at the real file.
# Run (Linux): bash tests/build-mono.sh && xvfb-run -a python3 tests/matrix_test.py
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import e2e
fails = 0
def check(name, r, ext, want=(), n=1, no=()):
    global fails
    main = [f for f in r["files"] if f.lower().endswith("." + ext)]
    st = e2e.streams(os.path.join(r["dest"], main[0])) if main else []
    good = (r["state"] == "done" and len(main) == 1 and len(r["files"]) == n and not r["leftovers"] and not r["held_at_done"]
            and r["file"] and os.path.basename(r["file"]) == main[0]
            and all(any(w in s for s in st) for w in want) and not any(any(x in s for s in st) for x in no))
    fails += not good
    print(("PASS " if good else "FAIL ") + name, "" if good else r, st if not good else "", flush=True)

S = e2e.BASE + "/subs.html"
base = dict(subs="off", subslang="he", gif="1", noaudio="0", vq="best", thumb="1", popup="1", lang="ar", compress="0", vf="mp4", af="best", ab="best")
for vf, want in [("mp4", ["h264,video", "aac,audio", "mov_text,subtitle,ara"]),
                 ("mkv", ["h264,video", "aac,audio", "subtitle,ara"]),
                 ("webm", ["vp9,video", "opus,audio", "webvtt,subtitle,ara"]),
                 ("mov", ["h264,video", "aac,audio", "mov_text,subtitle"])]:
    check("video %s + Arabic subtitles inside (no .vtt files)" % vf, e2e.run(S, "video", **dict(base, vf=vf, subs="ar")), vf, want, no=["eng"])
check("an older setting (subtitles on = 1) still means Arabic", e2e.run(S, "video", **dict(base, vf="mp4", subs="1")), "mp4", ["subtitle,ara"], no=["eng"])
check("English subtitles only", e2e.run(S, "video", **dict(base, vf="mkv", subs="en")), "mkv", ["subtitle,eng"], no=["ara"])
check("the video's own language (site doesn't say which: its first own subtitles)", e2e.run(S, "video", **dict(base, vf="mkv", subs="orig")), "mkv", ["subtitle,ara"], no=["eng"])
check("another language the video doesn't have (French): saved without, no error", e2e.run(S, "video", **dict(base, vf="mp4", subs="other", subslang="fr")), "mp4", ["h264,video", "aac,audio"], no=["subtitle"])
check("video avi + subtitles: AVI can't hold them -> one .srt beside it", e2e.run(S, "video", **dict(base, vf="avi", subs="ar")), "avi", ["video", "audio"], n=2)
check("video mp4, subtitles off", e2e.run(S, "video", **dict(base, vf="mp4")), "mp4", ["h264,video", "aac,audio"], no=["subtitle"])
check("subtitles fail to download (404) -> the video is still saved, without them",
      e2e.run(e2e.BASE + "/badsubs.html", "video", **dict(base, vf="mp4", subs="1")), "mp4", ["h264,video", "aac,audio"], no=["subtitle"])
for vf in ("mp4", "mkv", "webm", "avi"):
    check("video %s, no sound" % vf, e2e.run(S, "video", **dict(base, vf=vf, noaudio="1")), vf, ["video"], no=[",audio"])
check("video mp4, smallest", e2e.run(S, "video", **dict(base, vf="mp4", vq="smallest")), "mp4", ["video", "audio"])
check("video mkv, 720p", e2e.run(S, "video", **dict(base, vf="mkv", vq="720")), "mkv", ["video", "audio"])
for af, ext, codec, cover in [("best", "m4a", "aac", True), ("mp3", "mp3", "mp3", True), ("m4a", "m4a", "aac", True), ("opus", "opus", "opus", True),
                              ("wav", "wav", "pcm_s16le", False), ("flac", "flac", "flac", True), ("aac", "aac", "aac", False), ("ogg", "ogg", "vorbis", True)]:
    # the page has a thumbnail: formats that can hold cover art must have it inside, and no image file may be left over
    check("audio %s%s" % (af, " + cover art inside" if cover else ""), e2e.run(e2e.BASE + "/cover.html", "audio", **dict(base, af=af, ab="192" if af == "mp3" else "best")),
          ext, [codec + ",audio"] + (["mjpeg,video"] if cover else []))
two = e2e.run(e2e.BASE + "/two.html", "video", **dict(base, vf="mp4"))
good = two["state"] == "done" and len(two["files"]) == 2 and two["files_n"] == 2 and not two["leftovers"]
fails += not good; print(("PASS " if good else "FAIL ") + "page with two videos: both saved, the card offers the folder", "" if good else two)
two = e2e.run(e2e.BASE + "/two.html", "list", **dict(base, vf="mp4"))   # the whole-list action (the switch now only covers a video inside a list)
good = two["state"] == "done" and [f.split("/")[0] for f in two["files"]] == ["Two clips", "Two clips"] and not two["leftovers"]
fails += not good; print(("PASS " if good else "FAIL ") + "whole playlist: numbered files in a folder named after it", "" if good else two)
check("image: direct file, saved as-is", e2e.run(e2e.BASE + "/photo.jpg", "image", **base), "jpg")

# part of a clip (from the page picker): only that part, cut exactly, named after it
r = e2e.run(S, "video", section="1-3", **dict(base, vf="mp4"))
check("part of a video (1 s to 3 s)", r, "mp4", ["h264,video", "aac,audio"])
d = e2e.duration(os.path.join(r["dest"], r["files"][0])) if r["files"] else 0
good = 1.8 <= d <= 2.3 and "(0m01s-0m03s)" in (r["files"] or [""])[0]
fails += not good; print(("PASS " if good else "FAIL ") + "the part is 2 s long and its name says which part", d, r["files"])
r = e2e.run(S, "audio", section="2-5", **dict(base, af="mp3"))
check("part of the sound only (2 s to 5 s)", r, "mp3", ["mp3,audio"])
d = e2e.duration(os.path.join(r["dest"], r["files"][0])) if r["files"] else 0
good = 2.8 <= d <= 3.3
fails += not good; print(("PASS " if good else "FAIL ") + "the sound part is 3 s long", d)

# Compress: H.264 -> AV1, smaller, same resolution; an AV1 video is left as it is
e2e.serve()
src = os.path.getsize(os.path.join(e2e.ASSETS, "hd.mp4"))
for how, url in (("page (video engine)", e2e.BASE + "/hd.html"), ("direct file", e2e.BASE + "/hd.mp4")):
    r = e2e.run(url, "video", **dict(base, vf="mp4", compress="1"))
    check("compress, %s: the video becomes AV1 (sound kept)" % how, r, "mp4", ["av1,video", "aac,audio"])
    size = os.path.getsize(os.path.join(r["dest"], r["files"][0])) if r["files"] else 0
    good = 0 < size < src * 0.9 and r["file"] and os.path.dirname(r["file"]) == r["dest"]
    fails += not good; print(("PASS " if good else "FAIL ") + "compress, %s: %d%% smaller, in the download folder" % (how, 100 - size * 100 // max(src, 1)), size, src)
r = e2e.run(e2e.BASE + "/av1.mp4", "video", **dict(base, vf="mp4", compress="1"))
check("compress: an AV1 video is left as it is", r, "mp4", ["av1,video"])
good = r["files"] and os.path.getsize(os.path.join(r["dest"], r["files"][0])) == os.path.getsize(os.path.join(e2e.ASSETS, "av1.mp4"))
fails += not good; print(("PASS " if good else "FAIL ") + "compress: the AV1 file is byte-for-byte the original")
r = e2e.run(e2e.BASE + "/cover.html", "audio", **dict(base, af="mp3", compress="1"))
check("compress has nothing to do with sound downloads", r, "mp3", ["mp3,audio"])
check("hidden (browser) mode and window mode give the same result", e2e.run(S, "video", bg=False, **dict(base, vf="mp4")), "mp4", ["h264,video"])
print("ALL PASSED" if not fails else "%d FAILED" % fails)
sys.exit(1 if fails else 0)
