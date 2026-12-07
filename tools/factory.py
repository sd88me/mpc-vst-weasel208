#!/usr/bin/env python3
"""The factory programs -> src/m208/presets_factory.h (the PRESET menu) and presets/presets.json (the SDK's MPC preset files).
Values are panel units over Init (tools/params.py); pins are "row<column" patch cords. The "Manual 1974" folder transcribes the
patch charts of Allen Strange's Music Easel manual (PC = patch chart). Where a chart leaves a gate open (a continuous tone) it
is gated from the envelope here, so a program stops when the pad is let go.
    python3 tools/factory.py        (build-sdk.sh runs it)"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from params import BY_ID, PATCH, ROOT, in_preset

BANK = []


def preset(folder, name, pins="levela<env", **v):
    BANK.append((folder, name, pins.split(), v))


M = "Manual 1974"
preset(M, "PC02 First Voice", waveshape=0, tim=0, dec=5)
preset(M, "PC03 Waveshapes", waveshape=5, wave_sel="Square", tim=4, g1_cv=9, g2_mode="Lowpass", g2=4, chan_b=6, dec=5)
preset(M, "PC04 Vibrato", mod_mode="FM", frq=6.3, idx=1.6, reverb=2, dec=5)
preset(M, "PC04 Siren", mod_mode="FM", frq=2, idx=8.5, pitch=2, dec=5)
preset(M, "PC05 Keys Track", mod_kbd="In", mod_mode="FM", frq=6, idx=2.5, waveshape=0, tim=6, dec=5)
preset(M, "PC06 Preset Index", "levela<env index<preset", mod_kbd="In", mod_mode="FM", frq=8, idx=4, idx_cv=10, tim=5, dec=5)
preset(M, "PC07 Gliding AM", "levela<env portain<preset freq<porta", mod_mode="AM", mod_wave="Triangle", frq=5, frq_cv=10, idx=10,
       porta=5, shift="Octave", preset_v1=3, preset_v2=6, preset_v3=10, dec=5)
preset(M, "PC08 Pressure Tone", "levela<env timbre<pres", mod_mode="FM", frq=6, idx=3, tim_cv=8, tim=0, dec=5)
preset(M, "PC09 Easel Voice", "levela<pres index<preset freq<porta timbre<pres", mod_mode="AM", frq=6, frq_cv=10, idx_cv=10,
       preset_v1=0, preset_v2=5, preset_v3=10, g1_mode="Combination", g1_cv=9.5, tim_cv=6, porta=4, pressure_from="Velocity")
preset(M, "PC10 Timbre Env", "levela<env timbre<env", env_mode="Transient", att=10, dur=10, dec=4, tim_cv=9, tim=0, mod_mode="FM",
       frq=10, idx=0, g1_mode="Combination")
preset(M, "PC11 Inverted Env", "levela<env invin<env timbre<inv index<env", env_mode="Transient", att=10, dur=6.5, dec=3,
       mod_mode="FM", frq=10, idx=0, idx_cv=6, tim_cv=10, g1_mode="Combination", pitch=1)
preset(M, "PC12 Drumming", "levela<env index<preset freq<preset", env_mode="Transient", att=10, dur=10, dec=10, g1_mode="Combination",
       g1_cv=10, mod_mode="FM", frq=10, frq_cv=3, idx=4, idx_cv=10, tim=6, preset_v1=0, preset_v2=4, preset_v3=8, pitch=2)
preset(M, "PC13 Ramp Swell", "levela<env index<pulser invin<pulser freq<inv timbre<env period<pres", pul_trig="Self", per=1.5, per_cv=8,
       env_trig="Pulser", env_mode="Transient", att=10, dur=10, dec=4, mod_mode="FM", frq=0.5, frq_cv=10, idx=0, idx_cv=5,
       tim_cv=4, reverb=5, rnd_trig="Off")
preset(M, "PC14 Sequence", "levela<env pitch<seq", seq_trig="Pulser", pul_trig="Self", env_trig="Sequencer", env_mode="Transient",
       per=4.8, att=10, dur=10, dec=6, stages="5", seq_v1=10, seq_v2=0, seq_v3=8.5, seq_v4=1.5, seq_v5=8, pitch_cv=4, tim=6, pitch=2)
preset(M, "PC15 Rhythm Machine", "levela<env period<seq index<env invin<seq freq<inv timbre<inv", seq_trig="Pulser", pul_trig="Self",
       env_trig="Pulser", env_mode="Transient", per=3.5, per_cv=4, att=10, dur=10, dec=5, stages="5", seq_v1=10, seq_v2=2,
       seq_v3=7, seq_v4=0, seq_v5=5, mod_mode="AM", frq=10, frq_cv=2, idx=0, idx_cv=8, tim_cv=5, reverb=3, pitch=2)
preset(M, "PC16 Random Voices", "levela<env pitch<rnd1 timbre<rnd2 index<rnd3", rnd_trig="Pulser", pul_trig="Self", per=5.8,
       env_trig="Pulser", env_mode="Transient", att=10, dur=10, dec=5, pitch_cv=5, tim_cv=8, tim=0, mod_mode="FM", frq=8, idx=0,
       idx_cv=4, g1_mode="Lowpass", reverb=3, pitch=1)
preset(M, "PC18 Card Voice", env_mode="Transient", att=8, dur=10, dec=2, tim=7, pitch=2, g1_mode="Combination", g1_cv=9, reverb=4)
preset(M, "FIG21 Auto Easel", "levela<env freq<seq invin<env index<inv pitch<rnd1 timbre<pulser period<rnd2 decay<rnd3",
       pitch=6, pitch_cv=3, cmp_kbd="Out", wave_sel="Triangle", waveshape=2, tim=0, tim_cv=10, frq=6, frq_cv=7, mod_wave="Triangle",
       mod_mode="FM", idx=5, idx_cv=5, pul_trig="Self", per=3, per_cv=5, env_trig="Pulser", env_mode="Transient", att=10, dur=10,
       dec=3, dec_cv=6, seq_trig="Pulser", seq_v1=0, seq_v2=4, seq_v3=2, seq_v4=6, seq_v5=10, rnd_trig="Pulser", reverb=3)

preset("Keys", "Hollow Reed", wave_sel="Square", waveshape=6, g1_mode="Lowpass", g1_cv=8, att=7, dec=5)
preset("Keys", "Glass Mallet", "levela<env timbre<env", env_mode="Transient", att=10, dur=10, dec=3, tim=1, tim_cv=4,
       mod_kbd="In", mod_mode="FM", frq=8.2, idx=2, g1_mode="Combination", reverb=3)
preset("Keys", "Velocity Pluck", "levela<env timbre<pres", pressure_from="Velocity", env_mode="Transient", att=10, dur=10, dec=5,
       tim=2, tim_cv=8, g1_mode="Combination", reverb=2)
preset("Bass", "West Coast Bass", "levela<env timbre<env", env_mode="Transient", att=10, dur=8, dec=5, tim=2, tim_cv=4,
       g1_mode="Lowpass", g1_cv=7)
preset("Bass", "Spike Bass", wave_sel="Spike", waveshape=8, g1_mode="Lowpass", g1_cv=6.5, att=10, dec=6)
preset("Bass", "Sub Sine", g1_mode="Combination", tim=0.8, att=9, dec=6)
preset("Leads", "Wavefold Lead", "levela<env timbre<pres", pressure_from="Mod Wheel", tim=5, tim_cv=5, att=8, dec=5, reverb=3)
preset("Leads", "Pressure Brass", "levela<env timbre<env timbre<pres", wave_sel="Triangle", waveshape=3, tim=2, tim_cv=4, att=5.5,
       dec=4.5, g1_mode="Combination", mod_kbd="In", mod_mode="AM", frq=8.2, idx=1.5)
preset("Percussion", "Vactrol Bongo", "levela<env", env_mode="Transient", att=10, dur=10, dec=10, g1_mode="Combination", tim=2.5, pitch=1)
preset("Percussion", "FM Gong", "levela<env index<env", env_mode="Transient", att=10, dur=10, dec=1.5, mod_kbd="In", mod_mode="FM",
       frq=8.7, idx=2, idx_cv=5, tim=3, g1_mode="Combination", reverb=5)
preset("Percussion", "Ring Bells", env_mode="Transient", att=10, dur=10, dec=2, mod_kbd="In", mod_mode="AM", frq=9.3, mod_fine=60,
       idx=10, g1_mode="Combination", reverb=6, pitch=2)
preset("Sequences", "Synced Sixteens", "levela<env pitch<seq timbre<rnd1", pul_trig="Self", pul_sync="1/16", seq_trig="Pulser",
       env_trig="Sequencer", env_mode="Transient", att=10, dur=10, dec=7, seq_v1=0, seq_v2=6, seq_v3=3.5, seq_v4=9, seq_v5=5,
       pitch_cv=3, rnd_trig="Pulser", tim=1, tim_cv=5, g1_mode="Combination", seq_p4="Off", reverb=2)
preset("Sequences", "Two Gate Weave", "levela<env pitch<seq levelb<pulser freq<seq", pul_trig="Self", pul_sync="1/8", seq_trig="Pulser",
       env_trig="Pulser", env_mode="Transient", att=10, dur=10, dec=6, stages="3", seq_v1=0, seq_v2=7, seq_v3=3, pitch_cv=7,
       routing="Mod Osc", chan_b=5, g2_cv=6, g2_mode="Combination", mod_kbd="In", mod_mode="Balanced Ext", frq=8.2, frq_cv=7, pitch=2)
preset("Evolving", "Krell Easel", "levela<env pitch<rnd1 period<rnd2 decay<rnd3 attack<rnd4 timbre<env", pul_trig="Self",
       env_trig="Pulser", env_mode="Transient", rnd_trig="Pulser", cmp_kbd="Out", pitch=2, pitch_cv=4.8, per=1, per_cv=3, att=3,
       att_cv=6, dur=10, dec=1.5, dec_cv=4, tim=1, tim_cv=5, mod_mode="FM", frq=7, idx=2, reverb=6, g1_mode="Combination")
preset("Evolving", "Slow Phaser Drone", "levela<env levelb<modcv", wave_sel="Square", waveshape=10, att=4, dec=2, routing="Series",
       g1_mode="VCA", g2_mode="Lowpass", g2=3, g2_cv=5, chan_a=5, chan_b=7, mod_mode="Balanced Ext", frq=0.5, reverb=3)
preset("Evolving", "Clockwork Birds", "levela<env pitch<pulser index<rnd1 freq<rnd2 period<rnd3", pul_trig="Self", env_trig="Pulser",
       env_mode="Transient", rnd_trig="Pulser", per=5, per_cv=4, att=8, dur=8, dec=6, pitch=6, pitch_cv=1.9, cmp_sign="-",
       mod_mode="FM", frq=7.5, frq_cv=3, idx=1, idx_cv=6, reverb=5)


def check(key, v):
    p = BY_ID.get(key)
    if not p or not in_preset(p):
        sys.exit("%s is not part of a preset" % key)
    if p["kind"] == "choice":
        if v not in p["choices"]:
            sys.exit("%s: %r is not one of %s" % (key, v, p["choices"]))
        return p["choices"].index(v)
    if not p["lo"] <= v <= p["hi"]:
        sys.exit("%s=%s is outside its range" % (key, v))
    return v


def full(pins, v):
    """A preset's values by id: its own, and the patch cords (Init's cord is pulled unless asked for)."""
    out = dict(v)
    out["pin_levela_env"] = "Off"
    for c in pins:
        d, s = c.split("<")
        out["pin_%s_%s" % (d, s)] = "On"
    return out


if __name__ == "__main__":
    lines, js, names = [], [{"name": "Init", "number": 0}], set()
    for folder, name, pins, v in BANK:
        assert len(name) <= 20 and name not in names, name
        names.add(name)
        vals = full(pins, v)
        if PATCH:       # which of the source's jacks: the one nearest the destination
            from patch_layout import nearest_instance
            for k, x in list(vals.items()):
                if k.startswith("pin_"):
                    d, s = k[4:].split("_")
                    vals[k] = str(nearest_instance(d, s)) if x == "On" else "Off"
        lines.append('\t{"%s", "%s"},' % (name, " ".join("%s=%g" % (k, check(k, x)) for k, x in vals.items())))
        js.append({"folder": folder, "name": name, "values": vals})
    stage = sys.argv[sys.argv.index("--patch") + 1] if PATCH else ROOT
    open(os.path.join(stage, "src", "m208", "presets_factory.h"), "w").write(
        "// Generated by tools/factory.py: do not edit.\n#pragma once\n\nnamespace w208 {\n\nstruct FactoryPreset {\n"
        "\tconst char *name;\n\tconst char *values; // \"id=value ...\": plain values (choices as their index); the rest keep Init's\n};\n\n"
        "static const FactoryPreset kFactoryPresets[] = {\n%s\n};\n\n"
        "constexpr int kNumFactoryPresets = int(sizeof kFactoryPresets / sizeof kFactoryPresets[0]);\n\n} // namespace w208\n" % "\n".join(lines))
    os.makedirs(os.path.join(stage, "presets"), exist_ok=True)
    json.dump({"presets": js}, open(os.path.join(stage, "presets", "presets.json"), "w"), indent=1)
    print("factory programs: %d" % len(lines))
