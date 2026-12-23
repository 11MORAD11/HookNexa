#!/usr/bin/env python3
"""HookNexa's risky file types, generated from one pinned list (scripts/risky-types.txt).

    python3 scripts/risky-types.py check     exit 1 when the app's or the extension's list misses a type of the
                                             pinned file, has one it doesn't name, or differs from the other
    python3 scripts/risky-types.py write     rewrite RiskyFile.ExtPattern / MimePattern (src/HookNexa.cs, UTF-8 BOM
                                             and CRLF kept) and RISKY / RISKY_MIME (extension/background.js)
    python3 scripts/risky-types.py from-chromium <download_file_types.asciipb> <chromium revision>
                                             replace the [chromium] section with the types Chromium treats as dangerous
                                             on Windows in that file (the header names the rule); then write and check
    python3 scripts/risky-types.py check --chromium <download_file_types.asciipb>
                                             also derive the [chromium] section again from the pinned file (its sha256 and
                                             git blob must be the header's); without it, the section is compared with the
                                             hash recorded in the header ("types:"), so a hand edit fails (C-5)

Run from anywhere; only the standard library is used, and nothing is downloaded.
"""
import hashlib
import os
import re
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
DATA = os.path.join(ROOT, "scripts", "risky-types.txt")
CS = os.path.join(ROOT, "src", "HookNexa.cs")
JS = os.path.join(ROOT, "extension", "background.js")
EXT_OK = re.compile(r"^[a-z0-9][a-z0-9-]*$")


def read_data(path=DATA):
    """{'chromium': [...], 'hooknexa': [...], 'mime': [...]} and the header lines"""
    sections, header, cur = {}, [], None
    for line in open(path, encoding="utf-8").read().split("\n"):
        m = re.match(r"^\[(\w+)\]", line)
        if m:
            cur = m.group(1)
            sections[cur] = []
        elif cur is None:
            header.append(line)
        elif line.strip():
            sections[cur].extend(line.split() if cur != "mime" else [line.strip()])
    for k in ("chromium", "hooknexa", "mime"):
        if not sections.get(k):
            sys.exit("risky-types.txt: section [%s] missing or empty" % k)
    for e in sections["chromium"] + sections["hooknexa"]:
        if not EXT_OK.match(e):
            sys.exit("risky-types.txt: not a plain lower-case extension: %r" % e)
    return sections, header


def section_hash(types):
    """sha256 of the [chromium] types, sorted, one per line"""
    return hashlib.sha256(("\n".join(sorted(types)) + "\n").encode("utf-8")).hexdigest()


def blob_sha1(raw):
    return hashlib.sha1(b"blob %d\0" % len(raw) + raw).hexdigest()


def verify_data(path=DATA, chromium=None):
    """problems with the [chromium] section itself (empty: it is the pinned Chromium list)"""
    bad = []
    text = open(path, encoding="utf-8").read()
    s, header = read_data(path)
    types = s["chromium"]
    if types != sorted(set(types)):
        bad.append("[chromium] is not sorted, or names a type twice")
    m = re.search(r"^\[chromium\] (\d+)$", text, re.M)
    if not m or int(m.group(1)) != len(types):
        bad.append("[chromium] says %s types but lists %d" % (m.group(1) if m else "?", len(types)))
    h = re.search(r"^#   types:     sha256 ([0-9a-f]{64}) ", text, re.M)
    if not h:
        bad.append("the header has no 'types:' hash of the [chromium] section")
    elif h.group(1) != section_hash(types):
        bad.append("the [chromium] section differs from what was generated from Chromium's file (hash %s, recorded %s): "
                   "regenerate it with from-chromium, never edit it by hand" % (section_hash(types)[:12], h.group(1)[:12]))
    if chromium:
        raw = open(chromium, "rb").read()
        want = re.search(r"^#   sha256:    ([0-9a-f]{64}) \(git blob ([0-9a-f]{40})\)", text, re.M)
        if not want or want.group(1) != hashlib.sha256(raw).hexdigest() or want.group(2) != blob_sha1(raw):
            bad.append("%s is not the pinned Chromium file (sha256 / git blob differ from the header)" % chromium)
        else:
            derived = sorted(e for e, v in parse_chromium(raw.decode("utf-8")).items() if v > 0)
            if derived != types:
                bad.append("[chromium] differs from the pinned file: missing %s, extra %s" % (sorted(set(derived) - set(types)), sorted(set(types) - set(derived))))
    return bad


def exts(s):
    return sorted(set(s["chromium"]) | set(s["hooknexa"]))


def cs_ext(s):
    return r"\.(" + "|".join(exts(s)) + ")$"


