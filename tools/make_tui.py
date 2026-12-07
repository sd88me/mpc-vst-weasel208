#!/usr/bin/env python3
"""Weasel-208's native MPC skin: skins/TUI.json + skins/Q-Links.json + the PNGs they use.

The 208's panel is 2.4 times as wide as it is tall; the MPC's page is not, so its sections are regrouped onto four pages that keep
the panel's order and look (brushed aluminium, blue printing, the paired processing / offset sliders, coloured toggles):
    SOUND    modulation oscillator, complex oscillator, dual lopass gate, output
    TIME     sequential voltage source, envelope generator, pulser, random voltage
    PATCH    the banana patch field as a matrix (rows: where a plug goes in; columns: outputs), the amounts beside it
    PERFORM  the 218 keyboard's part: portamento, shift, preset voltages and pads, and the MPC's own settings
Every header has the program board, the title and PRESET SAVE / DELETE; SAVE shows a drawn naming keyboard.

As Jupe-6: this script draws each page's printing at 2x and writes build/skin/layout.json; tools/blender/wz_panel.py renders the
plates and parts; this script then assembles film strips and TUI.json. Renders are cached (RENDER=1 renders again).
    python3 tools/make_tui.py [--preview]     # --preview writes build/skin-preview/*.png
"""
import json, math, os, shutil, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from params import BY_ID, DESTS, IDS, KB_CHARS, ROOT, SRCS

OUT = os.path.join(ROOT, "skins")
WORK = os.path.join(ROOT, "build", "skin")
RENDER = os.path.join(WORK, "render")
PREVIEW = os.path.join(ROOT, "build", "skin-preview")
FONTS = os.path.join(ROOT, "tools", "fonts")
W, H, S = 1280, 628, 2
ITALIC = os.path.join(FONTS, "LiberationSans-BoldItalic.ttf")
BLUE = (22, 66, 176)
LABEL_FONT = "Titillium Web"
GESTURE = "Instant"

CAP_BOX = (36, 52)
SL_W = 56
TOGGLE_BOX = (40, 64)           # as rendered; drawn TOGGLE_SCALE larger
TOGGLE_SCALE = 1.2
TBOX = (48, 76)
PAD = (96, 88)
KNOB_ANGLES = [-150 + 300 * i / 63 for i in range(64)]
SYNC_ANGLES = [-140 + 40 * i for i in range(8)]
SRC_COLOUR = {"seq": "blue", "env": "orange", "pulser": "yellow", "rnd1": "white", "rnd2": "white", "rnd3": "white", "rnd4": "white",
              "pres": "violet", "key": "black", "porta": "grey", "preset": "red", "inv": "black", "modcv": "black"}
CHOICES = {p["id"]: p["choices"] for p in BY_ID.values() if p["kind"] == "choice"}


def P(key):
    return "Parameter %d" % IDS.index(key)


def default01(key):
    p = BY_ID[key]
    if p["kind"] == "choice":
        return p["default"] / max(1, len(p["choices"]) - 1)
    if p["kind"] == "float":
        return (p["default"] - p["lo"]) / (p["hi"] - p["lo"])
    return 0.0


# ---- printing (2x) -----------------------------------------------------------------------------------------------------
_fonts = {}


def font(px):
    px = int(round(px * S))
    if px not in _fonts:
        _fonts[px] = ImageFont.truetype(ITALIC, px)
    return _fonts[px]


