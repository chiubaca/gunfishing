"""Independent saved wrist audit, adapted from the earlier draft (see README)."""
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils.bvhtree import BVHTree
import numpy as np

sys.dont_write_bytecode = True
ASSET = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ASSET / "review/rough-pull-v3c/digit-check"),
                str(ASSET / "source/rough-pull-shoulder-study")]
from check_digits import (ALL_GATES, CONTROLS, INDEX, PADS, RIG, SCENE,
                          SLEEVE, canonical, differences, grid, matrix,
                          pull_bag, scope, selected_scene, set_frame)
from check_shoulder import (CHAIN, FIRST, LAST, LIMB, LOC, ROT, SHIFT,
                            angular, clavicle_window_is_exact, outside_curve)
from measure_wrap import CAST, REEL, surface
from check_digits import TIP
from itertools import product
from check_shoulder import Vector

HAND = (*PADS, *SLEEVE)
NON_INDEX = set(HAND) - set(INDEX)
ARM_PATHS = {*ROT.values(), LOC}
INDEX_PATH = 'pose.bones["digit1.L"].rotation_quaternion'
CAST_REEL = {label: grid(4, *span) for label, span in (("Cast", CAST), ("Reel", REEL))}
ORIGINAL = (set.union(*CAST_REEL.values()) | grid(32, 245, 303)
            | grid(256, 252, 255) | grid(256, 287, 290)
            | {62, 80.875, 225.125, 244.875, 303.125, 310})
FACE_GRID = grid(32, FIRST, LAST)
EPS = .00005


def load(path):
    bpy.ops.wm.open_mainfile(filepath=str(path.resolve()), load_ui=False)
    scene = selected_scene(SCENE)
    set_frame(scene, 1)
    return scene, scene.objects[RIG]


def records(scene, rig):
    fix, keys, actions = scope(scene, scene.objects, rig)
    assert set(actions) >= {'Cast', 'Pull', 'Reel'}
    all_curves = {}
    curve_options = {}
    for action in bpy.data.actions:
        for i,layer in enumerate(action.layers):
            for j,strip in enumerate(layer.strips):
                for bag in strip.channelbags:
                    for fc in bag.fcurves:
                        k = (action.name, i, j, bag.slot.identifier, fc.data_path, fc.array_index)
                        all_curves[k] = {float(p.co.x): (c, (p.amplitude,p.back,p.period))
                              for p,c in zip(fc.keyframe_points, actions[action.name][k[1:]][4])}
                        assert len(all_curves[k]) == len(fc.keyframe_points)
                        curve_options[k] = (fc.auto_smoothing,
                            tuple(tuple((x.identifier, repr(getattr(m, x.identifier)))
                                  for x in m.bl_rna.properties if x.type not in {'POINTER','COLLECTION'})
                                  for m in fc.modifiers))
    arm = {(fc.data_path, fc.array_index): outside_curve(fc)
           for fc in pull_bag(rig).fcurves if fc.data_path in ARM_PATHS}
    coords = {(fc.data_path, fc.array_index):
              {p.co.x + SHIFT: p.co.y for p in fc.keyframe_points}
              for fc in pull_bag(rig).fcurves if fc.data_path in ARM_PATHS}
    return fix, keys, actions, arm, coords, clavicle_window_is_exact(rig), all_curves, curve_options


def verts(mesh):
    arr = np.empty((len(mesh.vertices), 3), dtype=np.float32)
    mesh.vertices.foreach_get("co", arr.ravel())
    return arr


def protected_hash(objects, erig, dg, exterior):
    h = hashlib.sha256()
    for b in sorted(erig.pose.bones, key=lambda b: b.name):
        if exterior or (b.name not in CHAIN and
                        not any(p.name == "hand.L" for p in b.parent_recursive)):
            h.update(matrix(b.matrix))
    h.update(canonical(erig[k] for k in (*CONTROLS, *ALL_GATES)))
    for n in (*TIP,*SLEEVE):
        h.update(canonical(k.value for k in bpy.context.scene.objects[n].data.shape_keys.key_blocks))
    for ob in objects:
        if not exterior and ob.name in {*HAND, *LIMB}:
            continue
        ob = ob.evaluated_get(dg)
        h.update(matrix(ob.matrix_world))
        h.update(bytes((ob.hide_render, ob.hide_viewport)))
        if ob.type not in {"MESH", "CURVE"}:
            continue
        mesh = ob.to_mesh()
        if mesh is None:
            continue
        xyz = verts(mesh)
        xyz[xyz == 0] = 0
        mesh.calc_loop_triangles()
        tri = np.empty(len(mesh.loop_triangles) * 3, dtype=np.int32)
        mesh.loop_triangles.foreach_get("vertices", tri)
        h.update(xyz.tobytes())
        h.update(tri.tobytes())
        ob.to_mesh_clear()
    return h.hexdigest()


