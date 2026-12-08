#!/usr/bin/env bash
# The release zips, for 64-bit MPCs (the 32-bit build is made but not tried, so not offered yet). Builds the release identity
# ("Weasel-208", uid Wz28), runs the offline tests, then packs:
#   dist/Weasel-208-<ver>-mpc-aarch64.zip   the catalog / Plugin Manager zip, with install.sh
#   dist/Weasel-208-<ver>-mpc-sdk.zip       the plugin folder, to copy into "VST2 Plugins" by hand
#   dist/Weasel-208-<ver>-SHA256SUMS.txt
# User presets live in the drive's MPC Documents, outside the plugin folder, so an upgrade keeps them.
# MPC_VST: an mpc-vst-plugins checkout with tools/sdk_release.py, tools/sdk_zip.py and tools/catalog_check.py.
set -euo pipefail
cd "$(dirname "$0")/.."
MPC_VST="${MPC_VST:-$HOME/mpc-vst-plugins}"
for t in sdk_release.py sdk_zip.py catalog_check.py; do
  [ -f "$MPC_VST/tools/$t" ] || { echo "need mpc-vst-plugins with tools/$t (MPC_VST)" >&2; exit 1; }
done
[ -n "${SKIP_BUILD:-}" ] || ./build-sdk.sh test
DIR="sd88me - VST - Weasel-208"; SRC="build/$DIR"
python3 -c 'import json,sys; m=json.load(open(sys.argv[1])); sys.exit(0 if m["uid"]=="Wz28" and "Beta" not in m["name"] else "not the release identity")' "$SRC/plugin.json"
VER=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["version"])' "$SRC/plugin.json")
st="build/catalog"; rm -rf "$st"; mkdir -p "$st"
cp -r "$SRC" "$st/$DIR"
rm "$st/$DIR/VST/weasel208-arm32.so"
python3 - "$st/$DIR/plugin.json" <<'PY'
import json, sys
m = json.load(open(sys.argv[1]))
m.pop("file32", None)
json.dump(m, open(sys.argv[1], "w"), indent=2)
PY
# AGPL-3.0: the licence is in the folder; say where the source is
printf 'Weasel-208 %s is free software under the GNU AGPL 3.0 (LICENSE).\nSource: https://github.com/sd88me/mpc-vst-weasel208 (tag v%s)\n' "$VER" "$VER" > "$st/$DIR/SOURCE.txt"
python3 "$MPC_VST/tools/sdk_release.py" "$st/$DIR" --version "$VER" --id weasel-208 --repo sd88me/mpc-vst-weasel208 \
  --license AGPL-3.0-only -o "$st/dist"
rm -rf dist; mkdir -p dist
z=$(ls "$st/dist"/*aarch64*.zip); cp "$z" "dist/Weasel-208-$VER-mpc-aarch64.zip"
python3 "$MPC_VST/tools/catalog_check.py" "dist/Weasel-208-$VER-mpc-aarch64.zip" --catalog --expect-id weasel-208 --expect-repo sd88me/mpc-vst-weasel208
python3 "$MPC_VST/tools/sdk_zip.py" "dist/Weasel-208-$VER-mpc-sdk.zip" "dist/Weasel-208-$VER-mpc-aarch64.zip"
for f in "dist/Weasel-208-$VER-mpc-aarch64.zip" "dist/Weasel-208-$VER-mpc-sdk.zip"; do   # nothing private, no fonts
  if python3 -I -m zipfile -l "$f" | grep -i -E '\.(bin|rom|syx|otf|ttf|jpg|jpeg|pdf)\b'; then echo "refusing: $f holds a file that should not ship" >&2; exit 1; fi
done
(cd dist && sha256sum "Weasel-208-$VER-mpc-aarch64.zip" "Weasel-208-$VER-mpc-sdk.zip" > "Weasel-208-$VER-SHA256SUMS.txt" && cat "Weasel-208-$VER-SHA256SUMS.txt")
