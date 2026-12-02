"""Pull-only FK bake of a chest-local clavicle adjustment and two-link IK.

This is a clearance study, not an approved replacement for Pull.

Import apply_shoulder(scene, profile) for integration, or run with Blender:
    blender -b --factory-startup --python-exit-code 1 --python apply_shoulder.py \
        -- --output NEW.blend
"""
import argparse
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Quaternion as Q, Vector as V

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "rough-pull-wrap-study"))
from apply_wrap import (ARM, FIRST, LAST, PULL, RIG, SCENE, X, Y, Z, digest,
                        hermite, mtx, outside_curve, pull_bag, set_frame)

BASE = HERE.parent / "rough-pull-v3c/rounded-thumb-base.blend"
BASE_SHA = "65c8c59aa0c7a9b6ea8c5ecd44c0e9dc62abd11f0e39b01b2597bc55d10d9c6c"
PROFILE = HERE / "profile.json"
OUTPUT = HERE / "pull-shoulder-study.blend"
CHAIN = ("clavicle.L", *ARM)
ROT = {n: f'pose.bones["{n}"].rotation_quaternion' for n in CHAIN}
LOC = 'pose.bones["clavicle.L"].location'
SHIFT = PULL[0] - 1
STEP = 1 / 16


def solve(matrices, chest, lengths, controls):
    """All matrices in armature space; neither chain length nor wrist moves.

    Chest-local +X is outboard, +Y up, +Z forward. Positive yaw protracts;
    negative pitch depresses. Elbow swivel uses the nearest old elbow as
    the pole reference. Transport the stock axial orientations, then roll.
    """
    clav, upper, fore, hand = matrices
    yaw, pitch, lateral, forward, swivel, upper_roll, fore_roll = controls
    if not any(controls):
        return matrices
    x, y, z = (chest @ axis for axis in (X, Y, Z))
    rot = Q(z, math.radians(pitch)) @ Q(y, -math.radians(yaw))
    cl = clav.translation + lateral*x + forward*z
    sh = cl + rot @ (upper.translation - clav.translation)
    ray = hand.translation - sh
    a, c = lengths
    d = ray.length
    if not abs(a-c) < d < a+c:
        raise ValueError(f"Fixed wrist unreachable: shoulder distance {d:.7f} BU")
    aim = ray / d
    along = (a*a + d*d - c*c) / (2*d)
    pole = fore.translation - sh
    pole = (pole - aim*pole.dot(aim)).normalized()
    elbow = sh + aim*along + (Q(aim, math.radians(swivel)) @ pole) * math.sqrt(a*a-along*along)
    ua, fa = (elbow-sh).normalized(), (hand.translation-elbow).normalized()
    qu, qf = (m.to_quaternion() for m in (upper, fore))
    qu = Q(ua, math.radians(upper_roll)) @ (qu@Y).rotation_difference(ua) @ qu
    qf = Q(fa, math.radians(fore_roll)) @ (qf@Y).rotation_difference(fa) @ qf
    return mtx(rot@clav.to_quaternion(), cl), mtx(qu, sh), mtx(qf, elbow), hand


def _write(fc, times, values, left, right, exterior):
    for k in reversed(tuple(fc.keyframe_points)):
        if FIRST < k.co.x + SHIFT < LAST:
            fc.keyframe_points.remove(k, fast=True)
    for j, (f, value, a, b) in enumerate(zip(times, values, left, right)):
        t = f-SHIFT
        k = fc.keyframe_points.insert(t, value, options={"FAST"})
        da = (f-times[j-1])/3 if j else (f-FIRST)/3
        db = (times[j+1]-f)/3 if j+1 < len(times) else (LAST-f)/3
        k.interpolation = "BEZIER"
        k.handle_left_type = k.handle_right_type = "FREE"
        k.handle_left = t-da, value-da*a
        k.handle_right = t+db, value+db*b
    fc.update()
    # Insertion can shorten even FREE handles. Neither boundary key nor any
    # key or handle outside the open interval is allowed to change.
    for k in fc.keyframe_points:
        if k.co.x in exterior:
            k.handle_left, k.handle_right = exterior[k.co.x][-2:]
    assert outside_curve(fc) == exterior, (fc.data_path, fc.array_index)


def apply_shoulder(scene, profile=None):
    """Apply once to a compatible rounded-thumb Pull scene. No I/O or save."""
    if profile is None:
        profile = json.loads(PROFILE.read_text())["keys"]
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
    kinds = {ROT[CHAIN[0]]: 4}
    if any(row[3] or row[4] for row in profile):
        kinds[LOC] = 3
    assert not any(fc.data_path in {LOC, ROT[CHAIN[0]]} for fc in bag.fcurves)
    for fs in old.values():
        for fc in fs:
            assert fc and not fc.mute and not fc.modifiers
            ex = outside_curve(fc)
            for tx in (FIRST-SHIFT, LAST-SHIFT):
                assert ex[tx][1] == "BEZIER" and ex[tx][4:6] == ("FREE", "FREE")

    initial = scene.frame_current + scene.frame_subframe
    nsteps = round((LAST-FIRST)/STEP)
    times = [FIRST+i*STEP for i in range(1, nsteps)]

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

    # Cache all input samples before touching the action. The one-sided
    # derivatives retain the frozen curve knots without smoothing across them.
    sample(FIRST)
    sample(LAST)
    off = 1/256
    middles, lows, highs = ([sample(t+d) for t in times] for d in (0, -off, off))
    for n, fs in old.items():
        for i, fc in enumerate(fs):
            path = ROT[n]
            m, lo, hi = ([a[path][i] for a in arows] for arows in (middles, lows, highs))
            _write(fc, times, m, [(v-a)/off for v, a in zip(m, lo)],
                   [(b-v)/off for v, b in zip(m, hi)], outside_curve(fc))
    for path, count in kinds.items():
        for i in range(count):
            m, lo, hi = ([a[path][i] for a in arows] for arows in (middles, lows, highs))
            fc = bag.fcurves.new(path, index=i)
            value = float(path == ROT[CHAIN[0]] and i == 0)
            # Identity/default before, at, and after both boundaries.
            for f in (PULL[0], FIRST, LAST, PULL[1]):
                k = fc.keyframe_points.insert(f-SHIFT, value)
                k.interpolation = "BEZIER"
                k.handle_left_type = k.handle_right_type = "FREE"
                k.handle_left = (f-SHIFT-STEP/3, value)
                k.handle_right = (f-SHIFT+STEP/3, value)
            _write(fc, times, m, [(v-a)/off for v, a in zip(m, lo)],
                   [(b-v)/off for v, b in zip(m, hi)], outside_curve(fc))
    rig.update_tag()
    set_frame(scene, initial)
    return {"rotation_channels": 16, "location_channels": kinds.get(LOC, 0),
            "window_open": [FIRST, LAST], "step_frames": STEP}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", type=Path, default=OUTPUT)
    p.add_argument("--profile", type=Path, default=PROFILE)
    a = p.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    out = a.output.resolve()
    assert not out.exists(), "Choose a new output (never overwrite an existing source)."
    assert digest(BASE) == BASE_SHA
    bpy.ops.wm.open_mainfile(filepath=str(BASE), load_ui=False)
    scene = bpy.data.scenes[SCENE]
    bpy.context.window.scene = scene
    print(apply_shoulder(scene, json.loads(a.profile.read_text())["keys"]), flush=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(out), compress=True)
    assert digest(BASE) == BASE_SHA
    print(out, digest(out), flush=True)


if __name__ == "__main__":
    main()
