"""Pixel art for Push Notification: 16x16 sprites and tiles, matching the web build."""
import pygame

T = 16
HERO = ['................', '.....kkkkkk.....', '....khHHHHhk....', '...khhhhhhhhk...', '...khsssssshk...', '...kssksskssk...', '...kssssSsssk...', '....kssSSssk....', '...kkoooooookk..', '..kooOooooOook..', '..ksoOooooOosk..', '...kOOOOOOOOk...', '...kjjjJJjjjk...', '...kjjjkkjjjk...', '...kbbbk.kbbbk..', '...kkkkk.kkkkk..']
HERO_B = ['................', '.....kkkkkk.....', '....khHHHHhk....', '...khhhhhhhhk...', '...khhhhhhhhk...', '...khhhhhhhhk...', '...khhhhhhhhk...', '....khhhhhhk....', '...kkoooooookk..', '..kooOooooOook..', '..ksoOooooOosk..', '...kOOOOOOOOk...', '...kjjjJJjjjk...', '...kjjjkkjjjk...', '...kbbbk.kbbbk..', '...kkkkk.kkkkk..']
HERO_S = ['................', '.....kkkkkk.....', '....khHHHHhk....', '...khhhhhhhhk...', '...khhhssssk....', '...khhsssksk....', '...khhssssSk....', '....khssSsk.....', '....kkoooookk...', '....kooOooosk...', '....koOooooOk...', '....kOOOOOOOk...', '....kjjjJJjk....', '....kjjkkjjk....', '....kbbkkbbbk...', '....kkkk.kkkkk..']
BOT = ['.......kk.......', '.......rr.......', '.......kk.......', '...kkkkkkkkkk...', '..kggggggggggk..', '..kgDDDDDDDDgk..', '..kgDDDDDDDDgk..', '..kgDDDDDDDDgk..', '..kggggggggggk..', '..kGgGgGgGgGgk..', '.kkkkkkkkkkkkkk.', 'kgkggggggggggkgk', 'kgkgGGGGGGGGgkgk', 'kkkggggggggggkkk', '...kGGk..kGGk...', '...kkkkkkkkkkk..']
HP = {'k': '#120d0b', 'h': '#4a2a1a', 'H': '#7a4a2a', 's': '#f2c29a', 'S': '#c98e6a', 'j': '#3b5f9a', 'J': '#2a4470', 'b': '#2a1f18'}
P1 = {'o': '#ff5a36', 'O': '#c43c20'}
P2 = {'o': '#2ec4b6', 'O': '#1d8a80'}


def C(hexs):
    return pygame.Color(hexs)


def mk(rows, pal):
    s = pygame.Surface((T, T), pygame.SRCALPHA)
    for y, r in enumerate(rows):
        for x, ch in enumerate(r):
            if ch != '.':
                s.fill(C(pal[ch]), (x, y, 1, 1))
    return s


def rect(s, col, x, y, w, h):
    s.fill(C(col) if isinstance(col, str) else col, (x, y, w, h))


def hash2(x, y):
    a = ((x + 11) * 73856093) & 0xFFFFFFFF
    b = ((y + 7) * 19349663) & 0xFFFFFFFF
    return (a ^ b) & 0xFFFFFFFF


def blend(s, rgba, x, y, w, h):
    r = pygame.Surface((max(1, w), max(1, h)), pygame.SRCALPHA)
    r.fill(rgba)
    s.blit(r, (x, y))


def legs(rows, a, b, c):
    return rows[:13] + [a, b, c]


WALK = {
    ('D', 1): legs(HERO, '...kjjjkkjjjk...', '...kkkkk.kbbbk..', '.........kkkkk..'),
    ('D', 2): legs(HERO, '...kjjjkkjjjk...', '...kbbbk.kkkkk..', '...kkkkk........'),
    ('U', 1): legs(HERO_B, '...kjjjkkjjjk...', '...kkkkk.kbbbk..', '.........kkkkk..'),
    ('U', 2): legs(HERO_B, '...kjjjkkjjjk...', '...kbbbk.kkkkk..', '...kkkkk........'),
    ('R', 1): legs(HERO_S, '...kjjk..kjjk...', '..kbbk....kbbk..', '..kkkk....kkkk..'),
    ('R', 2): legs(HERO_S, '.....kjjjjk.....', '.....kbbbbk.....', '.....kkkkkk.....'),
}


