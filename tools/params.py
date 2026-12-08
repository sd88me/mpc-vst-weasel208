#!/usr/bin/env python3
"""The parameter table, in one place: the plugin (src/params_gen.h), the presets and the skin all read it.
The order is the VST parameter number: frozen in params.lock, append only.
    python3 tools/params.py          write src/params_gen.h, check params.lock (build-sdk.sh runs it)
    python3 tools/params.py --lock   (re)write params.lock (only before the first release)"""
import os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DESTS = [("period", "Period"), ("index", "Index"), ("freq", "Mod Freq"), ("pitch", "Pitch"), ("timbre", "Timbre"),
         ("levela", "Gate A"), ("levelb", "Gate B"), ("attack", "Attack"), ("duration", "Duration"), ("decay", "Decay"),
         ("invin", "Inverter In"), ("portain", "Porta In")]
SRCS = [("seq", "Seq"), ("env", "Env"), ("pulser", "Pulser"), ("rnd1", "Rnd 1"), ("rnd2", "Rnd 2"), ("rnd3", "Rnd 3"),
        ("rnd4", "Rnd 4"), ("pres", "Pressure"), ("key", "Key V"), ("porta", "Porta"), ("preset", "Preset V"),
        ("inv", "Inverter"), ("modcv", "Mod CV")]

KB_CHARS = "1234567890QWERTYUIOPASDFGHJKLZXCVBNM-"

P = []      # dicts: id, name, kind ("float" | "choice" | "local"), ...


def F(id, name, lo, hi, default, unit="", dec=1, auto=True):
    P.append(dict(id=id, name=name, kind="float", lo=lo, hi=hi, default=default, unit=unit, dec=dec, auto=auto))


def S(id, name, default):          # a panel slider or knob, 0..10
    F(id, name, 0.0, 10.0, float(default))


def C(id, name, choices, default, auto=True):
    P.append(dict(id=id, name=name, kind="choice", choices=choices, default=default, auto=auto))


def L(id, name, hi=1):             # screen plumbing: momentary or readout
    P.append(dict(id=id, name=name, kind="local", hi=hi, default=0, auto=False))


# ---- output (parameter 0 is nudged by the host on every prepare: a level is harmless)
S("volume", "Output Level", 7)
S("chan_a", "Channel A", 8)
S("chan_b", "Channel B", 0)
S("reverb", "Reverberation", 0)
C("stereo", "Outputs", ["Mono", "A | B"], 0)
# ---- modulation oscillator
C("mod_kbd", "Mod Osc Keyboard", ["In", "Out"], 1)
C("mod_wave", "Mod Osc Wave", ["Saw", "Square", "Triangle"], 2)
C("mod_mode", "Modulation", ["Balanced Ext", "AM", "FM"], 2)
F("mod_fine", "Mod Osc Fine", -300, 300, 0, "ct", 0)
S("idx_cv", "Index CV", 0)
S("idx", "Index", 0)
S("frq_cv", "Mod Freq CV", 0)
S("frq", "Mod Freq", 6)
# ---- complex oscillator
C("cmp_kbd", "Osc Keyboard", ["In", "Out"], 0)
C("cmp_sign", "Pitch CV Sign", ["+", "-"], 0)
F("cmp_fine", "Osc Fine", -300, 300, 0, "ct", 0)
S("pitch_cv", "Pitch CV", 0)
S("pitch", "Pitch", 0)
S("waveshape", "Waveshape", 0)
C("wave_sel", "Wave Select", ["Spike", "Square", "Triangle"], 2)
S("tim_cv", "Timbre CV", 0)
S("tim", "Timbre", 0)
# ---- dual lopass gate
C("routing", "Signal Routing", ["Mod Osc", "Preamp", "Series"], 2)
C("g1_mode", "Gate A Mode", ["Lowpass", "Combination", "VCA"], 2)
C("g2_mode", "Gate B Mode", ["Lowpass", "Combination", "VCA"], 1)
S("g1_cv", "Level A CV", 10)
S("g1", "Level A", 0)
S("g2_cv", "Level B CV", 0)
S("g2", "Level B", 0)
# ---- envelope generator
C("env_trig", "Env Trigger", ["Keyboard", "Pulser", "Sequencer"], 0)
C("env_mode", "Env Mode", ["Sustained", "Transient", "Off"], 0)
S("att", "Attack", 8)
S("dur", "Duration", 8)
S("dec", "Decay", 4)
S("att_cv", "Attack CV", 0)
S("dur_cv", "Duration CV", 0)
S("dec_cv", "Decay CV", 0)
# ---- pulser
C("pul_trig", "Pulser Trigger", ["Keyboard", "Self", "Sequencer"], 0)
C("pul_mode", "Pulser Mode", ["Triggered", "Off"], 0)
L("pul_one", "Pulser One")
C("pul_sync", "Pulser Sync", ["Free", "1/1", "1/2", "1/4", "1/8", "1/8T", "1/16", "1/32"], 0)
S("per_cv", "Period CV", 0)
S("per", "Period", 5)
# ---- sequential voltage source
C("seq_trig", "Seq Trigger", ["Keyboard", "Pulser", "Off"], 2)
C("stages", "Seq Stages", ["3", "4", "5"], 2)
for i in range(1, 6):
    C("seq_p%d" % i, "Seq Pulse %d" % i, ["Off", "On"], 1)
