"""One command, no Docker: start the database (FalkorDB inside Redis, from the falkordblite package), then the game, then the browser.
Ctrl+C or a closed terminal stops both. The database keeps nothing on disk: the game builds its city again at each start."""
import importlib.util, os, platform, shutil, signal, socket, subprocess, sys, tempfile, time, urllib.request, webbrowser
from pathlib import Path

HERE = Path(__file__).resolve().parent
GAME = HERE / "game" / "play" / "server.py"
DOCKER = "docker run --rm -it -p 127.0.0.1:8840:8840 ghcr.io/zhang-liz/grand-theft-graph"
LIMITS = ["TIMEOUT", "1000", "MAX_QUEUED_QUERIES", "25", "RESULTSET_SIZE", "10000"]      # the same as in the Docker database

def say(*a):
    try: print(*a, flush=True)
    except OSError: pass                                     # the terminal is closed

class Fail(Exception): pass

def database():                                              # the folder with redis-server and the FalkorDB module, or None
    s, m = platform.system(), platform.machine()
    if s == "Darwin": ok = m == "arm64" and int(platform.mac_ver()[0].split(".")[0]) >= 12
    elif s == "Linux": lib, v = platform.libc_ver(); ok = m in ("x86_64", "aarch64") and lib == "glibc" and tuple(map(int, v.split(".")[:2])) >= (2, 34)
    else: ok = False
    spec = ok and importlib.util.find_spec("redislite")
    if not spec: return None
    d = Path(spec.origin).parent / "bin"
    return d if (d / "redis-server").is_file() and (d / "falkordb.so").is_file() else None

def free(port):                                              # nobody answers there, and we can listen there
    for host in ("127.0.0.1", "::1"):
        try:
            with socket.create_connection((host, port), .3): return False
        except OSError: pass
    with socket.socket() as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try: s.bind(("127.0.0.1", port))
        except OSError: return False
    return True

def web_port(want):                                          # the game needs 2 ports in a row: Miami Beach, then San Francisco
    for p in range(want, want + 100, 2):
        if free(p) and free(p + 1): return p
    raise Fail(f"No free port from {want} to {want + 99}. Close some programs and try again.")

def any_port():
    with socket.socket() as s: s.bind(("127.0.0.1", 0)); return s.getsockname()[1]

def wait(what, ready, proc, log, seconds):
    end = time.time() + seconds
    while time.time() < end:
        if proc.poll() is not None: break
        try:
            if ready(): return
        except Exception: pass                               # not up yet
        time.sleep(.2)
    tail = "\n".join(log.read_text(errors="replace").splitlines()[-15:]) if log.exists() else ""
    raise Fail(f"{what} did not start.\n{tail}\nYou can use the Docker way: {DOCKER}")

def answers(port):
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(f"http://127.0.0.1:{port}/city", timeout=2) as r: return r.status == 200

def open_browser(url):
    if sys.platform == "darwin" and subprocess.run(["open", "-a", "Google Chrome", url], capture_output=True).returncode == 0: return
    webbrowser.open(url)

def run(tmp, procs):
    bins = database()
    if not bins: raise Fail(f"This start works on Apple Silicon Macs (macOS 12 or newer) and 64-bit Linux (glibc 2.34 or newer).\nOn this computer, use the Docker way:\n  {DOCKER}")
    if not GAME.is_file(): raise Fail("The game files are missing. Build the package with pack/lite/build.sh.")
    import valkey
    mark = HERE / ".started"
    if not mark.exists(): say("First start on this computer. It can take a little longer.")
    want = int(os.environ.get("PORT", 8840)); port = web_port(want)
    if port != want: say(f"Port {want} is in use. The game uses port {port}.")
    t = time.time(); db = any_port()
    say("Starting the database...")
    dlog = tmp / "db.log"; glog = tmp / "game.log"
    # new session: Ctrl+C reaches only this program, and it stops the others in the right order
    procs.append(subprocess.Popen([bins / "redis-server", "--port", str(db), "--bind", "127.0.0.1", "--daemonize", "no", "--save", "", "--appendonly", "no",
                                   "--dir", tmp, "--logfile", dlog, "--loadmodule", bins / "falkordb.so", *LIMITS], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
    v = valkey.Valkey(port=db, socket_timeout=2)
    wait("The database", lambda: any(m[b"name"] == b"graph" for m in v.module_list()), procs[0], dlog, 30)
    v.close()
    say("Building the city...")
    env = {k: x for k, x in os.environ.items() if k not in ("GTG_CITY", "GTG_COPY")}
    env.update(PORT=str(port), HOST="127.0.0.1", GETAWAY_HOST="127.0.0.1", GETAWAY_PORT=str(db), PYTHONUNBUFFERED="1")
    with open(glog, "wb") as out: procs.append(subprocess.Popen([sys.executable, GAME], env=env, start_new_session=True, stdout=out, stderr=out))
    # if this program is killed with no chance to clean up, this small watcher stops the other two
    procs.append(subprocess.Popen(["/bin/sh", "-c", 'while kill -0 "$0" 2>/dev/null; do sleep 1; done; kill "$1" "$2" 2>/dev/null; sleep 2; rm -rf "$3"',
                                   str(os.getpid()), str(procs[1].pid), str(procs[0].pid), str(tmp)], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
    wait("The game", lambda: answers(port) and answers(port + 1), procs[1], glog, 90)
    url = f"http://localhost:{port}"
    say(f"Ready in {time.time() - t:.1f} s: {url}\nThe game works best in Chrome. Stop it with Ctrl+C.")
    try: mark.touch()
    except OSError: pass
    if "--no-browser" not in sys.argv: open_browser(url)
    while procs[0].poll() is None and procs[1].poll() is None: time.sleep(.5)
    raise Fail("The game stopped by itself.\n" + "\n".join(glog.read_text(errors="replace").splitlines()[-15:]))

def main():
    stops = [s for s in (signal.SIGINT, signal.SIGTERM, getattr(signal, "SIGHUP", None)) if s]
    def stop(*a):
        for s in stops: signal.signal(s, signal.SIG_IGN)     # the first signal is enough
        raise KeyboardInterrupt
    for s in stops: signal.signal(s, stop)
    tmp = Path(tempfile.mkdtemp(prefix="gtg-")); procs = []; code = 0
    try: run(tmp, procs)
    except KeyboardInterrupt: say("\nStopping the game...")
    except Fail as e: say(e); code = 1
    finally:
        for s in stops: signal.signal(s, signal.SIG_IGN)
        game, db, guard = (procs[1:2], procs[0:1], procs[2:3])
        for p in (*guard, *game, *db):                       # the game first, then the database
            p.terminate()
            try: p.wait(5)
            except subprocess.TimeoutExpired: p.kill(); p.wait()
        shutil.rmtree(tmp, ignore_errors=True)
    sys.exit(code)
