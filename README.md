# Weasel-208

A circuit-modelled west coast synthesizer voice after the **Buchla Model 208** (the sound source of the Music Easel), built from the
1973-74 service drawings, as a native instrument for Akai MPC OS devices. An independent project, not affiliated with or endorsed
by Buchla.

![The panel](docs/screenshots/panel.png)

**Status: beta.** It runs on an MPC Live III. The Force and other 32-bit devices have not been tried, and it has not been compared
with a real 208. There is no packaged download yet.

## What is in it
- Complex oscillator with the timbre wavefolder, modulation oscillator (FM, AM, balanced), dual lopass gate with its three modes.
- Five-stage sequencer, envelope generator, pulser, random voltage source, inverter, and the 218 keyboard's pressure, portamento
  and preset voltages.
- Banana patching. Attack, duration and decay, which the original offers only on a program card, have jacks too.
- Spring reverb (a delay model tuned to a medium-decay tank, not a circuit model).
- Factory programs from the 1974 manual's patch charts and new ones, and 32 user presets with a naming keyboard.

What each circuit model is taken from, and what is assumed, is in [docs/circuit.md](docs/circuit.md).

## Two layouts
Both are in this repository and install side by side while the choice is open. Their presets are not interchangeable.

### Beta 2: one panel, real cables
The whole instrument on one panel, with the jacks where you would look for them.

![Oscillators, gate and output](docs/screenshots/oscillators.png)

- Tap the section names or the arrows to move along the panel, or swipe bare panel.
- Drag from jack to jack, or tap one and then the other. Rings mark the jacks that can take the cable.
- While playing, a cable shows as two numbered plugs. **PATCH MODE** draws the cables over the dimmed panel and locks the controls.
- Drag a plug out of an input to move or pull a cable. Hold it in the yellow strip at a side to scroll with it.
- **SETTINGS**: drag, tap or both; cable colours; pull all; load, save, rename and delete presets.

![Patch mode](docs/screenshots/patch-mode.png)
![Settings](docs/screenshots/settings.png)

### Beta 1: pages
Four fixed pages, with the patch field as a matrix of cables and amounts.

![SOUND page (offline preview)](docs/screenshots/beta1-sound.png)

## Playing it on an MPC
- Monophonic, last note priority, like the original.
- **Pressure** (PERFORM page) comes from pad aftertouch, velocity or the mod wheel.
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
    ./build-sdk.sh beta     # "Weasel-208 Beta" (Beta 1)
    ./build-sdk.sh beta2    # "Weasel-208 Beta 2"; run one of the builds above first, it reuses their rendered parts

Copy the built `sd88me - VST - ...` folder into the `VST2 Plugins` folder on the device's drive and restart MPC.

## Licence
AGPL-3.0-only for the code and the rendered skin. The SD88ME mark and sigil are reserved ([tools/brand](tools/brand/README.md)).
Fonts are under the OFL ([tools/fonts](tools/fonts/NOTICE.md)).
