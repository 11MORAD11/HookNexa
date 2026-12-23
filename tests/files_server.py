# A local web server for the ordinary-file downloader tests (tests/files_test.py). No internet needed.
#   /file/<name>?key=K&size=N&...   a file of N deterministic bytes; the query says how the server behaves:
#     ranges=0        no byte ranges (always the whole file, 200)
#     rate=B          each connection sends at most B bytes per second (a real server's per-connection limit)
#     drop=B,drops=N  the first N answers close the connection after B bytes
#     stall=B,stalls=N the first N answers stop sending after B bytes (the connection stays open, silent)
#     change=N        from request N on, the file is another version (other bytes, other ETag / Last-Modified)
#     newsize=B       ... and that version has B bytes
#     etag=0, lm=0    no ETag / no Last-Modified header
#     maxconn=N       more than N connections at once get 503
#     busyfor=S       every answer is 503 until S seconds after the first request (a busy server)
#     wholeafter=N    from request N on, Range is ignored (200 + the whole file)
#     nolen=1         no Content-Length (the end of the connection is the end of the file); implies ranges=0
#     slow=S,slows=A-B answers number A to B wait S seconds before their headers (a slow server under load)
#     short=B,shorts=N the first N answers promise the full length but end B bytes early
#     cd=...          the Content-Disposition header (as given); ct=... the Content-Type
#     status=N        answer with this HTTP status and nothing else
#     cookie=V        answers 403 unless the request carries the cookie "sid=V"; referer=V the same for Referer
#   /r/<n>/<rest>   n redirects (302), then /<rest>
#   /x/<rest>       a redirect to localhost:<port>/<rest> (another host)
#   /m/<rest>       a redirect to /<rest>&mirror=a or b, by turns (mirrors with their own ETags)
#   /flip?key=K     from now on the file under K is the other version (as change=)
#   /page.html      an HTML page; /stats?key=K the server's counters for K (JSON); /reset clears them
import time, hashlib, http.server, json, random, socketserver, sys, threading, time, urllib.parse
from email.utils import formatdate

_lock = threading.RLock()
_stats = {}
_data = {}
_flipped = set()

def flip(key):
    with _lock: _flipped.add(key)

def data(seed, size):
    k = (seed, size)
    with _lock:
        if k not in _data:
            _data[k] = random.Random(seed).randbytes(size)
        return _data[k]

def sha256(b): return hashlib.sha256(b).hexdigest()

def stats(key):
    with _lock:
        return _stats.setdefault(key, {"requests": 0, "ranged": 0, "now": 0, "max": 0, "bytes": 0, "refused": 0,
                                       "ranges": [], "cookies": [], "referers": [], "agents": []})

