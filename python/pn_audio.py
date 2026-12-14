"""Chiptune music and sound effects, synthesized at startup (no audio files)."""
import numpy as np
import pygame

RATE = 22050
TRACKS = [
    dict(bpm=124, ch=[[57, 60, 64], [53, 57, 60], [48, 52, 55], [55, 59, 62]], bass=[45, 41, 48, 43],
         lead=[0, -1, 2, 1, -1, 2, 0, -1, 1, -1, 2, -1, 0, 2, 1, -1], lead2=[2, -1, 1, -1, 0, -1, 1, 2, -1, 2, -1, 1, 0, -1, -1, -1], wave="square"),
    dict(bpm=138, ch=[[62, 65, 69], [58, 62, 65], [60, 64, 67], [57, 60, 64]], bass=[50, 46, 48, 45],
         lead=[0, 1, 2, 1, 0, 2, 1, -1, 2, 1, 0, -1, 1, 2, -1, 0], lead2=[2, -1, 2, 1, -1, 1, 0, -1, 0, -1, 1, 2, -1, 2, 1, -1], wave="square"),
    dict(bpm=108, ch=[[64, 67, 71], [60, 64, 67], [55, 59, 62], [62, 66, 69]], bass=[52, 48, 43, 50],
         lead=[2, -1, -1, 1, 0, -1, 2, -1, 1, -1, 0, -1, -1, 2, 1, -1], lead2=[0, -1, 1, -1, 2, -1, 1, -1, 0, -1, -1, -1, 1, -1, 2, -1], wave="triangle"),
]


def track_for(level):
    return (level // 7) % 3


def mf(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def tone(kind, m, dur, vol):
    n = int(RATE * dur)
    t = np.arange(n) / RATE
    f = mf(m)
    if kind == "square":
        w = np.sign(np.sin(2 * np.pi * f * t))
    elif kind == "triangle":
        w = 2 * np.abs(2 * ((t * f) % 1) - 1) - 1
    else:  # sawtooth
        w = 2 * ((t * f) % 1) - 1
    env = np.exp(-t / max(dur / 4.5, 1e-3))
    return w * env * vol


def noise(dur, vol):
    n = int(RATE * dur)
    w = np.random.uniform(-1, 1, n)
    w = np.diff(w, prepend=0)  # crude high-pass for a hat
    return w * np.exp(-np.arange(n) / (RATE * dur / 4)) * vol


def place(buf, start, sig):
    i = int(start * RATE)
    j = min(len(buf), i + len(sig))
    if i < len(buf):
        buf[i:j] += sig[: j - i]


def render_music(tr):
    spb = 60 / tr["bpm"] / 4
    steps = 256
    buf = np.zeros(int(RATE * spb * steps) + RATE)
    for step in range(steps):
        t = step * spb
        bar, s, ph = (step // 16) % 4, step % 16, (step // 64) % 4
        ch = tr["ch"][bar]
        if s % 2 == 0:
            place(buf, t, tone("triangle", tr["bass"][bar] + (12 if s % 4 == 2 else 0), spb * 1.7, 0.55))
        li = (tr["lead2"] if ph % 2 else tr["lead"])[s]
        if li >= 0 and ph != 3:
            place(buf, t, tone(tr["wave"], ch[li] + 12, spb * 0.9, 0.2 if tr["wave"] == "triangle" else 0.11))
        if ph == 3 and s % 4 == 0:
            place(buf, t, tone("square", ch[(s // 4) % 3] + 24, spb * 3.5, 0.05))
        if s % 4 == 2:
            place(buf, t, noise(0.05, 0.22))
        if s in (0, 8):
            place(buf, t, noise(0.05, 0.08))
    buf = buf[: int(RATE * spb * steps)]
    return buf


def to_sound(sig, gain=1.0):
    sig = np.clip(sig * gain, -1, 1)
    a = (sig * 32000).astype(np.int16)
    return pygame.sndarray.make_sound(np.column_stack([a, a]).copy())


SFX_DEF = {
    "move": [("square", 76, 0, .03, .12)],
    "push": [("square", 50, 0, .08, .3)],
    "target": [("square", m, i * .05, .09, .22) for i, m in enumerate([72, 76, 79, 84])],
    "knock": [("sawtooth", m, i * .06, .1, .18) for i, m in enumerate([67, 62, 58, 50])],
    "bump": [("triangle", 38, 0, .09, .5)],
    "jam": [("square", m, i * .1, .1, .2) for i, m in enumerate([46, 44])],
    "win": [("square", m, i * .09, .14, .22) for i, m in enumerate([60, 64, 67, 72, 67, 72, 76])],
    "menu": [("square", 84, 0, .03, .1)],
}


class Audio:
    def __init__(self):
        self.ok = False
        try:
            pygame.mixer.pre_init(RATE, -16, 2, 512)
            pygame.mixer.init()
            self.tracks = [to_sound(render_music(tr), 0.9) for tr in TRACKS]
            self.track = 0
            self.music = self.tracks[0]
            self.sfx = {}
            for k, notes in SFX_DEF.items():
                dur = max(st + d for _, _, st, d, _ in notes) + .05
                buf = np.zeros(int(RATE * dur))
                for kind, m, st, d, v in notes:
                    place(buf, st, tone(kind, m, d, v))
                self.sfx[k] = to_sound(buf, 1.0)
            self.music_ch = None
            self.ok = True
        except Exception as e:  # noqa: BLE001 - no audio device is fine
            print("Audio unavailable:", e)

    def set_music(self, on, vol):
        if not self.ok:
            return
        if on:
            self.music.set_volume(max(0.0, min(1.0, vol)) * 0.9)
            if not self.music_ch or not self.music_ch.get_busy():
                self.music_ch = self.music.play(loops=-1)
        elif self.music_ch:
            self.music_ch.stop()
            self.music_ch = None

    def set_track(self, level, on, vol):
        if not self.ok:
            return
        t = track_for(level)
        if t == self.track:
            return
        if self.music_ch:
            self.music_ch.stop()
            self.music_ch = None
        self.track = t
        self.music = self.tracks[t]
        self.set_music(on, vol)

    def music_volume(self, vol):
        if self.ok:
            self.music.set_volume(max(0.0, min(1.0, vol)) * 0.9)

    def play(self, k, on=True):
        if self.ok and on and k in self.sfx:
            self.sfx[k].set_volume(0.7)
            self.sfx[k].play()
