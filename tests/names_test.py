# One name per action, everywhere (app, extension, docs). Each action has one English and one Arabic name; the
# other spellings that were in use are listed here and must not come back.
# Run: python3 tests/names_test.py
import os, re, sys, glob
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
FILES = [os.path.join(ROOT, p) for p in ["src/HookNexa.cs", "README.md", "README.ar.md", "CHANGELOG.md", "CONTRIBUTING.md", "SECURITY.md",
         "docs/PRIVACY.md", "docs/STORE.md"]] + glob.glob(os.path.join(ROOT, "extension", "*.js")) + glob.glob(os.path.join(ROOT, "extension", "*.html"))
# action: (the name, [old names that must not be used for it])
GLOSSARY = {
    "audio only":      ("Audio only / الصوت فقط", [r"Sound only", r"(?<!ال)صوت فقط"]),
    "open the file":   ("Open file / فتح الملف", [r'T\("فتح", "Open"\)']),
    "report":          ("Report a problem / بلّغ عن مشكلة", [r"Report this\b", r"Report a bug", r"بلّغ عن المشكلة", r"بلّغ عن خطأ"]),
    "idea":            ("Suggest an idea / اقترح فكرة", [r'"Idea"', r"\*\*Idea\*\*", r'Loc\.T\("فكرة"', r"\*\*فكرة\*\*"]),
    "updates":         ("Check for updates / التحقق من التحديثات", [r"Update engine"]),
    # buttons and menu items name an action with a verbal noun (مصدر), like the app's own buttons (حذف، إلغاء، فتح الملف):
    # a label says what happens, sentences in messages may still address the user
    "open the app":    ("Open HookNexa / فتح HookNexa", [r'T\("افتح HookNexa"', r'Loc\.T\("افتح HookNexa"']),
    "download (button)": ("Download / تنزيل", [r'dl: "نزّل"', r'T\("نزّل", "Download"\)']),
    "make the GIF":    ("Make the GIF / صنع GIF", [r'"اصنع GIF"']),
    "audio":           ("Audio / صوت", [r'"Sound"', r"image or sound", r"video or sound", r"Video or sound"]),
}
fails = 0
for action, (name, old) in GLOSSARY.items():
    hits = []
    for f in FILES:
        text = open(f, encoding="utf-8-sig").read()
        for rx in old:
            for m in re.finditer(rx, text):
                hits.append("%s:%d %s" % (os.path.relpath(f, ROOT), text.count("\n", 0, m.start()) + 1, m.group(0)))
    ok = not hits
    print(("PASS " if ok else "FAIL ") + "%s is called '%s' everywhere" % (action, name) + ("" if ok else "\n   " + "\n   ".join(hits)))
    fails += not ok
# Facts that changed: the old wording must not come back where users read it (the CHANGELOG may tell the history).
READ = [os.path.join(ROOT, p) for p in ["README.md", "README.ar.md", "CONTRIBUTING.md"]] + glob.glob(os.path.join(ROOT, "docs", "*.md")) \
       + glob.glob(os.path.join(ROOT, "extension", "*.js")) + glob.glob(os.path.join(ROOT, "extension", "*.html")) + [os.path.join(ROOT, "extension", "manifest.json")]
STALE = {
    "the download folder is the Downloads folder itself": [r"Downloads\\HookNexa"],
    "one tashkeel rule (shadda on «تمّ», no case endings) and one form per state («تمّ الإلغاء.», «تمّ التنزيل.»), labels quoted as on the button («تحقّق من التحديثات»)":
        [r'Loc\.T\("تم[ :]', r'Loc\.T\("تمت ', r"كلُّ", r"عدُّ", r"كلِّها", r"أيٌّ", r"الإضافةُ", r"متصفحَك", r"محرّكَ", r"مرمِّزُ", r"محدَّث",
         r'"أُلغي\.', r"«التحقق من التحديثات»", r"Done! Saved successfully", r"تمّ التنزيل بنجاح",
         r'Loc\.T\("ضغط", "Press"\)', r'Loc\.T\("تمّ! ", "Done! "\)', r"اكتملت القائمة", r"توقّف تنزيل القائمة", r'"Ready\. Choose Video or Audio\."', r'"نزّل ما تراه\."', r'"Download what you see\."', r'Text = "HookNexa Setup"'],
    "one voice in the app (no «we»: «وُفّر», «جارٍ…», «لم يُعثر») and one word for audio (\"audio\", except the \"No sound\" switch)":
        [r"وفّرنا", r"«?نجمع ", r"لم نعثر", r"نحدّث", r"نحاول", r"Trying again by itself", r'Loc\.T\("[^"]*", "(?![^"]*[Nn]o sound)[^"]*\bsound\b[^"]*"\)'],
    "messages quote buttons as they read and use «انقر»/\"Click\" for things on screen («اضغط» only for keys), one name for the save folder («مجلد الحفظ»)":
        [r'اضغط «(?!Enter)', r"Press '", r"press '", r"Press Details", r"press Resume", r"مجلد التنزيل", r"Saved as it is", r"is saved as it is", r"The menu wasn't",
         r"Your browser \(HookNexa", r" - you'll get a note", r'Loc\.T\(" ث"', r'Loc\.T\(" د"'],
    "no raw system error text reaches the interface (Util.Human; the .NET text goes to the log)":
        [r"return e\.Message;", r"why = e\.Message", r'"LibreOffice: " \+ e\.Message', r"Bidi\.Auto\(e\.Message\)"],
    "app: action buttons and menus say what they do with a verbal noun (Download video / تنزيل الفيديو, تحويل, تصغير الحجم, تنزيل الرابط المنسوخ)":
        [r'Loc\.T\("حوّل", "Convert"\)', r'Loc\.T\("صغّر الحجم"', r'Loc\.T\("نزّل الرابط المنسوخ"', r'videoBtn\.SetText\(Loc\.T\("فيديو", "Video"\)',
         r'audioBtn\.SetText\(Loc\.T\("صوت", "Audio"\)', r"HookNexa - download copied link here", r"HookNexa - تنزيل", r'"Microsoft Office: Windows only"', r"the most efficient kind", r"AV1 الموفّرة", r"are not licensed - a modified", r"Remove the browser extension too if you added it\.", r"Whole playlist from a video link in it", r"قائمة التشغيل كلها من رابط فيديو فيها"],
    "«قائمة» alone means a playlist only as «قائمة التشغيل»; File Explorer's menu is «مستكشف الملفات»": [r"قائمة الملفات", r"القائمة كاملة"],
    "browser downloads go to HookNexa from install (one click turns it off)": [r"off unless you turn it on", r"off until you turn it on", r"معطّلة حتى تفعّلها",
        r"`downloads` \(optional\)", r"(?<!Send )Browser downloads to HookNexa", r"(?<!تحويل )تنزيلات المتصفح إلى HookNexa", r'"optional_permissions"'],
}
# The engines never update themselves (pinned in the source, checked at every start); also in SECURITY.md and the CHANGELOG,
# which describe what this version does.
STALE["engines: pinned versions only, never updated by themselves, fetched from GitHub only (no Codeberg, no gyan.dev)"] = [
    r"updates? itself", r"updates themselves", r"(?<!never )update themselves", r"nightly", r"once a week", r"every two weeks", r"Codeberg", r"codeberg\.org",
    r"gyan\.dev", r"checksum its (own )?project publishes", r"HookNexa updates (it|its engine|yt-dlp)", r"يحدّثه HookNexa", r"ببصمتها التي ينشرها مشروعها",
    r"حدّث HookNexa محرّكه", r"updates its download engine by itself"]