def cs_mime(s):
    return "^application/(" + "|".join(s["mime"]) + r")\b"


def js_risky(s):
    parts, cur = [], ""
    for e in exts(s):
        piece = e + "|"
        if cur and len(cur) + len(piece) > 110:
            parts.append(cur)
            cur = ""
        cur += piece
    parts.append(cur[:-1])
    parts[0] = "\\\\.(" + parts[0]
    parts[-1] += ")$"
    return "const RISKY = new RegExp(" + " +\n  ".join('"' + p + '"' for p in parts) + ', "i");'


def js_mime(s):
    return "const RISKY_MIME = /^application\\/(" + "|".join(m.replace("/", "\\/") for m in s["mime"]) + ")$/i;"


CS_EXT_RX = re.compile(r'(internal const string ExtPattern =\r\n\s*@")[^"\r\n]*(";)')
CS_MIME_RX = re.compile(r'(internal const string MimePattern =\r\n\s*@")[^"\r\n]*(";)')
JS_RISKY_RX = re.compile(r'const RISKY = new RegExp\((?:\s*"[^"]*"\s*\+?)+,\s*"i"\);')
JS_MIME_RX = re.compile(r"const RISKY_MIME = /.*/i;")


def from_cs(text):
    """the app's types and MIME pieces, as written"""
    e = CS_EXT_RX.search(text)
    m = CS_MIME_RX.search(text)
    if not e or not m:
        return None, None
    ev = text[e.end(1):e.end() - 2]
    mv = text[m.end(1):m.end() - 2]
    em = re.match(r"^\\\.\((.*)\)\$$", ev)
    mm = re.match(r"^\^application/\((.*)\)\\b$", mv)
    return (em.group(1).split("|") if em else None), (mm.group(1).split("|") if mm else None)


def from_js(text):
    r = JS_RISKY_RX.search(text)
    m = JS_MIME_RX.search(text)
    if not r or not m:
        return None, None
    joined = "".join(re.findall(r'"([^"]*)"', r.group(0)[:r.group(0).rfind(",")]))
    em = re.match(r"^\\\\\.\((.*)\)\$$", joined)
    mm = re.match(r"^const RISKY_MIME = /\^application\\/\((.*)\)\$/i;$", m.group(0))
    return (em.group(1).split("|") if em else None), ([p.replace("\\/", "/") for p in mm.group(1).split("|")] if mm else None)


def check(quiet=False):
    """a list of problems (empty: both lists name exactly the pinned types)"""
    s, _ = read_data()
    want, bad = exts(s), []
    cs = open(CS, encoding="utf-8-sig", newline="").read()
    js = open(JS, encoding="utf-8", newline="").read()
    for where, (got, mime) in (("src/HookNexa.cs RiskyFile", from_cs(cs)), ("extension/background.js RISKY", from_js(js))):
        if got is None or mime is None:
            bad.append("%s: the list was not found in its expected form" % where)
            continue
        miss = [e for e in s["chromium"] if e not in got]
        if miss:
            bad.append("%s misses %d of Chromium's Windows-dangerous types: %s" % (where, len(miss), " ".join(miss)))
        miss = [e for e in s["hooknexa"] if e not in got]
        if miss:
            bad.append("%s misses HookNexa's own types: %s" % (where, " ".join(miss)))
        more = [e for e in got if e not in want]
        if more:
            bad.append("%s names types risky-types.txt doesn't: %s" % (where, " ".join(more)))
        if sorted(mime) != sorted(s["mime"]):
            bad.append("%s MIME types differ from [mime]: missing %s, extra %s" % (where, sorted(set(s["mime"]) - set(mime)), sorted(set(mime) - set(s["mime"]))))
    return bad


def write():
    s, _ = read_data()
    raw = open(CS, "rb").read()
    if not raw.startswith(b"\xef\xbb\xbf"):
        sys.exit("src/HookNexa.cs: no UTF-8 BOM")
    cs = raw[3:].decode("utf-8")
    cs2, n1 = CS_EXT_RX.subn(lambda m: m.group(1) + cs_ext(s) + m.group(2), cs)
    cs2, n2 = CS_MIME_RX.subn(lambda m: m.group(1) + cs_mime(s) + m.group(2), cs2)
    if n1 != 1 or n2 != 1:
        sys.exit("src/HookNexa.cs: RiskyFile patterns not found once (%d, %d)" % (n1, n2))
    open(CS, "wb").write(b"\xef\xbb\xbf" + cs2.encode("utf-8"))
    js = open(JS, "rb").read().decode("utf-8")
    js2, n1 = JS_RISKY_RX.subn(lambda m: js_risky(s), js)
    js2, n2 = JS_MIME_RX.subn(lambda m: js_mime(s), js2)
    if n1 != 1 or n2 != 1:
        sys.exit("extension/background.js: RISKY / RISKY_MIME not found once (%d, %d)" % (n1, n2))
    open(JS, "wb").write(js2.encode("utf-8"))
    print("wrote %d types and %d MIME pieces into both lists" % (len(exts(s)), len(s["mime"])))


