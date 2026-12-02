"""Read-only wrist gate and precise edit-scope comparison to rounded and v3c."""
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
ASSET = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ASSET / "review/rough-pull-v3c/digit-check"),
                str(ASSET / "source/rough-pull-shoulder-study")]
from check_digits import (ALL_GATES, CONTROLS, INDEX, PADS, RIG, SCENE,
                          SLEEVE, canonical, differences, grid, matrix,
                          pull_bag, scope, selected_scene, set_frame)
from check_shoulder import (CHAIN, FIRST, LAST, LIMB, LOC, ROT, SHIFT,
                            angular, clavicle_window_is_exact, outside_curve)
from measure_wrap import CAST, REEL, surface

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
    arm = {(fc.data_path, fc.array_index): outside_curve(fc)
           for fc in pull_bag(rig).fcurves if fc.data_path in ARM_PATHS}
    coords = {(fc.data_path, fc.array_index):
              {p.co.x + SHIFT: p.co.y for p in fc.keyframe_points}
              for fc in pull_bag(rig).fcurves if fc.data_path in ARM_PATHS}
    return fix, keys, actions, arm, coords, clavicle_window_is_exact(rig)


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
        mat = np.array(e.matrix_world, dtype=np.float32)
        result.append(verts(mesh) @ mat[:3, :3].T + mat[:3, 3])
        e.to_mesh_clear()
    return np.concatenate(result)


def pose(rig, dg):
    erig = rig.evaluated_get(dg)
    wrist = np.array(erig.matrix_world @ erig.pose.bones["hand.L"].matrix)
    return erig, wrist


def update(d, name, value, frame):
    value = float(value)
    if name not in d or d[name]["value"] < value:
        d[name] = {"value": value, "frame": frame}


def inspect_face(scene, f, hits):
    names = [n for n in scene.objects.keys() if n.startswith(("Face", "Cheek", "Jaw"))]
    trees = {}
    for n in (*LIMB, *sorted(names)):
        v, t = surface(scene.objects[n])
        if t:
            trees[n] = BVHTree.FromPolygons(v, t, all_triangles=True)
    for a in LIMB:
        for b in names:
            if a in trees and b in trees:
                count = len(trees[a].overlap(trees[b]))
                if count:
                    hits[f"{a} × {b}"].append([f, count])


def exact_changes(a, b):
    changes = differences(a[2]["Pull"], b[2]["Pull"])
    return dict(fixed=differences(a[0], b[0]), shape_keys=differences(a[1], b[1]),
                non_Pull=[n for n in differences(a[2], b[2]) if n != "Pull"],
                protected_exterior=sorted(str(k) for k in b[3] if a[3].get(k) != b[3][k]),
                Pull=sorted((key[-2], key[-1]) for key in changes))


