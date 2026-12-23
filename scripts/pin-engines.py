#!/usr/bin/env python3
"""Pin new engine releases in src/HookNexa.cs (class Pins).

HookNexa installs yt-dlp, gallery-dl, Deno, FFmpeg and qpdf only at the versions and SHA-256 sums written in its source,
and at every start replaces an installed engine file that differs. Newer engines reach users only through a new
HookNexa release. To move to newer releases, run this from the repository root, review the diff, build, run the
tests, and open a pull request:

    python3.14 scripts/pin-engines.py --yt-dlp 2026.12.12 --gallery-dl 2026.12.05 --deno 2.9.10 --ffmpeg 9.1 --qpdf 12.4.4 \
        --qpdf-key path/to/ejb.asc --write

How old the pins are, compared with what each project offers today (the release workflow asks this too):

    python scripts/pin-engines.py --age

What is checked before anything is written:
  - every file is downloaded from its GitHub release and hashed here;
  - yt-dlp: its SHA2-256SUMS must carry a good GPG signature (SHA2-256SUMS.sig) by yt-dlp's signing key
    (fingerprint below, key taken from the yt-dlp repository), and must list the same SHA-256 for yt-dlp.exe;
  - gallery-dl: since 1.32 its releases on GitHub carry no programs any more; the author's signed ones are on Codeberg only. The
    author's own workflow publishes a Windows program every day at github.com/gdl-org/builds (his README names it), not signed.
    Its gallery_dl code is compared, module by module, with the release of the same version that the author uploads to PyPI. (Not
    with the tags on GitHub: they are signed by him, but since the move they hold the version number, not the new code.)
    The rest of the program too: PyInstaller's starter with run.exe in PyInstaller's own package, the start scripts, the libraries' and
    Python's code with PyPI's packages and CPython's source as they were at the minute of the build (needs uv and git), and the binary
    parts with the same packages; those that aren't in them must be signed by Python or Microsoft, which only Windows can check.
    Take the build of the day after a release, and rather one that has been out for a week or two: the libraries packed with it
    are whatever was newest that day. The comparison needs the Python the program was made with (3.14 today); with another one
    the script stops, unless --skip-gallery-dl-code is given (then only the pinned hash protects users: say so in the pull request);
  - Deno: its .sha256sum beside the zip must match;
  - FFmpeg (Gyan's full shared build, mirrored on GitHub): its .sha256 beside the zip must match when present;
  - qpdf (table Pins.OnDemand: downloaded only when the user merges PDFs): its .sha256 list must carry a good clear-text
    signature by its author's key (fingerprint below, as qpdf's README names it), and the signed part of it must list the same
    SHA-256 for the MinGW zip (a line outside that part counts for nothing). The key: https://q.ql.org/pubkey.asc, or debian/upstream/signing-key.asc in Debian's and Ubuntu's qpdf source.
The SHA-256 of every file that ends up in HookNexa's engine folder (the exe, or the files inside a zip) is pinned too.
"""
import argparse
import datetime
import email.utils
import hashlib
import importlib.util
import io
import json
import marshal
import os
import re
import struct
import subprocess
import sys
import tempfile
import types
import urllib.error
import urllib.request
import zipfile
import zlib

SRC = "src/HookNexa.cs"
YTDLP_KEY_URL = "https://raw.githubusercontent.com/yt-dlp/yt-dlp/master/public.key"
YTDLP_FPR = "AC0CBBE6848D6A873464AF4E57CF65933B5A7581"
QPDF_FPR = "C2C96B10011FE009E6D1DF828A75D10998012C7E"
QPDF_FILES = ["qpdf.exe", "qpdf30.dll", "libgcc_s_seh-1.dll", "libstdc++-6.dll", "libwinpthread-1.dll"]


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "HookNexa-pin-engines"})
    with urllib.request.urlopen(req, timeout=600) as r:
        return r.read()


def sha(b):
    return hashlib.sha256(b).hexdigest()


