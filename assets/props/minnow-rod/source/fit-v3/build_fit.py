"""Neutral Minnow static fit v3. From the repository root:

blender -b --factory-startup -t 6 --python-exit-code 1 \
  --python assets/props/minnow-rod/source/fit-v3/build_fit.py

Requires Blender 4.5 and system Python/Pillow. Pose targets are stored in
pose.json; no optimizer, keyframes, new hand controls, or runtime export.
"""
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent
INPUT = SOURCE / "fit-v2/minnow-fit-v2.blend"
V1 = SOURCE / "minnow-blockout-v1.blend"
OUT = SOURCE.parent / "review/fit-v3"
sys.dont_write_bytecode = True
sys.path.insert(0, str(SOURCE))

LABELS = {
    "reference-angle": ("HOLD / REFERENCE ANGLE", "Overhand above the working hand · see reverse for pads"),
    "front": ("FRONT / ORTHOGRAPHIC", "Both hands · actor facing camera"),
    "side": ("SIDE / ORTHOGRAPHIC", "Both hands · Angler's left side"),
    "top": ("TOP / ORTHOGRAPHIC", "Both hands · plan view"),
    "equipped-gameplay": ("GAMEPLAY / THREE QUARTER", "Native Angler scale · heading chosen to read the shaft"),
    "right-overhand": ("RIGHT / OVERHAND", "Left glove and body hidden to expose the grip"),
    "right-underwrap": ("RIGHT / UNDERNEATH", "Opposite side shows the four fingers and the cork"),
    "left-dorsal": ("LEFT / OUTBOARD", "Back of glove · only left arm and mechanism shown"),
    "left-pads": ("LEFT / PAD SIDE", "Reverse to expose the index and thumb at the actual knob"),
}


def compose(raw):
    from PIL import Image
    import make_review_plates as plates

    plates.OUT, plates.LABELS = OUT, LABELS
    images = {}
    for name in LABELS:
        with Image.open(raw / f"{name}.png") as png:
            fg = png.convert("RGBA")
            images[name] = Image.alpha_composite(
                Image.new("RGBA", fg.size, plates.CARD), fg).convert("RGB")
        plates.safe_save(plates.panel(images[name], name), name)

    def p(name, w, h):
        return plates.panel(images[name], name, (w, h))

    plates.safe_save(plates.sheet(
        "MINNOW / STATIC FIT V3",
        "Neutral pose · one crank position · equipment-only attachment offset",
        [[p("reference-angle", 744, 560), p("equipped-gameplay", 652, 560)],
         [p("front", 459, 399), p("side", 459, 399), p("top", 460, 399)],
         [p("right-overhand", 689, 462), p("right-underwrap", 707, 462)],
         [p("left-dorsal", 689, 462), p("left-pads", 707, 462)]]), "contact-sheet-fit")


if __name__ == "__main__" and len(sys.argv) == 3 and sys.argv[1] == "--compose":
    compose(Path(sys.argv[2]))
    sys.exit(0)

import bpy
from mathutils import Matrix, Quaternion, Vector as V
from mathutils.bvhtree import BVHTree

from build_blockout import (
    BUTT, CORK_END, CORK_START, KNOB, SHAFT, TIP, X, Y, Z, bind, orient, render,
    safe_path, select_view, side_of, surface, swing, view, whole_view,
)

# Load by explicit filename: this script deliberately shares the build_fit name.
from importlib.util import spec_from_file_location, module_from_spec
spec = spec_from_file_location("fit_v2_helpers", SOURCE / "fit-v2/build_fit.py")
v2 = module_from_spec(spec)
spec.loader.exec_module(v2)

I = Matrix.Identity(4)
PIVOT_NAME = "Minnow | fit-v3 attachment offset"
REFERENCE_VIEW = V((-.85, -.52, -.18)).normalized()


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rows(m):
    return [list(row) for row in m]


