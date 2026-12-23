# No test mode may touch what is the user's. Every mode (--test, --uitest, --files-uitest, --shots, --fetch) runs in a
# planted home: HookNexa's settings and lists, an installed program folder, a File Explorer menu, Run / Uninstall /
# browser host keys (mono keeps its registry in files under the home), a Downloads folder with an unfinished download.
# Afterwards that home must be the same, byte for byte, and the temp folder must hold no test data. Then the source: only
# class TestRun may name the doors (Registry.CurrentUser, Clipboard, the special folders HookNexa writes to).
# Why: one --uitest on a PC with HookNexa installed emptied its files.json, rewrote its settings.ini and removed its menu.
# Needs mono and xvfb-run, after tests/build-mono.sh. Run: python3 tests/isolation_test.py
import hashlib, http.server, os, re, shutil, subprocess, sys, tempfile, threading

HERE = os.path.dirname(os.path.abspath(__file__))
EXE = os.environ.get("HOOKNEXA_EXE") or os.path.join(HERE, "out", "HookNexa.exe")
SRC = os.path.join(HERE, "..", "src", "HookNexa.cs")
fails = 0


def check(name, ok, *more):
    global fails
    print(("PASS " if ok else "FAIL ") + name)
    if not ok:
        fails += 1
        for m in more:
            print("   ", m)


def put(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)


def key(home, path, values):
    d = os.path.join(home, ".mono", "registry", "CurrentUser", *path.lower().split("\\"))
    put(os.path.join(d, "values.xml"), "<values>\n" + "".join('<value name="%s"\ntype="string">%s</value>\n' % (k, v) for k, v in values.items()) + "</values>")