def gpg_verify(key, fpr, sig, data, what):
    """The bytes that a good signature by exactly this key covers - the only ones a hash may be read from. data: what a
    detached signature is for; None: sig is a clear-text signed file, where lines outside the signed part are anybody's."""
    with tempfile.TemporaryDirectory() as home:
        env = dict(os.environ, GNUPGHOME=home)
        subprocess.run(["gpg", "--batch", "--quiet", "--import"], input=key, env=env, check=True, capture_output=True)
        sp, dp, out = os.path.join(home, "s.sig"), os.path.join(home, "d.bin"), os.path.join(home, "signed.txt")
        open(sp, "wb").write(sig)
        if data is not None:
            open(dp, "wb").write(data)
        r = subprocess.run(["gpg", "--batch", "--status-fd", "1"] + (["--verify", sp, dp] if data is not None else ["--output", out, "--decrypt", sp]), env=env, capture_output=True, text=True)
        said = re.findall(r"^\[GNUPG:\] (VALIDSIG [0-9A-F]{40}|BADSIG|ERRSIG|EXPSIG|EXPKEYSIG|REVKEYSIG)", r.stdout, re.M)
        if r.returncode != 0 or said != ["VALIDSIG " + fpr]:   # one signature, a good one, his: nothing else in the file is signed by anybody
            sys.exit("STOP: %s: no good signature by %s\n%s" % (what, fpr, r.stdout + r.stderr))
        print("  signature good (%s)" % fpr)
        return data if data is not None else open(out, "rb").read()


def listed_hash(text, name):
    """the one SHA-256 the signed text lists for this file; None: not listed, or listed twice with different ones"""
    found = set(re.findall(r"^([0-9a-f]{64})\s+\*?%s\s*$" % re.escape(name), text.decode(), re.M))
    return found.pop() if len(found) == 1 else None


def inner(zip_bytes, names):
    """name -> sha256 of the files HookNexa takes from the zip (by file name, as Setup.Unzip does)."""
    out = {}
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as z:
        for i in z.infolist():
            n = i.filename.split("/")[-1]
            if n in names or (names == "*bin" and "/bin/" in i.filename and (n.endswith(".dll") or n in ("ffmpeg.exe", "ffprobe.exe"))):
                out[n] = sha(z.read(i.filename))
    return out


def parts(exe):
    """what a program made by PyInstaller carries: (where its archive starts, [(kind, name, bytes)])"""
    at = exe.rfind(b"MEI\014\013\012\013\016")
    if at < 0:
        sys.exit("STOP: gallery-dl: not a program made by PyInstaller")
    size, toc, toclen = struct.unpack("!III", exe[at + 8:at + 20])
    start = at + 88 - size
    pos, out = start + toc, []
    while pos < start + toc + toclen:
        step, off, packed, _, squeezed, kind = struct.unpack("!IIIIBc", exe[pos:pos + 18])
        data = exe[start + off:start + off + packed]
        out.append((kind.decode(), exe[pos + 18:pos + step].rstrip(b"\0").decode(), zlib.decompress(data) if squeezed else data))
        pos += step
    if len(exe) != at + 88:
        sys.exit("STOP: gallery-dl: something follows the program's archive (a signature? then check that instead)")
    return start, out


def frozen_modules(exe):
    """name -> compiled code (marshal bytes) of the Python modules inside a program PyInstaller made; None: made with another Python"""
    pyz = next((d for k, _, d in parts(exe)[1] if k in "zZ"), None)
    if not pyz or pyz[:4] != b"PYZ\0":
        sys.exit("STOP: gallery-dl: no Python modules found in the program")
    if pyz[4:8] != importlib.util.MAGIC_NUMBER:
        return None   # another Python: its code can't be read here
    toc = dict(marshal.loads(pyz[struct.unpack("!I", pyz[8:12])[0]:]))
    return {n: zlib.decompress(pyz[o:o + ln]) for n, (_, o, ln) in toc.items()}


def shape(c):
    """what a compiled module does, without the folder it was compiled in"""
    def const(k):
        return shape(k) if isinstance(k, types.CodeType) else ("set", sorted(map(repr, k))) if isinstance(k, frozenset) else repr(k)
    return c.co_code, c.co_names, c.co_varnames, c.co_firstlineno, [const(k) for k in c.co_consts]