def mdelta(a, b):
    return max(abs(x-y) for u, v in zip(a, b) for x, y in zip(u, v))


def world(o):
    return o.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world.copy()


def socket_attachment(hook):
    return hook.parent.name, hook.parent_type, hook.parent_bone, rows(hook.matrix_parent_inverse), rows(hook.matrix_basis)


def relative_socket(rig, hook):
    return (rig.matrix_world @ rig.pose.bones["hand.R"].matrix).inverted() @ world(hook)


def rig_signature(rig):
    return v2.digest([
        (b.name, b.parent.name if b.parent else None, rows(b.matrix_local), b.length,
         b.use_deform, b.use_connect, b.inherit_scale, b.use_local_location,
         [(c.name, c.type) for c in rig.pose.bones[b.name].constraints]) for b in rig.data.bones
    ])


def hero_signature(items):
    return v2.digest([
        (o.name, o.data.name, o.parent.name, rows(o.matrix_parent_inverse), rows(o.matrix_basis),
         [s.name for s in o.material_slots],
         [(m.name, m.type, m.object.name if m.object else None, m.use_vertex_groups,
           m.use_bone_envelopes, m.use_deform_preserve_volume)
          if m.type == "ARMATURE" else (m.name, m.type) for m in o.modifiers],
         [g.name for g in o.vertex_groups],
         [(list(v.co), [(g.group, g.weight) for g in v.groups]) for v in o.data.vertices],
         [list(f.vertices) for f in o.data.polygons],
         [(layer.name, [list(uv.uv) for uv in layer.data]) for layer in o.data.uv_layers])
        for o in sorted(items, key=lambda ob: ob.name)
    ])


def rod_signature(items, parent, drop):
    """Compare component data and local transforms, ignoring only the new
    parent name at the equipped root and the existing gravity alignment."""
    def geometry(o):
        if o.type == "MESH":
            return ([list(v.co) for v in o.data.vertices], [list(f.vertices) for f in o.data.polygons])
        if o.type == "CURVE":
            d = o.data
            return (d.bevel_depth, d.bevel_resolution, d.use_fill_caps,
                    [(s.type, s.use_cyclic_u, [(list(p.co), p.radius, p.tilt) for p in s.points])
                     for s in d.splines])
    return v2.digest([
        (o.name, o.data.name if o.data else None, "@equipped-root" if o.parent == parent
         else o.parent.name if o.parent else None,
         rows(o.matrix_parent_inverse),
         (list(o.location), list(o.scale)) if o == drop else rows(o.matrix_basis),
         [s.name for s in o.material_slots], [(m.name, m.type, m.width, m.segments) for m in o.modifiers],
         geometry(o)) for o in sorted(items, key=lambda ob: ob.name)
    ])


def apply_hand(rig, cfg, side):
    p = rig.pose.bones
    wrist, elbow = (V(cfg[name + side]) for name in ("wrist", "elbow"))
    # Reset the arm-chain basis rotations being authored, so limb
    # swing is not dependent on the conditioning pose's roll from v2.
    for key in ("upper_arm", "forearm", "hand"):
        b = p[f"{key}.{side}"]
        b.rotation_mode = "QUATERNION"
        b.rotation_quaternion = Quaternion()
    bpy.context.view_layer.update()
    v2.arm(p, side, wrist, elbow=elbow)
    palm = Matrix(cfg["basis" + side]).to_quaternion()
    orient(p[f"hand.{side}"], palm @ bind(p[f"hand.{side}"]))
    for key, rotation in cfg["angles" + side].items():
        b = p[f"{key}.{side}"]
        rv = V(rotation)
        q = Quaternion(rv.normalized(), rv.length) if rv.length else Quaternion()
        orient(b, palm @ q @ bind(b))


