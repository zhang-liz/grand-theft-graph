"""The chase. Valkey: where every police car is, and the roadblock alert. FalkorDB: who can spot you, and the safe way out."""
import json, math, random, threading, time
import valkey
from city import *

PEOPLE, COPS, FAST, SLOW, BEND = 100_000, 18, 54, 25, 12
rnd, ms = random.Random(11), {}
v = valkey.Valkey(port=6394, decode_responses=True)
crowd = [0] * len(nodes)

def ask(q, name=None, **p):
    head = "CYPHER " + " ".join(f"{k}={json.dumps(x)}" for k, x in p.items()) + " " if p else ""
    t = time.perf_counter(); r = v.execute_command("GRAPH.QUERY", "getaway", head + q)
    if name: ms[name] = round((time.perf_counter() - t) * 1000, 1)
    return r[1] if len(r) > 2 else []

SPOT = "MATCH (:You)-[:HAS]->(t:Trait)<-[:SAW]-(w:Person)-[:WATCHES]->(j:Corner) "

def build():
    v.flushall()
    for l in ("Corner", "Person", "Trait"): ask(f"CREATE INDEX FOR (n:{l}) ON (n.id)")
    ids = range(len(nodes)); ask("UNWIND $r AS x CREATE (:Corner {id:x})", r=list(ids))
    ask("UNWIND $r AS x MATCH (a:Corner {id:x[0]}), (b:Corner {id:x[1]}) CREATE (a)-[:ROAD {len:x[2], risk:x[2]}]->(b), (b)-[:ROAD {len:x[2], risk:x[2]}]->(a)", r=[[a, b, l] for (a, b), l in length.items()])
    where = rnd.choices(ids, [1 + 3 * math.exp(-dist(n, STORE) / 260) for n in ids], k=PEOPLE)
    for n in where: crowd[n] += 1
    for i in range(0, PEOPLE, 10000): ask("UNWIND $r AS x MATCH (j:Corner {id:x[1]}) CREATE (:Person {id:x[0]})-[:WATCHES]->(j)", r=[[k, where[k]] for k in range(i, i + 10000)])
    looks = ["pink jacket", "white car"] + [f"look {i}" for i in range(300)]
    ask("UNWIND $r AS x CREATE (:Trait {id:x})", r=looks)
    # everybody remembers something about somebody. People near the robbery and the middle bridges remember you.
    saw = [[rnd.randrange(PEOPLE), rnd.choice(looks[2:])] for _ in range(60000)]
    by = {}
    for k, n in enumerate(where): by.setdefault(n, []).append(k)
    for n, who in by.items():
        hot = lambda spot, r: math.exp(-(math.dist(nodes[n], spot) / r) ** 2)
        mid = [((nodes[a][0] + nodes[b][0]) / 2, nodes[a][1]) for a, b in bridge]
        if rnd.random() < .1 + .7 * hot(nodes[STORE], 170) * (n != STORE) + .95 * hot(mid[1], 130) + 1.2 * hot(mid[2], 125): saw += [[k, "pink jacket"] for k in rnd.sample(who, min(len(who), rnd.randint(1, 3)))]
        if rnd.random() < .035: saw.append([rnd.choice(who), "white car"])
    ask("UNWIND $r AS x MATCH (p:Person {id:x[0]}), (t:Trait {id:x[1]}) CREATE (p)-[:SAW]->(t)", r=saw)
    ask("CREATE (:You {id:'you'})")

def witnesses():            # everybody who saw your jacket or your car, and the corner they watch. Straight from the graph.
    return [[int(t == "white car"), w, j] for t, w, j in ask("MATCH (t:Trait)<-[:SAW]-(w:Person)-[:WATCHES]->(j:Corner) WHERE t.id IN ['pink jacket', 'white car'] RETURN t.id, w.id, j.id")]