def check_gallery_code(exe, reviewed):
    """returns the release's version. The daily program holds exactly the code of the release it names, as its author uploaded it to PyPI"""
    mods = frozen_modules(exe)
    if mods is None:
        sys.exit("STOP: gallery-dl was made with another Python than this one: run this script with that version, or give --skip-gallery-dl-code")
    said = [k for k in marshal.loads(mods["gallery_dl.version"]).co_consts if isinstance(k, str) and re.match(r"\d+\.\d+", k)]
    version = said[0].split(":")[0]
    info = json.loads(fetch("https://pypi.org/pypi/gallery-dl/%s/json" % version))
    wheel = next(u for u in info["urls"] if u["filename"].endswith(".whl"))
    data = fetch(wheel["url"])
    if sha(data) != wheel["digests"]["sha256"]:
        sys.exit("STOP: gallery-dl: PyPI's file is not the one PyPI lists")
    same, other, seen = 0, [], set()
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for n in z.namelist():
            if not n.startswith("gallery_dl/") or not n.endswith(".py"):
                continue
            m = n[:-3].replace("/", ".").removesuffix(".__init__")
            seen.add(m)
            if m in ("gallery_dl.__main__", "gallery_dl.version"):   # the start script; the day is written into the version
                continue
            if m in mods and shape(marshal.loads(mods[m])) == shape(compile(z.read(n), n, "exec", dont_inherit=True)):
                same += 1
            else:
                other.append(m)
    other += [m for m in mods if m.split(".")[0] == "gallery_dl" and m not in seen]
    print("  %s: %d modules are the code of release %s on PyPI%s" % (said[0], same, version, "; different: " + ", ".join(other) if other else ""))
    if not same or [m for m in other if m not in reviewed]:
        sys.exit("STOP: gallery-dl: code that isn't the release's (%s). Take the build of the day after a release, or read the difference and name the module with --gallery-dl-reviewed" % ", ".join(other))
    return version


# ---- the rest of that program (audit r13): PyInstaller's starter, the libraries' code, the binary parts. Everything in it is compared with
# something its makers publish, or carries its maker's signature, or is named as not compared.
def uv_install(target, when, *what):
    """path -> bytes of what PyPI had at that moment, for the program's Python on Windows; nothing of it is run"""
    subprocess.run(["uv", "pip", "install", "--quiet", "--target", target, "--python-platform", "windows", "--python-version", "%d.%d" % sys.version_info[:2],
                    "--only-binary", ":all:", "--exclude-newer", when.strftime("%Y-%m-%dT%H:%M:%SZ")] + list(what), check=True)
    out = {}
    for folder, _, names in os.walk(target):
        for n in names:
            with open(os.path.join(folder, n), "rb") as f:
                out[os.path.relpath(os.path.join(folder, n), target).replace(os.sep, "/")] = f.read()
    return out


def libraries(version, when):
    with tempfile.TemporaryDirectory() as d:
        return uv_install(d, when, "gallery-dl==" + version, "requests", "PySocks", "yt-dlp[default]", "pyyaml", "truststore")


def pyinstaller(when):
    with tempfile.TemporaryDirectory() as d:
        return uv_install(d, when, "pyinstaller")


def standard_library(version):
    with tempfile.TemporaryDirectory() as d:
        subprocess.run(["git", "clone", "--quiet", "--depth", "1", "--branch", "v" + version, "https://github.com/python/cpython", d + "/c"], check=True, capture_output=True)
        out = {}
        for folder, _, names in os.walk(d + "/c/Lib"):
            for n in names:
                if n.endswith(".py"):
                    with open(os.path.join(folder, n), "rb") as f:
                        out[os.path.relpath(os.path.join(folder, n), d + "/c/Lib").replace(os.sep, "/")] = f.read()
        return out


