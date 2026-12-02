"""Minnow static fit v4; starts from the saved fit-v3 scene, never writes it."""
import importlib.util
import json
import math
import subprocess
import sys
import tempfile
from itertools import combinations
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent
INPUT = SOURCE / "fit-v3/minnow-fit-v3.blend"
OUTPUT = HERE / "minnow-fit-v4.blend"
REVIEW = SOURCE.parent / "review/fit-v4"
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("fit_v3_helpers", INPUT.with_name("build_fit.py"))
v3 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v3)
import bpy
from mathutils import Quaternion, Vector as V

X, Y, Z = v3.X, v3.Y, v3.Z
KEY = "Minnow fit v4 | static curl"


def load(path=INPUT):
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False)
    scene = bpy.data.scenes["02 | Angler static fit"]
    bpy.context.window.scene = scene
    scene.frame_set(1)
    bpy.context.view_layer.update()
    rig, root, hook = (bpy.data.objects[n] for n in
                       ("Angler | skeleton", v3.PIVOT_NAME, "Rod | grip socket"))
    meshes = [o for o in rig.children if o.type == "MESH"]
    hero = [o for o in meshes if not o.hide_render]
    equipment = [o for o in root.children_recursive if o.type in {"MESH", "CURVE"}]
    editable_rod = list(bpy.data.collections["Minnow | editable components"].objects)
    return scene, rig, root, hook, meshes, hero, equipment, editable_rod


def relax_wrist(rig):
    p = rig.pose.bones
    upper, fore, hand = (p[k + ".L"] for k in ("upper_arm", "forearm", "hand"))
    shoulder, elbow, wrist = (b.head.copy() for b in (upper, fore, hand))
    q = hand.matrix.to_quaternion()
    axis = (wrist-shoulder).normalized()
    center = shoulder + axis * (elbow-shoulder).dot(axis)
    # Rotate only the elbow pole, around the fixed shoulder–wrist line. The
    # unchanged wrist and global hand rotation keep both winding contacts.
    elbow = center + rot(axis, -8.2) @ (elbow-center)
    v3.v2.arm(p, "L", wrist, elbow=elbow)
    # A small roll keeps the existing gauntlet seam clear of the vest edge.
    v3.orient(fore, rot((fore.tail-fore.head).normalized(), 1) @ fore.matrix.to_quaternion())
    v3.orient(hand, q)


def digit(hero, side, index):
    parts = v3.grip(hero, side)
    return tuple(v3.part(parts, f"Digit {index} • {n}") for n in ("glove sleeve", "tip"))


def mean(vs):
    return sum(vs, V((0, 0, 0))) / len(vs)


def rot(axis, deg):
    return Quaternion(axis, math.radians(deg))


