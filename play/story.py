"""The story: 6 jobs, each one from a person. The rules that decide a win are here, the page only shows them and says what you did.
Mia brings you to Rex. Rex needs a car, a tool, cash and a crew for one big store. Then he takes all the money, and you stop him.
A job is a kind, and `ph` is how far you are in it (0 = nobody has told you yet). FalkorDB still finds each way: `via` is a stop before the safe place.
  store   1 rob any store
  car     1 go to the red car, 2 you drive it, 3 it has a tracker: the cops see you, 4 the tracker is out
  box     1 bring the box in time, 2 somebody told the cops: a new place
  driver  1 bring Max to the store, 2 wait, 3 he comes out of another door, 4 he is in the car
  friend  1 go to the gang and win the fight, 2 Max is free, 3 he is in the car: the gang comes after you
  big     1 rob the big store, 2 get away, 3 Rex drives off with the money, 4 he stopped
To add a job: a new line in JOBS (game.py and sf_city.py), its phases here (begin, plotted, hold_back), its words and people in story.js."""
import math
import game as M
from city import at, nodes, near, dist, bridge
WHO = dict(store="Mia", car="Rex", box="Sam", driver="Max", friend="Mia", big="Rex")
PAY = dict(box=(1800, 600), driver=(2400, 700), friend=(2000, 700))      # cash: the first number, and more for each level
SIDE = 6.1                                              # metres from the middle of the street to the people on the sidewalk

def rail(p):                                            # corners -> points about 1 m apart in the right lane, with round turns
    out = []
    for i in range(len(p) - 1):
        dx, dy, L = M.way(p[i], p[i + 1]); last = i == len(p) - 2; out += [M.lane(p[i], p[i + 1], u) for u in range(9 if i else 0, int(L - (0 if last else 9)) + 1)]
        if last: break
        a, b = M.lane(p[i], p[i + 1], L - 9), M.lane(p[i + 1], p[i + 2], 9); c = (b[0], a[1]) if dx else (a[0], b[1]); n = max(4, int((math.dist(a, c) + math.dist(c, b)) * .85))
        out += [tuple((1 - t) ** 2 * a[k] + 2 * t * (1 - t) * c[k] + t * t * b[k] for k in (0, 1)) for t in (j / n for j in range(1, n))]
    return out

class Rider:                                            # a car on a line of points, 1 m apart: Rex, or a gang car on the way you drove
    def __init__(self, L, d=0.): self.L = L; self.d = d; self.v = 0.; self.hits = self.rams = 0; self.hitT = self.ramT = -9.; self.slow = 0.; self.out = False
    def at(self, more=0.):
        i = max(0., min(len(self.L) - 1.001, self.d + more)); k = int(i); f = i - k; a, b = self.L[k], self.L[k + 1]; return a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f
    def look(self): a, b = self.at(-1.6), self.at(1.6); return math.atan2(b[1] - a[1], b[0] - a[0])
    def bend(self):                                     # how much the line turns in the next 16 m
        a, b, c = self.at(), self.at(8), self.at(16); q = math.atan2(c[1] - b[1], c[0] - b[0]) - math.atan2(b[1] - a[1], b[0] - a[0]); return abs(math.atan2(math.sin(q), math.cos(q)))
    def go(self, top, dt): self.v += max(-18 * dt, min(10 * dt, top - self.v)); self.v = max(0., self.v); self.d = min(len(self.L) - 1.01, self.d + self.v * dt)
    def show(self): x, y = self.at(); return [round(x, 2), round(y, 2), round(self.look(), 3), round(self.v, 1), self.hits, self.rams, int(self.out)]

