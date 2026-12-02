"""Build an editable look-development copy of the approved integrated motion.

python3 assets/props/minnow-rod/source/styled-v1/paint.py
blender -b --factory-startup -t 4 --python-exit-code 1 --python \
    assets/props/minnow-rod/source/styled-v1/build.py
"""
import argparse
import hashlib
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector


HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))
from paint import BAIL, GRAPHITE, LINE, PAD, SIZE, TILES

BASE = HERE.parents[3] / "characters/angler-minnow-fishing/source/rough-cast-elbow-isolation/left-only.blend"
BASE_SHA = "55f0740ea79b96f42c3ed86fa47d2d81dc758efebf6f5dbf5610149b41df6374"
OUT = HERE / "minnow-styled-v1.blend"
SOLO = "01 | Minnow standalone"
EQUIPPED = "02 | Minnow rough motion"
UV = "Minnow pigments"
CLAY = "Minnow | neutral clay"
ATLAS = "Minnow v1 | illustrated pigments"
WIRE = "Minnow v1 | guide graphite"
GOLD = "Minnow v1 | warm hardware"
FILAMENT = "Minnow v1 | opaque filament"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def linear(col):
    vals = [int(col[i:i+2], 16)/255 for i in (1, 3, 5)]
    return tuple(x/12.92 if x <= .04045 else ((x+.055)/1.055)**2.4 for x in vals)+(1.,)