class Sweep:
    """Sweep the four existing pad rings. Leave the sleeve and base intact.

    The original mesh has an unusually long first exposed span and two
    closely spaced tip loops. Repartition the first two spans around the
    bend, keeping their total centerline length and the original taper rings.
    """
    order = ((1,0), (1,1), (1,2), (1,3))

    def __init__(self, rig, root, sleeve, pad, side, index):
        self.parts = (sleeve, pad)
        world_to_rod = v3.world(root).inverted()
        if side == "R":
            self.axis = Z
        elif index == 0:
            # Turn the unsupported end of the pinching index back toward
            # the crank-side silhouette. The proximal pad still bears on it.
            self.axis = Y
        else:
            hand = rig.pose.bones["hand.L"]
            palm = hand.matrix @ hand.bone.matrix_local.inverted()
            self.axis = (world_to_rod.to_3x3() @ rig.matrix_world.to_3x3()
                         @ palm.to_3x3() @ Y).normalized()
        self.geom = tuple(v3.surface(o, world_to_rod) for o in self.parts)
        self.rings = [[verts[j:j+10] for j in range(0,len(verts),10)] for verts, _ in self.geom]
        self.centers = [mean(self.rings[k][j]) for k, j in self.order]
        self.segments = [b-a for a,b in zip(self.centers, self.centers[1:])]
        w = rig.matrix_world
        self.to_rod = []
        for o in self.parts:
            assert not o.data.shape_keys and len(o.modifiers) == 1
            mat = v3.world(o)
            entries = []
            for vertex in o.data.vertices:
                weights = [(o.vertex_groups[g.group].name, g.weight) for g in vertex.groups]
                assert len(weights) == 1 and weights[0][1] == 1
                b = rig.pose.bones[weights[0][0]]
                entries.append(world_to_rod @ w @ b.matrix @ b.bone.matrix_local.inverted()
                               @ w.inverted() @ mat)
            assert max((m @ v.co-p).length for m,v,p in
                       zip(entries,o.data.vertices,self.geom[len(self.to_rod)][0])) < 4e-6
            self.to_rod.append(entries)

    def solve(self, headings, rotations, knee_shift):
        assert len(headings) == len(rotations) == 3
        verts = [v.copy() for v, _ in self.geom]
        target = self.centers[0].copy()
        targets = [target]
        for i, (k,j) in enumerate(self.order[1:]):
            seg = self.segments[i]
            length = seg.length + (knee_shift if i == 0 else -knee_shift if i == 1 else 0)
            assert length > 0
            target = target + rot(self.axis, headings[i]) @ (seg.normalized() * length)
            targets.append(target)
            q = rot(self.axis, rotations[i])
            verts[k][j*10:(j+1)*10] = [target + q @ (p-self.centers[i+1]) for p in self.rings[k][j]]
        return [(vs, geom[1]) for vs, geom in zip(verts,self.geom)], targets

    def apply(self, headings, rotations, knee_shift):
        geo, _ = self.solve(headings, rotations, knee_shift)
        for o, transforms, (verts, _), (base, _) in zip(self.parts, self.to_rod, geo, self.geom):
            if max((p-q).length for p,q in zip(verts,base)) < 3e-6:
                continue
            # Object links and mesh channels stay as-is; use a private copy
            # for the reversible key, not a second visible hand.
            o.data = o.data.copy()
            o.data.name = o.name + " | fit-v4 private mesh"
            o.shape_key_add(name="Basis", from_mix=False)
            k = o.shape_key_add(name=KEY, from_mix=False)
            for v, m, p in zip(k.data, transforms, verts):
                v.co = m.inverted() @ p
            k.value = 1


# Digit 0 is index. Three segment headings, three section turns (base fixed),
# and axial station transfer between the first and second segment, in BU.
SWEEPS = {
    "R": {
        0: ((7,69,110), (37,86,108), -.037),
        1: ((6,67,111), (38,84,110), -.070),
        2: ((5,54,102), (35,78,101), -.050),
        3: ((4,48,92), (30,70,92), -.015),
    },
    "L": {
        0: ((0,66,80), (12,74,80), -.045),
        1: ((19,91,121), (45,103,120), -.080),
        2: ((18,89,125), (44,104,125), -.061),
        3: ((20,94,123), (47,106,123), -.033),
    },
}

CAMERAS = {
    "reference-angle": "V3 • Reference angle",
    "front": "V3 • Front",
    "side": "V3 • Side",
    "top": "V3 • Top",
    "right-overhand": "V3 • right-overhand",
    "right-underwrap": "V3 • right-underwrap",
    "left-dorsal": "V3 • left-dorsal",
    "left-pads": "V3 • left-pads",
    "equipped-gameplay": "V3 • Gameplay",
    "both-hands": "V4 • Both hands",
    "crank-distance": "V4 • Crank side at gameplay scale",
    "right-return": "V4 • Right distal return",
}


def directions():
    az, el = map(math.radians, (-65, 0))
    return V((math.cos(az)*math.cos(el), math.sin(az)*math.cos(el), math.sin(el)))