def fit(rig, hook, drop, cfg):
    apply_hand(rig, cfg, "R")
    apply_hand(rig, cfg, "L")
    scene = bpy.context.scene
    rod = Matrix(cfg["rod_world_basis"]).to_quaternion().to_matrix().to_4x4()
    rod.translation = V(cfg["rod_world_origin"])
    offset = world(hook).inverted() @ rod
    pivot = bpy.data.objects.new(PIVOT_NAME, None)
    next(c for c in scene.collection.children if c.name.startswith("Minnow | shared")).objects.link(pivot)
    pivot.empty_display_type = "ARROWS"
    pivot.empty_display_size = .10
    pivot.parent = hook
    pivot.parent_type = "OBJECT"
    pivot.matrix_parent_inverse = I
    pivot.matrix_basis = offset
    pivot["Axes"] = "Minnow only: +Z to tip; +X reel side; +Y crank side. Basis maps rod to socket."
    for o in list(hook.children):
        if o != pivot:
            o.parent = pivot  # Preserve the original matrix_basis and matrix_parent_inverse.
    bpy.context.view_layer.update()
    drop.rotation_quaternion = X.rotation_difference((world(pivot).to_3x3().inverted() @ -Z).normalized())
    bpy.context.view_layer.update()
    assert mdelta(world(pivot), rod) < 3e-6
    return pivot


def part(objects, name):
    return next(o for o in objects if o.name.startswith(name))


def grip(objects, side):
    return [o for o in objects if v2.grip(o) and side_of(o) == side]


def summary(geo, target, steps=20):
    """Numerically bounded sample, not continuous exact contact/collision."""
    deep, near = (math.inf, None, None, None), math.inf
    n = neg = 0
    for p in v2.samples(geo, steps=steps):
        q, norm, _, distance = target.find_nearest(p)
        signed = math.copysign(distance, norm.dot(p-q))
        if signed < deep[0]:
            deep = signed, p, q, norm
        near = min(near, distance)
        n += 1
        neg += signed < 0
    g, p, q, norm = deep
    return {"minimum_signed_sample_BU": g, "closest_sample_unsigned_BU": near,
            "deepest_source_xyz_rod_BU": list(p), "nearest_surface_xyz_rod_BU": list(q),
            "surface_normal_rod": list(norm), "fraction_negative_samples": neg/n}


def extent(points):
    return [max(p[i] for p in points)-min(p[i] for p in points) for i in range(3)]


def short_angle_degrees(q):
    return math.degrees(min(q.angle, math.tau-q.angle))


