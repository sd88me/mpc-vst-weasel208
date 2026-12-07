"""Weasel-208's panel in Blender (Cycles): the pages' plates and every moving part, from build/skin/layout.json (tools/make_tui.py).

The look follows the Model 208's panel: brushed silver aluminium with blue printing, black slider slots, the blue program-board
edge connector with gold contacts, slim coloured lever caps, bat toggles with coloured tips, collet knobs (coloured skirt, spun
aluminium cap), banana plugs. Everything is modelled here; no photograph is used as artwork. Parts are rendered over a shadow
catcher so their shadows land on the plate when the MPC draws them.
   docker run --rm -u $(id -u) -e SCALE=2 -v $PWD:/w analogspice-blender blender -b -P tools/blender/wz_panel.py -- /w/build/skin/render all 48
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *          # noqa: F401,F403 (scene, lights, camera, helpers; PW x PH = 1280 x 628, 1 unit = 100 px)
from lib import _inp

import sys as _sys
L = json.load(open(os.path.join(os.path.dirname(_sys.argv[_sys.argv.index("--") + 1]), "layout.json")))

# ------------------------------------------------------------------------------------------------ materials
ALU = (0.47, 0.48, 0.50)


def aluminium(name="alu", base=ALU, ink_path=None):
    """Brushed aluminium (streaks along x), optionally with a page's printing mixed in by its alpha."""
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; Lk = nt.links.new
    b = nt.nodes["Principled BSDF"]
    b.inputs["Metallic"].default_value = 0.35; b.inputs["Roughness"].default_value = 0.46
    _inp(b, "Specular IOR Level", "Specular").default_value = 0.4
    tcn = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (0.5, 260.0, 1.0)
    nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 1.0; nz.inputs["Detail"].default_value = 6
    Lk(tcn.outputs["Object" if ink_path is None else "Generated"], mp.inputs["Vector"]); Lk(mp.outputs["Vector"], nz.inputs["Vector"])
    if ink_path is not None:
        mp.inputs["Scale"].default_value = (6.0, 1600.0, 1.0)
    ramp = nt.nodes.new("ShaderNodeMapRange"); ramp.inputs["From Min"].default_value = 0.3; ramp.inputs["From Max"].default_value = 0.7
    Lk(nz.outputs["Fac"], ramp.inputs["Value"])
    mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"
    mix.inputs[6].default_value = tuple(c * 0.90 for c in base) + (1,); mix.inputs[7].default_value = tuple(min(1, c * 1.10) for c in base) + (1,)
    Lk(ramp.outputs["Result"], mix.inputs["Factor"]); Lk(mix.outputs[2], b.inputs["Base Color"])
    if not ink_path:        # None: a part; "": a page plate (the printing is laid on afterwards)
        return m
    out = nt.nodes["Material Output"]
    ink = nt.nodes.new("ShaderNodeBsdfPrincipled"); ink.inputs["Roughness"].default_value = 0.55
    _inp(ink, "Specular IOR Level", "Specular").default_value = 0.2
    img = nt.nodes.new("ShaderNodeTexImage"); img.image = bpy.data.images.load(ink_path); img.interpolation = "Cubic"; img.image.alpha_mode = "STRAIGHT"
    uv = nt.nodes.new("ShaderNodeTexCoord"); Lk(uv.outputs["UV"], img.inputs["Vector"]); Lk(img.outputs["Color"], ink.inputs["Base Color"])
    sh = nt.nodes.new("ShaderNodeMixShader"); Lk(img.outputs["Alpha"], sh.inputs["Fac"]); Lk(b.outputs[0], sh.inputs[1]); Lk(ink.outputs[0], sh.inputs[2])
    Lk(sh.outputs[0], out.inputs["Surface"])
    return m


PAINT = aluminium()
COLOURS = {"blue": (0.010, 0.095, 0.48), "orange": (0.85, 0.12, 0.012), "yellow": (0.90, 0.55, 0.004), "black": (0.012, 0.012, 0.014),
           "red": (0.62, 0.012, 0.015), "white": (0.78, 0.77, 0.70), "violet": (0.20, 0.08, 0.45), "grey": (0.14, 0.15, 0.16),
           "teal": (0.006, 0.085, 0.20)}