def add_cameras(scene, root, hero, equipment):
    col = bpy.data.objects[CAMERAS["reference-angle"]].users_collection[0]
    parts = v3.grip(hero, "R") + v3.grip(hero, "L") + [
        v3.part(equipment, name) for name in ("Cork", "Spool | stepped", "Single winding")]
    pts = [v for o in parts for v in v3.surface(o)[0]]
    v3.whole_view(CAMERAS["both-hands"], col, scene, (1080, 816), pts, directions(), Z, 1.35)
    cam = v3.whole_view(CAMERAS["crank-distance"], col, scene, (1160, 870),
                        [v for o in hero+equipment for v in v3.surface(o)[0]],
                        (.94,-.25,.26), Z, 1.17)
    # Freeze both distance views at exactly the same pixels per BU.
    cam.data.ortho_scale = bpy.data.objects[CAMERAS["equipped-gameplay"]].data.ortho_scale
    p = v3.grip(hero, "R") + [v3.part(equipment, "Cork")]
    v3.whole_view(CAMERAS["right-return"], col, scene, (1120,750),
                  [v for o in p for v in v3.surface(o)[0]],
                  v3.world(root).to_3x3() @ V((.28,.94,-.69)), Z, 1.36)


def shots(scene, hero, folder, version):
    for key, name in CAMERAS.items():
        side = "R" if key.startswith("right-") else "L" if key.startswith("left-") else None
        hidden = [o for o in hero if side and (v3.side_of(o) != side or not o.name.startswith(
            ("Arm •", "Sleeve •", "Glove •", "Fingerless palm", "Digit ", "Thumb •")))]
        for o in hidden:
            o.hide_render = True
        try:
            v3.render(scene, bpy.data.objects[name], folder, f"{version}-{key}")
        finally:
            for o in hidden:
                o.hide_render = False


def camera_data():
    d = {}
    for key, name in CAMERAS.items():
        o = bpy.data.objects[name]
        d[key] = {"object": name, "type": o.data.type, "world_matrix": v3.rows(v3.world(o)),
                  "scale_BU": o.data.ortho_scale, "raw_size_px": [o["width"],o["height"]],
                  "near_BU": o.data.clip_start, "far_BU": o.data.clip_end,
                  "px_per_BU": o["width"]/o.data.ortho_scale}
    return d


def mesh_signature(items):
    # v3 fingerprint includes the datablock name. Private copies are
    # intentional; compare all original channels separately from identity.
    rows = v3.rows
    return v3.v2.digest([
        (o.name, [c.name for c in o.users_collection], o.parent.name, o.parent_type,
         o.parent_bone, rows(o.matrix_basis), rows(o.matrix_parent_inverse),
         [s.material.name if s.material else None for s in o.material_slots],
         [(m.name, m.type, m.object.name if m.object else None, m.use_vertex_groups,
           m.use_bone_envelopes, m.use_deform_preserve_volume, m.show_viewport, m.show_render)
          for m in o.modifiers if m.type == "ARMATURE"],
         [(m.name,m.type) for m in o.modifiers],
         [g.name for g in o.vertex_groups],
         [(list(v.co), [(g.group, g.weight) for g in v.groups]) for v in o.data.vertices],
         [list(e.vertices) for e in o.data.edges],
         [(list(p.vertices), p.material_index, p.use_smooth) for p in o.data.polygons],
         [(l.name, l.active, l.active_render, [list(u.uv) for u in l.data])
          for l in o.data.uv_layers])
        for o in sorted(items,key=lambda o:o.name)])


