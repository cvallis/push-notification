# Push Notification

Sokoban, except the AI pushes back. A retro puzzle game with a snarky robot (SPITE), four difficulty modes and chiptune music. Co-op is parked behind `COOP=false` for now.

- 41 campaign levels. The last 20 add ice, one-way doors, blue crates, pressure plates that reroute SPITE, and a second robot.
- A daily puzzle and an adaptive endless mode, drawn from 526 solver-checked levels (each rotated and mirrored, so over 4,000 variants).
- Stars, plus a Perfect mark for matching the solver's minimum. Hints, dead-end warnings and resume.
- Unlockable challenges after level 21: undo limit, exact par, memory.
- Five SPITE voices (Deadpan, Test Chamber, Beer Can, Dungeon Host, Pod Bay) with their own lines. SPITE gets rattled, then unhinged, the better you play.

Level tools are in `tools/`: the generator (`gen2.js`), shared rules engine (`engine2.js`), pool builder and a solution finder. They produced `POOL` and levels 22 to 41. Run with Node.

```
web/       the game (static site, installable as a PWA, works offline)
python/    desktop edition in pygame (see python/README.md)
server/    online co-op relay: AWS API Gateway WebSocket + Lambda (Python) + DynamoDB
android/   Android app: a WebView shell that bundles web/ and uses native text-to-speech for SPITE
.github/   CI: builds the APK and publishes web/ to GitHub Pages
```

Everything except online co-op works with no server at all. Online co-op needs a relay: on the same Wi-Fi that's `server/dev_server.py` (or the local edition's `play_local.py`) on one computer; over the internet it's the AWS stack below. Web, Android and Python players can all share a room.

## Web

Play locally:

```
cd web && python3 -m http.server 8000
# open http://localhost:8000
```

Host it anywhere static files go. Two easy options:

- GitHub Pages: push this repo to GitHub, then in the repo go to Settings > Pages > Source: GitHub Actions. The `web.yml` workflow publishes `web/` on every push to `main`.
- S3 + CloudFront: `aws s3 sync web/ s3://<bucket>/ --delete`, then put CloudFront in front for HTTPS. The service worker and the "install app" prompt need HTTPS.

## Online co-op server (AWS)

Needs the AWS SAM CLI.

```
cd server
sam build
sam deploy --guided        # stack name e.g. push-notification, region e.g. ca-central-1
```

Copy the `WebSocketUrl` output into `web/config.js`:

```js
window.PN_CONFIG = { wsUrl: "wss://abc123.execute-api.ca-central-1.amazonaws.com/prod" };
```

Then redeploy the web build and rebuild the APK. With `wsUrl` empty, the Online button explains that online co-op isn't set up.

Cost at hobby scale is effectively zero: pay-per-request DynamoDB, Lambda, and API Gateway WebSocket messages. Room records expire after 6 hours.

Local testing without AWS:

```
pip install websockets
python3 server/dev_server.py            # ws://localhost:8765
```

Set `wsUrl: "ws://localhost:8765"` (or `ws://<your-lan-ip>:8765` to test from a phone on the same Wi-Fi).

How it works: the host's device runs the game and broadcasts the full state after every move. The guest sends move requests. The relay only forwards messages between the two players in a room and rejects a third player.

## Android

Option A, GitHub Actions (no local setup): push the repo to GitHub. The `android.yml` workflow builds a debug APK on every push to `main`. Download it from the run's Artifacts (`push-notification-apk`), copy it to the phone, and open it to install. You'll need to allow installs from that source.

Option B, Android Studio: open the `android/` folder and press Run. Or from a terminal with the Android SDK installed:

```
cd android && ./gradlew assembleDebug
# app/build/outputs/apk/debug/app-debug.apk
```

Each build copies `../web` into the APK automatically, so edit the game in `web/` only.

Notes:
- Package id `com.pushnotification.game`, minSdk 24 (Android 7), targetSdk 35. No third-party libraries.
- SPITE's voice uses the phone's built-in text-to-speech, pitched down.

Voice fallback (all builds): Claude voice where available, then the browser's own voices, then `web/mespeak.js`, a bundled robot voice that needs nothing installed. It loads only when needed. meSpeak/eSpeak is GPL v3; its source is at https://www.npmjs.com/package/mespeak.
- Music and voice pause when the app goes to the background.
- A debug APK is fine for personal sideloading. To publish on Google Play you'd add a release signing config and build an AAB with `./gradlew bundleRelease`.