ENGINE_DOCS = [os.path.join(ROOT, "SECURITY.md"), os.path.join(ROOT, "CHANGELOG.md")]
# Privacy and security facts (audit r3 P-1): no site's cookies go at first; the cookie file is in HookNexa's private folder
# with a random name; the browser's copy goes only after the whole file is saved; the clipboard follows a Settings switch;
# only "Run as administrator" is refused; native messaging covers Firefox too. Also in SECURITY.md.
STALE["privacy: cookies never at first, private folder, whole file before the browser's copy goes, clipboard switch, elevation, every browser's native messaging"] = [
    r"carry them from the start", r"تحملها من البداية", r"first bytes", r"أولى بايتات", r"Windows temp folder", r"fixed names", r"Chrome native messaging",
    r"When you switch to the (HookNexa )?window, (it|HookNexa) (reads|looks)", r"حين تنتقل إلى النافذة ينظر", r"does not run as administrator",
    r"It doesn't run as administrator", r"ولا يعمل بصلاحيات المسؤول"]
PRIVACY_DOCS = [os.path.join(ROOT, "SECURITY.md")]
# gallery-dl's Windows program brings its own runtime since 1.32: nothing asks for a Microsoft component or an administrator any more
STALE["engines: no Microsoft component is installed (gallery-dl carries its runtime)"] = [r"Visual C\+\+", r"Microsoft component", r"مكوّن من Microsoft"]
STALE["a browser tab is «التبويب» everywhere, never «اللسان»"] = [r"اللسان", r"لسان المتصفح"]
for fact, old in STALE.items():
    hits = []
    app = [os.path.join(ROOT, "src", "HookNexa.cs")]
    for f in (app if fact.startswith(("messages quote", "no raw", "app:")) else READ + (app if "«" in fact else []) + (ENGINE_DOCS if fact.startswith("engines:") else [])
              + (PRIVACY_DOCS if fact.startswith("privacy:") else [])):   # the app's own texts too
        text = open(f, encoding="utf-8-sig").read()
        for rx in old:
            for m in re.finditer(rx, text):
                hits.append("%s:%d %s" % (os.path.relpath(f, ROOT), text.count("\n", 0, m.start()) + 1, m.group(0)))
    ok = not hits
    print(("PASS " if ok else "FAIL ") + "no old wording: %s" % fact + ("" if ok else "\n   " + "\n   ".join(hits)))
    fails += not ok
# [tray] The docs name the settings and the tray menu as the app does: each label is a real Loc.T("ar", "en") pair in the app,
# appears in the docs that describe it (English in the English docs, Arabic in the Arabic ones), and the old names are gone.
SRC = open(os.path.join(ROOT, "src", "HookNexa.cs"), encoding="utf-8-sig").read()
DOC = lambda p: open(os.path.join(ROOT, p), encoding="utf-8-sig").read()
LABELS = [   # (English, Arabic, docs that must name it)
    ("Smaller files: AV1 (newer devices)", "ملفات أصغر بصيغة AV1، للأجهزة الحديثة", ["docs/FEATURES"]),
    ("No sound", "بلا صوت", ["docs/FEATURES"]),
    ("Stay in the system tray", "يبقى في علبة النظام عند الإغلاق", ["docs/FEATURES"]),
    ("Start with Windows", "يبدأ مع Windows", ["docs/FEATURES"]),
    ("Keep working when closed", "يعمل في الخلفية عند الإغلاق", ["docs/FEATURES"]),
    ("Exit", "خروج", ["docs/FEATURES"]),
    ("Best quality", "أفضل جودة", ["README", "docs/FEATURES"]),
    ("Open HookNexa", "فتح HookNexa", ["docs/FEATURES"]),
    ("Download the copied link", "تنزيل الرابط المنسوخ", ["docs/FEATURES"]),
    ("Pause all", "إيقاف الكل مؤقتًا", ["docs/FEATURES"]),
    ("Resume all", "استئناف الكل", ["docs/FEATURES"]),
    ("Open the download folder", "فتح مجلد الحفظ", ["docs/FEATURES"]),
]
bad = []
for en, ar, docs in LABELS:
    if 'Loc.T("%s", "%s")' % (ar, en) not in SRC: bad.append("app has no Loc.T pair for '%s'" % en)
    for d in docs:
        if not re.search(r"\*\*%s:?\*\*" % re.escape(en), DOC(d + ".md")): bad.append("%s.md does not name **%s**" % (d, en))
        if ("**%s**" % ar) not in DOC(d + ".ar.md") and ("«%s»" % ar) not in DOC(d + ".ar.md"): bad.append("%s.ar.md does not name «%s»" % (d, ar))
