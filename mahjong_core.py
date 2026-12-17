"""Tiles are ints 0-33: 0-8 = 1-9m (characters), 9-17 = 1-9p (circles),
18-26 = 1-9s (bamboo), 27-30 = E S W N, 31-33 = F (green), C (red), P (white).
Add a new ruleset by writing another score_xxx() and registering it in RULESETS.
"""
from collections import Counter, namedtuple
from itertools import combinations, permutations

NAMES = [f"{n}{s}" for s in "mps" for n in range(1, 10)] + list("ESWNFCP")
IDX = {n: i for i, n in enumerate(NAMES)}
Set = namedtuple("Set", "kind tile concealed")  # kind: C chow, P pung, K kong
Hand = namedtuple("Hand", "self_draw prev seat last kong_win final flowers")
GREEN = {19, 20, 21, 23, 25, 31}
ORPHANS = [0, 8, 9, 17, 18, 26] + list(range(27, 34))


def parse(text):
    """'123m456pEEF' -> tile list."""
    out, nums = [], []
    for ch in text:
        if ch.isdigit():
            nums.append(int(ch))
        elif ch in "mps":
            out += [IDX[f"{n}{ch}"] for n in nums]; nums = []
        elif ch in IDX:
            out.append(IDX[ch])
    return out


def tiles_of(s):
    if s.kind == "C":
        return [s.tile + i for i in range(3)]
    return [s.tile] * (4 if s.kind == "K" else 3)


def fmt(ts):
    if ts[0] < 27:
        return "".join(str(t % 9 + 1) for t in ts) + NAMES[ts[0]][1]
    return "".join(NAMES[t] for t in ts)


# ---------------------------------------------------------------- decomposition
def decompose(cnt, nsets):
    """Yield (sets, pair) for every way to split counts into nsets melds + a pair."""
    def sets(c, n):
        i = next((i for i in range(34) if c[i]), None)
        if n == 0:
            if i is None:
                yield []
            return
        if i is None:
            return
        if c[i] >= 3:
            c[i] -= 3
            for r in sets(c, n - 1):
                yield [Set("P", i, True)] + r
            c[i] += 3
        if i < 27 and i % 9 <= 6 and c[i + 1] and c[i + 2]:
            for j in (i, i + 1, i + 2): c[j] -= 1
            for r in sets(c, n - 1):
                yield [Set("C", i, True)] + r
            for j in (i, i + 1, i + 2): c[j] += 1

    for p in range(34):
        if cnt[p] >= 2:
            cnt[p] -= 2
            yield from ((r, p) for r in sets(cnt, nsets))
            cnt[p] += 2