def hand_vertices(objects, dg):
    result = []
    for ob in objects:
        e = ob.evaluated_get(dg)
        mesh = e.to_mesh()
        # World-space evaluated vertices, including driven shape keys.
        mat = np.array(e.matrix_world, dtype=np.float64)
        result.append(verts(mesh) @ mat[:3, :3].T + mat[:3, 3])
        e.to_mesh_clear()
    return np.concatenate(result), tuple(len(x) for x in result)


def pose(rig, dg):
    erig = rig.evaluated_get(dg)
    wrist = np.array(erig.matrix_world @ erig.pose.bones["hand.L"].matrix)
    return erig, wrist


def update(d, name, value, frame):
    value = float(value)
    if name not in d or d[name]["value"] < value:
        d[name] = {"value": value, "frame": frame}


def inspect_face(scene, f, hits):
    names = sorted(n for n in scene.objects.keys() if n.startswith(("Face", "Cheek", "Jaw", "Nose", "Lip", "Mouth", "Chin", "Eye", "Iris", "Pupil", "Teeth", "Tongue")) and scene.objects[n].type == 'MESH')
    actors = sorted(set((*LIMB,*HAND)))
    assert names
    trees = {}
    for n in (*actors, *names):
        v, t = surface(scene.objects[n])
        if t:
            arr = np.asarray(v)
            trees[n] = (BVHTree.FromPolygons(v, t, all_triangles=True), arr.min(axis=0), arr.max(axis=0))
    for a,b in product(actors,names):
        if a in trees and b in trees:
            at,al,ah = trees[a]; bt,bl,bh = trees[b]
            if np.any(al > bh) or np.any(bl > ah):
                continue
            if count := len(at.overlap(bt)):
                hits[f"{a} × {b}"].append([f, count])
    return names


def arm_pose(erig):
    return [(erig.matrix_world @ erig.pose.bones[n].head,
             (erig.matrix_world @ erig.pose.bones[n].matrix).to_quaternion()) for n in CHAIN[:3]]


def exact_changes(a, b):
    changes = differences(a[2]["Pull"], b[2]["Pull"])
    common = set(a[6]) & set(b[6])
    ext_a = {k: {x:v for x,v in a[6][k].items() if not FIRST < x+SHIFT < LAST}
             for k in common if k[0] == 'Pull'}
    ext_b = {k: {x:v for x,v in b[6][k].items() if not FIRST < x+SHIFT < LAST}
             for k in ext_a}
    return dict(fixed=differences(a[0], b[0]), shape_keys=differences(a[1], b[1]),
                non_Pull=[n for n in differences(a[2], b[2]) if n != "Pull"],
                protected_exterior=sorted(str(k) for k in differences(ext_a,ext_b)),
                common_pull_exterior_records=sum(len(v) for v in ext_a.values()),
                common_curve_option_diffs=sorted(str(k) for k in common if a[7][k]!=b[7][k]),
                protected_shared_key_record_diffs=sorted(str(k) for k in common
                     if (k[0]!='Pull' or k[1:] not in changes) and a[6][k] != b[6][k]),
                common_curve_count=len(common), Pull=sorted((key[-2], key[-1]) for key in changes))