def invariants(scene, rig, root, hook, meshes, hero, eq, edit):
    drop = v3.part(root.children_recursive, "Hanging set | tip departure")
    return {
        "mesh_rest_topology_weights_UV_links_and_material_slots_sha256": mesh_signature(meshes),
        "rest_rig_sha256": v3.rig_signature(rig),
        "bone_count": len(rig.data.bones),
        "socket_link_and_stored_transforms": v3.socket_attachment(hook),
        "socket_world": v3.rows(v3.world(hook)),
        "offset_at_v3_world_and_basis": [v3.rows(v3.world(root)),v3.rows(root.matrix_basis)],
        "offset_parent_link": [root.parent.name,root.parent_type,v3.rows(root.matrix_parent_inverse)],
        "editable_and_equipped_rod_sha256": v3.rod_signature(edit+root.children_recursive,root,drop),
        "rod_component_local_matrices": {o.name:v3.rows(o.matrix_basis) for o in root.children_recursive},
        "per_component_evaluated_world_geometry_sha256":
            v3.v2.digest([(o.name,[list(v) for v in v3.surface(o)[0]]) for o in sorted(eq,key=lambda o:o.name)]),
        "untouched_pose": {b.name:v3.rows(b.matrix_basis) for b in rig.pose.bones
                           if b.name not in {"upper_arm.L","forearm.L","hand.L"}},
        "other_shape_keys_sha256": v3.v2.digest([
            (o.name, [(k.name,k.value,[list(v.co) for v in k.data]) for k in o.data.shape_keys.key_blocks])
            for o in meshes if o.data.shape_keys and KEY not in o.data.shape_keys.key_blocks]),
        "render_visibility": {o.name:o.hide_render for o in meshes+eq},
        "actions": len(bpy.data.actions),
        "animated_IDs": [b.name for group in (bpy.data.objects,bpy.data.shape_keys,bpy.data.scenes,
                                            bpy.data.armatures,bpy.data.meshes)
                         for b in group if getattr(b,"animation_data",None)],
        "review_frame": scene.frame_current,
    }


def coords_of(root, objects):
    inv = v3.world(root).inverted()
    return {o:v3.surface(o,inv) for o in objects}


def hits(objs, trees):
    return {" / ".join(sorted([a.name,b.name])): n for a,b in combinations(objs,2)
            if (n:=len(trees[a].overlap(trees[b])))}


def angle(a, b):
    return math.degrees(a.angle(b))


def radial(p):
    return V((p.x,p.y))


def pad_stats(rig, root, hero, equipment):
    coords = coords_of(root, hero+equipment)
    trees = {o:v3.v2.tree(g) for o,g in coords.items()}
    parts = {side:v3.grip(hero,side) for side in ("R","L")}
    core = v3.part(equipment,"Cork")
    core_x = max(p.x for p in coords[core][0])
    digit_data = {}
    for side, indexes in SWEEPS.items():
        digit_data[side] = {}
        hand = rig.pose.bones["hand." + side]
        to_palm = hand.bone.matrix_local @ hand.matrix.inverted() @ rig.matrix_world.inverted() @ v3.world(root)
        for i in indexes:
            sleeve, tip = digit(hero,side,i)
            vs, ts = coords[tip]
            centers = [mean(vs[j:j+10]) for j in range(0,40,10)]
            segs = [b-a for a,b in zip(centers,centers[1:])]
            pp = [to_palm@p-hand.bone.head_local for p in centers]
            item = digit_data[side][i] = {
                "tip_object": tip.name, "sleeve": sleeve.name,
                "tip_ring_centers_rod_BU": [list(p) for p in centers],
                "tip_ring_centers_palm_relative_BU": [list(p) for p in pp],
                "inter_ring_spans_BU": [v.length for v in segs],
                "pad_centerline_total_BU": sum(v.length for v in segs),
                "pad_ring_max_diameters_BU": [max((a-b).length for a,b in combinations(vs[j:j+10],2))
                                               for j in range(0,40,10)],
                "distal_vs_incoming_turn_deg": angle(segs[0],segs[2]),
                "tip_chord_versus_path_length": (centers[-1]-centers[0]).length/sum(v.length for v in segs),
                "sleeve_tip_join_crossings": len(trees[sleeve].overlap(trees[tip])),
                "pad_nonadjacent_self_triangle_crossings": sum(
                    a<b and not (set(ts[a])&set(ts[b])) for a,b in trees[tip].overlap(trees[tip])),
            }
            if side == "R":
                item.update({
                    "signed_azimuth_progression_around_cork_deg": [
                        math.degrees(math.atan2(b.y,b.x)-math.atan2(a.y,a.x)+math.pi)%360-180
                        for a,b in zip(centers,centers[1:])],
                    "pad_extent_past_reel_side_of_cork_BU": max(p.x for p in vs)-core_x,
                    "end_cap_to_cork_signed_BU": v3.summary((vs, [t for t in ts if min(t)>=30]),
                                                            trees[core],12)["minimum_signed_sample_BU"],
                })
            else:
                item["max_palmar_drop_of_exposed_digit_BU"] = -min(
                    (to_palm@p-hand.bone.head_local).z for p in vs)
                item["terminal_ring_distance_from_wrist_BU"] = pp[-1].length
    wrists = {}
    for side, p in parts.items():
        wrist = v3.part([o for o in hero if v3.side_of(o)==side],"Glove • squared")
        wrists[side] = hits(p+[wrist],trees)
    left_arm = [o for o in hero if v3.side_of(o)=="L" and o.name.startswith(("Arm •","Sleeve •","Glove •"))]
    body_pairs = {" / ".join(sorted([a.name,b.name])):n for a in left_arm for b in hero
                  if b not in left_arm+parts["L"] and (n:=len(trees[a].overlap(trees[b])))}
    return {"digits": digit_data, "within_each_hand_including_cuff_triangle_pairs": wrists,
            "left_arm_vs_rest_of_body_triangle_pairs": body_pairs}, coords


