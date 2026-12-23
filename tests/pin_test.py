#!/usr/bin/env python3
"""scripts/pin-engines.py takes a hash only from the text a signature covers (audit r9 C-7). No network: the script's own main()
runs with made-up releases, signed by keys made here. An unsigned line with another file's hash before or after the signed part, or in
a second signed part by somebody else, must stop it; the genuine releases must pass. Needs gpg. Run: python3 tests/pin_test.py"""
import datetime, hashlib, importlib.util, io, json, marshal, os, re, struct, subprocess, sys, tempfile, zipfile, zlib
from contextlib import redirect_stdout

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
spec = importlib.util.spec_from_file_location("pin", os.environ.get("HOOKNEXA_PIN") or os.path.join(ROOT, "scripts", "pin-engines.py"))
pin = importlib.util.module_from_spec(spec); sys.dont_write_bytecode = True; spec.loader.exec_module(pin)
fails = 0
def ok(name, good, more=""):
    global fails; fails += not good
    print(("PASS " if good else "FAIL ") + name + ("" if good else "   " + str(more)[:600]))
sha = lambda b: hashlib.sha256(b).hexdigest()
def zipped(files):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for n, d in files.items(): z.writestr(n, d)
    return b.getvalue()

def windows_program(text=b"starter code", day=1000, icon=b""):
    """a small 64-bit Windows program: .text, a .rdata with the linker's notes (which hold the build time too), and an icon"""
    pe, opt = 64, 240; n = 3 if icon else 2
    dirs = bytearray(128); struct.pack_into("<II", dirs, 6 * 8, 0x2000, 28)
    head = b"MZ" + b"\0" * 58 + struct.pack("<I", pe) + b"PE\0\0" + struct.pack("<HHIIIHH", 0x8664, n, day, 0, 0, opt, 0x22)
    head += struct.pack("<H", 0x20B) + b"\0" * 6 + struct.pack("<I", len(icon)) + b"\0" * 44 + struct.pack("<I", 0x3000 + len(icon)) + b"\0" * 4 + struct.pack("<I", len(icon) * 7) + b"\0" * 44 + bytes(dirs)
    assert len(head) == pe + 24 + opt
    body, secs = b"", b""; at = len(head) + 40 * 3
    for name, va, data, kind in ((b".text", 0x1000, text, 0x60000020), (b".rdata", 0x2000, struct.pack("<III", 0, day, 0) + b"n" * 20, 0x40000040), (b".rsrc", 0x3000, icon, 0x40000040))[:n]:
        secs += struct.pack("<8sIIIIIIHHI", name, len(data), va, len(data), at + len(body), 0, 0, 0, 0, kind); body += data
    return head + secs.ljust(120, b"\0") + body

PY = "%d.%d.7" % sys.version_info[:2]; DLL = "python%d%d.dll" % sys.version_info[:2]
LIBS = {"gallery_dl/__main__.py": b"start = 1\n", "other.py": b"y = 2\n", "pkg/fast.pyd": b"wheel binary", "pkg-1.dist-info/METADATA": b"m"}; LIB = {"os/__init__.py": b"o = 1\n"}
MAKER = {"PyInstaller/bootloader/Windows-64bit-intel/run.exe": windows_program(), "PyInstaller/loader/pyiboot01_bootstrap.py": b"boot = 1\n"}
def program(code, text=b"starter code", other="y = 2\n", boot="boot = 1\n", os_="o = 1\n", fast=b"wheel binary", extra=(), tail=b""):
    """a Windows program as PyInstaller makes it: its Python modules and files in an archive at the end"""
    dump = lambda c, n: marshal.dumps(compile(c, n, "exec"))
    mods = {"gallery_dl": code, "gallery_dl.version": '__version__ = "9.9:2026.01.01"\n', "gallery_dl.__main__": "import sys\n", "other": other}
    head = 17; blob, toc = b"", []
    for n, c in mods.items():
        z = zlib.compress(dump(c, n)); toc.append((n, (0, head + len(blob), len(z)))); blob += z
    pyz = b"PYZ\0" + importlib.util.MAGIC_NUMBER + struct.pack("!I", head + len(blob)) + b"\0" * 5 + blob + marshal.dumps(toc)
    base = zipped({"os/__init__.pyc": b"\0" * 16 + dump(os_, "os")})
    data, rows = b"", b""
    for kind, n, b in [("s", "pyiboot01_bootstrap", dump(boot, "b")), ("s", "__main__", dump("start = 1\n", "m")), ("z", "PYZ.pyz", pyz), ("b", "base_library.zip", base), ("b", "pkg\\fast.pyd", fast), ("b", "pkg-1.dist-info\\METADATA", b"m"),
                       ("b", DLL, b"\0" + PY.encode() + b"\0")] + list(extra):
        name = n.encode() + b"\0"; z = zlib.compress(b); rows += struct.pack("!IIIIBc", 18 + len(name), len(data), len(z), len(b), 1, kind.encode()) + name; data += z
    return windows_program(text, 2000, b"an icon") + data + rows + struct.pack("!8sIIII64s", b"MEI\014\013\012\013\016", len(data) + len(rows) + 88, len(data), len(rows), 314, DLL.encode()) + tail