def measure(rig, root, hero, equipment, baseline_shape):
    m = world(root)
    inv = m.inverted()
    basis = m.to_3x3()
    planes_up = basis.inverted() @ Z
    radial_up = V((planes_up.x, planes_up.y, 0))
    coords = {o: surface(o, inv) for o in hero + equipment}
    trees = {o: v2.tree(g) for o, g in coords.items()}
    right, left = (grip(hero, s) for s in ("R", "L"))
    cork, knob = (part(equipment, n) for n in ("Cork profile", "Single winding knob"))
    lindex, lthumb = (part(left, n) for n in ("Digit 0 • tip", "Thumb • exposed"))
    contacts = {}
    for label, o, bone in (("index", lindex, "digit1.L"), ("thumb", lthumb, "thumb.L")):
        c = contacts[label] = summary(coords[o], trees[knob])
        b = rig.pose.bones[bone]
        h, t = (inv @ (rig.matrix_world @ point) for point in (b.head, b.tail))
        c["fraction_along_bone"] = (V(c["deepest_source_xyz_rod_BU"])-h).dot(t-h)/(t-h).length_squared

    def rad(contact, center, axis):
        v = V(contact["nearest_surface_xyz_rod_BU"])-center
        return (v-v.dot(axis)*axis).normalized()

    ri, rt = (rad(c, KNOB, Y) for c in contacts.values())
    ni, nt = (V(c["surface_normal_rod"]) for c in contacts.values())
    rfit = {}
    for o in right:
        center = v2.center(coords[o][0])
        c = summary(coords[o], trees[cork])
        rfit[o.name] = {"center_xyz_rod_BU": list(center),
                        "center_above_shaft_at_same_axial_station_BU": center.dot(radial_up),
                        "contact_above_shaft_at_same_axial_station_BU": V(c["nearest_surface_xyz_rod_BU"]).dot(radial_up),
                        "cork": c}
    right_cuff = part([o for o in hero if side_of(o) == "R"], "Glove • squared")
    right_cuff_to_cork = summary(coords[right_cuff], trees[cork])
    thumb_r = part(right, "Thumb • exposed")
    rthumb = rad(rfit[thumb_r.name]["cork"], V((0, 0, 0)), Z)
    opposed = {}
    for o in right:
        if not (o.name.startswith("Digit") and "tip" in o.name):
            continue
        info = rfit[o.name]
        opposed[o.name] = rthumb.dot(rad(info["cork"], V((0, 0, 0)), Z))

    allowed, other = {}, {}
    for q in equipment:
        for o in hero:
            if n := len(trees[q].overlap(trees[o])):
                d = allowed if ((o in right and q == cork) or (q == knob and o in (lindex, lthumb))) else other
                d.setdefault(q.name, {})[o.name] = n
    interhand = {o.name: hits for o in left if (hits := {
        a.name: n for a in right if (n := len(trees[o].overlap(trees[a])))})}
    cross_pads = {}
    for s, hand in (("R", right), ("L", left)):
        pads = [o for o in hand if "tip" in o.name]
        cross_pads[s] = {f"{a.name} / {b.name}": n for i, a in enumerate(pads)
                         for b in pads[i+1:] if (n := len(trees[a].overlap(trees[b])))}

    left_clearance = {}
    for o in left:
        if o in (lindex, lthumb):
            continue
        # Compare the real pad/sleeve surfaces to the whole nearby tackle,
        # not only the knob. This is an unsigned sampled clearance; use the
        # surface overlaps and signed knob check as separate intersection tests.
        choices = [q for q in equipment if q.name.startswith(
            ("Single", "Crank", "Spool", "Reel", "External bail", "Bail hinge", "Cork", "Rear collar", "Ring seat"))]
        points = list(v2.samples(coords[o], steps=5))
        gap, blocker = min((min(trees[q].find_nearest(p)[3] for p in points), q.name) for q in choices)
        left_clearance[o.name] = {"closest_mechanism_part": blocker, "sample_gap_BU": gap,
                                  "knob_signed_min_BU": summary(coords[o], trees[knob], 8)["minimum_signed_sample_BU"]}

    p = rig.pose.bones
    joints = {}
    for s in ("R", "L"):
        arm, fore, hand = (p[f"{n}.{s}"] for n in ("upper_arm", "forearm", "hand"))
        delta = (rig.matrix_world @ hand.head)-(m @ KNOB)
        deform = hand.matrix @ hand.bone.matrix_local.inverted()
        dorsal = (rig.matrix_world.to_3x3() @ deform.to_3x3() @ Z).normalized()
        joints[s] = {
            "elbow_inside_angle_deg": math.degrees((arm.head-arm.tail).angle(fore.tail-fore.head)),
            "wrist_break_from_forearm_deg": math.degrees((fore.tail-fore.head).angle(hand.tail-hand.head)),
            "wrist_world_BU": list(rig.matrix_world @ hand.head), "elbow_world_BU": list(rig.matrix_world @ fore.head),
            "glove_back_normal_world": list(dorsal), "wrist_z_minus_knob_world_BU": delta.z,
            "wrist_outboard_of_knob_along_crank_axis_BU": delta.dot(basis @ Y),
            "wrist_z_minus_elbow_world_BU": (hand.head-fore.head).z,
            "digit_flex_from_palm_bind_deg": {
                k: short_angle_degrees((b.matrix @ b.bone.matrix_local.inverted()).to_quaternion()
                                       .rotation_difference(deform.to_quaternion()))
                for k in [f"digit{i}" for i in range(1, 5)] + ["thumb"] for b in [p[f"{k}.{s}"]]},
        }
    lshape = finger_read(rig, left)
    housing = v2.center(coords[part(equipment, "Reel housing")][0])
    spool = v2.center(coords[part(equipment, "Spool | stepped flange")][0])
    hand_r = p["hand.R"]
    tip_in_hand_plane = (rig.matrix_world @ hand_r.matrix @ hand_r.bone.matrix_local.inverted()
                         ).to_3x3().inverted() @ basis @ Z
    crank_axis_origin = V((.270, 0, .319))  # From the accepted axle construction.
    throw = KNOB-crank_axis_origin
    return {
        "scope": "One actual crank position, no crank-cycle or motion claim.",
        "sampling": "Evaluated Blender triangles. Signed nearest triangle to closed cork/knob, using outward "
                    "normal; 20 barycentric subdivisions per source triangle for primary contacts. "
                    "Negative = inside. Other overlaps are BVH triangle crossings, not a containment proof.",
        "knob": {"center_xyz_rod_BU": list(KNOB), "size_rod_xyz_BU": extent(coords[knob][0]),
                 "axis_rod": list(Y), "single_crank_angle": "Unchanged from v2; crank components not rotated",
                 "crank_angle_deg_from_rod_plus_Z_toward_plus_X": math.degrees(math.atan2(throw.x, throw.z)),
                 "crank_axis_origin_rod_BU": list(crank_axis_origin),
                 "crank_throw_radius_BU": math.hypot(throw.x, throw.z),
                 "pads": contacts, "pad_radial_dot": ri.dot(rt), "pad_radial_angle_deg": math.degrees(ri.angle(rt)),
                 "pad_surface_normal_dot": ni.dot(nt),
                 "contact_separation_BU": (V(contacts["index"]["nearest_surface_xyz_rod_BU"])
                                           -V(contacts["thumb"]["nearest_surface_xyz_rod_BU"])).length},
        "right_grip": rfit, "right_thumb_vs_each_finger_contact_radial_dot": opposed,
        "right_cuff_to_cork": right_cuff_to_cork,
        "left_nonpinch_clearance": left_clearance,
        "left_relaxed_finger_shape": {"v2": baseline_shape, "v3": lshape},
        "arms": joints,
        "rod": {"world_origin_BU": list(m.translation), "tip_axis_world": list(basis @ Z),
                "underslung_axis_world": list(basis @ X), "crank_axis_world": list(basis @ Y),
                "spool_axis_in_rod_space": list(Z), "crank_and_knob_axis_in_rod_space": list(Y),
                "tip_axis_rise_deg": math.degrees(math.asin((basis @ Z).z)),
                "housing_height_relative_to_shaft_at_same_axial_station_BU": housing.dot(radial_up),
                "spool_height_relative_to_shaft_at_same_axial_station_BU": spool.dot(radial_up),
                "axial_butt_to_tip_BU": TIP-BUTT,
                "evaluated_axial_butt_to_tip_BU": max(v.z for v in coords[part(equipment, "Blank | bowed")][0])
                - min(v.z for v in coords[part(equipment, "Butt cap")][0]),
                "rod_center_chord_BU": (V((SHAFT[-1][1], 0, TIP))-Z*BUTT).length,
                "cork_length_BU": CORK_END-CORK_START,
                "cork_maximum_outer_diameter_BU": max(extent(coords[cork][0])[:2]),
                "cork_axis_in_right_palm_plane_deg_from_across_palm": math.degrees(math.atan2(
                    abs(tip_in_hand_plane.x), abs(tip_in_hand_plane.y))),
                "fitted_gravity_drop_direction_world": list(
                    (world(part(equipment, "Line | static drop")).to_3x3() @ X).normalized())},
        "intended_contact_triangle_pairs": allowed,
        "other_equipment_angler_triangle_pairs": other,
        "left_right_hand_triangle_pairs": interhand,
        "cross_digit_exposed_pad_triangle_pairs_within_each_hand": cross_pads,
    }


