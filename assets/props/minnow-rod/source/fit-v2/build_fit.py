"""Static Minnow fit study, on the read-only v1 scene.

From the repository root (Blender 4.5, system Python/Pillow):
  blender -b --factory-startup -t 6 --python-exit-code 1 \
    --python assets/props/minnow-rod/source/fit-v2/build_fit.py

No action, export, material changes, rebind, or socket offset changes.
"""

import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
INPUT = HERE.parent / "minnow-blockout-v1.blend"
OUT = HERE.parents[1] / "review" / "fit-v2"
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parent))

CAPTIONS = {
    "equipped-gameplay": (
        "01   GAMEPLAY / MATCHED 3/4", "Native Angler scale · v1 framing and neutral clay"),
    "grip-crank": (
        "02   GRIP / CRANK SIDE", "Left hand pinches the actual single winding knob"),
    "grip-reverse": (
        "03   GRIP / REVERSE", "Opposite side of the pinch · v1 right palm still below the cork"),
}


def compose(temp):
    from PIL import Image, ImageDraw, ImageFont
    import make_review_plates as plates

    plates.OUT, plates.LABELS = OUT, CAPTIONS
    images = {}
    for name in CAPTIONS:
        with Image.open(temp / f"{name}.png") as raw:
            fg = raw.convert("RGBA")
            images[name] = Image.alpha_composite(
                Image.new("RGBA", fg.size, plates.CARD), fg).convert("RGB")
        plates.safe_save(plates.panel(images[name], name), name)
    game, crank, reverse = CAPTIONS
    points = json.loads((temp / "projected_contacts.json").read_text())

    def annotated(name, labels):
        image = images[name].copy()
        draw = ImageDraw.Draw(image)
        font = ImageFont.truetype(plates.FONT + "-Bold.ttf", 28)
        for key, label_x, label_y in labels:
            tx, ty = points[name][key]
            tip = (round(tx*image.width), round(ty*image.height))
            label = (round(label_x*image.width), round(label_y*image.height))
            # Offset the leader's start from the label and keep the marker
            # open so the actual neutral contact stays visible.
            draw.line((label, tip), "#f4f2ea", width=6)
            draw.line((label, tip), "#353939", width=3)
            x, y = tip
            draw.ellipse((x-8, y-8, x+8, y+8), outline="#f4f2ea", width=3)
            draw.ellipse((x-6, y-6, x+6, y+6), outline="#353939", width=2)
            draw.text(label, key, font=font, fill="#242626", anchor="mm",
                      stroke_width=4, stroke_fill="#f4f2ea")
        return plates.panel(image, name, (550, 440))

    plates.safe_save(plates.sheet(
        "MINNOW / STATIC FIT STUDY",
        "Fit v2  ·  left pinch candidate  ·  right overhand blocked by v1 attachment",
        [[plates.panel(images[game], game, (1118, 660))],
         [annotated(crank, (("Single knob", .14, .54),)),
          annotated(reverse, (("Left index", .77, .26), ("Left thumb", .43, .65)))]]),
        "contact-sheet-fit")


if __name__ == "__main__" and len(sys.argv) == 3 and sys.argv[1] == "--compose":
    compose(Path(sys.argv[2]))
    sys.exit(0)

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Quaternion, Vector as V
from mathutils.bvhtree import BVHTree
from build_blockout import (
    KNOB, X, Y, Z, bind, orient, render, rot, safe_path, select_view,
    side_of, surface, swing, view,
)


def rows(matrix):
    return [list(row) for row in matrix]


def digest(payload):
    return hashlib.sha256(json.dumps(payload, separators=(",", ":")).encode()).hexdigest()


def evaluated_matrix(obj):
    return obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world.copy()


def center(verts):
    return sum(verts, V((0, 0, 0))) / len(verts)