class Ink:
    def __init__(self, width=W):
        self.im = Image.new("RGBA", (width * S, H * S), BLUE + (0,))
        self.d = ImageDraw.Draw(self.im)

    def width(self, s, size):
        return font(size).getlength(s) / S

    def text(self, s, x, y, size, align="c", colour=BLUE):
        self.d.text((x * S, y * S), s, font=font(size), fill=colour, anchor={"c": "mm", "l": "lm", "r": "rm"}[align])
        return self.width(s, size)

    def spaced(self, words, x0, x1, y, size):
        """The panel's section titles: capitals, the words set wide apart across the section."""
        words = words.split()
        total = sum(self.width(w, size) for w in words)
        gap = min(size * 1.4, (x1 - x0 - 14 - total) / max(1, len(words) - 1)) if len(words) > 1 else 0
        if len(words) > 1:
            gap = max(gap, size * 0.45)
        while total + gap * (len(words) - 1) > x1 - x0 - 10 and size > 8:
            size -= 0.5
            total = sum(self.width(w, size) for w in words)
            gap = max(min(gap, size * 0.45), size * 0.35) if len(words) > 1 else 0
        x = (x0 + x1) / 2 - (total + gap * (len(words) - 1)) / 2
        for w in words:
            x += self.text(w, x, y, size, "l") + gap

    def line(self, x0, y0, x1, y1, w=1.8, colour=BLUE):
        self.d.line([(x0 * S, y0 * S), (x1 * S, y1 * S)], fill=colour, width=max(1, int(round(w * S))))

    def poly(self, pts, w=1.8, colour=BLUE):
        self.d.line([(x * S, y * S) for x, y in pts], fill=colour, width=max(1, int(round(w * S))), joint="curve")

    def dot(self, x, y, r, colour=BLUE):
        self.d.ellipse([(x - r) * S, (y - r) * S, (x + r) * S, (y + r) * S], fill=colour)

    def arrow(self, x, y, up=True):
        s = -1 if up else 1
        self.d.polygon([((x - 4) * S, (y - 3 * s) * S), ((x + 4) * S, (y - 3 * s) * S), (x * S, (y + 5 * s) * S)], fill=BLUE)

    def brand(self, cx, cy, h, file="mark-large-cream.svg"):
        import cairosvg, io
        png = cairosvg.svg2png(url=os.path.join(ROOT, "tools", "brand", file), output_height=int(h * S * 2))
        a = Image.open(io.BytesIO(png)).convert("RGBA").getchannel("A")
        a = a.resize((max(1, a.width // 2), int(h * S)), Image.LANCZOS)
        im = Image.new("RGBA", a.size, BLUE + (255,))
        im.putalpha(a)
        self.im.alpha_composite(im, (int(cx * S - im.width / 2), int(cy * S - im.height / 2)))


def title(ink, right, cy, size=32):
    """The name, then the SD88ME mark, a thin divider and Weasel-208's sigil, ending at `right`."""
    ink.brand(right - 17, cy, size, "sigil-weasel-208-cream.svg")
    ink.line(right - 41, cy - size * 0.45, right - 41, cy + size * 0.45, 1.4)
    ink.brand(right - 65, cy, size * 0.94)
    ink.text("Weasel-208", right - 92, cy, size, "r")


def glyph(ink, kind, cx, cy, w=46, h=11, lw=1.9):
    x0, y0, y1 = cx - w / 2, cy - h / 2, cy + h / 2
    n = 3
    q = w / n
    if kind == "saw":
        pts = [(x0, y1)]
        for i in range(n):
            pts += [(x0 + q * (i + 1), y0), (x0 + q * (i + 1), y1)]
    elif kind == "square":
        pts = [(x0, y1)]
        for i in range(n):
            pts += [(x0 + q * i, y0), (x0 + q * i + q / 2, y0), (x0 + q * i + q / 2, y1), (x0 + q * (i + 1), y1)]
    elif kind == "tri":
        pts = [(x0, y1)]
        for i in range(n):
            pts += [(x0 + q * i + q / 2, y0), (x0 + q * (i + 1), y1)]
    elif kind == "spike":
        ink.line(x0, y1, x0 + w, y1, lw)
        for i in range(n + 1):
            ink.line(x0 + q * i, y1, x0 + q * i, y0, lw)
        return
    elif kind == "sine":
        pts = [(x0 + w * i / 24, cy - h / 2 * math.sin(2 * math.pi * i / 24)) for i in range(25)]
    ink.poly(pts, lw)


def polar(cx, cy, r, deg):
    a = math.radians(deg)
    return cx + r * math.sin(a), cy - r * math.cos(a)


# ---- a page ------------------------------------------------------------------------------------------------------------
class Page:
    def __init__(self, name, fn, width=W):
        self.name, self.fn = name, fn
        self.ink = Ink(width)
        self.slots, self.holes, self.w, self.qrows, self.extent = [], [], [], [], {}

    def ext(self, key, box):
        e = self.extent.get(key)
        self.extent[key] = box if not e else (min(e[0], box[0]), min(e[1], box[1]), max(e[2], box[2]), max(e[3], box[3]))

    def sections(self, spans, y0=60, y1=84, bottom=H - 6):
        x0, x1 = spans[0][1], spans[-1][2]
        self.ink.line(x0, y0, x1, y0)
        self.ink.line(x0, y1, x1, y1)
        self.ink.line(x0, bottom, x1, bottom)
        for t, a, b in spans:
            self.ink.spaced(t, a, b, (y0 + y1) / 2 + 1, 13)
            self.ink.line(a, y0, a, bottom)
        self.ink.line(x1, y0, x1, bottom)

    # -- sliders
    def slider(self, key, cx, colour, top, length):
        self.slots.append({"x": cx, "y0": top - 16, "y1": top + length + 16, "w": 11})
        box = (cx - SL_W // 2, top - CAP_BOX[1] // 2, SL_W, length + CAP_BOX[1])
        self.w.append({"kind": "slider", "key": key, "box": box, "len": length, "colour": colour})
        self.ext(key, (cx - 27, top - 22, cx + 27, top + length + 24))

    def scale(self, x0, x1, top, length, labels, cx=None):
        """The printed scale between two slots: 11 lines, six of them labelled (top to bottom)."""
        cx = (x0 + x1) / 2 if cx is None else cx
        for i in range(11):
            y = top + length * i / 10
            if i % 2 == 0:
                t = labels[i // 2]
                tw = self.ink.width(t, 11)
                self.ink.text(t, cx, y + 1, 11)
                self.ink.line(x0, y, cx - tw / 2 - 4, y, 1.4)
                self.ink.line(cx + tw / 2 + 4, y, x1, y, 1.4)
            else:
                self.ink.line(x0, y, x1, y, 1.0)

    def pair(self, cv_key, key, cx, colour, name, labels, top=374, length=182):
        """A voltage-controlled parameter: processing slider (left, with the patch arrow), offset slider (right)."""
        self.slider(cv_key, cx - 42, colour, top, length)
        self.slider(key, cx + 42, colour, top, length)
        self.scale(cx - 33, cx + 33, top, length, labels)
        self.ink.arrow(cx - 42, top + length + 31)
        self.ink.line(cx - 42, top + length + 34, cx - 42, top + length + 46)
        self.ink.text(name, cx + 14, top + length + 42, 14)

    # -- knobs
    def knob(self, key, cx, cy, d, colour, name=None, ring=None, strip=None, value=False, name_dy=None):
        r = d / 2
        if ring == "dots":
            for i in range(11):
                self.ink.dot(*polar(cx, cy, r + 8, -150 + 30 * i), 2.0)
        elif ring:
            for i, t in enumerate(ring):
                a = -150 + 300 * i / (len(ring) - 1)
                self.ink.line(*polar(cx, cy, r + 3, a), *polar(cx, cy, r + 10, a), 1.6)
                if t:
                    self.ink.text(t, *polar(cx, cy, r + 20, a), 12)
        if name:
            self.ink.text(name, cx, cy + (name_dy or r + 22), 12)
        box = (int(cx - r) - 2, int(cy - r) - 2, d + 4, d + 4)
        self.w.append({"kind": "knob", "key": key, "box": box, "colour": colour, "strip": strip})
        self.ext(key, (cx - r - 6, cy - r - 6, cx + r + 6, cy + (name_dy or r + 22) + 8 if name else cy + r + 6))
        if value:
            vb = (int(cx - 30), int(cy + r + 34), 60, 22)
            self.holes.append({"kind": "lcd", "x": vb[0], "y": vb[1], "w": vb[2], "h": vb[3]})
            self.w.append({"kind": "value", "key": key, "box": vb})
            self.ext(key, (vb[0], vb[1], vb[0] + vb[2], vb[1] + vb[3]))

    # -- toggles
    def toggle(self, key, cx, cy, colour, rows, title=None, lw=None, title_y=None, size=13):
        """A bat toggle with its positions printed beside it, top to bottom. Three positions: each row (toggle and legend) is a
        tap target. Two positions: the whole switch is one target that flips. rows: (legend or "g:<glyph>", value)."""
        n = len(rows)
        pitch = 36 if n == 3 else 40
        lw = lw or max(48 if t.startswith("g:") else self.ink.width(t, size) for t, _ in rows) + 8
        ys = [cy + pitch * (i - (n - 1) / 2) for i in range(n)]
        order = [None] * n
        for i, (t, v) in enumerate(rows):
            y = ys[i]
            if t.startswith("g:"):
                glyph(self.ink, t[2:], cx + 25 + lw / 2, y)
            else:
                self.ink.text(t, cx + 28, y + 1, size, "l")
            order[v] = 0 if i == 0 else 2 if i == n - 1 else 1
        full = (int(cx - 24), int(ys[0] - pitch / 2), int(52 + lw), int(pitch * n))
        if n == 2:
            values = [v for _, v in rows]
            self.w.append({"kind": "flip", "key": key, "box": full, "rows": [values.index(0), values.index(1)], "pitch": pitch})
        else:
            for i, (_, v) in enumerate(rows):
                self.w.append({"kind": "row", "key": key, "box": (full[0], int(ys[i] - pitch / 2), full[2], pitch), "bid": v, "n": n})
        self.w.append({"kind": "toggle", "key": key, "box": (cx - TBOX[0] // 2, int(cy - TBOX[1] / 2), *TBOX), "colour": colour,
                       "frames": order})
        if title:
            self.ink.text(title, cx - 18, title_y or ys[-1] + pitch / 2 + 11, 12.5, "l")
        self.ext(key, (full[0], full[1], full[0] + full[2], (title_y or ys[-1] + pitch / 2 + 11) + 8))

    def switch(self, key, cx, cy, colour, caption=None):
        """A two-position toggle that flips when tapped (up = on)."""
        self.w.append({"kind": "switch", "key": key, "box": (cx - 32, cy - 44, 64, 88), "colour": colour})
        if caption:
            self.ink.text(caption, cx - 28, cy - 16, 14)
        self.ext(key, (cx - 32, cy - 44, cx + 32, cy + 44))

    def push(self, key, cx, cy, caption=None, cap_pos="right"):
        self.w.append({"kind": "push", "key": key, "box": (cx - 20, cy - 20, 40, 40)})
        if caption:
            if cap_pos == "right":
                self.ink.text(caption, cx + 22, cy + 1, 12, "l")
            else:
                self.ink.text(caption, cx, cy + 29, 12)
        self.ext(key, (cx - 22, cy - 22, cx + 22, cy + 36))

    def lamp(self, key, x, y, positions, frames):
        """Lamps as one picture strip on a read-only parameter: frame f lights lamp f (or, with two frames, all of them)."""
        xs = [px for px, _ in positions]
        ys = [py for _, py in positions]
        box = (min(xs) - 10, min(ys) - 10, max(xs) - min(xs) + 20, max(ys) - min(ys) + 20)
        self.w.append({"kind": "lamps", "key": key, "box": box, "at": positions, "frames": frames})


def header(p):
    ink = p.ink
    for x in (12, 1268):
        p.holes.append({"kind": "screw", "x": x, "y": 14})
    ink.text("PROGRAM", 28, 22, 13, "l")
    ink.text("BOARD", 28, 40, 13, "l")
    p.holes.append({"kind": "edge", "x": 108, "y": 16, "w": 318, "h": 32})
    ink.spaced("STORED PROGRAM SOUND SOURCE", 438, 730, 22, 14)
    ink.spaced("MODEL 208", 438, 730, 43, 14)
    p.push("fav_add", 776, 31, "save")
    p.push("fav_del", 862, 31, "delete")
    title(ink, 1262, 31, 34)


T6 = ["10", "8", "6", "4", "2", "0"]
TIMES = [".002", ".02", ".2", "1", "3", "10"]


def page_sound():
    p = Page("SOUND", 0)
    header(p)
    ink = p.ink
    p.sections([("MODULATION OSCILLATOR", 8, 346), ("COMPLEX OSCILLATOR", 346, 744), ("DUAL LOPASS GATE", 744, 1062), ("OUTPUT SECTION", 1062, 1272)])
    # modulation oscillator
    p.toggle("mod_kbd", 40, 142, "blue", [("in", 0), ("out", 1)], "KEYBOARD", title_y=206)
    p.toggle("mod_wave", 150, 144, "blue", [("g:saw", 0), ("g:square", 1), ("g:tri", 2)], "WAVESHAPE", title_y=206)
    p.knob("mod_fine", 298, 140, 56, "teal", "fine tuning")
    p.toggle("mod_mode", 40, 270, "blue", [("balanced external", 0), ("a. m. oscillator", 1), ("f. m. oscillator", 2)], "MODULATION",
             lw=160, title_y=334)
    p.pair("idx_cv", "idx", 96, "blue", "INDEX", ["1.0", ".8", ".6", ".4", ".2", "0"])
    p.pair("frq_cv", "frq", 258, "blue", "FREQUENCY", ["50", "16", "5", "1.6", ".5", ".16"])
    # complex oscillator
    p.toggle("cmp_kbd", 376, 142, "orange", [("in", 0), ("out", 1)], "KEYBOARD", title_y=206)
    p.toggle("cmp_sign", 376, 266, "orange", [("\u2013", 1), ("+", 0)], "sign", lw=34, title_y=332)
    p.knob("cmp_fine", 482, 268, 56, "red", "fine tuning")
    p.knob("waveshape", 566, 154, 72, "red", None, ring=["", "2", "4", "6", "8", "10"])
    glyph(ink, "sine", 520, 204, 22, 12)
    ink.text("waveshape", 568, 226, 12.5)
    p.toggle("wave_sel", 660, 156, "orange", [("g:spike", 0), ("g:square", 1), ("g:tri", 2)], None)
    p.pair("pitch_cv", "pitch", 444, "orange", "PITCH", ["1760", "880", "440", "220", "110", "55"])
    p.pair("tim_cv", "tim", 646, "orange", "TIMBRE", T6)
    # dual lopass gate
    ink.text("SIGNAL ROUTING", 758, 142, 12.5, "l")
    ink.line(758, 154, 866, 154, 1.4)
    p.toggle("routing", 904, 142, "black", [("from mod. osc.", 0), ("preamp", 1), ("series", 2)], None, lw=114)
    ink.text("gate A", 756, 208, 12.5, "l")
    ink.text("gate B", 908, 208, 12.5, "l")
    p.toggle("g1_mode", 774, 270, "black", [("lowpass", 0), ("combination", 1), ("v. c. amp", 2)], None, lw=94, size=12)
    p.toggle("g2_mode", 928, 270, "black", [("lowpass", 0), ("combination", 1), ("v. c. amp", 2)], None, lw=94, size=12)
    ink.text("MODE SELECT", 903, 336, 12.5)
    p.pair("g1_cv", "g1", 822, "black", "LEVEL A", T6)
    p.pair("g2_cv", "g2", 984, "black", "LEVEL B", T6)
    # output
    p.knob("chan_a", 1117, 136, 60, "teal", "channel A", ring="dots")
    p.knob("chan_b", 1218, 136, 60, "teal", "channel B", ring="dots")
    p.knob("reverb", 1117, 258, 60, "teal", "reverberation", ring="dots")
    p.toggle("stereo", 1200, 258, "black", [("mono", 0), ("A | B", 1)], None, lw=40)
    ink.line(1062, 322, 1272, 322)
    p.knob("volume", 1167, 440, 112, "red", None, ring=[str(i) for i in range(11)])
    ink.spaced("OUTPUT LEVEL", 1062, 1272, 572, 14)
    p.qrows = [["idx_cv", "idx", "frq_cv", "frq"], ["pitch", "tim_cv", "tim", "waveshape"], ["g1_cv", "g1", "g2_cv", "g2"],
               ["chan_a", "chan_b", "reverb", "volume"]]
    return p


def page_time():
    p = Page("TIME", 1)
    header(p)
    ink = p.ink
    p.sections([("SEQUENTIAL VOLTAGE SOURCE", 8, 492), ("ENVELOPE GENERATOR", 492, 848), ("PULSER", 848, 1138), ("RANDOM VOLTAGE", 1138, 1272)])
    # sequencer
    p.toggle("seq_trig", 44, 144, "blue", [("keyboard", 0), ("pulser", 1), ("off", 2)], "TRIGGER SOURCE")
    p.toggle("stages", 230, 144, "blue", [("3", 0), ("4", 1), ("5", 2)], "STAGES", lw=52)
    xs = [78 + 90 * i for i in range(5)]
    p.lamp("lamp_seq", 0, 0, [(x, 224) for x in xs], 5)
    for i, x in enumerate(xs):
        p.switch("seq_p%d" % (i + 1), x + 6, 274, "blue", str(i + 1))
        p.slider("seq_v%d" % (i + 1), x, "blue", 374, 182)
        if i:
            for k in range(11):
                ink.line(x - 62, 374 + 18.2 * k, x - 28, 374 + 18.2 * k, 1.4 if k % 2 == 0 else 1.0)
    for k, t in enumerate(T6):
        ink.text(t, 30, 374 + 36.4 * k + 1, 12)
    ink.line(8, 340, 492, 340)
    ink.text("PULSE SEQUENCE", 250, 328, 12.5)
    ink.spaced("OUTPUT VOLTAGE LEVELS", 40, 460, 596, 14)
    # envelope
    p.toggle("env_trig", 520, 144, "orange", [("keyboard", 0), ("pulser", 1), ("sequencer", 2)], "TRIGGER SOURCE")
    p.toggle("env_mode", 696, 144, "orange", [("sustained", 0), ("transient", 1), ("off", 2)], "MODE SELECT")
    p.lamp("lamp_env", 0, 0, [(670, 270)], 2)
    for key, x in (("att", 566), ("dur", 670), ("dec", 774)):
        p.slider(key, x, "orange", 374, 182)
    p.scale(576, 660, 374, 182, TIMES)
    p.scale(680, 764, 374, 182, TIMES)
    for t, x in (("attack", 566), ("duration", 670), ("decay", 774)):
        ink.text(t, x, 596, 13)
    ink.line(492, 340, 848, 340)
    # pulser
    p.toggle("pul_trig", 874, 144, "yellow", [("keyboard", 0), ("self", 1), ("sequencer", 2)], "TRIGGER")
    p.toggle("pul_mode", 1030, 134, "yellow", [("triggered", 0), ("off", 1)], None)
    p.push("pul_one", 1030, 208, "one")
    p.knob("pul_sync", 902, 278, 56, "teal", None, ring=None, strip="sync", value=False)
    for i, t in enumerate(["free", "1/1", "1/2", "1/4", "1/8", "1/8T", "1/16", "1/32"]):
        ink.dot(*polar(902, 278, 33, SYNC_ANGLES[i]), 1.7)
    ink.text("SYNC", 954, 278, 12.5, "l")
    p.holes.append({"kind": "lcd", "x": 1000, "y": 267, "w": 58, "h": 22})
    p.w.append({"kind": "value", "key": "pul_sync", "box": (1000, 267, 58, 22)})
    p.ext("pul_sync", (870, 246, 1062, 310))
    p.lamp("lamp_pul", 0, 0, [(1100, 278)], 2)
    p.pair("per_cv", "per", 993, "yellow", "PERIOD", TIMES)
    ink.line(848, 340, 1138, 340)
    # random
    p.toggle("rnd_trig", 1165, 144, "white", [("keyboard", 0), ("pulser", 1), ("off", 2)], None)
    ink.text("TRIGGER SOURCE", 1205, 212, 11.5)
    ink.line(1138, 232, 1272, 232)
    p.qrows = [["seq_v1", "seq_v2", "seq_v3", "seq_v4"], ["seq_v5", "att", "dur", "dec"], ["per_cv", "per"]]
    return p


AMOUNT = {"period": "per_cv", "index": "idx_cv", "freq": "frq_cv", "pitch": "pitch_cv", "timbre": "tim_cv", "levela": "g1_cv",
          "levelb": "g2_cv", "attack": "att_cv", "duration": "dur_cv", "decay": "dec_cv"}
ROW_NAMES = {"period": "PERIOD", "index": "INDEX", "freq": "FREQUENCY", "pitch": "PITCH", "timbre": "TIMBRE", "levela": "LEVEL A",
             "levelb": "LEVEL B", "attack": "attack", "duration": "duration", "decay": "decay", "invin": "inverter in", "portain": "portamento in"}
COL_NAMES = {"seq": "seq", "env": "env", "pulser": "pulser", "rnd1": "rand 1", "rnd2": "rand 2", "rnd3": "rand 3", "rnd4": "rand 4",
             "pres": "pressure", "key": "key v.", "porta": "porta", "preset": "preset v.", "inv": "inverter", "modcv": "mod c.v."}
INK_OF = {"blue": (22, 66, 176), "orange": (226, 96, 20), "yellow": (214, 166, 0), "white": (244, 242, 232), "violet": (112, 70, 168),
          "black": (24, 24, 28), "grey": (112, 116, 122), "red": (190, 28, 32)}
PIN_X0, PIN_DX, PIN_Y0, PIN_DY = 196, 70, 130, 41


def page_patch():
    p = Page("PATCH", 2)
    header(p)
    ink = p.ink
    ink.line(8, 60, 1272, 60)
    ink.line(8, 108, 1272, 108)
    ink.line(8, H - 6, 1272, H - 6)
    for x in (8, 158, 1094, 1272):
        ink.line(x, 60, x, H - 6)
    ink.text("TO ↓   FROM →", 83, 85, 12.5)
    for i, (s, _) in enumerate(SRCS):
        x = PIN_X0 + PIN_DX * i
        ink.text(COL_NAMES[s], x, 74, 11.5)
        ink.dot(x, 94, 8.5)
        ink.dot(x, 94, 7, INK_OF[SRC_COLOUR[s]])
    ink.spaced("AMOUNT", 1096, 1272, 85, 13)
    for r, (d, _) in enumerate(DESTS):
        y = PIN_Y0 + PIN_DY * r
        ink.text(ROW_NAMES[d], 148, y + 1, 12.5, "r")
        if r:
            ink.line(8, y - PIN_DY / 2, 1272, y - PIN_DY / 2, 2.2 if d in ("attack", "invin") else 0.8)
        for i, (s, _) in enumerate(SRCS):
            x = PIN_X0 + PIN_DX * i
            key = "pin_%s_%s" % (d, s)
            p.w.append({"kind": "pin", "key": key, "box": (x - PIN_DX // 2, y - 20, PIN_DX, 40), "colour": SRC_COLOUR[s]})
        if d in AMOUNT:
            key = AMOUNT[d]
            p.w.append({"kind": "bar", "key": key, "box": (1100, y - 19, 124, 38)})
            p.holes.append({"kind": "lcd", "x": 1229, "y": y - 11, "w": 36, "h": 22})
            p.w.append({"kind": "value", "key": key, "box": (1229, y - 11, 36, 22)})
            p.ext(key, (1100, y - 19, 1265, y + 19))
    p.qrows = [["per_cv", "idx_cv", "frq_cv", "pitch_cv"], ["tim_cv", "g1_cv", "g2_cv"], ["att_cv", "dur_cv", "dec_cv"]]
    return p


def page_perform():
    p = Page("PERFORM", 3)
    header(p)
    ink = p.ink
    p.sections([("SIGNALS FROM KEYBOARD", 8, 460), ("PRESET VOLTAGE SOURCE", 460, 920), ("PERFORMANCE", 920, 1272)])
    p.knob("porta", 110, 176, 84, "teal", "portamento", ring=["0", "2", "4", "6", "8", "10"], name_dy=76)
    p.knob("tune", 340, 176, 84, "teal", "master tuning", ring=["–", "", "0", "", "+"], name_dy=76)
    ink.line(8, 300, 460, 300)
    p.toggle("shift", 60, 372, "black", [("octave", 0), ("none", 1), ("preset", 2)], "KEYBOARD SHIFT", title_y=440)
    p.toggle("pressure_from", 266, 372, "black", [("aftertouch", 0), ("velocity", 1), ("mod wheel", 2)], "PRESSURE", title_y=440)
    ink.line(8, 460, 460, 460)
    # a keyboard's three signals, printed as on the panel
    for x, t, c in ((90, "pulse", "red"), (230, "pressure", "violet"), (370, "voltage", "black")):
        ink.dot(x, 520, 22)
        ink.dot(x, 520, 20, INK_OF[c])
        ink.dot(x, 520, 8, (8, 8, 8))
        ink.text(t, x, 566, 13)
    # preset voltages and their pads
    xs = [570, 690, 810]
    for i, x in enumerate(xs):
        p.slider("preset_v%d" % (i + 1), x, "red", 122, 256)
        p.w.append({"kind": "pad", "key": "preset_sel", "box": (x - PAD[0] // 2, 440, *PAD), "bid": i, "n": 3, "text": str(i + 1)})
    for k, t in enumerate(T6):
        y = 122 + 51.2 * k
        ink.text(t, 508, y + 1, 12)
        for a, b in ((524, 544), (596, 664), (716, 784)):
            ink.line(a, y, b, y, 1.4)
    ink.spaced("PRESET PADS", 460, 920, 560, 14)
    ink.line(460, 420, 920, 420)
    # the MPC's own
    p.toggle("run", 972, 150, "yellow", [("always", 0), ("with transport", 1), ("while keys held", 2)], "SELF PULSER RUNS",
             lw=170)
    p.qrows = [["porta", "tune"], ["preset_v1", "preset_v2", "preset_v3"]]
    return p


# ---- the naming keyboard -----------------------------------------------------------------------------------------------
KB_ROWS = [("1234567890", ["kb_bksp"]), ("QWERTYUIOP", []), ("ASDFGHJKL-", []), ("ZXCVBNM", ["kb_space"])]


def keyboard_layout():
    keys = []
    kw, kh, gap, x0, y0 = 98, 74, 8, 70, 120
    for r, (chars, extra) in enumerate(KB_ROWS):
        y = y0 + r * (kh + gap)
        x = x0 + r * 30
        for c in chars:
            keys.append(("kb_" + ("dash" if c == "-" else c.lower()), c, x, y, kw, kh))
            x += kw + gap
        for k in extra:
            keys.append((k, {"kb_bksp": "DEL", "kb_space": "SPACE"}[k], x, y, 1210 - x, kh))
    y = y0 + 4 * (kh + gap)
    keys.append(("kb_shift", "SHIFT", x0, y, 200, kh))
    keys.append(("kb_cancel", "CANCEL", 640 - 130, y, 260, kh))
    keys.append(("kb_save", "SAVE", 1210 - 260, y, 260, kh))
    return keys


# ---- Blender -----------------------------------------------------------------------------------------------------------
def render(pages):
    os.makedirs(RENDER, exist_ok=True)
    kb = Ink()
    kb.text("PRESET NAME", 48, 56, 22, "l")
    kb.text("20 characters", 1210, 102, 11, "r")
    kb.line(16, 112, W - 16, 112)
    kb.im.save(os.path.join(WORK, "ink_kb.png"))
    layout = {"blank": {"name": "blank", "ink": "", "slots": [], "holes": []}, "pages": [], "cap_box": CAP_BOX, "cap_colours": ["blue", "orange", "yellow", "black", "red"],
              "knob_colours": ["teal", "red"], "knob_angles": KNOB_ANGLES, "sync_angles": SYNC_ANGLES,
              "toggle_box": TOGGLE_BOX, "toggle_colours": ["blue", "orange", "yellow", "black", "white"],
              "plug_colours": sorted(set(SRC_COLOUR.values())), "pad": PAD, "kb": keyboard_layout(),
              "kb_page": {"name": "kb", "ink": "", "slots": [],
                          "holes": [{"x": 300, "y": 26, "w": 910, "h": 60, "kind": "lcd"}]}}
    for p in pages:
        ink = "ink_%s.png" % p.name.lower()
        p.ink.im.save(os.path.join(WORK, ink))
        layout["pages"].append({"name": p.name.lower(), "ink": "", "slots": p.slots, "holes": p.holes})
    lj = os.path.join(WORK, "layout.json")
    old = open(lj).read() if os.path.exists(lj) else ""
    new = json.dumps(layout, indent=1)
    open(lj, "w").write(new)
    done = os.path.join(RENDER, ".done")
    if os.environ.get("RENDER") != "1" and old == new and os.path.exists(done):
        return
    if os.path.exists(done):
        os.remove(done)
    mode = os.environ.get("MODE", "all")
    cmd = ["docker", "run", "--rm", "-u", str(os.getuid()), "-e", "SCALE=2", "-v", ROOT + ":/w", "-w", "/w", "analogspice-blender",
           "blender", "-b", "-P", "tools/blender/wz_panel.py", "--", "/w/" + os.path.relpath(RENDER, ROOT), mode, os.environ.get("SAMPLES", "48")]
    print("rendering the panel in Blender ...", flush=True)
    r = subprocess.run(cmd, capture_output=True, text=True)
    out = r.stdout + r.stderr
    if r.returncode != 0 or "done all" not in out or "Traceback" in out:
        sys.exit("Blender render failed:\n" + "\n".join(out.splitlines()[-30:]))
    open(done, "w").write("ok\n")


def soften(im, edge_px=6.0):
    """The shadow a part casts: softened, and faded out before the frame's edge; the catcher's faint haze removed."""
    r, g, b, a = (np.asarray(c, np.float32) for c in im.split())
    shadow = np.clip((60.0 - np.maximum(np.maximum(r, g), b)) / 30.0, 0, 1) * (a < 235)
    h, w = a.shape
    yy, xx = np.mgrid[0:h, 0:w]
    edge = np.clip(np.minimum(np.minimum(xx, w - 1 - xx), np.minimum(yy, h - 1 - yy)) / edge_px, 0, 1)
    a = a * (1.0 - shadow * (1.0 - 0.55 * edge))
    a = np.where(a < 10, 0, a)
    im = im.copy()
    im.putalpha(Image.fromarray(a.astype(np.uint8)))
    return im


def rendered(name):
    """A part's render (made at 2x) back at 1x."""
    im = Image.open(os.path.join(RENDER, name + ".png")).convert("RGBA")
    im = im.resize((im.width // 2, im.height // 2), Image.LANCZOS)
    return soften(im) if not name.startswith("bg_") else im


PLATE = np.array([190.0, 193.0, 198.0])


def plate_art(name, flat=0.86):
    """A page's plate: the render with the studio lights' fall-off divided out (against the blank plate), then the printing."""
    def load(n):
        im = Image.open(os.path.join(RENDER, "bg_%s.png" % n)).convert("RGB")
        return im.resize((W, H), Image.LANCZOS)
    blank = np.asarray(load("blank").filter(ImageFilter.GaussianBlur(40)), np.float32)
    # a little of the sheen is kept, so it still reads as metal
    gain = 1.0 + flat * (PLATE / np.maximum(blank, 1.0) - 1.0)
    art = Image.fromarray(np.clip(np.asarray(load(name), np.float32) * gain, 0, 255).astype(np.uint8)).convert("RGBA")
    ink = Image.open(os.path.join(WORK, "ink_%s.png" % name)).resize((W, H), Image.LANCZOS)
    art.alpha_composite(ink)
    return art.convert("RGB")


# ---- TUI JSON ----------------------------------------------------------------------------------------------------------
class Obj:
    def __init__(self, *pairs):
        self.pairs = list(pairs)


def dump(v, ind=0):
    sp = "  " * ind
    pairs = v.pairs if hasattr(v, "pairs") else list(v.items()) if isinstance(v, dict) else None
    if pairs is not None:
        if not pairs:
            return "{}"
        return "{\n%s\n%s}" % (",\n".join("%s  %s: %s" % (sp, dump(k), dump(x, ind + 1)) for k, x in pairs), sp)
    if isinstance(v, list):
        return "[]" if not v else "[\n%s\n%s]" % (",\n".join(sp + "  " + dump(x, ind + 1) for x in v), sp)
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(v) if isinstance(v, float) else str(v)
    return '"%s"' % str(v).replace("\\", "\\\\").replace('"', '\\"')


def B(x, y, w, h):
    return "%d %d %d %d" % (x, y, w, h)


def entry(name, typ, data, b, remap=None, focus="No", ind=None):
    bd = {"version": 2 if ind else 1, "acceptsHWFocus": focus, "showWhenDataModelInvalid": "Show", "whenVisible": "Always",
          "boundsType": "Absolute", "bounds": b}
    if ind:
        bd["additionalInvalidatingHandles"] = ind
    return {"version": 2, "componentData": {"version": 1, "name": name, "type": typ, "data": data},
            "handle remapping": {"version": 1, "map": [{"key": "Data", "value": remap}] if remap else []}, "bounds": bd}


def bg(colour="0"):
    return {"version": 1, "focussed": {"version": 1, "colour": colour, "image": ""}, "unfocussed": {"version": 1, "colour": colour, "image": ""}}


def component(children, actions=None, ignore=False, background=None):
    return {"version": 2, "actions": actions or [], "backgroundData": background or bg(), "ignoreMousePresses": ignore,
            "disableCoarseDataWheel": False, "componentsData": children}


def act(on, handler, extra=""):
    return {"version": 1, "onAction": on, "handler": handler, "handleName": "Data", "additionalData": extra}


FOCUS = {"version": 1, "backgroundColour": "00000000", "outlineColour": "ff1642b0", "backgroundInset": 4.0, "outlineThickness": 2.0}
QL = [act("Mouse Down", "Q-Link"), act("Double Click", "Show Overlay", "knob overlay"), act("Enter Pressed", "Show Overlay", "knob overlay")]
DEFS = {}


def focus_ring(b):
    e = entry("focus", "Focus", FOCUS, b)
    e["bounds"]["whenVisible"] = "WhenFocussed"
    return e


def overlay_def():
    return component([entry("overlay", "KnobOverlay", Obj(
        ("version", 2), ("version", 1),
        ("actions", [{"version": 1, "onAction": "Focus Lost", "handler": "Focus Lost", "handleName": "Focus Lost", "additionalData": ""}]),
        ("overlayType", "Knob With Header"), ("scaleType", "Linear"), ("polarityType", "Unipolar"),
        ("showMinusSign", True), ("handleName", "Data")), "0 0 1280 800", focus="Yes")], ignore=True)


def strip_def(strip, w, h, frames, orient="Vertical"):
    key = "ctl_" + os.path.splitext(strip)[0]
    DEFS[key] = component([
        focus_ring(B(-2, -2, w + 4, h + 4)),
        entry("strip", "Knob", {"version": 3, "knobType": "FilmStrip", "filmStrip": strip, "numFrames": frames, "invert": False,
                                "dragOrientation": orient, "handleName": "Data"}, B(0, 0, w, h)),
    ], actions=QL)
    return key


def save(im, name):
    im.save(os.path.join(OUT, name), optimize=True)
    return name


def have(name):
    return os.path.exists(os.path.join(OUT, name))


def strip_of(frames, name):
    if not have(name):
        w, h = frames[0].size
        s = Image.new("RGBA", (w, h * len(frames)), (0, 0, 0, 0))
        for i, f in enumerate(frames):
            s.alpha_composite(f, (0, i * h))
        save(s, name)
    return name


CLEAR = (190, 193, 198, 3)        # "nothing" (the plate's own colour, almost transparent), but still a touch area


def clear_image(w, h):
    return Image.new("RGBA", (w, h), CLEAR)


def on_canvas(im, w, h, cx, cy):
    c = Image.new("RGBA", (w, h), CLEAR)
    x, y = int(round(cx - im.width / 2)), int(round(cy - im.height / 2))
    c.alpha_composite(im, (max(0, x), max(0, y)), (max(0, -x), max(0, -y)))
    return c


def fader_strip(w):
    name = "fader_%s_%d.png" % (w["colour"], w["len"])
    n = 81
    if not have(name):
        cap = rendered("cap_" + w["colour"])
        _, _, bw, bh = w["box"]
        strip = Image.new("RGBA", (bw, bh * n), (0, 0, 0, 0))
        for f in range(n):
            y = CAP_BOX[1] / 2 + w["len"] * (1 - f / (n - 1))
            fr = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
            fr.alpha_composite(cap, (int(round(bw / 2 - cap.width / 2)), int(round(y - cap.height / 2))))
            strip.alpha_composite(fr, (0, f * bh))
        save(strip, name)
    return name, n


def bar_strip(w, h):
    """A horizontal amount control: a slot that fills from the left, with a cap at the value."""
    name = "bar_%dx%d.png" % (w, h)
    n = 51
    if not have(name):
        frames = []
        for f in range(n):
            im = Image.new("RGBA", (w * 4, h * 4), CLEAR)
            d = ImageDraw.Draw(im)
            x0, x1, m = 8 * 4, (w - 8) * 4, h * 2
            x = x0 + (x1 - x0) * f / (n - 1)
            d.rounded_rectangle([x0 - 16, m - 22, x1 + 16, m + 22], 22, fill=(20, 22, 28, 255))
            if f:
                d.rounded_rectangle([x0 - 12, m - 17, x + 4, m + 17], 17, fill=(52, 110, 220, 255))
            d.rounded_rectangle([x - 22, m - 52, x + 22, m + 52], 16, fill=(236, 238, 242, 255), outline=(40, 46, 60, 255), width=6)
            d.line([x, m - 30, x, m + 30], fill=BLUE + (255,), width=8)
            frames.append(im.resize((w, h), Image.LANCZOS))
        strip_of(frames, name)
    return name, n


def knob_strip(colour, size, stepped):
    name = "knob_%s_%d.png" % ("sync" if stepped else colour, size)
    prefix, n = ("knob_sync", 8) if stepped else ("knob_" + colour, 64)
    if not have(name):
        frames = []
        for i in range(n):
            im = Image.open(os.path.join(RENDER, "%s_%02d.png" % (prefix, i))).convert("RGBA")
            # rendered 100 px across in a 128 px frame (at 2x): scale so the knob is size - 4
            side = int(round(128 * (size - 4) / 100.0))
            frames.append(soften(on_canvas(im.resize((side, side), Image.LANCZOS), size, size, size / 2, size / 2), max(3.0, size * 0.08)))
        strip_of(frames, name)
    return name, n


def toggle_frame(colour, pos):
    im = rendered("toggle_%s_%s" % (colour, ("up", "mid", "down")[pos]))
    return im.resize(TBOX, Image.LANCZOS)


def mark(im, y0, y1):
    ImageDraw.Draw(im).rounded_rectangle([50, y0 + 3, im.width - 2, y1 - 4], 7, fill=(22, 66, 176, 52), outline=(22, 66, 176, 190), width=1)


def row_images(w, h):
    on, off = "row_on_%dx%d.png" % (w, h), "row_off_%dx%d.png" % (w, h)
    if not have(on):
        im = clear_image(w, h)
        mark(im, 0, h)
        save(im, on)
        save(clear_image(w, h), off)
    return on, off


def flip_images(w, pitch, rows):
    """A two-position switch as one button: the mark sits on the row of the value it shows (rows: [row of 0, row of 1])."""
    names = []
    for v in (1, 0):
        name = "flip_%dx%d_%d.png" % (w, pitch, rows[v])
        if not have(name):
            im = clear_image(w, pitch * 2)
            mark(im, pitch * rows[v], pitch * (rows[v] + 1))
            save(im, name)
        names.append(name)
    return names


def button(key, idx, on, off, b, group, remap, ind):
    return entry("%s %d" % (key, idx), "Button", {"version": 2, "onImage": on, "offImage": off, "buttonId": idx,
                                                  "numButtonsInGroup": group, "handleName": "Data", "gestureBehaviour": GESTURE},
                 b, remap, ind=ind)


def label(b, remap, h=19.0, colour="ff7fb0ff", just="horizontallyCentred verticallyCentred", ind=None):
    style = {"version": 1, "font": {"version": 1, "name": LABEL_FONT, "style": "SemiBold", "height": h}, "colour": colour,
             "justification": just, "case": "Original"}
    return entry("label", "Label", {"version": 1, "textStyle": style, "type": "Value", "handleName": "Data"}, b, remap, ind=ind)


def keyboard(kids):
    ind = ["IndexedEnabling/1/2/%s" % P("kb_open")]
    if not have("kb_panel.png"):
        save(plate_art("kb"), "kb_panel.png")
    kids.append(entry("kb panel", "Image", {"version": 2, "imageType": "Regular", "colour": "0", "image": "kb_panel.png"}, B(0, 0, W, H), ind=ind))
    kids.append(label(B(316, 30, 880, 52), P("fav_name"), h=38.0, just="left verticallyCentred", ind=ind))
    for key, cap, x, y, w, h in keyboard_layout():
        names = []
        for st in (1, 0):
            name = "%s_%d.png" % (key, st)
            if not have(name):
                im = rendered("key_%dx%d_%d" % (w, h, st))
                d = ImageDraw.Draw(im)
                d.text((w / 2, h / 2 + 1), cap, font=ImageFont.truetype(ITALIC, 24 if len(cap) == 1 else 18),
                       fill=(255, 255, 255) if st else BLUE, anchor="mm")
                save(im, name)
            names.append(name)
        kids.append(button(key, 1, names[0], names[1], B(x, y, w, h), 1, P(key), ind))


def widget_entries(widgets, hide):
    """TUI entries for a page's widgets. hide: the conditions under which they are there at all."""
    kids = []
    # pictures that show a value go first: the tap targets lie over them
    for w in sorted(widgets, key=lambda w: 0 if w["kind"] in ("toggle", "lamps") else 1):
        key, b, kind = w["key"], w["box"], w["kind"]
        if kind == "slider":
            name, n = fader_strip(w)
            kids.append(entry(key, strip_def(name, b[2], b[3], n), {"version": 1, "handleName": "Data"}, B(*b), P(key), focus="Yes", ind=hide))
        elif kind == "bar":
            name, n = bar_strip(b[2], b[3])
            kids.append(entry(key, strip_def(name, b[2], b[3], n, "Horizontal"), {"version": 1, "handleName": "Data"}, B(*b), P(key),
                              focus="Yes", ind=hide))
        elif kind == "knob":
            name, n = knob_strip(w["colour"], b[2], w["strip"] == "sync")
            kids.append(entry(key, strip_def(name, b[2], b[3], n), {"version": 1, "handleName": "Data"}, B(*b), P(key), focus="Yes", ind=hide))
        elif kind == "value":
            kids.append(label(B(*b), P(key), h=17.0, ind=hide))
        elif kind == "toggle":
            frames = [toggle_frame(w["colour"], pos) for pos in w["frames"]]
            name = strip_of(frames, "tog_%s_%s.png" % (w["colour"], "".join(str(x) for x in w["frames"])))
            kids.append(entry(key + " toggle", "Image", {"version": 2, "imageType": "FilmStrip", "colour": "0", "image": name,
                                                         "numFrames": len(frames), "handleName": "Data"}, B(*b), P(key), ind=hide))
        elif kind == "flip":
            on, off = flip_images(b[2], w["pitch"], w["rows"])
            kids.append(button(key, 1, on, off, B(*b), 1, P(key), hide))
        elif kind == "row":
            on, off = row_images(b[2], b[3])
            kids.append(button(key, w["bid"], on, off, B(*b), w["n"], P(key), hide))
        elif kind == "switch":
            names = []
            for pos, tag in ((0, "on"), (2, "off")):
                name = "sw_%s_%s.png" % (w["colour"], tag)
                if not have(name):
                    save(on_canvas(toggle_frame(w["colour"], pos), b[2], b[3], b[2] / 2, b[3] / 2), name)
                names.append(name)
            kids.append(button(key, 1, names[0], names[1], B(*b), 1, P(key), hide))
        elif kind == "push":
            for st in (0, 1):
                if not have("push_%d.png" % st):
                    save(rendered("push_%d" % st), "push_%d.png" % st)
            keep = None if key in ("fav_add", "fav_del") else hide
            kids.append(button(key, 1, "push_1.png", "push_0.png", B(*b), 1, P(key), keep))
        elif kind == "pin":
            on, off = "pin_%s.png" % w["colour"], "pin_none.png"
            if not have(on):
                save(on_canvas(rendered("plug_" + w["colour"]), b[2], b[3], b[2] / 2, b[3] / 2), on)
            if not have(off):
                save(on_canvas(rendered("jack"), b[2], b[3], b[2] / 2, b[3] / 2), off)
            kids.append(button(key, 1, on, off, B(*b), 1, P(key), hide))
        elif kind == "pad":
            names = []
            for st in (1, 0):
                name = "pad_%s_%d.png" % (w["text"], st)
                if not have(name):
                    im = rendered("pad_%d" % st)
                    ImageDraw.Draw(im).text((im.width / 2, im.height / 2), w["text"], font=ImageFont.truetype(ITALIC, 30),
                                            fill=(255, 255, 255) if st else BLUE, anchor="mm")
                    save(im, name)
                names.append(name)
            kids.append(button(key, w["bid"], names[0], names[1], B(*b), w["n"], P(key), hide))
        elif kind == "lamps":
            on, off = rendered("lamp_1"), rendered("lamp_0")
            frames = []
            for f in range(w["frames"]):
                fr = Image.new("RGBA", (b[2], b[3]), (0, 0, 0, 0))
                for i, (x, y) in enumerate(w["at"]):
                    lit = (i == f) if len(w["at"]) > 1 else f == 1
                    im = on if lit else off
                    fr.alpha_composite(im, (int(x - b[0] - im.width / 2), int(y - b[1] - im.height / 2)))
                frames.append(fr)
            name = strip_of(frames, "%s.png" % w.get("file", key))
            kids.append(entry(key, "Image", {"version": 2, "imageType": "FilmStrip", "colour": "0", "image": name,
                                             "numFrames": w["frames"], "handleName": "Data"}, B(*b), P(key), ind=hide))
    return kids


def tab(p):
    art = save(plate_art(p.name.lower()), "page_%s.png" % p.name.lower())
    kids = [entry("bg", "Image", {"version": 2, "imageType": "Regular", "colour": "0", "image": art}, B(0, 0, W, H))]
    hide = ["IndexedEnabling/0/2/%s" % P("kb_open")]   # under the keyboard, the page's controls take no taps
    kids += widget_entries(p.w, hide)
    keyboard(kids)
    rects = []
    for g in p.qrows:
        ex = [(x, y, x + bw, y + bh) for x, y, bw, bh in (w["box"] for w in p.w if w["key"] in g)]   # the same gap all round
        pad = 0 if p.name == "PATCH" else 2      # the patch rows are 41 px apart: no room
        rects.append((max(int(min(e[0] for e in ex)) - pad, 0), max(int(min(e[1] for e in ex)) - pad, 0),
                      min(int(max(e[2] for e in ex)) + pad, W), min(int(max(e[3] for e in ex)) + pad, H)))
    for i in range(len(rects)):
        for j in range(i):
            a, c = rects[i], rects[j]
            assert a[2] <= c[0] or c[2] <= a[0] or a[3] <= c[1] or c[3] <= a[1], "%s: Q-Link blocks %d and %d overlap" % (p.name, j, i)
    p.rects, p.kids = rects, kids
    return {"version": 1, "tabName": p.name, "fnKeyIndex": p.fn, "fnKeySubIndex": 0,
            "componentDefinition": component(kids, background=bg("ffb4b8bc")),
            "qlinkBoundsData": [B(r[0], r[1], r[2] - r[0], r[3] - r[1]) for r in rects]}


def preview(p, qlinks=False, kb=False, values=None):
    values = values or {}
    img = Image.open(os.path.join(OUT, "page_%s.png" % p.name.lower())).convert("RGBA")
    d = ImageDraw.Draw(img)
    tf = ImageFont.truetype(os.path.join(FONTS, "TitilliumWeb-SemiBold.ttf"), 13)
    for k in p.kids[1:]:
        if ("IndexedEnabling/1/2" in str(k["bounds"].get("additionalInvalidatingHandles", ""))) != kb:
            continue
        cd, (x, y, w, h) = k["componentData"], [int(v) for v in k["bounds"]["bounds"].split()]
        remap = k["handle remapping"]["map"]
        key = IDS[int(remap[0]["value"].split()[-1])] if remap else None
        v = values.get(key, default01(key)) if key else 0.0
        typ, data = cd["type"], cd["data"]
        if typ.startswith("ctl_"):
            sd = DEFS[typ]["componentsData"][1]["componentData"]["data"]
            strip = Image.open(os.path.join(OUT, sd["filmStrip"])).convert("RGBA")
            fr = int(round(v * (sd["numFrames"] - 1)))
            img.alpha_composite(strip.crop((0, fr * h, w, fr * h + h)), (x, y))
        elif typ == "Button":
            n = max(data["numButtonsInGroup"], 2)
            cur = int(round(v * (n - 1)))
            img.alpha_composite(Image.open(os.path.join(OUT, data["onImage" if cur == data["buttonId"] else "offImage"])).convert("RGBA"), (x, y))
        elif typ == "Image":
            im = Image.open(os.path.join(OUT, data["image"])).convert("RGBA")
            if data.get("imageType") == "FilmStrip":
                fr = int(round(v * (data["numFrames"] - 1)))
                im = im.crop((0, fr * h, w, fr * h + h))
            img.alpha_composite(im, (x, y))
        elif typ == "Label":
            if kb:
                d.text((x + 6, y + h / 2), "Easel Voice_", font=ImageFont.truetype(os.path.join(FONTS, "TitilliumWeb-SemiBold.ttf"), 28),
                       fill=(127, 176, 255), anchor="lm")
            else:
                ch = CHOICES.get(key)
                pd = BY_ID[key]
                t = ch[int(round(v * (len(ch) - 1)))] if ch else "%.1f" % (pd["lo"] + v * (pd["hi"] - pd["lo"]))
                d.text((x + w / 2, y + h / 2), t, font=tf, fill=(127, 176, 255), anchor="mm")
    if qlinks:
        for r in p.rects:
            d.rectangle(r, outline=(232, 60, 60), width=2)
    return img


def main():
    os.makedirs(WORK, exist_ok=True)
    pages = [page_sound(), page_time(), page_patch(), page_perform()]
    render(pages)
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)
    tabs = [tab(p) for p in pages]
    maps = []
    for p in pages:
        q = {"Q-Link %d" % n: -1 for n in range(1, 17)}
        for gi, keys in enumerate(p.qrows):
            for i, key in enumerate(keys):
                q["Q-Link %d" % (13 - 4 * gi + i)] = IDS.index(key)
        maps.append({"Tab": p.fn + 1, "SubTab": 1, "Bank Direction": "RowTopDown", "Q-Links": q})
    defs = [{"key": "knob overlay", "value": overlay_def()}] + [{"key": k, "value": v} for k, v in DEFS.items()]
    repl = [{"key": P(k), "value": v} for k, v in CHOICES.items()]
    tui = {"pageData": {"version": 1, "componentDefinitions": {"version": 2, "importFiles": [], "localComponentDefinitions": defs},
                        "replacementStrings": repl, "info": {"version": 1, "type": "CompleteDescription"}, "tabs": tabs}}
    open(os.path.join(OUT, "TUI.json"), "w").write(dump(tui) + "\n")
    ql = {"version": 4, "info": {"version": 1, "type": "CompleteDescription"},
          "Screen Mode Q-Links": {"version": 4, "map": maps}, "Program Mode Q-Links": {"Q-Link %d" % n: -1 for n in range(1, 17)}}
    open(os.path.join(OUT, "Q-Links.json"), "w").write(dump(ql) + "\n")
    names = [f.lower() for f in os.listdir(OUT)]
    assert len(names) == len(set(names)), "file names clash on a case-insensitive drive"
    if "--preview" in sys.argv:
        os.makedirs(PREVIEW, exist_ok=True)
        # the patch page is shown with FIG21's cords, so the plugs can be judged
        from factory import BANK, full
        demo = {k: 1.0 for k, v in full(*next((b[2], b[3]) for b in BANK if b[1] == "FIG21 Auto Easel")).items() if k.startswith("pin_") and v == "On"}
        for p in pages:
            preview(p, values=demo if p.name == "PATCH" else None).convert("RGB").save(os.path.join(PREVIEW, p.name.lower() + ".png"))
            preview(p, qlinks=True).convert("RGB").save(os.path.join(PREVIEW, p.name.lower() + "-qlinks.png"))
        preview(pages[0], kb=True).convert("RGB").save(os.path.join(PREVIEW, "keyboard.png"))
    print("wrote %s: %d tabs, %d files, %d KB" % (OUT, len(tabs), len(names), sum(os.path.getsize(os.path.join(OUT, f)) for f in os.listdir(OUT)) // 1024))


if __name__ == "__main__":
    main()