# (CHANGELOG and the manual tests too: one term for the tray, the switch names as the app has them)
for old in [r"Smaller file: AV1", r"أصغر حجمًا بصيغة AV1", r"notification area", r"منطقة الإشعارات", r"Keeps working when closed", r"\"HookNexa\.exe\" --tray"]:
    for d in ["README.md", "README.ar.md", "docs/FEATURES.md", "docs/FEATURES.ar.md", "docs/PRIVACY.md", "CHANGELOG.md", "docs/TESTING.md"]:
        if re.search(old, DOC(d)): bad.append("%s still says '%s'" % (d, old))
ok = not bad
print(("PASS " if ok else "FAIL ") + "the docs name the AV1, tray and startup settings and the tray menu as the app does (%d labels)" % len(LABELS) + ("" if ok else "\n   " + "\n   ".join(bad)))
fails += not ok
# The quality the docs promise is the one a new user gets: MainForm.DefaultVq. A doc that names a default names that one, and
# "best quality" is only ever a choice, never the default or what HookNexa saves (the docs said so long after the default was
# 1080p). The store's short description is the extension's own, within the stores' 132 characters. (extension/background.js
# is not read here: its comments are not user text.)
import json
vq = re.search(r'const string DefaultVq = "([^"]+)"', SRC).group(1)
BEST = [r"(?:at|in|with) (?:the )?(?:best|highest|top) (?:available |possible )?quality", r"(?:best|highest|top) quality,? (?:by default|up to)", r"video at the best",
        r"best\*\* quality by default", r"(?:ب|في )(?:أعلى|أفضل) جودة", r"(?:أعلى|أفضل) جودة»?(?:\*\*)? (?:افتراضي|تلقائي)", r"original full-size file", r"بملفها الأصلي"]
OLD = ["HookNexa saves it at the best quality.", "Best quality by default.", "a video at the best quality, a post", "best quality up to 4K, or a fixed height", "A picture is saved as the original full-size file",
       "فيحفظه HookNexa بأعلى جودة.", "ونزّله بأفضل جودة عبر HookNexa.", "أفضل جودة افتراضيًا، مع اختيار الصيغة"]   # what the docs once said: each must be caught
QDOCS = {"README.md": "en", "docs/FEATURES.md": "en", "docs/STORE.md": "both", "CHANGELOG.md": "en", "README.ar.md": "ar", "docs/FEATURES.ar.md": "ar", "AGENTS.md": "en"}
said = lambda t: [m.group(0) for rx in BEST for m in re.finditer(rx, t, re.I)]
ext_desc = {l: json.loads(DOC("extension/_locales/%s/messages.json" % l))["extDescription"]["message"] for l in ("en", "ar")}
bad = ["the guard misses: " + o for o in OLD if not said(o)]
if not vq.isdigit(): bad.append("DefaultVq is '%s': reword the docs and this check" % vq)
for f, lang in QDOCS.items():
    t = re.sub(r"\s+", " ", DOC(f))
    bad += ["%s: '%s'" % (f, h) for h in said(t)]
    for l, rx, want in [("en", r"(\w+) by default", vq + "p by default"), ("ar", r"(\w+) افتراضي", vq + "p افتراضي")]:
        if lang not in (l, "both"): continue
        if want not in t: bad.append("%s doesn't say '%s'" % (f, want))
        bad += ["%s says '%s', the app's default is %sp" % (f, m.group(0), vq) for m in re.finditer(rx, t) if re.fullmatch(r"\d{3,4}p|4K", m.group(1)) and m.group(1) != vq + "p"]
for l, d in ext_desc.items():
    bad += ["the extension's description (%s): '%s'" % (l, h) for h in said(d)]
    if d not in DOC("docs/STORE.md"): bad.append("docs/STORE.md's short description (%s) isn't the extension's own" % l)
    if len(d) > 132: bad.append("the extension's description (%s) is over 132 characters" % l)