def make_crate(lit, blue=False):
    # solved crates turn green so they never read like unsolved ones; blue crates belong on blue pads
    s = pygame.Surface((T, T), pygame.SRCALPHA)
    if blue:
        Y, y, d, D, k = ('#e6f3ff', '#7fbfff', '#2d6fc4', '#1d4f8f', '#120d0b') if lit else ('#8fc4ff', '#3d7fd9', '#1f4f99', '#153a73', '#120d0b')
    else:
        Y, y, d, D, k = ('#d4ffe0', '#6fd99a', '#2f8a58', '#1d5e3b', '#120d0b') if lit else ('#e0a85e', '#b8742f', '#7a4518', '#5a3010', '#120d0b')
    rect(s, k, 1, 1, 14, 14)
    rect(s, y, 2, 2, 12, 12)
    rect(s, Y, 2, 2, 12, 1); rect(s, Y, 2, 2, 1, 12)
    rect(s, D, 2, 13, 12, 1); rect(s, D, 13, 2, 1, 12)
    rect(s, d, 2, 6, 12, 1); rect(s, d, 2, 10, 12, 1)
    rect(s, Y, 2, 7, 12, 1); rect(s, Y, 2, 11, 12, 1)
    for i in range(10):
        rect(s, Y, 3 + i, 12 - i, 2, 1)
        rect(s, d, 3 + i, 13 - i, 2, 1)
    for a, b in ((3, 3), (12, 3), (3, 12), (12, 12)):
        rect(s, '#f4fff7' if lit else '#d8d2c6', a, b, 1, 1)
    return s


# one look per level band, matching the three music tracks
THEMES = [
    {'name': 'Office carpet', 'cap': '#3b2420', 'capT': '#331e19', 'rimT': '#6e3a2a', 'rimS': '#4e2c20'},
    {'name': 'Cubicle farm', 'cap': '#262d33', 'capT': '#21272c', 'rimT': '#8a949b', 'rimS': '#454f56'},
    {'name': 'Server room', 'cap': '#1d2228', 'capT': '#191d22', 'rimT': '#3e4752', 'rimS': '#2a3139'},
]
BW = 5
VOIDC = '#07090b'


def floor_tile(s, ox, oy, x, y, th):
    r = hash2(x, y)
    f = lambda c, a, b, w, h: rect(s, c, ox + a, oy + b, w, h)
    if th == 0:  # office carpet
        f('#1c4148', 0, 0, T, T)
        for i in range(22):
            v = hash2(x * 31 + i, y * 17 - i * 3)
            f('#214c54' if v & 1 else '#173840', v % 16, (v >> 4) % 16, 1, 1)
        f('#183a40', 0, T - 1, T, 1); f('#183a40', T - 1, 0, 1, T)
        if r % 17 == 5:
            for a, b in ((6, 5), (7, 5), (8, 5), (5, 6), (9, 6), (5, 7), (9, 7), (6, 8), (7, 8), (8, 8)):
                f('#3a4236', a, b, 1, 1)
    elif th == 1:  # cubicle linoleum
        alt = (x + y) % 2
        f('#2f3c45' if alt else '#2a353e', 0, 0, T, T)
        hl = '#37454f' if alt else '#323e47'
        f(hl, 0, 0, T, 1); f(hl, 0, 0, 1, T)
        f('#1b2328', 0, T - 1, T, 1); f('#1b2328', T - 1, 0, 1, T)
        for i in range(3):
            v = hash2(x * 3 + i, y * 5 - i)
            f('#34414a' if alt else '#2e3a42', 2 + v % 11, 2 + (v >> 4) % 11, 1, 1)
        if r % 7 == 3:
            st = 3 + r % 7
            f('#222b31', st, 9, 3, 1); f('#222b31', st + 3, 10, 2, 1)
    else:  # server room raised floor
        f('#1b222b', 0, 0, T, T); f('#28323d', 0, 0, T, 1); f('#28323d', 0, 0, 1, T)
        f('#10151b', 0, T - 1, T, 1); f('#10151b', T - 1, 0, 1, T)
        if r % 3 == 0:
            for a in range(4, 12, 2):
                for b in range(4, 12, 2):
                    f('#11161c', a, b, 1, 1)
        else:
            f('#161c24', 3, 3, 10, 10); f('#1f2731', 3, 3, 10, 1)
        if r % 11 == 2:
            f('#3a3214', 2, T - 3, 12, 1)


