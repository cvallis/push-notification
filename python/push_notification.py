"""Push Notification: Sokoban, except the AI pushes back.

Desktop edition (pygame). Same levels, snark, modes and co-op protocol as the
web and Android builds.

    pip install -r requirements.txt
    python push_notification.py                      # play
    python push_notification.py --server ws://192.168.1.20:8765   # online co-op relay

Keys: arrows/WASD move, Space wait, Z undo, R restart, L levels, C co-op,
H help, M music, V voice, Esc settings, F11 fullscreen.
"""
import argparse
import json
import math
import os
import random
import sys
import time

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
import pygame  # noqa: E402

from pn_art import T, Sprites, build_bg  # noqa: E402
from pn_audio import Audio, track_for  # noqa: E402
from pn_engine import Level, State, analyse, bot_move, dead_crates, find_hint, human_move, init_state, kx, ky, mv, plate_on, route1, won, xform  # noqa: E402
from pn_net import Net  # noqa: E402
from pn_voice import Voice  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = json.load(open(os.path.join(HERE, "game_data.json"), encoding="utf-8"))
PERSONA = DATA.get("PERSONA", {})
LEVELS, PAR, MODES, LINES = DATA["LEVELS"], DATA["PAR"], DATA["MODES"], DATA["LINES"]
POOL = DATA.get("POOL", [])
MECH_TIP = {"none": "", "ice": " Ice today. Crates slide until something stops them.", "oneway": " One-way doors. Follow the arrows or bounce off them.", "blue": " Blue crates only count on blue pads.", "plate": " Put a crate on the plate and my route changes.", "bot2": " Two robots today. I brought a friend. He's worse."}
MODE_KEYS = ["classic", "easy", "spiteful", "mixed"]
COOP = False  # co-op is parked for now: set True to bring it back
HINTS = DATA["HINTS"]
CHANCE = {"slide": .5, "oneway": .6, "plate": .8, "push": .2, "botpush": .25, "wall": .35, "stuck": .45, "wait": .4, "botblocked": .5, "ontarget": .6, "botlocked": .5, "offtarget": .8, "bumpbot": .7, "bumpfriend": .7}
LOWK = {"slide", "oneway", "push", "botpush", "wall", "stuck", "wait", "botblocked", "botjam", "botlocked", "ontarget", "offtarget", "bumpbot", "bumpfriend", "undo", "restart", "coopturn", "benched", "idle"}
PRI = ["botknock", "bothelp", "plate", "botjam", "botlocked", "offtarget", "ontarget", "slide", "botblocked", "bumpbot", "bumpfriend", "stuck", "oneway", "wall", "wait", "botpush", "push"]
STALLS = ("botjam", "botblocked", "botlocked")
CODECH = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
SAVE = os.path.join(os.path.expanduser("~"), ".push_notification.json")
MODE_LINES = {
    "classic": "Classic mode. They've benched me. I'll be heckling from the sidelines, which honestly suits me.",
    "easy": "Easy mode. I'm not allowed to touch crates on targets. Training wheels, but for your dignity.",
    "spiteful": "Spiteful mode. Finally. Let's see how you do when I'm actually trying.",
    "mixed": "Mixed mode. Sometimes I play, sometimes I just watch you struggle. You won't know which until it's too late.",
}

COL = {k: pygame.Color(v) for k, v in {
    "shell": "#d4cdbf", "shell2": "#c6bfb0", "bezel": "#4a443e", "screen": "#0b1a1c", "hud": "#071012", "ink": "#fff4e6",
    "gold": "#ffd23f", "orange": "#ff5a36", "teal": "#2ec4b6", "red": "#ff2340", "dpad": "#2b2826", "ab": "#e0452b",
    "abdark": "#a8321e", "label": "#5a4f44", "pill": "#8f877b", "cream": "#fff4e6", "dark": "#17120f", "brown": "#8a6a45",
}.items()}