def part_snapshot(objects, equipped_drop):
    def geom(o):
        if o.type == "MESH":
            return ([list(v.co) for v in o.data.vertices],
                    [list(f.vertices) for f in o.data.polygons])
        if o.type == "CURVE":
            d = o.data
            return (d.bevel_depth, d.bevel_resolution, d.use_fill_caps, [
                (s.type, s.use_cyclic_u, [(list(p.co), p.radius, p.tilt) for p in s.points])
                for s in d.splines
            ])
        return None

    return digest([
        (o.name, o.parent.name if o.parent else None,
         # Only the hanging set's fitted gravity rotation is derived from
         # the whole rod's pose. Its pivot and scale are still checked.
         (list(o.matrix_basis.translation), list(o.scale)) if o == equipped_drop
         else rows(o.matrix_basis), rows(o.matrix_parent_inverse),
         o.data.name if o.data else None, [s.name for s in o.material_slots],
         [(m.name, m.type, m.width, m.segments) for m in o.modifiers], geom(o))
        for o in sorted(objects, key=lambda ob: ob.name)
    ])


def arm(p, side, wrist, elbow=None, pole=None):
    """Apply a static two-segment pose; never translate, scale or key bones."""
    upper, fore = (p[f"{name}.{side}"] for name in ("upper_arm", "forearm"))
    shoulder = upper.head.copy()
    if elbow is None:
        delta = wrist - shoulder
        d, aim = delta.length, delta.normalized()
        a, b = upper.length, fore.length
        if not abs(a-b) < d < a+b:
            raise ValueError(f"{side} wrist target outside reach")
        along = (a*a + d*d - b*b) / (2*d)
        bend = (V(pole) - aim * aim.dot(V(pole))).normalized()
        elbow = shoulder + aim*along + bend*math.sqrt(a*a - along*along)
    swing(upper, elbow - shoulder)
    swing(fore, wrist - elbow)
    if (fore.tail - wrist).length > 2e-5:
        raise ValueError(f"{side} wrist target mismatch")


def pose(rig, hook, drop):
    p = rig.pose.bones
    v1 = evaluated_matrix(hook)
    # Shift the existing lower grip to open a relaxed approach for the left
    # arm. This is whole hand/rod motion, not a change to the attachment.
    hand_r = rot(Z, 18) @ rot(v1.to_3x3() @ Z, 15) @ p["hand.R"].matrix.to_quaternion()
    pole = -.75*(hand_r @ Y) + V((-.35, .1, -.58))
    arm(p, "R", V((-.25, -.57, 2.66)), pole=pole)
    orient(p["hand.R"], hand_r)
    s = evaluated_matrix(hook)
    local_down = (s.to_3x3().inverted() @ -Z).normalized()
    q = drop.rotation_quaternion.copy()
    drop.rotation_quaternion = (q @ X).rotation_difference(local_down) @ q
    apply_left(p, s)


def apply_left(p, s):
    # Targets are in v1 socket space; digit rotation vectors are measured in
    # rest armature axes relative to the posed palm. No runtime solver needed.
    wrist = s @ V((.235619979, .586051852, .182332006))
    elbow = s @ V((.249159024, .572061510, -.249316911))
    palm = Matrix(((.144874279, -.026431842, -.989096962),
                   (.119631267, .992777529, -.009007656),
                   (.982191327, -.117021945, .146990004)))
    digit_vectors = (
        ("digit1.L", (.303913326, .127087462, -1.050696526),
         (.999791741, -.015674755, .000247717, .013061449)),
        ("thumb.L", (-.388186558, .057727025, -.445026933),
         (.999992251, .003846332, .000472605, -.000465408)),
        ("digit2.L", (0, .45, .015), (1, 0, 0, 0)),
        ("digit3.L", (0, .53, .030), (1, 0, 0, 0)),
        ("digit4.L", (0, .52, .045), (1, 0, 0, 0)),
    )
    arm(p, "L", wrist, elbow=elbow)
    hand_l = (s.to_3x3() @ palm).to_quaternion()
    orient(p["hand.L"], hand_l @ bind(p["hand.L"]))
    socket_q = s.to_quaternion()
    for name, coords, trim in digit_vectors:
        v = V(coords)
        pad_trim = socket_q @ Quaternion(trim).normalized() @ socket_q.inverted()
        orient(p[name], pad_trim @ hand_l @ Quaternion(v.normalized(), v.length) @ bind(p[name]))