def starter(exe):
    """a Windows program's (headers, sections) without what differs from build to build: the build time, the check sum, the icon
    and version (.rsrc), and the sizes and places that follow from the icon's size"""
    pe = struct.unpack("<I", exe[60:64])[0]
    if exe[:2] != b"MZ" or exe[pe:pe + 4] != b"PE\0\0" or struct.unpack("<H", exe[pe + 24:pe + 26])[0] != 0x20B:
        sys.exit("STOP: gallery-dl: not a 64-bit Windows program")
    count, optional = struct.unpack("<H", exe[pe + 6:pe + 8])[0], struct.unpack("<H", exe[pe + 20:pe + 22])[0]
    head, table = bytearray(exe[:pe + 24 + optional]), pe + 24 + optional
    debug, length = struct.unpack("<II", exe[pe + 136 + 6 * 8:pe + 136 + 7 * 8])   # the linker's notes, which carry the build time again
    for at, size in ((pe + 6, 2), (pe + 8, 4), (pe + 32, 4), (pe + 80, 4), (pe + 88, 4), (pe + 136 + 2 * 8, 8), (pe + 136 + 5 * 8, 8)):   # number of sections (they are compared), time, size of data, size of image, check sum, .rsrc, .reloc
        head[at:at + size] = bytes(size)
    sections = []
    for i in range(count):
        h = exe[table + 40 * i:table + 40 * i + 40]
        name, (virtual, place, size, at) = h[:8].rstrip(b"\0").decode("latin-1"), struct.unpack("<IIII", h[8:24])
        body = bytearray(exe[at:at + size])
        for e in range(debug, debug + length, 28):
            if place <= e and e + 28 <= place + size:
                body[e - place + 4:e - place + 8] = bytes(4)
        if name != ".rsrc":
            sections.append((name, None if name == ".reloc" else place, virtual, h[36:40], sha(bytes(body))))
        end = at + size
    return bytes(head), sections, end


SIGNERS = ("O=Python Software Foundation,", "O=Microsoft Corporation,")


def signatures(files):
    """name -> who signed it, by Windows' own word; None: this isn't Windows"""
    if os.name != "nt":
        return None
    with tempfile.TemporaryDirectory() as d:
        for n, b in files.items():
            with open(os.path.join(d, n.replace("\\", "_")), "wb") as f:
                f.write(b)
        out = subprocess.run(["powershell", "-NoProfile", "-Command", "Get-ChildItem -LiteralPath $env:HN_PARTS | Get-AuthenticodeSignature | ForEach-Object { '{0}|{1}|{2}' -f (Split-Path $_.Path -Leaf), $_.Status, $_.SignerCertificate.Subject }"],
                             env=dict(os.environ, HN_PARTS=d), check=True, capture_output=True, text=True).stdout
        return {ln.split("|")[0]: ln.split("|", 2)[2] if ln.split("|")[1] == "Valid" else "" for ln in out.splitlines() if ln.count("|") >= 2}