for i, v in enumerate((0, 2.5, 5, 7.5, 10), 1):
    S("seq_v%d" % i, "Seq Voltage %d" % i, v)
# ---- random voltage, keyboard (218)
C("rnd_trig", "Random Trigger", ["Keyboard", "Pulser", "Off"], 0)
S("porta", "Portamento", 0)
C("shift", "Keyboard Shift", ["Octave", "None", "Preset"], 1)
C("preset_sel", "Preset Pad", ["1", "2", "3"], 1)
S("preset_v1", "Preset Voltage 1", 2)
S("preset_v2", "Preset Voltage 2", 5)
S("preset_v3", "Preset Voltage 3", 8)
C("pressure_from", "Pressure From", ["Aftertouch", "Velocity", "Mod Wheel"], 0)
C("run", "Self-Pulser Runs", ["Always", "Transport", "Keys"], 2)
F("tune", "Master Tune", -100, 100, 0, "ct", 0)
# ---- the patch field
for d, dn in DESTS:
    for s, sn in SRCS:
        C("pin_%s_%s" % (d, s), "Patch %s>%s" % (sn, dn), ["Off", "On"], 1 if (d, s) == ("levela", "env") else 0, auto=False)   # Init: the envelope opens gate A
# ---- lamps (set by the plugin)
L("lamp_seq", "Seq Lamp", 4)
L("lamp_pul", "Pulser Lamp")
L("lamp_env", "Env Lamp")
# ---- presets and the naming keyboard
L("fav_add", "Save Preset")
L("fav_del", "Delete Preset")
L("fav_name", "Preset Name", 1023)
L("kb_open", "Keyboard")
KB_IDS = ["kb_dash" if c == "-" else "kb_" + c.lower() for c in KB_CHARS] + ["kb_space", "kb_bksp", "kb_shift", "kb_cancel", "kb_save"]
for k in KB_IDS:
    L(k, "Key " + k[3:].title())

# ---- Beta 2 (--patch): one scrolling panel with real cables. A pin's value then says which of the source's jacks the cord is in,
# and the touch pad and the drawn cords have parameters of their own (appended).

PATCH_LOCAL = set()


def _patch_params():
    colours, pool, chunks, held = 6, 128, 8, 12      # as tools/patch_layout.py
    for p in P:
        if p["id"].startswith("pin_"):
            p["choices"] = ["Off", "1", "2", "3", "4", "5"]
            if p["default"]:
                p["default"] = 3        # Init's cord: the envelope jack nearest gate A

    def f(id, name):
        F(id, name, 0.0, 1.0, 0.0, "", 3, auto=False)
        PATCH_LOCAL.add(id)
    L("view", "Panel View", 2)
    L("view_prev", "View Left")
    L("view_next", "View Right")
    L("cables", "Patch Mode")                    # the cords shown over the dimmed panel, controls locked
    L("pview", "Cords On Top")
    L("patching", "Patching", 2)                 # SETTINGS: drag and tap, drag, tap
    L("cable_col", "Cord Colours", 2)            # SETTINGS: by source, in turn, mixed
    for n in range(24):                          # the numbered plugs, two a cord (as tools/patch_layout.py: TAGS)
        for e in "ab":
            f("tg%02d%sx" % (n, e), "Plug %d%s X" % (n + 1, e))
            f("tg%02d%sy" % (n, e), "Plug %d%s Y" % (n + 1, e))
            L("tv%02d%s" % (n, e), "Plug %d%s Colour" % (n + 1, e), colours)
    L("pr_bank", "Preset Bank", 1)               # SETTINGS: the preset list
    L("pr_sel", "Preset Row", 8)
    for r in range(8):
        L("pr_row%d" % r, "Preset Row %d" % r, 1023)
    L("pr_info", "Preset Page", 1023)
    for k in ("prev", "next", "load", "save", "ren", "del"):
        L("pr_" + k, "Presets " + k.title())
    f("tcx", "Touch X")
    f("tcy", "Touch Y")
    L("unpatch", "Pull All Cords")
    f("drag_x", "Plug X")
    f("drag_y", "Plug Y")
    L("drag_col", "Plug Colour", colours)
    for c in range(colours):
        for i in range(chunks):
            L("pv%d_%d" % (c, i), "Cord Show %d %d" % (c, i))
    for c in range(colours):
        L("hv%d" % c, "Held Show %d" % c)
    for c in range(colours):
        for i in range(pool):
            f("pb%d_%03dx" % (c, i), "Cord %d %d X" % (c, i))
            f("pb%d_%03dy" % (c, i), "Cord %d %d Y" % (c, i))
    for c in range(colours):
        for i in range(held):
            f("hb%d_%02dx" % (c, i), "Held %d %d X" % (c, i))
            f("hb%d_%02dy" % (c, i), "Held %d %d Y" % (c, i))