def deformation(before, after, old, new, hero):
    result = {}
    for s, group in SWEEPS.items():
        for i in group:
            sleeve, o = digit(hero,s,i)
            a, b = before["digits"][s][i], after["digits"][s][i]
            vs, ts = new[o]
            ov, _ = old[o]
            ratios = [(vs[e.vertices[0]]-vs[e.vertices[1]]).length/
                      (ov[e.vertices[0]]-ov[e.vertices[1]]).length for e in o.data.edges]
            area_ratios = []
            for ia,ib,ic in ts:
                a0 = (ov[ib]-ov[ia]).cross(ov[ic]-ov[ia]).length
                a1 = (vs[ib]-vs[ia]).cross(vs[ic]-vs[ia]).length
                area_ratios.append(a1/a0)
            result[o.name] = {
                "centerline_length_delta_BU": b["pad_centerline_total_BU"]-a["pad_centerline_total_BU"],
                "max_ring_diameter_delta_BU": max(abs(x-y) for x,y in
                    zip(a["pad_ring_max_diameters_BU"],b["pad_ring_max_diameters_BU"])),
                "max_pad_base_ring_motion_BU": max((v-w).length for v,w in zip(vs[:10],ov[:10])),
                "max_sleeve_vertex_motion_BU": max((v-w).length for v,w in zip(new[sleeve][0],old[sleeve][0])),
                "local_edge_length_ratio_range": [min(ratios),max(ratios)],
                "triangle_area_ratio_range": [min(area_ratios),max(area_ratios)],
                "maximum_evaluated_vertex_displacement_BU": max((v-w).length for v,w in zip(vs,ov)),
            }
    return result


def corrective_state(meshes):
    keys = {o.name:o.data.shape_keys for o in meshes
            if o.data.shape_keys and KEY in o.data.shape_keys.key_blocks}
    return {
        n: {"mesh": bpy.data.objects[n].data.name, "mesh_users": bpy.data.objects[n].data.users,
            "relative_Key": k.use_relative, "key": k.key_blocks[1].name, "value": k.key_blocks[1].value,
            "Basis_equals_rest_vertices": all((a.co-b.co).length == 0 for a,b in
                zip(bpy.data.objects[n].data.vertices,k.key_blocks["Basis"].data)),
            "Basis_count": len(k.key_blocks["Basis"].data), "keys": len(k.key_blocks),
            "animated": bool(k.animation_data)}
        for n,k in keys.items()
    }


def check_zero_shapes(root, hero, off_expected):
    keys = [o.data.shape_keys.key_blocks[KEY] for o in hero
            if o.data.shape_keys and KEY in o.data.shape_keys.key_blocks]
    for k in keys:
        k.value = 0
    bpy.context.view_layer.update()
    d = max((p-q).length for o,(g,_) in coords_of(root,hero).items()
            for p,q in zip(g,off_expected[o.name]))
    for k in keys:
        k.value = 1
    bpy.context.view_layer.update()
    return d


