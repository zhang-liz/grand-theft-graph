# /// script
# requires-python = ">=3.10"
# dependencies = ["valkey>=6"]
# ///
"""Grand Theft Graph, the game you play. Run: docker compose up -d && python3 build.py && uv run server.py   then open http://localhost:8840"""
import os, re, socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from game import *
from game import G
import gzip, http.client, subprocess
HERE = pathlib.Path(__file__).resolve().parent; ROOT = HERE.parent
KINDS = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".svg": "image/svg+xml", ".png": "image/png", ".jpg": "image/jpeg", ".otf": "font/otf", ".ttf": "font/ttf", ".json": "application/json", ".gltf": "model/gltf+json"}
FILES = pathlib.Path(os.environ.get("GTG_FILES", ROOT))         # the small copy of the files, made by pack/slim.mjs
PLACES = {"/three/": FILES / "node_modules" / "three", "/assets/": FILES / "assets", "/ui/": ROOT / "ui", "/img/": ROOT / "route" / "img"}
OK = set(KINDS) | {".hdr", ".glb", ".bin", ".fbx"}
num = lambda q, lo, hi: float(q) if isinstance(q, (int, float)) and math.isfinite(q) and lo <= q <= hi else None

SFPORT = int(os.environ.get("PORT", 8840)) + 1           # San Francisco runs as its own small program. This one passes its messages on.
line = threading.local()
def other(how, path, body=None):
    for again in (0, 1):
        try:
            c = getattr(line, "c", None) or http.client.HTTPConnection("127.0.0.1", SFPORT, timeout=5); line.c = c
            c.request(how, path, body); return c.getresponse().read()
        except (OSError, http.client.HTTPException):
            line.c = None
            if again: raise

