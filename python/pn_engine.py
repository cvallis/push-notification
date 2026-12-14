"""Rules engine for Push Notification. Same rules as the web and Android builds (engine v2).

Map legend:  # wall  . pad  $ crate  * crate on pad  @ player  + player on pad  2 player two
  R robot  Q second robot  _ ice  > < ^ v one-way (enter only moving that way)
  b blue crate  B blue pad  C blue crate on blue pad  = pressure plate (a crate on it reroutes SPITE)
Level fields: map, patrol, alt (route while a plate is pressed), patrol2 (second robot)
"""

DIRS = {"U": (-1, 0), "D": (1, 0), "L": (0, -1), "R": (0, 1)}
OW = {">": "R", "<": "L", "^": "U", "v": "D"}
OPP = {"U": "D", "D": "U", "L": "R", "R": "L"}


def mv(k, d):
    dy, dx = DIRS[d]
    return k + dy * 64 + dx


def kx(k):
    return k & 63


def ky(k):
    return k >> 6


class Level:
    def __init__(self, lv):
        self.name = lv.get("name", "")
        self.intro = lv.get("intro", "")
        self.patrol = lv.get("patrol") or "W"
        self.alt = lv.get("alt", "") or ""
        self.patrol2 = lv.get("patrol2", "") or ""
        self.walls, self.targets, self.blocks = set(), set(), set()
        self.blue, self.blue_pads, self.ice, self.plates = set(), set(), set(), set()
        self.oneway = {}
        self.p = self.p2 = 0
        self.r = self.r2 = -1
        self.h = len(lv["map"])
        self.w = max(len(r) for r in lv["map"])
        for y, row in enumerate(lv["map"]):
            for x, c in enumerate(row):
                k = y * 64 + x
                if c == "#":
                    self.walls.add(k)
                if c in ".*+":
                    self.targets.add(k)
                if c in "$*":
                    self.blocks.add(k)
                if c in "bC":
                    self.blocks.add(k)
                    self.blue.add(k)
                if c in "BC":
                    self.targets.add(k)
                    self.blue_pads.add(k)
                if c in "@+":
                    self.p = k
                if c == "2":
                    self.p2 = k
                if c == "R":
                    self.r = k
                if c == "Q":
                    self.r2 = k
                if c == "_":
                    self.ice.add(k)
                if c in OW:
                    self.oneway[k] = OW[c]
                if c == "=":
                    self.plates.add(k)
        self.fancy = bool(self.ice or self.oneway)


class State:
    def __init__(self, ps, b, r, ri=0, turn=0, bc=(), r2=-999, ri2=0):
        self.ps, self.b, self.r, self.ri, self.turn = list(ps), set(b), r, ri, turn
        self.bc, self.r2, self.ri2 = set(bc), r2, ri2

    def copy(self):
        return State(self.ps, self.b, self.r, self.ri, self.turn, self.bc, self.r2, self.ri2)

    def pack(self):
        return {"ps": list(self.ps), "b": sorted(self.b), "bc": sorted(self.bc), "r": self.r, "ri": self.ri, "r2": self.r2, "ri2": self.ri2, "turn": self.turn}

    @staticmethod
    def unpack(o):
        return State(o["ps"], o["b"], o["r"], o.get("ri", 0), o.get("turn", 0), o.get("bc", []), o.get("r2", -999), o.get("ri2", 0))


def init_state(G, mode, two=False):
    bot = mode != "classic"
    return State([G.p, G.p2] if two else [G.p], G.blocks, G.r if bot else -999, 0, 0, G.blue, G.r2 if bot and G.r2 >= 0 else -999, 0)


def is_bot(s, k):
    return k == s.r or k == s.r2


def enter_ok(G, k, d):
    return k not in G.oneway or G.oneway[k] == d


def plate_on(G, s):
    return any(k in s.b for k in G.plates)


def route1(G, s):
    return G.alt if G.alt and plate_on(G, s) else G.patrol