def load_save():
    try:
        with open(SAVE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:  # noqa: BLE001
        return {}


class Game:
    def __init__(self, server=""):
        pygame.init()
        pygame.display.set_caption("Push Notification")
        self.win = pygame.display.set_mode((1280, 760), pygame.RESIZABLE)
        self.fonts = {}
        self.spr = Sprites()
        pygame.display.set_icon(pygame.transform.scale(self.spr.bot, (64, 64)))
        self.audio = Audio()
        self.voice = Voice()
        sv = load_save()
        if sv.get("lvver", 1) < 2:  # a tutorial level was added at position 3
            nb = {}
            for k, v in (sv.get("best") or {}).items():
                mm = __import__("re").match(r"^([a-z]+)(\d+)$", k)
                if mm:
                    i = int(mm.group(2))
                    nb[mm.group(1) + str(i + 1 if i >= 2 else i)] = v
            sv["best"] = nb
            if int(sv.get("unlocked", 1)) > 2:
                sv["unlocked"] = int(sv["unlocked"]) + 1
            if int(sv.get("cur", 0)) >= 2:
                sv["cur"] = int(sv["cur"]) + 1
            sv["resume"] = None
        self.unlocked = int(sv.get("unlocked", 1))
        self.best = sv.get("best", {})
        self.mode = sv.get("mode", "spiteful") if sv.get("mode") in MODES else "spiteful"
        self.players = sv.get("players", "solo") if COOP and sv.get("players") in ("solo", "local") else "solo"
        self.music_on = bool(sv.get("music", False))
        self.sfx_on = bool(sv.get("sfx", True))
        self.voice_on = bool(sv.get("voice", True)) and self.voice.available
        self.voice.set_preset(sv.get("voicePreset", "deadpan"))
        self.cc_on = bool(sv.get("cc", True)) or not self.voice.available
        self.vol_m = float(sv.get("volM", .6))
        self.vol_v = float(sv.get("volV", .5))
        self.tipped = bool(sv.get("tipped", False))
        self.bags = sv.get("bags", {}) if isinstance(sv.get("bags"), dict) else {}
        self.stars = sv.get("stars", {}) if isinstance(sv.get("stars"), dict) else {}
        self.resume = sv.get("resume")
        d = lambda k: sv.get(k) if isinstance(sv.get(k), dict) else {}  # noqa: E731
        self.perfects, self.daily_log = d("perfects"), d("daily")
        self.mods = {"undo3": False, "exact": False, "memory": False, **d("mods")}
        self.mods_unlocked = bool(sv.get("modsUnlocked", False)) or self.unlocked >= 21
        self.erate = float(sv.get("erate", 2) or 2)
        self.eseen = sv.get("eseen") if isinstance(sv.get("eseen"), list) else []
        self.ecount = int(sv.get("ecount", 0) or 0)
        self.special, self.restarts_here, self.hint_offered, self.undos_used, self.exact_warned, self.agit = None, 0, False, 0, False, 0.0
        self.last_perfect, self.hold_start = False, None
        self.hint_dir, self.hint_used, self.dead_now, self.was_dead, self.last_stars = None, False, [], False, 0
        self.busy_until, self.last_low, self.nags = 0, -99, 0
        self.server = server
        self.net = None
        self.net_status = ""
        self.code_input = None  # str while typing a room code
        self.menu = None  # None or dict(page, sel)
        self.cc_text, self.cc_shown, self.cc_until, self.cc_start = "", 0, 0, 0
        self.say_n, self.say_t = 0, ""
        self.last_pick = {}
        self.parts = []
        self.facing = ["D", "D"]
        self.time = 0
        self.last_input = time.time()
        self.next_nag = 25
        self.nags = 0
        self.shake_t = 0
        self.reset_fx()
        self.tip_until = time.time() + 7 if not self.tipped else 0
        self.lvl = min(int(sv.get("cur", 0)), len(LEVELS) - 1)
        self.audio.set_music(self.music_on, self.vol_m)
        if not self.resume_game():
            self.start(self.lvl)

    # ------------------------------------------------------------ persistence
    def save(self):
        data = {"unlocked": self.unlocked, "best": self.best, "mode": self.mode, "players": self.players, "music": self.music_on,
                "sfx": self.sfx_on, "voice": self.voice_on, "voicePreset": self.voice.p["id"], "cc": self.cc_on, "volM": self.vol_m, "volV": self.vol_v,
                "tipped": self.tipped or time.time() > self.tip_until, "cur": self.lvl, "bags": self.bags, "stars": self.stars, "resume": self.resume_data(), "lvver": 2, "perfects": self.perfects, "daily": self.daily_log, "mods": self.mods,
                "modsUnlocked": self.mods_unlocked, "erate": self.erate, "eseen": self.eseen[-60:], "ecount": self.ecount}
        try:
            with open(SAVE, "w", encoding="utf-8") as f:
                json.dump(data, f)
        except Exception:  # noqa: BLE001
            pass

    # ------------------------------------------------------------ helpers
    def font(self, name, size):
        key = (name, size)
        if key not in self.fonts:
            path = os.path.join(HERE, "assets", "PressStart2P.ttf" if name == "px" else "VT323.ttf")
            self.fonts[key] = pygame.font.Font(path, max(6, int(size)))
        return self.fonts[key]

    def eff(self, l=None):
        l = self.lvl if l is None else l
        return ("classic" if l % 2 == 0 else "spiteful") if self.mode == "mixed" else self.mode

    def opt(self):
        return self.special["opt"][self.cur_mode] if self.special else PAR[self.cur_mode][self.lvl]

    def par(self):
        return math.ceil(self.opt() * 1.1)

    def any_mod(self):
        return self.mods_unlocked and any(self.mods.values())

    def label(self):
        return self.special["label"] if self.special else f"Level {self.lvl + 1}: {LEVELS[self.lvl]['name']}"

    def band(self):
        return self.special["band"] if self.special else track_for(self.lvl)

    def agitate(self, dv):
        old = self.agit
        self.agit = max(0.0, min(1.0, self.agit + dv))
        if old < .5 <= self.agit:
            self.set_mood("angry", 2)
            self.say(self.pick("agitated"))
        elif old < .85 <= self.agit:
            self.set_mood("glitch", 2.5)
            self.say(self.pick("unhinged"))

    # ------------------------------------------------------------ daily and endless
    def mk_special(self, kind, src, t, label, sid):
        lv = xform(src, t)
        lv["name"] = label
        lv["intro"] = self.deck(LINES["daily" if kind == "daily" else "endless"], "intro:" + kind) + MECH_TIP.get(src["mech"], "")
        return {"kind": kind, "lv": lv, "opt": {"classic": src["c"], "easy": src["e"], "spiteful": src["s"]}, "label": label, "id": sid,
                "band": min(2, int((src["t"] - 1) / 3.4)), "tier": src["t"]}

    @staticmethod
    def day_num():
        import datetime
        return (datetime.date.today() - datetime.date(1970, 1, 1)).days

    def daily_puzzle(self):
        import datetime
        n = self.day_num()
        src = POOL[(n * 7919) % len(POOL)]
        return self.mk_special("daily", src, (n * 31) % 8, "Daily " + datetime.date.today().strftime("%b %-d" if os.name != "nt" else "%b %d"), "d" + str(n))

    def play_daily(self):
        sp = self.daily_puzzle()
        self.play_special(sp)
        if sp["id"] in self.daily_log:
            self.say_local(self.pick("dailydone"))

    def play_endless(self, skipped=False):
        if skipped and self.special and self.special["kind"] == "endless" and not self.over and self.moves > 0:
            self.erate = max(1.0, self.erate - .3)
        want = round(self.erate)
        c = []
        for w in range(10):
            c = [i for i, l in enumerate(POOL) if abs(l["t"] - want) <= w and i not in self.eseen]
            if len(c) >= 4:
                break
        if not c:
            c = list(range(len(POOL)))
        i = random.choice(c)
        self.eseen = (self.eseen + [i])[-60:]
        self.ecount += 1
        self.play_special(self.mk_special("endless", POOL[i], random.randrange(8), f"Endless #{self.ecount}", "e" + str(i)))

    def rate_endless(self, perfect):
        o = self.opt()
        d = .7 if self.moves <= o else .4 if self.moves <= self.par() else .1 if self.moves <= math.ceil(o * 1.35) else -.3
        if self.hint_used:
            d -= .4
        if self.restarts_here > 2:
            d -= .2
        if perfect:
            d += .2
        self.erate = max(1.0, min(10.0, self.erate + d))

    def two(self):
        return self.players == "local" or (self.net is not None and (self.net.role == "guest" or self.net.guest is not None))

    def is_guest(self):
        return self.net is not None and self.net.role == "guest"

    def pick(self, k):
        """A voice with a personality slips its own lines in about 40% of the time."""
        pv = PERSONA.get(self.voice.p["id"], {})
        if pv.get(k) and random.random() < (.75 if k in ("agitated", "unhinged") else .4):
            return self.deck(pv[k], self.voice.p["id"] + ":" + k)
        return self.deck(LINES[k], k)

    def deck(self, a, k):
        """No-repeat deck per situation: every line plays once before any repeats (kept between sessions)."""
        b = self.bags.get(k)
        if not isinstance(b, list) or not b or any(not isinstance(i, int) or i >= len(a) for i in b):
            b = list(range(len(a)))
            random.shuffle(b)
            if len(b) > 1 and b[-1] == self.last_pick.get(k):
                b[0], b[-1] = b[-1], b[0]
        i = b.pop()
        self.bags[k] = b
        self.last_pick[k] = i
        return a[i]

    def fill(self, t):
        return t.replace("{m}", str(self.moves)).replace("{p}", str(self.par())).replace("{n}", str(self.S.turn + 1))

    def sfx(self, k):
        self.audio.play(k, self.sfx_on)

    # ------------------------------------------------------------ talking
    def say_local(self, t):
        self.cc_text, self.cc_shown, self.cc_start = t, 0, self.time
        self.cc_until = self.time + 2.2 + len(t) * .055
        if self.voice_on:
            self.voice.speak(t, self.vol_v, self.agit)

    def can_low(self):
        return not (self.time < self.busy_until or self.voice.speaking() or (self.cc_text and self.cc_shown < len(self.cc_text)) or self.time - self.last_low < 7)

    def say(self, t, pri="hi"):
        """Important lines always play; chatter waits for quiet and is rationed."""
        if pri == "lo":
            if not self.can_low():
                self.push()
                return False
            self.last_low = self.time
        self.busy_until = self.time + 1.2 + len(t) * .06
        self.say_n += 1
        self.say_t = t
        self.say_local(t)
        self.push()

    def talking(self):
        return self.voice.speaking() or (self.cc_text and self.cc_shown < len(self.cc_text))

    # ------------------------------------------------------------ game flow
    def start(self, i, quiet=False):
        if i != self.lvl or self.special:
            self.restarts_here, self.hint_offered = 0, False
        self.special = None
        self.lvl = i
        self.cur_mode = self.eff(i)
        self.begin(LEVELS[i], quiet)

    def play_special(self, sp, quiet=False):
        if not self.special or self.special["id"] != sp["id"]:
            self.restarts_here, self.hint_offered = 0, False
        self.special = sp
        self.cur_mode = "spiteful" if self.mode == "mixed" else self.mode
        self.begin(sp["lv"], quiet)

    def begin(self, lv, quiet):
        self.G = Level(lv)
        G = self.G
        self.S = init_state(G, self.cur_mode, self.two())
        self.hist, self.moves, self.over, self.last_stall, self.slow_said = [], 0, False, None, False
        self.hint_dir, self.hint_used, self.dead_now, self.was_dead = None, False, [], False
        self.undos_used, self.exact_warned, self.agit = 0, False, self.agit * .75
        analyse(G)
        self.audio.set_track(self.band() * 7, self.music_on, self.vol_m)
        self.build_board()
        self.reset_fx()
        self.sync()
        self.save()
        if quiet:
            self.push()
        else:
            self.say(self.intro())

    def intro(self):
        if self.cur_mode == "classic":
            return self.pick("classicIntro")
        t = self.G.intro
        return t + " Easy mode, so crates on targets are off limits to me. Lucky you." if self.cur_mode == "easy" else t

    def build_board(self):
        self.theme = self.band()
        self.bg, self.view, self.leds = build_bg(self.G, self.theme)
        self.full = pygame.Surface((self.G.w * T, self.G.h * T), pygame.SRCALPHA)
        self.nat = self.full.subsurface(self.view)

    def reset_fx(self):
        self.mood, self.mood_until, self.win_t, self.flashes, self.push_fx = "", 0, -9, [], {}
        self.parts = []

    def set_mood(self, m, dur):
        self.mood, self.mood_until = m, self.time + dur

    def mood_now(self):
        return self.mood if self.time < self.mood_until else ""

    def sync(self):
        self.crates = [[k, kx(k), ky(k), 0, 0, 0, False] for k in self.S.b]
        self.pd = [[kx(k), ky(k)] for k in self.S.ps]
        self.bd = [kx(self.S.r), ky(self.S.r)]
        self.bd2 = [kx(self.S.r2), ky(self.S.r2)]

    def act(self, d, who=None):
        if self.is_guest():
            self.guest_send(d)
            return
        if self.over:
            return
        if who is None:
            who = self.S.turn
        if self.net and self.net.guest and who != self.S.turn:
            if who == 0:
                self.say_local("Not your turn. Your partner is thinking. Allegedly.")
            return
        n = self.S.copy()
        moved = []
        ok, hev = human_move(self.G, n, self.S.turn, d, moved)
        if not ok:
            self.shake_t = .18
            self.sfx("bump")
            self.react(hev)
            return
        self.hist.append((self.S.copy(), self.moves, self.last_stall))
        bev = bot_move(self.G, n, self.cur_mode, moved)
        stall = bev[0] if bev and bev[0] in STALLS else None
        ev = hev + [e for e in bev if e not in STALLS or stall != self.last_stall]
        self.last_stall = stall
        self.S = n
        self.moves += 1
        self.hint_dir = None
        if "ontarget" in ev:
            self.agitate(.06)
        elif "push" in ev:
            self.agitate(.005)
        if "botknock" in ev:
            self.agitate(-.06)
        if self.any_mod() and self.mods["exact"] and not self.special and not self.exact_warned and self.moves > self.opt() and not won(self.G, n):
            self.exact_warned = True
            self.say(self.pick("exactfail"))
        if self.two():
            self.S.turn = 1 - self.S.turn
        self.animate(moved, ev)
        if won(self.G, self.S):
            self.finish()
            return
        self.save()
        wd = self.was_dead
        self.check_dead()
        if self.dead_now and not wd:
            return
        if not self.slow_said and self.moves >= self.par() * 2 and self.moves > 8:
            self.slow_said = True
            self.say(self.fill(self.pick("slow")))
            return
        if not self.react(ev):
            if self.two() and random.random() < .12 and self.can_low():
                self.say(self.fill(self.pick("coopturn")), "lo")
            else:
                self.push()

    def react(self, ev):
        for k in PRI:
            if k not in ev:
                continue
            if k in CHANCE and random.random() > CHANCE[k]:
                continue
            if k in LOWK and not self.can_low():
                return True
            if k == "push" and self.cur_mode == "classic" and random.random() < .5:
                self.say(self.pick("benched"), "lo")
                return True
            self.say(self.fill(self.pick(k)), "lo" if k in LOWK else "hi")
            return True
        return False

    def finish(self):
        self.over = True
        p, o = self.par(), self.opt()
        exact_fail = self.any_mod() and self.mods["exact"] and self.moves > o and not self.special
        perfect = self.moves <= o and not self.hint_used and not exact_fail
        st = 0 if exact_fail else min(2 if self.hint_used and not self.special else 3, 3 if self.moves <= p else 2 if self.moves <= math.ceil(p * 1.25) else 1)
        self.last_stars, self.last_perfect = st, perfect
        if self.special:
            if self.special["kind"] == "daily":
                prev = self.daily_log.get(self.special["id"])
                if not prev or self.moves < prev["m"]:
                    self.daily_log[self.special["id"]] = {"m": self.moves, "s": st, "p": perfect}
            else:
                self.rate_endless(perfect)
        elif not exact_fail:
            bk = self.cur_mode + str(self.lvl)
            if bk not in self.best or self.moves < self.best[bk]:
                self.best[bk] = self.moves
            if self.stars.get(bk, 0) < st:
                self.stars[bk] = st
            if perfect:
                self.perfects[bk] = 1
            if self.lvl + 1 >= self.unlocked and self.lvl + 1 < len(LEVELS):
                self.unlocked = self.lvl + 2
            if self.lvl >= 20 and not self.mods_unlocked:
                self.mods_unlocked = True
        self.save()
        self.agit_later = (self.time + 2.2, .2 if perfect else .12 if self.moves <= p else .03)
        self.sfx("win")
        self.burst(self.S.ps[0], COL["gold"], 24)
        self.win_juice()
        last = not self.special and self.lvl == len(LEVELS) - 1
        if exact_fail:
            self.say(self.pick("exactfail"))
        elif last:
            self.say("That was the last level. You beat me. I'm going to go recompile myself and think about what I've done. Not much, probably.")
        elif perfect and random.random() < .7:
            self.say(self.pick("perfect"))
        else:
            self.say(self.fill(self.pick(("stars3" if random.random() < .4 else "winpar") if st == 3 else ("stars1" if st == 1 and random.random() < .5 else ("winpar" if self.moves <= p else "win")))))

    def check_dead(self, silent=False):
        self.dead_now = dead_crates(self.G, self.S, self.cur_mode)
        d = bool(self.dead_now)
        if d and not self.was_dead and not silent:
            self.say(self.pick("deadlock"))
            self.set_mood("smug", 3.5)
            self.agitate(-.15)
        self.was_dead = d

    def win_juice(self):
        self.win_t = self.time
        self.set_mood("glitch", 1.6)
        cols = [pygame.Color(c) for c in ("#ff5a36", "#5dff8a", "#ffd23f", "#2ec4b6", "#fff4e6", "#ff2340")]
        v = self.view
        for i in range(46):
            self.parts.append([v.x + random.random() * v.w, v.y - random.random() * 24, (random.random() - .5) * 24, 10 + random.random() * 30,
                               1.2 + random.random() * .8, cols[i % 6], 28, 1 + i % 2])

    def hint(self):
        if self.over or self.is_guest():
            return
        if self.two():
            self.say_local("Hints are a solo thing. Figure it out together. Or don't. I'm not your guidance counselor.")
            return
        self.say_local("Thinking. Try not to touch anything.")
        self.draw()
        r = find_hint(self.G, self.S, self.cur_mode)
        if r == "slow":
            self.say(self.pick("hintslow"))
            return
        if not r:
            self.say(self.pick("hintnone"))
            return
        self.hint_dir, self.hint_used = r, True
        self.agitate(-.12)
        word = {"U": "up", "D": "down", "L": "left", "R": "right"}.get(r, "")
        self.say(self.pick("hintwait") if r == "W" else self.pick("hint").replace("{d}", word).replace("{D}", word.capitalize()))

    def resume_data(self):
        if self.two() or self.net or self.over or not hasattr(self, "S") or self.special:
            return None
        return {"l": self.lvl, "m": self.mode, "s": self.S.pack(), "mv": self.moves, "hu": self.hint_used}

    def resume_game(self):
        r = self.resume
        try:
            if not r or r["l"] != self.lvl or r["m"] != self.mode or self.two():
                return False
            self.start(self.lvl, True)
            rs = r.get("s") or {"ps": r["ps"], "b": r["b"], "r": r["r"], "ri": r["ri"]}
            self.S = State.unpack(rs)
            self.S.ps = self.S.ps[:1]
            self.S.ri %= max(1, len(route1(self.G, self.S)))
            self.moves, self.hint_used = int(r["mv"]), bool(r["hu"])
            self.sync()
            self.check_dead(True)
            self.say(self.pick("welcomeback"))
            return True
        except (KeyError, TypeError, ValueError):
            return False

    def undo(self):
        if self.is_guest():
            return
        if not self.hist:
            self.say("There's nothing to undo. You haven't done anything yet. Impressive, in a way.")
            return
        if self.any_mod() and self.mods["undo3"] and not self.special and self.undos_used >= 3:
            self.say_local("Undo limit reached. Challenge mode. You asked for this.")
            return
        self.undos_used += 1
        self.agitate(-.06)
        s, self.moves, self.last_stall = self.hist.pop()
        self.S = s
        self.over = False
        self.hint_dir = None
        self.sync()
        self.check_dead(True)
        self.save()
        if self.can_low():
            self.say(self.pick("undo"), "lo")
        else:
            self.push()

    def restart(self, quiet=False):
        if self.is_guest():
            return
        if self.special:
            self.play_special(self.special, True)
        else:
            self.start(self.lvl, True)
        self.restarts_here += 1
        if self.restarts_here >= 3 and not self.hint_used and not self.hint_offered and not self.two():
            self.hint_offered = True
            self.say(self.pick("hintoffer"))
        elif not quiet and self.can_low():
            self.say(self.pick("restart"), "lo")

    def next_level(self):
        if self.is_guest():
            return
        if self.special:
            if self.special["kind"] == "endless":
                self.play_endless()
            else:
                self.start(self.lvl)
            return
        self.start(0 if self.lvl == len(LEVELS) - 1 else self.lvl + 1)

    # ------------------------------------------------------------ effects
    def animate(self, moved, ev):
        for f, t in moved:
            for c in self.crates:
                if c[0] == f:
                    dx, dy = kx(t) - kx(f), ky(t) - ky(f)
                    c[0], c[3], c[4], c[5] = t, 1.0, (dx > 0) - (dx < 0), (dy > 0) - (dy < 0)
                    if len(c) < 7:
                        c.append(False)
                    c[6] = abs(dx) + abs(dy) > 1
                    break
            if t in self.G.targets:
                self.flashes.append([t, .45])
        if moved and moved[0][0] in self.S.ps:
            f, t = moved[0]
            self.push_fx[self.S.ps.index(f)] = (self.time, ("R" if kx(t) > kx(f) else "L") if kx(t) != kx(f) else ("D" if ky(t) > ky(f) else "U"))
        if len(self.pd) != len(self.S.ps):
            self.sync()
        if "botknock" in ev:
            self.set_mood("angry", 1.8)
        elif "botjam" in ev or "botlocked" in ev:
            self.set_mood("shock", 1.5)
        elif "bumpbot" in ev:
            self.set_mood("angry", 1.0)
        if "botknock" in ev:
            self.sfx("knock")
            if moved:
                self.burst(moved[-1][1], COL["red"], 14)
            self.shake_t = .18
        elif "ontarget" in ev or "bothelp" in ev:
            self.sfx("target")
            for m in moved:
                if m[1] in self.G.targets:
                    self.burst(m[1], pygame.Color("#5dff8a"), 18)
        elif "botjam" in ev or "botlocked" in ev:
            self.sfx("jam")
        elif "push" in ev or "botpush" in ev:
            self.sfx("push")
            if moved:
                k = moved[0][0]
                for _ in range(5):
                    self.parts.append([kx(k) * T + 8, ky(k) * T + 14, (random.random() - .5) * 30, -random.random() * 15, .3 + random.random() * .2, pygame.Color("#3c6f75")])
        else:
            self.sfx("move")

    def burst(self, k, c, n):
        for _ in range(n):
            a, v = random.random() * 6.28, 20 + random.random() * 50
            self.parts.append([kx(k) * T + 8, ky(k) * T + 8, math.cos(a) * v, math.sin(a) * v - 20, .5 + random.random() * .4, c])

    # ------------------------------------------------------------ online co-op
    def gstate(self):
        return {"l": self.lvl, "m": self.mode, "ps": list(self.S.ps), "b": list(self.S.b), "r": self.S.r, "ri": self.S.ri, "t": self.S.turn,
                "mv": self.moves, "o": 1 if self.over else 0, "sn": self.say_n, "st": self.say_t[:400], "ack": self.net.last_n if self.net else 0}

    def push(self):
        if self.net and self.net.role == "host" and self.net.ready:
            self.net.send({"k": "state", "g": self.gstate()})

    def host_room(self):
        if not self.server or self.net:
            return
        code = "".join(random.choice(CODECH) for _ in range(4))
        self.net = Net(self.server, "host", code)
        self.net_status = "Opening room " + code + "..."

    def join_room(self, code):
        if not self.server or self.net:
            return
        if len(code) != 4:
            self.say_local("A room code is four characters. Count them. I'll wait.")
            return
        self.net = Net(self.server, "guest", code)
        self.net_status = "Knocking on room " + code + "..."

    def leave_room(self, msg=None):
        if not self.net:
            return
        self.net.close()
        self.net = None
        self.net_status = ""
        self.players = "solo"
        self.start(self.lvl, True)
        self.say_local(msg or "Left the room. Just you and me again. Lucky me.")

    def guest_send(self, d):
        n = self.net
        if not n.host:
            self.say_local("Still waiting for the host. Patience. Look it up.")
        elif self.over:
            self.say_local("Level's done. The host picks what's next. You're along for the ride.")
        elif self.S.turn != 1:
            self.say_local("Not your turn. Orange is moving. Slowly. Painfully.")
        else:
            n.seq += 1
            n.send({"k": "move", "n": n.seq, "d": d})

    def pump_net(self):
        n = self.net
        if not n:
            return
        for m in n.poll():
            t = m.get("t")
            if t == "_error":
                self.leave_room("Couldn't reach the game server. " + ("Check the server address." if "websockets" not in m.get("why", "") else m["why"]))
                return
            if t == "_closed":
                self.leave_room("Lost the connection. Typical.")
                return
            if n.role == "host":
                if t == "joined":
                    n.ready = True
                    self.net_status = "Room " + n.code + ": waiting for your partner..."
                    self.start(self.lvl, True)
                    self.say("Room " + n.code + " is open. Give the code to your partner, so they can watch you fail from a different device.")
                elif t == "taken":
                    n.close()
                    self.net = None
                    self.host_room()
                    return
                elif t == "peer" and m.get("ev") == "join" and m.get("role") == "guest" and not n.guest:
                    n.guest, n.last_n = m.get("id"), 0
                    self.net_status = "Room " + n.code + ": partner connected. You move first."
                    self.start(self.lvl, True)
                    self.say("Player 2 has joined. Twice the incompetence, half the blame each. Orange goes first.")
                elif t == "peer" and m.get("ev") == "leave" and m.get("id") == n.guest:
                    n.guest = None
                    self.net_status = "Room " + n.code + ": waiting for your partner..."
                    self.start(self.lvl, True)
                    self.say("Your partner left. Can't say I blame them. Back to solo.")
                elif t == "msg" and m.get("from") == n.guest and isinstance(m.get("data"), dict):
                    d = m["data"]
                    if d.get("k") == "hello":
                        self.push()
                    elif d.get("k") == "move" and isinstance(d.get("n"), int) and d["n"] > n.last_n and d.get("d") in ("U", "D", "L", "R", "W"):
                        n.last_n = d["n"]
                        if self.S.turn == 1 and not self.over:
                            self.act(d["d"], 1)
                        else:
                            self.push()
            else:
                if t == "joined":
                    n.ready = True
                    h = next((p for p in m.get("peers", []) if isinstance(p, dict) and p.get("role") == "host"), None)
                    if not h:
                        self.leave_room("Nobody's hosting room " + n.code + ". Check the code, or go bully the host into checking it.")
                        return
                    n.host = h.get("id")
                    self.net_status = "Room " + n.code + ": connected. The host picks levels."
                    n.send({"k": "hello"})
                elif t == "nohost":
                    self.leave_room("Nobody's hosting room " + n.code + ". Check the code, or go bully the host into checking it.")
                    return
                elif t == "full":
                    self.leave_room("Room " + n.code + " already has two players. Three's a crowd. Two's barely tolerable.")
                    return
                elif t == "peer" and m.get("ev") == "leave" and m.get("id") == n.host:
                    self.leave_room("The host left. Abandoned, like a crate in a corner.")
                    return
                elif t == "msg" and m.get("from") == n.host and isinstance(m.get("data"), dict) and m["data"].get("k") == "state":
                    self.apply_state(m["data"].get("g"))

    def apply_state(self, g):
        ok_int = lambda v: isinstance(v, int) and -999 <= v < 64 * 64  # noqa: E731
        try:
            if not (isinstance(g["l"], int) and 0 <= g["l"] < len(LEVELS) and g["m"] in MODES and isinstance(g["ps"], list)
                    and 1 <= len(g["ps"]) <= 2 and all(ok_int(v) for v in g["ps"]) and all(ok_int(v) for v in g["b"]) and ok_int(g["r"])):
                return
        except (KeyError, TypeError):
            return
        fresh = g["l"] != self.lvl or g["m"] != self.mode
        if fresh:
            self.lvl, self.mode = g["l"], g["m"]
            self.cur_mode = self.eff()
            self.G = Level(LEVELS[self.lvl])
            self.build_board()
        old = set(self.S.b)
        nb = set(g["b"])
        prev = self.moves
        self.S = State(g["ps"], nb, g["r"], int(g.get("ri", 0)) % len(self.G.patrol), 1 if g.get("t") == 1 else 0)
        self.moves = g.get("mv", 0) if isinstance(g.get("mv"), int) else 0
        removed, added = [k for k in old if k not in nb], [k for k in nb if k not in old]
        if fresh or len(removed) != len(added) or len(removed) > 2 or len(self.pd) != len(self.S.ps):
            self.sync()
        else:
            for f in removed:
                t = min(added, key=lambda a: abs(kx(a) - kx(f)) + abs(ky(a) - ky(f)))
                added.remove(t)
                for c in self.crates:
                    if c[0] == f:
                        c[0] = t
        if self.moves != prev and not fresh:
            self.sfx("push" if removed else "move")
        was = self.over
        self.over = bool(g.get("o"))
        if self.over and not was:
            self.sfx("win")
        if isinstance(g.get("st"), str) and g.get("sn") != self.net.sn:
            self.net.sn = g.get("sn")
            self.say_local(g["st"][:400])

    # ------------------------------------------------------------ dialogs (settings, levels, co-op, help)
    def menu_items(self):
        pg = self.menu["page"]
        on = lambda b: "ON" if b else "OFF"  # noqa: E731
        close = ("CLOSE", "", self.close_menu, None)
        if pg == "settings":
            return [("DIFFICULTY", MODES[self.mode].upper(), lambda: self.cyc_mode(1), self.cyc_mode),
                    ("~" + HINTS[self.mode], "", None, None),
                    *([("PLAYERS", "ONLINE" if self.net else ("SAME KEYBOARD" if self.players == "local" else "SOLO"), lambda: self.cyc_players(1), self.cyc_players)] if COOP else []),
                    ("MUSIC", on(self.music_on), self.tog_music, lambda d: self.tog_music()),
                    ("SOUND FX", on(self.sfx_on), self.tog_sfx, lambda d: self.tog_sfx()),
                    ("VOICE", on(self.voice_on) if self.voice.available else "NONE", self.tog_voice, lambda d: self.tog_voice()),
                    ("SPITE VOICE", f"< {self.voice.p['name'].upper()} >", lambda: self.cyc_voice(1), self.cyc_voice),
                    ("CAPTIONS", on(self.cc_on), self.tog_cc, lambda d: self.tog_cc()),
                    *([("CHALLENGE: UNDO LIMIT 3", on(self.mods["undo3"]), lambda: self.tog_mod("undo3"), lambda d: self.tog_mod("undo3")),
                       ("CHALLENGE: EXACT PAR", on(self.mods["exact"]), lambda: self.tog_mod("exact"), lambda d: self.tog_mod("exact")),
                       ("CHALLENGE: MEMORY", on(self.mods["memory"]), lambda: self.tog_mod("memory"), lambda d: self.tog_mod("memory"))]
                      if self.mods_unlocked else [("~Challenges unlock after level 21.", "", None, None)]),
                    ("MUSIC VOLUME", f"< {round(self.vol_m * 100)}% >", lambda: self.adj_vol("m", 1), lambda d: self.adj_vol("m", d)),
                    ("VOICE VOLUME", f"< {round(self.vol_v * 100)}% >", lambda: self.adj_vol("v", 1), lambda d: self.adj_vol("v", d)),
                    ("QUIT GAME", "", self.quit, None), close]
        if pg == "levels":
            dd = self.daily_log.get("d" + str(self.day_num()))
            items = [("DAILY PUZZLE", "Done" if dd else "New today", lambda: (self.close_menu(), self.play_daily()), None, False),
                     ("ENDLESS", f"Level {round(self.erate)}", lambda: (self.close_menu(), self.play_endless(True)), None, False)]
            for i, l in enumerate(LEVELS):
                locked = i >= self.unlocked
                bs = self.best.get(self.eff(i) + str(i))
                pk = self.eff(i) + str(i)
                sub = "Locked" if locked else (f"Best {bs}" + (" PERFECT" if self.perfects.get(pk) else "") if bs else f"Par {math.ceil(PAR[self.eff(i)][i] * 1.1)}")
                items.append((l["name"], sub, (lambda i=i: self.pick_level(i)), None, locked))
            return items
        if pg == "online":
            if not self.server:
                return [("~Online co-op needs a relay server.", "", None, None),
                        ("~Same Wi-Fi: run play_local.py on one computer, then start this game with --server ws://ITS-IP:8765", "", None, None),
                        ("~Over the internet: deploy the AWS server and use its wss:// address.", "", None, None), close]
            if self.net:
                return [("~" + self.net_status, "", None, None), ("ROOM CODE", self.net.code, None, None),
                        ("LEAVE ROOM", "", lambda: (self.leave_room(), self.go("online")), None), close]
            return [("~Host a room and give your partner the code, or join theirs. Web, phone and desktop players can share a room.", "", None, None),
                    ("HOST A ROOM", "", lambda: (self.host_room(), self.go("online")), None),
                    ("JOIN A ROOM", (self.code_input + "_") if self.code_input is not None else "TYPE CODE", self.begin_code, None),
                    ("~Server: " + self.server[:60], "", None, None), close]
        if pg == "help":
            return [("~Push every crate onto a glowing green pad. You can push but never pull, one crate at a time.", "", None, None),
                    ("~SPITE takes one step along its red-dot route after each of your moves, and shoves any crate in its way. A level counts only when every pad is covered after SPITE moves.", "", None, None),
                    ("~Classic: no robot, just heckling. Easy: SPITE won't touch crates on pads. Spiteful: anything goes. Mixed: alternates.", "", None, None),
                    ("~Tiles: ice slides crates until they hit something. Arrows are one-way doors for you, crates and SPITE. Blue crates only count on blue pads. A crate on a plate reroutes SPITE. The amber robot is a second SPITE.", "", None, None),
                    ("~Modes (in Levels): a daily puzzle, and endless puzzles matched to how you play. Solve in the fewest moves possible for a Perfect. Challenges unlock after level 21.", "", None, None),
                    ("~Keys: Arrows/WASD move, Space wait, Z undo, hold R to restart, H hint (caps a campaign level at 2 stars), L levels, M music, V voice, Esc settings, ? help, F11 fullscreen.", "", None, None),
                    close]
        return []

    def guard(self, fn):
        if self.is_guest():
            self.say_local("The host is in charge of that. You're just the muscle.")
            self.close_menu()
        else:
            fn()

    def go(self, page, sel=None):
        self.menu = {"page": page, "sel": 0}
        items = self.menu_items()
        first = next((i for i, it in enumerate(items) if not it[0].startswith("~") and (it[2] or it[3])), 0)
        if page == "levels":
            first = self.lvl + 2
        self.menu["sel"] = sel if sel is not None else first

    def open_menu(self, page="settings"):
        if page == "levels" and self.is_guest():
            self.say_local("The host is in charge of that. You're just the muscle.")
            return
        self.go(page)
        self.voice.stop()

    def close_menu(self):
        self.menu = None
        self.code_input = None

    def menu_key(self, k):
        items = self.menu_items()
        sel = self.menu["sel"]
        if self.menu["page"] == "levels":
            n = len(items)
            step = {"L": -1, "R": 1, "U": -5, "D": 5}.get(k)
            if step:
                self.menu["sel"] = max(0, min(n - 1, sel + step))
                self.sfx("menu")
            elif k in ("A", "W"):
                items[sel][2]()
            elif k == "B":
                self.close_menu()
            return
        selectable = [i for i, it in enumerate(items) if not it[0].startswith("~") and (it[2] or it[3])]
        if k in ("U", "D") and selectable:
            pos = selectable.index(sel) if sel in selectable else 0
            self.menu["sel"] = selectable[(pos + (-1 if k == "U" else 1)) % len(selectable)]
            self.sfx("menu")
        elif k in ("L", "R"):
            it = items[sel]
            if it[3]:
                it[3](-1 if k == "L" else 1)
                self.sfx("menu")
        elif k in ("A", "W"):
            it = items[sel]
            if it[2]:
                self.sfx("push")
                it[2]()
        elif k == "B":
            if self.code_input is not None:
                self.code_input = None
            else:
                self.close_menu()

    def pick_level(self, i):
        if i >= self.unlocked:
            self.say_local("Locked. Earn it. I know, a foreign concept.")
            return
        self.close_menu()
        back = i < self.lvl
        self.start(i, back)
        if back:
            self.say("Going back to an easier level? Relatable.")

    def cyc_mode(self, d):
        if self.is_guest():
            return self.guard(lambda: None)
        self.mode = MODE_KEYS[(MODE_KEYS.index(self.mode) + d) % 4]
        self.start(self.lvl, True)
        self.say(MODE_LINES[self.mode])

    def cyc_players(self, d):
        if self.net:
            self.go("online")
            return
        self.players = "local" if self.players == "solo" else "solo"
        self.start(self.lvl, True)
        self.say("Two of you on one keyboard? Great. Twice the incompetence, half the blame each. Orange goes first."
                 if self.players == "local" else "Back to just you. Finally, someone I can blame clearly.")

    def begin_code(self):
        self.code_input = ""

    def tog_music(self):
        self.music_on = not self.music_on
        self.audio.set_music(self.music_on, self.vol_m)
        self.save()

    def tog_sfx(self):
        self.sfx_on = not self.sfx_on
        self.save()

    def cyc_voice(self, d=1):
        from pn_voice import PRESETS
        self.voice.preset = (self.voice.preset + (d or 1)) % len(PRESETS)
        if self.voice.available and not self.voice_on:
            self.voice_on = True
        self.say_local(self.voice.p["line"])
        self.save()

    def tog_voice(self):
        if not self.voice.available:
            self.say_local("No speech engine found on this computer. On Linux, install espeak-ng. Captions will have to do.")
            return
        self.voice_on = not self.voice_on
        if self.voice_on:
            self.say_local("Voice enabled. Now you can hear the disappointment too.")
        else:
            self.voice.stop()
            self.say_local("Muted me? Rude. I'll just type my contempt, then.")
        self.save()

    def tog_mod(self, k):
        self.mods[k] = not self.mods[k]
        self.save()

    def tog_cc(self):
        self.cc_on = not self.cc_on
        self.save()

    def adj_vol(self, which, d):
        if which == "m":
            self.vol_m = round(max(0, min(1, self.vol_m + d * .1)), 2)
            self.audio.music_volume(self.vol_m)
        else:
            self.vol_v = round(max(0, min(1, self.vol_v + d * .1)), 2)
            if self.voice_on:
                self.voice.speak("Is this better? I can always get louder. Spiritually.", self.vol_v)
        self.save()

    def quit(self):
        self.save()
        self.voice.stop()
        if self.net:
            self.net.close()
        pygame.quit()
        sys.exit(0)

    # ------------------------------------------------------------ input
    def press(self, d):
        self.poke()
        if self.menu:
            self.menu_key(d)
        elif not self.over:
            self.act(d)

    def do_wait(self):
        self.poke()
        if self.menu:
            self.menu_key("A")
        elif self.over:
            self.next_level()
        elif self.cur_mode != "classic":
            self.act("W")

    def do_undo(self):
        self.poke()
        if not self.menu:
            self.undo()

    def do_restart(self):
        self.poke()
        if self.menu:
            return
        if self.over and not self.is_guest():
            self.restart(True)
            self.say("Again? Masochist. I like it.")
        else:
            self.restart()

    def toolbar(self, key):
        self.poke()
        if key == "undo":
            self.do_undo()
        elif key == "hint":
            self.close_menu()
            self.hint()
        elif key == "restart":
            self.close_menu()
            self.do_restart()
        else:
            page = {"levels": "levels", "coop": "online", "settings": "settings", "help": "help"}[key]
            if self.menu and self.menu["page"] == page:
                self.close_menu()
            else:
                self.open_menu(page)

    def poke(self):
        self.last_input = time.time()
        self.next_nag = 25
        self.nags = 0

    def on_key(self, e):
        if self.code_input is not None:
            if e.key == pygame.K_BACKSPACE:
                self.code_input = self.code_input[:-1]
            elif e.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                code, self.code_input = self.code_input, None
                self.join_room(code)
                self.go("online")
            elif e.key == pygame.K_ESCAPE:
                self.code_input = None
            elif e.unicode and e.unicode.upper() in CODECH + "01IOL" and len(self.code_input) < 4:
                self.code_input += e.unicode.upper()
            return
        k = e.key
        dirs = {pygame.K_UP: "U", pygame.K_w: "U", pygame.K_DOWN: "D", pygame.K_s: "D", pygame.K_LEFT: "L", pygame.K_a: "L", pygame.K_RIGHT: "R", pygame.K_d: "R"}
        if k in dirs:
            self.press(dirs[k])
        elif k == pygame.K_SPACE:
            self.do_wait()
        elif k in (pygame.K_RETURN, pygame.K_KP_ENTER):
            self.do_wait() if (self.menu or self.over) else None
        elif k in (pygame.K_z, pygame.K_u):
            self.do_undo()
        elif k == pygame.K_BACKSPACE:
            self.menu_key("B") if self.menu else self.do_undo()
        elif k == pygame.K_ESCAPE:
            self.close_menu() if self.menu else self.open_menu("settings")
        elif k == pygame.K_r:
            if self.menu or self.over:
                self.do_restart()
            elif self.hold_start is None:
                self.hold_start = time.time()
        elif k == pygame.K_l:
            self.toolbar("levels")
        elif k == pygame.K_c and COOP:
            self.toolbar("coop")
        elif k == pygame.K_h:
            self.toolbar("hint")
        elif k in (pygame.K_SLASH, pygame.K_F1):
            self.toolbar("help")
        elif k == pygame.K_m:
            self.tog_music()
        elif k == pygame.K_v:
            self.tog_voice()
        elif k == pygame.K_F11:
            pygame.display.toggle_fullscreen()

    # ------------------------------------------------------------ update
    def update(self, dt):
        self.time += dt
        self.pump_net()
        sp = dt * 9
        for c in self.crates:
            self.approach(c, 1, kx(c[0]), ky(c[0]), dt * 13 if c[6] else sp, 20 if c[6] else 2.5)
        for i, k in enumerate(self.S.ps):
            if i < len(self.pd):
                p = self.pd[i]
                dx, dy = kx(k) - p[0], ky(k) - p[1]
                if abs(dx) + abs(dy) > .05:
                    self.facing[i] = ("R" if dx > 0 else "L") if abs(dx) > abs(dy) else ("D" if dy > 0 else "U")
                self.approach(p, 0, kx(k), ky(k), sp)
        self.approach(self.bd, 0, kx(self.S.r), ky(self.S.r), sp)
        if self.S.r2 >= 0:
            self.approach(self.bd2, 0, kx(self.S.r2), ky(self.S.r2), sp)
        self.parts = [p for p in self.parts if p[4] - dt > 0]
        for p in self.parts:
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            p[3] += (p[6] if len(p) > 6 else 120) * dt
            if len(p) > 6:
                p[2] += math.sin(self.time * 5 + p[1] * .1) * 20 * dt
            p[4] -= dt
        for c in self.crates:
            c[3] = max(0, c[3] - dt * 6)
        for f in self.flashes:
            f[1] -= dt
        self.flashes = [f for f in self.flashes if f[1] > 0]
        if self.cc_text:
            self.cc_shown = min(len(self.cc_text), int((self.time - self.cc_start) * 60))
        self.shake_t = max(0, self.shake_t - dt)
        al = getattr(self, "agit_later", None)
        if al and self.time >= al[0]:
            self.agit_later = None
            self.agitate(al[1])
        if self.hold_start is not None and time.time() - self.hold_start >= .55:
            self.hold_start = None
            self.poke()
            self.restart()
        idle = time.time() - self.last_input
        if not self.over and not self.menu and not self.is_guest() and idle > self.next_nag and self.nags < 2:
            if self.say(self.pick("idle"), "lo"):
                self.nags += 1
            self.next_nag = idle + 60

    @staticmethod
    def approach(o, off, tx, ty, st, far=2.5):
        dx, dy = tx - o[off], ty - o[off + 1]
        dist = math.hypot(dx, dy)
        if dist > far or dist < .001:
            o[off], o[off + 1] = tx, ty
            return
        s = min(dist, st)
        o[off] += dx / dist * s
        o[off + 1] += dy / dist * s

    # ------------------------------------------------------------ drawing: board
    def draw_board(self):
        s, G, S, t = self.full, self.G, self.S, self.time
        s.fill((0, 0, 0, 0))
        s.blit(self.bg, (0, 0))
        pulse = .55 + .45 * math.sin(t * 4)
        CC = pygame.Color

        def px(x, y, w, h, c, a=255):
            c = CC(c) if isinstance(c, str) else c
            if w <= 0 or h <= 0:
                return
            if a >= 255:
                s.fill(c, (int(x), int(y), w, h))
            else:
                r = pygame.Surface((w, h), pygame.SRCALPHA)
                r.fill((c.r, c.g, c.b, max(0, int(a))))
                s.blit(r, (int(x), int(y)))

        gold, green, pale = COL["gold"], CC("#5dff8a"), CC("#c8ffd6")
        if self.theme == 2:
            for lx, ly, lc, lp in self.leds:
                if (int(t * 2) + lp) % 7 < 5:
                    px(lx, ly, 1, 1, lc)
        for tg in G.targets:
            X, Y = kx(tg) * T, ky(tg) * T
            bl = tg in G.blue_pads
            c1, c2, c3 = ("#5aa8ff", "#2d5f9f", "#dceeff") if bl else (green, "#2f8a58", pale)
            px(X + 2, Y + 2, 12, 12, "#0c1626" if bl else "#0c1f18")
            px(X + 3, Y + 3, 10, 10, "#102038" if bl else "#10291f")
            a = 255 * (.55 + .45 * pulse)
            for r in ((2, 2, 12, 1), (2, 13, 12, 1), (2, 2, 1, 12), (13, 2, 1, 12)):
                px(X + r[0], Y + r[1], r[2], r[3], c1, a)
            if bl:
                px(X + 5, Y + 5, 6, 6, c2); px(X + 6, Y + 6, 4, 4, c3)
            else:
                px(X + 7, Y + 5, 2, 6, c2); px(X + 5, Y + 7, 6, 2, c2); px(X + 7, Y + 7, 2, 2, c3)
        if G.plates and plate_on(G, S):
            for k in G.plates:
                px(kx(k) * T + 1, ky(k) * T + 1, 14, 14, gold, 255 * (.35 + .35 * pulse))
        for k, life in self.flashes:
            X, Y = kx(k) * T, ky(k) * T
            pr = 1 - life / .45
            g = round(pr * 6)
            a = 255 * life / .45
            for r in ((-g, -g, 16 + g * 2, 1), (-g, 15 + g, 16 + g * 2, 1), (-g, -g, 1, 16 + g * 2), (15 + g, -g, 1, 16 + g * 2)):
                px(X + r[0], Y + r[1], r[2], r[3], pale, a)
            px(X, Y, 16, 16, green, 255 * max(0, .5 - pr) * .8)
        bot = self.cur_mode != "classic"
        red = COL["red"]
        def preview(p, ri, pat, col):
            if p < 0 or not pat:
                return
            ri %= len(pat)
            for n in range(7):
                d = pat[ri]
                ri = (ri + 1) % len(pat)
                if d == "W":
                    continue
                p = mv(p, d)
                if p in G.walls:
                    break
                X, Y = kx(p) * T, ky(p) * T
                if n == 0:
                    a = 255 * (.65 + .35 * pulse)
                    for r in ((0, 0, 4, 1), (0, 0, 1, 4), (12, 0, 4, 1), (15, 0, 1, 4), (0, 15, 4, 1), (0, 12, 1, 4), (12, 15, 4, 1), (15, 12, 1, 4)):
                        px(X + r[0], Y + r[1], r[2], r[3], col, a)
                else:
                    a = 255 * (.2 + .6 * ((math.sin(t * 6 - n * .9) + 1) / 2) * max(.3, 1 - n * .1))
                    px(X + 7, Y + 7, 2, 2, col, a)
        hide = self.any_mod() and self.mods["memory"] and not self.special and self.moves >= max(len(route1(G, S)), len(G.patrol2))
        if bot and not hide:
            preview(S.r, S.ri, route1(G, S), red)
            preview(S.r2, S.ri2, G.patrol2, CC("#ffb02e"))
        shadow = pygame.Surface((12, 2), pygame.SRCALPHA)
        shadow.fill((0, 0, 0, 97))
        wt = t - self.win_t
        win = 0 <= wt < 1.8
        ents = []
        for ci, c in enumerate(self.crates):
            ents.append((c[2], "c", (ci, c)))
        if bot:
            ents.append((self.bd[1], "b", None))
            if S.r2 >= 0:
                ents.append((self.bd2[1], "b2", None))
        for i, d in enumerate(self.pd):
            ents.append((d[1], "p", i))
        for _, kind, obj in sorted(ents, key=lambda e: e[0]):
            if kind == "c":
                ci, c = obj
                X, Y = round(c[1] * T), round(c[2] * T)
                blue = c[0] in S.bc
                on = c[0] in G.targets and (c[0] not in G.blue_pads or blue) and abs(c[1] - kx(c[0])) < .05 and abs(c[2] - ky(c[0])) < .05
                s.blit(shadow, (X + 2, Y + 14))
                if win:
                    Y -= round(abs(math.sin(wt * 9 + ci * .8)) * 4 * (1 - wt / 1.8))
                if on:
                    px(X, Y, 16, 16, COL["teal"] if self.cur_mode == "easy" else CC("#5aa8ff") if blue else green, 255 * (.22 + .22 * pulse))
                img = (self.spr.blit if on else self.spr.bcrate) if blue else (self.spr.lit if on else self.spr.crate)
                if c[3] > 0:
                    k = c[3] * .18
                    w = 16 * (1 - (k if c[4] else -k * .5))
                    h = 16 * (1 - (k if c[5] else -k * .5))
                    sq = pygame.transform.scale(img, (max(1, round(w)), max(1, round(h))))
                    s.blit(sq, (round(X + (16 - w) / 2), round(Y + 16 - h)))
                else:
                    s.blit(img, (X, Y))
                if on and self.cur_mode == "easy":
                    px(X + 12, Y + 1, 3, 3, COL["teal"])
            elif kind == "b2":
                X, Y = round(self.bd2[0] * T), round(self.bd2[1] * T + math.sin(t * 5 + 1.7) * .6)
                s.blit(shadow, (X + 2, round(self.bd2[1] * T) + 14))
                self.draw_bot(px, X, Y, "", 1)
            elif kind == "b":
                X, Y = round(self.bd[0] * T), round(self.bd[1] * T + math.sin(t * 5) * .6)
                s.blit(shadow, (X + 2, round(self.bd[1] * T) + 14))
                m = self.mood_now()
                self.draw_bot(px, X, Y, m)
                if self.talking():
                    if not m:
                        px(X + 7, Y + 1, 2, 1, "#ffb3bd")
                    bx, by = X + 10, Y - 8
                    cr = COL["cream"]
                    for r in ((0, 0, 11, 7), (1, -1, 9, 1), (1, 7, 9, 1), (1, 8, 2, 1), (0, 9, 1, 1)):
                        px(bx + r[0], by + r[1], r[2], r[3], cr)
                    ph = int(t * 6) % 4
                    for i in range(3):
                        px(bx + 2 + i * 3, by + 3, 1 + (1 if i < ph else 0), 2, COL["dark"])
            else:
                i = obj
                d = self.pd[i]
                tx, ty = kx(S.ps[i]), ky(S.ps[i])
                moving = abs(tx - d[0]) + abs(ty - d[1]) > .05
                X, Y = round(d[0] * T), round(d[1] * T)
                s.blit(shadow, (X + 3, Y + 14))
                if win and i == 0:
                    Y -= round(abs(math.sin(wt * 7)) * 3 * (1 - wt / 1.8))
                pf = self.push_fx.get(i)
                pushing = pf and t - pf[0] < .3
                if pushing:
                    ddx, ddy = {"U": (0, -1), "D": (0, 1), "L": (-1, 0), "R": (1, 0)}[pf[1]]
                    X, Y = X + ddx, Y + ddy
                f = self.facing[i]
                spr = self.spr.p2 if i else self.spr.p1
                step = 1 + (int((d[0] + d[1]) * 2 + 40) & 1) if moving else 0
                s.blit(spr[(f, step)] if step else spr[f], (X, Y))
                if pushing:
                    sk, ok = "#f2c29a", "#120d0b"
                    if pf[1] in "RL":
                        ax = X + 12 if pf[1] == "R" else X + 1
                        px(ax, Y + 9, 3, 2, sk); px(ax + 3 if pf[1] == "R" else ax - 1, Y + 9, 1, 2, ok)
                    elif pf[1] == "U":
                        px(X + 3, Y + 1, 2, 2, sk); px(X + 11, Y + 1, 2, 2, sk)
                    else:
                        px(X + 2, Y + 12, 2, 2, sk); px(X + 12, Y + 12, 2, 2, sk)
                if self.two() and not self.over and S.turn == i:
                    b = round(math.sin(t * 6) * 1.5)
                    c = COL["teal"] if i else COL["orange"]
                    px(X + 5, Y - 5 + b, 6, 1, c); px(X + 6, Y - 4 + b, 4, 1, c); px(X + 7, Y - 3 + b, 2, 1, c)
        for b in self.dead_now:
            X, Y = kx(b) * T, ky(b) * T
            for i in range(2, 14):
                px(X + i, Y + i, 1, 1, red, 190)
                px(X + 15 - i, Y + i, 1, 1, red, 190)
        if self.hint_dir and not self.over:
            X, Y = kx(S.ps[0]) * T + 7, ky(S.ps[0]) * T + 7
            if self.hint_dir == "W":
                for i in range(8):
                    a = i / 8 * 6.283 + t * 3
                    px(round(X + math.cos(a) * 9), round(Y - 12 + math.sin(a) * 3), 2, 2, gold)
            else:
                dx, dy = {"U": (0, -1), "D": (0, 1), "L": (-1, 0), "R": (1, 0)}[self.hint_dir]
                ph = (t * 3) % 1
                for n in range(3):
                    dd = (n + ph) * 5 + 6
                    px(round(X + dx * dd), round(Y + dy * dd), 3, 3, gold, 255 * (1 - n * .25))
        for p in self.parts:
            conf = len(p) > 6
            px(round(p[0]), round(p[1]), p[7] if conf else 2, 1 if conf else 2, p[5], 255 * min(1, p[4] * 2))

    def draw_bot(self, px, X, Y, m, which=0):
        """SPITE with a face: angry, shock, smug, glitch, or the usual scanning eye."""
        t, s = self.time, self.full
        if m == "shock":
            Y -= 1
        if m == "angry" and int(t * 30) % 2:
            X += 1
        if m == "glitch":
            for sl in range(4):
                s.blit(self.spr.bot2 if which else self.spr.bot, (X + random.randint(-2, 2), Y + sl * 4), (0, sl * 4, 16, 4))
        else:
            s.blit(self.spr.bot2 if which else self.spr.bot, (X, Y))
        px(X + 4, Y + 5, 8, 3, "#2b2f34")

        def e(pts, c):
            for a, b in pts:
                px(X + a, Y + b, 1, 1, c)
        if m == "angry":
            e([(4, 5), (5, 5), (6, 6)], "#ff2340"); e([(11, 5), (10, 5), (9, 6)], "#ff2340"); e([(5, 6), (10, 6)], "#ff6b7f")
            px(X + 7, Y + 1, 2, 1, "#ff2340")
        elif m == "shock":
            px(X + 4, Y + 5, 3, 3, "#ffe0e4"); px(X + 9, Y + 5, 3, 3, "#ffe0e4")
            px(X + 5, Y + 6, 1, 1, "#2b2f34"); px(X + 10, Y + 6, 1, 1, "#2b2f34")
            px(X + 14, Y - 5, 1, 3, "#ffd23f"); px(X + 14, Y - 1, 1, 1, "#ffd23f")
            if int(t * 12) % 2:
                px(X + 7, Y + 1, 2, 1, "#ffd23f")
        elif m == "smug":
            e([(4, 6), (5, 5), (6, 6)], "#ff6b7f"); e([(9, 6), (10, 5), (11, 6)], "#ff6b7f")
            px(X + 7, Y + 1, 2, 1, "#ffb3bd")
        elif m == "glitch":
            cols = ["#ff2340", "#2ec4b6", "#fff4e6", "#5dff8a"]
            for i in range(6):
                px(X + 4 + random.randint(0, 7), Y + 5 + random.randint(0, 2), random.randint(1, 2), 1, cols[i % 4])
        else:
            pat = self.G.patrol2 if which else route1(self.G, self.S)
            d = pat[(self.S.ri2 if which else self.S.ri) % len(pat)]
            ex, ey = (4 if d == "L" else 10 if d == "R" else 7), (5 if d == "U" else 7 if d == "D" else 6)
            px(X + ex - 1, Y + ey - 1, 4, 4, COL["red"], 115)
            px(X + ex, Y + ey, 2, 2, "#ff6b7f")
        if int(t * 8) % 2:
            px(X + 4 + (int(t * 10) % 2) * 2, Y + 14, 2, 1, "#5a5f66")
        return m

    # ------------------------------------------------------------ drawing: desktop UI
    def text(self, surf, txt, font, col, pos, anchor="topleft"):
        img = font.render(txt, False, col)
        r = img.get_rect(**{anchor: pos})
        surf.blit(img, r)
        return r

    def wrap(self, txt, font, width):
        words, lines, cur = txt.split(), [], ""
        for w in words:
            test = (cur + " " + w).strip()
            if font.size(test)[0] <= width or not cur:
                cur = test
            else:
                lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
        return lines

    TOOLS = [t for t in [("undo", "Undo", "Z"), ("restart", "Restart", "R"), ("levels", "Levels", "L"), ("coop", "Co-op", "C"), ("settings", "Settings", "Esc"), ("hint", "Hint", "H"), ("help", "Help", "?")] if COOP or t[0] != "coop"]

    def draw(self):
        win = self.win
        W, H = win.get_size()
        mouse = pygame.mouse.get_pos()
        bar_h, foot_h = 56, 30
        win.fill(COL["screen"])
        self.hit, self.menu_hits = {}, []
        # top bar
        pygame.draw.rect(win, pygame.Color("#0d0a08"), (0, 0, W, bar_h))
        pygame.draw.rect(win, pygame.Color("#45322a"), (0, bar_h - 3, W, 3))
        fpx, fsm, fvt = self.font("px", 15), self.font("px", 10), self.font("vt", 24)
        x = 16
        if W >= 1400:
            x = self.text(win, "Push Notification", fpx, COL["orange"], (16, bar_h // 2 - 1), "midleft").right + 22
        # toolbar buttons from the right
        bx = W - 12
        show_keys = W >= 1600
        for key, label, kb in reversed(self.TOOLS):
            lw = fsm.size(label)[0] + 22 + (self.font("vt", 19).size(kb)[0] + 16 if show_keys else 0)
            r = pygame.Rect(bx - lw, 10, lw, bar_h - 22)
            bx -= lw + 6
            active = (self.menu and self.menu["page"] == {"levels": "levels", "coop": "online", "settings": "settings", "help": "help"}.get(key)) or (key == "coop" and self.net)
            disabled = key in ("undo", "restart") and self.is_guest()
            pygame.draw.rect(win, COL["gold"] if active else pygame.Color("#251c17"), r)
            pygame.draw.rect(win, COL["gold"] if r.collidepoint(mouse) and not disabled else pygame.Color("#45322a"), r, 2)
            tc = COL["dark"] if active else (pygame.Color("#7a6a5a") if disabled else COL["ink"])
            self.text(win, label, fsm, tc, (r.x + 11, r.centery), "midleft")
            if show_keys:
                kr = self.text(win, kb, self.font("vt", 19), COL["dark"] if active else pygame.Color("#d4bfae"), (r.right - 10, r.centery), "midright")
                pygame.draw.rect(win, COL["dark"] if active else pygame.Color("#45322a"), kr.inflate(8, 2), 1, border_radius=3)
            if not disabled:
                self.hit[key] = r
        # level / moves / mode
        stat_r = bx - 10
        lvn = self.label()
        mv_txt = f"Moves {self.moves} / Par {self.par()}"
        mode_txt = MODES[self.cur_mode] + (" (Mixed)" if self.mode == "mixed" else "") + (" +Challenge" if self.any_mod() and not self.special else "")
        turn_txt, turn_col = "", COL["ink"]
        if self.two() and not self.over:
            if self.net:
                mine = self.S.turn == (1 if self.is_guest() else 0)
                turn_txt = "Your turn" if mine else "Partner's turn"
            else:
                turn_txt = f"Player {self.S.turn + 1}'s turn"
            turn_col = COL["teal"] if self.S.turn else COL["orange"]
        avail = stat_r - x
        rest = [(mv_txt, pygame.Color("#d4bfae")), (turn_txt, turn_col)]
        rest_w = sum(fvt.size(t)[0] + 22 for t, _ in rest if t)
        room = max(80, avail - rest_w)
        # shrink the level name to fit; past 8px, wrap it onto two lines instead of cutting it off
        lines, fl = [lvn], self.font("px", 8)
        for size in (11, 10, 9, 8):
            f = self.font("px", size)
            if f.size(lvn)[0] <= room:
                lines, fl = [lvn], f
                break
        else:
            lines = self.wrap(lvn, fl, room)[:2]
        lh = fl.get_linesize()
        top = bar_h // 2 - 1 - (len(lines) - 1) * lh // 2
        right = x
        for i, ln in enumerate(lines):
            right = max(right, self.text(win, ln, fl, COL["gold"], (x, top + i * lh), "midleft").right)
        x = right + 22
        for t, c in rest:
            if t and x + fvt.size(t)[0] < stat_r:
                x = self.text(win, t, fvt, c, (x, bar_h // 2 - 2), "midleft").right + 22
        # footer
        pygame.draw.rect(win, pygame.Color("#0d0a08"), (0, H - foot_h, W, foot_h))
        pygame.draw.rect(win, pygame.Color("#45322a"), (0, H - foot_h, W, 3))
        ff = self.font("vt", 20)
        hint = "Arrows/WASD move  .  Space wait  .  Z undo  .  R restart  .  H hint  .  M music  .  V voice  .  F11 fullscreen" if W >= 1300 else "Arrows move  .  Space wait  .  Z undo  .  R restart"
        self.text(win, hint, ff, pygame.Color("#d4bfae"), (16, H - foot_h // 2 + 1), "midleft")
        vs = (f"SPITE: {self.voice.p['name']} voice" + (" + captions" if self.cc_on else "")) if self.voice_on else "SPITE: captions only"
        vs = "Mode: " + mode_txt + "   .   " + vs
        self.text(win, vs, ff, pygame.Color("#d4bfae"), (W - 16, H - foot_h // 2 + 1), "midright")
        # board
        stage = pygame.Rect(0, bar_h, W, H - bar_h - foot_h)
        area = stage.inflate(-16, -16)
        self.draw_board()
        nw, nh = self.nat.get_size()
        scale = min(area.w / nw, area.h / nh)
        img = pygame.transform.scale(self.nat, (int(nw * scale), int(nh * scale)))
        br = img.get_rect(center=area.center)
        if self.shake_t > 0:
            br.x += int(4 * math.sin(self.shake_t * 70))
        win.blit(img, br)
        self.board_rect = br
        # captions over the bottom wall
        if (self.cc_on or not self.voice_on) and self.cc_text and (self.time < self.cc_until or self.cc_shown < len(self.cc_text)):
            cf = self.font("vt", 26)
            bw = min(900, stage.w - 40)
            lines = self.wrap(self.cc_text, cf, bw - 90)[:3]
            out, n = [], self.cc_shown
            for ln in lines:
                out.append(ln[:max(0, n)])
                n -= len(ln) + 1
            bh = max(60, cf.get_linesize() * len(lines) + 18)
            box = pygame.Rect(0, 0, bw, bh)
            box.midbottom = (stage.centerx, stage.bottom - 14)
            pygame.draw.rect(win, pygame.Color("#0d0a08"), box.inflate(6, 6))
            pygame.draw.rect(win, COL["cream"], box, 2)
            win.blit(pygame.transform.scale(self.spr.bot, (44, 44)), (box.x + 10, box.centery - 22))
            for i, ln in enumerate(out):
                self.text(win, ln, cf, COL["cream"], (box.x + 70, box.y + 9 + i * cf.get_linesize()))
        if getattr(self, "tap_note", 0) > time.time() or self.hold_start is not None:
            hf = self.font("px", 9)
            if self.hold_start is not None:
                pygame.draw.rect(win, COL["gold"], (stage.x, stage.y, int(stage.w * min(1, (time.time() - self.hold_start) / .55)), 4))
            else:
                self.text(win, "HOLD R TO RESTART", hf, COL["gold"], (stage.centerx, stage.y + 14), "midtop")
        if time.time() < self.tip_until:
            tip = self.font("px", 10).render("ARROWS OR WASD TO MOVE  .  SPACE WAITS  .  Z UNDOES", False, COL["dark"])
            tr = tip.get_rect(midtop=(stage.centerx, stage.y + 16))
            pygame.draw.rect(win, COL["gold"], tr.inflate(20, 12))
            pygame.draw.rect(win, COL["dark"], tr.inflate(20, 12), 2)
            win.blit(tip, tr)
        if self.over and not self.menu and self.time - self.win_t > .75:
            sp = self.special
            last = not sp and self.lvl == len(LEVELS) - 1
            title = "OVER PAR" if self.last_stars == 0 else "PERFECT" if self.last_perfect else "YOU BEAT SPITE" if last else ("DAILY COMPLETE" if sp["kind"] == "daily" else "PUZZLE COMPLETE") if sp else "LEVEL COMPLETE"
            nxt = ("Enter: next puzzle" if sp["kind"] == "endless" else "Enter: back to campaign") if sp else "Enter: next level"
            self.overlay(stage, title,
                         [f"{self.moves} moves. Par {self.par()}." + (" Fewest possible." if self.last_perfect else f" Perfect is {self.opt()}.") + ("  (Hint used: 2 stars max.)" if self.hint_used and not sp else ""),
                          "Waiting for the host." if self.is_guest() else nxt + "    R: replay"])
            if self.last_stars:
                self.draw_stars(self.last_stars, stage.centerx - 45, stage.centery - 100, 13)
        if self.menu:
            self.draw_dialog(W, H)
        pygame.display.flip()

    def draw_stars(self, n, x, y, r, total=3):
        for i in range(total):
            cx, cy = x + i * (r * 2 + 4) + r, y + r
            pts = [(cx + math.sin(k * math.pi / 5) * (r if k % 2 == 0 else r * .45), cy - math.cos(k * math.pi / 5) * (r if k % 2 == 0 else r * .45)) for k in range(10)]
            pygame.draw.polygon(self.win, COL["gold"] if i < n else pygame.Color("#5a4f44"), pts)

    def overlay(self, sc, title, lines):
        dim = pygame.Surface(sc.size, pygame.SRCALPHA)
        dim.fill((7, 16, 18, 190))
        self.win.blit(dim, sc.topleft)
        f = self.font("vt", 30)
        self.text(self.win, title, self.font("px", 22), COL["gold"], (sc.centerx, sc.centery - 50), "center")
        for i, ln in enumerate(lines):
            self.text(self.win, ln, f, COL["cream"], (sc.centerx, sc.centery + 4 + i * 34), "center")

    def draw_dialog(self, W, H):
        win, mouse = self.win, pygame.mouse.get_pos()
        dim = pygame.Surface((W, H), pygame.SRCALPHA)
        dim.fill((10, 8, 6, 185))
        win.blit(dim, (0, 0))
        page = self.menu["page"]
        items = self.menu_items()
        title = {"settings": "Settings", "levels": f"Levels   {sum(self.stars.values())} / {len(LEVELS) * 3} stars", "online": "Online co-op", "help": "How to play"}[page]
        fpx, fvt = self.font("px", 11), self.font("vt", 24)
        bw = min(W - 40, 900 if page == "levels" else 640)
        inner = bw - 48
        # measure
        rows = []
        if page == "levels":
            body_h = math.ceil(len(items) / 5) * 86
        else:
            for it in items:
                if it[0].startswith("~"):
                    for ln in self.wrap(it[0][1:], fvt, inner):
                        rows.append(("txt", ln, None, None))
                else:
                    rows.append(("item", it[0], it[1], it))
            body_h = sum(26 if r[0] == "txt" else 38 for r in rows)
        bh = min(H - 40, 80 + body_h + 24)
        box = pygame.Rect(0, 0, bw, bh)
        box.center = (W // 2, H // 2)
        pygame.draw.rect(win, pygame.Color("#0d0a08"), box.inflate(6, 6))
        pygame.draw.rect(win, pygame.Color("#251c17"), box)
        pygame.draw.rect(win, pygame.Color("#45322a"), box, 3)
        self.text(win, title, self.font("px", 14), COL["gold"], (box.x + 24, box.y + 26))
        cr = pygame.Rect(box.right - 96, box.y + 16, 76, 34)
        pygame.draw.rect(win, COL["gold"] if cr.collidepoint(mouse) else pygame.Color("#45322a"), cr, 2)
        self.text(win, "Close", self.font("px", 10), COL["ink"], cr.center, "center")
        self.hit["close"] = cr
        y = box.y + 72
        if page == "levels":
            # the first two cards are the daily puzzle and endless; campaign levels follow, so level n is card n + 1
            cw = (inner - 40) // 5
            vis = max(1, (box.bottom - 12 - y) // 86)
            srow, top = self.menu["sel"] // 5, getattr(self, "lv_top", 0)
            top = min(max(top, srow - vis + 1), srow)
            top = max(0, min(top, math.ceil(len(items) / 5) - vis))
            self.lv_top = top
            if top > 0:
                self.text(win, "more above", self.font("vt", 18), pygame.Color("#d4bfae"), (box.right - 24, box.y + 58), "topright")
            if top + vis < math.ceil(len(items) / 5):
                self.text(win, "more below  (scroll or arrows)", self.font("vt", 18), pygame.Color("#d4bfae"), (box.right - 24, box.bottom - 4), "bottomright")
            for i, it in enumerate(items):
                row = i // 5
                if row < top or row >= top + vis:
                    continue
                li = i - 2
                r = pygame.Rect(box.x + 24 + (i % 5) * (cw + 10), y + (row - top) * 86, cw, 78)
                cur, sel, locked = li >= 0 and li == self.lvl and not self.special, i == self.menu["sel"], it[4]
                pygame.draw.rect(win, COL["orange"] if cur else pygame.Color("#251c17"), r)
                pygame.draw.rect(win, COL["gold"] if (sel or r.collidepoint(mouse)) else pygame.Color("#45322a"), r, 3 if sel else 2)
                tc = COL["dark"] if cur else (pygame.Color("#7a6a5a") if locked else COL["ink"])
                if li >= 0:
                    self.text(win, str(li + 1), self.font("px", 12), tc, (r.centerx, r.y + 16), "center")
                else:
                    pygame.draw.rect(win, COL["gold"], (r.x + 6, r.y + 6, 6, 6))
                nm = it[0] if self.font("vt", 21).size(it[0])[0] < cw - 8 else it[0][:14] + "."
                self.text(win, nm, self.font("vt", 21), tc, (r.centerx, r.y + 40), "center")
                ns = self.stars.get(self.eff(li) + str(li), 0) if li >= 0 else 0
                self.text(win, it[1], self.font("vt", 18), COL["dark"] if cur else pygame.Color("#d4bfae"), (r.centerx + (16 if ns else 0), r.y + 62), "center")
                if ns and not locked:
                    self.draw_stars(ns, r.x + 10, r.y + 55, 6)
                self.menu_hits.append((r, i))
            return
        for kind, a, b, it in rows:
            if y > box.bottom - 30:
                break
            if kind == "txt":
                self.text(win, a, fvt, pygame.Color("#d4bfae"), (box.x + 24, y))
                y += 26
                continue
            real = items.index(it)
            r = pygame.Rect(box.x + 16, y, bw - 32, 34)
            sel = real == self.menu["sel"]
            if sel or r.collidepoint(mouse):
                pygame.draw.rect(win, pygame.Color("#33261f"), r)
            if sel:
                self.text(win, ">", fpx, COL["ab"], (r.x + 6, r.centery), "midleft")
            self.text(win, a, fpx, COL["ink"], (r.x + 26, r.centery), "midleft")
            if b:
                self.text(win, b, self.font("px", 10), COL["gold"], (r.right - 10, r.centery), "midright")
            self.menu_hits.append((r, real))
            y += 38

    # ------------------------------------------------------------ main loop
    def run(self):
        clock = pygame.time.Clock()
        drag = None
        self.hit, self.menu_hits = {}, []
        while True:
            busy = self.parts or self.shake_t > 0 or self.talking() or self.menu or any(abs(c[1] - kx(c[0])) + abs(c[2] - ky(c[0])) > .001 for c in self.crates) \
                or any(abs(d[0] - kx(k)) + abs(d[1] - ky(k)) > .001 for d, k in zip(self.pd, self.S.ps)) or abs(self.bd[0] - kx(self.S.r)) + abs(self.bd[1] - ky(self.S.r)) > .001
            dt = min(.1, clock.tick(60 if busy else 12) / 1000)
            for e in pygame.event.get():
                if e.type == pygame.QUIT:
                    self.quit()
                elif e.type == pygame.KEYDOWN:
                    self.on_key(e)
                elif e.type == pygame.MOUSEWHEEL and self.menu and self.menu["page"] == "levels":
                    n = len(self.menu_items())
                    self.menu["sel"] = max(0, min(n - 1, self.menu["sel"] - 5 * e.y))
                elif e.type == pygame.KEYUP and e.key == pygame.K_r and self.hold_start is not None:
                    if time.time() - self.hold_start < .55:
                        self.tap_note = time.time() + .9
                    self.hold_start = None
                elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                    drag = e.pos
                    if "close" in self.hit and self.hit["close"].collidepoint(e.pos) and self.menu:
                        self.close_menu()
                        drag = None
                        continue
                    hit_tool = next((k for k, r in self.hit.items() if k != "close" and r.collidepoint(e.pos)), None)
                    if hit_tool:
                        drag = None
                        self.toolbar(hit_tool)
                        continue
                    if self.menu:
                        drag = None
                        for r, i in self.menu_hits:
                            if r.collidepoint(e.pos):
                                self.menu["sel"] = i
                                self.menu_key("A")
                                break
                elif e.type == pygame.MOUSEBUTTONUP and e.button == 1 and drag:
                    dx, dy = e.pos[0] - drag[0], e.pos[1] - drag[1]
                    drag = None
                    if max(abs(dx), abs(dy)) > 24 and not self.menu:
                        self.press(("R" if dx > 0 else "L") if abs(dx) > abs(dy) else ("D" if dy > 0 else "U"))
            self.update(dt)
            self.draw()


def main():
    ap = argparse.ArgumentParser(description="Push Notification: Sokoban, except the AI pushes back.")
    ap.add_argument("--server", help="co-op relay, e.g. ws://192.168.1.20:8765 or the AWS wss:// address")
    args = ap.parse_args()
    server = args.server
    if not server:
        try:
            with open(os.path.join(HERE, "config.json"), encoding="utf-8") as f:
                server = json.load(f).get("ws_url", "")
        except Exception:  # noqa: BLE001
            server = ""
    Game(server or "").run()


if __name__ == "__main__":
    main()
