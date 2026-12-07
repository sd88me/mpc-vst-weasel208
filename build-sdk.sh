#!/usr/bin/env bash
# Build Weasel-208 with the MPC Plugin SDK: native test build + arm32 + arm64, into build/sd88me - VST - Weasel-208/.
#   ./build-sdk.sh          build
#   ./build-sdk.sh test     build, then the engine checks and the SDK's host simulator test
#   ./build-sdk.sh beta     a "Weasel-208 Beta" (uid Wz2B) build that installs next to the release
#   ./build-sdk.sh beta2    "Weasel-208 Beta 2" (uid Wz2C): one scrolling panel with real patch cables
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
SDK="${MPC_SDK:-$HOME/mpc-plugin-builder-sdk-next}"   # needs the build with MPC preset files (Presets/*.xpl)
[ -f "$SDK/tools/build.py" ] || { echo "need the SDK (MPC_SDK)" >&2; exit 1; }
python3 "$here/tools/params.py"      # src/params_gen.h; params.lock: append only
python3 "$here/tools/factory.py"     # the factory programs
if [ "${1:-}" = beta2 ]; then
  stage="$here/build/beta2-project"; mkdir -p "$stage"; rm -rf "$stage/src" "$stage/presets"
  cp -r "$here/src" "$stage/src"
  ln -sfn "$here/browser_images" "$stage/browser_images"
  python3 "$here/tools/params.py" --patch "$stage/src"
  python3 "$here/tools/factory.py" --patch "$stage"
  [ -n "${NO_SKIN:-}" ] || python3 "$here/tools/panel2.py" "$stage"
  python3 - "$here/plugin.json" "$stage/plugin.json" <<'PY'
import json, sys
m = json.load(open(sys.argv[1]))
m.update(name="Weasel-208 Beta 2", uid="Wz2C", file32="VST/weasel208beta2-arm32.so", file64="VST/weasel208beta2-arm64.so")
json.dump(m, open(sys.argv[2], "w"), indent=2)
PY
  python3 "$SDK/tools/build.py" "$stage" --no-ui --define W208_PATCH=1 --define 'W208_NAME="Weasel-208 Beta 2"' --define "W208_UID='W','z','2','C'"
  out="$stage/build/sd88me - VST - Weasel-208 Beta 2"
  cp "$here/LICENSE" "$out/LICENSE"; cp "$SDK/LICENSE" "$out/LICENSE-MPC-SDK.txt"
  exit
fi
if [ -f "$here/tools/make_tui.py" ] && [ -z "${NO_SKIN:-}" ]; then
  python3 "$here/tools/make_tui.py"
fi
if [ "${1:-}" = beta ]; then
  stage="$here/build/beta-project"; rm -rf "$stage"; mkdir -p "$stage"
  for d in src skins presets browser_images; do [ -d "$here/$d" ] && ln -s "$here/$d" "$stage/$d"; done
  python3 - "$here/plugin.json" "$stage/plugin.json" <<'PY'
import json, sys
m = json.load(open(sys.argv[1]))
m.update(name="Weasel-208 Beta", uid="Wz2B", file32="VST/weasel208beta-arm32.so", file64="VST/weasel208beta-arm64.so")
json.dump(m, open(sys.argv[2], "w"), indent=2)
PY
  python3 "$SDK/tools/build.py" "$stage" --no-ui --define 'W208_NAME="Weasel-208 Beta"' --define "W208_UID='W','z','2','B'"
  out="$stage/build/sd88me - VST - Weasel-208 Beta"
  cp "$here/LICENSE" "$out/LICENSE"; cp "$SDK/LICENSE" "$out/LICENSE-MPC-SDK.txt"
  exit
fi
python3 "$SDK/tools/build.py" "$here" --no-ui
cp "$here/LICENSE" "$here/build/sd88me - VST - Weasel-208/LICENSE"
cp "$SDK/LICENSE" "$here/build/sd88me - VST - Weasel-208/LICENSE-MPC-SDK.txt"
if [ "${1:-}" = test ]; then
  mkdir -p "$here/build/work"
  g++ -O2 -std=c++17 -Wall -Wextra "$here/tests/engine_test.cpp" -o "$here/build/work/engine_test"
  "$here/build/work/engine_test" "$here/build/work"
  g++ -O2 -std=c++17 -I"$SDK/framework" "$here/tests/preset_test.cpp" -o "$here/build/work/preset_test" -ldl
  rm -rf "$here/build/work/drive"; mkdir -p "$here/build/work/drive"
  "$here/build/work/preset_test" "$here/build/native/weasel-208.so" "$here/build/work/drive"
  "$SDK/.sdk-tools/host_sim" "$here/build/native/weasel-208.so" test --notes 45,57 --wav "$here/build/test.wav"
  # Beta 2's cables, on its staged sources
  s2="$here/build/work/b2"; rm -rf "$s2"; mkdir -p "$s2/drive"; cp -r "$here/src" "$s2/src"
  python3 "$here/tools/params.py" --patch "$s2/src"; python3 "$here/tools/factory.py" --patch "$s2"
  g++ -O2 -std=c++17 -DW208_PATCH=1 -I"$SDK/framework" -fPIC -shared "$s2/src/Weasel208Plugin.cpp" -o "$s2/b2.so" -lpthread 2>"$s2/warnings.txt" || { cat "$s2/warnings.txt"; exit 1; }
  g++ -O2 -std=c++17 -I"$s2/src" -I"$SDK/framework" "$here/tests/patch_test.cpp" -o "$s2/patch_test" -ldl
  "$s2/patch_test" "$s2/b2.so" "$s2/drive"
fi
