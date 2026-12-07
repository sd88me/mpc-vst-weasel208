# The model, circuit by circuit

Sources: Buchla & Associates drawings B2080-1 to -14 (1973-74), and Allen Strange, *Programming and Metaprogramming in the
Electro-Organism* (the Music Easel manual, 1974). Neither is distributed here. "Drawing" = a value or topology read from the
scans (hand-drawn: misreadings are possible). "Assumed" = no value on the drawings; chosen by us and open to correction against a
real unit.

## Timbre wavefolder (drawing 9)
| Item | Value | From |
|---|---|---|
| Input divider | R17 68k, R19 3.3k | drawing (the scan can be read as 33K; 3.3k gives the drawn 0.8 Vpp and no folding at timbre 0) |
| Gain stage | R20 33k over R21 6.8k with JFET Q6 across it | drawing |
| JFET range | 0 to 1/500 ohm, linear in the control | assumed |
| Five dead-zone cells | Ri 10k, 49.9k, 91k, 30k, 68k; feedback 150k; outputs 100k, 44.2k, 18k, 71.4k, 33k | drawing |
| Straight path, summers | R46 240k; 49.9k; 150k with two diodes | drawing |
| Op-amp rail | 13 V | assumed |
| Diodes | Is 1 nA, n 1.9 | assumed |

The static curve is tabulated and read with antiderivative anti-aliasing at 4x (Gen2) or 2x (Gen1).

## Complex and modulation oscillators (drawings 5-8)
- Sine shaper (drawing 8): the JFET stage (R39, Q1, R38, gate at half the signal, clamped by D1 / D2) solved and tabulated,
  sine trimmer set for least distortion (about 1.3 %). JFET pinch-off 1.0 V, Idss 0.8 mA, triangle level: assumed.
- WAVESHAPE (drawing 8): vactrol VT1 against R45 4.7k at the output node, selected wave through an amplifier that subtracts a
  quarter of the sine. LED current 30 mA x knob^2: assumed. TIMBRE acts on the sine path only.
- FM (drawings 5, 7): 7.5 V p-p through vactrol VT5 into the converter's FM input, high-passed by C5 56 uF / R32; linear,
  stops at 0 Hz. Index law fitted to the manual's example (.2 gives about +-25 Hz at 440); full depth at 1.0.
- AM (drawing 5): a dry and a ring-modulated path summed, each on its own vactrol: `c (min(1, 2(1-x)) + min(1, 2x) m)`; peaks
  double at half index ("4.5 -> 9.0 V p-p"), ring modulation at 1.0 (manual). Where the vactrols cross is assumed. Modulator
  band-limited to 1.5 kHz (assumed).
- Cores (drawings 6, 9): integrator and comparator; rise 50.4 % (complex) and 49.7 % (modulation) of the period, from the 1 %
  current resistors (size assumed). The modulation oscillator's saw is the triangle with its falling half inverted, with a small
  step where the halves join (size assumed). Pitch drifts about +-2 cents (assumed). Spike: differentiated square, 910 p / 47k.
- Index lags 8 / 50 ms (assumed).

## Lopass gate (drawings 10, 11)
Two series vactrol resistances, C5 220 p, C6 910 p, 2.2M to ground; C7 4.7 n feedback (lowpass); R35 15k to ground with 1.92x
input gain (VCA); neither (combination). All from the drawings; solved with the trapezoidal rule. Vactrol law and its 12 / 250 ms
response after Parker and D'Angelo, DAFx-13 (not re-measured). LED current 5 mA at level 10, follower gain 0.96: assumed.

## Random voltage (drawing 2)
Shift register of 127 states; four outputs, each two stages through 330k and 680k plus the previous output through 680k, 150k
feedback (drawing). Feedback taps (stages 1 and 7) and the stage order: our reading, one possible maximal sequence.

## Control side (manual)
- Scales: pitch 55-1760 Hz, modulation 0.16-50 Hz, times 10 s to 2 ms, as printed on the panel.
- Pitch / frequency processing taper from the manual's p.11 example (unity near 7).
- Envelope: linear segments, 0-10 V; drawing 3 confirms one integrator (C2 0.22 uF), and gives the segment times. Pulser: falling ramp, pulse at the end.

## Output (drawing 12)
CHANNEL A / B 50k pots (taken as linear) into 33k; REVERBERATION a crossfade between dry and spring; each output amplifier
rolls off at 10.6 kHz (150k, 100 p). The spring drive's treble lift is taken to cancel the transducer's own loss.

## Pitch scaling, times, spring (2026-12-08)
- Keyboard 1.2 V/octave (120k into the summer), control jacks up to 1.0 V/octave (100k); drawing 7. Processing sliders: the
  manual's p.11 points (1 = whole step, 3 = octave, 7 = unity), 10 = 1.2 (slider assumed to pass everything there).
- PERIOD and envelope times follow the "nominal" columns of the calibration tables on drawings 4 and 3, not the panel print.
- Portamento is a linear glide (manual); its rate range is assumed.
- Spring: medium decay (about 2 s), after the 1BC2E tank one builder lists for the 208 (second-hand, not from the drawings).

## Not modelled
Preamplifier, envelope detector, headphone amplifier, program-card stage-count input, power supply, temperature behaviour, noise,
crosstalk. The preamplifier and envelope detector
(drawing 10) process an audio input, which an instrument plugin on the MPC does not get. The spring reverb is a dispersive delay
model, not a measured tank.