# ---------------------------------------------------------------- fan rules
class Ctx:
    def __init__(s, sets, pair, h, wait, nomelds, knit=(), tiles=None):
        s.sets, s.pair, s.h, s.wait, s.nomelds = sets, pair, h, wait, nomelds
        s.chows = [x for x in sets if x.kind == "C"]
        s.pungs = [x for x in sets if x.kind != "C"]
        s.ch = [x.tile for x in s.chows]
        s.pg = [x.tile for x in s.pungs]
        s.sp = [t for t in s.pg if t < 27]  # suited pungs
        s.knit = list(knit)
        s.tiles = tiles if tiles is not None else s.knit + [t for x in sets for t in tiles_of(x)] + [pair, pair]
        s.suits = {t // 9 for t in s.tiles if t < 27}
        s.hon = any(t >= 27 for t in s.tiles)


term = lambda t: t >= 27 or t % 9 in (0, 8)
num = lambda t: t % 9
pairs = lambda xs, f: sum(1 for a, b in combinations(xs, 2) if f(a, b))
winds = lambda c: sum(27 <= t < 31 for t in c.pg)
drags = lambda c: sum(t > 30 for t in c.pg)
nconc = lambda c: sum(p.concealed for p in c.pungs)
nkong = lambda c: sum(p.kind == "K" for p in c.pungs)
allt = lambda c, f: all(f(t) for t in c.tiles)
sv = lambda ts, s: {num(t) for t in ts if t < 27 and t // 9 == s}


def has(vals, step, n):
    return any(all(v + step * k in vals for k in range(n)) for v in vals)


def suit_run(ts, step, n):
    return any(has(sv(ts, s), step, n) for s in range(3))


def trio(ts, f):
    return any(f(q) for q in (sorted(x, key=num) for x in combinations(ts, 3)))


diff3 = lambda q: len({t // 9 for t in q}) == 3
mixed_straight = lambda q: num(q[1]) == num(q[0]) + 3 and num(q[2]) == num(q[0]) + 6 and diff3(q)
mixed_shift = lambda q: num(q[1]) == num(q[0]) + 1 and num(q[2]) == num(q[0]) + 2 and diff3(q)
mixed_same = lambda q: num(q[0]) == num(q[1]) == num(q[2]) and diff3(q)


def nine_gates(c):
    n = Counter(num(t) for t in c.tiles)
    return (c.nomelds and len(c.suits) == 1 and not c.hon and n[0] >= 3 and n[8] >= 3
            and all(n[i] >= 1 for i in range(1, 8)))


def five_each(c):
    return (not c.knit and c.pair % 9 == 4 and c.pair < 27 and
            all(any(t % 9 == 4 and t < 27 for t in tiles_of(s)) for s in c.sets))


def outside(c):
    return not c.knit and term(c.pair) and all(any(term(t) for t in tiles_of(s)) for s in c.sets)


RULES = [  # (name, points, fn -> count)
    ("Big Four Winds", 88, lambda c: winds(c) == 4),
    ("Big Three Dragons", 88, lambda c: drags(c) == 3),
    ("All Green", 88, lambda c: allt(c, lambda t: t in GREEN)),
    ("Nine Gates", 88, nine_gates),
    ("Four Kongs", 88, lambda c: nkong(c) == 4),
    ("Little Four Winds", 64, lambda c: winds(c) == 3 and 27 <= c.pair < 31),
    ("Little Three Dragons", 64, lambda c: drags(c) == 2 and c.pair > 30),
    ("All Honors", 64, lambda c: allt(c, lambda t: t >= 27)),
    ("All Terminals", 64, lambda c: allt(c, lambda t: t < 27 and num(t) in (0, 8))),
    ("Four Concealed Pungs", 64, lambda c: len(c.pungs) == 4 and nconc(c) == 4),
    ("Quadruple Chow", 48, lambda c: len(c.ch) == 4 and len(set(c.ch)) == 1),
    ("Four Pure Shifted Pungs", 48, lambda c: len(c.sp) == 4 and suit_run(c.sp, 1, 4)),
    ("Four Pure Shifted Chows", 32, lambda c: len(c.ch) == 4 and (suit_run(c.ch, 1, 4) or suit_run(c.ch, 2, 4))),
    ("Three Kongs", 32, lambda c: nkong(c) == 3),
    ("All Terminals and Honors", 32, lambda c: allt(c, term)),
    ("All Even Pungs", 24, lambda c: len(c.pungs) == 4 and allt(c, lambda t: t < 27 and num(t) % 2 == 1)),
    ("Full Flush", 24, lambda c: len(c.suits) == 1 and not c.hon),
    ("Pure Triple Chow", 24, lambda c: any(v >= 3 for v in Counter(c.ch).values())),
    ("Pure Shifted Pungs", 24, lambda c: suit_run(c.sp, 1, 3)),
    ("Upper Tiles", 24, lambda c: allt(c, lambda t: t < 27 and num(t) >= 6)),
    ("Middle Tiles", 24, lambda c: allt(c, lambda t: t < 27 and 3 <= num(t) <= 5)),
    ("Lower Tiles", 24, lambda c: allt(c, lambda t: t < 27 and num(t) <= 2)),
    ("Pure Straight", 16, lambda c: suit_run(c.ch, 3, 3)),
    ("Pure Shifted Chows", 16, lambda c: suit_run(c.ch, 1, 3) or suit_run(c.ch, 2, 3)),
    ("All Fives", 16, five_each),
    ("Triple Pung", 16, lambda c: trio(c.sp, mixed_same)),
    ("Three Concealed Pungs", 16, lambda c: nconc(c) == 3),
    ("Big Three Winds", 12, lambda c: winds(c) == 3),
    ("Upper Four", 12, lambda c: allt(c, lambda t: t < 27 and num(t) >= 5)),
    ("Lower Four", 12, lambda c: allt(c, lambda t: t < 27 and num(t) <= 3)),
    ("Mixed Straight", 8, lambda c: trio(c.ch, mixed_straight)),
    ("Mixed Triple Chow", 8, lambda c: trio(c.ch, mixed_same)),
    ("Mixed Shifted Pungs", 8, lambda c: trio(c.sp, mixed_shift)),
    ("Last Tile Draw", 8, lambda c: c.h.last and c.h.self_draw),
    ("Last Tile Claim", 8, lambda c: c.h.last and not c.h.self_draw),
    ("Out with Replacement Tile", 8, lambda c: c.h.kong_win and c.h.self_draw),
    ("Robbing the Kong", 8, lambda c: c.h.kong_win and not c.h.self_draw),
    ("All Pungs", 6, lambda c: len(c.pungs) == 4),
    ("Half Flush", 6, lambda c: len(c.suits) == 1 and c.hon),
    ("Mixed Shifted Chows", 6, lambda c: trio(c.ch, mixed_shift)),
    ("All Types", 6, lambda c: len(c.suits) == 3 and any(27 <= t < 31 for t in c.tiles)
        and any(t > 30 for t in c.tiles)),
    ("Two Dragon Pungs", 6, lambda c: drags(c) == 2),
    ("Outside Hand", 4, outside),
    ("Fully Concealed", 4, lambda c: c.nomelds and c.h.self_draw),
    ("Dragon Pung", 2, lambda c: drags(c)),
    ("Prevalent Wind", 2, lambda c: c.pg.count(c.h.prev)),
    ("Seat Wind", 2, lambda c: c.pg.count(c.h.seat)),
    ("Concealed Hand", 2, lambda c: c.nomelds and not c.h.self_draw),
    ("All Chows", 2, lambda c: len(c.chows) + (3 if c.knit else 0) == 4 and c.pair < 27),
    ("Double Pung", 2, lambda c: pairs(c.sp, lambda a, b: num(a) == num(b))),
    ("Two Concealed Pungs", 2, lambda c: nconc(c) == 2),
    ("Concealed Kong", 2, lambda c: sum(p.kind == "K" and p.concealed for p in c.pungs)),
    ("All Simples", 2, lambda c: allt(c, lambda t: t < 27 and 0 < num(t) < 8)),
    ("Pure Double Chow", 1, lambda c: pairs(c.ch, lambda a, b: a == b)),
    ("Mixed Double Chow", 1, lambda c: pairs(c.ch, lambda a, b: num(a) == num(b) and a != b)),
    ("Short Straight", 1, lambda c: pairs(sorted(set(c.ch)), lambda a, b: a // 9 == b // 9 and abs(a - b) == 3)),
    ("Two Terminal Chows", 1, lambda c: pairs(c.ch, lambda a, b: a // 9 == b // 9 and {num(a), num(b)} == {0, 6})),
    ("Pung of Terminals or Honors", 1, lambda c: sum(
        (t < 27 and num(t) in (0, 8)) or (27 <= t < 31 and t not in (c.h.prev, c.h.seat)) for t in c.pg)),
    ("Melded Kong", 1, lambda c: sum(p.kind == "K" and not p.concealed for p in c.pungs)),
    ("One Voided Suit", 1, lambda c: len(c.suits) == 2),
    ("No Honors", 1, lambda c: not c.hon),
    ("Edge Wait", 1, lambda c: c.wait == "edge"),
    ("Closed Wait", 1, lambda c: c.wait == "closed"),
    ("Single Wait", 1, lambda c: c.wait == "single"),
    ("Self-Drawn", 1, lambda c: c.h.self_draw),
]

REV = {9, 10, 11, 12, 13, 16, 17, 19, 21, 22, 23, 25, 26, 33}
nck = lambda c: sum(p.kind == "K" and p.concealed for p in c.pungs)
nmk = lambda c: sum(p.kind == "K" and not p.concealed for p in c.pungs)


def pure_terminal(c):
    if len(c.ch) != 4:
        return False
    t = min(c.ch)
    return num(t) == 0 and sorted(c.ch) == [t, t, t + 6, t + 6] and c.pair == t + 4


def three_suit_term(c):
    if len(c.ch) != 4 or c.pair is None or c.pair >= 27 or num(c.pair) != 4:
        return False
    suits = {t // 9 for t in c.ch}
    return (len(suits) == 2 and c.pair // 9 not in suits and
            all({num(t) for t in c.ch if t // 9 == s} == {0, 6} for s in suits))


def tile_hog(c):
    kongs = {p.tile for p in c.pungs if p.kind == "K"}
    return sum(1 for t, n in Counter(c.tiles).items() if n == 4 and t not in kongs)


RULES += [
    ("Pure Terminal Chows", 64, pure_terminal),
    ("Three-Suited Terminal Chows", 16, three_suit_term),
    ("Knitted Straight", 12, lambda c: bool(c.knit)),
    ("Reversible Tiles", 8, lambda c: allt(c, lambda t: t in REV)),
    ("Melded Hand", 6, lambda c: not c.h.self_draw and c.wait == "single" and len(c.sets) == 4
        and all(not s.concealed for s in c.sets)),
    ("Two Concealed Kongs", 6, lambda c: nck(c) == 2),
    ("Concealed and Melded Kong", 5, lambda c: nck(c) == 1 and nmk(c) == 1),
    ("Two Melded Kongs", 4, lambda c: nmk(c) == 2),
    ("Last Tile", 4, lambda c: c.h.final),
    ("Tile Hog", 2, tile_hog),
    ("Flower Tile", 1, lambda c: c.h.flowers),
]
# ---- combination fans: scored under the official Non-Identical and Account-Once principles
same = lambda q: len({t // 9 for t in q}) == 1
diff = lambda q: len({t // 9 for t in q}) == len(q)
nums = lambda q: sorted(num(t) for t in q)
run = lambda ns, k: all(b - a == k for a, b in zip(ns, ns[1:]))
shifted = lambda q: same(q) and (run(nums(q), 1) or run(nums(q), 2))
COMBOS = [  # (name, points, melds used, 'C' chows / 'P' pungs, predicate on the melds' tiles)
    ("Pure Double Chow", 1, 2, "C", lambda q: q[0] == q[1]),
    ("Mixed Double Chow", 1, 2, "C", lambda q: diff(q) and num(q[0]) == num(q[1])),
    ("Short Straight", 1, 2, "C", lambda q: same(q) and abs(q[0] - q[1]) == 3),
    ("Two Terminal Chows", 1, 2, "C", lambda q: same(q) and nums(q) == [0, 6]),
    ("Pure Straight", 16, 3, "C", lambda q: same(q) and nums(q) == [0, 3, 6]),
    ("Pure Shifted Chows", 16, 3, "C", shifted),
    ("Mixed Straight", 8, 3, "C", lambda q: diff(q) and nums(q) == [0, 3, 6]),
    ("Mixed Triple Chow", 8, 3, "C", lambda q: diff(q) and len(set(nums(q))) == 1),
    ("Mixed Shifted Chows", 6, 3, "C", lambda q: diff(q) and run(nums(q), 1)),
    ("Pure Triple Chow", 24, 3, "C", lambda q: len(set(q)) == 1),
    ("Quadruple Chow", 48, 4, "C", lambda q: len(set(q)) == 1),
    ("Four Pure Shifted Chows", 32, 4, "C", shifted),
    ("Double Pung", 2, 2, "P", lambda q: diff(q) and num(q[0]) == num(q[1])),
    ("Triple Pung", 16, 3, "P", lambda q: diff(q) and len(set(nums(q))) == 1),
    ("Mixed Shifted Pungs", 8, 3, "P", lambda q: diff(q) and run(nums(q), 1)),
    ("Pure Shifted Pungs", 24, 3, "P", lambda q: same(q) and run(nums(q), 1)),
    ("Four Pure Shifted Pungs", 48, 4, "P", lambda q: same(q) and run(nums(q), 1)),
]
COMBO_NAMES = {c[0] for c in COMBOS}


def kong_mix(c):
    """Pair kongs up (each pair scores +2 over the singles): 2 concealed 6, concealed+melded 5, 2 melded 4."""
    ck, mk = nck(c), nmk(c)
    cc, ck = divmod(ck, 2)
    cm = 1 if ck and mk else 0
    ck, mk = ck - cm, mk - cm
    return {"cc": cc, "cm": cm, "mm": mk // 2, "c1": ck, "m1": mk % 2}


KONG_NAMES = {"Two Concealed Kongs", "Concealed and Melded Kong", "Two Melded Kongs", "Concealed Kong", "Melded Kong"}
RULES = [r for r in RULES if r[0] not in COMBO_NAMES | KONG_NAMES] + [
    ("Two Concealed Kongs", 6, lambda c: kong_mix(c)["cc"]),
    ("Concealed and Melded Kong", 5, lambda c: kong_mix(c)["cm"]),
    ("Two Melded Kongs", 4, lambda c: kong_mix(c)["mm"]),
    ("Concealed Kong", 2, lambda c: kong_mix(c)["c1"]),
    ("Melded Kong", 1, lambda c: kong_mix(c)["m1"]),
]

# ---- official exclusions: fan -> fans that may NOT be scored with it (WMO/CSSC rulebook)
EX = {
    "Big Four Winds": ["Big Three Winds", "Seat Wind", "Prevalent Wind", "All Pungs", "Pung of Terminals or Honors"],
    "Big Three Dragons": ["Dragon Pung", "Two Dragon Pungs"],
    "Nine Gates": ["Full Flush", "Concealed Hand", "Pung of Terminals or Honors"],
    "Four Kongs": ["Single Wait", "All Pungs", "Three Kongs"],
    "Seven Shifted Pairs": ["Full Flush", "Concealed Hand", "Single Wait", "Seven Pairs"],
    "Thirteen Orphans": ["All Types", "Concealed Hand", "Single Wait", "Outside Hand"],
    "All Terminals": ["All Terminals and Honors", "No Honors", "All Pungs", "Pung of Terminals or Honors", "Double Pung"],
    "Little Four Winds": ["Big Three Winds", "Pung of Terminals or Honors"],
    "Little Three Dragons": ["Dragon Pung", "Two Dragon Pungs"],
    "All Honors": ["All Terminals and Honors", "All Pungs", "Pung of Terminals or Honors"],
    "Four Concealed Pungs": ["All Pungs", "Concealed Hand", "Three Concealed Pungs", "Two Concealed Pungs"],
    "Pure Terminal Chows": ["Full Flush", "All Chows", "Pure Double Chow", "Two Terminal Chows"],
    "Quadruple Chow": ["Tile Hog", "Pure Triple Chow"],
    "Four Pure Shifted Pungs": ["Pure Shifted Pungs", "All Pungs"],
    "Four Pure Shifted Chows": ["Pure Shifted Chows", "Short Straight", "Two Terminal Chows"],
    "All Terminals and Honors": ["All Pungs", "Outside Hand", "Pung of Terminals or Honors"],
    "Seven Pairs": ["Concealed Hand", "Single Wait"],
    "Greater Honors and Knitted Tiles": ["All Types", "Concealed Hand"],
    "Lesser Honors and Knitted Tiles": ["All Types", "Concealed Hand"],
    "All Even Pungs": ["All Pungs", "All Simples"],
    "Full Flush": ["Half Flush", "No Honors"],
    "Pure Triple Chow": ["Pure Double Chow"],
    "Upper Tiles": ["Upper Four", "No Honors"],
    "Middle Tiles": ["All Simples", "No Honors"],
    "Lower Tiles": ["Lower Four", "No Honors"],
    "Three Concealed Pungs": ["Two Concealed Pungs"],
    "Three-Suited Terminal Chows": ["No Honors", "All Chows", "Mixed Double Chow", "Two Terminal Chows"],
    "All Fives": ["All Simples"],
    "Upper Four": ["No Honors"], "Lower Four": ["No Honors"],
    "Reversible Tiles": ["One Voided Suit"],
    "Two Dragon Pungs": ["Dragon Pung"],
    "Melded Hand": ["Single Wait"],
    "Robbing the Kong": ["Last Tile"],
    "Last Tile Draw": ["Self-Drawn"], "Out with Replacement Tile": ["Self-Drawn"],
    "Fully Concealed": ["Self-Drawn"],
    "All Simples": ["No Honors"], "All Chows": ["No Honors"],
}


def _close(ex):  # exclusions are transitive: A excludes B, B excludes C => A excludes C
    out = {k: set(v) for k, v in ex.items()}
    while True:
        grew = False
        for k, v in out.items():
            extra = set().union(*[out.get(x, set()) for x in v]) - v - {k}
            if extra:
                v |= extra
                grew = True
        if not grew:
            return out


EXC = _close(EX)
FLAG_RULES = {"Last Tile Draw", "Last Tile Claim", "Out with Replacement Tile", "Robbing the Kong",
              "Fully Concealed", "Concealed Hand", "Self-Drawn", "Last Tile", "Flower Tile"}
TILE_RULES = {"Full Flush", "Half Flush", "All Types", "All Simples", "Upper Tiles", "Middle Tiles",
              "Lower Tiles", "Upper Four", "Lower Four", "All Green", "All Terminals", "All Honors",
              "All Terminals and Honors", "Reversible Tiles", "One Voided Suit", "No Honors"}


def special_fans(h, tiles, names):
    c = Ctx([], None, h, None, True, tiles=tiles)
    return {n: (p, int(f(c))) for n, p, f in RULES if n in names and f(c)}


def dropped(pts):
    """pts: {fan: points}. Higher fans exclude first; a fan that is itself excluded excludes nothing."""
    out = set()
    for n in sorted(pts, key=lambda n: -pts[n]):
        if n not in out:
            out |= EXC.get(n, set())
    return out


def finish(got):
    drop = dropped({n: v[0] for n, v in got.items()})
    got = {n: v for n, v in got.items() if n not in drop}
    if not any(n != "Flower Tile" for n in got):
        got["Chicken Hand"] = (8, 1)
    fans = sorted(((n, p, k) for n, (p, k) in got.items()), key=lambda f: -f[1] * f[2])
    total = sum(p * k for _, p, k in fans)
    fl = got.get("Flower Tile", (0, 0))
    return fans, total, total - fl[0] * fl[1]  # flowers don't count toward the 8-point minimum


def combo_occurrences(c):
    occ = []
    for kind in "CP":
        ms = [(i, s.tile) for i, s in enumerate(c.sets)
              if (s.kind == "C") == (kind == "C") and (kind == "C" or s.tile < 27)]
        for name, pts, size, k, pred in COMBOS:
            if k == kind:
                for sub in combinations(ms, size):
                    if pred(tuple(t for _, t in sub)):
                        occ.append((name, pts, frozenset(i for i, _ in sub)))
    return occ


def best_combos(occ, forbidden):
    """Best-scoring legal selection: same fan never reuses a meld (Non-Identical); every further fan must
    bring in at least one meld not yet counted (Account-Once); no excluded pairs."""
    occ = [o for o in occ if o[0] not in forbidden]

    def feasible(sub):
        for a, b in combinations(sub, 2):
            if (a[0] == b[0] and a[2] & b[2]) or b[0] in EXC.get(a[0], ()) or a[0] in EXC.get(b[0], ()):
                return False
        for order in permutations(sub):  # highest fan is taken first (freedom of choice)
            if any(x[1] < y[1] for x, y in zip(order, order[1:])):
                continue
            seen = frozenset()
            for o in order:
                if o[2] <= seen:
                    break
                seen |= o[2]
            else:
                return True
        return False

    best, pick = 0, ()
    for r in range(1, 5):
        for sub in combinations(occ, r):
            v = sum(o[1] for o in sub)
            if v > best and feasible(sub):
                best, pick = v, sub
    got = {}
    for n, p, _ in pick:
        got[n] = (p, got.get(n, (p, 0))[1] + 1)
    return got


def wins(cnt, nm):
    """Is this 14-tile count (with nm declared melds) a complete hand of any kind?"""
    if next(decompose(cnt[:], 4 - nm), None):
        return True
    if nm <= 1:  # knitted straight
        for p in permutations(range(3)):
            kt = [9 * p[g] + g + 3 * k for g in range(3) for k in range(3)]
            if all(cnt[t] for t in kt):
                c2 = cnt[:]
                for t in kt:
                    c2[t] -= 1
                if next(decompose(c2, 1 - nm), None):
                    return True
    if nm == 0:
        pr = [t for t in range(34) if cnt[t]]
        if all(cnt[t] in (2, 4) for t in pr) and sum(cnt) == 14:
            return True
        if all(cnt[t] for t in ORPHANS) and sum(cnt[t] for t in ORPHANS) == 14:
            return True
        if all(v <= 1 for v in cnt):
            suited = [t for t in range(27) if cnt[t]]
            for p in permutations(range(3)):
                kt = {9 * p[g] + g + 3 * k for g in range(3) for k in range(3)}
                if all(t in kt for t in suited):
                    return True
    return False


def score_mcr(concealed, melds=(), win=None, self_draw=False, prev=27, seat=27,
              last=False, kong_win=False, final=False, flowers=0):
    """concealed: tiles in hand incl. the winning tile; melds: list of Set.
    Returns list of {comp, fans:[(name, pts, count)], total, valid, groups, wait, raw}, best first."""
    need = 14 - 3 * len(melds)
    if len(concealed) < need:
        raise ValueError(f"Hand incomplete: {len(concealed)} of {need} tiles entered - add {need - len(concealed)} more.")
    if len(concealed) > need:
        raise ValueError(f"Too many tiles: {len(concealed)} entered, but {need} fit with {len(melds)} declared "
                         f"meld(s) - remove {len(concealed) - need}.")
    if any(not 0 <= t < 34 for t in concealed) or any(
            m.kind not in "CPK" or not 0 <= m.tile < 34 or (m.kind == "C" and (m.tile >= 27 or m.tile % 9 > 6))
            for m in melds):
        raise ValueError("Invalid tile or meld (a chow must be three consecutive tiles of one suit).")
    win = concealed[-1] if win is None else win
    if win not in concealed:
        raise ValueError("The winning tile must be in the hand.")
    used = Counter(concealed)
    for m in melds:
        used.update(tiles_of(m))
    over = [NAMES[t] for t, v in sorted(used.items()) if v > 4]
    if over:
        raise ValueError(f"More than four copies of {', '.join(over)} - check the hand and melds.")
    h = Hand(self_draw, prev, seat, last, kong_win, final, flowers)
    cnt = [0] * 34
    for t in concealed:
        cnt[t] += 1
    nomelds = all(m.kind == "K" and m.concealed for m in melds)
    # wait fans (edge/closed/single) only count when the winning tile is the ONLY tile that completes the hand
    c13 = cnt[:]
    c13[win] -= 1
    sole = {t for t in range(34) if used[t] - (t == win) < 4
            and wins([v + (i == t) for i, v in enumerate(c13)], len(melds))} == {win}
    results, seen = [], set()

    def add(comp, got, groups, wait=None, raw=None):
        fans, total, base = finish(got)
        if comp not in seen:
            seen.add(comp)
            results.append({"comp": comp, "fans": fans, "total": total, "valid": base >= 8,
                            "groups": groups, "wait": wait, "raw": set(raw or got)})

    def evaluate(parts, pair, knit):
        opts = {(s.kind, s.tile) for s in parts if win in tiles_of(s)}
        if pair == win:
            opts.add(("pair", pair))
        if win in knit:
            opts.add(("knit", 0))
        for kind, tile in opts:
            ss, wait = [], None
            for s in parts:
                if (s.kind, s.tile) == (kind, tile):
                    if s.kind == "C":
                        wait = ("closed" if win == s.tile + 1 else
                                "edge" if (win == s.tile + 2 and num(s.tile) == 0) or
                                          (win == s.tile and num(s.tile) == 6) else None)
                    s = s._replace(concealed=self_draw)
                ss.append(s)
            wait = "single" if kind == "pair" else wait
            wait = wait if sole else None
            c = Ctx(list(melds) + ss, pair, h, wait, nomelds, knit)
            comp = "  ".join(([fmt(knit[i:i + 3]) for i in (0, 3, 6)] + ["(knitted)"] if knit else [])
                             + [fmt(tiles_of(s)) + ("*" if s.kind == "K" else "") for s in c.sets]
                             + [fmt([pair, pair]) + " (pair)"]) + (f"   wait: {wait}" if wait else "")
            groups = ([knit[i:i + 3] for i in (0, 3, 6)] if knit else []) + \
                     [tiles_of(s) for s in c.sets] + [[pair, pair]]
            hand = {n: (p, int(f(c))) for n, p, f in RULES if f(c)}
            occ = combo_occurrences(c)
            combos = best_combos(occ, dropped({n: v[0] for n, v in hand.items()}))
            add(comp, {**hand, **combos}, groups, wait, set(hand) | {o[0] for o in occ})

    for sets, pair in list(decompose(cnt, 4 - len(melds))):
        evaluate(sets, pair, ())
    if len(melds) <= 1:  # knitted straight: 147 / 258 / 369 across the three suits
        for p in permutations(range(3)):
            kt = [9 * p[g] + g + 3 * k for g in range(3) for k in range(3)]
            if all(cnt[t] for t in kt):
                for t in kt: cnt[t] -= 1
                for sets, pair in list(decompose(cnt, 1 - len(melds))):
                    evaluate(sets, pair, kt)
                for t in kt: cnt[t] += 1

    if not melds:  # special whole-hand patterns
        pr = [t for t in range(34) if cnt[t]]
        if all(cnt[t] in (2, 4) for t in pr):  # seven pairs; four of a kind counts as two pairs
            got = special_fans(h, concealed, FLAG_RULES | TILE_RULES)
            suited = [t for t in pr if t < 27]
            raw = set(got) | {"Seven Pairs"}
            if len(pr) == 7 and len(suited) == 7 and len({t // 9 for t in suited}) == 1 and has(set(suited), 1, 7):
                got["Seven Shifted Pairs"] = (88, 1)
            else:
                got["Seven Pairs"] = (24, 1)
            hog = sum(cnt[t] == 4 for t in pr)
            if hog and "All Green" not in got and "All Terminals" not in got:  # official exception
                got["Tile Hog"] = (2, hog)
            add("Seven pairs: " + " ".join(fmt([t, t]) for t in pr for _ in range(cnt[t] // 2)), got,
                [[t, t] for t in pr for _ in range(cnt[t] // 2)], None, raw | set(got))
        if all(cnt[t] >= 1 for t in ORPHANS) and sum(cnt[t] for t in ORPHANS) == 14:
            got = special_fans(h, concealed, FLAG_RULES)
            got["Thirteen Orphans"] = (88, 1)
            add("Thirteen orphans: " + " ".join(NAMES[t] for t in ORPHANS), got, [sorted(concealed)])
        if all(v <= 1 for v in cnt):
            hons, suited = sum(cnt[27:]), [t for t in range(27) if cnt[t]]
            for p in permutations(range(3)):
                kt = {9 * p[g] + g + 3 * k for g in range(3) for k in range(3)}
                if all(t in kt for t in suited):
                    got = special_fans(h, concealed, FLAG_RULES)
                    got["Greater Honors and Knitted Tiles" if hons == 7 else
                        "Lesser Honors and Knitted Tiles"] = (24 if hons == 7 else 12, 1)
                    if all(cnt[t] for t in kt):  # all nine knitted tiles present: Knitted Straight too
                        got["Knitted Straight"] = (12, 1)
                    add("Honors and knitted: " + " ".join(NAMES[t] for t in range(34) if cnt[t]), got,
                        [[t for t in range(34) if cnt[t]]])
                    break

    results.sort(key=lambda r: -r["total"])
    return results


RULESETS = {"MCR": score_mcr}  # register future rulesets (Riichi, HK, ...) here