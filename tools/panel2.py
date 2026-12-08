#!/usr/bin/env python3
"""Beta 2's skin: the whole instrument on one panel, three scroll positions, banana jacks where the real panel has them and cords
drawn between them (ModularMPC's way: a touch pad under the controls, cords as chains of small pucks the plugin places).
Built on tools/make_tui.py's printing, parts and widgets; PERFORM is the same page as Beta 1's.
    python3 tools/panel2.py <stage folder> [--preview]     (build-sdk.sh runs it)"""
import os, shutil, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image, ImageDraw
import make_tui as mt
import patch_layout as pl
from params import DESTS, IDS, ROOT, SRCS

STAGE = os.path.abspath(sys.argv[1])
mt.OUT = os.path.join(STAGE, "skins")
mt.WORK = os.path.join(ROOT, "build", "skin")
mt.RENDER = os.path.join(mt.WORK, "render")
H, HEAD, W = pl.PAGE_H, pl.HEAD, pl.PAGE_W
P, B, T6, TIMES, BLUE = mt.P, mt.B, mt.T6, mt.TIMES, mt.BLUE
JACK_INK = {"blue": (28, 104, 214), "orange": (236, 100, 22), "yellow": (240, 196, 8), "white": (240, 238, 228), "violet": (126, 78, 178),
            "black": (30, 30, 34), "grey": (30, 30, 34), "red": (30, 30, 34)}
CORD_RGB = {"blue": (34, 104, 206), "orange": (232, 102, 28), "yellow": (232, 188, 14), "white": (238, 236, 224), "violet": (128, 82, 176),
            "black": (36, 36, 42)}
JACK_NAMES = {"key": "voltage", "portain": "porta in", "porta": "porta out", "preset": "preset v.", "invin": "in", "inv": "out",
              "modcv": "mod c.v. out", "pres": "pressure"}


SOURCE_NAMES = {"seq": "sequencer", "env": "envelope", "pulser": "pulser", "rnd1": "random 1", "rnd2": "random 2",
                "rnd3": "random 3", "rnd4": "random 4", "pres": "pressure"}


def keep(p, text, x, y, size, align="c"):
    """A label that names a jack: printed, and left lit in patch mode."""
    w = p.ink.text(text, x, y, size, align, track=0.9 if text == text.upper() else 0.0)
    x0 = x - w / 2 if align == "c" else x
    p.keep.append((x0 - 5, y - size * 0.75, x0 + w + 5, y + size * 0.75))


CY1, CY2 = 130, 232                  # the switches' two rows
R1, R2 = 190, 300                    # the rules under them
TY1, TY2 = 179, 287                  # their captions
SL_TOP, SL_LEN = 324, 150            # one bank of sliders, one height, all across the panel
SL_NAME, BAND = 498, 508             # their names, and the rule over the jacks


def pair(p, cv_key, key, cx, colour, name, labels):
    p.slider(cv_key, cx - 42, colour, SL_TOP, SL_LEN)
    p.slider(key, cx + 42, colour, SL_TOP, SL_LEN)
    p.scales.append((cx, labels))
    p.ink.line(cx - 42, SL_TOP + SL_LEN + 20, cx - 42, 544 - 4, 1.6)      # the processing slider's way in: its jack
    p.ink.arrow(cx - 42, SL_TOP + SL_LEN + 22)
    keep(p, name, cx + 20, SL_NAME, mt.CAP)


