"""Rebake v3c's frozen shoulder solve, then run its unchanged index arc.

The sampling/write driver below is local to this study. Profile evaluation,
arm IK, rounded source and final digit pass are the v3c originals.
"""
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import sys

import bpy
from mathutils import Quaternion as Q, Vector as V

sys.dont_write_bytecode = True
SOURCE = Path(__file__).resolve().parents[1]
V3C = SOURCE / "rough-pull-v3c"
STUDY = SOURCE / "rough-pull-shoulder-study"
sys.path[:0] = [str(STUDY), str(V3C)]
from apply_shoulder import (ARM, BASE, BASE_SHA, CHAIN, FIRST, LAST, LOC,
                            PULL, RIG, ROT, SCENE, SHIFT, STEP, Y,
                            hermite, outside_curve, pull_bag, set_frame, solve)
from apply_index_arc import apply as apply_index

PROFILE = V3C / "shoulder-profile.json"
APPROVED = V3C / "angler-minnow-rough-pull-v3c-study.blend"
INPUTS = {
    BASE: BASE_SHA,
    APPROVED: "49258f789a2c78b0bbd63a7462225057d08adccfbe5b66730c57c3da234f09fa",
    PROFILE: "8f499eb40b06ae752e7d6057bd43332071bf4797dedfc8479897682f9c63f82d",
    STUDY / "apply_shoulder.py": "6077309f05ac9f4ad483f392a1ea680a27c275023c48a7d2bee6a8b363a8a13e",
    V3C / "apply_index_arc.py": "48e64ef306cec2dd718dd47c8943cfa56514efe59aff5db4f327ec951053e17f",
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def bake_times(bag, bones, profile):
    # Include every original input knot on the chain and its ancestors. Do
    # not let derivative probes cross source/beat knots. Use a finer grid
    # on the two transfers, where the wrist has the highest curvature.
    ancestors = {b.path_from_id() + "." for b in bones[CHAIN[0]].parent_recursive}
    paths = {ROT[n] for n in ARM}
    frozen = {k.co.x + SHIFT for fc in bag.fcurves
              if fc.data_path in paths or any(fc.data_path.startswith(p) for p in ancestors)
              for k in fc.keyframe_points if FIRST < k.co.x + SHIFT < LAST}
    grid = {i / n for a, b, n in ((FIRST, 255, 128), (255, 287, 32), (287, LAST, 128))
            for i in range(a * n, b * n + 1)}
    return sorted(grid | frozen | {row[0] for row in profile})


def write_dense(fc, times, values, left, right):
    exterior = outside_curve(fc)
    points = fc.keyframe_points
    for key in reversed(tuple(points)):
        if FIRST < key.co.x + SHIFT < LAST:
            points.remove(key, fast=True)
    # FAST insert still treats nearby times as the same key in Blender
    # 4.5. Append raw points first so sub-.01 spacing cannot replace a
    # neighbour or even a protected splice anchor.
    n = len(points)
    points.add(len(times))
    bounds = [FIRST, *times, LAST]
    for j, (f, v, a, b) in enumerate(zip(times, values, left, right), 1):
        key = points[n+j-1]
        t = f-SHIFT
        da, db = (f-bounds[j-1])/3, (bounds[j+1]-f)/3
        key.co = (t, v)
        key.interpolation = "BEZIER"
        key.handle_left_type = key.handle_right_type = "FREE"
        key.handle_left = (t-da, v-da*a)
        key.handle_right = (t+db, v+db*b)
    fc.update()
    for key in points:
        if key.co.x in exterior:
            key.handle_left, key.handle_right = exterior[key.co.x][-2:]
    assert outside_curve(fc) == exterior, (fc.data_path, fc.array_index)
    assert [k.co.x for k in points if FIRST < k.co.x + SHIFT < LAST] == [
        f-SHIFT for f in times], (fc.data_path, fc.array_index)


def rebake(scene, profile):
    """Local v3c apply_shoulder driver; only sampling and tangents differ."""
    assert scene == bpy.context.scene and scene.name == SCENE
    assert profile[0] == [FIRST, 0, 0, 0, 0, 0, 0, 0]
    assert profile[-1] == [LAST, 0, 0, 0, 0, 0, 0, 0]
    assert all(a[0] < b[0] and len(a) == 8 for a, b in zip(profile, profile[1:]))
    columns = [tuple((r[0], r[i]) for r in profile) for i in range(1, 8)]
    rig = scene.objects[RIG]
    bag = pull_bag(rig)
    assert rig.animation_data.action is None
    bones = rig.pose.bones
    rests = {n: bones[n].parent.bone.matrix_local.inverted() @ bones[n].bone.matrix_local
             for n in CHAIN}
    lengths = tuple(bones[n].bone.length for n in ARM[:2])
    assert all(bones[n].rotation_mode == "QUATERNION" and not bones[n].constraints for n in CHAIN)
    assert all((rests[n].translation - Y*bones[n].parent.bone.length).length < 1e-6
               for n in ARM)
    old = {n: [bag.fcurves.find(ROT[n], index=i) for i in range(4)] for n in ARM}
    kinds = {ROT[CHAIN[0]]: 4, LOC: 3}
    assert not any(fc.data_path in kinds for fc in bag.fcurves)
    for fs in old.values():
        for fc in fs:
            assert fc and not fc.mute and not fc.modifiers
            ex = outside_curve(fc)
            for tx in (FIRST-SHIFT, LAST-SHIFT):
                assert ex[tx][1] == "BEZIER" and ex[tx][4:6] == ("FREE", "FREE")

    initial = scene.frame_current + scene.frame_subframe
    all_times = bake_times(bag, bones, profile)
    times = all_times[1:-1]

    @lru_cache(None)
    def sample(f):
        set_frame(scene, f)
        assert all(bones[n].location.length < 1e-8 and
                   (bones[n].scale - V((1, 1, 1))).length < 1e-8 for n in CHAIN)
        if f in (FIRST, LAST):
            assert tuple(bones[CHAIN[0]].rotation_quaternion) == (1, 0, 0, 0)
        base = tuple(bones[n].matrix.copy() for n in CHAIN)
        p = tuple(hermite(f, keys) for keys in columns)
        target = solve(base, bones["chest"].matrix.to_quaternion(), lengths, p)
        parent = bones["chest"].matrix
        row = {}
        for n, mat in zip(CHAIN, target):
            basis = (parent @ rests[n]).inverted() @ mat
            parent = mat
            if n in old:
                ref = Q(tuple(fc.evaluate(f-SHIFT) for fc in old[n]))
                if not any(p):
                    row[ROT[n]] = tuple(ref)
                    continue
                q = basis.to_quaternion()
                if q.dot(ref) < 0.:
                    q.negate()
                row[ROT[n]] = tuple(value*ref.magnitude for value in q)
                assert basis.translation.length < 2e-6, (f, n, basis.translation[:])
            elif not any(p):
                row[ROT[n]] = (1., 0., 0., 0.)
                row[LOC] = (0., 0., 0.)
            else:
                row[ROT[n]] = tuple(basis.to_quaternion())
                row[LOC] = tuple(basis.translation)
        return row

    # Keep the original solved values at knots. Estimate each tangent from
    # its own segment using a second-order one-sided difference, so the
    # other side's curvature cannot leak over a frozen key.
    sample(FIRST)
    sample(LAST)
    samples = []
    for a, f, b in zip(all_times, times, all_times[2:]):
        hl, hr = (f-a)/4, (b-f)/4
        samples.append((hl, hr, sample(f), sample(f-hl), sample(f-2*hl),
                        sample(f+hr), sample(f+2*hr)))

    def write(fc):
        p, i = fc.data_path, fc.array_index
        values, left, right = [], [], []
        for hl, hr, mid, lo, lo2, hi, hi2 in samples:
            m = mid[p][i]
            values.append(m)
            left.append((3*m-4*lo[p][i]+lo2[p][i])/(2*hl))
            right.append((-3*m+4*hi[p][i]-hi2[p][i])/(2*hr))
        write_dense(fc, times, values, left, right)

    for fs in old.values():
        for fc in fs:
            write(fc)
    for path, count in kinds.items():
        for i in range(count):
            fc = bag.fcurves.new(path, index=i)
            value = float(path == ROT[CHAIN[0]] and i == 0)
            for f in (PULL[0], FIRST, LAST, PULL[1]):
                k = fc.keyframe_points.insert(f-SHIFT, value)
                k.interpolation = "BEZIER"
                k.handle_left_type = k.handle_right_type = "FREE"
                # Retain the v3c exterior records, including inward handles.
                k.handle_left = (f-SHIFT-STEP/3, value)
                k.handle_right = (f-SHIFT+STEP/3, value)
            write(fc)
    rig.update_tag()
    set_frame(scene, initial)
    print(f"Baked {len(times)} interior poses on each of 19 Pull channels", flush=True)


def main(shoulder, output):
    assert shoulder != output and not shoulder.exists() and not output.exists()
    for path, expected in INPUTS.items():
        assert sha(path) == expected, path
    bpy.ops.wm.open_mainfile(filepath=str(BASE), load_ui=False)
    scene = bpy.data.scenes[SCENE]
    bpy.context.window.scene = scene
    rebake(scene, json.loads(PROFILE.read_text())["keys"])
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(shoulder), compress=True)
    apply_index(shoulder, output)
    for path, expected in INPUTS.items():
        assert sha(path) == expected, path
    print(f"{sha(output)}  {output}", flush=True)


if __name__ == "__main__":
    main(*(Path(p).resolve() for p in sys.argv[sys.argv.index("--")+1:]))
