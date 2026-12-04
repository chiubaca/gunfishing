"""Locked fitted-boot colour study. No geometry construction, edits to inputs, or export."""
from collections import Counter
from hashlib import sha256
import json
from math import ceil, floor
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
DESIGN = HERE.parent
BASE = DESIGN / "fastening-fit-01/angler-boot-fastening-fit-01.blend"
OUT = HERE / "angler-boot-colour-preview-01.blend"
LOCK = "fb0d9f9ba4b51d6e3d4b106b3191f91a23aa4d818bbcc8b173a6e2ffe807f649"
PINS = {
    "blockout/check.py": "b522582423e602b626b14271cebd61d4451d5012c6fe73327b6be40e8dbac1ab",
    "blockout/build.py": "ae3fa215e5ccd3c3a93304cf6084889263d8fa9ac605d8b75ec285305b79deb7",
    "blockout/review.py": "acba056e5c9db63c5af62b035310bbbbc1d66476925a709ec224783d837d9808",
}
REF = DESIGN.parents[4] / "concept art/angler-locomotion/angler-boot-design-turnaround-and-material-guide.jpg"
REF_HASH = "254100c6b57c4d2be31480d45b503de3256d334b7f341c4b6059c46b74f94921"
PARTS = {
    "upper": "Boot upper • panelled last .",
    "cap": "Boot cap • forefoot reinforcement .",
    "sole": "Sole • moulded arch notch .",
    "strap": "Boot fit 01 • instep strap .",
    "buckle": "Boot fit 01 • square buckle .",
}
ROLES = {prefix + side: role for role, prefix in PARTS.items() for side in "RL"}
HIDDEN = tuple(prefix + side for prefix in (
    "Boot Cuff .", "Boot collar • structured padding .", "Boot blockout • faceted toe cap .",
    "Boot blockout • instep strap .", "Boot blockout • square buckle .", "Boot blockout • heel loop .",
) for side in "RL")
RIG = "Angler | skeleton"
# sRGB shadow, mid (the flat swatch), light. These are independent of the atlas.
PALETTE = {
    "upper": ("Leather upper", "633D2D", "805237", "976748"),
    "instep": ("Navy instep", "2D354C", "3C4B65", "4C5973"),
    "strap": ("Dark leather strap", "482D25", "5F3B2A", "754D35"),
    "cap": ("Ochre toe cap", "BE7F43", "DDA055", "F2BB73"),
    "sole": ("Rubber sole", "976134", "BD854B", "D39D60"),
    "buckle": ("Brass buckle", "A97843", "D9A65E", "F3C681"),
}
ATLAS_SLOT = "Character • illustrated colour"
MAT_PREFIX = "Boot colour preview 01 • "
LIGHT = (-.26, -.56, .79)
BREAKS = (.25, .80)
# Material boundary follows existing radial columns and closed horizontal loft rings.
# Columns wrap at the toe centre, keeping the behind-strap shaft and heel brown.
NAVY = frozenset(i*32 + j for i in range(3) for j in (*range(7), *range(26, 32))) | \
       frozenset(3*32 + j for j in (*range(6), *range(28, 32)))
POSES = [("Bind", 0), ("Walk", 18)] + [
    ("Run", start + i/4) for start in (2.75, 10.75) for i in range(7)
]
VIEWS = {
    "front": ("Bind", 0, (0, -.075, .54), (0, -7, .28), 650, 438, 2.56),
    "side": ("Bind", 0, (0, -.075, .54), (-7, 0, 0), 650, 438, 2.56),
    "three-quarter": ("Bind", 0, (0, -.075, .54), (-4.2, -7, 2.2), 650, 438, 2.56),
    "walk": ("Walk", 18, (0, 0, 1.96), (9.7, 6, 4.84), 810, 630, None),
    "portrait": ("Idle", 1, (0, 0, 2.16), (-4.2, -7, 1.45), 650, 780, 4.92),
}


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def check_inputs():
    assert digest(BASE) == LOCK and digest(REF) == REF_HASH, "Pinned source or concept changed"
    for p, h in PINS.items():
        assert digest(DESIGN/p) == h, p


def bpy_modules():
    global bpy, old, review, np, Vector
    import bpy
    import numpy as np
    from mathutils import Vector
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(DESIGN / "blockout"))
    import check as old
    import review