def check_gallery_program(exe, version, reviewed, signed_by_hand):
    start, inside = parts(exe)
    pe = struct.unpack("<I", exe[60:64])[0]
    built = datetime.datetime.fromtimestamp(struct.unpack("<I", exe[pe + 8:pe + 12])[0], datetime.timezone.utc)
    maker = pyinstaller(built)
    bad = []

    run = maker["PyInstaller/bootloader/Windows-64bit-intel/run.exe"]
    (h1, s1, end), (h2, s2, _) = starter(exe), starter(run)
    if h1 != h2 or s1 != s2 or end != start:
        bad.append("the starter (not PyInstaller's run.exe with another icon)")

    python = next((d for k, n, d in inside if n.lower() == "python%d%d.dll" % sys.version_info[:2]), b"")
    found = re.search(rb"%d\.%d\.\d+" % sys.version_info[:2], python) or re.search(rb"%d\.%d\.\d+" % sys.version_info[:2], python.replace(b"\0", b""))
    if not found:
        sys.exit("STOP: gallery-dl: which Python it carries can't be read")
    site, lib = libraries(version, built), standard_library(found.group(0).decode())
    source = {}
    for tree in (site, lib):
        for path, text in tree.items():
            if path.endswith(".py"):
                source.setdefault(path[:-3].replace("/", ".").removesuffix(".__init__"), []).append(text)
    for path, text in maker.items():   # what PyInstaller itself puts in: its loader and its start scripts
        if path.endswith(".py") and ("/loader/" in path or "/rthooks/" in path):
            source.setdefault(path[:-3].rsplit("/", 1)[1], []).append(text)
    source.setdefault("__main__", []).append(site.get("gallery_dl/__main__.py", b""))

    def same(name, code):
        return any(shape(marshal.loads(code)) == shape(compile(t, name, "exec", dont_inherit=True)) for t in source.get(name, []))
    code = {n: c for n, c in frozen_modules(exe).items() if n.split(".")[0] != "gallery_dl"}   # (that one: check_gallery_code)
    code.update({n: d for k, n, d in inside if k in "msM"})
    base = next((d for k, n, d in inside if n == "base_library.zip"), None)
    if base:
        with zipfile.ZipFile(io.BytesIO(base)) as z:
            for n in z.namelist():
                name = n.removesuffix(".pyc").replace("/", ".").removesuffix(".__init__")
                code["base_library.zip: " + name] = z.read(n)[16:]
    other = [n for n in code if not same(n.split(": ")[-1], code[n])]
    bad += [n for n in other if n not in reviewed]

    wheel, left, plain = 0, {}, []
    for kind, name, data in inside:
        path = name.replace("\\", "/")
        if kind in "msMzZo" or name == "base_library.zip":
            continue   # code: above; "o": an option of the starter, printed below
        if site.get(path) == data:
            wheel += 1
        elif path.endswith((".dll", ".pyd", ".exe")):
            left[name] = data
        elif re.search(r"\.dist-info/(INSTALLER|RECORD|REQUESTED|direct_url\.json)$", path):
            plain.append(name)
        else:
            bad.append(name)
    print("  starter: PyInstaller's run.exe (icon and build time apart); built %s UTC" % built.strftime("%Y-%m-%d %H:%M"))
    print("  %d more code modules compared with PyPI, CPython %s and PyInstaller; different: %s" % (len(code), found.group(0).decode(), ", ".join(other) or "none"))
    print("  %d files are those of the PyPI packages; %d binary parts are not and must be signed; not compared: %s" % (wheel, len(left), ", ".join(plain) or "none"))
    print("  the starter's options: %s" % (", ".join(n for k, n, _ in inside if k == "o") or "none"))
    who = signatures(left)
    if who is None:
        print("  signatures: only Windows can check them. " + ("Checked there by hand, you say: name the result in the pull request" if signed_by_hand else ""))
        if not signed_by_hand:
            bad += [n + " (signature not checked: run this on Windows, or check these there with Get-AuthenticodeSignature and give --gallery-dl-signatures-checked)" for n in sorted(left)[:1]]
    else:
        unsigned = [n for n in left if not any(s in who.get(n.replace("\\", "_"), "") + "," for s in SIGNERS)]
        print("  signatures: %d good ones by Python or Microsoft" % (len(left) - len(unsigned)))
        bad += unsigned
    if bad:
        sys.exit("STOP: gallery-dl: not what its makers publish: %s. Read the difference; a module can be named with --gallery-dl-reviewed" % ", ".join(bad[:20]))


# ---- how old are the pins? No GitHub API (it refuses shared addresses after 60 questions an hour): git's list of versions and
# the date GitHub gives with a file. A pin is behind from the day the first newer release came out.
# name: where its versions are listed, the version's form, the file that shows a version was really published, the weeks allowed.
# yt-dlp and gallery-dl follow the sites, which change every few weeks; the others hardly matter for that.
UPSTREAM = {
    "yt-dlp.exe": ("yt-dlp/yt-dlp", r"\d{4}\.\d{2}\.\d{2}", "https://github.com/yt-dlp/yt-dlp/releases/download/%s/yt-dlp.exe", 3),
    "gallery-dl.exe": ("gdl-org/builds", r"\d{4}\.\d{2}\.\d{2}", "https://github.com/gdl-org/builds/releases/download/%s/gallery-dl_windows.exe", 5),
    "deno": ("denoland/deno", r"v\d+\.\d+\.\d+", "https://github.com/denoland/deno/releases/download/%s/deno-x86_64-pc-windows-msvc.zip", 10),
    "ffmpeg": ("GyanD/codexffmpeg", r"\d+\.\d+(?:\.\d+)?", "https://github.com/GyanD/codexffmpeg/releases/download/%s/ffmpeg-%s-full_build-shared.zip", 26),
    "qpdf": ("qpdf/qpdf", r"v\d+\.\d+\.\d+", "https://github.com/qpdf/qpdf/releases/download/%s/qpdf-%s-mingw64.zip", 26),
}


def tags(repo):
    out = subprocess.run(["git", "ls-remote", "--tags", "--refs", "https://github.com/" + repo], check=True, capture_output=True, text=True).stdout
    return [ln.split("refs/tags/")[1] for ln in out.splitlines() if "refs/tags/" in ln]