def main(out, candidate, rounded, approved):
    scene, rig = load(candidate)
    c = records(scene, rig)
    key_grids = {k: tuple(sorted(f for f in coords if FIRST <= f <= LAST))
                 for k,coords in c[4].items()}
    times = set.union(*(set(t) for t in key_grids.values()))
    midpoint = {a + (b-a)*.5 for t in key_grids.values() for a,b in zip(t,t[1:])}
    inner_samples = {a + (b-a)*v for t in key_grids.values() for a,b in zip(t,t[1:])
                     for v in (.25,.5,.75)}
    sequence = sorted(ORIGINAL | inner_samples | times)
    assert len(ORIGINAL) == 4025 and len(CAST_REEL["Cast"]) == 241 and len(CAST_REEL["Reel"]) == 577
    unique_grids = set(key_grids.values())
    expected_grid = (grid(64,250,255)|grid(32,255,287)|grid(64,287,294))
    grid_report = {str(k): {'key_count':len(t), 'min_step':min(b-a for a,b in zip(t,t[1:])),
                       'missing_expected':sorted(expected_grid-set(t)), 'extra':sorted(set(t)-expected_grid)}
                   for k,t in key_grids.items()}

    scene, rig = load(rounded)
    r = records(scene, rig)
    objs = sorted(scene.objects, key=lambda o: o.name)
    hands = [scene.objects[n] for n in sorted(NON_INDEX)] + [scene.objects[n] for n in sorted(INDEX)]
    part0 = None
    h0, palms0, wrists0 = {}, {}, {}
    for f in sequence:
        set_frame(scene, f)
        dg = bpy.context.evaluated_depsgraph_get()
        erig, wrist = pose(rig, dg)
        if FIRST <= f <= LAST:
            palms0[f], sizes = hand_vertices(hands, dg)
            if part0 is None: part0 = sizes
            assert part0 == sizes
            wrists0[f] = wrist
        if True:
            h0[f] = protected_hash(objs, erig, dg, not FIRST < f < LAST)
    print(f"Measured rounded baseline at {len(sequence)} poses", flush=True)

    scene, rig = load(candidate)
    objs = sorted(scene.objects, key=lambda o: o.name)
    hands = [
        scene.objects[n] for n in (*sorted(NON_INDEX), *sorted(INDEX))]
    peak, face_hits = defaultdict(dict), defaultdict(list)
    mismatches, splice, positions = [], {}, {}
    for f in sequence:
        set_frame(scene, f)
        dg = bpy.context.evaluated_depsgraph_get()
        erig, wrist = pose(rig, dg)
        if h0[f] != protected_hash(objs, erig, dg, not FIRST < f < LAST):
            mismatches.append(f)
        if not FIRST <= f <= LAST:
            continue
        wrist0 = wrists0[f]
        angles = erig.pose.bones
        t = np.linalg.norm(wrist[:3, 3] - wrist0[:3, 3])
        bound = t + .25 * np.linalg.norm(wrist[:3, :3] - wrist0[:3, :3], ord=2)
        current, sizes = hand_vertices(hands, dg)
        assert sizes == part0
        n_non_index = sum(sizes[:len(NON_INDEX)])
        ds = np.linalg.norm(current - palms0[f], axis=1)
        # Mesh topology and vertex order are also checked by the static scope.
        metrics = dict(wrist_origin_BU=t, wrist_bound_at_0p25_BU=bound,
                       non_index_vertices_BU=ds[:n_non_index].max(),
                       all_hand_vertices_BU=ds.max(),
                       wrist_bend_deg=math.degrees(angles["forearm.L"].y_axis.angle(angles["hand.L"].y_axis)))
        for label, filt in (("original", f in ORIGINAL), ("strictly_between_bake_keys", f in inner_samples),
                            ("midpoints", f in midpoint), ("key_times", f in times), ("all", True), ("loaded", 255 <= f <= 287)):
            if filt:
                for name, value in metrics.items():
                    update(peak[label], name, value, f)
        if f in (FIRST, LAST):
            splice[f] = {k: float(v) for k, v in metrics.items()}
        positions[f] = arm_pose(erig)
        if f in FACE_GRID:
            face_names = inspect_face(scene, f, face_hits)
    del palms0, wrists0
    print(f"Measured rebake at {len(sequence)} poses", flush=True)

    scene, rig = load(approved)
    v = records(scene, rig)
    shared, shared_diffs = 0, []
    for k in sorted(v[4]):
        for f, weight in sorted(v[4][k].items()):
            if f in c[4][k]:
                shared += 1
                if c[4][k][f] != weight:
                    shared_diffs.append((k, f, c[4][k][f] - weight))
    approved_movement = {}
    approved_face_hits = defaultdict(list)
    anchor_v3c = {}
    for f in sequence:
        set_frame(scene, f)
        erig = rig.evaluated_get(bpy.context.evaluated_depsgraph_get())
        if f in FACE_GRID:
            inspect_face(scene, f, approved_face_hits)
        if f in (FIRST, LAST):
            anchor_v3c[f] = h0[f] == protected_hash(sorted(scene.objects,key=lambda o:o.name), erig,
                                                    bpy.context.evaluated_depsgraph_get(), True)
        if f not in positions:
            continue
        for n, (head, rot), (refhead, refrot) in zip(CHAIN[:3], positions[f], arm_pose(erig)):
            update(approved_movement, f"{n} head_BU", (head - refhead).length, f)
            update(approved_movement, f"{n} rotation_deg", angular(rot, refrot) if rot != refrot else 0., f)
    newly_hit = {k: sorted({f for f,n in r}-{f for f,n in approved_face_hits.get(k,[])})
                 for k,r in face_hits.items()}
    shared_delta = max((abs(row[2]) for row in shared_diffs), default=0.)

    vs_rounded, vs_v3c = exact_changes(c, r), exact_changes(c, v)
    arm = {(p, i) for p in ARM_PATHS for i in range(3 if p == LOC else 4)}
    all_expected = arm | {(INDEX_PATH, i) for i in range(4)}
    checks = {
        "exact_static_and_expected_Pull_channels": all(not val for d in (vs_rounded, vs_v3c) for k, val in d.items()
              if k in {"fixed","shape_keys","non_Pull","protected_exterior","common_curve_option_diffs","protected_shared_key_record_diffs"})
        and set(vs_rounded["Pull"]) == all_expected and set(vs_v3c["Pull"]) == arm,
        "clavicle_exterior_neutral": c[5],
        "same_values_at_all_shared_v3c_bake_keys": not shared_diffs,
        "protected_eval_exact_on_full_grid": not mismatches,
        "splice_eval_exact": set(splice) == set(anchor_v3c) == {FIRST,LAST} and all(anchor_v3c.values()) and not set(splice) & set(mismatches) and
        all(val[k] == 0. for val in splice.values()
            for k in ("wrist_origin_BU", "wrist_bound_at_0p25_BU", "all_hand_vertices_BU")),
        "planting_gate": all(peak["all"][k]["value"] < EPS
                             for k in ("wrist_origin_BU", "wrist_bound_at_0p25_BU", "non_index_vertices_BU")),
        "loaded_all_hand_gate": peak["loaded"]["all_hand_vertices_BU"]["value"] < EPS,
        "wrist_bend_below_45": peak["all"]["wrist_bend_deg"]["value"] < 45.,
        "no_new_face_crossings_vs_v3c": not any(newly_hit.values()),
        "saved_arm_grid_exact": len(unique_grids)==1 and times==expected_grid and not (midpoint & times),
    }
    data = dict(
        sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (candidate, rounded, approved)},
        checks=checks, compared_pose_counts=dict(total=len(sequence), original=len(ORIGINAL),
        exterior=sum(not FIRST < f < LAST for f in sequence), splice=len(splice),
        Cast=len(CAST_REEL["Cast"]), Reel=len(CAST_REEL["Reel"]), face_per_file=len(FACE_GRID), middle_points=len(midpoint), midpoints_not_in_original=len(midpoint-ORIGINAL),
        between_in_edit_window=sum(FIRST<=f<=LAST for f in sequence),
        loaded=sum(255 <= f <= 287 for f in sequence), rebake_key_times=len(times),
        strictly_between_bake_keys=len(inner_samples), new_strictly_between_not_in_original=len(inner_samples-ORIGINAL)),
        maxima_vs_rounded=peak, splice=splice, exact_diff_frames=mismatches,
        static_vs_rounded=vs_rounded, static_vs_v3c=vs_v3c, shared_v3c_arm_key_values=shared,
        shared_v3c_key_value_differences=shared_diffs, shoulder_pose_maxima_vs_v3c=approved_movement,
        mesh_vertices=dict(zip((*sorted(NON_INDEX),*sorted(INDEX)),part0)),
        face_inventory=face_names, face_crossings=face_hits, approved_face_crossings=approved_face_hits,
        newly_hit_vs_approved=newly_hit, anchor_approved_exact_vs_rounded=anchor_v3c,
        key_grid=grid_report, maximum_absolute_shared_key_delta=shared_delta,
        face_grid="1/32 at f250–294 inclusive", saved_rebake_arm_records_sha256=hashlib.sha256(
            repr([(k, val) for k, val in sorted(c[2]["Pull"].items()) if k[-2] in ARM_PATHS]).encode()).hexdigest())
    out.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(checks, indent=2), flush=True)
    assert all(checks.values()), "See saved measurements"


if __name__ == "__main__":
    main(*(Path(arg) for arg in sys.argv[sys.argv.index("--")+1:]))
