#!/usr/bin/env bash
# The Sounds mode tile and Track Edit icon in browser_images/, drawn by the SDK's tools/make_tile.py over the SOUND page
# (python3 tools/make_tui.py --preview first).
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
SDK="${MPC_SDK:-$HOME/mpc-plugin-builder-sdk-next}"
python3 "$SDK/tools/make_tile.py" "$here" --name "WEASEL-208" --font "$here/tools/fonts/LiberationSans-BoldItalic.ttf" \
  --background "$here/build/skin-preview/sound.png" --focus 0.45,0.28 --zoom 1.9 --dim 0.12 --blur 0.4 --out "$here/browser_images"