ok = not bad
print(("PASS " if ok else "FAIL ") + "the docs promise the quality the app starts with (DefaultVq, %sp), best quality only as a choice" % vq + ("" if ok else "\n   " + "\n   ".join(bad)))
fails += not ok
# [tray] One rights line and one channel: the exe's copyright (Program.Rights) names the holder as README, README.ar and
# AGENTS do, and the release title takes its label from Program.Channel (release.yml reads it; no second copy there).
rights = re.search(r'const string Rights = "([^"]+)"', SRC).group(1)
holder = rights.split(".")[0]   # "© 2026 Morad"
rel = open(os.path.join(ROOT, ".github", "workflows", "release.yml"), encoding="utf-8").read()
bad = [p for p in ["README.md", "README.ar.md", "AGENTS.md"] if holder not in DOC(p)]
if "GNU General Public License v3.0 or later" not in rights: bad.append("Program.Rights lacks the licence")
if not re.search(r'const string Channel = "[A-Za-z]*";', SRC): bad.append("Program.Channel must be letters only, or empty (the pattern release.yml reads)")
if "const string Channel" not in SRC or "TITLE_LABEL: ${{ needs.build.outputs.channel }}" not in rel or re.search(r"TITLE_LABEL:\s*Beta", rel): bad.append("release.yml must take TITLE_LABEL from Program.Channel")
ok = not bad
print(("PASS " if ok else "FAIL ") + "one rights line (the exe and the docs) and one channel (the exe and the release title)" + ("" if ok else "\n   " + "\n   ".join(bad)))
fails += not ok
# O-3 (owner's rule): in the code the holder's bare name appears only in the rights line itself ("© 2026 <name>"); the
# header's other mentions and the uninstall Publisher use the handle. The name is read from Program.Rights, never written here.
name = holder.split(" ", 2)[2] if holder.count(" ") >= 2 else holder
bad = ["src/HookNexa.cs:%d" % (i + 1) for i, l in enumerate(SRC.splitlines()) if name in l and holder not in l]
ok = not bad and len(name) > 1
print(("PASS " if ok else "FAIL ") + "the holder's bare name in the code only inside the rights line (O-3)" + ("" if ok else "\n   " + "\n   ".join(bad)))
fails += not ok
# The owner's name appears in the docs only in that rights line; anywhere else the docs use the handle 11MORAD11.
owner = holder.split(" ", 2)[-1]   # the name after "© <year> "
bad = []
for f in sorted(set(["README.md", "README.ar.md", "CONTRIBUTING.md", "TRADEMARKS.md", "SECURITY.md", "CODE_OF_CONDUCT.md", "CHANGELOG.md"]
                    + [os.path.relpath(p, ROOT) for p in glob.glob(os.path.join(ROOT, "docs", "**", "*.md"), recursive=True)])):
    for m in re.finditer(r"\b%s\b" % re.escape(owner), DOC(f)):
        if not DOC(f)[:m.start()].endswith(holder[:-len(owner)]): bad.append("%s:%d" % (f, DOC(f).count("\n", 0, m.start()) + 1))
ok = not bad
print(("PASS " if ok else "FAIL ") + "the owner's name only in the rights line; elsewhere the handle 11MORAD11" + ("" if ok else "\n   " + "\n   ".join(bad)))
fails += not ok
# No real-looking account names or post codes in code or tests: examples use obviously made-up ones (example_user, ABCDEFGHIJK).
# The names once used are recognised by their SHA-256 only, so this guard never publishes them itself; and any
# Instagram post code of the real shape (11 letters, digits, - or _) must be one of the made-up fixtures.
import hashlib
GONE = {"fa2e741cf322ab74d970a13c208c03b7c590669f81194845ca8ecd931ddb1a12", "ee44c598273062c55550d3153d4077deb9228f8e4c78ba5301600aba56d8268f"}
FAKE_CODES = {"ABCDEFGHIJK"}
real = []
for dp, _, fs in os.walk(ROOT):
    if "/.git" in dp or "/tests/out" in dp or "__pycache__" in dp: continue
    for f in fs:
        if not f.endswith((".cs", ".js", ".mjs", ".py", ".json", ".html", ".md", ".txt", ".yml", ".ps1", ".sh")): continue
        try: txt = open(os.path.join(dp, f), encoding="utf-8-sig").read()
        except Exception: continue
        rel = os.path.relpath(os.path.join(dp, f), ROOT)
        for tok in set(re.findall(r"[A-Za-z0-9_.-]{6,}", txt)):
            if hashlib.sha256(tok.lower().encode()).hexdigest() in GONE: real.append(rel + " (a name that must not appear)")
        for code in set(re.findall(r"instagram\.com/(?:[A-Za-z0-9_.]+/)?(?:p|reel|tv)/([A-Za-z0-9_-]{11})(?![A-Za-z0-9_-])", txt)):
            if code not in FAKE_CODES: real.append(rel + " post code of a real shape: use ABCDEFGHIJK")
ok = not real
print(("PASS " if ok else "FAIL ") + "no real-looking account names or post codes" + ("" if ok else "\n   " + "\n   ".join(real)))
fails += not ok
# Every file of the extension folder is shipped by the app (the three lists: the app, build.ps1, build-mono.sh).
ext = sorted(os.path.relpath(os.path.join(dp, f), os.path.join(ROOT, "extension")).replace(os.sep, "/")
             for dp, _, fs in os.walk(os.path.join(ROOT, "extension")) for f in fs)
cs_list = re.search(r'ExtFiles = \{([^}]*)\}', open(os.path.join(ROOT, "src", "HookNexa.cs"), encoding="utf-8-sig").read()).group(1)
lists = {"HookNexa.cs": re.findall(r'"([^"]+)"', cs_list),
         "build.ps1": re.findall(r"'([^']+)'", re.search(r"foreach \(\$f in ([^)]*)\)", open(os.path.join(ROOT, "scripts", "build.ps1"), encoding="utf-8-sig").read()).group(1)),
         "build-mono.sh": re.search(r"for f in ([^;]*);", open(os.path.join(ROOT, "tests", "build-mono.sh"), encoding="utf-8").read()).group(1).split()}
for where, got in lists.items():
    ok = sorted(got) == ext
    print(("PASS " if ok else "FAIL ") + "%s ships every extension file (%d)" % (where, len(ext)) + ("" if ok else "\n   missing %s, extra %s" % (sorted(set(ext) - set(got)), sorted(set(got) - set(ext)))))
    fails += not ok