def crate_dest(G, s, t, d, blocked):
    """Where a crate pushed from t towards d comes to rest (sliding over ice), or -1 if it can't move."""
    u = mv(t, d)
    if u in G.walls or u in s.b or not enter_ok(G, u, d) or blocked(u):
        return -1
    while u in G.ice:
        n = mv(u, d)
        if n in G.walls or n in s.b or not enter_ok(G, n, d) or blocked(n):
            break
        u = n
    return u


def shift_crate(s, t, u):
    s.b.discard(t)
    s.b.add(u)
    if t in s.bc:
        s.bc.discard(t)
        s.bc.add(u)


def human_move(G, s, who, d, moved):
    if d == "W":
        return True, ["wait"]
    me = s.ps[who]
    t = mv(me, d)
    other = [p for i, p in enumerate(s.ps) if i != who]
    if t in G.walls:
        return False, ["wall"]
    if not enter_ok(G, t, d):
        return False, ["oneway"]
    if is_bot(s, t):
        return False, ["bumpbot"]
    if t in other:
        return False, ["bumpfriend"]
    ev = []
    if t in s.b:
        u = crate_dest(G, s, t, d, lambda k: is_bot(s, k) or k in other)
        if u < 0:
            return False, ["stuck"]
        was_on, plate_before = t in G.targets, plate_on(G, s)
        shift_crate(s, t, u)
        moved.append((t, u))
        ev.append("ontarget" if u in G.targets else "push")
        if was_on and u not in G.targets:
            ev.append("offtarget")
        if mv(t, d) in G.ice and u != mv(t, d):
            ev.append("slide")
        if plate_on(G, s) != plate_before:
            ev.append("plate")
    s.ps[who] = t
    ev.append("move")
    return True, ev


def _one_bot(G, s, mode, moved, which):
    pos = s.r2 if which else s.r
    if pos < 0:
        return []
    pat = G.patrol2 if which else route1(G, s)
    ri = (s.ri2 if which else s.ri) % len(pat)
    d = pat[ri]

    def adv():
        if which:
            s.ri2 = (ri + 1) % len(pat)
        else:
            s.ri = (ri + 1) % len(pat)
    if d == "W":
        adv()
        return []
    t = mv(pos, d)
    other_bot = s.r if which else s.r2
    if t in G.walls or not enter_ok(G, t, d) or t == other_bot:
        return ["botjam"]
    if t in s.ps:
        return ["botblocked"]
    ev = []
    if t in s.b:
        if mode == "easy" and t in G.targets:
            return ["botlocked"]
        u = crate_dest(G, s, t, d, lambda k: k in s.ps or k == other_bot)
        if u < 0:
            return ["botjam"]
        plate_before = plate_on(G, s)
        shift_crate(s, t, u)
        moved.append((t, u))
        if t in G.targets and u not in G.targets:
            ev.append("botknock")
        elif t not in G.targets and u in G.targets:
            ev.append("bothelp")
        else:
            ev.append("botpush")
        if plate_on(G, s) != plate_before:
            ev.append("plate")
    if which:
        s.r2 = t
    else:
        s.r = t
    adv()
    ev.append("botmove")
    return ev


def bot_move(G, s, mode, moved):
    if mode == "classic":
        return []
    a = _one_bot(G, s, mode, moved, 0)
    b = _one_bot(G, s, mode, moved, 1) if s.r2 >= 0 else []
    return a + b


def won(G, s):
    return all(t in s.b for t in G.targets) and all(t in s.bc for t in G.blue_pads)


