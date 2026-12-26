"""San Francisco for the game: real street order and real heights (USGS, sf/corners.json), on the same 40 m squares as Miami. Same names as chase/city.py."""
import json, math, pathlib, random
D = json.loads((pathlib.Path(__file__).resolve().parent / "sf" / "corners.json").read_text())
CELL, GW, GH = 40, len(D["cols"]), len(D["rows"])
ELEV = D["elev_m"]
# the water front runs from the north west to the south east: the last street corner on land, for each row
LAST = [23, 24, 25, 25, 27, 28, 28, 29, 29, 30, 30, 31, 31, 32, 32, 32, 32, 32, 32, 32, 32]
def water(gx, gy): return gx > LAST[gy]
at, nodes = {}, []
for gy in range(GH):
    for gx in range(GW):
        if not water(gx, gy): at[gx, gy] = len(nodes); nodes.append((gx * CELL, gy * CELL))
cell_of = {n: g for g, n in at.items()}
FASTR, FASTC = (3, 6, 12, 18), (3, 7, 14, 25)            # Bay, Lombard, Broadway, California. Divisadero, Fillmore, Van Ness, Kearny
edges = {}
for (gx, gy), a in at.items():
    for dx, dy in ((1, 0), (0, 1)):
        b = at.get((gx + dx, gy + dy))
        if b is not None: edges[a, b] = gy in FASTR if dx else gx in FASTC
# no river here: the cops close a street between Van Ness and Polk. Every way from the east side to the west side uses one of them.
bridge = [(at[14, r], at[15, r]) for r in sorted(range(GH), key=lambda r: (r not in (3, 8, 11, 18), r))]
BRIDGES = []
near = {}
for a, b in edges: near.setdefault(a, set()).add(b); near.setdefault(b, set()).add(a)
blocks = [[x, y] for x in range(GW - 1) for y in range(GH - 1) if all(c in at for c in ((x, y), (x + 1, y), (x, y + 1), (x + 1, y + 1)))]
STORE, SAFE = at[24, 9], at[8, 10]                       # Grant and Union, North Beach. Webster and Green, Cow Hollow
JOBS = [("store", (24, 9), "24H STORE"), ("car", (27, 14), "red car"), ("box", (18, 9), "box"), ("driver", (23, 14), "LIQUOR"), ("friend", (20, 2), "friend"), ("big", (26, 18), "BAY MART")]
def dist(a, b): return math.dist(nodes[a], nodes[b])
rnd = random.Random(4)
length = {}
for a, b in edges: length[a, b] = round(dist(a, b) * (.8 if edges[a, b] else 1) + rnd.random() * .5, 2)
def high(scale=.46, step=9.5):
    """Heights for the picture. The squares are smaller than real blocks, so the hills are lower too, and no block climbs more than `step`."""
    H = [[max(1.2, ELEV[y][x if not water(x, y) else LAST[y]] * scale) if not water(x, y) else 1.2 for x in range(GW)] for y in range(GH)]
    for _ in range(400):
        most = 0
        for y in range(GH):
            for x in range(GW):
                for u, w in ((x + 1, y), (x, y + 1)):
                    if u < GW and w < GH:
                        d = H[w][u] - H[y][x]
                        if abs(d) > step: k = (abs(d) - step) / 2 * (1 if d > 0 else -1); H[w][u] -= k; H[y][x] += k; most = max(most, abs(k))
        if most < .01: break
    return [[round(v, 2) for v in r] for r in H]
if __name__ == "__main__":
    H = high(); print(len(nodes), "corners", len(edges), "roads", len(blocks), "blocks")
    for n, r in zip(D["rows"], H): print(n[:6].ljust(7) + " ".join(f"{v:3.0f}" for v in r))
    print("steepest block", max(abs(H[y][x + 1] - H[y][x]) for y in range(GH) for x in range(GW - 1)), max(abs(H[y + 1][x] - H[y][x]) for y in range(GH - 1) for x in range(GW)))
