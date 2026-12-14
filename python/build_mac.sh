#!/bin/bash
# Builds "Push Notification.app" from this folder.
# Usage:  ./build_mac.sh            (build only, result in dist/)
#         ./build_mac.sh --install  (build, then copy to /Applications)
set -euo pipefail
cd "$(dirname "$0")"

PY=${PYTHON:-python3}
command -v "$PY" >/dev/null || { echo "python3 not found. Install it with: brew install python  (or xcode-select --install)"; exit 1; }
echo "Using $($PY --version) at $(command -v $PY)"

# 1. Isolated environment so nothing touches your system Python
[ -d .venv ] || "$PY" -m venv .venv
source .venv/bin/activate
pip install -q --upgrade pip
pip install -q -r requirements.txt pyinstaller

# 2. App icon from the web build's 512px icon
ICON_SRC=../web/icons/icon-512.png
rm -rf build/icon.iconset && mkdir -p build/icon.iconset
for s in 16 32 128 256 512; do
  sips -z $s $s "$ICON_SRC" --out build/icon.iconset/icon_${s}x${s}.png >/dev/null
  d=$((s*2)); [ $d -le 1024 ] && sips -z $d $d "$ICON_SRC" --out build/icon.iconset/icon_${s}x${s}@2x.png >/dev/null
done
iconutil -c icns build/icon.iconset -o build/PushNotification.icns

# 3. Bundle
rm -rf "dist/Push Notification.app"
pyinstaller --noconfirm --clean --windowed \
  --name "Push Notification" \
  --icon build/PushNotification.icns \
  --osx-bundle-identifier com.pushnotification.game \
  --add-data "game_data.json:." \
  --add-data "assets:assets" \
  --add-data "config.json:." \
  push_notification.py

echo
echo "Built: $(pwd)/dist/Push Notification.app"

# 4. Optional install
if [ "${1:-}" = "--install" ]; then
  rm -rf "/Applications/Push Notification.app"
  ditto "dist/Push Notification.app" "/Applications/Push Notification.app"
  echo "Installed to /Applications. Launch it from Launchpad or Spotlight."
fi
