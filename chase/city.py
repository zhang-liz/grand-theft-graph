"""One city for the map and the 3D view. Places are in metres. A corner every 40 m, water with four bridges."""
import math, random
CELL, GW, GH = 40, 36, 21
BRIDGES = [3, 8, 13, 18]                       # rows with a bridge
def water(gx, gy): return gx == (18 if gy < 11 else 19) or (gx in (18, 19) and gy in (10, 11)) or math.hypot((gx - 7) / 4.2, (gy - 21.5) / 3.6) < 1 or math.hypot((gx - 0) / 3.2, (gy + .5) / 2.6) < 1
at, nodes = {}, []
for gy in range(GH):
    for gx in range(GW):
        if not water(gx, gy): at[gx, gy] = len(nodes); nodes.append((gx * CELL, gy * CELL))
cell_of = {n: g for g, n in at.items()}
edges = {}                                      # (a, b) -> True for a fast avenue
for (gx, gy), a in at.items():
    for dx, dy in ((1, 0), (0, 1)):
        b = at.get((gx + dx, gy + dy))
        if b is not None: edges[a, b] = gy % 5 == 3 if dx else gx % 5 == 2
bridge = []
for r in BRIDGES:
    w = min(x for x in range(12, 24) if (x, r) not in at); e = next(x for x in range(w, 24) if (x, r) in at)
    a, b = at[w - 1, r], at[e, r]; edges[a, b] = True; bridge.append((a, b))
near = {}
for a, b in edges: near.setdefault(a, set()).add(b); near.setdefault(b, set()).add(a)
blocks = [[x, y] for x in range(GW - 1) for y in range(GH - 1) if all(c in at for c in ((x, y), (x + 1, y), (x, y + 1), (x + 1, y + 1)))]
STORE, SAFE = at[26, 9], at[13, 8]
def dist(a, b): return math.dist(nodes[a], nodes[b])
rnd = random.Random(4)
length = {}
for a, b in edges: length[a, b] = round(dist(a, b) * (.8 if edges[a, b] else 1) + rnd.random() * .5, 2)
