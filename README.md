# Weasel-208

A circuit-modelled west coast synthesizer voice after the **Buchla Model 208** (the sound source of the Music Easel), built from the
1973-74 service drawings, as a native instrument for Akai MPC OS devices. An independent project, not affiliated with or endorsed
by Buchla.

![The panel](docs/screenshots/panel.png)

**Status: beta.** It runs on an MPC Live III. The 32-bit build for first-generation MPCs and the Force is untested, and the plugin
has not been compared with a real 208.

## Install
Download from [Releases](https://github.com/sd88me/mpc-vst-weasel208/releases/latest).

- `Weasel-208-<version>-mpc-aarch64.zip` (64-bit) or `-mpc-armv7.zip` (32-bit, untested): unzip on the device and run `install.sh`.
- `Weasel-208-<version>-mpc-sdk.zip`: copy the folder inside (it holds both builds) into `VST2 Plugins` on the device's drive, then restart MPC.

## What is in it
- Complex oscillator with the timbre wavefolder, modulation oscillator (FM, AM, balanced), dual lopass gate with its three modes.
- Five-stage sequencer, envelope generator, pulser, random voltage source, inverter, and the 218 keyboard's pressure, portamento
  and preset voltages.
- Banana patching with cables, jack to jack. Attack, duration and decay, which the original offers only on a program card, have
  jacks too.
- Spring reverb (a delay model tuned to a medium-decay tank, not a circuit model).
- 35 factory programs, from the 1974 manual's patch charts and new ones, and 32 user presets with a naming keyboard.

What each circuit model is taken from, and what is assumed, is in [docs/circuit.md](docs/circuit.md).

## The panel
The whole instrument is one panel, laid out after the original, seen a screen at a time. Tap the section names or the arrows in the
top bar to move along it, or swipe bare panel.

![Complex oscillator, gate and output](docs/screenshots/gate.png)

Switches are set by tapping their printed positions. The soft blue mark shows the one in use.

## Patching
Drag from jack to jack, or tap one and then the other. Dashed rings mark the jacks that can take the cable.

![Rings on the jacks that can take a cable from the envelope](docs/screenshots/patching.png)

- While playing, a cable shows as two numbered plugs, so the controls stay clear.
- **PATCH MODE** draws the cables over the dimmed panel and locks the controls. Tap bare panel to play again.
- Drag a plug out of an input to move or pull a cable. Hold it in the yellow strip at a side to scroll with it.

![Patch mode](docs/screenshots/patch-mode.png)

## Q-Links
Tap a section's title and the Q-Links take that section. Numbered badges show which knob turns what, and orange corners mark the
section. Badges 1-4 are the first bank, 5-8 the second, and so on, a colour each. The Q-Links stay on the section until another
title is tapped.

![Q-Links on the modulation oscillator](docs/screenshots/qlinks.png)

## PERFORM and SETTINGS
**PERFORM** holds what the 218 keyboard did (portamento, pressure, keyboard shift, preset voltages and pads) and master tuning.

![PERFORM](docs/screenshots/perform.png)

**SETTINGS** chooses drag, tap or both for patching and how cables are coloured, pulls every cable, and loads, saves, renames and
deletes presets.

![SETTINGS](docs/screenshots/settings.png)

## Playing it on an MPC
- Monophonic, last note priority, like the original.
- **Pressure** (PERFORM tab) comes from pad aftertouch, velocity or the mod wheel.
- **Self-pulser runs** decides when self-running patches sound: while keys are held (default), with the transport, or always.
- Pulser SYNC locks it to the song position. Pitch bend is +/- 2 semitones; the sustain pedal works.
- With PITCH at the bottom (55) and the oscillator's KEYBOARD switch "in", it plays at concert pitch.

## Differences from the hardware
- No audio input, since it is an instrument: the preamplifier and envelope detector are left out.
- The sequencer's stage count cannot be voltage controlled.
- Added: tempo sync, a stereo "A | B" output, master tune.

## CPU
On an MPC Live III at 128 frames the plugin averages about 5 % of one fast core, or 12 % of one small core.

## Known issues
- Long cables in patch mode can look dotted.
- Loading from the SETTINGS list does not change the name in the MPC's PRESET box.

## Build
Needs the Akai MPC Plugin SDK (set `MPC_SDK`), Python 3 with Pillow, NumPy and cairosvg, and Docker for the skin renders.

    docker build -t analogspice-blender tools/blender   # once: Blender for the skin
    ./build-sdk.sh          # native test build + arm32 + arm64
    ./build-sdk.sh test     # plus engine, preset and patching checks and the SDK's host simulator
    ./build-sdk.sh beta     # "Weasel-208 Beta 2", a second identity that installs next to the release

Copy the built `sd88me - VST - ...` folder into the `VST2 Plugins` folder on the device's drive and restart MPC.

## Licence
AGPL-3.0-only for the code and the rendered skin. The SD88ME mark and sigil are reserved ([tools/brand](tools/brand/README.md)).
Fonts are under the OFL ([tools/fonts](tools/fonts/NOTICE.md)).