def published(url):
    """the day a release's file came out; None: that version has no such file"""
    try:
        with urllib.request.urlopen(urllib.request.Request(url, method="HEAD", headers={"User-Agent": "HookNexa-pin-engines"}), timeout=60) as r:
            return email.utils.parsedate_to_datetime(r.headers["Last-Modified"])
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


def age(now=None):
    """prints a line for each pin; returns how many are older than allowed"""
    now = now or datetime.datetime.now(datetime.timezone.utc)
    with open(SRC, encoding="utf-8-sig") as f:
        pins = re.findall(r'new Entry \{ Name = "([^"]+)", Version = "([^"]+)"', f.read())
    old = 0
    for name, version in pins:
        repo, form, file, weeks = next(UPSTREAM[k] for k in UPSTREAM if name.startswith(k))
        num = lambda t: [int(n) for n in re.findall(r"\d+", t)]
        newer = sorted((t for t in tags(repo) if re.fullmatch(form, t) and num(t) > num(version)), key=num)
        since, first = None, None
        for t in newer:   # the oldest newer one that has the file
            since = published(file.replace("%s", t, 1).replace("%s", t.lstrip("v")))
            if since:
                first = t
                break
        behind = (now - since).days if since else 0
        late = behind > weeks * 7
        old += late
        line = "%s %s: %s" % (name, version, "the newest" if not first else "%s came out %d days ago; the newest is %s (allowed: %d weeks)" % (first, behind, newer[-1], weeks))
        gh = os.environ.get("GITHUB_ACTIONS") == "true"
        print(("::error::" if late else "::warning::") + line if gh and first else ("OLD   " if late else "behind " if first else "ok    ") + line)
    if old:
        print("%d engine pin(s) too old: run scripts/pin-engines.py for new ones, test, then release." % old)
    return old