def load(path, ui=False):
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=ui)


def rgba_srgb(h):
    def lin(v):
        return v/12.92 if v <= .04045 else ((v + .055)/1.055)**2.4
    return tuple(lin(int(h[i:i+2], 16)/255) for i in (0, 2, 4)) + (1.,)


def material(role):
    label, *tones = PALETTE[role]
    m = bpy.data.materials.new(MAT_PREFIX + label)
    m.diffuse_color = rgba_srgb(tones[1])  # Material-colour solid mode: flat midtone only.
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    specs = [
        ("ShaderNodeNewGeometry", (-540, 40), "Evaluated smooth normal"),
        ("ShaderNodeVectorMath", (-330, 40), "Fixed study key (world)"),
        ("ShaderNodeValToRGB", (-120, 40), "Three cel bands · no texture"),
        ("ShaderNodeEmission", (175, 40), "Display colour · no glow"),
        ("ShaderNodeOutputMaterial", (390, 40), ""),
    ]
    g, dot, ramp, em, out = [nt.nodes.new(t) for t, _, _ in specs]
    for node, (_, location, desc) in zip((g, dot, ramp, em, out), specs):
        node.location, node.label = location, desc
    dot.operation = "DOT_PRODUCT"
    dot.inputs[1].default_value = Vector(LIGHT).normalized()
    cr = ramp.color_ramp
    cr.interpolation = "CONSTANT"
    cr.elements[0].position = 0.
    cr.elements[1].position = BREAKS[1]
    cr.elements.new(BREAKS[0])
    for el, h in zip(cr.elements, tones):
        el.color = rgba_srgb(h)
    nt.links.new(g.outputs["Normal"], dot.inputs[0])
    nt.links.new(dot.outputs["Value"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return m


def assign():
    mats = {role: material(role) for role in PALETTE}
    for name, role in ROLES.items():
        o = bpy.data.objects[name]
        d = o.data
        assert d.users == 1 and tuple(m.name for m in d.materials) == (ATLAS_SLOT,)
        assert o.material_slots[0].link == "DATA"
        assert all(p.material_index == 0 for p in d.polygons)
        d.materials.append(mats[role])
        if role == "upper":
            assert len(d.polygons) == 512
            for i in NAVY:  # Assert the pinned face IDs still describe the intended loft strips.
                band, col = divmod(i, 32)
                a, b = band*32 + col, band*32 + (col+1) % 32
                assert set(d.polygons[i].vertices) == {a, b, a+32, b+32}
            d.materials.append(mats["instep"])
        for p in d.polygons:
            p.material_index = 2 if role == "upper" and p.index in NAVY else 1


def value(v):
    if isinstance(v, bpy.types.ID):
        return (v.bl_rna.identifier, v.name)
    if isinstance(v, bpy.types.bpy_struct):
        return v.bl_rna.identifier
    if v is None or isinstance(v, (bool, float, int, str)):
        return v
    return tuple(value(x) for x in v)


def props(o):
    """Scalar/array and pointer RNA properties (not UI state or collections)."""
    return tuple((p.identifier, value(getattr(o, p.identifier)))
                 for p in o.bl_rna.properties
                 if p.type != "COLLECTION" and p.identifier not in {
                     "rna_type", "id_data", "original", "users", "tag", "is_updated", "dimensions",
                     "is_library_indirect", "is_evaluated", "session_uid",
                 })


def material_snapshot(m):
    nt = m.node_tree
    if not nt:
        return props(m), None
    nodes = tuple((n.name, props(n),
                   tuple((sock.identifier, value(sock.default_value))
                         for sock in n.inputs if hasattr(sock, "default_value")),
                   (props(n.color_ramp), tuple((e.position, tuple(e.color)) for e in n.color_ramp.elements))
                   if n.type == "VALTORGB" else None,
                   props(n.texture_mapping) if n.type == "TEX_IMAGE" else None)
                  for n in nt.nodes)
    links = tuple((l.from_node.name, l.from_socket.identifier, l.to_node.name, l.to_socket.identifier)
                  for l in nt.links)
    return props(m), nodes, links


def geometry_snapshot(o):
    d = o.data
    legacy = old.mesh(o)
    # Compare all original mesh fields (including weights, UVs, smooth flags, custom normals);
    # only material slots and the face material index are separated.
    attrs = []
    for attr in d.attributes:
        if attr.name == "material_index" and o.name in ROLES:
            continue
        attrs.append((attr.name, attr.domain, attr.data_type,
                      tuple(tuple((p.identifier, value(getattr(elem, p.identifier)))
                                  for p in elem.bl_rna.properties if p.identifier in {
                                      "value", "vector", "color", "uv", "byte_color",
                                  }) for elem in attr.data)))
    return (legacy[:1], legacy[2:7], tuple((p[0], p[1]) for p in legacy[7]),
            legacy[8:9], legacy[10:], attrs)


def setup_pose(action, frame):
    bpy.data.objects[RIG].data.pose_position = "REST" if action == "Bind" else "POSE"
    if action == "Bind":
        bpy.context.scene.frame_set(1)
        bpy.context.view_layer.update()
    else:
        review.pose(action, frame)


def world_digest():
    dg = bpy.context.evaluated_depsgraph_get()
    h = sha256()
    for o in sorted(bpy.context.scene.objects, key=lambda o: o.name):
        e = o.evaluated_get(dg)
        h.update(o.name.encode())
        h.update(np.array(e.matrix_world, dtype="<f4").tobytes())
        if o.type == "MESH":
            h.update(np.array([tuple(e.matrix_world @ v.co) for v in e.data.vertices],
                              dtype="<f4").tobytes())
        if o.type == "ARMATURE":
            for b in e.pose.bones:
                h.update(b.name.encode())
                h.update(np.array(b.matrix, dtype="<f4").tobytes())
    return h.hexdigest()


def inspect(path):
    load(path)
    s = bpy.context.scene
    assert s.render.fps == 24 and s.render.fps_base == 1
    _, _, arms, actions, existing_mats, textures, sockets, scene = old.snap(())
    meshes = {o.name: geometry_snapshot(o) for o in s.objects if o.type == "MESH"}
    bindings = {o.name: (tuple((ms.name, ms.link) for ms in o.material_slots),
                         tuple(p.material_index for p in o.data.polygons))
                for o in s.objects if o.type == "MESH"}
    visibility = {o.name: (o.hide_render, o.hide_viewport,
                           tuple((l.name, o.hide_get(view_layer=l), o.visible_get(view_layer=l))
                                 for l in s.view_layers if o.name in l.objects))
                  for o in s.objects}
    for n in HIDDEN:
        o = bpy.data.objects[n]
        assert o.hide_render and o.hide_get(), n
    for n in ROLES:
        o = bpy.data.objects[n]
        assert not o.hide_render and o.visible_get(), n
    tris = {}
    for n in ROLES:
        d = bpy.data.objects[n].data
        d.calc_loop_triangles()
        tris[n] = len(d.loop_triangles)
    objects = {o.name: (old.obj(o), tuple(o.color), dict(o.items())) for o in s.objects}
    mats = {n: material_snapshot(bpy.data.materials[n]) for n in existing_mats}
    static = dict(geometry=meshes, visibility=visibility, objects=objects,
                  arms=arms, actions=actions, packed_textures=textures, sockets=sockets,
                  saved_scene=(scene, s.name, s.frame_subframe, s.world.name, s.view_settings.look,
                               s.view_settings.exposure, s.view_settings.gamma),
                  collection_visibility={c.name: (c.hide_render, c.hide_viewport)
                                         for c in bpy.data.collections})
    world = {"saved pose": world_digest()}
    for action, frame in POSES:
        setup_pose(action, frame)
        world[action if action == "Bind" else f"{action} f{frame:g}"] = world_digest()
    return static, bindings, mats, world, tris


def verify():
    a, b, m, w, t = inspect(BASE)
    c, d, n, x, u = inspect(OUT)
    for k in a:
        assert a[k] == c[k], k
    assert w == x and t == u, "Evaluated positions, poses or triangle counts changed"
    assert set(n).difference(m) == {MAT_PREFIX + p[0] for p in PALETTE.values()}
    for k in m:
        assert m[k] == n[k], k
    written = {}
    for k in b:
        if k not in ROLES:
            assert b[k] == d[k], k
            continue
        role = ROLES[k]
        slots, faces = d[k]
        extras = [role] + (["instep"] if role == "upper" else [])
        assert slots == b[k][0] + tuple((MAT_PREFIX + PALETTE[r][0], "DATA") for r in extras)
        assert all(idx == (2 if role == "upper" and i in NAVY else 1) for i, idx in enumerate(faces))
        counts = Counter(faces)
        written[k] = dict(triangles=t[k], faces_by_new_material={r: counts[i+1] for i,r in enumerate(extras)})
    check_inputs()
    write_json(HERE/"validation.json", dict(
        blender=bpy.app.version_string, source_sha256=LOCK, candidate_sha256=digest(OUT),
        recipe_sha256=digest(Path(__file__)),
        pinned_script_dependencies=PINS, concept_sha256=REF_HASH, fps=24,
        static_checks=list(a), matched_source_materials=list(m),
        all_nonboot_mesh_material_bindings_match=True, packed_image_records=a["packed_textures"],
        hidden_trim=list(HIDDEN), actions=list(a["actions"]), boot_material_assignments=written,
        pose_sha256_original_equals_reopened_preview=w,
        cameras=VIEWS, perspective_vertical_fov_deg=41,
    ))
    print("Saved candidate verified:", digest(OUT))


def stage():
    load(BASE, ui=True)
    assign()
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT), compress=True)
    verify()


