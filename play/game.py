"""The getaway, for real players. The page drives the car. This file runs the city: Valkey holds the police places and passes the roadblock alert.
FalkorDB knows who can spot you and finds the safe way. Each player has a slot: a You node, and a cost and a closed mark on each road."""
import heapq, json, math, os, pathlib, random, sys, threading, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "chase"))
import valkey
TOWN = os.environ.get("GTG_CITY", "miami")               # one small program for each city, one database for both
COPY = os.environ.get("GTG_COPY", "")                   # "1", "2"...: more copies for tests, each with its own data, so a person can keep playing
MYGRAPH = "getaway" + ("_sf" if TOWN == "sf" else "") + ("_test" + COPY if COPY else "")
if TOWN == "sf": import sf_city; sys.modules["city"] = sf_city
import run as G
from city import *
class Town(valkey.Valkey):                               # San Francisco has its own graph, its own keys and its own police radio
    def execute_command(self, *a, **k): return super().execute_command(*((a[0], MYGRAPH, *a[2:]) if MYGRAPH != "getaway" and len(a) > 1 and a[1] == "getaway" else a), **k)
    def flushall(self, *a, **k): return self.flushdb()
RADIO = "police:roadblock" + (":sf" if TOWN == "sf" else "") + (":test" + COPY if COPY else "")
G.v = v = Town(db=int(TOWN == "sf") + 2 * int(COPY or 0), host=os.environ.get("GETAWAY_HOST", "127.0.0.1"), port=int(os.environ.get("GETAWAY_PORT", 6397)), decode_responses=True)
SLOTS, COPS, IDLE, HALF, LANE = 12, 18, 90, 6.4, 1.95
NATURE = ((1.3, 1., 1.35, 1.8, 1.6, 1.), (2.6, 1.4, 1.1, 4., 2., 1.25), (2., 1.2, 2., 2.4, 1.6, .75), (.8, .6, 1.2, 1., .8, 1.))      # the clerk: calm, scared and quick, slow, brave. Seconds to his first move for the alarm (at least, and by chance), seconds you have to stop him, seconds to the next try (the same 2), how fast he gives the cash
TOP, PATROL, CASH, GRAB, TIRED, LEGS = 24, 12, 640, 9, 30, 5.7          # cops: metres a second. Robbery: dollars a second, longest time inside
TEST = os.environ.get("GTG_TEST") == "1"                # only my test robots may jump to a place
JOBS = sf_city.JOBS if TOWN == "sf" else [("store", (26, 9), "24H STORE"), ("car", (31, 6), "red car"), ("box", (24, 12), "box"), ("driver", (29, 15), "LIQUOR"), ("friend", (31, 18), "friend"), ("big", (30, 4), "OCEAN MART")]      # the story, one job after the other: story.py

def ask(q, **p):
    head = "CYPHER " + " ".join(f"{k}={json.dumps(x)}" for k, x in p.items()) + " " if p else ""
    for go in (1, 0):
        try: r = v.execute_command("GRAPH.QUERY", "getaway", head + q); break
        except valkey.exceptions.ResponseError as e:
            if not go or "timed out" not in str(e): raise      # a very busy computer: ask one more time
    return r[1] if len(r) > 2 else []
OUTFITS = ["pink jacket", "black jacket", "flower shirt", "work vest", "sport shirt"]      # you rob in the first one. The others are in your bag
def build():
    G.build(); ask("UNWIND $o AS i MERGE (:Trait {id:i})", o=OUTFITS); ask("MATCH (y:You) DELETE y"); ask("UNWIND $s AS i CREATE (:You {id:i})", s=list(range(SLOTS)))
    for _, c, _ in JOBS[1:]:                            # people near the other jobs saw your jacket too
        near_by = [n for n in near if 0 < dist(n, at[c]) < 130]; ask("UNWIND $c AS i MATCH (t:Trait {id:'pink jacket'}), (p:Person)-[:WATCHES]->(:Corner {id:i}) WITH i, t, min(p.id) AS w MATCH (p:Person {id:w}) MERGE (p)-[:SAW]->(t)", c=random.Random(at[c]).sample(near_by, int(len(near_by) * .5)))
    for k in range(SLOTS): ask(f"MATCH ()-[r:ROAD]->() SET r.r{k} = r.len, r.x{k} = false")

rows, cols = {}, {}                                     # each street line, as pieces between two corners
for a, b in edges:
    (x, y), (z, w) = nodes[a], nodes[b]
    if y == w: rows.setdefault(y, []).append((min(x, z), max(x, z), *((a, b) if x < z else (b, a))))
    else: cols.setdefault(x, []).append((min(y, w), max(y, w), *((a, b) if y < w else (b, a))))
def road(x, y, a=0., turn=6):                                  # the road you are on: the corner behind you and the corner ahead
    if x > 1409:                                             # in the park and on the beach: Ocean Drive, and the corner next to you is the one ahead
        o = [(abs((lo + hi) / 2 - y), *((q, p) if y - lo < hi - y else (p, q))) for lo, hi, p, q in cols.get(1400, ())]; return min(o)[1:] if o else None
    if x > 1400: x = 1400. + min(x - 1400, HALF)
    best = None; c, s = math.cos(a), math.sin(a)
    for k in (round(y / CELL) * CELL,):
        for lo, hi, p, q in rows.get(k, ()):
            if lo - HALF <= x <= hi + HALF: d = abs(y - k) + (turn if abs(c) < abs(s) else 0); best = min(best or (1e9,), (d, *((p, q) if c >= 0 else (q, p))))
    for k in (round(x / CELL) * CELL,):
        for lo, hi, p, q in cols.get(k, ()):
            if lo - HALF <= y <= hi + HALF: d = abs(x - k) + (turn if abs(s) < abs(c) else 0); best = min(best or (1e9,), (d, *((p, q) if s >= 0 else (q, p))))
    return best[1:] if best else None
def far(to):                                            # metres from every corner to one corner
    D = {to: 0.}; h = [(0., to)]
    while h:
        d, n = heapq.heappop(h)
        if d > D[n]: continue
        for m in near[n]:
            e = d + dist(n, m)
            if e < D.get(m, 1e9): D[m] = e; heapq.heappush(h, (e, m))
    return D
def west(n): return cell_of[n][0] <= (14 if TOWN == "sf" else 18)         # which side of the water you are on (San Francisco: of Van Ness Avenue)
def places(frm, lo=560, hi=900):                        # good corners for the safe place: on the other side, so the cops can close your way, and not too near or too far
    D = far(frm); edge = 12 if TOWN == "sf" else 16; w = west(frm)
    return [n for n, d in D.items() if lo <= d <= hi and len(near[n]) > 2 and west(n) != w and (cell_of[n][0] <= edge if w is False else cell_of[n][0] >= edge + 5)]
def way(a, b): (x, y), (z, w) = nodes[a], nodes[b]; l = math.dist((x, y), (z, w)); return (z - x) / l, (w - y) / l, l
def lane(a, b, u): x, y = nodes[a]; dx, dy, _ = way(a, b); return x + dx * u - dy * LANE, y + dy * u + dx * LANE

def walkable(x, y, w=6.6):                               # people stay on the street and the sidewalk
    if x > 1400 and -19 < y < 819: return min(x, 1460), y         # the beach is open
    dx, dy = x - round(x / CELL) * CELL, y - round(y / CELL) * CELL
    if min(abs(dx), abs(dy)) <= w: return x, y
    return (x - dx + math.copysign(w, dx), y) if abs(dx) < abs(dy) else (x, y - dy + math.copysign(w, dy))
from story import Story
HIDE = 8.                                              # seconds out of sight until the cops give up
def sees(c, P, r):                                      # down the street, and only where the cop looks
    dx, dy = c.x - P[0], c.y - P[1]; d2 = dx * dx + dy * dy
    return d2 < r * r and (d2 < 324 or -(dx * math.cos(c.h) + dy * math.sin(c.h)) > .3 * math.sqrt(d2)) and (abs(dx) < 6.5 or abs(dy) < 6.5 or P[0] > 1409 and c.x > 1390)