class Story:
    def plot(self, c):                                  # a new game: who gives the job, and where
        self.kind, self.ph, self.phT, self.done = self.job, 0, 0., False; self.clock = self.via = self.mark = self.rex = self.drop = self.den = None; self.mob = []; self.trail = []; self.downs = 0; self.downT = self.stay = self.farT = 0.; self.shopAt = None; self.warn = False; self.tail = None
        if self.job == "big": self.job = "store"
        x, y = nodes[self.start_at[0]] if self.kind == "store" else nodes[self.start_at[1]]; self.host = (x - (19 if self.kind == "store" else 24), y - SIDE); self.hostN = self.start_at[1] if self.kind == "store" else at[c[0] + 1, c[1]]
    def target(self):                                   # the corner the line on the map goes to, before the crime
        if self.ph == 0 and self.kind != "store": return self.hostN
        return {"box": self.drop, "friend": self.den}.get(self.kind) if self.ph > 0 and self.kind in ("box", "friend") else self.store
    def deal(self):                                     # you talk to the person: the job starts
        with self.lock:
            if self.ph != 0 or self.step != 0 or math.dist(self.pos, self.host) > 13: return
            self.ph, self.phT, k = 1, self.t, self.kind
            if k in ("box", "friend"):
                D = M.far(self.on[1]); lo, hi = (380, 520) if k == "box" else (200, 300)
                n = self.rnd.choice([n for n, d in D.items() if lo <= d <= hi and len(near[n]) > 3 and M.west(n) == M.west(self.on[1])] or [n for n, d in D.items() if lo <= d <= hi])
                if k == "box": self.drop = n; self.mark = nodes[n]; self.whole = D[n]; self.clock = D[n] / 9 + 22; self.hp = 1.
                else: b = min(near[n], key=lambda m: -D[m]); self.den = n; self.tail = b; w = M.way(n, b); x, y = nodes[n]; self.mark = (x + w[0] * 19 - w[1] * SIDE, y + w[1] * 19 + w[0] * SIDE)
            elif k == "driver": self.mark = self.shop
            self.aim = None; self.path = self.toshop(self.on); self.say(self.ask_for())
    def ask_for(self):
        if self.ph == 0 and self.kind != "store": return f"Talk to {WHO[self.kind]}."
        if self.ph > 1: return "Get Max." if self.kind == "driver" else "Max is free. Take him to the car." if self.kind == "friend" else ""
        return dict(store="Rob a store. Any store.", car="Steal the red car.", box="Bring the box in time.", driver="Drive Max to the store.", friend="Go to the gang.", big="Rob the big store.")[self.kind]
    def flop(self, why): self.step, self.end, self.msg, self.fail, self.stars, self.cash, self.mob, self.clock = 8, self.t, "", why, 0, 0, [], None
    def robbed(self):                                   # you run out of a store with the money. In another job this is your own thing: the story waits.
        if self.kind == "store": self.ph = 1; return
        if self.kind == "big" and self.shopAt and math.dist(self.shopAt, nodes[self.store]) < 60: self.ph = 2; return
        self.ph = -1; self.clock = self.mark = self.via = self.tail = None; self.mob = []
    def started(self):                                  # the chase begins, after go() found the safe place
        if self.kind == "car" and self.got: self.ph, self.phT = 2, self.t
        if self.kind == "big" and self.ph == 2:
            self.stars = 5; self.heat = max(self.heat, 2); self.pal = 1; last = self.find("len", self.on[1])[-2:]
            n = self.rnd.choice([m for m in near[self.safe] if m not in last] or list(near[self.safe])); far_ = [m for m, d in M.far(n).items() if 420 < d < 800]; way = self.find("len", n, self.rnd.choice(far_)); way = way if self.safe not in way else [n]
            self.rex = Rider(rail(self.on_from(way)), 17.)
    def more(self, p): return p + [self.tail] if self.tail is not None and len(p) > 1 and p[-1] != self.tail and p[-2] != self.tail else p      # the line goes a bit past the corner, to the place itself
    def on_from(self, way):                             # Rex drives on for ever: he takes more corners when his way ends
        p = [self.safe, *way]
        while len(p) < 60: o = [m for m in near[p[-1]] if m != p[-2]] or [p[-2]]; p.append(self.rnd.choice([m for m in o if m not in p[-6:] and len(near[m]) > 2] or o))
        return p
    def run_now(self, stars, say):                      # the police know: a new safe place from here, and the chase
        self.newsafe(self.on[1]); self.short = self.find("len", self.on[1]); self.bad0 = sum(n in self.hot for n in self.short); self.robT = self.t; self.clock = self.mark = self.via = self.tail = None
        self.go(); self.stars = stars; self.starT = self.t; self.reroute(); self.say(say)
    def pay(self): a, b = PAY[self.kind]; return (a + b * min(self.level, 9)) * (max(.1, self.hp) if self.kind == "box" else 1)
    def plotted(self, dt):                              # each moment of a job, before the police move
        if self.room: self.shopAt = self.room[:2]
        k, p, T, P = self.kind, self.ph, self.t, self.pos
        if p < 1: return
        # a stop that the story asks for is no bust: Max gets in, Sam takes the tracker out, Rex gives the money back
        near_ = self.mark is not None and math.dist(P, self.mark) < 12
        if not self.foot and (k in ("driver", "car") and (p == 3 and near_ or p == 4 and T < self.phT + 4) or k == "big" and p == 4 and T < self.phT + 6): self.busy = 0.
        if self.clock is not None: self.clock = max(0., self.clock - dt)
        if k == "car" and self.got:
            if self.hp < .5 and not self.warn: self.warn = True; self.say("Careful! Rex wants the car in one piece.")
            if self.hp < .25: return self.flop("The red car is too broken. Rex does not want it.")
            if p == 2 and T > self.phT + 7:
                D = M.far(self.on[1]); W = self.path[2:]; o = [n for n in W if 110 < D[n] < 280 and dist(n, self.safe) > 110] or [n for n, d in D.items() if 110 < d < 240 and dist(n, self.safe) > 110]
                n = o[0] if o[0] in W else self.rnd.choice(o); b = min((m for m in near[n]), key=lambda m: -D[m]); w = M.way(n, b); x, y = nodes[n]; self.via, self.tail = n, b; self.mark = (x + w[0] * 18 - w[1] * 3.3, y + w[1] * 18 + w[0] * 3.3)
                self.ph, self.phT = 3, T; self.reroute(); self.call(1); self.say("The car has a tracker! The cops see you.")
        if k == "car" and self.ph == 3 and self.step >= 4:      # they always know where the car is
            self.unseen = 0.
            if T > self.phT + 6: self.phT = T; self.call(1)
        if k == "box":
            self.cash = self.pay() if p == 2 else 0
            if self.hp <= 0: return self.flop("The box broke. Do not hit things.")
            if self.clock is not None and self.clock <= 0: return self.flop("Too late. Sam could not wait any more.")
            if p == 1 and self.step == 0 and M.far(self.on[1])[self.drop] < self.whole * .5:
                left = self.clock; self.ph, self.phT = 2, T; self.run_now(2, "Somebody told the cops! Go to the new place."); self.clock = left + M.far(self.on[1])[self.safe] / 9 + 45
        if k == "driver":
            if p == 1 and self.step == 0:
                self.stay = self.stay + dt if not self.foot and abs(self.speed) < 2 and math.dist(P, self.shop) < 15 else 0.
                if self.stay > .5: self.ph, self.phT, self.stay = 2, T, 0.; self.say("Wait here for Max.")
            elif p == 2:
                if math.dist(P, self.shop) > 55: return self.flop("You left Max alone.")
                if T > self.phT + 11:                   # he is late, and then he is somewhere else
                    o = [n for n in near[self.after] if n not in (self.store, at.get((M.cell_of[self.after][0] - 1, M.cell_of[self.after][1])))] or list(near[self.after]); n = self.rnd.choice(o); w = M.way(self.after, n); x, y = nodes[self.after]
                    self.via = self.after; self.mark = (x + w[0] * 20 - w[1] * SIDE, y + w[1] * 20 + w[0] * SIDE); self.tail = n; self.ph, self.phT, self.clock = 3, T, 38.; self.path = self.toshop(self.on); self.heat = 2; self.t0 = T - 7; self.call(1) if any(c.on for c in self.cops) else self.behind(1); self.stars = 1; self.starT = T; self.say("Max is at another door! Get him.")
            elif p == 3:
                if self.clock <= 0: return self.flop("Too late. The cops have Max.")
                self.stay = self.stay + dt if not self.foot and abs(self.speed) < 4 and math.dist(P, self.mark) < 11 else 0.      # slow is enough
                if self.stay > 1: self.ph, self.phT, self.via = 4, T, None; self.cash = self.pay(); self.pal = 1; self.run_now(3, "Max has the cash. Lose the cops.")
        if k == "friend":
            if p == 2:
                self.stay = self.stay + dt if not self.foot and abs(self.speed) < 2.5 and math.dist(P, self.mark) < 34 else 0.
                if self.stay > 1.5:
                    self.ph, self.phT = 3, T; self.cash = self.pay(); b, a = self.on; back = [n for n in near[b] if n != a] or [a]; n = back[0]
                    self.trail = rail([n, b, a]); i = min(range(len(self.trail)), key=lambda i: math.dist(self.trail[i], P)); self.trail = self.trail[:i + 1] + [P]; self.tv = [14.] * len(self.trail); self.mob = [Rider(self.trail, max(0., i - 34.)), Rider(self.trail, max(0., i - 48.))]; self.run_now(2, "The gang comes after you! Get away."); self.goT = T
            elif p == 3: self.follow(dt)
        if k == "big" and p == 3:
            r = self.rex; d = math.dist(P, r.at()); r.slow = max(0., r.slow - dt); top = 9. if d > 95 else 15. if d > 60 else 20. if d > 28 else 22.5
            if T > self.phT + 45: top *= .8 if T < self.phT + 75 else .6      # his car is broken by now
            if T < self.phT + 2.2: top = 0.
            if r.bend() > .35: top = min(top, 11.)
            if r.slow: top = min(top, 7.)
            r.go(top, dt); self.farT = self.farT + dt if d > 170 else 0.; self.mark = r.at(); n = next((n for n in M.road(*r.at(), r.look())[1:]), None) if M.road(*r.at(), r.look()) else self.via
            if n != self.via and n is not None: self.via = n; self.reroute()
            if self.farT > 9 or T > self.phT + 170: return self.flop("Rex got away with the money.")
        elif k == "big" and p == 4: self.rex.go(0., dt); self.mark = self.rex.at()
    def follow(self, dt):                               # the gang cars drive where you drove. They get tired, or you break them.
        P, T, L = self.pos, self.t, self.trail
        d = math.dist(P, L[-1])
        for _ in range(min(40, int(d))): x, y = L[-1]; q = math.dist(P, (x, y)) or 1.; L.append((x + (P[0] - x) / q, y + (P[1] - y) / q)); self.tv.append(max(6., abs(self.speed)))      # a point for each metre
        end = len(L) - 1; near_ = False; n0 = len(self.mob_on())
        for i, r in enumerate(self.mob):
            if r.out: r.v = 0.; continue
            gap = end - r.d; r.slow = max(0., r.slow - dt); room = 5.2 + 7.5 * i if T > r.ramT + 3.2 or i else 13.; top = max(0., abs(self.speed) + max(-9., min(9., (gap - room) * .5))); top = min(top, 25. + .3 * self.hard, self.tv[min(end, int(r.d))] + 6)
            tired = T > self.goT + 20 + 2 * min(9, self.hard) + 7 * i       # his car can not keep up any more
            if tired: top = min(top, 12.)
            if r.slow: top = min(top, 4.)
            r.go(top if gap > 4.6 else 0., dt); d = math.dist(r.at(), P); near_ = near_ or d < 10
            if d < 6.4 and T > r.ramT + 4 and r.v > 5 and not self.foot: r.ramT = T; r.rams += 1
            if gap > (60 if tired else 95) and d > 50: r.out = True
        if n0 and not self.mob_on(): self.say("You lost the gang.")
        elif len(self.mob_on()) < n0: self.say("1 gang car is gone.")
        self.stay = self.stay + dt if near_ and abs(self.speed) < 3 else max(0., self.stay - 2 * dt)
        if self.stay > 5.5: return self.flop("The gang got you. Do not stop.")
    def mob_on(self): return [r for r in self.mob if not r.out]
    def down(self):                                     # one of the gang is on the ground
        with self.lock:
            if self.kind != "friend" or self.ph != 1 or math.dist(self.pos, self.mark) > 60 or self.t < self.downT + .3: return
            self.downs += 1; self.downT = self.t
            if self.downs >= 3: self.ph, self.phT, self.stay = 2, self.t, 0.; self.say("Max is free. Take him to the car.")
    def beaten(self):                                   # the gang knocked you out
        with self.lock:
            if self.kind == "friend" and self.ph == 1 and self.step == 0 and math.dist(self.pos, self.mark) < 60: self.flop("The gang beat you. Hit with H and block with Q.")
    def fixed(self):                                    # you stop at the paint shop and take the tracker out
        with self.lock:
            if self.kind != "car" or self.ph != 3 or not self.got or self.foot or abs(self.speed) > 3.5 or math.dist(self.pos, self.mark) > 11 or not 4 <= self.step < 8: return
            self.ph, self.phT = 4, self.t; self.via = self.tail = self.mark = None; self.busy = 0.; self.reroute(); self.say("No more tracker. Now lose the cops.")
    def hit(self, i):                                   # you drive into Rex (9) or into a gang car (0, 1)
        with self.lock:
            r = self.rex if i == 9 and self.kind == "big" and self.ph == 3 else self.mob[i] if self.ph == 3 and i < len(self.mob) else None
            if r is None or r.out or self.t < r.hitT + 1.2 or math.dist(self.pos, r.at()) > 9 or self.foot: return
            r.hits += 1; r.hitT = self.t; r.slow = 1.1 if i == 9 else 2.
            if i == 9 and r.hits >= 3: self.ph, self.phT = 4, self.t; self.say("Rex stopped. Take the money.")
            elif i == 9: self.say(f"Good! {3 - r.hits} more.")
            elif r.hits >= 2: r.out = True; self.say("1 gang car is broken." if self.mob_on() else "You lost the gang.")
    def loot_back(self):                                # E at Rex's car
        with self.lock:
            if self.kind == "big" and self.ph == 4 and self.step < 8 and math.dist(self.pos, self.rex.at()) < 10: self.win()
    def hold_back(self):                                # at the safe place: is there something you still have to do?
        why = "The tracker is still on." if self.kind == "car" and self.ph == 3 else "Lose the gang first." if self.kind == "friend" and self.mob_on() else "Bring the box with the car." if self.kind == "box" and self.foot else ""
        if why and self.t > self.phW + 6: self.phW = self.t; self.say(why); self.home = self.home or self.kind == "friend"; self.homeT = self.t
        return bool(why) or self.kind == "big" and self.ph in (3, 4)
    phW = -9.
    def win(self):
        if self.kind == "big" and self.ph == 2:         # Rex waits there. He takes the bag and drives off.
            self.ph, self.phT, self.home = 3, self.t, True; self.mark = self.rex.at(); self.stars = 0; self.say("Rex takes the money! Stop his car.")
            for c in self.cops: c.on = 0; c.rest = self.t + 40
            self.quiet = 0.; self.via = next(iter(M.road(*self.rex.at(), self.rex.look())[1:])); self.reroute(); return
        self.done = self.ph != -1; self.step, self.end, self.stars, self.msg, self.path, self.mob, self.clock = 9, self.t, 0, "You got away.", [], [], None
    def tale(self):
        f = lambda q: [round(q[0], 2), round(q[1], 2)] if q else None
        return dict(k=self.kind, ph=self.ph, host=f(self.host), to=f(self.mark), clock=round(self.clock, 1) if self.clock is not None else None, mob=[r.show() for r in self.mob], rex=self.rex.show() if self.rex else None, downs=self.downs, done=self.done)