def scale_lines(p, x_end):
    """The instrument's ruled scale: eleven lines running across the whole bank, broken at the slots and the numbers."""
    ink = p.ink
    slots = [s["x"] for s in p.slots]
    for i in range(11):
        y = SL_TOP + SL_LEN * i / 10
        gaps = [(x - 15, x + 15) for x in slots]
        if i % 2 == 0:
            for cx, labels in p.scales:
                t = labels[i // 2]
                tw = ink.width(t, 12)
                ink.text(t, cx, y + 1, 12)
                gaps.append((cx - tw / 2 - 4, cx + tw / 2 + 4))
        at = 46
        for a, b in sorted(gaps) + [(x_end, x_end)]:
            if a - at > 3:
                ink.line(at, y, a, y, 1.4 if i % 2 == 0 else 1.0)
            at = max(at, b)


def lever(p, key, cx, cy, colour, frames):
    p.w.append({"kind": "toggle", "key": key, "box": (cx - mt.TBOX[0] // 2, int(cy - mt.TBOX[1] / 2), *mt.TBOX), "colour": colour,
                "frames": frames})


def choice(p, key, bid, n, box, text, tx, pip=None):
    """A tap area for one position of a switch whose legend is placed by hand; (tx, box's middle) is where the word is centred."""
    x, y, w, h = box
    tw = int(round(p.ink.width(text, 14)))
    seg = {"text": text, "x": int(tx - tw / 2) - x, "w": tw}
    if pip is not None:
        seg["pip"] = int(pip) - x
    p.w.append({"kind": "row", "key": key, "box": box, "bid": bid, "n": n, "pitch": h, "above": 0, "seg": seg})


def legend(p, text, x, y):
    p.ink.text(text, x, y + 1, 14)


PIECE_X = (0, 960, 1720)


def panel():
    p = mt.Page("PANEL", 0, pl.PANEL_W)
    ink = p.ink
    p.keep, p.scales = [], []
    y0, y1 = HEAD + 4, HEAD + 28
    ink.line(2, y0, pl.PANEL_W - 2, y0)
    ink.line(2, y1, pl.PANEL_W - 2, y1)
    ink.line(2, H - 2, pl.PANEL_W - 2, H - 2)
    for t, a, b in pl.SECTIONS:
        ink.spaced(t, a, b, (y0 + y1) / 2 + 1, 12.5, upright=True, track=1.5)
        ink.line(max(a, 2), y0, max(a, 2), H - 2 if a in (0, 2760) else BAND)
    ink.line(pl.PANEL_W - 2, y0, pl.PANEL_W - 2, H - 2)
    # ---- sequential voltage source
    p.toggle("seq_trig", 54, CY1, "blue", [("keyboard", 0), ("pulser", 1), ("off", 2)], "TRIGGER SOURCE", title_y=TY1)
    p.toggle("stages", 262, CY1, "blue", [("3", 0), ("4", 1), ("5", 2)], "STAGES", lw=48, title_y=TY1)
    xs = [78 + 90 * i for i in range(5)]
    p.lamp("lamp_seq", 0, 0, [(x + 34, CY2 + 20) for x in xs], 5)
    for i, x in enumerate(xs):
        p.switch("seq_p%d" % (i + 1), x + 6, CY2, "blue", str(i + 1))
        p.slider("seq_v%d" % (i + 1), x, "blue", SL_TOP, SL_LEN)
    ink.caption("PULSE SEQUENCE", 250, TY2, mt.CAP)
    for k, t in enumerate(T6):
        ink.text(t, 30, SL_TOP + SL_LEN * k / 5 + 1, 13)
    ink.spaced("OUTPUT VOLTAGE LEVELS", 44, 460, SL_NAME, mt.CAP)
    # ---- the keyboard's signals and random voltage: two boxes in the jack band
    for t, a, b in (("SIGNALS FROM KEYBOARD", 2, 312), ("RANDOM VOLTAGE", 312, 480)):
        ink.spaced(t, a, b, BAND + 11, 11, upright=True, track=1.2)
        p.keep.append((a + 8, BAND + 3, b - 8, BAND + 19))
    ink.line(2, BAND + 21, 480, BAND + 21, 1.4)
    ink.line(312, BAND, 312, H - 2, 1.4)
    ink.line(480, BAND, 480, H - 2, 1.4)
    for key, t in (("key", "voltage"), ("pres", "pressure"), ("portain", "porta in"), ("porta", "porta out"), ("preset", "preset v.")):
        x, y = pl.DEST_AT[key] if key in pl.DEST_AT else pl.SRC_AT[key][-1]
        keep(p, t, x, y + 33, 12)
    p.toggle("rnd_trig", 340, 566, "white", [("keyboard", 0), ("pulser", 1), ("off", 2)], None)
    ink.caption("TRIGGER SOURCE", 396, 615, 13)
    # ---- envelope
    p.toggle("env_trig", 522, CY1, "orange", [("keyboard", 0), ("pulser", 1), ("sequencer", 2)], "TRIGGER SOURCE", title_y=TY1)
    p.toggle("env_mode", 736, CY1, "orange", [("sustained", 0), ("transient", 1), ("off", 2)], "MODE SELECT", title_y=TY1)
    p.lamp("lamp_env", 0, 0, [(890, CY1)], 2)
    for key, x, name in (("att", 540, "attack"), ("dur", 650, "duration"), ("dec", 760, "decay")):
        p.knob(key + "_cv", x, CY2, 46, "teal")
        for i in range(11):
            ink.dot(*mt.polar(x, CY2, 30, -150 + 30 * i), 1.5)
        p.slider(key, x, "orange", SL_TOP, SL_LEN)
        keep(p, name, x, SL_NAME, 14)
    ink.caption("C.V. AMOUNT", 650, TY2, mt.CAP)
    p.scales += [(595, TIMES), (705, TIMES)]
    # ---- pulser
    p.toggle("pul_trig", 968, CY1, "yellow", [("keyboard", 0), ("self", 1), ("sequencer", 2)], "TRIGGER", title_y=TY1)
    cx = 1128                                    # MODE: triggered, off, and "one" as on the instrument (a push, not a position)
    lever(p, "pul_mode", cx, CY1, "yellow", [0, 1])
    for k, t in enumerate(("triggered", "off", "one")):
        y = CY1 + 25 * (k - 1)
        tw = ink.width(t, 14)
        legend(p, t, cx + 24 + tw / 2, y)
        box = (cx - 22, y - 12 - (7 if k == 0 else 0), 112, 25 + (7 if k != 1 else 0))
        if k < 2:
            seg = {"text": t, "x": 46, "w": int(round(tw))}
            p.w.append({"kind": "row", "key": "pul_mode", "box": box, "bid": k, "n": 2, "pitch": 25, "above": 7 if k == 0 else 0, "seg": seg})
        else:
            p.w.append({"kind": "row", "key": "pul_one", "box": box, "bid": 1, "n": 1, "pitch": 25, "above": 0,
                        "seg": {"text": t, "x": 46, "w": int(round(tw))}})
    ink.caption("MODE", cx + 30, TY1, mt.CAP)
    p.lamp("lamp_pul", 0, 0, [(1250, CY1)], 2)
    p.knob("pul_sync", 1064, CY2 - 2, 52, "teal", None, strip="sync")
    for i in range(8):
        ink.dot(*mt.polar(1064, CY2 - 2, 31, mt.SYNC_ANGLES[i]), 1.7)
    p.holes.append({"kind": "lcd", "x": 1116, "y": CY2 - 13, "w": 58, "h": 22})
    p.w.append({"kind": "value", "key": "pul_sync", "box": (1116, CY2 - 13, 58, 22)})
    ink.caption("SYNC", 1110, TY2, mt.CAP)
    pair(p, "per_cv", "per", 1090, "yellow", "PERIOD", TIMES)
    # ---- modulation oscillator
    p.toggle("mod_kbd", 1326, CY1, "blue", [("in", 0), ("out", 1)], "KEYBOARD", lw=48, title_y=TY1)
    p.toggle("mod_wave", 1556, CY1, "blue", [("g:saw", 0), ("g:square", 1), ("g:tri", 2)], "WAVESHAPE", lw=60, title_y=TY1)
    p.toggle("mod_mode", 1366, CY2, "blue", [("balanced external", 0), ("a. m. oscillator", 1), ("f. m. oscillator", 2)], "MODULATION",
             title_y=TY2)
    p.knob("mod_fine", 1652, CY2 - 14, 50, "teal", None)
    ink.text("fine", 1652, CY2 + 28, 13)
    ink.text("tuning", 1652, CY2 + 44, 13)
    pair(p, "idx_cv", "idx", 1370, "blue", "INDEX", ["1.0", ".8", ".6", ".4", ".2", "0"])
    pair(p, "frq_cv", "frq", 1560, "blue", "FREQUENCY", ["50", "16", "5", "1.6", ".5", ".16"])
    # ---- complex oscillator
    p.toggle("cmp_kbd", 1776, CY1, "orange", [("in", 0), ("out", 1)], "KEYBOARD", lw=48, title_y=TY1)
    p.toggle("cmp_sign", 1776, CY2, "orange", [("–", 1), ("+", 0)], "sign", lw=48, title_y=TY2)
    p.knob("cmp_fine", 1912, CY2 - 14, 50, "red", None)
    ink.text("fine", 1912, CY2 + 28, 13)
    ink.text("tuning", 1912, CY2 + 44, 13)
    p.knob("waveshape", 2104, 134, 66, "red", None, ring=["", "2", "4", "6", "8", "10"])
    mt.glyph(ink, "sine", 2052, 180, 24, 12)
    p.toggle("wave_sel", 2080, CY2, "orange", [("g:spike", 0), ("g:square", 1), ("g:tri", 2)], "waveshape", lw=60, title_y=TY2)
    bend = [(2166, 174), (2165, 189), (2159, 201), (2149, 210)]
    ink.poly(bend, 1.6)
    ink.head(2144, 214, -1, 0.8, 8)
    pair(p, "pitch_cv", "pitch", 1830, "orange", "PITCH", ["1760", "880", "440", "220", "110", "55"])
    pair(p, "tim_cv", "tim", 2070, "orange", "TIMBRE", T6)
    # ---- dual lopass gate: the signal's way through it, drawn as on the instrument
    tx, ty, ya = 2440, 124, 163
    lever(p, "routing", tx, ty, "black", [0, 1, 2])
    legend(p, "from mod. osc.", 2316, ty - 13)
    ink.dashes([(2232, ty), (tx - 27, ty)])
    ink.head(tx - 22, ty, 1, 0)
    legend(p, "preamp", tx, 89)
    ink.dashes([(tx, 98), (tx, 100)])
    ink.head(tx, 106, 0, 1)
    legend(p, "series", tx + 48, 147)
    ink.dashes([(tx, ya), (tx, 150)])
    ink.head(tx, 144, 0, -1)
    choice(p, "routing", 0, 3, (2252, ty - 28, tx - 22 - 2252, 40), "from mod. osc.", 2316)
    choice(p, "routing", 1, 3, (tx - 36, 78, 72, 28), "preamp", tx)
    choice(p, "routing", 2, 3, (tx + 20, 133, 60, 28), "series", tx + 48)
    ink.dashes([(tx + 22, ty), (2762, ty), (2786, 134), (2820, 143), (2894, 147)])      # gate B on to channel B
    ink.head(2897, 147, 1, 0.05)
    ink.dashes([(2232, ya), (2752, ya), (2778, 170), (2796, 192), (2808, 200)])         # gate A on to channel A
    ink.head(2812, 203, 1, 0.8)
    for gx, gy, name in ((2316, ya, "A"), (2580, ty, "B")):
        tri = [(gx - 18, gy - 15), (gx + 20, gy), (gx - 18, gy + 15), (gx - 18, gy - 15)]
        ink.d.polygon([(x * mt.S, y * mt.S) for x, y in tri], fill=(206, 209, 214, 255))
        ink.poly(tri, 1.8)
        ink.text(name, gx - 6, gy + 1, 12)
    ink.caption("SIGNAL ROUTING", 2630, 180, mt.CAP)
    # one MODE SELECT legend between the two gates' switches, a pip on each side showing that gate's setting
    ga, gb, mid = 2258, 2530, 2394
    for key, x in (("g1_mode", ga), ("g2_mode", gb)):
        lever(p, key, x, CY2, "black", [0, 1, 2])
    for k, t in enumerate(("lowpass filter", "combination", "voltage controlled amp")):
        y = CY2 + 25 * (k - 1)
        legend(p, t, mid, y)
        tw = ink.width(t, 14)
        above, below = (7 if k == 0 else 0), (7 if k == 2 else 0)
        box_y, box_h = y - 12 - above, 25 + above + below
        choice(p, "g1_mode", k, 3, (ga - 24, box_y, mid - ga + 24, box_h), t, mid, pip=mid - tw / 2 - 10)
        choice(p, "g2_mode", k, 3, (mid, box_y, gb + 24 - mid, box_h), t, mid, pip=mid + tw / 2 + 10)
    ink.caption("MODE SELECT", mid, TY2, mt.CAP)
    ink.text("A", ga, TY2, 13)
    ink.text("B", gb, TY2, 13)
    ink.spaced("INVERTER", 2566, 2760, R1 + 13, 11, upright=True, track=1.4)
    p.keep.append((2610, R1 + 4, 2716, R1 + 22))
    ink.line(2636, 245, 2682, 245, 1.6)
    ink.head(2688, 245, 1, 0)
    keep(p, "in", 2610, 282, 13)
    keep(p, "out", 2710, 282, 13)
    pair(p, "g1_cv", "g1", 2390, "black", "LEVEL A", T6)
    pair(p, "g2_cv", "g2", 2580, "black", "LEVEL B", T6)
    # ---- output
    keep(p, "mod c.v. out", 2864, 105, 12)
    p.knob("chan_b", 2935, 146, 58, "teal", None, ring="dots")
    p.knob("chan_a", 2842, 220, 58, "teal", None, ring="dots")
    ink.text("channel B", 2940, 204, 13)
    ink.text("channel A", 2940, 230, 13)
    ink.poly([(2760, 279), (2856, 279), (2866, 276), (2886, 261), (2896, 258), (2998, 258)])
    p.knob("reverb", 2928, 322, 58, "teal", None, ring="dots")
    for k, t in enumerate(("REVER-", "BERATION", "LEVEL")):
        ink.text(t, 2822, 303 + 20 * k, mt.CAP, track=1.0)
    ink.poly([(2760, 372), (2856, 372), (2866, 375), (2886, 389), (2896, 392), (2998, 392)])
    vx, vy = 2880, 492
    p.knob("volume", vx, vy, 104, "red", None)
    for v in range(11):                                   # the output knob's numbers on bent leader lines
        if v == 5:
            continue
        a = -150 + 30 * v
        ex, ey = mt.polar(vx, vy, 69, a)
        side = -1 if v < 5 else 1
        ink.text(str(v), vx + side * 100, ey + 1, 14)
        ink.poly([(vx + side * 88, ey), (ex, ey), mt.polar(vx, vy, 57, a)], 1.5)
    ink.spaced("OUTPUT LEVEL", 2760, 3000, 601, mt.CAP + 1)
    # ---- ruled cells
    for y in (R1, R2):
        ink.line(2, y, 2220 if y == R1 else 2760, y, 1.4)
    ink.line(2220, R1, 2760, R1, 1.4)
    ink.line(2, BAND, 2760, BAND, 1.8)
    for x, a, b in ((196, y1, R1), (698, y1, R1), (1088, y1, R1), (1500, y1, R1), (1990, y1, R2), (2566, R1, R2)):
        ink.line(x, a, x, b, 1.4)
    ink.poly([(1594, R1), (1594, R2 - 18), (1591, R2 - 9), (1585, R2 - 3), (1576, R2)], 1.4)     # MODULATION's rounded cell
    scale_lines(p, 2752)
    # ---- the jacks
    for x, y, d, s, _ in pl.jacks():
        colour = "black" if d >= 0 else mt.SRC_COLOUR[SRCS[s][0]]
        p.holes.append({"kind": "bjack", "x": x, "y": y, "colour": colour if colour in pl.COLOURS else "black"})
        if s >= 0 and SRCS[s][0] in SOURCE_NAMES and (x, y) != pl.SRC_AT["pres"][-1]:
            keep(p, SOURCE_NAMES[SRCS[s][0]], x, y + 29.5, 12)
    for x in (14, 466, 1264, 1706, 2206, 2986):
        for y in (97, 612):
            if (x, y) == (1706, 612):       # a jack's name is there
                continue
            p.holes.append({"kind": "screw", "x": x, "y": y})
    return p


def check(p):
    edges = sorted(set(pl.VIEWS[1:] + [v + W for v in pl.VIEWS[:-1]]))
    for w in p.w:
        x, y, bw, bh = w["box"]
        for e in edges:
            assert x + bw <= e + 8 or x >= e - 8, ("widget on a view's edge", w["key"], w["box"], e)
        if w["kind"] not in ("toggle", "lamps", "value"):          # a control would take a jack's touches
            for jx, jy, *_ in pl.jacks():
                dx, dy = max(x - jx, 0, jx - (x + bw)), max(y - jy, 0, jy - (y + bh))
                assert dx * dx + dy * dy >= 14 * 14, ("control over a jack", w["key"], w["box"], (jx, jy))


def head_ink():
    ink = mt.Ink()
    mt.title(ink, 1268, 29, 30)
    ink.text("save", 884, 29, 12, "l")
    return ink


def cap(name, text, w, h, on, size=12, red=False):
    """A flat button in the panel's blue (red for what cannot be undone)."""
    f = "%s_%d.png" % (name, on)
    if not mt.have(f):
        tone = (176, 30, 34) if red else BLUE
        im = Image.new("RGBA", (w * 2, h * 2), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle([2, 2, w * 2 - 3, h * 2 - 3], 14, fill=tone + (255,) if on else (220, 223, 228, 255), outline=tone + (255,), width=3)
        d.text((w, h + 1), text, font=mt.font(size), fill=(255, 255, 255) if on else tone, anchor="mm")
        mt.save(im.resize((w, h), Image.LANCZOS), f)
    return f


def momentary(key, on, off, b, ind=None):
    return mt.entry(key, "Button", {"version": 2, "onImage": on, "offImage": off, "buttonId": 1, "numButtonsInGroup": 1,
                                    "handleName": "Data", "gestureBehaviour": "Hold"}, b, "ResetOnGestureEnd/" + P(key), ind=ind)


# ---- the bar: the whole panel in miniature, the part on screen framed; tap it, or step with the arrows
BAR_X, BAR_Y, BAR_W, BAR_H = 58, 4, 560, 48
SHORT = [["SEQUENCER"], ["ENVELOPE"], ["PULSER"], ["MOD", "OSC"], ["COMPLEX", "OSC"], ["GATE"], ["OUT"]]


def thumbnail():
    """The bar: the panel's sections by name, to scale."""
    ss = 4
    k = BAR_W / pl.PANEL_W
    im = Image.new("RGBA", (BAR_W * ss, BAR_H * ss), (214, 217, 222, 255))
    d = ImageDraw.Draw(im)
    f = mt.font(11.5 * ss / mt.S)
    for (_, a, b), lines in zip(pl.SECTIONS, SHORT):
        x0, x1 = a * k * ss, b * k * ss
        d.rectangle([x0, 0, x1 - 1, BAR_H * ss - 1], outline=BLUE + (255,), width=ss)
        for i, t in enumerate(lines):
            d.text(((x0 + x1) / 2, (BAR_H / 2 + (i - (len(lines) - 1) / 2) * 14) * ss), t, font=f, fill=BLUE, anchor="mm")
    return im.resize((BAR_W, BAR_H), Image.LANCZOS)


def bar(p, kids, hide):
    k = BAR_W / pl.PANEL_W
    kids.append(image("bar", mt.save(thumbnail(), "bar.png"), B(BAR_X, BAR_Y, BAR_W, BAR_H), hide))
    for v, ox in enumerate(pl.VIEWS):
        im = Image.new("RGBA", (BAR_W * 2, BAR_H * 2), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        x0, x1 = ox * k * 2, (ox + W) * k * 2
        d.rectangle([0, 0, x0, BAR_H * 2], fill=(20, 24, 40, 96))
        d.rectangle([x1, 0, BAR_W * 2, BAR_H * 2], fill=(20, 24, 40, 96))
        d.rounded_rectangle([x0 + 1, 1, x1 - 2, BAR_H * 2 - 2], 8, outline=(240, 132, 20, 255), width=6)
        kids.append(image("window %d" % v, mt.save(im.resize((BAR_W, BAR_H), Image.LANCZOS), "window_%d.png" % v),
                          B(BAR_X, BAR_Y, BAR_W, BAR_H), ["IndexedEnabling/%d/3/%s" % (v, P("view"))] + hide))
    edges = [0, int(940 * k), int(1900 * k), BAR_W]
    for v in range(3):
        w = edges[v + 1] - edges[v]
        clear = mt.save(mt.clear_image(w, BAR_H), "zone_%d.png" % v)
        kids.append(mt.button("view", v, clear, clear, B(BAR_X + edges[v], BAR_Y, w, BAR_H), 3, P("view"), hide))
    for key, text, x in (("view_prev", "<", 8), ("view_next", ">", 624)):
        kids.append(momentary(key, cap(key, text, 46, 48, 1, 22), cap(key, text, 46, 48, 0, 22), B(x, BAR_Y, 46, 48), hide))
    kids.append(mt.button("cables", 1, cap("patch", "PATCH MODE", 144, 44, 1, 14), cap("patch", "PATCH MODE", 144, 44, 0, 14),
                          B(682, 7, 144, 44), 1, P("cables"), hide))


# ---- plugs and patch mode
def tag_image(n, colour):
    f = "tag_%02d_%s.png" % (n, colour)
    ss, d0 = 4, pl.TAG_D
    im = mt.rendered("plug_" + colour).convert("RGBA").resize((d0 * ss, d0 * ss), Image.LANCZOS)
    d = ImageDraw.Draw(im)
    d.ellipse([c0 - 15 * ss for c0 in (d0 * ss / 2, d0 * ss / 2)] + [d0 * ss / 2 + 15 * ss] * 2, outline=CORD_RGB[colour] + (255,), width=4 * ss)
    c = d0 * ss / 2
    d.ellipse([c - 9.2 * ss, c - 9.2 * ss, c + 9.2 * ss, c + 9.2 * ss], fill=(250, 250, 246, 255), outline=(60, 62, 70, 255), width=ss)
    d.text((c, c), str(n), font=mt.font(12.5 * ss / mt.S), fill=(16, 18, 30), anchor="mm")
    return mt.save(im.resize((d0, d0), Image.LANCZOS), f)


def tags(kids, extra):
    page_box = B(0, 0, W, H)
    for n in range(pl.TAGS):
        for e in "ab":
            key = "%02d%s" % (n, e)
            for c, colour in enumerate(pl.COLOURS):
                f = "tag_%02d_%s.png" % (n + 1, colour)
                if not mt.have(f):
                    tag_image(n + 1, colour)
                kids.append(xypad("tag %s %d" % (key, c), P("tg%sx" % key), P("tg%sy" % key), f, page_box,
                                  ["IndexedEnabling/%d/%d/%s" % (c + 1, len(pl.COLOURS) + 1, P("tv" + key))] + extra))


def dim_image(p, v):
    """Patch mode's cover: dark, but for the jacks, their names and the section headings."""
    ox = pl.VIEWS[v]
    ss = 2
    a = Image.new("L", (W * ss, (H - HEAD) * ss), 168)
    d = ImageDraw.Draw(a)
    d.rectangle([0, 4 * ss, W * ss, 28 * ss], fill=40)
    for x0, y0, x1, y1 in p.keep:
        d.rounded_rectangle([(x0 - ox) * ss, (y0 - HEAD) * ss, (x1 - ox) * ss, (y1 - HEAD) * ss], 4 * ss, fill=0)
    for x, y, *_ in pl.jacks():
        cx, cy = (x - ox) * ss, (y - HEAD) * ss
        d.ellipse([cx - 24 * ss, cy - 24 * ss, cx + 24 * ss, cy + 24 * ss], fill=0)
    im = Image.new("RGBA", (W, H - HEAD), (8, 10, 18, 0))
    im.putalpha(a.resize((W, H - HEAD), Image.LANCZOS))
    return mt.save(im, "dim_%d.png" % v)


def ring_image(colour):
    """A dashed ring for a jack that can take the cord in hand, in the cord's colour with a dark edge so any colour shows."""
    f = "ring_%s.png" % colour
    if not mt.have(f):
        ss, d0 = 4, pl.RING_D
        im = Image.new("RGBA", (d0 * ss, d0 * ss), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        rgb = tuple(min(255, int(v * 1.15) + 25) for v in CORD_RGB[colour])
        for k in range(10):
            a = 36 * k
            d.arc([ss, ss, d0 * ss - ss, d0 * ss - ss], a - 2, a + 22, fill=(10, 12, 20, 230), width=6 * ss)
            d.arc([2 * ss, 2 * ss, d0 * ss - 2 * ss, d0 * ss - 2 * ss], a, a + 20, fill=rgb + (255,), width=4 * ss)
        mt.save(im.resize((d0, d0), Image.LANCZOS), f)
    return f


def hover_image():
    ss, d0 = 4, pl.PLUG_D
    im = Image.new("RGBA", (d0 * ss, d0 * ss), (0, 0, 0, 0))
    ImageDraw.Draw(im).ellipse([ss, ss, d0 * ss - ss, d0 * ss - ss], outline=(255, 214, 40, 255), width=4 * ss)
    return mt.save(im.resize((d0, d0), Image.LANCZOS), "hover.png")


def edge_image(side):
    """The strip at a side of the screen: hold the plug here and the panel scrolls."""
    w, h = 34, H - HEAD
    im = Image.new("RGBA", (w, h), (255, 206, 40, 92))
    d = ImageDraw.Draw(im)
    d.line([(w - 1, 0), (w - 1, h)] if side == "l" else [(0, 0), (0, h)], fill=(255, 190, 0, 255), width=3)
    k = 8 if side == "l" else -8
    for y in (h * 0.3, h * 0.5, h * 0.7):
        d.polygon([(17 + k, y - 15), (17 - k, y), (17 + k, y + 15)], fill=(255, 214, 40, 255), outline=(90, 60, 0, 255))
    return mt.save(im, "edge_%s.png" % side)


def badges(kids, hide):
    """The Q-Links' numbers (a colour a bank) and the corners of the section they are on: pucks the plugin places."""
    d0, ss = pl.BADGE_D, 4
    for i in range(16):
        f = "qbadge_%02d.png" % (i + 1)
        if not mt.have(f):
            col = ((255, 196, 40), (120, 214, 90), (90, 196, 255), (255, 140, 196))[i // 4]
            im = Image.new("RGBA", (d0 * ss, d0 * ss), (0, 0, 0, 0))
            d = ImageDraw.Draw(im)
            d.ellipse([ss, ss, d0 * ss - ss, d0 * ss - ss], fill=col + (255,), outline=(16, 18, 26, 255), width=2 * ss)
            d.text((d0 * ss / 2, d0 * ss / 2 + ss / 2), str(i + 1), font=mt.font(12.5 * ss / mt.S, True), fill=(10, 12, 20), anchor="mm")
            mt.save(im.resize((d0, d0), Image.LANCZOS), f)
        kids.append(xypad("q badge %d" % i, P("qb%02dx" % i), P("qb%02dy" % i), f, B(0, 0, W, H),
                          ["IndexedEnabling/1/2/" + P("qv%02d" % i)] + hide))
    for n in range(4):
        c = Image.new("RGBA", (26, 26), (0, 0, 0, 0))
        x, y = 23 if n & 1 else 2, 23 if n & 2 else 2
        ImageDraw.Draw(c).line((x, 13, x, y, 13, y), fill=(240, 140, 20, 255), width=4)
        mt.save(c, "qcorner_%d.png" % n)
        kids.append(xypad("q corner %d" % n, P("qc%dx" % n), P("qc%dy" % n), "qcorner_%d.png" % n, B(0, 0, W, H),
                          ["IndexedEnabling/1/2/" + P("qcv")] + hide))


def hints(kids, hide):
    for i in range(pl.RINGS):
        for c, colour in enumerate(pl.COLOURS):
            kids.append(xypad("ring %d %d" % (i, c), P("rg%02dx" % i), P("rg%02dy" % i), ring_image(colour), B(0, 0, W, H),
                              ["IndexedEnabling/%d/%d/%s" % (c + 1, len(pl.COLOURS) + 1, P("rv%02d" % i))] + hide))
    for side, x in (("l", 0), ("r", W - 34)):
        kids.append(image("edge " + side, edge_image(side), B(x, HEAD, 34, H - HEAD), ["IndexedEnabling/1/2/" + P("edge_" + side)] + hide))


def banner_image():
    im = Image.new("RGBA", (500 * 2, 26 * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, 999, 51], 24, fill=(20, 20, 24, 240), outline=(255, 170, 40, 255), width=4)
    d.text((500, 27), "PATCH MODE: CONTROLS LOCKED. TAP BARE PANEL TO PLAY", font=mt.font(11.5), fill=(255, 204, 120), anchor="mm")
    return mt.save(im.resize((500, 26), Image.LANCZOS), "locked.png")


# ---- SETTINGS: how patching behaves, and the preset list
def settings_tab():
    ink = mt.Ink()
    ink.text("SETTINGS", 28, 32, 24, "l")
    mt.title(ink, 1258, 32, 32)
    for x0, x1 in ((20, 604), (624, 1260)):
        ink.poly([(x0, 66), (x1, 66), (x1, 616), (x0, 616), (x0, 66)])
    for t, note, y in (("PATCHING", "drag a plug from jack to jack, or tap one and then the other", 96),
                       ("CABLE COLOURS", "by source follows the jack: sequencer blue, envelope orange ...", 218),
                       ("PATCH MODE", "the cables over the dimmed panel; the controls are locked", 340),
                       ("CABLES", "pulls every cable out", 462)):
        ink.text(t, 44, y, 15, "l")
        ink.text(note, 44, y + 22, 11, "l")
        if t != "CABLES":
            ink.line(40, y + 98, 584, y + 98, 1.2)
    ink.text("PRESETS", 644, 96, 15, "l")
    ink.line(640, 126, 1244, 126, 1.2)
    ink.im.save(os.path.join(mt.WORK, "ink_blank.png"))
    art = mt.save(mt.plate_art("blank", flat=1.0), "page_settings.png")
    hide = ["IndexedEnabling/0/2/%s" % P("kb_open")]
    kids = [image("bg", art, B(0, 0, W, H), None)]
    for y, key, names in ((132, "patching", ["DRAG AND TAP", "DRAG", "TAP"]), (254, "cable_col", ["BY SOURCE", "IN TURN", "MIXED"])):
        for i, t in enumerate(names):
            kids.append(mt.button(key, i, cap("%s%d" % (key, i), t, 172, 52, 1), cap("%s%d" % (key, i), t, 172, 52, 0),
                                  B(44 + 180 * i, y, 172, 52), 3, P(key), hide))
    kids.append(mt.button("cables", 1, cap("set_patch", "SHOW CABLES", 200, 52, 1), cap("set_patch", "SHOW CABLES", 200, 52, 0),
                          B(44, 376, 200, 52), 1, P("cables"), hide))
    kids.append(momentary("unpatch", cap("unpatch", "PULL ALL", 200, 52, 1, red=True), cap("unpatch", "PULL ALL", 200, 52, 0, red=True),
                          B(44, 502, 200, 52), hide))
    for i, t in enumerate(("USER", "FACTORY")):
        kids.append(mt.button("pr_bank", i, cap("bank%d" % i, t, 120, 40, 1), cap("bank%d" % i, t, 120, 40, 0),
                              B(756 + 128 * i, 76, 120, 40), 2, P("pr_bank"), hide))
    kids.append(mt.label(B(1020, 84, 224, 24), P("pr_info"), h=16.0, colour="ff1642b0", just="right verticallyCentred", ind=hide))
    pick = Image.new("RGBA", (616, 46), (22, 66, 176, 56))
    ImageDraw.Draw(pick).rounded_rectangle([0, 0, 615, 45], 7, outline=(22, 66, 176, 220), width=2)
    mt.save(pick, "row_pick.png")
    mt.save(mt.clear_image(616, 46), "row_none.png")
    for r in range(pl.ROWS):
        y = 134 + 49 * r
        kids.append(mt.label(B(658, y + 9, 580, 28), P("pr_row%d" % r), h=22.0, colour="ff10307a", just="left verticallyCentred", ind=hide))
        kids.append(mt.button("pr_sel", r + 1, "row_pick.png", "row_none.png", B(634, y, 616, 46), pl.ROWS + 1, P("pr_sel"), hide))
    for i, (key, t) in enumerate((("pr_prev", "< PAGE"), ("pr_next", "PAGE >"), ("pr_load", "LOAD"), ("pr_save", "SAVE"),
                                  ("pr_ren", "RENAME"), ("pr_del", "DELETE"))):
        red = key == "pr_del"
        kids.append(momentary(key, cap(key, t, 96, 56, 1, red=red), cap(key, t, 96, 56, 0, red=red), B(634 + 104 * i, 540, 96, 56), hide))
    mt.keyboard(kids)
    return {"version": 1, "tabName": "SETTINGS", "fnKeyIndex": 2, "fnKeySubIndex": 0,
            "componentDefinition": mt.component(kids, background=mt.bg("ffb4b8bc")), "qlinkBoundsData": []}


def cord_dot(colour, d=9):
    ss = 8
    im = Image.new("RGBA", (d * ss, d * ss), (0, 0, 0, 0))
    ImageDraw.Draw(im).ellipse((ss // 2, ss // 2, d * ss - ss // 2, d * ss - ss // 2), fill=CORD_RGB[colour] + (255,))
    return mt.save(im.resize((d, d), Image.LANCZOS), "cord_%s.png" % colour)


def plug_image(colour):
    name = "plug_%s.png" % colour
    if not mt.have(name):
        mt.save(mt.rendered("plug_" + colour), name)
    return name


def image(name, file, b, ind):
    return mt.entry(name, "Image", {"version": 2, "imageType": "Regular", "colour": "0", "image": file}, b, ind=ind)


def xypad(name, hx, hy, puck, b, ind):
    return mt.entry(name, "XYPad", {"version": 1, "xPositionHandle": hx, "yPositionHandle": hy, "image": puck}, b, ind=ind)


def panel_tab(p, art):
    hide = ["IndexedEnabling/0/2/%s" % P("kb_open")]
    seen = lambda v: "IndexedEnabling/%d/3/%s" % (v, P("view"))
    hk = head_ink().im.resize((W, H), Image.LANCZOS)
    kids = []
    for v, ox in enumerate(pl.VIEWS):
        page = art.crop((ox, 0, ox + W, H)).convert("RGBA")
        page.alpha_composite(hk)
        kids.append(image("view %d" % v, mt.save(page.convert("RGB"), "panel_%d.png" % v), B(0, 0, W, H), [seen(v)]))
    page_box = B(0, 0, W, H)
    dots = {c: cord_dot(c) for c in pl.COLOURS}
    per = pl.POOL // pl.CHUNKS
    # Playing: the numbered plugs and a waiting plug lie under the touch pad, and the controls over it.
    badges(kids, hide)
    tags(kids, hide)
    for c, col in enumerate(pl.COLOURS):
        kids.append(xypad("wait %d" % c, P("drag_x"), P("drag_y"), plug_image(col), page_box,
                          ["IndexedEnabling/%d/%d/%s" % (c + 1, len(pl.COLOURS) + 1, P("drag_col"))] + hide))
    mt.save(Image.new("RGBA", (6, 6), (255, 255, 255, 3)), "touch_puck.png")
    kids.append(xypad("touch", "ResetOnGestureEnd/" + P("tcx"), "ResetOnGestureEnd/" + P("tcy"), "touch_puck.png",
                      B(0, HEAD, W, H - HEAD), hide))
    # the controls, a copy for each position they are seen from
    for v, ox in enumerate(pl.VIEWS):
        here = []
        for w in p.w:
            x, y, bw, bh = w["box"]
            if x + bw / 2 < ox or x + bw / 2 >= ox + W:
                continue
            c = dict(w, box=(x - ox, y, bw, bh))
            if "at" in c:
                c["at"] = [(ax - ox, ay) for ax, ay in c["at"]]
            here.append(c)
        # lamp strips differ by position only in where they are drawn: a file each
        for c in here:
            if c["kind"] == "lamps":
                c["file"] = "%s_%d" % (c["key"], v)
        for e in mt.widget_entries(here, [seen(v)] + hide):
            e["componentData"]["name"] += " v%d" % v
            kids.append(e)
    # a section's title: a tap gives it the Q-Links
    for s, (_, a, b) in enumerate(pl.SECTIONS):
        for v, ox in enumerate(pl.VIEWS):
            x0, x1 = max(a - ox, 0), min(b - ox, W)
            if x1 - x0 < 60:
                continue
            f = "clear_%d.png" % (x1 - x0 - 8)
            mt.save(Image.new("RGBA", (x1 - x0 - 8, 26), (255, 255, 255, 3)), f)
            kids.append(mt.button("q section v%d" % v, s + 1, f, f, B(x0 + 4, HEAD, x1 - x0 - 8, 26), len(pl.SECTIONS) + 1,
                                  P("qfocus"), [seen(v)] + hide))
    # Over the controls: patch mode's dimming, the cords, the plugs again, the cord in hand, and a second touch pad on top of
    # them all, there only while cords are over the panel.
    on_top = ["IndexedEnabling/1/2/" + P("pview")]
    for v in range(3):
        kids.append(image("dim %d" % v, dim_image(p, v), B(0, HEAD, W, H - HEAD),
                          ["IndexedEnabling/1/2/" + P("cables"), seen(v)] + hide))
    for c, col in enumerate(pl.COLOURS):
        for i in range(pl.POOL):
            kids.append(xypad("cord %d %d" % (c, i), P("pb%d_%03dx" % (c, i)), P("pb%d_%03dy" % (c, i)), dots[col], page_box,
                              ["IndexedEnabling/1/2/" + P("pv%d_%d" % (c, i // per))] + hide))
    tags(kids, on_top + hide)
    for c, col in enumerate(pl.COLOURS):
        for i in range(pl.HELD):
            kids.append(xypad("held %d %d" % (c, i), P("hb%d_%02dx" % (c, i)), P("hb%d_%02dy" % (c, i)), dots[col], page_box,
                              ["IndexedEnabling/1/2/" + P("hv%d" % c)] + hide))
        kids.append(xypad("drag %d" % c, P("drag_x"), P("drag_y"), plug_image(col), page_box,
                          ["IndexedEnabling/%d/%d/%s" % (c + 1, len(pl.COLOURS) + 1, P("drag_col"))] + on_top + hide))
    hints(kids, hide)
    kids.append(xypad("hover", P("drag_x"), P("drag_y"), hover_image(), page_box, ["IndexedEnabling/1/2/" + P("hover")] + hide))
    kids.append(image("locked", banner_image(), B((W - 500) // 2, HEAD + 32, 500, 26), ["IndexedEnabling/1/2/" + P("cables")] + hide))
    kids.append(xypad("touch top", "ResetOnGestureEnd/" + P("tcx"), "ResetOnGestureEnd/" + P("tcy"), "touch_puck.png",
                      B(0, HEAD, W, H - HEAD), on_top + hide))
    bar(p, kids, hide)
    for st in (0, 1):
        if not mt.have("push_%d.png" % st):
            mt.save(mt.rendered("push_%d" % st), "push_%d.png" % st)
    kids.append(mt.button("fav_add", 1, "push_1.png", "push_0.png", B(838, 9, 40, 40), 1, P("fav_add"), None))
    mt.keyboard(kids)
    p.kids = kids
    return {"version": 1, "tabName": "PANEL", "fnKeyIndex": 0, "fnKeySubIndex": 0,
            "componentDefinition": mt.component(kids, background=mt.bg("ffb4b8bc")), "qlinkBoundsData": []}


def preview(p, art, demo):
    """Each position as it plays, and in patch mode, with a program's cords."""
    import math
    out = os.path.join(ROOT, "build", "skin-preview")
    os.makedirs(out, exist_ok=True)
    for v, ox in enumerate(pl.VIEWS):
        img = Image.open(os.path.join(mt.OUT, "panel_%d.png" % v)).convert("RGBA")
        controls = [k for k in p.kids if "IndexedEnabling/%d/3/%s" % (v, P("view")) in k["bounds"].get("additionalInvalidatingHandles", [])
                    and not k["componentData"]["name"].startswith(("dim", "window"))]
        for k in controls:
            cd, (x, y, w, hh) = k["componentData"], [int(n) for n in k["bounds"]["bounds"].split()]
            remap = k["handle remapping"]["map"]
            key = IDS[int(remap[0]["value"].split()[-1])] if remap else None
            val = mt.default01(key) if key else 0.0
            typ, data = cd["type"], cd["data"]
            if typ.startswith("ctl_"):
                sd = mt.DEFS[typ]["componentsData"][1]["componentData"]["data"]
                strip = Image.open(os.path.join(mt.OUT, sd["filmStrip"])).convert("RGBA")
                fr = int(round(val * (sd["numFrames"] - 1)))
                img.alpha_composite(strip.crop((0, fr * hh, w, fr * hh + hh)), (x, y))
            elif typ == "Button":
                n = max(data["numButtonsInGroup"], 2)
                on = int(round(val * (n - 1))) == data["buttonId"]
                img.alpha_composite(Image.open(os.path.join(mt.OUT, data["onImage" if on else "offImage"])).convert("RGBA"), (x, y))
            elif typ == "Image" and data.get("imageType") == "FilmStrip":
                im = Image.open(os.path.join(mt.OUT, data["image"])).convert("RGBA")
                fr = int(round(val * (data["numFrames"] - 1)))
                img.alpha_composite(im.crop((0, fr * hh, w, fr * hh + hh)), (x, y))

        def paste(name, x, y):
            im = Image.open(os.path.join(mt.OUT, name)).convert("RGBA")
            img.alpha_composite(im, (x, y))

        paste("bar.png", BAR_X, BAR_Y)
        paste("window_%d.png" % v, BAR_X, BAR_Y)
        for name, x, y in (("view_prev_0.png", 8, BAR_Y), ("view_next_0.png", 624, BAR_Y), ("patch_0.png", 682, 7), ("push_0.png", 838, 9)):
            paste(name, x, y)

        def plugs():
            stacked = {}
            for n, (dk, s, inst) in enumerate(demo, 1):
                for x, y in (pl.SRC_AT[s][inst], pl.DEST_AT[dk]):
                    if ox <= x < ox + W:
                        k = stacked.get((x, y), 0)
                        stacked[(x, y)] = k + 1
                        tag_image(n, pl.CORD[s])
                        t = Image.open(os.path.join(mt.OUT, "tag_%02d_%s.png" % (n, pl.CORD[s]))).convert("RGBA")
                        img.alpha_composite(t, (x - ox - 17 + 11 * k, y - 17 - 11 * k))

        plugs()
        img.convert("RGB").save(os.path.join(out, "panel2_%d.png" % v))
        held = img.copy()
        for x, y, dest, src, _ in pl.jacks():
            if ox <= x < ox + W and dest >= 0:
                ring = Image.open(os.path.join(mt.OUT, ring_image("orange"))).convert("RGBA")
                held.alpha_composite(ring, (x - ox - pl.RING_D // 2, y - pl.RING_D // 2))
        for side, x in (("l", 0), ("r", W - 34)):
            if (side == "l" and v > 0) or (side == "r" and v < 2):
                held.alpha_composite(Image.open(os.path.join(mt.OUT, "edge_%s.png" % side)).convert("RGBA"), (x, HEAD))
        held.convert("RGB").save(os.path.join(out, "panel2_%d_held.png" % v))
        paste("patch_1.png", 682, 7)
        paste("dim_%d.png" % v, 0, HEAD)
        d = ImageDraw.Draw(img)
        for dk, s, inst in demo:
            ax, ay = pl.SRC_AT[s][inst]
            bx, by = pl.DEST_AT[dk]
            ax, bx = ax - ox, bx - ox
            dist = math.hypot(bx - ax, by - ay)
            cx, cy = (ax + bx) / 2, max(HEAD + 8, (ay + by) / 2 - min(300, 0.22 * dist + 46))
            pts = [((1 - t) ** 2 * ax + 2 * (1 - t) * t * cx + t * t * bx, (1 - t) ** 2 * ay + 2 * (1 - t) * t * cy + t * t * by)
                   for t in (i / 160 for i in range(161))]
            d.line(pts, fill=CORD_RGB[pl.CORD[s]], width=9, joint="curve")
        plugs()
        paste("locked.png", (W - 500) // 2, HEAD + 32)
        img.convert("RGB").save(os.path.join(out, "panel2_%d_patch.png" % v))


def preview_settings(tab):
    out = os.path.join(ROOT, "build", "skin-preview")
    img = Image.open(os.path.join(mt.OUT, "page_settings.png")).convert("RGBA")
    d = ImageDraw.Draw(img)
    f = mt.font(11)
    row = 0
    for k in tab["componentDefinition"]["componentsData"][1:]:
        if "IndexedEnabling/1/2" in str(k["bounds"].get("additionalInvalidatingHandles", "")):
            continue
        cd, (x, y, w, h) = k["componentData"], [int(n) for n in k["bounds"]["bounds"].split()]
        if cd["type"] == "Button":
            data = cd["data"]
            key = IDS[int(k["handle remapping"]["map"][0]["value"].split()[-1])]
            on = (key in ("patching", "cable_col", "pr_bank") and data["buttonId"] == 0)
            img.alpha_composite(Image.open(os.path.join(mt.OUT, data["onImage" if on else "offImage"])).convert("RGBA"), (x, y))
        elif cd["type"] == "Label":
            d.text((x + 4, y + h / 2), ["3 saved    page 1 of 1", "Easel Voice", "Hollow Reed 2", "Krell"][row] if row < 4 else "",
                   font=f, fill=(16, 48, 122), anchor="lm")
            row += 1
    img.convert("RGB").save(os.path.join(out, "panel2_settings.png"))


def main():
    p = panel()
    check(p)
    # the plate is rendered in three overlapping 1280-wide pieces, cross-faded in the overlaps (parts there are in both)
    pieces = []
    for i in range(3):
        q = mt.Page("PANEL%d" % i, 0)
        x0 = PIECE_X[i]
        piece = Image.new("RGBA", (W * mt.S, H * mt.S), BLUE + (0,))
        part = p.ink.im.crop((x0 * mt.S, 0, min((x0 + W) * mt.S, p.ink.im.width), H * mt.S))
        piece.paste(part, (0, 0))
        q.ink.im = piece
        q.slots = [dict(s, x=s["x"] - x0) for s in p.slots if x0 - 60 <= s["x"] < x0 + W + 60]      # and the neighbours near the join,
        q.holes = [dict(h, x=h["x"] - x0) for h in p.holes if x0 - 60 <= h["x"] < x0 + W + 60]      # so their shadows carry across
        pieces.append(q)
    perform = mt.page_perform()
    perform.fn = 1
    os.makedirs(mt.RENDER, exist_ok=True)
    # the moving parts take the longest and rarely change: rendered when they are not there yet (or MODE=all)
    os.environ.setdefault("MODE", "pages" if os.path.exists(os.path.join(mt.RENDER, "knob_red_00.png")) else "all")
    mt.render(pieces + [perform])
    if os.path.isdir(mt.OUT):
        shutil.rmtree(mt.OUT)
    os.makedirs(mt.OUT)
    art = np.zeros((H, pl.PANEL_W, 3), np.float32)
    for i, x0 in enumerate(PIECE_X):
        piece = np.asarray(mt.plate_art("panel%d" % i, flat=1.0, printed=False), np.float32)
        w = min(W, pl.PANEL_W - x0)
        mix = np.ones(w, np.float32)
        if i:                                       # fade in over the piece before
            mid = (PIECE_X[i - 1] + W + x0) // 2 - x0
            mix = np.clip((np.arange(w) - (mid - 70)) / 140.0, 0.0, 1.0).astype(np.float32)
        art[:, x0:x0 + w] += (piece[:, :w] - art[:, x0:x0 + w]) * mix[None, :, None]
    art = Image.fromarray(np.clip(art, 0, 255).astype(np.uint8))
    # then one soft light across the whole panel, from above: brighter at the top, the same at every x so views still join
    ramp = np.interp(np.arange(H), [0, H * 0.28, H * 0.62, H], [1.07, 1.045, 0.975, 0.93])[:, None, None]
    plate = np.asarray(art, np.float32)
    art = Image.fromarray(np.clip(plate * ramp, 0, 255).astype(np.uint8)).convert("RGBA")
    art.alpha_composite(p.ink.im.resize((pl.PANEL_W, H), Image.LANCZOS))        # the printing, in one piece over the joins
    art = art.convert("RGB")
    tabs = [panel_tab(p, art), mt.tab(perform), settings_tab()]
    # PANEL: numbers 1-4 are bank A (the top row of knobs), 5-8 bank B, and so on
    maps = [{"Tab": 1, "SubTab": 1, "Bank Direction": "RowTopDown",
             "Q-Links": {"Q-Link %d" % (13 - 4 * (i // 4) + i % 4): IDS.index("q%02d" % (i + 1)) for i in range(16)}}]
    q = {"Q-Link %d" % n: -1 for n in range(1, 17)}
    for gi, keys in enumerate(perform.qrows):
        for i, key in enumerate(keys):
            q["Q-Link %d" % (13 - 4 * gi + i)] = IDS.index(key)
    maps.append({"Tab": 2, "SubTab": 1, "Bank Direction": "RowTopDown", "Q-Links": q})
    defs = [{"key": "knob overlay", "value": mt.overlay_def()}] + [{"key": k, "value": v} for k, v in mt.DEFS.items()]
    repl = [{"key": P(k), "value": v} for k, v in mt.CHOICES.items()]
    tui = {"pageData": {"version": 1, "componentDefinitions": {"version": 2, "importFiles": [], "localComponentDefinitions": defs},
                        "replacementStrings": repl, "info": {"version": 1, "type": "CompleteDescription"}, "tabs": tabs}}
    open(os.path.join(mt.OUT, "TUI.json"), "w").write(mt.dump(tui) + "\n")
    ql = {"version": 4, "info": {"version": 1, "type": "CompleteDescription"},
          "Screen Mode Q-Links": {"version": 4, "map": maps}, "Program Mode Q-Links": {"Q-Link %d" % n: -1 for n in range(1, 17)}}
    open(os.path.join(mt.OUT, "Q-Links.json"), "w").write(mt.dump(ql) + "\n")
    names = [f.lower() for f in os.listdir(mt.OUT)]
    assert len(names) == len(set(names)), "file names clash on a case-insensitive drive"
    if "--preview" in sys.argv:
        from factory import BANK, full
        demo = []
        for key, v in full(*next((b[2], b[3]) for b in BANK if b[1] == "FIG21 Auto Easel")).items():
            if key.startswith("pin_") and v == "On":
                d, s = key[4:].split("_")
                demo.append((d, s, pl.nearest_instance(d, s) - 1))
        preview(p, art, demo)
        preview_settings(tabs[2])
    print("wrote %s: %d files, %d widgets on the panel, %d KB" % (mt.OUT, len(names), len(p.kids),
                                                              sum(os.path.getsize(os.path.join(mt.OUT, f)) for f in os.listdir(mt.OUT)) // 1024))


main()