with tempfile.TemporaryDirectory() as tmp:
    def key(name):
        home = os.path.join(tmp, name); os.mkdir(home, 0o700); env = dict(os.environ, GNUPGHOME=home)
        g = lambda *a, data=None: subprocess.run(["gpg", "--batch", "--quiet", "--pinentry-mode", "loopback", "--passphrase", ""] + list(a), input=data, env=env, check=True, capture_output=True).stdout
        g("--quick-gen-key", name + " <" + name + "@example.com>", "default", "default", "never")
        fpr = re.search(r"^fpr:+([0-9A-F]{40}):", g("--with-colons", "--fingerprint").decode(), re.M).group(1)
        return g, fpr, g("--armor", "--export")
    author, FPR, PUB = key("author"); other, _, PUB2 = key("other")
    pin.YTDLP_FPR = pin.QPDF_FPR = FPR
    keyfile = os.path.join(tmp, "key.asc"); open(keyfile, "wb").write(PUB + PUB2)   # a key file may hold more than the author's key

    good = zipped({"q/bin/" + n: ("good " + n).encode() for n in pin.QPDF_FILES}); bad = zipped({"q/bin/" + n: ("bad " + n).encode() for n in pin.QPDF_FILES})
    line = lambda b: (sha(b) + "  qpdf-1.0-mingw64.zip\n").encode()
    signed = author("--clearsign", data=b"0" * 64 + b"  other.zip\n" + line(good)); foreign = other("--clearsign", data=line(bad))
    nameless = author("--clearsign", data=b"0" * 64 + b"  other.zip\n")   # a genuine list that doesn't name the zip
    ytd, evil = b"yt-dlp good", b"yt-dlp bad"; sums = (sha(ytd) + "  yt-dlp.exe\n").encode(); gal = program("x = 1\n"); wheel = zipped({"gallery_dl/__init__.py": b"x = 1\n", "gallery_dl/version.py": b'__version__ = "9.9"\n', "gallery_dl/__main__.py": b"pass\n"})
    deno = zipped({"deno.exe": b"deno"}); ff = zipped({"f/bin/ffmpeg.exe": b"f", "f/bin/ffprobe.exe": b"p"})

    signer = {DLL: "CN=Python Software Foundation, O=Python Software Foundation, C=US"}
    pin.libraries = lambda version, when: LIBS; pin.pyinstaller = lambda when: MAKER; pin.standard_library = lambda version: LIB if version == PY else {}; pin.signatures = lambda files: {n: signer.get(n, "") for n in files}
    def run(qzip, qsums, yexe=ytd, ysums=sums, gexe=gal, more=()):
        """the script's main(): (did it accept, what it printed)"""
        web = {"yt-dlp.exe": yexe, "SHA2-256SUMS": ysums, "SHA2-256SUMS.sig": author("--detach-sign", data=sums), "public.key": PUB,
               "gallery-dl_windows.exe": gexe, "json": json.dumps({"urls": [{"filename": "g.whl", "url": "https://x/g.whl", "digests": {"sha256": sha(wheel)}}]}).encode(), "g.whl": wheel,
               "deno-x86_64-pc-windows-msvc.zip": deno, "deno-x86_64-pc-windows-msvc.zip.sha256sum": sha(deno).encode(),
               "ffmpeg-1.0-full_build-shared.zip": ff, "ffmpeg-1.0-full_build-shared.zip.sha256": sha(ff).encode(),
               "qpdf-1.0-mingw64.zip": qzip, "qpdf-1.0.sha256": qsums}
        pin.fetch = lambda url: web[url.rsplit("/", 1)[1]]
        out, argv = io.StringIO(), sys.argv
        sys.argv = ["pin", "--yt-dlp", "1.0", "--gallery-dl", "1.0", "--deno", "1.0", "--ffmpeg", "1.0", "--qpdf", "1.0", "--qpdf-key", keyfile] + list(more)
        try:
            with redirect_stdout(out): pin.main()
            return True, out.getvalue()
        except SystemExit as e: return False, str(e)
        finally: sys.argv = argv

    r = run(good, signed); ok("the genuine releases pass, with the genuine hash", r[0] and sha(good) in r[1], r)
    for what, text in (("before the signed part", line(bad) + signed), ("after it", nameless + line(bad)), ("before it, with an empty line", line(bad) + b"\n" + signed),
                       ("in a second part somebody else signed", signed + foreign), ("in a first part somebody else signed", foreign + signed)):
        r = run(bad, text); ok("qpdf: a false hash %s is not taken" % what, not r[0], r)
    r = run(bad, signed.replace(line(good).strip(), line(bad).strip())); ok("qpdf: a false hash inside the signed part breaks the signature", not r[0], r)
    r = run(bad, line(bad)); ok("qpdf: a list without any signature is refused", not r[0], r)
    r = run(good, signed, yexe=evil, ysums=(sha(evil) + "  yt-dlp.exe\n").encode() + sums); ok("yt-dlp: a line added to its list breaks the detached signature", not r[0], r)
    r = run(good, signed, gexe=program("x = 1\nimport os\n")); ok("gallery-dl: a program with other code than the author's release is refused, and the module is named", not r[0] and "gallery_dl" in r[1], r)
    for what, name, p in (("another starter", "starter", program("x = 1\n", text=b"starter c0de")), ("other code in a library", "other", program("x = 1\n", other="y = 3\n")), ("another start script", "pyiboot01_bootstrap", program("x = 1\n", boot="boot = 2\n")),
                          ("other code in Python's own part", "os", program("x = 1\n", os_="o = 2\n")), ("a binary part that is neither its package's nor signed", "fast.pyd", program("x = 1\n", fast=b"other")),
                          ("a program nobody published in it", "evil.exe", program("x = 1\n", extra=[("b", "evil.exe", b"MZ")])), ("a file nobody published in it", "note.txt", program("x = 1\n", extra=[("b", "note.txt", b"n")])),
                          ("a module nobody published in it", "added", program("x = 1\n", extra=[("m", "added", marshal.dumps(compile("z = 1", "z", "exec")))])), ("something after its end", "follows", program("x = 1\n", tail=b"more"))):
        r = run(good, signed, gexe=p); ok("gallery-dl: %s is refused, and named" % what, not r[0] and name in r[1], r)
    keep = pin.signatures; pin.signatures = lambda files: None
    r, r2 = run(good, signed), run(good, signed, more=["--gallery-dl-signatures-checked"]); ok("gallery-dl: where signatures can't be checked it stops, unless somebody says he checked them on Windows", not r[0] and "Get-AuthenticodeSignature" in r[1] and r2[0], (r, r2)); pin.signatures = keep
    r = run(good, signed, gexe=b"not a program"); ok("gallery-dl: a file that is no such program is refused", not r[0], r)