# The uninstall reason form: the app's link (UninstallFeedback.Url) fills fields the template really has.
tpl = open(os.path.join(ROOT, ".github", "ISSUE_TEMPLATE", "uninstall-feedback.yml"), encoding="utf-8").read()
src = open(os.path.join(ROOT, "src", "HookNexa.cs"), encoding="utf-8-sig").read()
ids = set(re.findall(r"^\s+id:\s*(\S+)", tpl, re.M))
uf = src[src.index("class UninstallFeedback"):]
uf = uf[:re.search(r"\n(static )?class ", uf[1:]).start() + 1] if re.search(r"\n(static )?class ", uf[1:]) else uf   # that class only
used = set(re.findall(r'"&(\w+)="', uf))
ok = "template=uninstall-feedback.yml" in src and {"reason", "version"} <= ids and used <= ids | {"title"} and "labels: [uninstall-feedback]" in tpl
print(("PASS " if ok else "FAIL ") + "the uninstall reason link fills fields the issue template has (%s in %s)" % (sorted(used), sorted(ids)))
fails += not ok
# The supported browsers in the docs. What this guard checks, and no more:
#  (a) each user doc below contains the canonical sentence, exactly (after normalising), in its language; the sentence is
#      defined here once and its browser list and Firefox version come from the app (Browsers.Known, FirefoxAddon.MinMajor);
#  (b) no user doc (every *.md in the repository, .github/ included, except docs/dev/, AGENTS.md, CLAUDE.md and
#      node_modules) contains one of the exact phrases older versions of the docs or the app used for browser support (HISTORIC);
#  (c) the bug-report form is pinned whole (FORM below), its browser list taken from the app.
# (a) and (b) compare text after normal() (below); (c) compares the file as it is. It does not judge other sentences about browsers: a new wrong claim in other
# words is for review to catch.
# Browsers.Known as the compiler sees it: comments removed (outside strings), then every line between "Known = {" and its
# "};" must be one whole row of the one strict shape below (key [a-z][a-z0-9]*, name [A-Za-z][A-Za-z0-9 ]*, plain strings
# without quotes or backslashes), and the span must hold as many "new" as rows read; anything else fails, naming the line.
# (--test also compares the list the program runs with to the form and the READMEs.)
def strip_cs_comments(t):
    out, i, n = [], 0, len(t)
    while i < n:
        if t.startswith("//", i): i = t.find("\n", i); i = n if i < 0 else i; continue
        if t.startswith("/*", i): j = t.find("*/", i + 2); i = n if j < 0 else j + 2; out.append(" "); continue
        if t.startswith('@"', i):
            j = i + 2
            while j < n and not (t[j] == '"' and t[j + 1:j + 2] != '"'): j += 2 if t[j] == '"' else 1
            out.append(t[i:j + 1]); i = j + 1; continue
        if t[i] == '"':
            j = i + 1
            while j < n and t[j] not in '"\n': j += 2 if t[j] == "\\" else 1
            out.append(t[i:j + 1]); i = j + 1; continue
        out.append(t[i]); i += 1
    return "".join(out)
ROW = re.compile(r'\s*new\[\] \{ "([a-z][a-z0-9]*)",\s+"([A-Za-z][A-Za-z0-9 ]*)",\s+"[^"\\]*",\s+"[^"\\]*",\s+@"[^"]*",\s+@"[^"]*" \},\s*')
def read_known(source):
    """(rows [(key, name)], problems [text]) from the C# source's Browsers.Known."""
    start = source.index("static readonly string[][] Known = {")
    span = strip_cs_comments(source[start + len("static readonly string[][] Known = {"):source.index("\n    };", start)])
    rows, problems = [], []
    for line in span.split("\n"):
        if not line.strip(): continue
        m = ROW.fullmatch(line.rstrip("\r"))
        if m: rows.append((m.group(1), m.group(2)))
        else: problems.append("not one row of the expected shape: " + line.strip()[:120])
    if len(re.findall(r"\bnew\b", span)) != len(rows): problems.append("%d 'new' in Known, %d rows read" % (len(re.findall(r"\bnew\b", span)), len(rows)))
    if not rows or rows[-1][0] != "firefox" or sum(k != "firefox" for k, n in rows) < 5: problems.append("Firefox last, after at least five others: %s" % rows)
    return rows, problems
_r = 'new[] { "chrome",   "Chrome",   "chrome://extensions",  "ChromeHTML",              @"L:Google\\Chrome\\User Data",            @"Google\\Chrome\\Application\\chrome.exe" },'
_fx = '\n        new[] { "firefox",  "Firefox",  "about:addons",         "FirefoxURL|FirefoxHTML",  @"R:Mozilla\\Firefox",                    @"Mozilla Firefox\\firefox.exe" },'
def _k(rows): return "static readonly string[][] Known = {\n" + "".join("        " + r + "\n" for r in rows) + _fx.strip("\n") + "\n    };"
_five = [_r.replace('"chrome",   "Chrome"', '"k%d",   "Name%d"' % (i, i)) for i in range(5)]
assert read_known(_k(_five))[1] == [] and [k for k, n in read_known(_k(_five))[0]] == ["k0", "k1", "k2", "k3", "k4", "firefox"]
for bad in ["// " + _five[0], "/* " + _five[0] + " */", _five[0].replace("new[] {", "new[]{"), _five[0].replace("new[]", "new string[]"),
            _five[0].replace('"k0"', '"opera-air"'), _five[0].replace('"Name0"', '"Arc \\"X\\""'), _five[0] + " // fine", _five[0].replace("},", "}, new[] { \"x\" },")]:
    rows, probs = read_known(_k(_five[1:] + [bad]))
    assert probs or bad.endswith("// fine"), (bad, rows)