def render(folder):
    checks = json.loads((HERE/"validation.json").read_text())
    assert digest(OUT) == checks["candidate_sha256"] and digest(Path(__file__)) == checks["recipe_sha256"]
    folder.mkdir(parents=True, exist_ok=True)
    for label, path in (("clay", BASE), ("colour", OUT), ("atlas-control", BASE)):
        load(path)
        s = bpy.context.scene
        if label == "clay":
            s, cam = review.setup()
            views = ("front", "side", "three-quarter", "walk")
        else:
            # Same source material, lights, world, display transform and outlines on the nonboots.
            # Transparent film is composited onto the clay background after render.
            for o in s.objects:
                if o.name.startswith(("Rod and reel", "Back net")):
                    o.hide_render = True
            s.render.film_transparent = True
            s.render.resolution_percentage = 100
            s.render.image_settings.file_format = "PNG"
            s.render.image_settings.color_mode = "RGBA"
            s.render.image_settings.color_depth = "8"
            cam = bpy.data.objects.new("Review only", bpy.data.cameras.new("Review only"))
            s.collection.objects.link(cam)
            s.camera = cam
            views = VIEWS if label == "colour" else ("portrait",)
        for name in views:
            action, frame, target, direction, width, height, span = VIEWS[name]
            setup_pose(action, frame)
            review.render(s, cam, folder / f"{label}-{name}.png",
                          target, direction, width, height, span)
            if label == "colour" and name == "portrait":
                from bpy_extras.object_utils import world_to_camera_view
                bpy.context.view_layer.update()
                dg = bpy.context.evaluated_depsgraph_get()

                def projected_bounds(objects):
                    pts = [world_to_camera_view(s, cam, e.matrix_world @ v.co)
                           for o in objects for e in [o.evaluated_get(dg)] for v in e.data.vertices]
                    xs, ys = [p.x*width for p in pts], [(1-p.y)*height for p in pts]
                    return [floor(min(xs)), floor(min(ys)), ceil(max(xs)), ceil(max(ys))]

                write_json(folder/"portrait-bounds.json", dict(
                    boot=projected_bounds([bpy.data.objects[n] for n in ROLES]),
                    character=projected_bounds([o for o in s.objects if o.type == "MESH"
                                                and not o.hide_render]),
                ))
    check_inputs()
    assert digest(OUT) == checks["candidate_sha256"]