WAVES = os.environ.get('WAVES', '1') == '1'
def touch(x, y, h, X, Y, H):                           # two cars, each one three round points: how near are they, and in which direction is the other one?
    c, s, C, S = math.cos(h), math.sin(h), math.cos(H), math.sin(H); d, i, j = min((math.hypot(x + c * i - X - C * j, y + s * i - Y - S * j), i, j) for i in (-1.35, 0, 1.35) for j in (-1.35, 0, 1.35)); k = d or 1.
    if d < 1.1: k = 1. if -(X - x) * S + (Y - y) * C >= 0 else -1.; return d, -S * k, C * k      # deep inside: the way out is to the side. Front and back would cancel each other.
    return d, (X + C * j - x - c * i) / k, (Y + S * j - y - s * i) / k
class Cop:
    def __init__(self, a, b, u=0., on=0): self.a, self.b, self.on = a, b, on; self.next = None; self.x, self.y = lane(a, b, u); d = way(a, b); self.h = math.atan2(d[1], d[0]); self.v = PATROL if not on else 14.; self.lost = self.ran = self.rest = self.wait = 0.; self.man = self.role = self.post = None; self.out = self.daze = self.hide = self.back = self.by = self.cool = self.rt = 0.; self.hits = self.dent = 0; self.S = 1; self.cut = None; self.safeT = 0.
    def walk(self, dt, g):                              # the officer leaves the car and runs after you
        if self.out > 0:                                 # on the ground: he gets up after some seconds, then he hides behind his car and calls for help
            self.out -= dt; self.hide = 4.5; return
        if self.daze > 0: self.daze -= dt; return        # you pushed him away
        P = g.pos; mx, my, mh = self.man; d = math.dist((mx, my), P)
        if not g.foot or not self.on or d > (90 if P[0] > 1409 else 42): return self.home(mx, my, dt, d)    # back into the car
        self.back = 0.
        if self.hide > 0:                                # cover: the far side of his car, for some seconds
            self.hide -= dt; e = math.copysign(2., (P[0] - self.x) * math.sin(self.h) - (P[1] - self.y) * math.cos(self.h)); tx, ty = self.x - math.sin(self.h) * e, self.y + math.cos(self.h) * e; q = math.dist((mx, my), (tx, ty))
            if q > 12 or d < 2.2: self.hide = 0.
            elif q > .4: mh = math.atan2(ty - my, tx - mx); k = min(LEGS * dt, q); self.man = (*walkable(mx + math.cos(mh) * k, my + math.sin(mh) * k), mh); return
            else: return
        if g.room and d < 6: return                      # you are in a store: he waits in front of it
        if d > 1.1: mh = math.atan2(P[1] - my, P[0] - mx); k = min(LEGS * dt, d - 1); mx, my = walkable(mx + math.cos(mh) * k, my + math.sin(mh) * k)
        self.man = (mx, my, mh)
    def home(self, mx, my, dt, far=0.):                 # he runs back to his car. Nobody jumps into it from far away, and nobody is gone while you can see him.
        self.back += dt; q = math.dist((mx, my), (self.x, self.y)); self.hide = 0.
        if q < 2.6 or self.back > (2.6 if far > 60 else 9.): self.man = None; self.back = 0.; self.wait = .5; return
        mh = math.atan2(self.y - my, self.x - mx); k = min(8.5 * dt, q); self.man = (*walkable(mx + math.cos(mh) * k, my + math.sin(mh) * k), mh)
    def park(self, dt, g):                               # he stands across the street and waits for you. When you are past him, he comes after you.
        self.v = 0.; d = math.dist((self.x, self.y), g.pos); low = self.post[1] = min(self.post[1], d); self.post[0] -= dt
        if d < 80 and not self.on and self.traits_ok(g): self.on, self.ran = 1, 0.
        if self.on and d > 105 and low > 30: self.on = 0; self.post[0] = min(self.post[0], 4.)      # you took another street
        elif low < 14 and d > 17 or self.post[0] < 0: self.post = None; self.wait = .25
    def traits_ok(self, g): return bool(g.traits)
    def hunt(self, dt, g):                               # the police car next to you, into you, or in front of you. The street is the ruler: f = metres before you, l = metres to your right.
        ex, ey = g.dir; dx, dy = self.x - g.pos[0], self.y - g.pos[1]; f, l, v = dx * ex + dy * ey, -dx * ey + dy * ex, max(0., g.speed); kind = .6 + .1 * min(4, g.hard)
        if self.role == "side": lt = self.S * (1.2 if v > 9 and self.by > .8 and self.by % 1.9 < .5 else 3.05); top = v + max(-9, min(10, (1.4 - f) * 1.3)) * (1 if f > 1.4 else .7 + kind * .3)
        elif self.role == "front": lt = self.S * 3.05 if f < 7.2 else 0.; top = v + 9 if f < 8.5 else max(8.5, v * (1.02 - .3 * kind)) if f < 15 else max(6., v * .6)
        elif g.hard > 2 and v > 10: lt = self.S * (2.5 if f < -5.2 else .95); top = v + (5 + 3 * kind if f < -5.2 else 3.)      # he comes to your back corner and pushes: your car turns
        else: lt = 0.; top = v + 5 + 4 * kind
        if g.boxT > 0 and self.role == "front" and f > 3.5: top = min(top, max(5., v * .74))
        r = on = road(self.x, self.y, math.atan2(ey, ex))
        if r: self.a, self.b = r; self.next = None
        lt = max(-4.6, min(4.6, g.lat + lt)) - g.lat; q = f + 8 + self.v * .25; return g.pos[0] + ex * q - ey * lt, g.pos[1] + ey * q + ex * lt, max(0., min(TOP + 11, top))
    def around(self, g, tx, ty, top, L, u, dx, dy):       # street cars in the way: he looks for a free lane. He sees them late when he is fast, so he does not always make it.
        ax, ay = nodes[self.a]; see = 9. + self.v * (.5 + .05 * min(8, g.hard)); O = []
        for x, y, h, v in g.cars + [(o.x, o.y, o.h, o.v) for o in g.cops if o is not self and not o.man and o.v < self.v - 5 and abs(o.x - self.x) + abs(o.y - self.y) < 60]:
            X, Y = x - ax, y - ay; f, l = X * dx + Y * dy - u, -X * dy + Y * dx
            if -4.5 < f < see and abs(l) < 7: O.append((f, l, v * (math.cos(h) * dx + math.sin(h) * dy), 2.15 + 1.2 * abs(math.cos(h) * dy - math.sin(h) * dx)))
        if not O: return tx, ty, top
        q = max(7., (tx - self.x) * dx + (ty - self.y) * dy); me = -(self.x - ax) * dy + (self.y - ay) * dx; to = -(tx - ax) * dy + (ty - ay) * dx
        def free(w): return min((max(0., f - 4.6) + max(-12., v * .7) if f > 2 or min(me, w) - r < l < max(me, w) + r and abs(l - me) > 1.2 else 60. for f, l, v, r in O if abs(l - w) < r or f < 4 and min(me, w) - .6 < l < max(me, w) + .6), default=60.)
        room = free(to)
        if room > see - 5: return tx, ty, top
        w = max((to, LANE, 0., -LANE, 3.9, -3.9), key=lambda w: free(w) - abs(w - to) * 2.2 - abs(w - me)); room = free(w)
        return ax + dx * (u + q) - dy * w, ay + dy * (u + q) + dx * w, min(top, max(2.5, room * 1.7 + 2))
    def bump(self, dt, g):                              # he did not make it: the police car hits a street car
        self.safeT = max(0., self.safeT - dt); c, s = math.cos(self.h), math.sin(self.h)
        for x, y, h, v in g.cars:
            if abs(x - self.x) > 5 or abs(y - self.y) > 5: continue
            d, nx, ny = touch(self.x, self.y, self.h, x, y, h)
            if d > 1.9: continue
            hit = (self.v * c - v * math.cos(h)) * nx + (self.v * s - v * math.sin(h)) * ny; k = min(1.9 - d, 14 * dt if self.v < 4 else 9.); self.x -= nx * k; self.y -= ny * k
            if hit < 7 or self.safeT > 0:
                if hit > 0: self.v = max(1.5, self.v - hit * .5)
                continue
            self.safeT = 3.; self.dent += 1; self.role = self.cut = None; self.cool = 3.; self.wait = 1.2 + min(1.2, hit * .05); self.v = 0.; self.ran += 5; self.x -= nx * .5; self.y -= ny * .5; self.h += math.copysign(.35, -c * ny + s * nx or 1.); g.bangs = [g.bangs[0] + 1, round(self.x + nx, 1), round(self.y + ny, 1), int(self.dent > 2)]
            if self.dent > 2: self.dent = 0; self.on = 0; self.wait = 14.; self.rest = g.t + 30; g.wrecks += 1
            return
    def step(self, dt, g):
        if self.man: self.v = 0.; return self.walk(dt, g)
        if self.post: return self.park(dt, g)
        if self.wait > 0:
            self.wait -= dt; self.v = 0.
            if g.cars and self.on: self.bump(dt, g)
            return
        P = g.pos; gap = math.dist((self.x, self.y), P); dx, dy, L = way(self.a, self.b); ax, ay = nodes[self.a]; u = (self.x - ax) * dx + (self.y - ay) * dy
        D = g.D
        if self.cut:                                     # he does not follow you: he takes another street and waits at your next corner
            n, D, t1 = self.cut; far_ = math.dist(P, nodes[n])
            if not self.on or self.role or g.foot or g.unseen > 1 or n not in g.path[:5] or g.t > t1 + 14 or far_ < 27: self.cut = None; D = g.D; g.cuts += far_ < 60 and gap < 60
            elif self.b == n and u > L - 16:
                self.v = max(0., self.v - 24 * dt); self.x += math.cos(self.h) * self.v * dt; self.y += math.sin(self.h) * self.v * dt
                if self.v < 1 and far_ < 34 + max(0., g.speed) * .55: self.cut = None; g.cuts += 1; self.v = 5.; g.tellc("cut", "A cop cuts you off.")
                return
        if self.on and not self.cut and not self.role and g.unseen < 1 and self.next is None and u < L * .5 and g.D.get(self.a, 9e9) + u < g.D.get(self.b, 9e9) + L - u - 30: self.a, self.b = self.b, self.a; dx, dy, u = -dx, -dy, L - u     # you are the other way: turn round
        if self.next is None and u > 10:
            o = [n for n in near[self.b] if n != self.a and [self.b, n] not in g.closed and [n, self.b] not in g.closed] or [self.a]
            self.next = g.rnd.choice(o) if not self.on or g.unseen > 1 and g.D.get(self.b, 0) < 45 else min(o, key=lambda n: D.get(n, 9e9) + dist(self.b, n) + (0 if n in g.path[:4] else 4))      # at the last place they saw you, they look around
        if u > L - 5: self.a, self.b, self.next = self.b, self.next if self.next is not None else self.a, None; dx, dy, L = way(self.a, self.b); ax, ay = nodes[self.a]; u = (self.x - ax) * dx + (self.y - ay) * dy
        ahead = u + 6 + self.v * .22; turn = False
        if ahead > L and self.next is not None: tx, ty = lane(self.b, self.next, max(ahead - L, 4)); e = way(self.b, self.next); turn = e[0] * dx + e[1] * dy < .5
        else: tx, ty = lane(self.a, self.b, min(ahead, L))
        if self.next is not None and L - u < 20: e = way(self.b, self.next); turn = turn or e[0] * dx + e[1] * dy < .5
        top = TOP + (min(4, (gap - 60) / 20) if gap > 60 else 0) if self.on else PATROL
        if self.on and self.ran > g.tire: top = 11.         # he can not keep up any more
        if turn: top = min(top, (10.5 if self.ran < g.tire else 7.5) if self.on else 8)
        side = abs((P[0] - self.x) * -math.sin(self.h) + (P[1] - self.y) * math.cos(self.h)); front = (P[0] - self.x) * math.cos(self.h) + (P[1] - self.y) * math.sin(self.h)
        sand = P[0] > 1409; Q = math.dist((self.x, self.y), (1400, P[1])) if sand else gap     # on the beach they park on Ocean Drive and run over the sand
        if self.on and g.foot and Q < 40 and (side < 11 or sand and Q < 26):                       # you are on foot: stop close, then run
            top = min(top, max(0, Q - (14 if sand else 7.5)) * 1.2)
            if Q < (24 if sand else 14) and self.v < 3.5: self.man = (self.x + math.sin(self.h) * 1.9, self.y - math.cos(self.h) * 1.9, self.h); return
        elif self.role: tx, ty, top = self.hunt(dt, g)
        elif self.on and gap < 42 and side < 5 and front > 0: tx, ty = P; top = min(TOP + 6, max(g.speed, 0) + max(0, gap - (6.4 if g.lead is self else 13.)) * 1.1) if self.ran < g.tire else 11       # straight behind you
        elif front > 0 and side < 2.6 and gap < 16: top = min(top, max(0, gap - 6.5))
        if self.on and self.v > 1 and not self.role and not (turn and L - u < 14) and dx * math.cos(self.h) + dy * math.sin(self.h) > .8: tx, ty, top = self.around(g, tx, ty, top, L, u, dx, dy)
        for o in g.cops:
            if o is not self:
                f = (o.x - self.x) * math.cos(self.h) + (o.y - self.y) * math.sin(self.h); s = abs((o.x - self.x) * -math.sin(self.h) + (o.y - self.y) * math.cos(self.h))
                if 0 < f < 11 and s < 2.2: top = min(top, max(0, (f - 6) * 1.4))
        self.v += max(-26 * dt, min((16 if self.role else 13 if self.on else 6) * dt, top - self.v)); w = math.atan2(ty - self.y, tx - self.x) - self.h; w = math.atan2(math.sin(w), math.cos(w)); m = max(1.2, min(3.2, self.v * .3)) * dt
        self.h += max(-m, min(m, w)); self.x += math.cos(self.h) * self.v * dt; self.y += math.sin(self.h) * self.v * dt
        for o in g.cops:                                 # police cars do not go into each other
            if o is self or abs(o.x - self.x) > 5 or abs(o.y - self.y) > 5: continue
            d, nx, ny = touch(self.x, self.y, self.h, o.x, o.y, o.h)
            if d < 1.95: k = min(1.95 - d, .35); self.x -= nx * k; self.y -= ny * k; self.v *= .94 if nx * math.cos(self.h) + ny * math.sin(self.h) > .3 else 1.
        if g.cars and self.on: self.bump(dt, g)
        if not g.foot:                                    # your car is a box: he can be next to it, but not in it
            c, s = math.cos(g.a), math.sin(g.a); dx, dy = self.x - P[0], self.y - P[1]; f, l = dx * c + dy * s, -dx * s + dy * c; q = abs(math.sin(self.h - g.a)); F, W = 4.4 - 1.2 * q, 1.76 + 1.3 * q
            if abs(f) < F and abs(l) < W:
                if self.role == 'ram' and g.hard > 2 and -4.6 < f < -1.4 and abs(l) > .3 and g.speed > 10 and g.t > g.spinT + 8: g.spinT = g.t; g.spin = [g.spin[0] + 1, 1 if l > 0 else -1]; self.role = None; self.cool = 5.; self.v *= .7; g.tellc('pit', 'He pushes your car around. Steer against it.')
                if W - abs(l) < F - abs(f): l = math.copysign(W, l)
                else:
                    if f < 0: self.v = min(self.v, max(0., g.speed) + 1)
                    f = math.copysign(F, f)
                self.x, self.y = P[0] + f * c - l * s, P[1] + f * s + l * c