def hand_measurement(rig, root, hero, equipment, left_shape):
    data = v3.measure(rig,root,hero,equipment,left_shape)
    del data["left_relaxed_finger_shape"]
    data["left_free_finger_centers"] = v3.finger_read(rig,v3.grip(hero,"L"))
    return data


def save_json(path, data):
    path.write_text(json.dumps(data,indent=2)+"\n")


def plate_registration(root):
    cam = bpy.data.objects[CAMERAS["reference-angle"]]
    p = v3.world(cam).inverted() @ v3.world(root).translation
    k = cam["width"]/cam.data.ortho_scale
    return {
        "reference_crop_xyxy_px": [0,0,1000,750],
        "panel_size_px": [1150,750],
        "reference_axis_anchor_px": [466,325],
        "reference_apparent_cork_diameter_px_approx": 124,
        "model_raw_cork_origin_px": [cam["width"]/2+p.x*k,cam["height"]/2-p.y*k],
        "model_cork_diameter_proxy_BU": .118,
        "common_model_display_px_per_BU": 124/.118,
        "note": "Both models use the identical saved v3 camera, scale and plate transform. "
                "Reference crop pixels unmodified; image comparison calibrated approximately by visible cork diameter. "
                "The reference is a drawing with different proportions and is not a camera calibration.",
    }


def build_checks(before, after, m3, m4, deform):
    b, a = before["digits"], after["digits"]
    k, rr = m4["knob"], m4["right_grip"]
    old_hits = before["within_each_hand_including_cuff_triangle_pairs"]
    new_hits = after["within_each_hand_including_cuff_triangle_pairs"]
    new_pairs = {s:{p:n for p,n in new_hits[s].items() if p not in old_hits[s]} for s in new_hits}
    grown_pairs = {s:{p:n-old_hits[s][p] for p,n in new_hits[s].items()
                     if p in old_hits[s] and n>old_hits[s][p]} for s in new_hits}
    after["new_within_hand_pairs"] = new_pairs
    after["grown_within_hand_pairs"] = grown_pairs
    after["new_left_arm_vs_body_pairs"] = {
        p:n for p,n in after["left_arm_vs_rest_of_body_triangle_pairs"].items()
        if p not in before["left_arm_vs_rest_of_body_triangle_pairs"]}
    return {
        "opposing_contact_both_pads_actual_knob": k["pad_radial_dot"] < -.65 and all(
            -.006 <= p["minimum_signed_sample_BU"] <= 0 for p in k["pads"].values()),
        "right_palm_above_cork_right_tip_centers_below":
            rr["Fingerless palm"]["center_above_shaft_at_same_axial_station_BU"] > .062 and all(
                rr[d["tip_object"]]["center_above_shaft_at_same_axial_station_BU"] < 0 for d in a["R"].values()),
        "right_cork_all_four_pads_contact_shallower_than_0_010": all(
            -.010 <= rr[d["tip_object"]]["cork"]["minimum_signed_sample_BU"] <= 0 for d in a["R"].values()),
        "right_tip_sweep_and_shorter_reel_side_silhouette": all(
            v["distal_vs_incoming_turn_deg"] > 55 and
            v["pad_extent_past_reel_side_of_cork_BU"] < b["R"][i]["pad_extent_past_reel_side_of_cork_BU"]-.02
            for i,v in a["R"].items()),
        "right_distal_end_caps_outside_cork": all(d["end_cap_to_cork_signed_BU"] > .010 for d in a["R"].values()),
        "free_left_pads_fold_into_more_compact_silhouette": all(
            v["max_palmar_drop_of_exposed_digit_BU"] < b["L"][i]["max_palmar_drop_of_exposed_digit_BU"]-.02
            and v["terminal_ring_distance_from_wrist_BU"] < b["L"][i]["terminal_ring_distance_from_wrist_BU"]-.02
            for i,v in a["L"].items() if i),
        "left_wrist_break_reduced": (m3["arms"]["L"]["wrist_break_from_forearm_deg"]-
                                      m4["arms"]["L"]["wrist_break_from_forearm_deg"])>3,
        "reel_housing_and_spool_below_rod": all(
            m4["rod"][f"{p}_height_relative_to_shaft_at_same_axial_station_BU"] < -.10 for p in ("housing","spool")),
        "no_out_of_scope_equipment_crossings": not m4["other_equipment_angler_triangle_pairs"],
        "no_interhand_or_cross_pad_crossings": not m4["left_right_hand_triangle_pairs"] and
            not any(m4["cross_digit_exposed_pad_triangle_pairs_within_each_hand"].values()),
        "no_new_intrahand_mesh_pairs_or_pad_self_crossings": not any(new_pairs.values()) and
            not any(d["pad_nonadjacent_self_triangle_crossings"] for side in a.values() for d in side.values()),
        "no_new_left_arm_to_body_mesh_pairs": not after["new_left_arm_vs_body_pairs"],
        "mandated_sleeve_join_and_taper_stable": all(
            max(abs(d["centerline_length_delta_BU"]),d["max_ring_diameter_delta_BU"],
                d["max_pad_base_ring_motion_BU"],d["max_sleeve_vertex_motion_BU"]) < 4e-6
            for d in deform.values()),
        "free_left_sleeves_and_pads_clear_mechanism": all(
            d["sample_gap_BU"] > .006 and d["knob_signed_min_BU"] > .006
            for n,d in m4["left_nonpinch_clearance"].items() if n.startswith(("Digit 1","Digit 2","Digit 3"))),
    }