known, known_problems = read_known(src)
print(("PASS " if not known_problems else "FAIL ") + "Browsers.Known read whole from the source (%d rows%s)" % (len(known), "" if not known_problems else ": " + "; ".join(known_problems)))
fails += bool(known_problems)
chromium = [n for k, n in known if k != "firefox"]
fxmin = re.search(r"public const int MinMajor = (\d+);", src).group(1)
# Tried by hand on Windows, first in Browsers.Known's order; the docs say so of these only. When another one has been tried, move
# it here and into the documents' first part (README, FEATURES, CHANGELOG, STORE) in the same commit; --test holds the same sentence.
TRIED = ["Chrome"]
rest = [n for n in chromium if n not in TRIED]
CANON = {
    "en": "%s, which HookNexa was tried with. %s and %s should work the same way; that isn't confirmed yet. Firefox %s or newer, not tried yet either, needs the add-on signed by Mozilla: "
          "Setup offers it when the release has it, and tells you when it doesn't" % (" and ".join(TRIED), ", ".join(rest[:-1]), rest[-1], fxmin),
    "ar": "%s، وبه جُرّب HookNexa. ومن المتوقَّع أن يعمل بالطريقة نفسها في %s، ولم يتأكّد ذلك بعد. أما Firefox %s أو أحدث، ولم يُجرَّب بعد أيضًا، فيحتاج إلى الإضافة التي توقّعها Mozilla: "
          "يعرضها برنامج التثبيت إن كانت في الإصدار، ويخبرك إن لم تكن" % (" و".join(TRIED), " و".join(rest), fxmin),
}
USER_DOCS = {"README.md": "en", "README.ar.md": "ar", "docs/FEATURES.md": "en", "docs/FEATURES.ar.md": "ar", "CHANGELOG.md": "en"}
# each one whole, as an older doc or app text had it (git log -S), so that unrelated text containing a part never matches
HISTORIC = ["Firefox: not yet", "أما Firefox فليس بعد", 'Firefox as "(soon)"', "Firefox (soon)", "Firefox (قريبًا)",
            "Chrome, Edge, Brave, Opera and Vivaldi", "Chrome, Edge, Brave, Opera or Vivaldi", "Chrome وEdge وBrave وOpera وVivaldi",
            "Chrome أو Edge أو Brave أو Opera أو Vivaldi", "other Chromium-based browsers may work; not tested",
            "متصفحات أخرى مبنية على Chromium، دون اختبار", "Vivaldi and Chromium (other Chromium-based browsers and pre-release channels aren't offered), and Firefox", "or newer with a Mozilla-signed add-on",
            "أو أحدث بإضافة وقّعتها Mozilla", "Vivaldi, Chromium and Firefox (140 or newer)", "HookNexa's first signed release", "أول إصدار موقَّع من HookNexa"]

def normal(t):
    """Same text, same string:
    - a paragraph's lines joined: a line break becomes a space unless the next line is blank (empty, or only spaces and
      tabs) or starts a Markdown block (list item, numbered item, heading, quote, table row, code fence), whether that
      line is indented or starts at column 0;
    - every Unicode space (NBSP, narrow NBSP, thin, ideographic...) a plain space; runs of spaces one;
    - invisible marks dropped: LRM / RLM / ALM, bidi embeddings and isolates, ZWSP / ZWNJ / ZWJ, word joiner, BOM, soft hyphen;
    - Arabic diacritics and tatweel dropped; alif forms, alif maqsura and Persian ya, Persian kaf, ta marbuta unified;
    - curly apostrophes and quotes made ASCII."""
    t = t.replace("\r\n", "\n")
    t = re.sub("[\u200B-\u200F\u202A-\u202E\u2060-\u2064\u2066-\u2069\u061C\uFEFF\u00AD]", "", t)
    t = re.sub("[\u00A0\u1680\u2000-\u200A\u202F\u205F\u3000]", " ", t)
    # a line of only spaces or tabs is blank, and a blank line's own line break is kept; the next line is looked at past
    # its indentation, before that is eaten
    t = re.sub(r"(?m)^[ \t]+$", "", t)
    t = re.sub(r"(?<!\n)[ \t]*\n(?![ \t]*(?:\n|[-*+] |\d+[.)] |#|>|\||```|~~~|$))[ \t]*", " ", t)
    t = re.sub("[\u064B-\u0652\u0640]", "", t)
    t = re.sub("[\u0623\u0625\u0622\u0671]", "\u0627", t)
    t = t.replace("\u0649", "\u064A").replace("\u06CC", "\u064A").replace("\u06A9", "\u0643").replace("\u0629", "\u0647")
    t = re.sub("[\u2018\u2019\u201B\u2032]", "'", t)
    t = re.sub("[\u201C\u201D\u201F\u2033]", '"', t)
    return re.sub(r"[ \t]+", " ", t)
# normal() itself: lines of one paragraph join (indented or not); a blank line, even one of spaces or a tab, and a block
# marker, even an indented one, end the paragraph
for a, b in [("a\nb", "a b"), ("a\n   b", "a b"), ("a\n   \nb", "a\n\nb"), ("a\n\t\nb", "a\n\nb"), ("a\n  - b", "a\n - b"),
             ("a\n   # h", "a\n # h"), ("a\n1. b", "a\n1. b"), ("a \u200f\u00a0b", "a b")]:
    assert normal(a) == b, (a, normal(a), b)