def parse_chromium(text):
    """{extension: danger level on Windows} by gen_file_type_proto.py's rule (0 not dangerous, 1 on gesture, 2 dangerous)"""
    t = re.sub(r"#[^\n]*", "", text)
    levels = {"NOT_DANGEROUS": 0, "ALLOW_ON_USER_GESTURE": 1, "DANGEROUS": 2}

    def blocks(src, name):
        out = []
        for m in re.finditer(r"\b" + name + r"\s*\{", src):
            j, depth = m.end(), 1
            while depth:
                depth += {"{": 1, "}": -1}.get(src[j], 0)
                j += 1
            out.append(src[m.end():j - 1])
        return out

    def level(block):
        m = re.search(r"danger_level:\s*(\w+)", block)
        return levels[m.group(1)] if m else 0   # proto default: NOT_DANGEROUS

    default = level(blocks(t, "default_file_type")[0])
    out = {}
    for b in blocks(t, "file_types"):
        ext = re.search(r'extension:\s*"([^"]*)"', b).group(1)
        match = None
        for ps in blocks(b, "platform_settings"):
            p = re.search(r"platform:\s*(\w+)", ps)
            p = p.group(1) if p else "PLATFORM_TYPE_ANY"
            if p == "PLATFORM_TYPE_WINDOWS" or (p == "PLATFORM_TYPE_ANY" and match is None):
                match = level(ps)
        if ext in out:
            sys.exit("Chromium's file lists %s twice" % ext)
        out[ext] = default if match is None else match
    return out


def from_chromium(path, revision):
    raw = open(path, "rb").read()
    levels = parse_chromium(raw.decode("utf-8"))
    danger = sorted(e for e, v in levels.items() if v > 0)
    blob = blob_sha1(raw)
    s, header = read_data()
    vid = re.search(r"^version_id:\s*(\d+)", raw.decode("utf-8"), re.M)
    text = "\n".join(header)
    text, n = re.subn(r"(#   revision:  chromium/chromium )\S+, version_id \d+",
                      lambda m: m.group(1) + revision + ", version_id " + (vid.group(1) if vid else "?"), text)
    if n != 1:
        sys.exit("risky-types.txt: the revision line was not found")
    text = re.sub(r"(#   sha256:    )[0-9a-f]{64} \(git blob [0-9a-f]{40}\)",
                  lambda m: m.group(1) + hashlib.sha256(raw).hexdigest() + " (git blob " + blob + ")", text)
    types_line = "#   types:     sha256 " + section_hash(danger) + " of the types below (sorted, one per line; check compares it)"
    if re.search(r"^#   types:     .*$", text, re.M):
        text = re.sub(r"^#   types:     .*$", lambda m: types_line, text, flags=re.M)
    else:
        text = re.sub(r"(^#   sha256:    .*$)", lambda m: m.group(1) + "\n" + types_line, text, count=1, flags=re.M)
    lines, cur = [], ""
    for e in danger:
        if cur and len(cur) + 1 + len(e) > 118:
            lines.append(cur)
            cur = e
        else:
            cur = (cur + " " + e) if cur else e
    lines.append(cur)
    rest = open(DATA, encoding="utf-8").read()
    rest = rest[rest.index("\n[hooknexa]"):]
    open(DATA, "w", encoding="utf-8", newline="\n").write(text + "\n[chromium] %d\n" % len(danger) + "\n".join(lines) + "\n" + rest)
    print("%d of %d types are dangerous on Windows; the [chromium] section and header now name %s" % (len(danger), len(levels), revision))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "check"
    if cmd == "check":
        chromium = sys.argv[3] if len(sys.argv) == 4 and sys.argv[2] == "--chromium" else None
        problems = check() + verify_data(chromium=chromium)
        for p in problems:
            print("FAIL " + p)
        if not problems:
            s, _ = read_data()
            print("PASS both risky lists name the %d pinned Chromium types and HookNexa's %d own (%d MIME pieces)" % (len(s["chromium"]), len(s["hooknexa"]), len(s["mime"])))
        sys.exit(1 if problems else 0)
    elif cmd == "write":
        write()
    elif cmd == "from-chromium" and len(sys.argv) == 4:
        from_chromium(sys.argv[2], sys.argv[3])
    else:
        sys.exit(__doc__)