def main():
    v3.safe_path(REVIEW).mkdir(parents=True, exist_ok=True)
    baseline_files = sorted(p for root in (INPUT.parent, REVIEW.with_name("fit-v3"))
                            for p in root.iterdir() if p.is_file())
    baseline_hashes = {p:v3.sha(p) for p in baseline_files}
    s, rig, root, hook, meshes, hero, eq, edit = state = load()
    undisturbed = invariants(*state)
    assert undisturbed["actions"] == 0 and not undisturbed["animated_IDs"]
    assert not corrective_state(meshes)
    add_cameras(s,root,hero,eq)
    cams = camera_data()
    registration = plate_registration(root)
    before, old = pad_stats(rig,root,hero,eq)
    left = v3.finger_read(rig,v3.grip(hero,"L"))
    m3 = hand_measurement(rig,root,hero,eq,left)

    with tempfile.TemporaryDirectory(prefix="minnow-v4-plates-",dir="/tmp/opencode") as td:
        td = Path(td)
        shots(s,hero,td,"v3")
        relax_wrist(rig)
        off = {o.name:g[0] for o,g in coords_of(root,hero).items()}
        for side, digs in SWEEPS.items():
            for i, parameters in digs.items():
                Sweep(rig,root,*digit(hero,side,i),side,i).apply(*parameters)
        bpy.context.view_layer.update()
        after, new = pad_stats(rig,root,hero,eq)
        m4 = hand_measurement(rig,root,hero,eq,left)
        shape_limits = deformation(before,after,old,new,hero)
        checks = build_checks(before,after,m3,m4,shape_limits)
        expected = {digit(hero,side,i)[1].name for side, digs in SWEEPS.items() for i in digs}
        keys = corrective_state(meshes)
        recovered = check_zero_shapes(root,hero,off)
        checks["private_keys_Basis_and_pose_only_restoration"] = recovered < 4e-6 and set(keys)==expected and all(
            k["mesh_users"] == 1 and k["Basis_equals_rest_vertices"] and k["value"] == 1 and
            k["relative_Key"] and not k["animated"] and k["keys"]==2 for k in keys.values())
        checks["stored_geometry_rig_socket_offset_and_zero_actions"] = invariants(*state)==undisturbed
        checks["identical_cameras_before_and_after"] = camera_data()==cams

        print("STATIC CHECKS",checks,flush=True)
        shots(s,hero,td,"v4")
        v3.select_view(s,bpy.data.objects[CAMERAS["equipped-gameplay"]])
        bpy.context.view_layer.objects.active = rig
        bpy.context.preferences.filepaths.save_version = 0
        assert invariants(*state)==undisturbed and camera_data()==cams
        bpy.ops.wm.save_as_mainfile(filepath=str(v3.safe_path(OUTPUT)),compress=True)

        saved_xyz = {o.name:g[0] for o,g in new.items()}
        s, rig, root, hook, meshes, hero, eq, edit = state = load(OUTPUT)
        _, reopen_xyz = pad_stats(rig,root,hero,eq)
        delta = max((p-q).length for o,(vs,_) in reopen_xyz.items()
                    for p,q in zip(vs,saved_xyz[o.name]))
        m_reopen = hand_measurement(rig,root,hero,eq,left)
        reopen_zero = check_zero_shapes(root,hero,off)
        checks["reopen_matches_pose_contacts_keys_and_invariants"] = (
            delta < 4e-6 and reopen_zero < 4e-6 and
            m_reopen["knob"]==m4["knob"] and m_reopen["right_grip"]==m4["right_grip"] and
            invariants(*state)==undisturbed and corrective_state(meshes)==keys and camera_data()==cams)
        checks["v3_build_source_and_review_files_unchanged"] = all(
            v3.sha(p)==sig for p,sig in baseline_hashes.items())
        cameras_json = td/"cameras.json"
        save_json(cameras_json,{"registration":registration,"views":cams})
        subprocess.run(["python3","-B",str(HERE/"compose.py"),str(td)],check=True)
        save_json(REVIEW/"measurements.json",{
            "scope": "Static at frame 1; no motion, export, or art score.",
            "sources_sha256": {str(p.relative_to(SOURCE.parent)):sig for p,sig in baseline_hashes.items()},
            "invariants_equal_before_after_and_reopen": undisturbed,
            "corrective_keys": keys, "keys_at_zero_max_delta_against_pose_only_BU": recovered,
            "reopen_evaluated_world_to_rod_geometry_max_delta_BU": delta,
            "reopen_keys_at_zero_max_delta_against_pose_only_BU": reopen_zero,
            "cameras": cams, "reference_plate": registration,
            "v3": {**m3,**before},
            "v4": {**m4,**after},
            "v4_pad_deform_limits_vs_v3": shape_limits,
            "static_checks": checks,
        })
        failures = [item for item,ok in checks.items() if not ok]
        if failures:
            raise RuntimeError(f"Static checks not met: {failures}")
        print("REOPEN + ALL STATIC CHECKS PASS",flush=True)


