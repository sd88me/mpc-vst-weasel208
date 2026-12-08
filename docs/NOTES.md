# Notes

## State, 2026-12-07 (offline only)
- 0.1.0 builds native, arm32, arm64. `./build-sdk.sh test`: engine checks, preset save / recall / delete, SDK host simulator, all
  pass. Aliasing at 1760 Hz fully folded: about 70 dB down (spot check at three alias frequencies).
- x86 render cost about 3 % of real time.
- 2026-12-08, Live III: the engine alone (engine_test, arm64, -O2, outside MPC, all 34 programs, 0 failures) costs 13.5 % of one
  A55 core (worst 13.9 %) and 4.7 % of one A76 core (worst 4.9 %). No core pinning needed.
- 2026-12-08: "Weasel-208 Beta" copied to the Live III (/nvme/VST2 Plugins); not yet loaded in MPC (needs an MPC restart).

- Beta 1 on the device: draws correctly, lamps, pressure and SAVE work; toggles were fiddly, patch amount knobs poor.

## Two betas, 2026-12-08
- Beta 1 (`./build-sdk.sh beta`, Wz2B): four pages; bigger toggles (two-position = one flip target), amount bars on PATCH.
- Beta 2 (`./build-sdk.sh beta2`, Wz2C): one 3000 px panel in three positions + PERFORM; cords by drag or tap-tap
  (src/patch_ui.inc, tools/panel2.py, tools/patch_layout.py). A pin's value is which source jack. Its parameter list differs
  (2251) and has no lock yet; its presets are not interchangeable with Beta 1's.
- Both pace host notifications (2000 / s).

- 2026-12-08, second round: Beta 2 has a thumbnail bar with arrows, numbered plugs, a patch mode (dimmed panel, cords, controls
  locked), and SETTINGS (patching: drag / tap / both; cable colours; pull all; preset list with load, save, rename, delete).
  2418 parameters. Both betas: AM, core, output-stage modelling.

- 2026-12-08, third round: manual p.11 processing law (3 = octave, was misread as 5), jack range capped at 1.2 x keyboard, times
  from the calibration tables, linear portamento, 2 s spring. CPU on the Live III (all 35 factory presets): 5.2 % mean / 5.8 %
  worst of an A76 core, 13.1 / 14.3 % of an A55. Plugin at 128 frames: 4.7 % / 11.9 % average (the AM / core / output
  modelling added about 6 % to the previous figure).

- 2026-12-08, fourth round: text-only section bar, "PATCH MODE" button, every source jack named, longer envelope
  sliders and output jacks in the blank columns, jacks and numbered plugs rendered in 3D, screws, a soft top light; dashed rings
  and yellow edge strips while a cord is in hand; mark and sigil (7:8) after the name.
  Off-centre plugs: the MPC keeps an XYPad puck wholly inside its bounds, so positions must allow for half the puck.

- 2026-12-08, Live III: Beta 2 loads, plugs are centred, the preset list loads. Seen: long cords dotted (pool of 128 pucks per
  colour); PRESET box not updated by SETTINGS > LOAD.

## One panel, 2026-12-08
- Beta 1 (pages) removed; the one-panel build is the plugin. `./build-sdk.sh beta` is its test identity ("Weasel-208 Beta 2").
- Panel restyled after the original; switches are printed positions with a tint on the one in use.
- Q-Links: sixteen stand-in parameters the plugin points at the section whose title was tapped, with badge and corner pucks
  (MPC's own highlight boxes are fixed to the screen, so they cannot follow a scrolling panel).
- On the Live III, Image widgets gated by IndexedEnabling never drew as jack rings (cause not found); XYPad pucks do.
- Cord in hand: 12 dots, which cured most of the audio glitching while dragging.
- Live III, user: rings, Q-Link marks and dragging good.
- MPC deadlocked once with several plugins loaded: an audio thread was inside another plugin's host callback, and this plugin's
  worker was one of several waiting. Cause not established.

## To check
- Force (arm32): not tried.
- Whether Q-Link turns record automation.

## Later ideas
- Effect variant with audio in (preamp, envelope detector, balanced modulator).
- A/B against a real unit or good recordings: lopass gate decay, FM depth, waveshape cross-fade, reverb.