def finger_read(rig, left):
    p = rig.pose.bones["hand.L"]
    inv = p.bone.matrix_local @ p.matrix.inverted() @ rig.matrix_world.inverted()
    centers = {str(i+1): v2.center(surface(part(left, f"Digit {i} • tip"), inv)[0]) for i in range(1, 4)}
    wrist = p.bone.head_local
    return {"middle_ring_pinky_tip_center_span_across_palm_BU": extent(list(centers.values()))[1],
            "middle_ring_pinky_forward_from_wrist_toward_knuckles_BU": {n: q.x-wrist.x for n, q in centers.items()},
            "middle_ring_pinky_centers_xyz_hand_bind_BU": {n: list(q-wrist) for n, q in centers.items()}}


def pictures(scene, rig, root, hero, equipment):
    camcol = next(c for c in scene.collection.children if c.name.startswith("Review | cameras"))
    cameras = {}
    close = [v for o in grip(hero, "L")+grip(hero, "R") + [
        part(equipment, "Cork"), part(equipment, "Spool | stepped"), part(equipment, "Single winding")]
             for v in surface(o)[0]]
    cameras["reference-angle"] = whole_view("V3 • Reference angle", camcol, scene, (1080, 816),
                                            close, REFERENCE_VIEW, Z, 1.30)
    for key, direct, up in (("front", -Y, Z), ("side", X, Z), ("top", Z, Y)):
        cameras[key] = whole_view(f"V3 • {key.title()}", camcol, scene, (920, 800), close,
                                  direct, up, 1.24)
    cameras["equipped-gameplay"] = whole_view("V3 • Gameplay", camcol, scene, (1160, 870),
                                              [v for o in hero+equipment for v in surface(o)[0]],
                                              (-.88, -.53, .43), Z, 1.17)
    m = world(root)
    p = rig.pose.bones["hand.L"]
    lback = (rig.matrix_world @ p.matrix @ p.bone.matrix_local.inverted()).to_3x3() @ Z
    for key, side, direction in (
        ("right-overhand", "R", m.to_3x3() @ V((-.55, -.90, .05))),
        ("right-underwrap", "R", m.to_3x3() @ V((.94, -.53, -.38))),
        ("left-dorsal", "L", lback + m.to_3x3() @ V((.12, .12, .16))),
        ("left-pads", "L", m.to_3x3() @ V((.38, -.58, 1.))),
    ):
        arm = [o for o in hero if side_of(o) == side and o.name.startswith("Glove •")]
        nearby = ("Cork", "Rear collar") if side == "R" else ("Single winding", "Crank lever", "Spool | stepped")
        close_parts = grip(hero, side)+arm+[part(equipment, name) for name in nearby]
        cameras[key] = whole_view(f"V3 • {key}", camcol, scene, (1120, 750),
                                  [v for o in close_parts for v in surface(o)[0]], direction, Z, 1.21)
    with tempfile.TemporaryDirectory(prefix="minnow-v3-plates-", dir="/tmp/opencode") as td:
        raw = Path(td)
        for key, cam in cameras.items():
            side = "R" if key.startswith("right-") else "L" if key.startswith("left-") else None
            hidden = []
            if side:
                for o in hero:
                    if side_of(o) != side or not o.name.startswith(
                            ("Arm •", "Sleeve •", "Glove •", "Fingerless palm", "Digit ", "Thumb •")):
                        hidden.append(o)
                        o.hide_render = True
            try:
                render(scene, cam, raw, key)
            finally:
                for o in hidden:
                    o.hide_render = False
        subprocess.run(["python3", "-B", str(__file__), "--compose", str(raw)], check=True)
    select_view(scene, cameras["equipped-gameplay"])
    bpy.context.view_layer.objects.active = rig


