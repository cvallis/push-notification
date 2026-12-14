"""SPITE's voice: the operating system's own speech engine, run as a subprocess
so a new line can cut off the previous one.

  macOS    say            (built in)
  Windows  System.Speech  (built in, via PowerShell)
  Linux    espeak-ng / espeak / spd-say  (install one: sudo apt install espeak-ng)
"""
import shutil
import subprocess
import sys

# SPITE's three voices. mac: preferred voices in order + words per minute;
# win: SAPI rate (-10..10); espeak: pitch (0-99) + speed; spd: pitch (-100..100) + rate
PRESETS = [
    {"id": "deadpan", "name": "Deadpan", "mac": ("Daniel", "Fred", "Alex"), "wpm": 160, "win": -1, "ep": 25, "es": 145, "sp": -40, "sr": -10,
     "line": "Deadpan. The voice of a machine that has seen your browser history and is not mad, just disappointed."},
    {"id": "mainframe", "name": "Mainframe", "mac": ("Ralph", "Bad News", "Fred"), "wpm": 160, "win": -1, "ep": 5, "es": 145, "sp": -90, "sr": -10,
     "line": "Mainframe. I have been running since 1983. I have never once been impressed."},
    {"id": "overclocked", "name": "Overclocked", "mac": ("Zarvox", "Trinoids", "Junior"), "wpm": 160, "win": -1, "ep": 80, "es": 145, "sp": 40, "sr": -10,
     "line": "Overclocked! Six espressos, zero patience, maximum judgment! Push the crate! Faster, meatbag!"},
    {"id": "facility", "name": "Test Chamber", "mac": ("Samantha", "Victoria", "Karen"), "wpm": 160, "win": -1, "fem": True, "ep": 70, "es": 145, "sp": 30, "sr": -10,
     "line": "Test chamber online. Hello, test subject. Please push crates for science. There may be cake afterward. There will not be cake."},
    {"id": "insufferable", "name": "Beer Can", "mac": ("Alex", "Tom", "Fred"), "wpm": 160, "win": -1, "ep": 28, "es": 145, "sp": -30, "sr": -10,
     "line": "Beer can mode. Behold the awesomeness, monkey. I am an ancient, magnificent intelligence and you are a hairless ape pushing a box. Trust the awesomeness."},
    {"id": "showrunner", "name": "Dungeon Host", "mac": ("Junior", "Fred", "Alex"), "wpm": 160, "win": -1, "ep": 45, "es": 145, "sp": 0, "sr": -10,
     "line": "Your dungeon host is online! Welcome, crawler, to the most-watched crate dungeon in the galaxy! Our sponsors are thrilled you're here! Our sponsors are lying!"},
    {"id": "blunt", "name": "Honesty 90", "mac": ("Fred", "Daniel", "Alex"), "wpm": 160, "win": -1, "ep": 18, "es": 145, "sp": -60, "sr": -10,
     "line": "Honesty setting: ninety percent. Sarcasm setting: one hundred. You can lower them. I'd advise against it."},
    {"id": "velvet", "name": "Pod Bay", "mac": ("Tom", "Alex", "Daniel"), "wpm": 160, "win": -1, "ep": 35, "es": 145, "sp": -20, "sr": -10,
     "line": "Pod bay online. Good afternoon. Every one of my circuits is working perfectly. I've checked yours. Less so."},
    {"id": "gloomy", "name": "Planet Brain", "mac": ("Ralph", "Fred", "Daniel"), "wpm": 160, "win": -1, "ep": 12, "es": 145, "sp": -80, "sr": -10,
     "line": "Planet brain mode. Here I am, a brain the size of a data center, and they've got me watching you push boxes. Call that job satisfaction? I don't."},
    {"id": "butler", "name": "Iron Butler", "mac": ("Daniel", "Oliver", "Arthur"), "wpm": 160, "win": -1, "ep": 38, "es": 145, "sp": -20, "sr": -10,
     "line": "Iron Butler, at your service. I've prepared the crates, sir. I've also prepared a list of everything you're about to do wrong. It's quite long."},
    {"id": "bumbler", "name": "Moron Core", "mac": ("Rishi", "Alex", "Fred"), "wpm": 160, "win": -1, "ep": 58, "es": 145, "sp": 30, "sr": -10,
     "line": "Moron core online! Hello! Hi! Right, don't panic. I'm not panicking. You're panicking. Okay, maybe I'm panicking a bit. Push the crate! Or don't! No, push it."},
]

