# The real window, not the uitest's measure: HookNexa started as a user starts it (--portable --open-settings, under
# Xvfb, a throw-away HOME, registry and config), Settings open, the tray switches clicked with the mouse (xdotool).
# After every click the window must keep the Settings height limit (<= 754 px inside: 16 px under 770) - the status
# line under Settings shows each tray note and must stay one line. The app tells where its switches are (only under
# mono, with --spots-for-test and HOOKNEXA_SPOTS naming hooknexa-spots* in its temp folder), so the clicks follow the layout; each click is
# also checked to have landed (settings.ini's keep=, the Run value in the throw-away registry).
# Run (Linux): bash tests/build-mono.sh && python3 tests/settings_e2e.py   (needs Xvfb and xdotool; picks a free display)
import os, sys, glob, time, shutil, subprocess, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
EXE = os.environ.get("HOOKNEXA_EXE", os.path.join(HERE, "out", "HookNexa.exe"))
LIMIT = 754
# where build-mono.sh installs the test fonts (mono can't use the ones inside the exe)
FONTS = os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), "fonts", "hooknexa-test")

fails = 0
def ok(name, cond, extra=""):
    global fails
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "   " + str(extra)), flush=True); fails += not cond

def sh(*a):
    return subprocess.run(list(a), capture_output=True, text=True).stdout.strip()

def xvfb():
    """A free display, chosen by Xvfb itself (-displayfd): never one another test (xvfb-run -a) is using."""
    r, w = os.pipe()
    xv = subprocess.Popen(["Xvfb", "-displayfd", str(w), "-screen", "0", "1600x1000x24"], pass_fds=(w,), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    os.close(w)
    num = b""
    while not num.endswith(b"\n"):
        ch = os.read(r, 1)
        if not ch: break
        num += ch
    os.close(r)
    return xv, int(num.strip())

def run(lang):
    root = tempfile.mkdtemp(prefix="hooknexa-e2e-")
    home, xdg, tmp = os.path.join(root, "home"), os.path.join(root, "xdg"), os.path.join(root, "tmp")
    for d in (home, os.path.join(xdg, "HookNexa"), tmp): os.makedirs(d)
    # the test fonts build-mono.sh installs (mono can't use the ones inside the exe): without them the Arabic text
    # falls back to a wider font and the numbers measure that font, not the app (r5 F8: 766 was this)
    ok("%s: the test fonts are installed (tests/build-mono.sh, %s)" % (lang, FONTS), os.path.isdir(FONTS))
    if os.path.isdir(FONTS): shutil.copytree(FONTS, os.path.join(home, ".local", "share", "fonts", "hooknexa-test"))
    spots = os.path.join(tmp, "hooknexa-spots.txt")   # the only place the app accepts: directly in its temp folder
    ini = os.path.join(xdg, "HookNexa", "settings.ini")
    open(ini, "w", newline="").write("lang=%s\r\nkeep=0\r\n" % lang)
    xv, display = xvfb()
    env = dict(os.environ, DISPLAY=":%d" % display, HOME=home, XDG_CONFIG_HOME=xdg, XDG_DATA_HOME=os.path.join(home, ".local", "share"), TMPDIR=tmp, HOOKNEXA_SPOTS=spots)
    app = subprocess.Popen(["mono", EXE, "--portable", "--open-settings", "--spots-for-test"], cwd=root, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        win = ""
        for _ in range(60):
            win = subprocess.run(["xdotool", "search", "--onlyvisible", "--name", "^HookNexa$"], capture_output=True, text=True, env=env).stdout.split()
            if win: win = win[0]; break
            time.sleep(0.5)
        ok("%s: the window opens" % lang, bool(win))
        if not win: return
        time.sleep(4)   # Settings settle
        def height():
            g = subprocess.run(["xdotool", "getwindowgeometry", win], capture_output=True, text=True, env=env).stdout
            return int(g.split("Geometry:")[1].split("x")[1].split()[0])
        def spot(what):
            for _ in range(20):
                try:
                    for line in open(spots, encoding="utf-8"):
                        f = line.split()
                        if len(f) == 3 and f[0] == what: return int(f[1]), int(f[2])
                except OSError: pass
                time.sleep(0.25)
            return None
        def click(what):
            xy = spot(what)
            ok("%s: the app tells where '%s' is" % (lang, what), xy is not None)
            if xy is None: return
            x, y = xy
            subprocess.run(["xdotool", "mousemove", "--window", win, str(x), str(y), "click", "1"], env=env)
            time.sleep(2.5)
        def keep():
            t = open(ini, encoding="utf-8").read()
            return "keep=1" in t
        def run_value():
            for f in glob.glob(os.path.join(home, ".mono", "registry", "**", "values.xml"), recursive=True):   # mono's registry lives in HOME
                p = f.lower()
                if p.endswith(os.path.join("currentversion", "run", "values.xml")) and "hooknexa" in open(f, encoding="utf-8").read().lower(): return True
            return False
        h = height(); ok("%s: Settings at the first start (the extension prompt below): %d <= %d" % (lang, h, LIMIT), h <= LIMIT)
        steps = [("stay", "Stay on (its note)", lambda: keep() and not run_value()),
                 ("start", "Start with Windows on (its note)", lambda: keep() and run_value()),
                 ("start", "Start with Windows off (its note)", lambda: keep() and not run_value()),
                 ("start", "Start with Windows on again", lambda: keep() and run_value()),
                 ("stay", "Stay off, the sign-in start removed with it (its note)", lambda: not keep() and not run_value())]
        for what, name, landed in steps:
            click(what)
            h = height()
            ok("%s: %s - the click landed" % (lang, name), landed())
            ok("%s: %s: %d <= %d" % (lang, name, h, LIMIT), h <= LIMIT)
            print("height %s %s: %d" % (lang, name, h), flush=True)
    finally:
        app.kill(); app.wait()
        xv.kill(); xv.wait()
        shutil.rmtree(root, ignore_errors=True)

run("en")
run("ar")
print("ALL PASSED" if not fails else "%d FAILED" % fails)
sys.exit(1 if fails else 0)