def main():
    safe_path(HERE)
    safe_path(OUT).mkdir(parents=True, exist_ok=True)
    baseline = {p: sha(p) for p in (INPUT, V1)}
    bpy.ops.wm.open_mainfile(filepath=str(INPUT), load_ui=False)
    s = bpy.data.scenes["02 | Angler static fit"]
    bpy.context.window.scene = s
    s.frame_set(1)
    bpy.context.view_layer.update()
    rig, hook = (bpy.data.objects[n] for n in ("Angler | skeleton", "Rod | grip socket"))
    assert hook.parent == rig and hook.parent_type == "BONE" and hook.parent_bone == "hand.R"
    before_socket, local = socket_attachment(hook), relative_socket(rig, hook)
    cs = bpy.data.collections["Minnow | editable components"]
    drop = part(hook.children, "Hanging set | tip departure")
    parts = list(cs.objects)+list(hook.children_recursive)
    mesh = [o for o in rig.children if o.type == "MESH"]
    hero = [o for o in mesh if not o.hide_render]
    vis = {o.name: o.hide_render for o in mesh}
    rig_hash, mesh_hash, rod_hash = rig_signature(rig), hero_signature(mesh), rod_signature(parts, hook, drop)
    untouched = {b.name: rows(b.matrix_basis) for b in rig.pose.bones
                 if not b.name.startswith(("upper_arm.", "forearm.", "hand.", "digit", "thumb."))}
    left_shape = finger_read(rig, grip(hero, "L"))
    cfg = json.loads((HERE/"pose.json").read_text())
    pivot = fit(rig, hook, drop, cfg)
    delta = mdelta(local, relative_socket(rig, hook))
    assert socket_attachment(hook) == before_socket and delta < 2e-6
    assert rig_signature(rig) == rig_hash and hero_signature(mesh) == mesh_hash
    assert rod_signature(parts, pivot, drop) == rod_hash
    assert all(rows(rig.pose.bones[n].matrix_basis) == q for n, q in untouched.items())
    assert not bpy.data.actions and not rig.animation_data and not s.animation_data
    equipment = [o for o in pivot.children_recursive if o.type in ("MESH", "CURVE")]
    data = measure(rig, pivot, hero, equipment, left_shape)
    data["reference_angle"] = {
        "source": "concept art/minnow-rod/minnow-rod-grip-front-side-top.jpg",
        "projection": "Orthographic at a fixed angle; no pose, focal length or scale changes between views.",
        "camera_direction_from_subject_world": list(REFERENCE_VIEW),
        "left_glove_dorsal_dot_to_camera": V(data["arms"]["L"]["glove_back_normal_world"]).dot(REFERENCE_VIEW),
        "right_glove_dorsal_dot_to_camera": V(data["arms"]["R"]["glove_back_normal_world"]).dot(REFERENCE_VIEW),
    }
    data["invariants"] = {
        "input_blend_sha256": {p.name: sig for p, sig in baseline.items()},
        "socket_parent_link_and_stored_matrices_unchanged": True,
        "socket_matrix_hand_relative_before": rows(local),
        "socket_matrix_hand_relative_max_abs_delta": delta,
        "offset_convention": "Row-major listing of Blender column-vector transform. "
                             "rod_world = socket_world @ offset @ rod_point. "
                             "Translation occupies the last column; child matrix_parent_inverse is identity.",
        "offset_matrix_rod_to_socket": rows(pivot.matrix_basis),
        "offset_scale_xyz": list(pivot.scale),
        "offset_rotation_determinant": pivot.matrix_basis.to_3x3().determinant(),
        "rig_rest_hierarchy_sha256": rig_hash,
        "angler_mesh_data_topology_uvs_weights_and_links_sha256": mesh_hash,
        "rod_component_geometry_and_local_transforms_sha256": rod_hash,
        "only_rod_component_local_transform_exception": "Existing tip hanging set re-aligned to world -Z; "
                                                        "same local departure pivot, lengths and geometry.",
        "non_arm_hand_pose_matrices_identical": True, "actions": len(bpy.data.actions),
    }
    # Quantitative flags stay in the evidence even if a visual gate remains
    # open. These do not substitute for inspecting the actual hand shapes.
    c = data["knob"]
    r = data["right_grip"]
    l_new = data["left_relaxed_finger_shape"]["v3"]
    fwd = "middle_ring_pinky_forward_from_wrist_toward_knuckles_BU"
    span = "middle_ring_pinky_tip_center_span_across_palm_BU"
    data["static_checks"] = {
        "both_knob_pads_within_shallow_contact_band_-0.006_to_0.002_BU":
            all(-.006 <= p["minimum_signed_sample_BU"] <= .002 for p in c["pads"].values()),
        "pad_contacts_on_opposing_radials_dot_below_minus_0.65": c["pad_radial_dot"] < -.65,
        "right_palm_center_above_max_cork_radius":
            r[part(grip(hero, "R"), "Fingerless palm").name]["center_above_shaft_at_same_axial_station_BU"] > .062,
        "four_right_tip_centers_below_shaft":
            all(d["center_above_shaft_at_same_axial_station_BU"] < 0 for n, d in r.items()
                if n.startswith("Digit") and "tip" in n),
        "right_thumb_opposes_at_least_two_right_finger_cork_radials":
            sum(dot < -.45 for dot in data["right_thumb_vs_each_finger_contact_radial_dot"].values()) >= 2,
        "right_cork_no_sample_deeper_than_0.010_BU":
            min(d["cork"]["minimum_signed_sample_BU"] for d in r.values()) >= -.010,
        "reel_below_shaft":
            all(data["rod"][f"{p}_height_relative_to_shaft_at_same_axial_station_BU"] < -.10
                for p in ("housing", "spool")),
        "no_other_equipment_angler_surface_crossings": not data["other_equipment_angler_triangle_pairs"],
        "no_interhand_surface_crossings": not data["left_right_hand_triangle_pairs"],
        "no_exposed_cross_digit_surface_crossings": not any(data["cross_digit_exposed_pad_triangle_pairs_within_each_hand"].values()),
        "left_wrist_below_and_outboard_of_knob":
            data["arms"]["L"]["wrist_z_minus_knob_world_BU"] < -.07
            and data["arms"]["L"]["wrist_outboard_of_knob_along_crank_axis_BU"] > .09,
        "left_wrist_rises_from_elbow_and_dorsal_faces_reference_camera":
            data["arms"]["L"]["wrist_z_minus_elbow_world_BU"] > 0
            and data["reference_angle"]["left_glove_dorsal_dot_to_camera"] > .5,
        "left_relaxed_tips_tucked_without_extra_spread_vs_v2":
            all(l_new[fwd][key] < old-.15 for key, old in left_shape[fwd].items())
            and l_new[span] <= left_shape[span]+.01,
        "all_relaxed_left_digits_clear_of_mechanism":
            all(d["sample_gap_BU"] > .006 and d["knob_signed_min_BU"] > .006
                for n, d in data["left_nonpinch_clearance"].items()
                if n.startswith(("Digit 1 ", "Digit 2 ", "Digit 3 "))),
    }
    print("V3 CHECKS:", data["static_checks"], flush=True)
    pictures(s, rig, pivot, hero, equipment)
    assert all(o.hide_render == vis[o.name] for o in mesh)
    assert all(sha(p) == sig for p, sig in baseline.items())
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(safe_path(HERE/"minnow-fit-v3.blend")), compress=True)
    safe_path(OUT/"measurements.json").write_text(json.dumps(data, indent=2)+"\n")


if __name__ == "__main__":
    main()
