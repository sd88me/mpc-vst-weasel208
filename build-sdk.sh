#!/usr/bin/env bash
# Build Weasel-208 with the MPC Plugin SDK: native test build + arm32 + arm64, into build/sd88me - VST - Weasel-208/.
#   ./build-sdk.sh          build
#   ./build-sdk.sh test     build, then the engine, preset and patching checks and the SDK's host simulator test
#   ./build-sdk.sh beta     "Weasel-208 Beta 2" (uid Wz2C), the identity used while testing: installs next to the release
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
SDK="${MPC_SDK:-$HOME/mpc-plugin-builder-sdk-next}"   # needs the build with MPC preset files (Presets/*.xpl)
[ -f "$SDK/tools/build.py" ] || { echo "need the SDK (MPC_SDK)" >&2; exit 1; }
python3 "$here/tools/params.py"      # src/params_gen.h and patch_layout_gen.h
python3 "$here/tools/factory.py"     # the factory programs
[ -n "${NO_SKIN:-}" ] || python3 "$here/tools/panel2.py" "$here"
if [ "${1:-}" = beta ]; then
  stage="$here/build/beta-project"; rm -rf "$stage"; mkdir -p "$stage"
  for d in src skins presets browser_images; do ln -s "$here/$d" "$stage/$d"; done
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
python3 "$SDK/tools/build.py" "$here" --no-ui --define W208_PATCH=1
out="$here/build/sd88me - VST - Weasel-208"
cp "$here/LICENSE" "$out/LICENSE"; cp "$SDK/LICENSE" "$out/LICENSE-MPC-SDK.txt"
if [ "${1:-}" = test ]; then
  w="$here/build/work"; mkdir -p "$w"
  g++ -O2 -std=c++17 -Wall -Wextra "$here/tests/engine_test.cpp" -o "$w/engine_test"
  "$w/engine_test" "$w"
  g++ -O2 -std=c++17 -I"$SDK/framework" "$here/tests/preset_test.cpp" -o "$w/preset_test" -ldl
  g++ -O2 -std=c++17 -I"$here/src" -I"$SDK/framework" "$here/tests/patch_test.cpp" -o "$w/patch_test" -ldl
  rm -rf "$w/drive" "$w/drive2"; mkdir -p "$w/drive" "$w/drive2"
  "$w/preset_test" "$here/build/native/weasel-208.so" "$w/drive"
  "$w/patch_test" "$here/build/native/weasel-208.so" "$w/drive2"
  "$SDK/.sdk-tools/host_sim" "$here/build/native/weasel-208.so" test --notes 45,57 --wav "$here/build/test.wav"
fi