PLASTIC = {k: mat("pl_" + k, v, 0.24, spec=0.55, coat=0.3) for k, v in COLOURS.items()}
M_HOLE = mat("hole", (0.002, 0.002, 0.002), 0.9, spec=0.1)
M_SLOTWALL = mat("slotwall", (0.03, 0.03, 0.035), 0.5, spec=0.4)
M_ALUTOP = mat("alutop", (0.62, 0.62, 0.63), 0.28, metal=1.0)
M_GOLD = mat("gold", (0.85, 0.55, 0.12), 0.28, metal=1.0)
M_CONN = mat("conn", (0.012, 0.10, 0.50), 0.35, spec=0.5)
M_LAMP_ON = mat("lampon", (0.8, 0.03, 0.01), 0.1, emit=(1.0, 0.08, 0.02), emit_s=4.0)
M_LAMP_OFF = mat("lampoff", (0.10, 0.008, 0.006), 0.06, spec=0.8, coat=1.0)
M_LCDGLASS = mat("lcdglass", (0.004, 0.005, 0.012), 0.05, spec=0.8, coat=1.0)


def at(o, x, y, z=0.0):
    o.location = (X(x), Y(y), z)
    return o


def local(o, x_px, y_px, z=0.0):
    o.location = (x_px / 100.0, -y_px / 100.0, z)
    return o


def cyl(r_px, h, z0, m, segs=64, r_top=None, bev=None, parent=None):
    o = cylinder("c", r_px / 100.0, h, z0, m, segs, None if r_top is None else r_top / 100.0, parent=parent)
    smooth(o)
    if bev: bevel(o, bev, 3)
    return o


def rbox(w_px, h_px, d, cx_px, cy_px, z0, m, bev=None):
    o = box("b", w_px / 100.0, h_px / 100.0, d, (X(cx_px), Y(cy_px), z0 + d / 2), m)
    if bev: bevel(o, bev, 3)
    return o


def lbox(w_px, h_px, d, x_px, y_px, z0, m, bev=None, parent=None):
    """A box at the part's own origin (x right, y down, px)."""
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, verts=bm.verts, vec=(w_px / 100.0, h_px / 100.0, d))
    o = mesh_obj("lb", bm, m, parent); o.location = (x_px / 100.0, -y_px / 100.0, z0 + d / 2)
    if bev: bevel(o, bev, 4)
    return o


