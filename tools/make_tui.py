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


CAP = 15.0                      # the controls' names: capital italics, as big as the legends
CONDENSE = 0.84                 # the instrument's lettering is a condensed sans
UPRIGHT = os.path.join(FONTS, "LiberationSans-Bold.ttf")


def font(px, upright=False):
    key = (int(round(px * S)), upright)
    if key not in _fonts:
        _fonts[key] = ImageFont.truetype(UPRIGHT if upright else ITALIC, key[0])
    return _fonts[key]


class Ink:
    def __init__(self, width=W):
        self.im = Image.new("RGBA", (width * S, H * S), BLUE + (0,))
        self.d = ImageDraw.Draw(self.im)

    def width(self, s, size, upright=False, track=0.0):
        f = font(size, upright)
        return (f.getlength(s) * CONDENSE + track * S * max(0, len(s) - 1)) / S

    def text(self, s, x, y, size, align="c", colour=BLUE, upright=False, track=0.0):
        f = font(size, upright)
        w = self.width(s, size, upright, track)
        pad = int(size * S)
        full = int(f.getlength(s) + track * S / CONDENSE * len(s)) + 2 * pad
        mask = Image.new("L", (full, 3 * pad), 0)
        d = ImageDraw.Draw(mask)
        if track:
            cx = float(pad)
            for ch in s:
                d.text((cx, 1.5 * pad), ch, font=f, fill=255, anchor="lm")
                cx += f.getlength(ch) + track * S / CONDENSE
        else:
            d.text((pad, 1.5 * pad), s, font=f, fill=255, anchor="lm")
        mask = mask.resize((max(1, int(round(full * CONDENSE))), 3 * pad), Image.LANCZOS)
        x0 = {"c": x - w / 2, "l": x, "r": x - w}[align]
        self.im.paste(Image.new("RGBA", mask.size, tuple(colour) + (255,)), (int(round(x0 * S - pad * CONDENSE)), int(round(y * S - 1.5 * pad))), mask)
        return w

    def spaced(self, words, x0, x1, y, size, upright=False, track=0.9):
        """Capitals with the words set wide apart across a span (section titles upright, captions italic)."""
        words = words.split()
        gaps = max(1, len(words) - 1)
        while True:
            total = sum(self.width(w, size, upright, track) for w in words)
            gap = min(size * 1.5, (x1 - x0 - 12 - total) / gaps) if len(words) > 1 else 0
            if total + max(gap, size * 0.4) * (len(words) - 1) <= x1 - x0 - 8 or size <= 8:
                break
            size -= 0.5
        x = (x0 + x1) / 2 - (total + gap * (len(words) - 1)) / 2
        for w in words:
            x += self.text(w, x, y, size, "l", upright=upright, track=track) + gap

    def caption(self, s, x, y, size):
        """A control's name as the instrument prints it: capitals wide-set, anything else as it comes."""
        words = s.split()
        if s != s.upper() or not words:
            self.text(s, x, y, size)
            return
        w = [self.width(t, size, track=0.9) for t in words]
        gap = size * 0.95
        cur = x - (sum(w) + gap * (len(w) - 1)) / 2
        for t, tw in zip(words, w):
            self.text(t, cur, y, size, "l", track=0.9)
            cur += tw + gap

    def dashes(self, pts, w=1.6, on=7.0, off=5.0):
        """A dashed signal line through the points."""
        run, draw = on, True
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            length = math.hypot(bx - ax, by - ay)
            t = 0.0
            while t < length - 1e-6:
                step = min(run, length - t)
                if draw:
                    self.line(ax + (bx - ax) * t / length, ay + (by - ay) * t / length,
                              ax + (bx - ax) * (t + step) / length, ay + (by - ay) * (t + step) / length, w)
                t += step
                run -= step
                if run <= 1e-6:
                    draw = not draw
                    run = on if draw else off

    def head(self, x, y, dx, dy, size=6.0):
        """An arrow head at (x, y) pointing along (dx, dy)."""
        n = math.hypot(dx, dy)
        dx, dy = dx / n, dy / n
        bx, by = x - dx * size, y - dy * size
        self.d.polygon([(x * S, y * S), ((bx - dy * size * 0.6) * S, (by + dx * size * 0.6) * S),
                        ((bx + dy * size * 0.6) * S, (by - dx * size * 0.6) * S)], fill=BLUE)

    def line(self, x0, y0, x1, y1, w=1.8, colour=BLUE):
        self.d.line([(x0 * S, y0 * S), (x1 * S, y1 * S)], fill=colour, width=max(1, int(round(w * S))))

    def poly(self, pts, w=1.8, colour=BLUE):
        self.d.line([(x * S, y * S) for x, y in pts], fill=colour, width=max(1, int(round(w * S))), joint="curve")

    def dot(self, x, y, r, colour=BLUE):
        self.d.ellipse([(x - r) * S, (y - r) * S, (x + r) * S, (y + r) * S], fill=colour)

    def arrow(self, x, y, up=True):
        s = -1 if up else 1
        self.d.polygon([((x - 4) * S, (y - 3 * s) * S), ((x + 4) * S, (y - 3 * s) * S), (x * S, (y + 5 * s) * S)], fill=BLUE)

    def box(self, x0, y0, x1, y1, r, fill, outline, width):
        part = Image.new("RGBA", self.im.size, (0, 0, 0, 0))
        ImageDraw.Draw(part).rounded_rectangle([x0 * S, y0 * S, x1 * S, y1 * S], r * S, fill=fill,
                                               outline=outline + (255,), width=int(width * S))
        self.im.alpha_composite(part)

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
    ink.text("WEASEL-208", right - 92, cy, size * 0.92, "r", upright=True)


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
            self.ink.spaced(t, a, b, (y0 + y1) / 2 + 1, 12, upright=True, track=1.4)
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
    def toggle(self, key, cx, cy, colour, rows, title=None, lw=None, title_y=None, size=14):
        """A bat toggle with its positions printed close beside it, top to bottom, as on the instrument; the position it is at is
        marked lightly (MARK). Three positions: each row (toggle and legend) is a tap target. Two: the whole switch is one target
        that flips. rows: (legend or "g:<glyph>", value)."""
        n = len(rows)
        pitch = 25 if n == 3 else 30
        widths = [36 if t.startswith("g:") else self.ink.width(t, size) for t, _ in rows]
        lw = lw or max(widths) + 16
        x0, top = cx + 24, cy - pitch * n / 2
        order = [None] * n
        for i, (t, v) in enumerate(rows):
            y = top + pitch * (i + 0.5)
            if t.startswith("g:"):
                glyph(self.ink, t[2:], x0 + 18, y, 36, 10, 1.7)
            else:
                self.ink.text(t, x0, y + 1, size, "l")
            order[v] = 0 if i == 0 else 2 if i == n - 1 else 1
        spare = 7                 # tap areas reach a little past the ends, where there is nothing else
        left = int(cx - 22)
        width = int(max(x0 + max(widths) + 8, x0 + lw - 8) - left)
        seg = lambda i: {"text": rows[i][0], "x": int(x0) - left, "w": int(round(widths[i]))}
        if n == 2:
            values = [v for _, v in rows]
            self.w.append({"kind": "flip", "key": key, "box": (left, int(top) - spare, width, pitch * 2 + spare * 2), "pitch": pitch,
                           "spare": spare, "segs": [seg(values.index(v)) for v in (0, 1)], "rows": [values.index(0), values.index(1)]})
        else:
            for i, (_, v) in enumerate(rows):
                above, below = (spare if i == 0 else 0), (spare if i == n - 1 else 0)
                self.w.append({"kind": "row", "key": key, "box": (left, int(top + pitch * i) - above, width, pitch + above + below),
                               "bid": v, "n": n, "pitch": pitch, "above": above, "seg": seg(i)})
        self.w.append({"kind": "toggle", "key": key, "box": (cx - TBOX[0] // 2, int(cy - TBOX[1] / 2), *TBOX), "colour": colour,
                       "frames": order})
        ty = title_y or top + pitch * n + 14
        if title:
            self.ink.caption(title, (cx - 14 + x0 + max(widths)) / 2, ty, CAP)
        self.ext(key, (left, int(top) - spare, left + width, ty + 8))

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
    ink.text("PROGRAM", 28, 21, CAP, "l", track=0.9)
    ink.text("BOARD", 28, 41, CAP, "l", track=0.9)
    p.holes.append({"kind": "edge", "x": 108, "y": 16, "w": 318, "h": 32})
    ink.spaced("STORED PROGRAM", 438, 730, 22, 14, upright=True)
    ink.spaced("SOUND SOURCE", 438, 730, 43, 14, upright=True)
    p.push("fav_add", 776, 31, "save")
    p.push("fav_del", 862, 31, "delete")
    title(ink, 1262, 31, 34)


T6 = ["10", "8", "6", "4", "2", "0"]
TIMES = [".002", ".02", ".2", "1", "3", "10"]


INK_OF = {"blue": (22, 66, 176), "orange": (226, 96, 20), "yellow": (214, 166, 0), "white": (244, 242, 232), "violet": (112, 70, 168),
          "black": (24, 24, 28), "grey": (112, 116, 122), "red": (190, 28, 32)}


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
    ink.spaced("PRESET PADS", 460, 920, 560, CAP)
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


def plate_art(name, flat=0.86, printed=True):
    """A page's plate: the render with the studio lights' fall-off divided out (against the blank plate), then the printing."""
    def load(n):
        im = Image.open(os.path.join(RENDER, "bg_%s.png" % n)).convert("RGB")
        return im.resize((W, H), Image.LANCZOS)
    blank = np.asarray(load("blank").filter(ImageFilter.GaussianBlur(40)), np.float32)
    # a little of the sheen is kept, so it still reads as metal
    gain = 1.0 + flat * (PLATE / np.maximum(blank, 1.0) - 1.0)
    art = Image.fromarray(np.clip(np.asarray(load(name), np.float32) * gain, 0, 255).astype(np.uint8)).convert("RGBA")
    if printed:
        art.alpha_composite(Image.open(os.path.join(WORK, "ink_%s.png" % name)).resize((W, H), Image.LANCZOS))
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


MARK = os.environ.get("W208_MARK", "tint")      # how a switch's position is shown: "line" under it, or a soft "tint" behind it


def segment(im, seg, y0, pitch):
    """The mark on the position the switch is at, over the printed legend."""
    ss = 4
    w, h = seg["w"] + (28 if seg.get("pip") is not None else 10), pitch
    part = Image.new("RGBA", (w * ss, h * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(part)
    mid = h * ss / 2
    if seg.get("pip") is not None:
        px = (seg["pip"] - seg["x"] + 14) * ss
        d.ellipse([px - 4 * ss, mid - 4 * ss, px + 4 * ss, mid + 4 * ss], fill=BLUE + (255,))
    elif MARK == "tint":
        d.rounded_rectangle([0, mid - 10 * ss, w * ss - 1, mid + 11 * ss], 10 * ss, fill=BLUE + (58,))
    else:
        d.rounded_rectangle([5 * ss, mid + 9 * ss, (w - 5) * ss, mid + 12 * ss], int(1.5 * ss), fill=(232, 108, 18, 255))
    x = seg["x"] - (14 if seg.get("pip") is not None else 5)
    part = part.resize((w, h), Image.LANCZOS)
    im.alpha_composite(part, (max(0, x), y0), (max(0, -x), 0))


def seg_name(seg):
    t = seg["text"].replace("g:", "g_").replace("+", "plus").replace("\u2013", "minus").replace("|", "i")
    where = "%d_%d%s" % (seg["x"], seg["w"], "" if seg.get("pip") is None else "_p%d" % seg["pip"])
    return MARK + "_" + "".join(c if c.isalnum() else "_" for c in t.lower()) + "_" + where


def row_images(w):
    _, _, bw, bh = w["box"]
    seg = w["seg"]
    on = "seg_%s_%dx%d_%d.png" % (seg_name(seg), bw, bh, w["above"])
    off = "seg_off_%dx%d.png" % (bw, bh)
    if not have(on):
        im = clear_image(bw, bh)
        segment(im, seg, w["above"], w["pitch"])
        save(im, on)
    if not have(off):
        save(clear_image(bw, bh), off)
    return on, off


def flip_images(w):
    """A two-position switch as one button: the filled segment sits on the row of the value it shows."""
    _, _, bw, bh = w["box"]
    names = []
    for v in (1, 0):
        seg, row = w["segs"][v], w["rows"][v]
        name = "flip_%s_%dx%d_%d.png" % (seg_name(seg), bw, bh, row)
        if not have(name):
            im = clear_image(bw, bh)
            segment(im, seg, w["spare"] + w["pitch"] * row, w["pitch"])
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
            on, off = flip_images(w)
            kids.append(button(key, 1, on, off, B(*b), 1, P(key), hide))
        elif kind == "row":
            on, off = row_images(w)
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