def verify():
    """Read-only spot check of the saved scene independent of generation."""
    expected = json.loads((REVIEW/"measurements.json").read_text())
    state = load(OUTPUT)
    _, rig, root, _, meshes, hero, eq, _ = state
    pads, _ = pad_stats(rig,root,hero,eq)
    left = v3.finger_read(rig,v3.grip(hero,"L"))
    skin = hand_measurement(rig,root,hero,eq,left)
    def as_json(x):
        return json.loads(json.dumps(x))
    assert all(as_json(v)==expected["v4"][k] for k,v in (pads|skin).items())
    assert as_json(invariants(*state))==expected["invariants_equal_before_after_and_reopen"]
    assert as_json(corrective_state(meshes))==expected["corrective_keys"]
    assert camera_data()==expected["cameras"]
    assert all(v3.sha(SOURCE.parent/rel)==sha for rel,sha in expected["sources_sha256"].items())
    if not all(expected["static_checks"].values()):
        raise RuntimeError("The saved report has failing static checks.")
    print("READ-ONLY VERIFY PASS: saved geometry, signed contacts, camera matrices, shape keys, zero actions, v3 hashes.")


if __name__ == "__main__":
    if "--" in sys.argv and sys.argv[sys.argv.index("--")+1:] == ["--verify"]:
        verify()
    else:
        main()