def front_face(s, ox, oy, x, y, th, leds):
    f = lambda c, a, b, w, h: rect(s, c, ox + a, oy + b, w, h)
    f('#120d0b', 0, 5, T, 1)
    if th == 0:  # brick
        f('#9c4a30', 0, 6, T, 10)
        for yy in (9, 12, 15):
            f('#5c2a1a', 0, yy, T, 1)
        for yy, off in ((6, 0), (9, 4), (12, 0)):
            for xx in range(off, T, 8):
                f('#5c2a1a', xx, yy, 1, 3)
        for yy in (6, 10, 13):
            f('#bd6444', 0, yy, T, 1)
    elif th == 1:  # cubicle partition
        f('#a3acb2', 0, 6, T, 1); f('#6d767c', 0, 7, T, 1); f('#4f6474', 0, 8, T, 6)
        for xx in range(1, T, 3):
            f('#475a69', xx, 8, 1, 6)
        f('#22272b', 0, 14, T, 2)
    else:  # server rack
        f('#121519', 0, 6, T, 10); f('#2b323a', 1, 6, 1, 10); f('#2b323a', T - 2, 6, 1, 10)
        for yy in (9, 12, 15):
            f('#22282f', 2, yy, T - 4, 1)
        for xx in range(4, 12, 2):
            f('#1b2026', xx, 10, 1, 1)
        for yy in (7, 13):
            v = hash2(x * 5 + yy, y * 9)
            leds.append((x * T + 3 + v % 3, y * T + yy, '#3dff7a' if v & 1 else '#3da5ff', (v >> 5) % 7))
    blend(s, (0, 0, 0, 46), ox, oy + 14, T, 2)


def wall_tile(s, ox, oy, n, x, y, th, leds):
    up, dn, lf, rt = n[:4]
    TH = THEMES[th]
    front = dn == 'f'
    f = lambda c, a, b, w, h: rect(s, c, ox + a, oy + b, w, h)
    f(TH['cap'], 0, 0, T, T)
    for i in range(4):
        v = hash2(x * 7 + i, y * 13 + i * 5)
        f(TH['capT'], 1 + v % 13, 1 + (v >> 3) % (4 if front else 13), 2, 1)
    if up == 'f': f(TH['rimT'], 0, 0, T, 1)
    elif up == 'v': f(VOIDC, 0, 0, T, 1)
    if lf == 'f': f(TH['rimS'], 0, 0, 1, 6 if front else T)
    elif lf == 'v': f(VOIDC, 0, 0, 1, T)
    if rt == 'f': f('#120d0b', T - 1, 0, 1, 6 if front else T)
    elif rt == 'v': f(VOIDC, T - 1, 0, 1, T)
    if dn == 'v': f(VOIDC, 0, T - 1, T, 1)
    if front:
        front_face(s, ox, oy, x, y, th, leds)