for f, lang in USER_DOCS.items():
    ok = normal(CANON[lang]) in normal(open(os.path.join(ROOT, f), encoding="utf-8").read())
    print(("PASS " if ok else "FAIL ") + "%s has the canonical supported-browsers sentence (%s)" % (f, lang))
    fails += not ok
docs_md = []
for dp, dn, fn in os.walk(ROOT):
    rel = os.path.relpath(dp, ROOT)
    dn[:] = [d for d in dn if (d == ".github" or not d.startswith(".")) and d not in ("node_modules", "out") and os.path.join(rel, d) != os.path.join("docs", "dev")]
    docs_md += [os.path.normpath(os.path.join(rel, x)) for x in fn if x.endswith(".md") and x not in ("AGENTS.md", "CLAUDE.md")]
hits = []
for f in sorted(docs_md):
    t = normal(open(os.path.join(ROOT, f), encoding="utf-8").read())
    hits += ["%s: %s" % (f, h) for h in HISTORIC if normal(h) in t]
ok = not hits
print(("PASS " if ok else "FAIL ") + "no user doc uses an old browser-support phrase (%d docs, .github/ included)%s" % (len(docs_md), "" if ok else "\n   " + "\n   ".join(hits)))
fails += not ok

# (c) The bug-report form is pinned: .github/ISSUE_TEMPLATE/bug_report.yml must be exactly FORM below, byte for byte
#     (read as UTF-8, no BOM), with nothing normalised except one trailing newline. Only the browser dropdown's options
#     line is generated, from the app's list (Browsers.Known, then "Other · غير ذلك"). Edit the constant and the file
#     together; any other difference fails and prints a diff and the whole expected file.
import difflib
# everything above the options line, then everything below it, as the file has them
FORM_HEAD = """name: Bug report · بلاغ عن مشكلة
description: Something doesn't download or doesn't work as expected · شيء لا يُنزَّل أو لا يعمل كما ينبغي
title: "Problem: "
labels: [bug]
body:
  - type: markdown
    attributes:
      value: |
        Thanks for helping make HookNexa better! You may write in English or Arabic.
        Tip: in HookNexa, after a failed download press **Report a problem**: it fills in most of this for you.
        Please **don't paste private links or anything with your username, cookies or tokens**.

        شكرًا لمساعدتك في تحسين HookNexa! اكتب بالعربية أو بالإنجليزية.
        نصيحة: بعد تعثّر التنزيل اضغط **بلّغ عن مشكلة** في HookNexa، فيُملأ معظم هذا النموذج تلقائيًا.
        **لا تلصق روابط خاصة، ولا ما يتضمّن اسم المستخدم أو ملفات تعريف الارتباط أو الرموز السرية.**
  - type: input
    id: site
    attributes:
      label: Site · الموقع
      description: Which website? (e.g. instagram.com, x.com, youtube.com). For Convert, Compress or Merge, write "none". · أي موقع؟ وفي التحويل أو الضغط أو الدمج اكتب «لا يوجد».
    validations:
      required: true
  - type: dropdown
    id: what
    attributes:
      label: What were you doing? · ماذا كنت تفعل؟
      options:
        - Downloading a video · تنزيل فيديو
        - Downloading audio · تنزيل صوت
        - Downloading a photo · تنزيل صورة
        - Downloading a story · تنزيل قصة
        - Downloading a post with several photos/videos · تنزيل منشور فيه عدة صور أو مقاطع
        - Downloading a whole playlist · تنزيل قائمة تشغيل كاملة
        - Downloading a file (installer, archive, PDF…) · تنزيل ملف (برنامج تثبيت، ملف مضغوط، PDF…)
        - Converting my own file · تحويل ملف من جهازي
        - Compressing my own file · ضغط ملف من جهازي
        - Merging my own files · دمج ملفات من جهازي
        - Installing or setting up · التثبيت أو الإعداد
        - Other · غير ذلك
    validations:
      required: true
  - type: dropdown
    id: how
    attributes:
      label: How did you start it? · كيف بدأته؟
      options:
        - Right-click in the browser → HookNexa · النقر بالزر الأيمن في المتصفح ثم HookNexa
        - The HookNexa toolbar button / Pick from the page · زر HookNexa في شريط الأدوات أو اختيار من الصفحة
        - A browser download sent to HookNexa · تنزيل من المتصفح حُوِّل إلى HookNexa
        - Pasted the link in HookNexa · لصق الرابط في HookNexa
        - The Convert, Compress or Merge page · صفحة «تحويل» أو «ضغط» أو «دمج»
        - Right-click a file in File Explorer → HookNexa · النقر بالزر الأيمن على ملف في مستكشف الملفات ثم HookNexa
        - Other · غير ذلك
  - type: textarea
    id: happened
    attributes:
      label: What happened? · ماذا حدث؟
      description: What you expected, and what you got instead. Screenshots help. · ما الذي توقّعته، وما الذي حدث بدلًا منه. لقطات الشاشة مفيدة.
    validations:
      required: true
  - type: input
    id: version
    attributes:
      label: HookNexa version · إصدار HookNexa
      description: The last line of Settings ⚙ (e.g. HookNexa 1.0.0) · السطر الأخير في الإعدادات ⚙
  - type: input
    id: windows
    attributes:
      label: Windows version · إصدار ويندوز
      placeholder: Windows 11 24H2
  - type: dropdown
    id: browser
    attributes:
      label: Browser (if it started in the browser) · المتصفح (إن بدأ من المتصفح)
"""
FORM_TAIL = """  - type: textarea
    id: log
    attributes:
      label: Log · السجل
      description: Press "Details" in HookNexa and paste the last lines here. · اضغط «التفاصيل» في HookNexa، والصق آخر الأسطر هنا.
      render: text
"""
FORM = (FORM_HEAD + "      options: [" + ", ".join([n for k, n in known] + ["Other · غير ذلك"]) + "]\n" + FORM_TAIL)
raw = open(os.path.join(ROOT, ".github", "ISSUE_TEMPLATE", "bug_report.yml"), "rb").read()
try:
    got = raw.decode("utf-8")
    why = ("it starts with a BOM" if got.startswith("\ufeff")
           else "the file has CRLF line endings; it must use LF - see .gitattributes" if "\r\n" in got
           else "the file has a carriage return (CR) without a line feed; it must use LF - see .gitattributes" if "\r" in got else None)