def tree(geom):
    return BVHTree.FromPolygons(*geom, all_triangles=True)


def samples(geom, steps=20):
    verts, tris = geom
    for ia, ib, ic in tris:
        a, b, c = verts[ia], verts[ib], verts[ic]
        u, v = (b-a)/steps, (c-a)/steps
        for i in range(steps+1):
            for j in range(steps+1-i):
                yield a + i*u + j*v


def signed_contact(geom, target):
    """Nearest evaluated triangle; for the closed convex parts, normal sign
    identifies inside. Sample filled pad triangles, not merely vertices."""
    closest, deepest = None, None
    inside = n = 0
    for pt in samples(geom):
        q, normal, _, dist = target.find_nearest(pt)
        gap = math.copysign(dist, normal.dot(pt-q))
        inside += gap < 0
        n += 1
        row = {
            "gap_BU": gap, "pad_xyz_socket_BU": list(pt),
            "target_xyz_socket_BU": list(q), "target_normal_socket": list(normal),
        }
        if closest is None or dist < abs(closest["gap_BU"]):
            closest = row
        if deepest is None or gap < deepest["gap_BU"]:
            deepest = row
    return {"minimum_signed_sample": deepest, "nearest_to_zero_sample": closest,
            "negative_sample_count": inside, "total_samples_with_shared_edges": n}


def grip(o):
    return o.name.startswith(("Digit ", "Fingerless palm", "Thumb •"))


def measure(rig, hook, hero, equipment):
    world = evaluated_matrix(hook)
    inv = world.inverted()
    coords = {o: surface(o, inv) for o in hero + equipment}
    trees = {o: tree(g) for o, g in coords.items()}
    cork = next(o for o in equipment if o.name.startswith("Cork profile proxy"))
    knob = next(o for o in equipment if o.name.startswith("Single winding knob"))
    right = [o for o in hero if grip(o) and side_of(o) == "R"]
    left = [o for o in hero if grip(o) and side_of(o) == "L"]
    index = next(o for o in left if o.name.startswith("Digit 0 • tip"))
    thumb = next(o for o in left if o.name.startswith("Thumb • exposed tip"))
    contacts = {o.name: signed_contact(coords[o], trees[knob]) for o in (index, thumb)}
    for o, bone_name in ((index, "digit1.L"), (thumb, "thumb.L")):
        contact = contacts[o.name]
        bone = rig.pose.bones[bone_name]
        head = inv @ (rig.matrix_world @ bone.head)
        axis = inv @ (rig.matrix_world @ bone.tail) - head
        p = V(contact["minimum_signed_sample"]["pad_xyz_socket_BU"])
        contact["sample_fraction_along_digit_bone"] = (p-head).dot(axis) / axis.length_squared
    near = [V(c["minimum_signed_sample"]["target_xyz_socket_BU"]) for c in contacts.values()]
    radials = [V((pt.x-KNOB.x, 0, pt.z-KNOB.z)).normalized() for pt in near]
    allowed, collisions = {}, {}
    for part in equipment:
        for o in hero:
            n = len(trees[part].overlap(trees[o]))
            if not n:
                continue
            dest = allowed if ((part == cork and o in right) or (
                part == knob and o in (index, thumb))) else collisions
            dest.setdefault(part.name, {})[o.name] = n
    interhand = {o.name: hits for o in left if (hits := {
        a.name: n for a in right if (n := len(trees[o].overlap(trees[a])))})}
    # Height relative to the cork/shaft axis at the same axial station,
    # rather than confusing elevation from rod pitch with grip roll.
    up = world.to_3x3().inverted() @ Z
    planar_up = V((up.x, up.y, 0))
    right_grip = {}
    for o in right:
        v = center(coords[o][0])
        right_grip[o.name] = {
            "centroid_socket_xyz_BU": list(v),
            "centroid_height_above_local_cork_axis_BU": v.dot(planar_up),
            "cork_surface_contact": signed_contact(coords[o], trees[cork]),
        }
    palm = next(v for k, v in right_grip.items() if k.startswith("Fingerless palm"))
    px, py, _ = palm["centroid_socket_xyz_BU"]
    # As long as +X is down or level (an underslung reel), +X's
    # contribution to this palm's height cannot be positive. The small
    # lateral offset can contribute at most |py|, even at zero pitch.
    conflict = {
        "socket_X_world_up_dot": up.x,
        "palm_centroid_socket_X_BU": px,
        "palm_max_height_over_axis_while_reel_underslung_BU": abs(py),
        "cork_radius_at_palm_BU": .054,
        "palm_max_height_over_cork_top_any_roll_with_reel_underslung_BU": abs(py)-.054,
        "note": "Upper bound uses shaft-perpendicular vertical. The rigid v1 palm and reel are on +X. "
                "Meaningful overhand roll puts the reel above the shaft; no attachment change made.",
    }
    p = rig.pose.bones
    bends = {}
    for side in ("R", "L"):
        upper, lower, hand = (p[f"{name}.{side}"] for name in ("upper_arm", "forearm", "hand"))
        bends[side] = {
            "elbow_inside_angle_deg": math.degrees((upper.head-upper.tail).angle(lower.tail-lower.head)),
            "wrist_break_from_forearm_deg": math.degrees((lower.tail-lower.head).angle(hand.tail-hand.head)),
        }
    return {
        "scope": "Static partial fit only: left pinch, right overhand attachment conflict. No crank-cycle claims.",
        "signed_gap_method": "20 barycentric subdivisions per evaluated pad triangle; nearest target triangle "
                             "distance signed by outward normal. Bounded sample, not exact continuous minimum.",
        "knob_center_socket_xyz_BU": list(KNOB),
        "knob_contact_meshes": contacts,
        "knob_contact_point_separation_BU": (near[0]-near[1]).length,
        "knob_contact_radial_dot": radials[0].dot(radials[1]),
        "knob_contact_radial_angle_deg": math.degrees(radials[0].angle(radials[1])),
        "right_grip": right_grip,
        "right_overhand_attachment_conflict": conflict,
        "joint_angles": bends,
        "intentional_surface_intersection_triangle_pairs": allowed,
        "other_rod_hero_surface_intersection_triangle_pairs": collisions,
        "left_right_hand_surface_intersection_triangle_pairs": interhand,
        "overlap_method": "Evaluated triangle-triangle BVH overlap for visible Angler meshes vs all "
                          "equipped mesh/curve parts, plus left vs right glove meshes; no containment test.",
    }