class Run:
    def __init__(self): self.lock = threading.RLock(); self.gen = 0; self.start()
    def cop(self):
        a = rnd.choice([n for n in near if math.dist(nodes[n], nodes[STORE]) > 200]); return [a, rnd.choice(sorted(near[a])), rnd.random()]
    def start(self):
        with self.lock:
            self.gen += 1; rnd.seed(3); self.cut = 0; self.cutT = None; self.film = 0; self.t = self.v = 0.; self.step = self.spotted = self.stars = 0; self.traits = ["pink jacket", "white car"]; self.closed = []; self.near = []; self.close = []; self.alert = self.jt = self.cause = self.stop = self.lost = None
            self.cops = [self.cop() for _ in range(COPS)]; self.cp = []; self.lastR = 0; self.risky = []; self.hot = set(); self.bad0 = 0; self.trail = []; self.by = {}; self.lag = [9., 14.]
            ask("MATCH (:You)-[h:HAS]->() DELETE h"); ask("MATCH (y:You), (t:Trait) WHERE t.id IN $t CREATE (y)-[:HAS]->(t)", t=self.traits)
            ask("MATCH ()-[r:ROAD]->() SET r.risk = r.len, r.shut = false")
            self.path, self.i, self.d = [STORE], 0, 0.; self.short = self.find("len", STORE); self.pos, self.a = nodes[STORE], math.atan2(*reversed([q - p for p, q in zip(nodes[STORE], nodes[self.short[1]])]))
            self.route = []; self.go = False; self.msg = "Get to the safe house."
    def find(self, by, frm):
        r = ask(f"MATCH (a:Corner {{id:$a}}), (b:Corner {{id:$b}}) CALL algo.SPpaths({{sourceNode:a, targetNode:b, relTypes:['ROAD'], weightProp:'{by}', pathCount:1}}) YIELD path RETURN [n IN nodes(path) | n.id]", "route", a=frm, b=SAFE)
        return (json.loads(r[0][0]) if isinstance(r[0][0], str) else r[0][0]) if r else []
    def look(self):             # who can spot me, where, and by what?
        self.by = {}
        for n, t in ask(SPOT + "RETURN DISTINCT j.id, t.id", "spot"): self.by.setdefault(t, []).append(n)
        self.risky = sorted({n for l in self.by.values() for n in l})
    def weigh(self, back=None):
        ask("MATCH ()-[r:ROAD]->() SET r.risk = r.len")
        ask(SPOT + "WITH DISTINCT j MATCH (j)<-[r:ROAD]-() SET r.risk = r.len + 900")
        if self.near: ask("UNWIND $c AS i MATCH (:Corner {id:i})<-[r:ROAD]-() SET r.risk = r.risk + 400", c=self.near)
        ask("MATCH ()-[r:ROAD {shut:true}]->() SET r.risk = 1000000")
        if back: ask("MATCH (:Corner {id:$a})-[r:ROAD]->(:Corner {id:$b}) SET r.risk = r.risk + 3000", a=back[0], b=back[1])   # no U-turn at speed
    def reroute(self, force=False):
        cur, nxt = self.path[self.i], self.path[min(self.i + 1, len(self.path) - 1)]
        self.weigh((nxt, cur) if self.go else None); new = self.find("risk", nxt if self.go else cur)
        if not new: return
        self.hot = set(self.risky) | set(self.near); bad = lambda p: sum(n in self.hot for n in p[1:])
        if force or bad(self.path[self.i + 1:]) > bad(new):
            self.path, self.i = ([cur] if self.go else []) + new, 0
            self.log.append((round(self.t, 1), self.step, next((k + 1 for k, (a, b) in enumerate(bridge) if a in new and b in new), 0), len(new), sum(n in self.risky for n in new)))
        self.route = self.path[self.i:]
    log = []
    def jacket(self):
        if "pink jacket" not in self.traits: return
        ask("MATCH (:You)-[h:HAS]->(:Trait {id:'pink jacket'}) DELETE h", "cut"); self.traits.remove("pink jacket"); n = len(self.risky); self.look()
        self.lost = self.t; self.msg = f"{n - len(self.risky)} corners just lost you."; self.reroute(True)
    def block(self, a, b):      # Valkey tells everybody. listen() gets it and closes the road in the graph.
        t = time.perf_counter(); v.publish("police:roadblock", json.dumps([a, b, self.gen])); ms["radio"] = round((time.perf_counter() - t) * 1000, 1)
    def shut(self, a, b, gen):
        with self.lock:
            if gen != self.gen or self.step == 9: return
            ask("MATCH (a:Corner)-[r:ROAD]-(b:Corner) WHERE a.id = $a AND b.id = $b SET r.shut = true", a=a, b=b); self.closed.append([a, b]); self.alert = self.t; self.stars = max(self.stars, 4)
            self.msg = "Cops on the bridge." if (a, b) in bridge or (b, a) in bridge else "Cops on the road."; self.reroute(True)

    # --- driving: down the middle of each road, round each corner
    def seg(self, k): return dist(self.path[k], self.path[k + 1])
    def place(self):
        P, i, d = self.path, self.i, self.d; a, b = nodes[P[i]], nodes[P[i + 1]]; L = self.seg(i); u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        def bend(o, u, w, t):   # t from 0 to 1 round corner o, from heading u to heading w
            p, q = (o[0] - u[0] * BEND, o[1] - u[1] * BEND), (o[0] + w[0] * BEND, o[1] + w[1] * BEND); m = 1 - t
            x, y = (m * m * s + 2 * m * t * c + t * t * e for s, c, e in zip(p, o, q)); dx, dy = (m * (c - s) + t * (e - c) for s, c, e in zip(p, o, q))
            return (x, y), math.atan2(dy, dx)
        def way(k): c, e = nodes[P[k]], nodes[P[k + 1]]; l = self.seg(k); return (e[0] - c[0]) / l, (e[1] - c[1]) / l
        if d > L - BEND and i + 2 < len(P): return bend(b, u, way(i + 1), (d - L + BEND) / 2 / BEND)
        if d < BEND and self.prev and self.prev != P[i + 1]:
            z = nodes[self.prev]; l = math.dist(z, a); return bend(a, ((a[0] - z[0]) / l, (a[1] - z[1]) / l), u, .5 + d / 2 / BEND)
        return (a[0] + u[0] * d, a[1] + u[1] * d), math.atan2(u[1], u[0])
    prev = None
    def turn(self):             # the next turn, for the box above the map
        P, far = self.path, -self.d
        for k in range(self.i, len(P) - 1):
            far += self.seg(k)
            if k + 2 < len(P):
                a, b, c = (nodes[n] for n in P[k:k + 3]); x = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
                if x: return ["right" if x > 0 else "left", max(0, round(far))]
        return ["arrive", max(0, round(far))]
    def drive(self, dt):
        side, far = self.turn(); top = FAST if far > 70 or side == "arrive" else SLOW + (FAST - SLOW) * max(0, far - BEND) / 58
        if side == "arrive": top = min(FAST, 5 + far * .7)
        if self.stop: top = 0
        self.v += max(-60 * dt, min(34 * dt, top - self.v)); self.d += self.v * dt
        while self.d >= self.seg(self.i):
            if self.i + 2 >= len(self.path): self.pos = nodes[SAFE]; self.step = 9; self.stars = 0; self.go = False; self.v = 0; self.msg = "You got away."; self.route = []; return
            self.d -= self.seg(self.i); self.prev = self.path[self.i]; self.i += 1; self.spotted += self.path[self.i] in self.risky
        self.pos, self.a = self.place(); self.route = self.path[self.i:]
        if not self.trail or math.dist(self.trail[-1][:2], self.pos) > 1: self.trail.append((*self.pos, self.a))
    def bridge_at(self): return next((i for i in range(self.i, len(self.path) - 1) if (self.path[i], self.path[i + 1]) in bridge or (self.path[i + 1], self.path[i]) in bridge), None)
    def skip(self, k):          # a film cut: leave out the boring road up to corner k
        if k <= self.i + 1 or k + 1 >= len(self.path): return
        self.spotted += sum(n in self.risky for n in self.path[self.i + 1:k + 1]); self.i, self.d, self.prev, self.v = k, BEND + 1., self.path[k - 1], FAST * .8
        self.trail = []; self.cut += 1; self.cutT = self.t; self.pos, self.a = self.place(); self.route = self.path[k:]
    def chasers(self, dt):      # two cars on your tail until the police lose you
        out = []
        for k in (0, 1):
            self.lag[k] += dt * (34 if self.lost or self.t > 11 else -2); j = len(self.trail) - 1 - int(self.lag[k])
            if self.trail and j >= 0 and self.lag[k] < 170: out.append((*self.trail[j], 1))
        return out
    def tick(self, dt):
        with self.lock:
            self.t += dt; T = self.t
            for c in self.cops:
                c[2] += dt * 13 / dist(c[0], c[1])
                if c[2] >= 1:
                    o = sorted(near[c[1]] - {c[0]}) or [c[0]]; o = [n for n in o if math.dist(nodes[n], self.pos) > 90] or o; c[0], c[1], c[2] = c[1], rnd.choice(o), 0
            P = [(nodes[a][0] + (nodes[b][0] - nodes[a][0]) * f, nodes[a][1] + (nodes[b][1] - nodes[a][1]) * f, math.atan2(nodes[b][1] - nodes[a][1], nodes[b][0] - nodes[a][0]), 0) for a, b, f in self.cops]
            P += self.chasers(dt) if self.trail else []
            for a, b in self.closed:                       # two cars across the road
                (x, y), (z, w) = nodes[a], nodes[b]; h = math.atan2(w - y, z - x); m = ((x + z) / 2, (y + w) / 2)
                P += [(m[0] - math.sin(h) * k, m[1] + math.cos(h) * k, h + math.pi / 2, 1) for k in (-2.6, 2.6)]
            self.cp = P
            # live places live in Valkey. 1 m is 0.00001 degree, so distances here are 1.11 times too long.
            v.execute_command("GEOADD", "police", *[q for i, p in enumerate(P[:COPS]) for q in (p[0] * 1e-5, p[1] * 1e-5, f"unit {i + 1}")])
            t = time.perf_counter(); r = v.execute_command("GEOSEARCH", "police", "FROMLONLAT", self.pos[0] * 1e-5, self.pos[1] * 1e-5, "BYRADIUS", 190, "m", "ASC"); ms["near"] = round((time.perf_counter() - t) * 1000, 1)
            self.close = [int(n.split()[1]) - 1 for n in r]; self.near = sorted({n for i in self.close for n in self.cops[i][:2]})
            if self.step == 0 and T > .6: self.stars = 3
            if self.step == 0 and T > 2.4: self.step = 1; self.msg = "Shortest way there."
            elif self.step == 1 and T > 4.6: self.step = 2; self.look(); self.hot = set(self.risky); self.bad0 = sum(n in self.hot for n in self.short); self.msg = f"{len(self.risky)} corners can spot you."; self.why()
            elif self.step == 2 and T > 7.8: self.step = 3; self.reroute(True); self.a = math.atan2(*reversed([q - p for p, q in zip(nodes[self.path[0]], nodes[self.path[1]])])); self.msg = "Go around them."
            elif self.step == 3 and T > 9.6: self.step = 4; self.msg = "Lose the cops."; self.go = True; self.prev = None; self.trail = [(self.pos[0] - math.cos(self.a) * 1.7 * k, self.pos[1] - math.sin(self.a) * 1.7 * k, self.a) for k in range(30, 0, -1)]
            elif self.step == 4 and T > 13 and not self.stop and self.d > BEND + 2 and self.seg(self.i) - self.d > 18: self.stop = T; self.msg = "Ditch the pink jacket."
            elif self.step == 4 and self.stop and T > self.stop + 1.7: self.step = 5; self.stars = 2; self.jacket()
            elif self.step == 5 and self.stop and T > self.stop + 5: self.stop = None; self.msg = "Take the bridge."
            elif self.step == 6 and self.alert and T > self.alert + 2.4 and self.msg.startswith("Cops"): self.msg = "Try the next bridge."
            elif self.step == 6 and self.alert and T > self.alert + 6: self.msg = ""
            elif self.step == 5 and not self.stop and T > self.lost + 5.2:
                k = self.bridge_at()
                if self.film == 0: self.film = 1; self.cutT = T; self.skip((k or 0) - 4)
                elif k is not None and 2 <= k - self.i <= 5 and T > self.cutT + .8: self.step = 6; self.block(self.path[k], self.path[k + 1])
            if self.step == 6 and self.film == 1 and self.alert and T > self.alert + 5: self.film = 2; self.skip((self.bridge_at() or 0) - 1)
            elif self.step == 6 and self.film == 2 and self.bridge_at() is None: self.film = 3; self.over = self.i
            elif self.step == 6 and self.film == 3 and self.i > self.over: self.film = 4; self.skip(len(self.path) - 4)
            if self.go:
                if T - self.lastR > .5 and self.seg(self.i) - self.d > BEND + 6 and self.d > BEND: self.lastR = T; self.reroute()
                self.drive(dt)
    def why(self):              # one real chain, for a watched corner on the short way
        on = [n for n in self.short if n in self.hot and dist(n, STORE) > 90]
        r = ask("MATCH (:You)-[:HAS]->(t:Trait {id:'pink jacket'})<-[:SAW]-(w:Person)-[:WATCHES]->(j:Corner) WHERE j.id IN $c RETURN j.id, count(w)", c=on) if on else []
        r.sort(key=lambda q: abs(nodes[q[0]][0] - 640)); self.cause = r[0] if r else None
    def state(self):
        with self.lock:
            R = set(self.risky)
            return dict(t=round(self.t, 2), step=self.step, gen=self.gen, cut=self.cut, msg=self.msg, pos=[round(q, 2) for q in self.pos], a=round(self.a, 3), v=round(self.v, 1), stars=self.stars, stop=bool(self.stop), turn=self.turn() if self.go else None, short=self.short if self.step else [], route=self.route, risky=self.risky, by=self.by,
                        cops=[[round(x, 1), round(y, 1), round(a, 2), on] for x, y, a, on in self.cp], close=self.close, closed=self.closed, traits=self.traits, bad=sum(n in R for n in self.short), onroute=sum(n in R for n in self.route[1:]), cause=self.cause, ms=ms, alert=self.alert, lost=self.lost, spotted=self.spotted)

def listen(run):
    s = v.pubsub(); s.subscribe("police:roadblock")
    for m in s.listen():
        if m["type"] == "message": run.shut(*json.loads(m["data"]))
