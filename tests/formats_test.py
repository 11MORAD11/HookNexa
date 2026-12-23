# Which streams HookNexa's settings pick, checked offline with yt-dlp on a YouTube-like list of formats
# (4K VP9/AV1, 1080p H.264/VP9/AV1, original + dubbed sound). Run: python3 tests/formats_test.py
import json, os, re, subprocess, sys, tempfile
SRC = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src", "HookNexa.cs"), encoding="utf-8-sig").read()
F = []
# YouTube also gives every stream its own "quality" rank (hd720, hd1080, hd2160...: higher picture, higher rank; AUDIO_QUALITY_LOW < MEDIUM).
Q = {144: 1, 720: 7, 1080: 8, 2160: 10}
def v(fid, h, vc, ext, tbr): F.append(dict(quality=Q[h], format_id=fid, url="https://example.invalid/" + fid, ext=ext, vcodec=vc, acodec="none", height=h, width=h * 16 // 9, tbr=tbr, fps=30, protocol="https"))
def a(fid, ac, ext, tbr, lang, pref, quality=3): F.append(dict(quality=quality, format_id=fid, url="https://example.invalid/" + fid, ext=ext, vcodec="none", acodec=ac, tbr=tbr, abr=tbr, language=lang, language_preference=pref, protocol="https"))
v("401", 2160, "av01.0.12M.08", "mp4", 12000); v("313", 2160, "vp09.00.51.08", "webm", 14000)
v("399", 1080, "av01.0.08M.08", "mp4", 2000); v("248", 1080, "vp09.00.40.08", "webm", 2500); v("137", 1080, "avc1.640028", "mp4", 4500)
v("136", 720, "avc1.4d401f", "mp4", 2500); v("398", 720, "av01.0.05M.08", "mp4", 1100)
a("251", "opus", "webm", 140, "en", 10); a("140", "mp4a.40.2", "m4a", 128, "en", 10)
a("139", "mp4a.40.5", "m4a", 48, "en", 10, 2)
a("251-ar", "opus", "webm", 160, "ar", -1); a("140-ar", "mp4a.40.2", "m4a", 140, "ar", -1)
info = os.path.join(tempfile.gettempdir(), "hooknexa-formats.info.json")
json.dump(dict(id="fake", title="fake", extractor="generic", extractor_key="Generic", webpage_url="https://example.invalid/w", formats=F), open(info, "w"))

def pick(fmt, sort=None):
    cmd = ["yt-dlp", "-q", "--no-warnings", "--load-info-json", info, "-f", fmt, "--simulate", "--print", "format_id"]
    if sort: cmd += ["-S", sort]
    return subprocess.run(cmd, capture_output=True, text=True).stdout.strip()

# The height the user chose comes before the site's own rank: with "quality" first, YouTube's hd2160 won over "1080p".
MP4 = "lang,res,quality,fps,vcodec:h264,acodec:aac"
fails = 0
def ok(name, cond):
    global fails
    print(("PASS " if cond else "FAIL ") + name); fails += not cond
ok("HookNexa.cs still builds this MP4 sort", '"lang", fixedRes ? "res:" + h : "res", "quality", "fps", "vcodec:h264", "acodec:aac"' in SRC)
ok("MP4 best: top resolution (4K), the more compatible VP9 over AV1, original-language AAC", pick("bv*+ba/b", MP4) == "313+140")
ok("MP4 1080p: H.264 + AAC", pick("bv*+ba/b", MP4.replace("res,", "res:1080,")) == "137+140")
ok("MP4 720p: H.264 + AAC", pick("bv*+ba/b", MP4.replace("res,", "res:720,")) == "136+140")
ok("MKV best: newest codecs at top resolution", pick("bv*+ba/b") == "401+251")
ok("MKV 1080p and 720p: never above the chosen height", pick("bv*+ba/b", "res:1080").split("+")[0] in ("399", "248", "137") and pick("bv*+ba/b", "res:720").split("+")[0] in ("136", "398"))
ok("the site's rank still counts at one height: normal AAC, not the low-quality one", pick("ba/b", MP4) == "140")
ok("no sound at 1080p: picture-only H.264 1080p", pick("bv/bv*", MP4.replace("res,", "res:1080,")) == "137")
ok("no sound: picture-only stream", pick("bv/bv*", MP4) == "313")
ok("audio: original language, never the dub", pick("ba/b") == "251")
ok("HookNexa.cs still builds this audio sort", '"-S", "lang,quality,acodec:aac"' in SRC)
ok("audio, Original / M4A / AAC: the site's own normal AAC in the original language (plays everywhere, not converted)", pick("ba/b", "lang,quality,acodec:aac") == "140")
print("ALL PASSED" if not fails else "%d FAILED" % fails)
sys.exit(1 if fails else 0)