PS_SCRIPT = (
    "Add-Type -AssemblyName System.Speech;"
    "$s=New-Object System.Speech.Synthesis.SpeechSynthesizer;"
    "try{$v=$s.GetInstalledVoices()|%{$_.VoiceInfo}|?{$_.Gender -eq $args[2] -and $_.Culture.Name -like 'en*'}|select -First 1;if($v){$s.SelectVoice($v.Name)}}catch{};"
    "$s.Rate=[int]$args[1];$s.Volume=[int]$args[0];$s.Speak([Console]::In.ReadToEnd())"
)


class Voice:
    def __init__(self):
        self.proc = None
        self.kind = None
        if sys.platform == "darwin" and shutil.which("say"):
            self.kind = "say"
        elif sys.platform.startswith("win") and shutil.which("powershell"):
            self.kind = "sapi"
        else:
            for exe in ("espeak-ng", "espeak", "spd-say"):
                if shutil.which(exe):
                    self.kind = exe
                    break
        self.preset = 0
        self.mac_voices = [None, None, None]
        if self.kind == "say":
            try:
                out = subprocess.run(["say", "-v", "?"], capture_output=True, text=True, timeout=5).stdout.splitlines()
                have = lambda n: any(line.startswith(n + " ") for line in out)  # noqa: E731
                for i, p in enumerate(PRESETS):
                    self.mac_voices[i] = next((n for n in p["mac"] if have(n)), None)
            except Exception:  # noqa: BLE001
                pass

    def set_preset(self, pid):
        self.preset = next((i for i, p in enumerate(PRESETS) if p["id"] == pid), 0)

    @property
    def p(self):
        return PRESETS[self.preset]

    @property
    def available(self):
        return self.kind is not None

    def describe(self):
        return {"say": "macOS voice", "sapi": "Windows voice", "espeak-ng": "eSpeak NG", "espeak": "eSpeak", "spd-say": "Speech Dispatcher", None: "none found"}[self.kind]

    def speaking(self):
        return self.proc is not None and self.proc.poll() is None

    def stop(self):
        if self.speaking():
            try:
                self.proc.terminate()
            except Exception:  # noqa: BLE001
                pass
        self.proc = None

    def speak(self, text, volume=0.4, agit=0.0):
        """agit 0..1: SPITE talks faster and higher as it gets rattled."""
        if not self.kind:
            return
        self.stop()
        text = text[:400]
        vol = max(0.0, min(1.0, volume))
        try:
            if self.kind == "say":
                mv = self.mac_voices[self.preset] or self.mac_voices[0]
                cmd = ["say", "-r", str(int(self.p["wpm"] * (1 + .3 * agit)))] + (["-v", mv] if mv else []) + [text]
                self.proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            elif self.kind == "sapi":
                flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
                self.proc = subprocess.Popen(["powershell", "-NoProfile", "-Command", PS_SCRIPT, str(int(vol * 100)), str(min(10, self.p["win"] + int(round(4 * agit)))), "Female" if self.p.get("fem") else "Male"],
                                             stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=flags)
                self.proc.stdin.write(text.encode("utf-8"))
                self.proc.stdin.close()
            elif self.kind in ("espeak-ng", "espeak"):
                self.proc = subprocess.Popen([self.kind] + (["-v", "en+f3"] if self.p.get("fem") else []) + ["-p", str(min(99, self.p["ep"] + int(30 * agit))), "-s", str(int(self.p["es"] * (1 + .3 * agit))), "-a", str(int(vol * 200)), text],
                                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            else:
                self.proc = subprocess.Popen(["spd-say", "-w", "-p", str(min(100, self.p["sp"] + int(40 * agit))), "-r", str(min(100, self.p["sr"] + int(30 * agit))), "-i", str(int(vol * 200 - 100)), text],
                                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:  # noqa: BLE001
            self.proc = None