except UnicodeDecodeError as e:
    got, why = raw.decode("utf-8", "replace"), "it isn't valid UTF-8 (%s)" % e
same = why is None and (got == FORM or got == FORM.rstrip("\n") or got == FORM + "\n")
print(("PASS " if same else "FAIL ") + "the bug-report form is the pinned one (browser list from the app)" + ("" if same else
      ": %s.\n%s\nExpected, the whole .github/ISSUE_TEMPLATE/bug_report.yml:\n%s" % (why or "it differs",
      "".join(difflib.unified_diff(got.splitlines(True), FORM.splitlines(True), "bug_report.yml (now)", "bug_report.yml (expected)")), FORM)))
fails += not same
# The privacy policy in both languages: PRIVACY.md and PRIVACY.ar.md link each other, and README.ar.md links the Arabic one.
bad = []
for f, other in [("docs/PRIVACY.md", "(PRIVACY.ar.md)"), ("docs/PRIVACY.ar.md", "(PRIVACY.md)"), ("README.ar.md", "(docs/PRIVACY.ar.md)"), ("README.md", "(docs/PRIVACY.md)")]:
    if not os.path.exists(os.path.join(ROOT, f)): bad.append(f + " is missing")
    elif other not in DOC(f): bad.append("%s doesn't link %s" % (f, other.strip("()")))
ok = not bad
print(("PASS " if ok else "FAIL ") + "the privacy policy exists in English and Arabic, and each links the other" + ("" if ok else "\n   " + "\n   ".join(bad)))
fails += not ok
# S-6 (audit r4): both risky lists (the app's RiskyFile, the extension's RISKY / RISKY_MIME) name every type of the pinned
# list, scripts/risky-types.txt: every type Chromium itself treats as dangerous on Windows at a pinned revision, plus
# HookNexa's own. scripts/risky-types.py writes both lists from it; this fails when either misses one.
import importlib.util
_spec = importlib.util.spec_from_file_location("risky_types", os.path.join(ROOT, "scripts", "risky-types.py"))
_rt = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(_rt)
bad = _rt.check()
ok = not bad
print(("PASS " if ok else "FAIL ") + "both risky lists name every pinned type (Chromium's Windows-dangerous list + HookNexa's own; S-6)" + ("" if ok else "\n   " + "\n   ".join(bad)))
fails += not ok
# C-5 (audit r5): the [chromium] section must still be what the pinned Chromium file gives. With that file at hand
# (HOOKNEXA_CHROMIUM_ASCIIPB=<path>) it is derived again and its sha256 / git blob compared with the header; without it,
# the section is compared with the hash recorded in the header when it was generated, so a hand edit (or a bad merge)
# that drops or adds a type fails here. (Editing the hash too defeats this; the derivation above doesn't.)
import tempfile
bad = _rt.verify_data(chromium=os.environ.get("HOOKNEXA_CHROMIUM_ASCIIPB") or None)
src = open(os.path.join(ROOT, "scripts", "risky-types.txt"), encoding="utf-8").read()
edited = src.replace(" pyw ", " ", 1)
with tempfile.TemporaryDirectory() as td:
    ep = os.path.join(td, "risky-types.txt")
    open(ep, "w", encoding="utf-8", newline="\n").write(edited)
    caught = edited != src and bool(_rt.verify_data(path=ep))
ok = not bad and caught
print(("PASS " if ok else "FAIL ") + "the [chromium] section is the pinned Chromium list (%s); a hand edit is caught (C-5)" % ("derived again from the file" if os.environ.get("HOOKNEXA_CHROMIUM_ASCIIPB") else "recorded hash") + ("" if ok else "\n   " + "\n   ".join(bad + ([] if caught else ["dropping .pyw by hand was not caught"]))))
fails += not ok
# C-6 (audit r7): CI doesn't trust the revision and SHA-256 written in the very file it checks: test.yml pins both itself, so
# moving to another Chromium revision is a visible change of the workflow. Here: the two must be the same.
wf = open(os.path.join(ROOT, ".github", "workflows", "test.yml"), encoding="utf-8").read()
pins = [re.search(r"^\s+%s=([0-9a-f]+)$" % n, wf, re.M) for n in ("CHROMIUM_REV", "CHROMIUM_SHA256")]
heads = [re.search(r"^#   revision:  chromium/chromium ([0-9a-f]{40}),", src, re.M), re.search(r"^#   sha256:    ([0-9a-f]{64}) ", src, re.M)]
ok = all(pins) and all(heads) and [m.group(1) for m in pins] == [m.group(1) for m in heads]
print(("PASS " if ok else "FAIL ") + "test.yml pins the Chromium revision and SHA-256 itself, the same as scripts/risky-types.txt (C-6)")
fails += not ok
print("ALL PASSED" if not fails else "%d FAILED" % fails)
sys.exit(1 if fails else 0)