def analyse(G):
    """Squares a crate can still reach a pad from (ignoring other crates), plus every square the robots can visit."""
    def is_f(k):
        return k not in G.walls and 0 <= kx(k) < G.w and 0 <= ky(k) < G.h
    if G.fancy:
        live = {y * 64 + x for y in range(G.h) for x in range(G.w) if is_f(y * 64 + x)}
    else:
        live, q = set(G.targets), list(G.targets)
        while q:
            b = q.pop()
            for d in "UDLR":
                c = mv(b, OPP[d])
                pl = mv(c, OPP[d])
                if is_f(c) and is_f(pl) and c not in live:
                    live.add(c)
                    q.append(c)
    route = set()

    def walk(start, pat):
        if start < 0 or not pat:
            return
        r = start
        route.add(r)
        for _ in range(2):
            for d in pat:
                if d == "W":
                    continue
                t = mv(r, d)
                if t not in G.walls:
                    r = t
                route.add(r)
    walk(G.r, G.patrol)
    walk(G.r, G.alt)
    walk(G.r2, G.patrol2)
    if G.alt:
        for k in list(route):
            walk(k, G.alt)
            walk(k, G.patrol)
    G.live, G.route = live, route


def dead_crates(G, s, mode):
    out, bot = [], mode != "classic"
    solid = lambda k: k in G.walls or k in s.b  # noqa: E731
    for b in s.b:
        if b in G.targets and (b not in G.blue_pads or b in s.bc):
            continue
        if bot and b in G.route:
            continue
        if b not in G.live:
            out.append(b)
            continue
        if G.fancy and b in G.ice:
            continue
        for dx, dy in ((0, 0), (-1, 0), (0, -1), (-1, -1)):
            a = b + dx + dy * 64
            cells = (a, a + 1, a + 64, a + 65)
            if all(solid(k) for k in cells) and any(k in s.b and k not in G.targets for k in cells) and not (bot and any(k in G.route for k in cells)):
                out.append(b)
                break
    return out


def skey(s):
    return (tuple(s.ps), tuple(sorted(s.b)), tuple(sorted(s.bc)), s.r, s.ri, s.r2, s.ri2)


def find_hint(G, S, mode, limit=250000, seconds=4.0):
    """First move of a shortest solution from here: 'U','D','L','R','W', None (no way out) or 'slow'."""
    import time
    from collections import deque
    s0 = S.copy()
    s0.ps = s0.ps[:1]
    seen = {skey(s0)}
    q = deque([(s0, None)])
    t0 = time.time()
    while q:
        st, first = q.popleft()
        for d in ("U", "D", "L", "R", "W"):
            if mode == "classic" and d == "W":
                continue
            n = st.copy()
            mvd = []
            ok, _ = human_move(G, n, 0, d, mvd)
            if not ok:
                continue
            bot_move(G, n, mode, mvd)
            f = first or d
            if won(G, n):
                return f
            k = skey(n)
            if k in seen:
                continue
            seen.add(k)
            if mvd and dead_crates(G, n, mode):
                continue
            q.append((n, f))
        if len(seen) > limit or time.time() - t0 > seconds:
            return "slow"
    return None


# rotate and mirror a level (t = 0..7); solution length (and so par) doesn't change
_RD = {"U": "R", "R": "D", "D": "L", "L": "U", "W": "W"}
_RC = {"^": ">", ">": "v", "v": "<", "<": "^"}
_MD = {"L": "R", "R": "L", "U": "U", "D": "D", "W": "W"}
_MC = {"<": ">", ">": "<", "^": "^", "v": "v"}


def xform(L0, t):
    rot, mir = t & 3, t >> 2
    w = max(len(r) for r in L0["map"])
    m = [r.ljust(w) for r in L0["map"]]
    pats = [L0.get("patrol", "") or "", L0.get("alt", "") or "", L0.get("patrol2", "") or ""]
    for _ in range(rot):
        H, W = len(m), len(m[0])
        m = ["".join(_RC.get(m[y][x], m[y][x]) for y in range(H - 1, -1, -1)) for x in range(W)]
        pats = ["".join(_RD[d] for d in p) for p in pats]
    if mir:
        m = ["".join(_MC.get(c, c) for c in reversed(r)) for r in m]
        pats = ["".join(_MD[d] for d in p) for p in pats]
    o = {"map": m, "patrol": pats[0]}
    if pats[1]:
        o["alt"] = pats[1]
    if pats[2]:
        o["patrol2"] = pats[2]
    return o
