# Push Notification: desktop edition (Python)

The full game as a native desktop app in pygame: all 41 levels (ice, one-way doors, blue crates, pressure plates and a second robot), a new daily puzzle, an endless mode that adapts to how you play, stars and a Perfect mark for the fewest possible moves, hints, dead-end detection, resume, unlockable challenges, eleven SPITE voices, the same pixel art and chiptune music as the web and Android versions.

## Run it

Needs Python 3.9 or newer.

```
cd python
pip install -r requirements.txt
python push_notification.py
```

## Modes

- Campaign: 41 levels. Levels 22 to 41 add ice (crates slide), one-way doors, blue crates for blue pads, pressure plates that reroute SPITE, and a second robot.
- Daily puzzle: a new solver-checked puzzle every day, the same for everyone.
- Endless: puzzles picked to match your skill. Beat par and they get harder; struggle and they ease off.
- Challenges (unlock after level 21, in Settings): undo limit, exact par, and memory (SPITE's route hides after one loop).
- Perfect: match the fewest possible moves for a crown. The game tells you the number, never the solution.

## Controls

A desktop layout: a toolbar across the top (Undo, Restart, Levels, Settings, Hint, Help), the board filling the window, and SPITE's captions over the bottom wall. Everything is clickable, and everything has a key:

| Key | Does |
|---|---|
| Arrows / WASD | Move (or drag on the board with the mouse) |
| Space | Wait a turn |
| Z / U | Undo |
| R | Hold to restart (tap to replay after a win) |
| Enter | Next level after a win; select in dialogs |
| H | Hint (caps that level at 2 stars) |
| L | Levels, daily puzzle and endless mode |
| ? / F1 | Help |
| M / V | Music / voice on or off |
| Esc | Settings, or close a dialog |
| F11 | Fullscreen |

Progress and settings are saved in `~/.push_notification.json`.

## SPITE's voice

It uses the speech engine already on your computer:

- macOS: built in (`say`).
- Windows: built in (System.Speech).
- Linux: install one, e.g. `sudo apt install espeak-ng`.

With no engine, captions take over. Voice, captions and both volumes are in Settings.

## Online co-op

The game needs a relay server, the same one the web and phone versions use, so everyone can play together.

- Same Wi-Fi, no cloud: run `play_local.py` (from the local edition) or `server/dev_server.py` on one computer, then start the game with
  `python push_notification.py --server ws://<that-computer's-ip>:8765`
- Over the internet: deploy the AWS stack in `server/` and use its address:
  `python push_notification.py --server wss://abc123.execute-api.ca-central-1.amazonaws.com/prod`

You can also put the address in `config.json` (`"ws_url"`) instead of passing `--server`. Then click Co-op (or press C) to host a room or join one by code.

## Make a Mac app

```
cd python
./build_mac.sh --install
```

This makes a private Python environment in `python/.venv`, builds `dist/Push Notification.app` with PyInstaller (icon included), and copies it to `/Applications`. Leave off `--install` to only build. Progress stays in `~/.push_notification.json`, so rebuilding or replacing the app keeps your stars.

On Windows or Linux, the same PyInstaller command works (use `;` instead of `:` in `--add-data` on Windows):

```
pip install pyinstaller
pyinstaller --windowed --name "Push Notification" --add-data "game_data.json:." --add-data "assets:assets" --add-data "config.json:." push_notification.py
```

## Files

- `push_notification.py`: game, desktop layout and dialogs
- `pn_engine.py`: rules (identical to the web build)
- `pn_art.py`: pixel art, drawn in code
- `pn_audio.py`: music and sound effects, synthesized at startup
- `pn_voice.py`: SPITE's voice
- `pn_net.py`: online co-op client
- `build_mac.sh`: builds and installs the Mac app
- `game_data.json`: levels, the daily/endless puzzle pool and SPITE's lines, exported from the web build so all versions match
- `assets/`: Press Start 2P and VT323 fonts (SIL Open Font License)