def make_material(name, colour, image=None):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = linear(colour)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    pbr = nt.nodes.new("ShaderNodeBsdfPrincipled")
    pbr.location = (110, 200)
    pbr.inputs["Base Color"].default_value = mat.diffuse_color
    pbr.inputs["Roughness"].default_value = .78
    pbr.inputs["Specular IOR Level"].default_value = .19
    standard = nt.nodes.new("ShaderNodeOutputMaterial")
    standard.label = "Standard pigment / roughness (no baked light)"
    standard.location = (460, 205)
    nt.links.new(pbr.outputs["BSDF"], standard.inputs["Surface"])
    if image:
        texture = nt.nodes.new("ShaderNodeTexImage")
        texture.image = image
        texture.interpolation = "Linear"
        texture.location = (-680, 140)
        uv = nt.nodes.new("ShaderNodeUVMap")
        uv.uv_map = UV
        uv.location = (-880, 140)
        nt.links.new(uv.outputs["UV"], texture.inputs["Vector"])
        nt.links.new(texture.outputs["Color"], pbr.inputs["Base Color"])

    # Eevee review factor uses a fixed world-space key, not paint in the atlas.
    # Fallback above is standard Principled. No claim about any export here.
    preview = nt.nodes.new("ShaderNodeOutputMaterial")
    preview.target = "EEVEE"
    preview.label = "Eevee only • three value steps, moving with the form"
    preview.location = (440, -140)
    em = nt.nodes.new("ShaderNodeEmission")
    em.location = (240, -140)
    tint = nt.nodes.new("ShaderNodeMixRGB")
    tint.blend_type = "MULTIPLY"
    tint.inputs[0].default_value = 1
    tint.inputs[1].default_value = mat.diffuse_color
    tint.location = (35, -140)
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.location = (-260, -140)
    rr = ramp.color_ramp
    rr.interpolation = "CONSTANT"
    for stop, position, rgb in (
        (rr.elements[0], 0., (.61, .63, .67)),
        (rr.elements[1], .25, (.82, .84, .87)),
        (rr.elements.new(.65), .65, (1.06, 1.045, 1.015)),
    ):
        stop.position, stop.color = position, (*rgb, 1.)
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    geo.location = (-880, -220)
    dot = nt.nodes.new("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    dot.inputs[1].default_value = Vector((-.49, -.52, .73)).normalized()
    dot.location = (-620, -170)
    nt.links.new(geo.outputs["Normal"], dot.inputs[0])
    nt.links.new(dot.outputs["Value"], ramp.inputs[0])
    nt.links.new(ramp.outputs["Color"], tint.inputs[2])
    if image:
        nt.links.new(texture.outputs["Color"], tint.inputs[1])
    nt.links.new(tint.outputs[0], em.inputs["Color"])
    nt.links.new(em.outputs[0], preview.inputs["Surface"])
    # Keep only the generic output active for authoring tools inspecting nodes.
    standard.is_active_output = True
    return mat


def tile(name, u, v):
    x, y, w, h = TILES[name]
    return ((x + PAD + u * (w-2*PAD)) / SIZE[0],
            1 - (y + PAD + v * (h-2*PAD)) / SIZE[1])


def paint_face(o, p, name, count=None, axis=2, zlimit=None, plane=None):
    m = o.data
    coords = [m.vertices[m.loops[i].vertex_index].co for i in p.loop_indices]
    if count:
        ids = [m.loops[i].vertex_index % count for i in p.loop_indices]
        if 0 in ids and count-1 in ids:
            ids = [i if i else count for i in ids]
        a, b = zlimit
        return [tile(name, j/count, 1-(co[axis]-a)/(b-a))
                for j, co in zip(ids, coords)]
    if plane:
        a, b, cx, cy, r, s = plane
        return [tile(name, .5+(co[a]-cx)/(2*r), .5-(co[b]-cy)/(2*s)) for co in coords]
    width = len(coords)
    # A small UV island within a completely flat swatch, never a degenerate point.
    return [tile(name, .5+.31*math.cos(math.tau*i/width), .5+.31*math.sin(math.tau*i/width))
            for i in range(width)]


def paint_mesh(o):
    m = o.data
    had_uv = m.uv_layers.active
    uv = m.uv_layers.new(name=UV, do_init=False)
    if had_uv is None:
        uv.active_render = True
    name = o.name.removesuffix(".001")
    for p in m.polygons:
        i, cap = p.index, len(p.vertices) != 4
        row = lambda n: (i-1)//n
        kw = {}
        if name == "Blank | bowed taper":
            facet = (i-1) % 10
            colour = ("rosewood", "rosewood", "wood-tan", "wood-tan", "rosewood",
                      "wood-oxblood", "wood-oxblood", "rosewood", "rosewood", "rosewood")[facet]
            if cap:
                colour = "wood-end"
        elif name == "Butt cap":
            colour = "emblem" if i == 0 else "cap" if cap else (
                "cap-bevel", "cap-edge", "cap", "cap-edge")[row(16)]
            if i == 0:
                kw = dict(plane=(0, 1, 0, 0, .051, .051))
        elif name == "Cork profile proxy":
            colour = "cork-edge" if cap else "cork"
            if not cap:
                kw = dict(count=20, zlimit=(-.203, .229))
        elif name == "Single winding knob":
            colour = ("cap-edge" if i != 0 else "seat-recess") if cap else "knob-cork"
            if not cap:
                kw = dict(count=20, axis=1, zlimit=(.194, .297))
        elif name == "Spool | stepped flange":
            colour = "brass-step" if cap else (
                "brass-step", "brass", "brass-lip", "winding", "brass-step",
                "brass-lip", "flange", "brass-lip")[row(24)]
            if colour in {"winding", "flange"}:
                kw = dict(count=24, zlimit={"winding": (.427,.519), "flange": (.551,.577)}[colour])
        elif name == "Spool | front hub":
            colour = ("spool-navy" if i == 0 else "spool-glint") if cap else (
                "seat-recess", "spool-navy", "spool-blue")[row(16)]
        elif name == "Forward ferrule":
            colour = "brass-step" if cap else ("brass-lip", "brass", "brass-step", "wood-end")[row(16)]
        elif name == "Rear collar":
            colour = "seat-recess" if cap else ("seat-edge", "seat-face", "seat")[row(16)]
        elif name == "Ring seat":
            colour = "seat-recess" if cap else (
                "seat", "seat-edge", "seat", "seat-edge", "seat-face", "brass-step")[row(16)]
        elif name == "Exposed neck":
            colour = "wood-end" if cap else "wood-oxblood"
        elif name.startswith("Guide "):
            colour = "brass-dark" if cap else ("brass-step", "brass", "brass-lip")[row(10)]
        elif name == "Crank axle":
            colour = "seat" if cap else ("seat-recess", "brass", "brass-lip")[row(16)]
        elif name.startswith("Bail hinge"):
            colour = "seat-edge" if cap else "seat"
        elif name == "Reel housing":
            colour = "seat-edge" if cap else (
                "seat-edge" if row(16) in (10, 11) else "seat-face" if row(16) > 11 else "seat")
        elif name == "Reel foot":
            colour = "seat-face"
        elif name == "Lure | plump fish proxy":
            colour = ("cream" if i == 0 else "fin-dark") if cap else "fish-body"
            if not cap:
                # x grows head -> tail; the artwork is stored nose at the top.
                kw = dict(count=16, axis=0, zlimit=(.491, .315))
        elif name in {"Lure | forked tail", "Lure | dorsal fin"}:
            colour = "fin-blue" if i < 2 else "fin-edge"
        elif name.startswith("Lure | eye proxy "):
            colour = "eye"
            s = int(name.rsplit(" ", 1)[1])
            kw = dict(plane=(0, 2, .353, -.015, -.0125*s, .0118))
        else:
            raise ValueError(name)
        for loop, value in zip(p.loop_indices, paint_face(o, p, colour, **kw)):
            uv.data[loop].uv = value


def light(scene, col, name, kind, pos, aim, energy, size, colour):
    ld = bpy.data.lights.new(name, kind)
    o = bpy.data.objects.new(name, ld)
    col.objects.link(o)
    o.location = pos
    o.rotation_euler = (Vector(aim)-o.location).to_track_quat("-Z", "Y").to_euler()
    ld.energy, ld.color = energy, colour
    if kind == "SUN":
        ld.angle = size
    else:
        ld.shape = "DISK"
        ld.size = size


def setup_reviews(solo, eq):
    # Review-only illumination for the unchanged *actual* Angler material,
    # keeping its existing packed painted atlas and material graph intact.
    col = bpy.data.collections.new("Minnow styling | review light only")
    eq.collection.children.link(col)
    light(eq, col, "Minnow styling | key", "SUN", (-4,-4,8), (0,0,0),
          1.68, .13, (1., .948, .885))
    light(eq, col, "Minnow styling | fill", "SUN", (5,-4,5), (0,0,0),
          .64, .22, (.87, .945, 1.))
    light(eq, col, "Minnow styling | soft bounce", "AREA", (0,-5,3), (0,0,2),
          180, 6., (1., .98, .94))
    floor = eq.objects["Rough | ground registration"]
    stage = bpy.data.materials.new("Minnow styling | slate review ground")
    stage.use_nodes = True
    bsdf = stage.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = linear("#A9ADA6")
    bsdf.inputs["Roughness"].default_value = .98
    bsdf.inputs["Specular IOR Level"].default_value = 0.
    floor.data.materials.append(stage)

    for scene in (solo, eq):
        assert all(v.material_override is None for v in scene.view_layers)
        scene.render.engine = "BLENDER_EEVEE_NEXT"
        scene.eevee.taa_render_samples = 16
        scene.render.film_transparent = True
        scene.render.image_settings.file_format = "PNG"
        scene.render.image_settings.color_mode = "RGBA"
        scene.render.filepath = "//"
        scene.view_settings.view_transform = "Standard"
        scene.view_settings.look = "None"
        scene.display.shading.color_type = "TEXTURE"
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                space = area.spaces.active
                space.shading.type = "MATERIAL"
                space.shading.use_scene_lights = True
                space.shading.use_scene_world = True
                space.shading.use_scene_lights_render = True
                space.overlay.show_overlays = False


def main(out):
    assert sha(BASE) == BASE_SHA
    if out.exists() or out.is_symlink():
        raise FileExistsError(f"Refusing to overwrite any file or link: {out}")
    bpy.ops.wm.open_mainfile(filepath=str(BASE), load_ui=True)
    bpy.context.preferences.filepaths.save_version = 0
    solo, eq = (bpy.data.scenes[n] for n in (SOLO,EQUIPPED))
    image = bpy.data.images.load(str(HERE / "minnow-pigments.png"), check_existing=False)
    image.name = "Minnow v1 | pigments (sRGB)"
    image.pack()
    image.filepath = "//minnow-pigments.png"
    atlas = make_material(ATLAS, "#90604A", image)
    graphite = make_material(WIRE, GRAPHITE)
    gold = make_material(GOLD, BAIL)
    filament = make_material(FILAMENT, LINE)

    seen = set()
    rods = (solo.collection.children["Minnow | editable components"],
            eq.collection.children["Minnow | shared component data, static fit"])
    for col in rods:
        for o in col.objects:
            if o.type not in {"MESH", "CURVE"} or o.data in seen:
                continue
            seen.add(o.data)
            assert [m.name for m in o.data.materials] == [CLAY]
            if o.type == "MESH":
                paint_mesh(o)
                mat = atlas
            elif o.name.startswith("Line |"):
                mat = filament
            elif o.name.startswith(("External bail arch", "Lure |")):
                mat = gold
            else:
                mat = graphite
            # Replace the clay appearance IN slot zero; never re-index faces,
            # append slots, or exchange/copy datablocks across the scenes.
            o.data.materials[0] = mat
    assert len(seen) == 41
    setup_reviews(solo, eq)
    bpy.context.window.scene = eq
    bpy.ops.wm.save_as_mainfile(filepath=str(out), compress=True, relative_remap=False)
    print("Approved SHA", sha(BASE), "\nStyled SHA", sha(out), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUT)
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    main(args.output.absolute())
