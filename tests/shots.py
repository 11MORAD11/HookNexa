# The README pictures, from the real app: HookNexa.exe --shots sets up each screen with sample content (nothing is
# downloaded), this script photographs the window and gives it rounded corners and a soft shadow.
# Needs: mono, Xvfb, Pillow. Run: python3 tests/shots.py   (writes docs/shots/<ar|en>-<screen>.png)
import json, os, shutil, subprocess, sys, tempfile, time
from PIL import Image, ImageDraw, ImageFilter, ImageGrab

HERE = os.path.dirname(os.path.abspath(__file__))
EXE = os.path.join(HERE, "out", "HookNexa.exe")
OUT = os.path.join(HERE, "..", "docs", "shots")
DISPLAY = ":98"
os.makedirs(OUT, exist_ok=True)

xvfb = subprocess.Popen(["Xvfb", DISPLAY, "-screen", "0", "1400x1000x24"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1.5)

def frame(im):
    """rounded corners (12 px) and a soft shadow, on a see-through background"""
    s = 2   # drawn at 2x for smooth edges
    w, h = im.size
    pad = 28
    mask = Image.new("L", (w * s, h * s), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w * s - 1, h * s - 1], radius=12 * s, fill=255)
    mask = mask.resize((w, h), Image.LANCZOS)
    out = Image.new("RGBA", (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
    shadow = Image.new("RGBA", out.size, (0, 0, 0, 0))
    sm = Image.new("L", out.size, 0)
    sm.paste(mask, (pad, pad + 6))
    shadow.putalpha(sm.point(lambda v: v * 0.55))
    out = Image.alpha_composite(out, shadow.filter(ImageFilter.GaussianBlur(14)))
    win = im.convert("RGBA"); win.putalpha(mask)
    out.alpha_composite(win, (pad, pad))
    return out

try:
    for lang in ("ar", "en"):
        home = tempfile.mkdtemp(prefix="hooknexa-shots-home-")
        marks = tempfile.mkdtemp(prefix="hooknexa-marks-")
        env = dict(os.environ, HOME=home, XDG_CONFIG_HOME=os.path.join(home, ".config"), XDG_DATA_HOME=os.path.join(home, ".local", "share"), DISPLAY=DISPLAY, LANG="C.UTF-8")
        p = subprocess.Popen(["mono", EXE, "--portable", "--shots", marks, "--lang", lang], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        done = set()
        t0 = time.time()
        while p.poll() is None and time.time() - t0 < 90:
            for m in sorted(os.listdir(marks)):
                if m in done: continue
                done.add(m)
                time.sleep(0.4)
                shot = ImageGrab.grab(xdisplay=DISPLAY)
                box = shot.getbbox()
                if not box: continue
                name = m.split("-", 1)[1].replace(".ready", "")
                frame(shot.crop(box)).save(os.path.join(OUT, lang + "-" + name + ".png"))
                print("saved", lang, name, box)
            time.sleep(0.2)
        p.kill() if p.poll() is None else None
        shutil.rmtree(home, ignore_errors=True); shutil.rmtree(marks, ignore_errors=True)
finally:
    xvfb.terminate()