def trim_tile(s, ox, oy, n, x, y, th, leds):
    """Border walls (touching the void) draw as a thin trim so the room reads clearly."""
    up, dn, lf, rt, ul, ur, dl, dr = n
    TH = THEMES[th]
    rs = []
    if dn == 'f': rs.append((0, 3, T, 13))
    if up == 'f': rs.append((0, 0, T, BW))
    if rt == 'f': rs.append((T - BW, 0, BW, T))
    if lf == 'f': rs.append((0, 0, BW, T))
    if dr == 'f' and dn != 'f' and rt != 'f':
        rs.append((T - BW, 3, BW, 13) if rt == 'w' else (T - BW, T - BW, BW, BW))
    if dl == 'f' and dn != 'f' and lf != 'f':
        rs.append((0, 3, BW, 13) if lf == 'w' else (0, T - BW, BW, BW))
    if ur == 'f' and up != 'f' and rt != 'f': rs.append((T - BW, 0, BW, BW))
    if ul == 'f' and up != 'f' and lf != 'f': rs.append((0, 0, BW, BW))
    t = pygame.Surface((T, T), pygame.SRCALPHA)
    for r in rs:
        rect(t, VOIDC, r[0] - 1, r[1] - 1, r[2] + 2, r[3] + 2)
    for r in rs:
        rect(t, TH['cap'], *r)
    if up == 'f': rect(t, TH['rimT'], 0, 0, T, 1)
    if lf == 'f': rect(t, TH['rimS'], 0, 0, 1, 6 if dn == 'f' else T)
    if rt == 'f': rect(t, '#120d0b', T - 1, 0, 1, 6 if dn == 'f' else T)
    if dn == 'f':
        rect(t, TH['rimT'], 0, 3, T, 1)
        front_face(t, 0, 0, x, y, th, leds)
    m = pygame.Surface((T, T), pygame.SRCALPHA)
    for r in rs:
        m.fill((255, 255, 255, 255), (r[0] - 1, r[1] - 1, r[2] + 2, r[3] + 2))
    t.blit(m, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    s.blit(t, (ox, oy))


def mech_tile(s, ox, oy, G, k):
    """Ice, one-way doors and pressure plates are part of the floor."""
    f = lambda c, a, b, w, h: rect(s, c, ox + a, oy + b, w, h)  # noqa: E731
    if k in G.ice:
        f('#9fd8ee', 0, 0, T, T); f('#c9ecf7', 1, 1, T - 2, T - 2); f('#e8f8fd', 2, 2, 5, 1); f('#e8f8fd', 2, 2, 1, 4)
        f('#ffffff', 10, 10, 3, 1); f('#8cc9e0', 0, T - 1, T, 1); f('#8cc9e0', T - 1, 0, 1, T)
    ow = G.oneway.get(k)
    if ow:
        blend(s, (0, 0, 0, 64), ox + 1, oy + 1, T - 2, T - 2)
        pts = {"R": [(5, 4), (6, 5), (7, 6), (8, 7), (7, 8), (6, 9), (5, 10)], "L": [(10, 4), (9, 5), (8, 6), (7, 7), (8, 8), (9, 9), (10, 10)],
               "D": [(4, 5), (5, 6), (6, 7), (7, 8), (8, 7), (9, 6), (10, 5)], "U": [(4, 10), (5, 9), (6, 8), (7, 7), (8, 8), (9, 9), (10, 10)]}[ow]
        o = -4 if ow == "R" else 4 if ow == "L" else 0
        q = -4 if ow == "D" else 4 if ow == "U" else 0
        for a, b in pts:
            f('#ffd23f', a, b, 2, 1)
            blend(s, (255, 210, 63, 115), ox + a + o, oy + b + q, 2, 1)
    if k in G.plates:
        f('#2a2f34', 2, 2, 12, 12); f('#4a525a', 3, 3, 10, 10); f('#6a737c', 3, 3, 10, 1); f('#1a1d21', 3, 12, 10, 1); f('#ffd23f', 6, 6, 4, 4)


def room(G):
    """Flood fill the room; everything outside it is void. Returns (void, view rect in pixels)."""
    seen, q = set(), [G.p, *G.targets, *G.blocks] + ([G.r] if G.r >= 0 else []) + ([G.r2] if G.r2 >= 0 else [])
    while q:
        k = q.pop()
        x, y = k & 63, k >> 6
        if k in seen or k < 0 or x >= G.w or y >= G.h or k in G.walls:
            continue
        seen.add(k)
        q += [k + 1, k - 1, k + 64, k - 64]
    void, x0, y0, x1, y1 = set(), 99, 99, -1, -1
    for y in range(G.h):
        for x in range(G.w):
            k = y * 64 + x
            keep = k in seen
            if not keep and k in G.walls:
                keep = any((k + a + b * 64) in seen and 0 <= x + a < G.w for a in (-1, 0, 1) for b in (-1, 0, 1))
            if not keep:
                void.add(k)
                continue
            x0, y0, x1, y1 = min(x0, x), min(y0, y), max(x1, x), max(y1, y)
    if x1 < 0:
        x0, y0, x1, y1 = 0, 0, G.w - 1, G.h - 1

    def all_wall(ax, ay, bx, by):
        return all((y * 64 + x) in void or (y * 64 + x) in G.walls for y in range(ay, by + 1) for x in range(ax, bx + 1))
    tl = T - BW - 1 if all_wall(x0, y0, x0, y1) else 0
    tr = T - BW - 1 if all_wall(x1, y0, x1, y1) else 0
    tt = 2 if all_wall(x0, y0, x1, y0) else 0
    tb = T - BW - 1 if all_wall(x0, y1, x1, y1) else 0
    view = pygame.Rect(x0 * T + tl, y0 * T + tt, (x1 - x0 + 1) * T - tl - tr, (y1 - y0 + 1) * T - tt - tb)
    return void, view


def build_bg(G, th=0):
    """Returns (background surface, view rect, server LED list)."""
    void, view = room(G)
    leds = []
    s = pygame.Surface((G.w * T, G.h * T), pygame.SRCALPHA)
    W = G.walls.__contains__

    def kind(k, x, y):
        if x < 0 or y < 0 or x >= G.w or y >= G.h or k in void:
            return 'v'
        return 'w' if W(k) else 'f'
    for y in range(G.h):
        for x in range(G.w):
            k = y * 64 + x
            if k in void:
                continue
            ox, oy = x * T, y * T
            if W(k):
                n = [kind(k - 64, x, y - 1), kind(k + 64, x, y + 1), kind(k - 1, x - 1, y), kind(k + 1, x + 1, y),
                     kind(k - 65, x - 1, y - 1), kind(k - 63, x + 1, y - 1), kind(k + 63, x - 1, y + 1), kind(k + 65, x + 1, y + 1)]
                if 'v' in n:
                    trim_tile(s, ox, oy, n, x, y, th, leds)
                else:
                    wall_tile(s, ox, oy, n, x, y, th, leds)
            else:
                floor_tile(s, ox, oy, x, y, th)
                mech_tile(s, ox, oy, G, k)
                if W(k - 64):
                    blend(s, (0, 0, 0, 107), ox, oy, T, 3); blend(s, (0, 0, 0, 51), ox, oy + 3, T, 3)
                if W(k - 1):
                    blend(s, (0, 0, 0, 56), ox, oy, 3, T)
    # soft vignette over the view (multiplies colour only, so the void stays transparent)
    vg = pygame.Surface(s.get_size())
    vg.fill((255, 255, 255))
    for i in range(6):
        g = 205 + i * 9
        pygame.draw.rect(vg, (g, g, g), view.inflate(-i * 6, -i * 6), width=3)
    s.blit(vg, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
    return s, view, leds


class Sprites:
    def __init__(self):
        self.p1, self.p2 = {}, {}
        for p, shirt in ((self.p1, P1), (self.p2, P2)):
            pal = {**HP, **shirt}
            p['D'], p['U'], p['R'] = mk(HERO, pal), mk(HERO_B, pal), mk(HERO_S, pal)
            for key, rows in WALK.items():
                p[key] = mk(rows, pal)
            p['L'] = pygame.transform.flip(p['R'], True, False)
            for st in (1, 2):
                p[('L', st)] = pygame.transform.flip(p[('R', st)], True, False)
        self.bot = mk(BOT, {'k': '#120d0b', 'g': '#c4c7cc', 'G': '#80868d', 'D': '#2b2f34', 'r': '#ff2340'})
        self.bot2 = mk(BOT, {'k': '#120d0b', 'g': '#e8b04a', 'G': '#a8742a', 'D': '#2b2f34', 'r': '#ff2340'})
        self.crate = make_crate(False)
        self.lit = make_crate(True)
        self.bcrate = make_crate(False, True)
        self.blit = make_crate(True, True)