def _patch_hints():                              # what the screen shows while a cord is being made
    L("hover", "Over A Jack")
    L("edge_l", "Left Edge")
    L("edge_r", "Right Edge")
    for i in range(14):                          # rings on the jacks that can take the cord: pucks, as patch_layout.RINGS
        for axis in "xy":
            F("rg%02d%s" % (i, axis), "Ring %d %s" % (i + 1, axis.upper()), 0.0, 1.0, 0.0, "", 3, auto=False)
            PATCH_LOCAL.add("rg%02d%s" % (i, axis))
    for i in range(14):
        L("rv%02d" % i, "Ring %d Colour" % (i + 1), 6)
    for i in range(16):                          # PANEL's Q-Links: the plugin points them at what is on screen
        F("q%02d" % (i + 1), "Q-Link %d" % (i + 1), 0.0, 1.0, 0.0, "", 3, auto=False)
        PATCH_LOCAL.add("q%02d" % (i + 1))
    L("qfocus", "Q-Link Section", 7)             # a tap on a section's title: 1 .. 7
    def puck(id, name):
        F(id, name, 0.0, 1.0, 0.0, "", 3, auto=False)
        PATCH_LOCAL.add(id)
    for i in range(16):                          # the Q-Link numbers on the controls, and the section's corners
        puck("qb%02dx" % i, "Badge %d X" % (i + 1))
        puck("qb%02dy" % i, "Badge %d Y" % (i + 1))
    for i in range(16):
        L("qv%02d" % i, "Badge %d" % (i + 1))
    for i in range(4):
        puck("qc%dx" % i, "Corner %d X" % (i + 1))
        puck("qc%dy" % i, "Corner %d Y" % (i + 1))
    L("qcv", "Corners")


_patch_params()
_patch_hints()

IDS = [p["id"] for p in P]
BY_ID = {p["id"]: p for p in P}
assert len(IDS) == len(set(IDS))
# a preset holds the sound: not the player's levels or tuning, nor screen plumbing
NOT_IN_PRESETS = {"volume", "tune", "stereo"}


def in_preset(p):
    return p["kind"] != "local" and p["id"] not in NOT_IN_PRESETS and p["id"] not in PATCH_LOCAL


def c_str(s):
    return '"%s"' % s.replace("\\", "\\\\").replace('"', '\\"')


def header():
    out = ["// Generated by tools/params.py: do not edit.", "#pragma once", "", "namespace w208 {", "",
           "enum ParamIndex {"]
    out += ["\tkP_%s," % i for i in IDS]
    out += ["\tkNumParams", "};", "",
            "constexpr int kNumPinRows = %d, kNumPinCols = %d;" % (len(DESTS), len(SRCS)),
            "constexpr char kKbChars[] = %s;" % c_str(KB_CHARS),
            "constexpr int kKbCount = %d;" % len(KB_IDS), "",
            "struct ParamDef {", "\tconst char *id, *name;", "\tint kind; // 0 float, 1 choice, 2 local",
            "\tfloat lo, hi, def;", "\tconst char *unit;", "\tint dec;", "\tconst char *choices; // '|' between them",
            "\tbool automatable, inPreset;", "};", "", "static const ParamDef kParams[kNumParams] = {"]
    for p in P:
        if p["kind"] == "float":
            row = (0, p["lo"], p["hi"], p["default"], p["unit"], p["dec"], "")
        elif p["kind"] == "choice":
            sep = "\n"
            row = (1, 0, len(p["choices"]) - 1, p["default"], "", 0, sep.join(p["choices"]))
        else:
            row = (2, 0, p["hi"], 0, "", 0, "")
        k, lo, hi, df, unit, dec, ch = row
        out.append("\t{%s, %s, %d, %sf, %sf, %sf, %s, %d, %s, %s, %s}," % (
            c_str(p["id"]), c_str(p["name"]), k, float(lo), float(hi), float(df), c_str(unit), dec,
            c_str(ch).replace("\n", "\\n"), "true" if p["auto"] else "false", "true" if in_preset(p) else "false"))
    out += ["};", "", "} // namespace w208", ""]
    return "\n".join(out)


if __name__ == "__main__":
    lock = os.path.join(ROOT, "params.lock")
    if "--lock" in sys.argv or not os.path.exists(lock):
        open(lock, "w").write("# VST parameter order, frozen once released: append only.\n" + "\n".join(IDS) + "\n")
    have = [l for l in open(lock).read().split("\n") if l.strip() and not l.startswith("#")]
    if IDS != have:
        sys.exit("params.lock: the parameter list differs (append only; --lock before the first release)")
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    sys.modules["params"] = sys.modules[__name__]
    import patch_layout
    for name, text in (("params_gen.h", header()), ("patch_layout_gen.h", patch_layout.header())):
        path = os.path.join(ROOT, "src", name)
        if not os.path.exists(path) or open(path).read() != text:
            open(path, "w").write(text)
    print("params: %d" % len(IDS))