# How old a pin is: from the first newer release that really has the file, with the limit of that engine
pins = 'new Entry { Name = "yt-dlp.exe", Version = "2026.12.12", x\nnew Entry { Name = "deno-x.zip", Version = "2.9.9", x\n'
with tempfile.NamedTemporaryFile("w", suffix=".cs", delete=False) as f: f.write(pins)
now = datetime.datetime(2027, 1, 20, tzinfo=datetime.timezone.utc); day = lambda m, d, y=2027: datetime.datetime(y, m, d, tzinfo=datetime.timezone.utc)
def age(yt, deno, dates):
    pin.SRC = f.name; pin.tags = lambda repo: yt if repo.startswith("yt-dlp") else deno
    pin.published = lambda url: next((d for t, d in dates.items() if "/" + t + "/" in url), None)
    out = io.StringIO()
    with redirect_stdout(out): n = pin.age(now)
    return n, out.getvalue()
r = age(["2026.12.12", "2026.12.06"], ["v2.9.9", "v2.9.9-rc1"], {}); ok("pins: the newest are not old", r[0] == 0 and r[1].count("the newest") == 2, r)
r = age(["2027.01.02", "2026.12.12", "2027.01.15"], ["v2.9.10"], {"2027.01.02": day(1, 2), "2027.01.15": day(1, 15), "v2.9.10": day(1, 1)}); ok("pins: behind for 18 days warns, and doesn't stop", r[0] == 0 and "18 days" in r[1] and "2027.01.15" in r[1], r)
r = age(["2026.12.20", "2026.12.12", "2027.01.15"], ["v2.10.0"], {"2026.12.20": day(12, 20, 2026), "2027.01.15": day(1, 15), "v2.10.0": day(1, 1)}); ok("pins: yt-dlp behind for a month stops the release, counted from the first newer one", r[0] == 1 and "31 days" in r[1], r)
r = age(["2026.12.20", "2026.12.12"], ["v2.9.9"], {}); ok("pins: a tag without the file (nothing published for Windows) counts for nothing", r[0] == 0, r)
os.unlink(f.name)
print("ALL PASSED" if fails == 0 else "%d FAILED" % fails)
sys.exit(fails)