class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass

    def do_GET(self):
        u = urllib.parse.urlsplit(self.path)
        q = {k: v[-1] for k, v in urllib.parse.parse_qs(u.query, keep_blank_values=True).items()}
        p = u.path
        if p.startswith("/r/"):
            parts = p.split("/", 3)
            n = int(parts[2]); rest = "/" + parts[3]
            loc = ("/r/%d/%s" % (n - 1, parts[3]) if n > 1 else rest) + ("?" + u.query if u.query else "")
            return self.plain(302, b"", {"Location": loc})
        if p.startswith("/x/"):   # to another host (localhost instead of 127.0.0.1): cookies must not follow
            return self.plain(302, b"", {"Location": "http://localhost:%d/%s%s" % (self.server.server_address[1], p[3:], "?" + u.query if u.query else "")})
        if p.startswith("/m/"):   # a mirror picker: each visit sends you to the next mirror (a and b give other ETags)
            with _lock:
                st = stats("mirrors:" + q.get("key", "")); st["requests"] += 1; m = "ab"[st["requests"] % 2]
            return self.plain(302, b"", {"Location": "/" + p[3:] + "?" + u.query + "&mirror=" + m})
        if p == "/stats":
            return self.plain(200, json.dumps(stats(q.get("key", ""))).encode(), {"Content-Type": "application/json"})
        if p == "/flip":   # from now on, the file under this key is the other version
            with _lock: _flipped.add(q.get("key", ""))
            return self.plain(200, b"ok")
        if p == "/reset":
            with _lock: _stats.clear()
            return self.plain(200, b"ok")
        if p == "/page.html":
            return self.plain(200, b"<!doctype html><title>A page</title><p>Hello</p>", {"Content-Type": "text/html; charset=utf-8"})
        if p.startswith("/file/"):
            return self.file(q)
        return self.plain(404, b"not found")

    def plain(self, code, body, headers=None):
        self.send_response(code)
        for k, v in (headers or {}).items(): self.send_header(k, v)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        try: self.wfile.write(body)
        except OSError: pass

    def file(self, q):
        key = q.get("key", "default")
        st = stats(key)
        with _lock:
            st["requests"] += 1; n = st["requests"]
            st["cookies"].append(self.headers.get("Cookie") or ""); st["referers"].append(self.headers.get("Referer") or "")
            st["agents"].append(self.headers.get("User-Agent") or "")
        if "slow" in q:
            lo, hi = (int(x) for x in q.get("slows", "2-2").split("-"))
            if lo <= n <= hi: time.sleep(float(q["slow"]))
        if "status" in q: return self.plain(int(q["status"]), b"no")
        if "busyfor" in q:
            with _lock: first = st.setdefault("first", time.time())
            if time.time() - first < float(q["busyfor"]): return self.plain(503, b"busy", {"Retry-After": "1"})
        if "needbrowser" in q and not (self.headers.get("User-Agent") or "").startswith("Mozilla/"): return self.plain(403, b"bots not welcome")
        if "cookie" in q and ("sid=" + q["cookie"]) not in (self.headers.get("Cookie") or ""): return self.plain(403, b"no cookie")
        if "referer" in q and self.headers.get("Referer") != q["referer"]: return self.plain(403, b"no referer")
        ver = 1 if ("change" in q and n >= int(q["change"])) or key in _flipped else 0
        size = int(q.get("newsize", q.get("size", "1000"))) if ver else int(q.get("size", "1000"))
        body = data(int(q.get("seed", "1")) + 1000 * ver, size)
        if "magic" in q: m = bytes.fromhex(q["magic"]); body = m + body[len(m):]   # the file starts like a program (MZ...)
        etag = '"s%sv%d-%d%s"' % (q.get("seed", "1"), ver, size, q.get("mirror", ""))
        lm = formatdate(1700000000 + ver * 86400, usegmt=True)
        nolen = q.get("nolen") == "1"
        ranges = q.get("ranges", "1") == "1" and not nolen
        if "wholeafter" in q and n >= int(q["wholeafter"]): ranges = False
        maxconn = int(q.get("maxconn", "0"))
        with _lock:
            if maxconn and st["now"] >= maxconn:
                st["refused"] += 1; busy = True
            else:
                busy = False; st["now"] += 1; st["max"] = max(st["max"], st["now"])
        if busy: return self.plain(503, b"busy", {"Retry-After": "1"})
        try:
            start, end, code = 0, size - 1, 200
            rng = self.headers.get("Range")
            ifr = self.headers.get("If-Range")
            if ifr and ifr not in (etag, lm): rng = None   # If-Range does not match: the whole (new) file
            if rng and ranges:
                a, b = rng.replace("bytes=", "").split("-")
                start = int(a); end = min(int(b), size - 1) if b else size - 1
                if start >= size:
                    return self.plain(416, b"", {"Content-Range": "bytes */%d" % size})
                code = 206
                with _lock: st["ranged"] += 1; st["ranges"].append([start, end])
            self.send_response(code)
            self.send_header("Content-Type", q.get("ct", "application/octet-stream"))
            if q.get("etag", "1") == "1": self.send_header("ETag", etag)
            if q.get("lm", "1") == "1": self.send_header("Last-Modified", lm)
            if "cd" in q: self.send_header("Content-Disposition", q["cd"].encode("utf-8").decode("latin-1"))   # raw UTF-8 bytes, as many servers send
            if ranges: self.send_header("Accept-Ranges", "bytes")
            if code == 206: self.send_header("Content-Range", "bytes %d-%d/%d" % (start, end, size))
            if nolen: self.send_header("Connection", "close"); self.close_connection = True
            else: self.send_header("Content-Length", str(end - start + 1))
            self.end_headers()
            chunk = body[start:end + 1]
            drop = int(q.get("drop", "0")) if n <= int(q.get("drops", "0")) else 0
            stall = int(q.get("stall", "0")) if n <= int(q.get("stalls", "0")) else 0
            short = int(q.get("short", "0")) if n <= int(q.get("shorts", "0")) else 0
            if short: chunk = chunk[:max(0, len(chunk) - short)]
            rate = int(q.get("rate", "0"))
            step = 16384 if not rate else max(1024, min(65536, rate // 20))
            sent, t0 = 0, time.time()
            while sent < len(chunk):
                piece = chunk[sent:sent + step]
                if drop and sent + len(piece) > drop: piece = piece[:max(0, drop - sent)]
                if stall and sent + len(piece) > stall: piece = piece[:max(0, stall - sent)]
                if piece:
                    with _lock: st.setdefault("t0", time.time())   # the server's own clock: from its first body byte ...
                    self.wfile.write(piece); sent += len(piece)
                    with _lock: st["bytes"] += len(piece); st["t1"] = time.time()   # ... to its last, on any connection
                if drop and sent >= drop: self.close_connection = True; self.connection.shutdown(2); return
                if stall and sent >= stall:
                    self.wfile.flush(); time.sleep(60); self.close_connection = True; return
                if rate:
                    ahead = sent / rate - (time.time() - t0)
                    if ahead > 0: time.sleep(ahead)
            if short: self.close_connection = True; self.connection.shutdown(2)
        except OSError:
            self.close_connection = True
        finally:
            with _lock: st["now"] -= 1

class Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True
    request_queue_size = 64
    def handle_error(self, request, client_address): pass   # clients that hang up mid-answer are part of the tests

def start(port=0):
    s = Server(("127.0.0.1", port), Handler)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s

if __name__ == "__main__":
    s = start(int(sys.argv[1]) if len(sys.argv) > 1 else 8811)
    print("serving on http://127.0.0.1:%d" % s.server_address[1]); sys.stdout.flush()
    while True: time.sleep(3600)