def sheets(folder):
    from PIL import Image, ImageChops, ImageDraw, ImageFont
    checks = json.loads((HERE/"validation.json").read_text())
    assert digest(OUT) == checks["candidate_sha256"]
    fg, dim, frame = "#F1F0EB", "#C3CBCB", "#20282A"
    fontpath = "/usr/share/fonts/truetype/dejavu/DejaVuSans"
    canvas = Image.open(folder/"clay-front.png").convert("RGB").getpixel((1, 1))

    def view(mode, name):
        img = Image.open(folder / f"{mode}-{name}.png")
        if mode == "clay":
            return img.convert("RGB")
        return Image.alpha_composite(Image.new("RGBA", img.size, (*canvas, 255)),
                                     img.convert("RGBA")).convert("RGB")

    def text(draw, xy, label, size=18, bold=False, fill=fg):
        f = ImageFont.truetype(fontpath + ("-Bold" if bold else "") + ".ttf", size)
        draw.text(xy, label, font=f, fill=fill)

    close = Image.new("RGB", (1360, 1676), frame)
    draw = ImageDraw.Draw(close)
    text(draw, (20, 14), "Angler boots / colour preview 01", 30, True)
    text(draw, (20, 58), "Static bind · exact fitted geometry · palette and grouping only", 19, fill=dim)
    for i, label in enumerate(("FITTED / NEUTRAL CLAY", "FITTED / COLOUR STUDY")):
        text(draw, (20 + 670*i, 96), label, 18, True)
    for i, (name, title) in enumerate((
        ("front", "Front"), ("side", "True side"), ("three-quarter", "Front three-quarter")
    )):
        y = 125 + 468*i
        text(draw, (20, y), title, 17, True)
        for j, mode in enumerate(("clay", "colour")):
            close.paste(view(mode, name), (20 + 670*j, y + 25))
    text(draw, (20, 1534), "Boot study swatches / unshaded midtones", 17, True)
    for i, (label, _, mid, _) in enumerate(PALETTE.values()):
        x = 20 + i*220
        draw.rectangle((x, 1563, x+200, 1593), fill="#"+mid)
        text(draw, (x, 1600), label, 16)
        text(draw, (x, 1623), "#"+mid, 14, fill=dim)
    text(draw, (20, 1649), "No cuff or heel loop restored. Fastening and bare shaft remain as fitted.", 15, fill=dim)
    close.save(HERE/"colour-sheet.png")

    # Full portrait is an additional look check, not a gameplay camera.
    context = Image.new("RGB", (1179, 999), frame)
    draw = ImageDraw.Draw(context)
    text(draw, (20, 14), "Angler boots / in character", 30, True)
    text(draw, (20, 57), "Original character atlas and socks · stills only, no runtime playback", 19, fill=dim)
    text(draw, (20, 105), "Walk f18 / Riverside-distance camera approximation", 16, True)
    text(draw, (509, 105), "Idle f1 / full-character colour", 19, True)
    for i, (mode, label) in enumerate((("clay", "FITTED / CLAY"), ("colour", "FITTED / COLOUR"))):
        y = 137 + i*402
        text(draw, (20, y), label, 15, True)
        im = view(mode, "walk").resize((469,365), Image.Resampling.LANCZOS)
        context.paste(im, (20, y+23))
    context.paste(view("colour", "portrait"), (509, 160))
    text(draw, (20, 951), "Gameplay-distance stills do not clear the known fastening defect.", 17, fill=dim)
    context.save(HERE/"character-context.png")

    # Compare original colours in an otherwise identical Eevee render, not
    # against the clay lighting. Allow 3 px for AA/outlines on the boot envelope.
    p = view("atlas-control", "portrait")
    q = view("colour", "portrait")
    box = ImageChops.difference(p, q).getbbox()
    projection = json.loads((folder/"portrait-bounds.json").read_text())
    x0, y0, x1, y1 = projection["boot"]
    assert box and (box[0] >= x0-3 and box[1] >= y0-3 and box[2] <= x1+3 and box[3] <= y1+3), box
    x0, y0, x1, y1 = projection["character"]
    assert x0 > 0 and y0 > 0 and x1 < p.width and y1 < p.height, "Portrait framing crops character"
    checks["portrait_render_check"] = dict(
        resolution=p.size, differing_pixel_bbox_XYXY=box, projected_bbox_XYXY=projection,
        pixels_identical_outside_projected_boot_rectangle_with_3px_padding=True)
    write_json(HERE/"validation.json", checks)


if __name__ == "__main__":
    cmd, *args = sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else sys.argv[1:]
    check_inputs()
    if cmd == "sheets":
        sheets(Path(args[0]))
    else:
        bpy_modules()
        if cmd == "stage":
            stage()
        elif cmd == "verify":
            verify()
        elif cmd == "render":
            render(Path(args[0]))
        else:
            raise ValueError(cmd)