def main(out, candidate, rounded, approved):
    scene, rig = load(candidate)
    c = records(scene, rig)
    times, = {tuple(f for f in coords if FIRST <= f <= LAST)
              for coords in c[4].values()}
    inner_samples = {a + (b-a)*t for a, b in zip(times, times[1:]) for t in (.25, .5, .75)}
    assert not (set(times) & inner_samples)
    sequence = sorted(ORIGINAL | inner_samples | set(times))
    assert len(ORIGINAL) == 4025 and len(CAST_REEL["Cast"]) == 241 and len(CAST_REEL["Reel"]) == 577

    scene, rig = load(rounded)
    r = records(scene, rig)
    objs = sorted(scene.objects, key=lambda o: o.name)
    hands = [scene.objects[n] for n in sorted(NON_INDEX)] + [scene.objects[n] for n in sorted(INDEX)]
    n_non_index = sum(len(scene.objects[n].data.vertices) for n in NON_INDEX)
    h0, palms0, wrists0 = {}, {}, {}
    for f in sequence:
        set_frame(scene, f)
        dg = bpy.context.evaluated_depsgraph_get()
        erig, wrist = pose(rig, dg)
        if FIRST <= f <= LAST:
            palms0[f] = hand_vertices(hands, dg)
            wrists0[f] = wrist
        if f in ORIGINAL:
            h0[f] = protected_hash(objs, erig, dg, not FIRST < f < LAST)
    print(f"Measured rounded baseline at {len(sequence)} poses", flush=True)

    scene, rig = load(candidate)
    objs = sorted(scene.objects, key=lambda o: o.name)
    hands = [scene.objects[o.name] for o in hands] if False else [
        scene.objects[n] for n in (*sorted(NON_INDEX), *sorted(INDEX))]
    peak, face_hits = defaultdict(dict), defaultdict(list)
    mismatches, splice, positions = [], {}, {}
    for f in sequence:
        set_frame(scene, f)
        dg = bpy.context.evaluated_depsgraph_get()
        erig, wrist = pose(rig, dg)
        if f in ORIGINAL and h0[f] != protected_hash(objs, erig, dg, not FIRST < f < LAST):
            mismatches.append(f)
        if not FIRST <= f <= LAST:
            continue
        wrist0 = wrists0[f]
        angles = erig.pose.bones
        t = np.linalg.norm(wrist[:3, 3] - wrist0[:3, 3])
        bound = t + .25 * np.linalg.norm(wrist[:3, :3] - wrist0[:3, :3], ord=2)
        ds = np.linalg.norm(hand_vertices(hands, dg) - palms0[f], axis=1)
        # Mesh topology and vertex order are also checked by the static scope.
        metrics = dict(wrist_origin_BU=t, wrist_bound_at_0p25_BU=bound,
                       non_index_vertices_BU=ds[:n_non_index].max(),
                       all_hand_vertices_BU=ds.max(),
                       wrist_bend_deg=math.degrees(angles["forearm.L"].y_axis.angle(angles["hand.L"].y_axis)))
        for label, filt in (("original", f in ORIGINAL), ("strictly_between_bake_keys", f in inner_samples),
                            ("all", True), ("loaded", 255 <= f <= 287)):
            if filt:
                for name, value in metrics.items():
                    update(peak[label], name, value, f)
        if f in (FIRST, LAST):
            splice[f] = {k: float(v) for k, v in metrics.items()}
        if f in FACE_GRID:
            positions[f] = [(erig.matrix_world @ angles[n].head,
                             (erig.matrix_world @ angles[n].matrix).to_quaternion()) for n in CHAIN[:3]]
            inspect_face(scene, f, face_hits)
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
    for f in sorted(FACE_GRID):
        set_frame(scene, f)
        erig = rig.evaluated_get(bpy.context.evaluated_depsgraph_get())
        for n, (head, rot) in zip(CHAIN[:3], positions[f]):
            b = erig.pose.bones[n]
            update(approved_movement, f"{n} head_BU", (head - erig.matrix_world @ b.head).length, f)
            update(approved_movement, f"{n} rotation_deg",
                   angular(rot, (erig.matrix_world @ b.matrix).to_quaternion()), f)

    vs_rounded, vs_v3c = exact_changes(c, r), exact_changes(c, v)
    arm = {(p, i) for p in ARM_PATHS for i in range(3 if p == LOC else 4)}
    all_expected = arm | {(INDEX_PATH, i) for i in range(4)}
    checks = {
        "exact_static_and_expected_Pull_channels": all(not val for d in (vs_rounded, vs_v3c)
                                                      for k, val in d.items() if k != "Pull")
        and set(vs_rounded["Pull"]) == all_expected and set(vs_v3c["Pull"]) == arm,
        "clavicle_exterior_neutral": c[5],
        "same_values_at_all_shared_v3c_bake_keys": not shared_diffs,
        "protected_eval_exact_on_original_grid": not mismatches,
        "splice_eval_exact": not set(splice) & set(mismatches) and
        all(val[k] == 0. for val in splice.values()
            for k in ("wrist_origin_BU", "wrist_bound_at_0p25_BU", "all_hand_vertices_BU")),
        "planting_gate": all(peak["all"][k]["value"] < EPS
                             for k in ("wrist_origin_BU", "wrist_bound_at_0p25_BU", "non_index_vertices_BU")),
        "loaded_all_hand_gate": peak["loaded"]["all_hand_vertices_BU"]["value"] < EPS,
        "wrist_bend_below_45": peak["all"]["wrist_bend_deg"]["value"] < 45.,
        "no_face_crossings": not face_hits,
    }
    data = dict(
        sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (candidate, rounded, approved)},
        checks=checks, compared_pose_counts=dict(total=len(sequence), original=len(ORIGINAL),
        exterior=sum(not FIRST < f < LAST for f in ORIGINAL), splice=len(splice),
        Cast=len(CAST_REEL["Cast"]), Reel=len(CAST_REEL["Reel"]), face=len(FACE_GRID),
        loaded=sum(255 <= f <= 287 for f in sequence), rebake_key_times=len(times),
        strictly_between_bake_keys=len(inner_samples), new_strictly_between_not_in_original=len(inner_samples-ORIGINAL)),
        maxima_vs_rounded=peak, splice=splice, exact_diff_frames=mismatches,
        static_vs_rounded=vs_rounded, static_vs_v3c=vs_v3c, shared_v3c_arm_key_values=shared,
        shared_v3c_key_value_differences=shared_diffs, shoulder_pose_maxima_vs_v3c=approved_movement,
        face_crossings=face_hits, saved_rebake_arm_records_sha256=hashlib.sha256(
            repr([(k, val) for k, val in sorted(c[2]["Pull"].items()) if k[-2] in ARM_PATHS]).encode()).hexdigest())
    out.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(checks, indent=2), flush=True)
    assert all(checks.values()), "See saved measurements"


if __name__ == "__main__":
    main(*(Path(arg) for arg in sys.argv[sys.argv.index("--")+1:]))