class Web(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"; timeout = 60
    def setup(self): super().setup(); self.connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    def log_message(self, *a): pass
    def out(self, b, kind="application/json", code=200, cache="no-store"):
        z = len(b) > 900 and kind.startswith(("application/json", "text/")) and "gzip" in self.headers.get("Accept-Encoding", "")
        if z: b = gzip.compress(b, 4)
        head = f"HTTP/1.1 {code} OK\r\nContent-Type: {kind}\r\nContent-Length: {len(b)}\r\nCache-Control: {cache}\r\n" + ("Content-Encoding: gzip\r\n" if z else "") + "\r\n"
        self.wfile.write(head.encode() + (b"" if self.command == "HEAD" else b))
    def other(self): return TOWN == "miami" and self.path.endswith("?city=sf")
    def file(self, p):
        if p == "/": return HERE / "index.html"
        for url, root in PLACES.items():
            f = (root / p.removeprefix(url)).resolve()
            if p.startswith(url) and f.suffix in OK and f.is_relative_to(root.resolve()) and f.is_file(): return f
    def do_GET(self):
        p = self.path.split("?")[0]
        if p == "/city": self.out(CITY if not self.other() else other("GET", "/city"))
        elif f := self.file(p): self.out(f.read_bytes(), KINDS.get(f.suffix, "application/octet-stream"), cache="no-cache" if f.suffix == ".html" else "max-age=3600")
        else: self.out(b"{}", code=404)
    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        if self.path.split("?")[0] != "/t" or not 0 < n < 1500: self.close_connection = True; return self.out(b"{}", code=400)
        raw = self.rfile.read(n)
        if self.other(): return self.out(other("POST", "/t", raw))
        try:
            d = json.loads(raw); sid = d["sid"]
            if not isinstance(sid, str) or not re.fullmatch(r"[\w-]{8,40}", sid): raise ValueError
        except (ValueError, KeyError, TypeError): return self.out(b"{}", code=400)
        g = join(sid)
        if g is None: return self.out(b'{"full":1}')
        with g.lock:
            now = time.perf_counter(); dt = min(.5, now - getattr(g, "at", now)); g.at = now; do = d.get("do"); g.hold = bool(d.get("hold")); g.foot = bool(d.get("foot")); g.hp = min(1., max(0., num(d.get("hp"), 0, 1) if num(d.get("hp"), 0, 1) is not None else 1.))
            if do == "restart": g.start(bool(d.get("intro")), max(1, int(num(d.get("level"), 1, 999) or 1)))
            elif do in ("own", "steal"): g.take(do == "own")
            elif do == "job": g.grab()
            elif do == "shout": g.shout()
            elif isinstance(do, str) and re.fullmatch(r"punch\d\d?", do): g.punch(int(do[5:]))
            elif isinstance(do, str) and re.fullmatch(r"shake\d\d?", do): g.shake(int(do[5:]))
            elif do == "tug": g.busy = max(0., g.busy - .32)      # each push against his hands
            elif do == "lost": g.gone()
            elif do in ("deal", "down", "beaten", "fixed", "loot_back"): getattr(g, do)()      # the story, story.py
            elif do in ("hit0", "hit1", "hit9"): g.hit(int(do[3]))
            elif isinstance(do, str) and re.fullmatch(r"aim-?\d{1,4}", do): g.head(int(do[3:]))
            elif do == "friend": g.pal = 1
            elif do == "paint": g.take(False)
            elif do == "outfit": g.change()
            elif do in ("person", "crash", "cop"): g.crime(do)
            elif isinstance(do, str) and re.fullmatch(r"ram\d\d?", do): g.rammed(int(do[3:])); g.crime("cop")
            elif do == "skip" and 1 <= g.step <= 3: g.go()
            me = [num(d.get("x"), -500, 5000), num(d.get("y"), -500, 5000), num(d.get("a"), -1e4, 1e4), num(d.get("v"), -60, 60)]
            if d.get("gen") == g.gen:
                r = d.get("in"); r = [num(q, *o) for q, o in zip(r, ((-500, 5000), (-500, 5000), (-1, 1), (-1, 1), (-12, 12), (-16, 0), (0, 3)))] if isinstance(r, list) and len(r) in (4, 7) else None; g.visit(r if r and None not in r else None)
            L = d.get("cars"); L = [num(q, -500, 5000) for q in L] if isinstance(L, list) and len(L) <= 64 and len(L) % 4 == 0 else None; g.street(L if L is not None and None not in L else None, dt)
            g.tick(max(dt, .001), me if None not in me and d.get("gen") == g.gen else None); b = json.dumps(g.state(), separators=(",", ":")).encode()
        self.out(b)

if __name__ == "__main__":
    t = time.time(); build(); print(f"city ready in {time.time() - t:.1f} s", flush=True)
    CITY = json.dumps(dict(nodes=nodes, edges=[[a, b, int(m)] for (a, b), m in edges.items()], blocks=G.blocks, cell=CELL, size=[(G.GW - 1) * CELL, (G.GH - 1) * CELL], store=STORE, safe=SAFE, jobs=[[k, at[c], n] for k, c, n in JOBS], bridges=bridge, people=G.PEOPLE, crowd=G.crowd, saw=G.witnesses(), sights=ask("MATCH ()-[r:SAW]->() RETURN count(r)")[0][0]), separators=(",", ":")).encode()
    threading.Thread(target=listen, daemon=True).start()
    if TOWN == "miami": subprocess.Popen([sys.executable, __file__], env={**os.environ, "GTG_CITY": "sf", "PORT": str(SFPORT), "HOST": "127.0.0.1"})
    else:
        boss = os.getppid()
        def watch():                                    # the first program stopped: stop too
            while os.getppid() == boss: time.sleep(1)
            os._exit(0)
        threading.Thread(target=watch, daemon=True).start()
    ThreadingHTTPServer.daemon_threads = True; ThreadingHTTPServer((os.environ.get("HOST", "127.0.0.1"), int(os.environ.get("PORT", 8840))), Web).serve_forever()