def main():
    if sys.argv[1:] == ["--age"]:
        sys.exit(1 if age() else 0)
    p = argparse.ArgumentParser()
    p.add_argument("--yt-dlp", required=True)
    p.add_argument("--gallery-dl", required=True, help="the day of its build, e.g. 2026.12.05")
    p.add_argument("--deno", required=True)
    p.add_argument("--ffmpeg", required=True)
    p.add_argument("--qpdf", required=True)
    p.add_argument("--qpdf-key", required=True, help="qpdf author's public key (armored), fingerprint " + QPDF_FPR)
    p.add_argument("--gallery-dl-reviewed", default="", help="modules whose difference from the PyPI release somebody has read (comma-separated)")
    p.add_argument("--gallery-dl-signatures-checked", action="store_true", help="not on Windows: you checked the signed parts there yourself")
    p.add_argument("--skip-gallery-dl-code", action="store_true")
    p.add_argument("--write", action="store_true", help="rewrite the Pins table in " + SRC)
    a = p.parse_args()

    rows = []

    # yt-dlp: signed checksum list
    base = "https://github.com/yt-dlp/yt-dlp/releases/download/%s/" % a.yt_dlp
    print("yt-dlp", a.yt_dlp)
    exe = fetch(base + "yt-dlp.exe")
    signed = gpg_verify(fetch(YTDLP_KEY_URL), YTDLP_FPR, fetch(base + "SHA2-256SUMS.sig"), fetch(base + "SHA2-256SUMS"), "yt-dlp SHA2-256SUMS")
    if listed_hash(signed, "yt-dlp.exe") != sha(exe):
        sys.exit("STOP: yt-dlp.exe is not the file its signed SHA2-256SUMS lists")
    rows.append(("yt-dlp.exe", a.yt_dlp, base + "yt-dlp.exe", sha(exe), len(exe), {"yt-dlp.exe": sha(exe)}))

    # gallery-dl: its project's build of one day
    url = "https://github.com/gdl-org/builds/releases/download/%s/gallery-dl_windows.exe" % a.gallery_dl
    print("gallery-dl", a.gallery_dl)
    exe = fetch(url)
    if a.skip_gallery_dl_code:
        print("  code NOT compared (--skip-gallery-dl-code): say so in the pull request")
    else:
        named = a.gallery_dl_reviewed.split(",")
        check_gallery_program(exe, check_gallery_code(exe, named), named, a.gallery_dl_signatures_checked)
    rows.append(("gallery-dl.exe", a.gallery_dl, url, sha(exe), len(exe), {"gallery-dl.exe": sha(exe)}))

    # Deno
    base = "https://github.com/denoland/deno/releases/download/v%s/" % a.deno
    name = "deno-x86_64-pc-windows-msvc.zip"
    print("deno", a.deno)
    z = fetch(base + name)
    found = re.search(r"\b([0-9A-Fa-f]{64})\b", fetch(base + name + ".sha256sum").decode())   # "Hash : …" (PowerShell's Get-FileHash form)
    want = found.group(1).lower() if found else ""
    if want != sha(z):
        sys.exit("STOP: %s does not match its .sha256sum" % name)
    rows.append((name, a.deno, base + name, sha(z), len(z), inner(z, ["deno.exe"])))

    # FFmpeg (Gyan's full shared build, versioned, mirrored on GitHub)
    base = "https://github.com/GyanD/codexffmpeg/releases/download/%s/" % a.ffmpeg
    name = "ffmpeg-%s-full_build-shared.zip" % a.ffmpeg
    print("ffmpeg", a.ffmpeg)
    z = fetch(base + name)
    try:
        want = fetch(base + name + ".sha256").decode().split()[0].lower()
        if want != sha(z):
            sys.exit("STOP: %s does not match its .sha256" % name)
    except urllib.error.HTTPError:
        print("  (no .sha256 published beside it: the hash here is the pin)")
    files = inner(z, "*bin")
    if "ffmpeg.exe" not in files or "ffprobe.exe" not in files:
        sys.exit("STOP: %s has no bin/ffmpeg.exe and bin/ffprobe.exe" % name)
    order = ["ffmpeg.exe", "ffprobe.exe"] + sorted(k for k in files if k.endswith(".dll"))
    rows.append((name, a.ffmpeg, base + name, sha(z), len(z), {k: files[k] for k in order}))

    # qpdf (MinGW build: needs no Visual C++ runtime), its own table
    base = "https://github.com/qpdf/qpdf/releases/download/v%s/" % a.qpdf
    name = "qpdf-%s-mingw64.zip" % a.qpdf
    print("qpdf", a.qpdf)
    z = fetch(base + name)
    signed = gpg_verify(open(a.qpdf_key, "rb").read(), QPDF_FPR, fetch(base + "qpdf-%s.sha256" % a.qpdf), None, "qpdf-%s.sha256" % a.qpdf)
    if listed_hash(signed, name) != sha(z):
        sys.exit("STOP: %s is not the file its signed checksum list names" % name)
    files = inner(z, QPDF_FILES)
    if sorted(files) != sorted(QPDF_FILES):
        sys.exit("STOP: %s doesn't hold exactly these files any more: %s (check what qpdf.exe needs)" % (name, ", ".join(QPDF_FILES)))
    demand = [(name, a.qpdf, base + name, sha(z), len(z), {k: files[k] for k in QPDF_FILES})]

    tables = [("All", table_of(rows)), ("OnDemand", table_of(demand))]
    for _, t in tables:
        print()
        print(t.replace("\r\n", "\n"))

    if a.write:
        with open(SRC, encoding="utf-8-sig", newline="") as f:
            s = f.read()
        for which, t in tables:
            head = "    public static readonly Entry[] %s =\r\n    {\r\n" % which
            start = s.index(head) + len(head)
            end = s.index("    };\r\n", start)
            s = s[:start] + t + s[end:]
        with open(SRC, "w", encoding="utf-8-sig", newline="") as f:
            f.write(s)
        print("written to", SRC)


def table_of(rows):
    out = []
    for n, v, u, h, size, fs in rows:
        lst = ",\r\n                                    ".join('"%s=%s"' % (k, fs[k]) for k in fs)
        out.append('        new Entry { Name = "%s", Version = "%s", Url = "%s",\r\n'
                   '                    Sha256 = "%s", Bytes = %d,\r\n'
                   '                    Files = new[] { %s } },\r\n' % (n, v, u, h, size, lst))
    return "".join(out)


if __name__ == "__main__":
    main()