CLIMB = 1, 2, 2, 3, 3, 4                                # how hard the police are in the 6 jobs of the first round: one new trick at a time (cut-off 2, push 3, box 4). Later rounds: 5 to 9
class Game(Story):
    def __init__(self, slot): self.slot = slot; self.cars = []; self.lock = threading.RLock(); self.gen = 0; self.seen = time.time(); self.rnd = random.Random(); self.start(True)
    def q(self, text, **p): return ask(text.replace("RISK", f"r{self.slot}").replace("SHUT", f"x{self.slot}").replace("(:You)", f"(:You {{id:{self.slot}}})"), **p)
    def start(self, intro=False, level=1):
        with self.lock:
            # you lost this job: the police are 2 steps easier the next time, until you win it
            same, at_ = level == getattr(self, "level", 0), getattr(self, "step", 0); self.fails = 0 if not same or at_ == 9 else self.fails + (at_ == 8)
            self.level = level; self.job, c, self.name = JOBS[(level - 1) % len(JOBS)]; self.hard = max(1, (CLIMB[level - 1] if level <= 6 else min(9, 5 + (level - 7) // 2)) - 2 * self.fails); self.store = at[c]; self.after = at[c[0] - 1, c[1]]; self.got = False; self.aim = None; self.pals, self.pal = getattr(self, "pal", 0), 0; self.fail = ""; self.hp = 1.; x, y = nodes[self.store]
            self.start_at = at[c[0] + 3, c[1]], at[c[0] + 2, c[1]]; self.shop = (x - 17, y); self.door = (x - 12.6, y - 7.1); self.desk = (self.door[0] + 1.6, self.door[1] - 5.6); self.spot = (x - 21, y - 4.2, math.pi)     # where you start, the street in front, the store door, the counter, the parked car
            self.plot(c); self.cars = []; self.carsT = 0.; self.bangs = [0, 0, 0, 0]; self.spin = [0, 0]; self.spinT = -9.; self.boxT = self.boxW = self.nextC = 0.; self.boxes = self.cuts = 0; self.told2 = set(); self.seeB = None; self.gen += 1; self.dir = (1., 0.); self.lat = 0.; self.lead = None; self.home = False; self.starT = self.goneT = self.nextB = 0.; self.eyeT = 0.; self.wrecks = self.blocks = 0; self.tire = 13 if level == 1 else min(TIRED, 16 + 5 * self.hard); self.room = self.robV = None; self.rangV = False; self.inpos = (0., 0.); self.loot = 0.; self.warned = False; self.t = 0.; self.unseen = 0.; self.there = False; self.quiet = 0.; self.easy = self.longest = 0.; self.amb = None; self.past = self.waves = 0; self.slips = 0; self.lastat = None; self.reach = None; self.rang = False; self.nextR = 0.; self.bent = -9.; self.step = 0; self.intro = intro; self.stars = 0; self.traits = ["pink jacket", "white car"]; self.outfit = OUTFITS[0]; self.bag = OUTFITS[1:]; self.know = 0.; self.closed = []; self.alert = self.lost = self.cause = self.stop = self.end = None; self.spotted = self.speed = 0; self.busy = 0.; self.nearest = 1e9; self.msg = self.ask_for(); self.robT = self.it = None; self.cash = self.took = 0.; self.heat = self.dents = 0; self.told = -9.; self.t0 = 0.; self.foot = False; self.hold = False; self.ms = {}; self.near = []; self.close = []; self.asked = False; self.drove = 0.; self.D = {}; self.Dto = None; self.note = 0
            self.q("MATCH (:Person)-[w:SAW]->(t:Trait) WHERE t.id IN $o DELETE w", o=OUTFITS[1:]); self.q("MATCH (:You)-[h:HAS]->() DELETE h"); self.q("MATCH (y:You {id:$i}), (t:Trait) WHERE t.id IN $t CREATE (y)-[:HAS]->(t)", i=self.slot, t=self.traits); self.q("MATCH ()-[r:ROAD]->() SET r.RISK = r.len, r.SHUT = false")
            self.newsafe(self.store)
            self.short = self.find("len", self.store); self.look(); self.bad0 = sum(n in self.hot for n in self.short); self.why()
            self.weigh(); self.on = self.start_at; self.path = self.toshop(self.on); self.a = math.pi; self.pos = lane(*self.on, 14)       # in the lane, not in the middle of the crossing
            self.cops = []
            while len(self.cops) < COPS:
                a = self.rnd.choice([n for n in near if dist(n, self.store) > 190]); b = self.rnd.choice(sorted(near[a])); self.cops.append(Cop(a, b, self.rnd.random() * 25))
    def shout(self):
        with self.lock:
            if self.reach is not None: self.reach = None; n = self.nat(); self.nextR = self.t + n[3] + self.rnd.random() * n[4]
    def nat(self): return NATURE[int(self.room[6]) if self.room and len(self.room) > 6 else 0]                # who the clerk is, the page says it
    def till(self): p = self.room[4:6] or (1.6, -5.6); return self.room[0] + p[0], self.room[1] + p[1]      # where you stand for the cash: each floor plan has its own place
    def inside(self): return self.room is not None and self.foot and self.step in (0, 4, 5, 6)
    def visit(self, r):                                 # the page says which store you are in: the door x, y and the way it looks. None = outside.
        with self.lock:
            if r is None:
                if self.room is not None and self.robV is not None and self.step >= 4: self.call(2); self.say("Somebody called the cops.")
                if self.room is not None: self.room = self.robV = self.reach = None
            elif self.room is None and self.foot and self.step in (0, 4, 5, 6) and self.stop is None and (math.dist(self.pos, r[:2]) < 8 or TEST):
                self.room = tuple(r); self.pos = (r[0] + r[2], r[1] + r[3]); self.speed = 0; self.inpos = (r[0], r[1] - 1); self.took = self.nextR = self.busy = 0.; self.robV = self.reach = None; self.rangV = False
    def punch(self, i):                                 # you hit an officer. Two hits and he falls.
        with self.lock:
            c = self.cops[i] if 0 <= i < len(self.cops) else None
            if c is None or not c.man or c.out > 0 or self.step not in (0, 4, 5, 6) or math.dist(c.man[:2], self.pos) > (3.2 if self.foot else 6): return
            if not self.foot:                           # you drive into him
                if abs(self.speed) > 4: c.out = 7.; self.crime("cop")
                return
            x, y, h = c.man; a = math.atan2(y - self.pos[1], x - self.pos[0]); c.man = (*walkable(x + math.cos(a) * .9, y + math.sin(a) * .9), h); c.hits += 1; self.busy = max(0., self.busy - .8)
            if c.hits >= 2: c.hits = 0; c.out = 7.; self.crime("cop")
    def shake(self, i):                                 # he holds you and you push him away: he needs a moment
        with self.lock:
            c = self.cops[i] if 0 <= i < len(self.cops) else None
            if c is None or not c.man or c.out > 0 or not self.foot or self.step not in (0, 4, 5, 6) or math.dist(c.man[:2], self.pos) > 3: return
            x, y, h = c.man; a = math.atan2(y - self.pos[1], x - self.pos[0]); c.man = (*walkable(x + math.cos(a) * 1.6, y + math.sin(a) * 1.6), h); c.daze = 1.5; self.busy = 0.
    def rammed(self, i):                                # you hit a police car hard: it stands still for a moment. After the third time it is broken.
        with self.lock:
            c = self.cops[i] if 0 <= i < len(self.cops) else None
            if c is None or c.man or self.foot or math.dist((c.x, c.y), self.pos) > 9: return
            c.dent += 1; c.role = c.post = c.cut = None; c.wait = 2.4; c.v = 0.; c.ran += 8; c.cool = 4.; d = math.dist((c.x, c.y), self.pos) or 1.; c.x += (c.x - self.pos[0]) / d * 1.7; c.y += (c.y - self.pos[1]) / d * 1.7; c.h += self.rnd.choice((-.45, .45))
            if c.dent > 2: c.dent = 0; c.on = 0; c.wait = 14.; c.rest = self.t + 30; self.wrecks += 1
    def tellc(self, k, m):                              # each trick of the cops is explained one time in each job
        if k not in self.told2 and not self.note and self.step >= 4: self.told2.add(k); self.say(m)
    def street(self, L, dt):                            # the page says where the street cars near the cops are: x, y, direction, speed. Between two messages they drive on.
        if L is not None: self.cars = [tuple(L[i:i + 4]) for i in range(0, len(L) - 3, 4)]; self.carsT = 0.
        else: self.carsT += dt; self.cars = [] if self.carsT > .6 else [(x + math.cos(h) * v * dt, y + math.sin(h) * v * dt, h, v) for x, y, h, v in self.cars]
    def team(self, dt):                                 # from the second job on: one cop takes another street to your next corner. From the fourth: three cars close you in.
        if self.foot or self.home or self.unseen > .3 or self.speed < 8 or self.step not in (4, 5, 6): self.boxT = 0.; self.boxW = 0.; return
        if self.hard > 1 and self.t > max(self.nextC, self.t0 + 6) and not any(c.cut for c in self.cops):
            self.nextC = self.t + 1.; p = self.path; go = math.dist(self.pos, nodes[p[1]]) if len(p) > 1 else 0
            for i in range(2, min(6, len(p) - 1)):
                n = p[i]; go += dist(p[i - 1], n)
                if go < 65 or math.dist(nodes[n], nodes[self.safe]) < 70: continue
                if go > 210: break
                D = far(n); L = [(D.get(c.b, 9e9) + math.dist((c.x, c.y), nodes[c.b]), i2) for i2, c in enumerate(self.cops) if c.on and not c.role and not c.man and not c.post and c.wait <= 0 and c is not self.lead and math.dist((c.x, c.y), self.pos) > 30 and c.b not in p[:i] and c.a not in p[:i]]
                if L and 25 < min(L)[0] < go * 1.15: c = self.cops[min(L)[1]]; c.cut = (n, D, self.t); c.next = None; self.nextC = self.t + max(5., 13. - self.hard); break
        R = {c.role for c in self.cops}; close = {"front", "side"} <= R and self.lead is not None
        self.boxW = self.boxW + dt if close and self.hard > 3 else max(0., self.boxW - dt)
        if self.boxT > 0:
            self.boxT -= dt
            if self.boxT <= 0 or "front" not in R:       # you braked, you rammed one, or it took too long: they need time to try again
                self.boxT = 0.; self.boxW = -9.
                for c in self.cops:
                    if c.role: c.role = None; c.cool = 3.5
        elif self.boxW > .5: self.boxT = 5.; self.boxes += 1; self.tellc("box", "They close you in. Brake hard or ram them.")
    def hunters(self, dt):                              # who comes next to you, who rams you, who gets in front of you
        c, s = math.cos(self.a), math.sin(self.a); self.dir = e = (math.copysign(1., c), 0.) if abs(c) > abs(s) else (0., math.copysign(1., s)); x, y = nodes[self.on[0]]; self.lat = -(self.pos[0] - x) * e[1] + (self.pos[1] - y) * e[0]
        can = not self.foot and self.speed > 5 and abs(self.lat) < 6 and c * e[0] + s * e[1] > .88 and self.unseen < .3; L = []
        for q in self.cops:
            q.cool = max(0., q.cool - dt); f = l = 0.
            if can and q.on and not q.man and not q.post and q.wait <= 0 and q.ran < self.tire:
                dx, dy = q.x - self.pos[0], q.y - self.pos[1]; f, l = dx * e[0] + dy * e[1], -dx * e[1] + dy * e[0]
                if -36 < f < 26 and abs(l) < 7.5 and math.cos(q.h) * e[0] + math.sin(q.h) * e[1] > .55: L.append((f, l, q)); continue
            q.role = None
        self.lead = min((q for _, _, q in L), key=lambda q: math.dist((q.x, q.y), self.pos), default=None)      # one car is close behind you, the others leave some room
        L.sort(key=lambda t: -t[0]); R = [q.role for _, _, q in L]
        for f, l, q in L:
            r = q.role; q.rt += dt
            if r is None:
                if q.cool > 0 or f < -36: continue
                r = "front" if f > 4 and "front" not in R and self.speed > 10 else "ram" if self.hard > 2 and f < -4 and "ram" not in R and self.t > self.spinT + 8 and self.speed > 10 else "side" if "side" not in R else "ram" if "ram" not in R and f < -4 else "front" if "front" not in R and self.hard > 1 and self.speed > 10 else None
                if r: q.rt = q.by = 0.; o = [k for k in (-1, 1) if abs(self.lat + k * 3.05) < 4.75]; q.S = math.copysign(1, l) if len(o) != 1 and abs(l) > .8 else (o or [-1])[0]
            elif r == "side":
                if abs(f - 1.4) < 2.6: q.by += dt
                if q.by > 4.4: r = "front" if "front" not in R and self.speed > 10 else None; q.rt = 0.; q.cool = 0. if r else 2.
                elif q.rt > 11: r = None; q.cool = 1.5
            elif r == "front":
                if q.rt > 6 or f < -3 and q.rt > 3 or self.speed < 7: r = None; q.cool = 3.
            elif abs(f) < (1.4 if self.hard > 2 and self.speed > 10 else 5.2) or q.rt > 6: r = None; q.cool = 3.2
            R.remove(q.role); R.append(r); q.role = r
    def block(self):                                    # two police cars stand across the street you will come to, behind a corner, with room to drive around them
        p = self.path; go = math.dist(self.pos, nodes[p[1]]) if len(p) > 1 else 0; bent = False
        for i in range(1, len(p) - 1):
            a, b = p[i], p[i + 1]; u = way(p[i - 1], a); w = way(a, b); bent = bent or u[0] * w[0] + u[1] * w[1] < .5
            if go > 230: return False
            if go > (75 if bent else 165) and w[2] > 38 and (a, b) not in bridge and (b, a) not in bridge and [a, b] not in self.closed and [b, a] not in self.closed and math.dist(nodes[b], nodes[self.safe]) > 85 and math.dist(nodes[a], nodes[self.safe]) > 85:
                free = sorted((c for c in self.cops if not c.on and not c.man and not c.post and math.dist((c.x, c.y), self.pos) > 150), key=lambda c: c.rest)[:2]
                if len(free) < 2: return False
                k = self.rnd.choice((-1, 1)); x, y = nodes[a]
                for c, m, e in zip(free, (13., 27.), (k, -k)): c.__init__(a, b, m, 0); c.x, c.y = x + w[0] * m - w[1] * e * 2.75, y + w[1] * m + w[0] * e * 2.75; c.h = math.atan2(w[1], w[0]) + e * 1.36; c.v = 0.; c.post = [go / 12 + 16, 1e9]
                self.blocks += 1; self.seeB = (x + w[0] * 20, y + w[1] * 20); return True
            go += w[2]
        return False
    def on_you(self): return any(c.on and (math.dist(c.man[:2] if c.man else (c.x, c.y), self.pos) < 40 or sees(c, self.pos, 80)) for c in self.cops)      # the safe place is no help while they see you
    def grab(self):                                     # the job is a car: you get into it
        with self.lock:
            if self.job != "car" or self.got or self.step not in (0, 4, 5, 6): return
            if self.step == 0 and math.dist(self.pos, self.spot[:2]) > 12: return
            self.got = True
            if "white car" in self.traits: self.q("MATCH (:You)-[h:HAS]->(:Trait {id:'white car'}) DELETE h"); self.traits.remove("white car"); self.look()
            if self.step == 0: self.robT = self.t; self.stars = 2; self.starT = self.t; self.worth(); self.go(); self.started(); self.say("Bring it to Rex.")
            self.reroute()
    def worth(self): self.cash = (2500 + 700 * self.hard) * max(.1, self.hp) + self.loot     # a broken car is worth less
    def gone(self):                                     # the red car blew up
        with self.lock:
            if self.job == "car" and self.step < 8: self.step, self.end, self.msg, self.fail, self.stars, self.cash = 8, self.t, "", "You lost the red car.", 0, 0
    def holdout(self): return (2.2 if self.foot else 5.5 if self.hard < 5 else 4.6) * (1.7 if self.level == 1 else 1)      # how long until they have you
    def crime(self, what):                              # you hit a person, a car or a police car: somebody calls the cops
        with self.lock:
            if self.step not in (0, 4, 5, 6) or self.t < self.told + 1.2 or self.inside(): return
            if self.level == 1 and self.step == 0 and what != "cop" and not self.warned:      # the first job is kind: one warning, no cops
                self.warned = True; self.told = self.t + 2; self.say("Careful! Next time they call the cops."); return
            if what == "crash":
                self.dents += 1
                if self.dents % 2: return
            self.told = self.t; self.heat += 1
            self.say("You hit a cop." if what == "cop" else "Somebody called the cops." if self.heat == 1 else "More cops are coming.")
            if self.step == 0 and not any(c.on for c in self.cops): self.t0 = self.t - 7; self.behind(1)
            else: self.call(1)
    def take(self, own):                                # you get into a car: your white car, or one from the street
        with self.lock:
            self.got = False
            if self.step >= 8 or own == ("white car" in self.traits): return
            if own: self.q("MATCH (y:You), (t:Trait {id:'white car'}) WHERE y.id = $i CREATE (y)-[:HAS]->(t)", i=self.slot); self.traits.append("white car")
            else:
                if self.step >= 4 and self.seen_by(): self.say("Cops saw you take it."); return
                self.q("MATCH (:You)-[h:HAS]->(:Trait {id:'white car'}) DELETE h"); self.traits.remove("white car")
            self.look()
            if self.step >= 4: self.reroute(); self.say("Cops know this car." if own else "Cops do not know this car.")
    def newsafe(self, frm):                             # a new safe place for each game, far from the last ones
        o = places(frm, 520, 760 if self.level == 1 else 900) or places(frm, 400, 1400) or [SAFE]; old = getattr(self, "olds", [])
        self.safe = self.rnd.choice([n for n in o if all(dist(n, q) > 200 for q in old)] or [n for n in o if dist(n, old[-1]) > 200] or o); self.olds = (old + [self.safe])[-3:]
    def go(self):                                       # two cars come from behind you
        frm = self.on[1]; d = far(frm).get(self.safe, 0)
        if west(frm) == west(self.safe) or not 360 < d < 1500: self.newsafe(frm); self.short = self.find("len", frm); self.bad0 = sum(n in self.hot for n in self.short); self.why()      # you robbed a store in another part of town
        self.step, self.t0 = 4, self.t; self.say("Lose the cops."); self.behind(min(1 + self.hard, 1 + self.greed() + (self.hard > 2)))
    def behind(self, many):
        b, a = self.on; back = sorted((n for n in near[b] if n != a), key=lambda n: -(way(n, b)[0] * math.cos(self.a) + way(n, b)[1] * math.sin(self.a)))
        free = sorted(self.cops, key=lambda c: (bool(c.man), math.dist((c.x, c.y), self.pos) < 150))      # a car near you, or one whose cop is out, does not jump away
        for c, n in zip(free, (back * 2)[:many]): m = min((m for m in near[n] if m != b), key=lambda m: abs(dist(m, b) - 80)); c.__init__(m, n, 4, 1)
    def find(self, by, frm, to=None):                   # the best way to the safe place, or to a stop before it
        t = time.perf_counter(); r = self.q(f"MATCH (a:Corner {{id:$a}}), (b:Corner {{id:$b}}) CALL algo.SPpaths({{sourceNode:a, targetNode:b, relTypes:['ROAD'], weightProp:'{by}', pathCount:1}}) YIELD path RETURN [n IN nodes(path) | n.id]", a=frm, b=to if to is not None else self.safe if self.via is None else self.via); self.ms["route"] = round((time.perf_counter() - t) * 1000, 1)
        return (json.loads(r[0][0]) if isinstance(r[0][0], str) else r[0][0]) if r else [frm]
    def look(self):                                     # who can spot me, where, and by what?
        self.by = {}
        for n, t in self.q(G.SPOT + "RETURN DISTINCT j.id, t.id"): self.by.setdefault(t, []).append(n)
        self.risky = sorted({n for l in self.by.values() for n in l}); self.hot = set(self.risky)
    def weigh(self, back=None):
        self.q("MATCH ()-[r:ROAD]->() SET r.RISK = r.len"); self.q(G.SPOT + "WITH DISTINCT j MATCH (j)<-[r:ROAD]-() SET r.RISK = r.len + 900")
        if self.near: self.q("UNWIND $c AS i MATCH (:Corner {id:i})<-[r:ROAD]-() SET r.RISK = r.RISK + 160", c=self.near)
        self.q("MATCH ()-[r:ROAD {SHUT:true}]->() SET r.RISK = 1000000")
        if back: self.q("MATCH (:Corner {id:$a})-[r:ROAD]->(:Corner {id:$b}) SET r.RISK = r.RISK + 3000", a=back[0], b=back[1])     # no U-turn at speed
    def reroute(self, force=True):
        b, a = self.on; self.weigh((a, b)); new = self.more([b] + self.find("len" if self.rex and self.ph > 2 else "RISK", a)); bad = lambda p: sum(n in self.hot or n in self.near for n in p[2:])
        # A police car may move the line a little, but never far and never often: you must get to the safe place.
        size = lambda p: sum(dist(p[i], p[i + 1]) for i in range(len(p) - 1))
        if force: self.path = new
        elif new != self.path and self.t > self.bent + 8 and bad(self.path) > bad(new) and size(new) < size(self.path) + 170: self.path = new; self.bent = self.t
        self.asked = self.t
    def why(self):
        on = [n for n in self.short if n in self.hot and dist(n, self.store) > 90]; r = self.q("MATCH (:You)-[:HAS]->(t:Trait {id:'pink jacket'})<-[:SAW]-(w:Person)-[:WATCHES]->(j:Corner) WHERE j.id IN $c RETURN j.id, count(w)", c=on) if on else []
        r.sort(key=lambda q: abs(nodes[q[0]][0] - 640)); self.cause = r[0] if r else None
    def greed(self): k = .5 + self.hard / 2; return (self.cash > 2200 * k) + (self.cash > 4200 * k)      # more cash, more cops
    def most(self):                                     # cops on you at one time. The first jobs are kind, and a crash before a robbery is a small thing.
        if self.step == 0: return min(3, self.heat) + (self.hard - 1) // 3
        if self.home: return sum(c.on for c in self.cops)           # you are at the safe place and only have to lose them: nobody new comes
        return max(1, min(2 + self.hard, 1 + self.rang + (self.t > self.t0 + 6) + self.greed() + bool(self.closed) + min(2, self.heat) + (self.hard - 1) // 2 - min(1, self.pal + self.pals)))
    def seen_by(self): return any(c.on and (math.dist((c.x, c.y), self.pos) < 12 or sees(c, self.pos, 70)) for c in self.cops)
    def change(self):                                   # the next outfit from the bag. It works when no cop looks.
        with self.lock:
            if self.outfit not in self.traits or not self.bag or not 4 <= self.step <= 6 or self.stop is not None: return
            if self.seen_by(): self.say("Cops can see you."); return
            self.q("MATCH (:You)-[h:HAS]->(t:Trait {id:$o}) DELETE h", o=self.outfit); self.traits.remove(self.outfit); self.outfit = self.bag.pop(0); self.know = 0.; self.look(); self.lost = self.t; self.step = 5
            for c in self.cops: c.on = 0; c.next = None
            self.reroute(); self.say(f"New {self.outfit}. Cops do not know you now.")
    def learn(self):                                    # a cop looked at the new outfit for too long: now they all know it, and so do the people near you
        self.know = 0.; self.traits.insert(0, self.outfit); self.q("MATCH (y:You {id:$i}), (t:Trait {id:$o}) CREATE (y)-[:HAS]->(t)", i=self.slot, o=self.outfit)
        self.q("UNWIND $c AS i MATCH (t:Trait {id:$o}), (p:Person)-[:WATCHES]->(:Corner {id:i}) WITH i, t, min(p.id) AS w MATCH (p:Person {id:w}) MERGE (p)-[:SAW]->(t)", o=self.outfit, c=[n for n in near if math.dist(nodes[n], self.pos) < 100])
        self.look(); self.say(f"Cops know your {self.outfit} now.")
    def say(self, m): self.msg = m; self.note = self.t
    def shut(self, a, b, gen):                          # Valkey told us: a bridge is blocked
        with self.lock:
            if gen != self.gen or self.step >= 8: return
            self.q("MATCH (a:Corner)-[r:ROAD]-(b:Corner) WHERE a.id = $a AND b.id = $b SET r.SHUT = true", a=a, b=b); self.closed.append([a, b]); self.alert = self.t; self.step = 6; self.reroute()
    def drive(self, x, y, a, sp, dt):                   # where the player says the car is. Too far in one step: keep the old place.
        if math.dist((x, y), self.pos) > 12 + 60 * dt and not TEST: return
        if self.inside(): self.inpos = (x, y); return   # in a store: for the cops you are still at its door
        on = road(x, y, a, 0 if self.foot else 6)
        if on is None: return
        if self.foot and on == self.on[::-1]: on = self.on                       # to look back does not change your way
        # In a crossing you are still on your street, until you make the turn on the map or leave the crossing. If not, the line jumps away just before each turn.
        if on != self.on and on != tuple(self.path[1:3]) and any(max(abs(x - nodes[n][0]), abs(y - nodes[n][1])) < 8.5 for n in self.on): on = self.on
        self.drove += math.dist((x, y), self.pos); self.pos, self.a, self.speed = (x, y), a, sp
        if on != self.on:
            old, self.on = self.on, on
            if on[0] == old[1]:                         # you passed a corner
                if self.step >= 4 and on[0] in self.hot: self.spotted += 1; self.say("Somebody spotted you."); self.call(1)
                if len(self.path) > 2 and on == tuple(self.path[1:3]): self.path = self.path[1:]
                elif self.step == 0: self.path = self.toshop(on)
                else: self.reroute()
            elif self.step == 0: self.path = self.toshop(on)
            elif on != tuple(self.path[:2]): self.reroute()
        if self.step >= 4 and math.dist(self.pos, nodes[self.safe]) < 13 and not self.hold_back():
            if self.job == "car" and not self.got:
                if not self.note: self.say("Bring the red car here.")
                return
            if self.on_you():
                if not self.home or self.t > self.homeT + 9: self.homeT = self.t; self.say("Lose the cops first.")
                self.home = True; return
            self.win()
    def toshop(self, on):                               # the way to the store, from the road you are on
        goal = self.aim if self.aim is not None else self.via if self.via is not None else self.target(); D = far(goal); p = list(on)
        while p[-1] != goal and len(p) < 60: p.append(min((n for n in near[p[-1]] if len(p) > 2 or n != p[-2]), key=lambda n: D[n] + dist(p[-1], n)))
        return p + [self.after] if p[-2] != self.after and self.aim is None and goal == self.store else p if self.aim is not None else self.more(p)
    def head(self, n):                                  # a street event: the map shows the way to this corner, -1 = back to the job
        with self.lock:
            if self.step == 0 and n < len(nodes): self.aim = n if n >= 0 else None; self.path = self.toshop(self.on)
    def wave(self):                                     # it was quiet for some seconds: a cop comes out of a side street in front of you
        p = self.path; v0 = max(self.speed, 12); go = math.dist(self.pos, nodes[p[1]]) if len(p) > 1 else 0
        for i in range(2, len(p) - 1):
            n = p[i]; go += dist(p[i - 1], n)
            if go < 70 or math.dist(nodes[n], nodes[self.safe]) < 90: continue
            if go > 150: return False
            w = way(p[i - 1], n); side = [m for m in near[n] if m not in p and abs(way(m, n)[0] * w[0] + way(m, n)[1] * w[1]) < .3 and way(m, n)[2] > 30 and [m, n] not in self.closed and [n, m] not in self.closed]
            free = [c for c in self.cops if not c.man and math.dist((c.x, c.y), self.pos) > 150]
            if not side or not free: continue
            m = self.rnd.choice(side); c = max(free, key=lambda c: (c.on, math.dist((c.x, c.y), self.pos))); hot = self.outfit in self.traits or self.hard > 2 and bool(self.traits)
            c.__init__(m, n, 4, int(hot)); c.v = 0.; c.wait = max(0., go / v0 - way(m, n)[2] / 17 - 1.2); self.amb = [c, 1e9, self.t]; self.waves += 1; self.say("A cop is in front of you."); return True
        return False
    def call(self, n):
        self.unseen = 0.; self.there = False; self.lastat = self.on[1]           # somebody told them where you are
        for c in sorted((c for c in self.cops if not c.on and self.t > c.rest), key=lambda c: math.dist((c.x, c.y), self.pos))[:n]:
            if sum(c.on for c in self.cops) < self.most(): c.on, c.lost, c.ran, c.next = 1, 0., 0., None
    def tick(self, dt, me=None):
        with self.lock:
            self.seen = time.time(); self.t += dt; T = self.t
            if self.inside() and self.hold and math.dist(self.inpos, self.till()) < 2.4 and self.took < GRAB:
                if self.robV is None: self.robV = T; self.msg = ""
                if self.robT is None: self.robT = T
                dq = dt * self.nat()[5]; more = CASH * (.5 + min(self.level, 9) / 2) * dq; self.loot += more; self.cash += more; self.took += dq
            if self.robV is not None and self.inside() and not self.rangV:      # the clerk goes for the alarm button. Stop him in time.
                if not self.nextR: self.nextR = T + self.nat()[0] + self.rnd.random() * self.nat()[1]
                if self.reach is None and T > self.nextR and self.took < GRAB: self.reach = T
                elif self.reach is not None and T > self.reach + self.nat()[2]: self.reach = None; self.rang = self.rangV = True; self.say("The alarm is on. 1 more cop comes.")
            if self.got and 4 <= self.step < 8: self.worth()
            if self.robT is not None and self.step < 4:
                if self.step == 0 and not self.inside():  # you run out with the money
                    self.job = "store"; self.stars = 2 + self.rang; self.starT = T; self.reach = None; self.reroute()      # a store in the red car job: this is the job now
                    self.robbed(); self.go(); self.started()      # the chase starts at once: no map scene
            if self.stop is not None and T > self.stop + 3.3: self.stop = None
            if self.step >= 8: return
            play = self.step >= 4 and self.stop is None
            self.plotted(dt)
            if self.step >= 8: return
            if (play or self.step == 0) and me: self.drive(*me, dt)
            if self.step >= 8: return
            if self.there and self.unseen < .3 or self.lastat is None or not any(c.on for c in self.cops): self.lastat = self.on[1]      # they only know the last place they saw you
            if self.Dto != self.lastat: self.Dto = self.lastat; self.D = far(self.lastat)
            if self.stop is None and self.step in (0, 4, 5, 6):
                self.hunters(dt); self.team(dt)
                n = max(1, math.ceil(dt / .035))
                for _ in range(n):
                    for c in self.cops: c.step(dt / n, self)
            G2 = [(math.dist((c.x, c.y), self.pos), c) for c in self.cops]; ch = [c for _, c in G2 if c.on]
            if (play or self.step == 0 and self.heat) and not self.inside():
                pink = self.outfit in self.traits
                eye = any(c.on and (d < 18 or sees(c, self.pos, 95)) for d, c in G2); self.there = bool(ch) and (self.there or eye or any(math.dist((c.x, c.y), nodes[self.lastat]) < 24 for c in ch)); self.unseen = 0. if eye or not self.there else self.unseen + dt      # the clock starts when a cop is at the place
                self.eyeT += dt * bool(eye and play)
                self.know = 0. if pink or not play else self.know + dt if any(c.on and sees(c, self.pos, 32) for c in self.cops) else max(0., self.know - dt * .5)
                if self.know > 3.5: self.learn()
                if self.unseen > (HIDE if self.hard > 1 and not self.home else 5.): self.slips += 1; self.unseen = 0.; ch = []; [setattr(c, "on", 0) or setattr(c, "rest", T + 9) for _, c in G2 if c.on]
                for d, c in G2:
                    if c.on: c.ran += dt * (3 if self.home else 1); c.on = int(c.ran < self.tire or c.man is not None or c.ran < self.tire + 14 and (d < 45 or sees(c, self.pos, 70))); c.rest = T + 9; c.wait = max(c.wait, 0 if c.on else 5.)     # a cop gets tired after a while and falls back. He gives up when he can not see you any more, so each chase has an end
                    elif T > c.rest and sees(c, self.pos, 38 if pink else 16) and T > self.t0 + 3 and len(ch) < self.most() and (self.lost is None or T > self.lost + 6): c.on, c.lost, c.ran, c.next = 1, 0., 0., None
                if self.foot: hands = min((math.dist(c.man[:2], self.pos) for c in self.cops if c.man and c.out <= 0 and c.daze <= 0), default=1e9); self.busy = self.busy + dt * 1.2 if hands < 1.9 else max(0., self.busy - dt * 1.5)
                else: close = min((d for d, c in G2 if c.on and c.wait <= 0), default=1e9); self.busy = self.busy + dt if close < 8.5 and abs(self.speed) < 3 else max(0., self.busy - dt * 2)
                if self.busy > self.holdout(): self.step, self.end, self.msg, self.stars, self.cash = 8, T, "Busted.", 5, 0; return
                k = next((i for i in range(1, len(self.path) - 1) if (self.path[i], self.path[i + 1]) in bridge or (self.path[i + 1], self.path[i]) in bridge), None)
                if play and not self.closed and k is not None and 2 <= k <= 4 and T > self.t0 + 8 and self.alert is None: self.alert = T; v.publish(RADIO, json.dumps([self.path[k], self.path[k + 1], self.slot, self.gen]))
                if self.step == 5 and self.stop is None and self.closed: self.step = 6
                self.quiet = 0. if ch or not play or not self.traits else self.quiet + dt      # people still know your jacket or your car: after some time somebody calls. Change both and you are free.
                if self.quiet > 14 and not self.home: self.quiet = 0.; self.call(1 + (self.hard > 2)); self.say(f"Somebody saw your {self.traits[0]}.")
                want = min(5, 2 + self.hard + self.rang, max(1 + sum(c.on and not c.post for c in self.cops), 3 + self.rang if self.closed and T < self.alert + 12 else 1)); had = any(c.on for c in self.cops)
                self.goneT = 0. if had else self.goneT + dt
                if want > self.stars and T > self.starT + 3.2: self.stars += 1; self.starT = T; self.top = max(getattr(self, "top", 0), self.stars)      # one star at a time
                elif not had and (self.goneT > 6. or self.lost == T) and self.stars > 1: self.stars = 1; self.starT = T      # the stars go only when nobody is after you any more
                tight = eye or any(d < 45 for d, c in G2 if c.on); self.easy = 0. if tight or not play else self.easy + dt; self.longest = max(self.longest, self.easy)
                if play and WAVES and not self.home and self.easy > max(4.5, 7.5 - self.hard * .5) and T > self.t0 + 8 and self.unseen <= .25 and not self.amb and self.wave(): self.easy = 0.
                if play and WAVES and not self.home and self.stars >= 3 and not self.foot and T > max(self.nextB, self.t0 + 9) and self.unseen < .25 and self.speed > 8: self.nextB = T + (22 - 2 * min(4, self.hard) if self.block() else 1.5)
                if self.seeB and (self.foot or math.dist(self.seeB, self.pos) > 300): self.seeB = None      # the page says it, when the police cars are in the picture
                if self.amb:                            # did you get past?
                    c, low, t1 = self.amb; d = math.dist((c.x, c.y), self.pos); self.amb[1] = low = min(low, d)
                    if low < 45 and d > 62: self.past += 1; self.amb = None
                    elif T > t1 + 16: self.amb = None
                if self.step == 0 and not ch and T > self.told + 6: self.heat = self.stars = 0; self.say("You lost them. " + self.ask_for())
            v.execute_command("GEOADD", f"police:{self.slot}", *[q for i, c in enumerate(self.cops) for q in (c.x * 1e-5, c.y * 1e-5, i)]); t = time.perf_counter()
            r = v.execute_command("GEOSEARCH", f"police:{self.slot}", "FROMLONLAT", self.pos[0] * 1e-5, self.pos[1] * 1e-5, "BYRADIUS", 190, "m", "ASC"); self.ms["near"] = round((time.perf_counter() - t) * 1000, 1)
            self.close = [int(n) for n in r]; self.near = sorted({n for i in self.close if not self.cops[i].on or self.amb and self.cops[i] is self.amb[0] for n in (self.cops[i].a, self.cops[i].b)} - set(self.on))
            if play and not self.inside() and T - (self.asked or 0) > .8 and all(math.dist(self.pos, nodes[n]) > q for n, q in zip(self.on, (9, 18))): self.reroute(False)      # never while you turn
            if self.note and T > self.note + 2.4: self.msg = ""; self.note = 0
    def turn(self):
        P = self.path
        if len(P) < 2: return ["arrive", 0]
        d = math.dist(self.pos, nodes[P[1]])
        for k in range(1, len(P) - 1):
            a, b, c = (nodes[n] for n in P[k - 1:k + 2]); x = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
            if x: return ["right" if x > 0 else "left", round(d)]
            d += math.dist(b, c)
        return ["arrive", round(d)]
    def state(self):
        with self.lock:
            C = [[round(c.x, 2), round(c.y, 2), round(c.h, 3), c.on] for c in self.cops]
            for a, b in self.closed:                    # two cars across the bridge
                (x, y), (z, w) = nodes[a], nodes[b]; h = math.atan2(w - y, z - x); m = ((x + z) / 2, (y + w) / 2); C += [[m[0] - math.sin(h) * k, m[1] + math.cos(h) * k, h + math.pi / 2, 1] for k in (-2.6, 2.6)]
            return dict(t=round(self.t, 3), step=self.step, gen=self.gen, cut=0, msg=self.msg, pos=[round(q, 2) for q in self.pos], a=round(self.a, 3), v=round(self.speed, 1), stars=self.stars, stop=self.stop is not None or 1 <= self.step <= 3, rob=[1, round(self.t - self.robV, 3)] if self.robV is not None else [1, round(self.t - self.robT, 3)] if self.robT is not None and not self.step else None, left=round(1 - self.took / GRAB, 2), men=[[*(round(q, 2) for q in c.man), i, int(c.out > 1.5), 2 if c.hide > 0 and c.out <= 0 else 0] for i, c in enumerate(self.cops) if c.man], cash=round(self.cash), level=self.level, seen=self.step >= 4 and self.seen_by(), it=self.it, job=self.job, name=self.name, store=self.store, safe=self.safe, spot=self.spot, got=self.got, fail=self.fail, shop=math.dist(self.pos, self.shop) < 15, turn=self.turn(), short=self.short if self.step < 4 else [], route=self.path, risky=self.risky, cops=C, closed=self.closed, traits=["pink jacket" if t == self.outfit else t for t in self.traits], outfit=self.outfit, known=self.outfit in self.traits, bag=len(self.bag), next=self.bag[0] if self.bag else None,
                        bad=self.bad0, cause=self.cause, ms=self.ms, alert=self.alert if self.closed else None, lost=self.lost, spotted=self.spotted, home=self.home, eye=round(self.eyeT, 1), blocks=self.blocks, wall=self.seeB, wrecks=self.wrecks, bang=self.bangs, spin=self.spin, cuts=self.cuts, boxes=self.boxes, bad0=self.bad0, end=self.end, t0=getattr(self, "t0", 0), busy=round(self.busy, 2), grab=round(min(1, self.busy / self.holdout()), 2), hid=round(min(1, self.unseen / HIDE), 2) if self.unseen > .25 else None, look=nodes[self.lastat] if self.unseen > .25 and self.lastat is not None else None, slips=self.slips, story=self.tale(), reach=self.reach is not None, rang=self.rangV if self.room else self.rang, past=self.past)

games, door = {}, threading.Lock()
def join(sid):
    with door:
        if sid in games: return games[sid]
        for k in [k for k, g in games.items() if time.time() - g.seen > IDLE]: del games[k]
        free = set(range(SLOTS)) - {g.slot for g in games.values()}
        if not free: return None
        games[sid] = g = Game(min(free)); return g
def listen():
    s = v.pubsub(); s.subscribe(RADIO)
    for m in s.listen():
        if m["type"] == "message":
            a, b, slot, gen = json.loads(m["data"])
            for g in list(games.values()):
                if g.slot == slot: g.shut(a, b, gen)