# ------------------------------------------------------------------------------------------------ the page
def page_plate(pg):
    bm = bmesh.new(); bm.loops.layers.uv.new("UVMap")
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5, calc_uvs=True)
    plate = mesh_obj("plate", bm, aluminium("plate_" + pg["name"], ALU, pg["ink"])); plate.scale = (PW / 100.0, PH / 100.0, 1)
    for sl in pg["slots"]:   # a slider's slot: a dark floor just proud of the plate, its lips catching the light
        cx, y0, y1, w = sl["x"], sl["y0"], sl["y1"], sl["w"]
        rbox(w + 2.4, y1 - y0 + 2.4, 0.006, cx, (y0 + y1) / 2, 0.0, M_SLOTWALL, bev=0.003)
        rbox(w, y1 - y0, 0.002, cx, (y0 + y1) / 2, 0.006, M_HOLE)
    for h in pg["holes"]:
        kind, x, y, w, hh = h["kind"], h["x"], h["y"], h.get("w", 0), h.get("h", 0)
        cx, cy = x + w / 2, y + hh / 2
        if kind == "bjack":   # a banana jack: washer, coloured insulating bush, metal sleeve, hole
            for o in (cyl(21, 0.035, 0.0, M_NICKEL, 64, bev=0.012), cyl(18.5, 0.13, 0.0, PLASTIC[h["colour"]], 64, r_top=16.5, bev=0.04),
                      cyl(9.0, 0.025, 0.125, M_CHROME, 48, bev=0.008), cyl(6.2, 0.004, 0.148, M_HOLE, 32)):
                o.location.x, o.location.y = X(x), Y(y)
        elif kind == "screw":
            screw(x, y, 8, kind="phillips")
        elif kind == "lcd":
            rbox(w + 8, hh + 8, 0.03, cx, cy, 0.0, M_CONN, bev=0.012)
            rbox(w, hh, 0.002, cx, cy, 0.03, M_LCDGLASS)
        elif kind == "edge":   # the program board's edge connector
            rbox(w, hh, 0.14, cx, cy, 0.0, M_CONN, bev=0.025)
            rbox(w - 42, 10, 0.003, cx, cy, 0.14, M_HOLE)
            n = int((w - 50) // 10)
            x0 = cx - (n - 1) * 5
            for i in range(n):
                for dy in (-3.6, 3.6):
                    rbox(4.4, 3.4, 0.01, x0 + i * 10, cy + dy, 0.14, M_GOLD)
            for sx in (x + 11, x + w - 11):
                s = screw(sx, cy, 7); s.location.z = 0.14


# ------------------------------------------------------------------------------------------------ the parts (built at the origin)
def slider_cap(colour):
    m = PLASTIC[colour]
    stem = lbox(7, 20, 0.10, 0, 0, 0.0, M_DARK)
    lbox(18, 30, 0.20, 0, 0, 0.08, m, bev=0.07, parent=None)
    cyl(10.5, 0.10, 0.20, m, r_top=7.0, bev=0.03).location = (0, 0.05, 0)
    lbox(12, 2.2, 0.012, 0, 7, 0.285, M_WHITE if colour in ("black", "blue", "red") else M_DARK)
    return stem


def knob(colour):
    """A collet knob, 100 px across (scaled to size afterwards): coloured fluted skirt, spun aluminium cap, white pointer."""
    root = bpy.data.objects.new("root", bpy.data.meshes.new("root")); link(root)
    cyl(50, 0.10, 0.0, PLASTIC[colour], 96, bev=0.03, parent=root)
    n = 120; bm = bmesh.new(); bot, top = [], []
    for i in range(n):
        t = 2 * math.pi * i / n; r = 0.40 * (1.0 - 0.035 * ((i // 2) % 2))
        bot.append(bm.verts.new((r * math.sin(t), r * math.cos(t), 0.10))); top.append(bm.verts.new((r * 0.93 * math.sin(t), r * 0.93 * math.cos(t), 0.34)))
    bm.faces.new(list(reversed(bot))); bm.faces.new(top)
    for i in range(n):
        j = (i + 1) % n; bm.faces.new((bot[i], bot[j], top[j], top[i]))
    body = mesh_obj("flutes", bm, PLASTIC[colour], root); bevel(body, 0.012, 2)
    cyl(27, 0.04, 0.34, M_ALUTOP, 96, bev=0.012, parent=root)
    # the pointer: a white wedge on the skirt, a dark line on the cap
    bm = bmesh.new()
    v = [bm.verts.new(p) for p in ((-0.055, 0.485, 0.103), (0.055, 0.485, 0.103), (0.0, 0.395, 0.103))]
    bm.faces.new(v); mesh_obj("wedge", bm, M_WHITE, root)
    lbox(3.6, 18, 0.006, 0, -17, 0.381, M_DARK, parent=root)
    return root


def toggle(colour, tilt):
    colour = "grey" if colour == "black" else colour       # black on the dark nut could not be seen

    """A bat toggle seen from above: hex nut, collar, the lever tipped up (tilt -1), upright (0) or down (+1)."""
    root = bpy.data.objects.new("root", bpy.data.meshes.new("root")); link(root)
    cyl(13.5, 0.05, 0.0, M_NICKEL, 6, bev=0.012, parent=root)
    cyl(9.0, 0.07, 0.05, M_CHROME, 48, bev=0.01, parent=root)
    cyl(5.5, 0.02, 0.12, M_DARK, 32, parent=root)
    arm = bpy.data.objects.new("arm", bpy.data.meshes.new("arm")); link(arm); arm.parent = root; arm.location = (0, 0, 0.08)
    # +x rotation tips the top of the lever towards -y (down the screen); the middle position leans to the legend on the right
    arm.rotation_euler = (math.radians(38) * tilt, 0, 0) if tilt else (0, math.radians(34), 0)
    cyl(3.4, 0.22, 0.0, M_CHROME, 32, r_top=4.6, parent=arm)
    cyl(7.0, 0.14, 0.19, PLASTIC[colour], 48, r_top=6.2, bev=0.035, parent=arm)
    return root


def jack():
    root = cyl(12.5, 0.05, 0.0, M_NICKEL, 48, bev=0.015)
    cyl(9.5, 0.03, 0.05, PLASTIC["black"], 48, bev=0.008, parent=root)
    cyl(5.0, 0.002, 0.08, M_HOLE, 32, parent=root)
    return root


def plug(colour):
    """A banana plug standing in its jack: ribbed body, domed end."""
    m = PLASTIC[colour]
    root = cyl(15.5, 0.08, 0.0, m, 64, bev=0.025)
    cyl(13.0, 0.14, 0.08, m, 64, r_top=11.0, bev=0.03, parent=root)
    cyl(11.8, 0.025, 0.12, m, 64, bev=0.008, parent=root)
    cyl(8.0, 0.08, 0.22, m, 48, r_top=6.0, bev=0.03, parent=root)
    cyl(3.0, 0.012, 0.30, M_CHROME, 32, bev=0.004, parent=root)
    return root


def lamp(lit):
    root = cyl(7.5, 0.05, 0.0, M_CHROME, 40, bev=0.012)
    cyl(5.2, 0.05, 0.05, M_LAMP_ON if lit else M_LAMP_OFF, 40, r_top=3.4, bev=0.018, parent=root)
    return root


def push(lit):
    root = cyl(17, 0.07, 0.0, M_CHROME, 64, bev=0.02)
    cyl(13, 0.02, 0.07, M_DARK, 64, parent=root)
    cyl(11.5, 0.05 if lit else 0.12, 0.07, PLASTIC["blue" if lit else "black"], 64, r_top=10.2, bev=0.03, parent=root)
    return root


def plate_pad(w, h, lit):
    """A touch plate of the 218: a raised brushed pad; touched, it takes the blue of the printing."""
    o = lbox(w - 8, h - 8, 0.07, 0, 0, 0.0, aluminium("padm%d%d%d" % (w, h, lit), (0.02, 0.12, 0.50) if lit else (0.66, 0.66, 0.67)), bev=0.03)
    return o


def kb_key(w, h, lit):
    return lbox(w - 8, h - 8, 0.07 if lit else 0.16, 0, 0, 0.0, PLASTIC["blue"] if lit else PLASTIC["white"], bev=0.05)


# ------------------------------------------------------------------------------------------------ the runner
def clear():
    for o in list(bpy.data.objects):
        if o.type == "MESH" and not o.name.startswith("softbox"):
            bpy.data.objects.remove(o, do_unlink=True)


def shoot(path, w_px, h_px):
    sc.render.resolution_x, sc.render.resolution_y = int(w_px), int(h_px)
    cam_d.ortho_scale = max(w_px, h_px) / 100.0
    sc.render.filepath = path; bpy.ops.render.render(write_still=True)


def render_page(pg):
    clear(); sc.render.film_transparent = False
    page_plate(pg)
    set_view(PW / 2, PH / 2, PW, PH)
    sc.render.filepath = os.path.join(OUT, "bg_%s.png" % pg["name"]); bpy.ops.render.render(write_still=True)
    print("done page", pg["name"])


def render_part(name, make, w_px, h_px, poses=None):
    clear(); sc.render.film_transparent = True
    bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=10)
    pl = mesh_obj("catch", bm, PAINT); pl.is_shadow_catcher = True
    o = make()
    cam.location = (0, 0, 20)
    if poses is None:
        shoot(os.path.join(OUT, name + ".png"), w_px, h_px)
    else:
        for suffix, pose in poses:
            pose(o); shoot(os.path.join(OUT, "%s_%s.png" % (name, suffix)), w_px, h_px)
    print("done part", name)


if MODE in ("all", "pages"):
    for pg in L["pages"] + [L["kb_page"], L["blank"]]:
        render_page(pg)
if MODE in ("all", "parts"):
    for c in L["cap_colours"]:
        render_part("cap_" + c, lambda: slider_cap(c), *L["cap_box"])
    for c in L["knob_colours"]:
        render_part("knob_" + c, lambda: knob(c), 128, 128, [("%02d" % i, (lambda a: lambda o: turn(o, a))(a)) for i, a in enumerate(L["knob_angles"])])
    render_part("knob_sync", lambda: knob("teal"), 128, 128, [("%02d" % i, (lambda a: lambda o: turn(o, a))(a)) for i, a in enumerate(L["sync_angles"])])
    for c in L["toggle_colours"]:
        for t, tilt in (("up", -1), ("mid", 0), ("down", 1)):
            render_part("toggle_%s_%s" % (c, t), lambda: toggle(c, tilt), *L["toggle_box"])
    render_part("jack", jack, 40, 40)
    for c in L["plug_colours"]:
        render_part("plug_" + c, lambda: plug(c), 40, 40)
    for on in (0, 1):
        render_part("lamp_%d" % on, lambda: lamp(on), 20, 20)
        render_part("push_%d" % on, lambda: push(on), 40, 40)
        render_part("pad_%d" % on, lambda: plate_pad(L["pad"][0], L["pad"][1], on), *L["pad"])
        for w, h in sorted({(k[4], k[5]) for k in L["kb"]}):
            render_part("key_%dx%d_%d" % (w, h, on), lambda: kb_key(w, h, on), w, h)
print("done all")