def main():
    safe_path(HERE)
    safe_path(OUT).mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(INPUT), load_ui=False)
    s = bpy.data.scenes["02 | Angler static fit"]
    bpy.context.window.scene = s
    s.frame_set(1)
    bpy.context.view_layer.update()
    rig = bpy.data.objects["Angler | skeleton"]
    hook = bpy.data.objects["Rod | grip socket"]
    assert hook.parent == rig and hook.parent_type == "BONE" and hook.parent_bone == "hand.R"

    def hand_relative():
        return (rig.matrix_world @ rig.pose.bones["hand.R"].matrix).inverted() @ evaluated_matrix(hook)

    def contract():
        return (hook.parent.name, hook.parent_type, hook.parent_bone,
                rows(hook.matrix_parent_inverse), rows(hook.matrix_basis))

    def rig_contract():
        return digest([(b.name, b.parent.name if b.parent else None, rows(b.matrix_local),
                        b.use_deform, b.use_connect,
                        [c.name for c in rig.pose.bones[b.name].constraints])
                       for b in rig.data.bones])

    rig_v1, socket_v1, local_v1 = rig_contract(), contract(), hand_relative()
    untouched = {b.name: rows(b.matrix_basis) for b in rig.pose.bones
                 if not b.name.startswith(("upper_arm.", "forearm.", "hand.", "digit", "thumb."))}
    standalone = bpy.data.collections["Minnow | editable components"]
    drop = next(o for o in hook.children if o.name.startswith("Hanging set | tip departure"))
    parts = list(standalone.objects) + list(hook.children_recursive)
    parts_v1 = part_snapshot(parts, drop)
    pose(rig, hook, drop)
    delta = max(abs(a-b) for ra, rb in zip(local_v1, hand_relative()) for a, b in zip(ra, rb))
    assert contract() == socket_v1 and delta < 2e-6
    assert rig_contract() == rig_v1 and all(
        rows(rig.pose.bones[n].matrix_basis) == m for n, m in untouched.items())
    assert part_snapshot(parts, drop) == parts_v1 and not bpy.data.actions

    hero = [o for o in rig.children if o.type == "MESH" and not o.hide_render]
    equipment = [o for o in hook.children_recursive if o.type in ("MESH", "CURVE")]
    evidence = measure(rig, hook, hero, equipment)
    evidence["invariants"] = {
        "v1_input_sha256": hashlib.sha256(INPUT.read_bytes()).hexdigest(),
        "socket_attachment_and_stored_matrices_identical": True,
        "socket_hand_relative_matrix_v1": rows(local_v1),
        "socket_hand_relative_matrix_max_abs_delta": delta,
        "rod_data_and_fixed_component_local_transforms_sha256_v1_and_v2": parts_v1,
        "only_rod_component_local_transform_change": "Equipped hanging set's gravity alignment rotation; "
                                                     "world vertical and original pivot retained.",
        "rig_rest_hierarchy_signature_v1_and_v2": rig_v1,
        "non_arm_hand_pose_matrices_identical": True,
        "action_datablock_count": len(bpy.data.actions),
    }
    output = json.dumps(evidence, indent=2) + "\n"
    print("STATIC FIT EVIDENCE:", output, flush=True)
    assert not evidence["other_rod_hero_surface_intersection_triangle_pairs"]
    assert not evidence["left_right_hand_surface_intersection_triangle_pairs"]
    assert evidence["knob_contact_radial_dot"] < -.65
    for c in evidence["knob_contact_meshes"].values():
        assert -.008 <= c["minimum_signed_sample"]["gap_BU"] <= .003
    for o in equipment:
        if o.name.startswith("Line | static drop"):
            assert ((evaluated_matrix(o).to_3x3() @ X).normalized() + Z).length < 1e-5
            break
    else:
        raise RuntimeError("Missing v1 static drop")

    camera_col = next(c for c in s.collection.children if c.name.startswith("Review | cameras"))
    m = evaluated_matrix(hook)
    cameras = {
        "equipped-gameplay": bpy.data.objects["06 • Gameplay scale"],
        "grip-crank": view("08 • Fit v2 crank side", camera_col, s, (1080, 864),
                           m @ V((.23, .24, .31)), m.to_3x3() @ V((-.55, 1, .45)), 1.27),
        "grip-reverse": view("09 • Fit v2 reverse grip", camera_col, s, (1080, 864),
                             m @ V((.23, .24, .31)), m.to_3x3() @ V((1, -1, .55)), 1.27),
    }
    with tempfile.TemporaryDirectory(prefix="minnow-fit-v2-", dir="/tmp/opencode") as tmp:
        tmp = Path(tmp)
        chosen = {"Single knob": KNOB}
        for o_name, contact in evidence["knob_contact_meshes"].items():
            label = "Left index" if o_name.startswith("Digit") else "Left thumb"
            chosen[label] = V(contact["minimum_signed_sample"]["target_xyz_socket_BU"])
        projections = {}
        for name, cam in cameras.items():
            render(s, cam, tmp, name)
            projections[name] = {}
            for label, point in chosen.items():
                xy = world_to_camera_view(s, cam, m @ point)
                projections[name][label] = [xy.x, 1-xy.y]
        (tmp / "projected_contacts.json").write_text(json.dumps(projections))
        subprocess.run(["python3", "-B", str(__file__), "--compose", str(tmp)], check=True)
    select_view(s, cameras["equipped-gameplay"])
    bpy.context.view_layer.objects.active = rig
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(safe_path(HERE/"minnow-fit-v2.blend")),
                               compress=True)
    safe_path(OUT/"measurements.json").write_text(output)


if __name__ == "__main__":
    main()