def plant(home):
    exe = os.path.join(home, ".local", "share", "HookNexa", "HookNexa.exe")
    data = os.path.join(home, ".config", "HookNexa")
    put(os.path.join(data, "settings.ini"), "lang=ar\nkeep=0\nexplorer=1\ntray=1\ndir=%s/Videos\n" % home)
    put(os.path.join(data, "files.json"), '[{"id":"1e5549e83db5","url":"http://127.0.0.1:9/x.bin","dest":"%s/Downloads","name":"x.bin","state":3}]' % home)
    put(os.path.join(data, "jobs.json"), "[]")
    put(os.path.join(data, "hooknexa.log"), "the user's log\n")
    put(os.path.join(data, "extension.seen"), "chrome|2026-12-21T13:59:07.0000000+00:00\n")
    put(exe, "an installed HookNexa")
    put(os.path.join(home, ".local", "share", "HookNexa", "engine", "yt-dlp.exe"), "an engine")
    put(os.path.join(home, "Downloads", "holiday.jpg"), "a picture")
    put(os.path.join(home, "Downloads", ".hooknexa-temp", "0123456789ab", "data.part"), "half a file")
    put(os.path.join(home, "Desktop", "HookNexa.lnk"), "a shortcut")
    os.makedirs(os.path.join(home, "Videos"), exist_ok=True)
    menu = {"MUIVerb": "HookNexa", "Icon": exe, "SubCommands": ""}
    key(home, r"Software\Classes\Directory\Background\shell\HookNexa", menu)
    for ext in (".mp4", ".mp3", ".png", ".docx"):
        key(home, r"Software\Classes\SystemFileAssociations" + "\\" + ext + r"\shell\HookNexa", menu)
    key(home, r"Software\Microsoft\Windows\CurrentVersion\Run", {"HookNexa": exe + " --tray", "Other": "another program"})
    key(home, r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run", {"HookNexa": "x"})
    key(home, r"Software\Microsoft\Windows\CurrentVersion\Uninstall\HookNexa", {"DisplayName": "HookNexa"})
    for b in (r"Google\Chrome", r"Microsoft\Edge", "Mozilla"):
        key(home, "Software\\" + b + r"\NativeMessagingHosts\com.hooknexa.host", {"": exe})
    # the fonts the layout checks measure with (build-mono.sh installs them for the user)
    fonts = os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share"), "fonts", "hooknexa-test")
    if os.path.isdir(fonts):
        shutil.copytree(fonts, os.path.join(home, ".local", "share", "fonts", "hooknexa-test"))


def state(root):
    d = {}
    for p, dirs, files in os.walk(root):
        for n in dirs:
            d[os.path.relpath(os.path.join(p, n), root) + "/"] = ""
        for n in files:
            f = os.path.join(p, n)
            if f.endswith(os.path.join(".mono", "registry", "last-btime")):
                continue   # mono's own note of the machine's start
            with open(f, "rb") as h:
                d[os.path.relpath(f, root)] = hashlib.sha256(h.read()).hexdigest()
    return d


def diff(a, b):
    return ["gone: " + k for k in a if k not in b] + ["new: " + k for k in b if k not in a] + ["changed: " + k for k in a if k in b and a[k] != b[k]]


class Quiet(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        body = b"0123456789" * 1000
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


work = tempfile.mkdtemp(prefix="hni-")   # short: --test checks a 260-character path under its temp folder
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Quiet)
threading.Thread(target=srv.serve_forever, daemon=True).start()
try:
    marks = os.path.join(work, "marks")
    out = os.path.join(work, "fetched")
    os.makedirs(marks)
    os.makedirs(out)
    x = ["xvfb-run", "-a"]
    app = ["mono", EXE]
    modes = [
        ("--test", app + ["--test"]),
        ("--uitest", x + app + ["--portable", "--uitest"]),
        ("--uitest --stay-on", x + app + ["--portable", "--uitest", "--stay-on"]),
        ("--files-uitest", x + app + ["--portable", "--files-uitest"]),
        ("--shots", x + app + ["--portable", "--shots", marks]),
        ("--fetch", app + ["--fetch", "http://127.0.0.1:%d/a.bin" % srv.server_address[1], "--dir", out]),
        ("--isolated", x + app + ["--portable", "--isolated", "@TMP@/own", "--uitest"]),
        ("--isolated elsewhere", app + ["--isolated", os.path.join(work, "elsewhere")]),
    ]
    only = sys.argv[1:]   # some modes only: isolation_test.py --test --fetch
    for name, cmd in modes:
        if only and name not in only:
            continue
        n = str(modes.index((name, cmd)))
        home, tmp, cache = (os.path.join(work, n + s) for s in ("h", "t", "c"))
        plant(home)
        os.makedirs(tmp)
        env = {k: v for k, v in os.environ.items() if not k.startswith("XDG_")}
        env.update(HOME=home, TMPDIR=tmp, XDG_CACHE_HOME=cache, LANG="C.UTF-8")
        before = state(home)
        p = subprocess.run([c.replace("@TMP@", tmp) for c in cmd], env=env, cwd=work, capture_output=True, text=True, timeout=600)
        bad = [l for l in p.stdout.splitlines() if "FAIL" in l]
        if name == "--isolated elsewhere":
            check("--isolated takes only a folder in the temp folder (exit code %s)" % p.returncode, p.returncode == 2 and not os.path.exists(cmd[-1]))
        else: check("%s ends well (exit code %s)" % (name, p.returncode), p.returncode == 0, *(bad[:10] or [p.stdout[-600:], p.stderr[-600:]]))
        d = diff(before, state(home))
        check("%s: the user's home is as it was (%d files and folders, %d differences)" % (name, len(before), len(d)), not d, *d[:20])
        if name == "--isolated": check("--isolated: its own data is in the given folder", os.path.isdir(os.path.join(tmp, "own", "ApplicationData", "HookNexa")), os.listdir(tmp))
        left = os.path.join(tmp, "hooknexa-test-data")
        check("%s: no test data left in the temp folder" % name, not os.path.exists(left), *(os.listdir(left) if os.path.isdir(left) else []))
finally:
    srv.shutdown()
    shutil.rmtree(work, ignore_errors=True)

# ---- the source: one place knows the real doors
with open(SRC, encoding="utf-8-sig") as f:
    src = f.read()
start = src.index("static class TestRun")
end = re.compile(r"^}", re.M).search(src, start).end()
rest = "\n".join(l for l in (src[:start] + src[end:]).splitlines() if not l.lstrip().startswith("//"))
READ_ONLY = {   # lines elsewhere that may name them: they only read, or work under HKCU\Software\HookNexa.Test
    "Registry.CurrentUser": [
        "try { using (var k = Microsoft.Win32.Registry.CurrentUser.OpenSubKey(key)) return",
        "foreach (var hive in new[] { Microsoft.Win32.Registry.CurrentUser, Microsoft.Win32.Registry.LocalMachine })",
        "using (var k = Microsoft.Win32.Registry.CurrentUser.OpenSubKey(@\"Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\User Shell Folders\"))",
        "public static Microsoft.Win32.RegistryKey Root = Microsoft.Win32.Registry.CurrentUser;",
        "Microsoft.Win32.Registry.CurrentUser.OpenSubKey(TestKeys", "Microsoft.Win32.Registry.CurrentUser.DeleteSubKey(TestKeys",
        "Microsoft.Win32.Registry.CurrentUser.CreateSubKey(sub)", "Microsoft.Win32.Registry.CurrentUser.DeleteSubKeyTree(sub, false)",
        "Microsoft.Win32.Registry.CurrentUser.CreateSubKey(dead).Close()", "Microsoft.Win32.Registry.CurrentUser.OpenSubKey(dead)",
        "Microsoft.Win32.Registry.CurrentUser.CreateSubKey(sub); }", "PeekForTest(string sub) { return Microsoft.Win32.Registry.CurrentUser.OpenSubKey(sub); }",
        "Microsoft.Win32.Registry.CurrentUser.OpenSubKey(alive)", "Microsoft.Win32.Registry.CurrentUser.DeleteSubKeyTree(alive, false)",
        "Startup.Root != Microsoft.Win32.Registry.CurrentUser", "TestRun.Hkcu != Microsoft.Win32.Registry.CurrentUser",
    ],
    "GetFolderPath(Environment.SpecialFolder.ApplicationData)": [],
    "GetFolderPath(Environment.SpecialFolder.LocalApplicationData)": ["var roots = new List<string> {"],   # Firefox's folder, read
    "GetFolderPath(Environment.SpecialFolder.Programs)": [],
    "GetFolderPath(Environment.SpecialFolder.DesktopDirectory)": [],
    "SaveFolder.Known(": ["string def = SaveFolder.Known();"],
    "GetFolderPath(sf)": ["string f = Environment.GetFolderPath(sf);"],   # the folders a download may never go to
}
for what, allowed in READ_ONLY.items():
    bad = [l.strip()[:160] for l in rest.splitlines() if what in l and not any(a in l for a in allowed)]
    check("source: %s only in TestRun (or read only)" % what, not bad, *bad)
bad = [l.strip()[:160] for l in rest.splitlines() if re.search(r"(?<![\w.])(?:System\.Windows\.Forms\.)?Clipboard\.\w+\(", l)]
check("source: the clipboard only through TestRun", not bad, *bad)
# settings.ini is read, changed and written as one step (Util.Set / Util.Change; audit r8 I-1): a plain load and save loses what another
# HookNexa saves in between. Only the window's own save (it holds the lock) and the checks may call SaveSettings themselves.
bad, inside = [], ""
for l in rest.splitlines():
    m = re.match(r"    (?:[\w<>,\[\]?]+ )+(\w+)\([^;=]*\)(?: \{.*)?$", l)
    if m: inside = m.group(1)
    if "Util.SaveSettings(" in l and inside not in ("SaveSettingsLocked", "RunUiTest", "TrayUiChecks"): bad.append(inside + ": " + l.strip()[:140])
check("source: settings.ini is changed only as one step (Util.Set / Util.Change)", not bad, *bad)

print("ALL PASSED" if fails == 0 else "%d FAILED" % fails)
sys.exit(fails)
