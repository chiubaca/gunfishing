"""Rebuild the inspection-only Cast arm study from the approved pressure source."""
import argparse
import hashlib
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "rough-v1"))
from build_rough import SCENE, RIG, X, Y, Z, beat, mtx, rot, selected_scene

BASE = HERE.parent / "rough-pull-sleeve-pressure/pull-sleeve-pressure-study.blend"
BASE_SHA = "815f2e4c7fa07bca14bb5fea0f34ac54a20d50eb8988559ffd9558fcd0f0b11e"
OUTPUT = HERE / "angler-minnow-rough-cast-arms-v2.blend"
FIRST, LAST = 32, 52
SUBDIV = 16
ARM_R = ("clavicle.R", "upper_arm.R", "forearm.R", "hand.R")
ARM_L = ("upper_arm.L", "forearm.L", "hand.L")


def frame_set(s, f):
    s.frame_set(int(f), subframe=f % 1)


def relative(b, parent, pose):
    return b.bone.convert_local_to_pose(
        pose, b.bone.matrix_local, parent_matrix=parent,
        parent_matrix_local=b.parent.bone.matrix_local, invert=True)


def arm(rig, names, shoulder_parent, shoulder, hand, pole, roll=(0, 0)):
    """Solve positions as two rigid links; swing from stock, then distribute roll."""
    upper, fore, wrist = (rig.pose.bones[n] for n in names)
    d = hand.translation - shoulder
    aim = d.normalized()
    a, b = upper.bone.length, fore.bone.length
    if not abs(a-b) < d.length < a+b:
        raise ValueError(f"{names[0]} target beyond unchanged limb reach: {d.length}")
    u = (a*a + d.length_squared - b*b) / (2*d.length)
    bend = (pole - aim * pole.dot(aim)).normalized()
    e = shoulder + aim*u + bend*math.sqrt(max(0., a*a-u*u))
    new_mats = {}
    result = {}
    for b, head, tail, twist in ((upper, shoulder, e, roll[0]),
                                 (fore, e, hand.translation, roll[1])):
        ref = b.matrix.to_quaternion()
        along = (tail-head).normalized()
        q = rot(along, twist) @ (ref @ Y).rotation_difference(along) @ ref
        new_mats[b.name] = mtx(q, head)
    new_mats[wrist.name] = hand
    for b, p in ((upper, shoulder_parent), (fore, new_mats[upper.name]), (wrist, new_mats[fore.name])):
        q = relative(b, p, new_mats[b.name]).to_quaternion().normalized()
        q.make_compatible(b.rotation_quaternion)
        result[b.name] = q
    return result


def edit(rig, right, left):
    """right=(clav raise/back, elbow swivel, upper/fore roll);
    left=(outboard/forward/up wrist BU, outboard pole mix, upper/fore roll).
    Controls are chest-relative; neither hand's orientation is steered here.
    """
    pb = rig.pose.bones
    chest = pb["chest"]
    q = (chest.matrix @ chest.bone.matrix_local.inverted()).to_quaternion()
    clav, upper, fore, hand = (pb[n] for n in ARM_R)
    raise_, backswing, swivel, twist_u, twist_f = right
    c = clav.matrix.copy()
    newc = mtx(rot(q@Z, -backswing) @ rot(q@Y, raise_) @ c.to_quaternion(), c.translation)
    shoulder = (newc @ c.inverted() @ upper.matrix).translation
    target = hand.matrix.copy()
    old_pole = fore.head - upper.head
    axis = (target.translation-shoulder).normalized()
    out = arm(rig, ARM_R[1:], newc, shoulder, target, rot(axis, swivel) @ old_pole,
              (twist_u, twist_f))
    new_q = relative(clav, chest.matrix, newc).to_quaternion().normalized()
    new_q.make_compatible(clav.rotation_quaternion)
    out[clav.name] = new_q

    upper, fore, hand = (pb[n] for n in ARM_L)
    x, y, z, mix, twist_u, twist_f = left
    target = hand.matrix.copy()
    target.translation += q @ Vector((x, -y, z))
    along = (hand.head-upper.head).normalized()
    pole = fore.head-upper.head
    pole = (pole-along*pole.dot(along)).normalized()
    new_pole = q @ Vector((1, .05, -.28))
    out.update(arm(rig, ARM_L, pb["clavicle.L"].matrix, upper.head, target,
                   pole.lerp(new_pole, mix), (twist_u, twist_f)))
    return out


def profile(f):
    # Draw the rod-side shoulder down/back while the raised elbow unwinds.
    # Roll is split to reduce skin bunching without dragging the gauntlet
    # into the cork. Ease the free-hand sweep back after the main read.
    r = beat(tuple((t, Vector(p)) for t, p in (
        (FIRST, (0, 0, 0, 0, 0)),
        (36, (-11.4, 8.7, 25.5, 24.0, -11.8)),
        (42, (-11.4, 8.7, 25.5, 24.0, -11.8)),
        (47, (-8.2, 5.0, 22.0, 23.0, -10.5)),
        (LAST, (0, 0, 0, 0, 0)),
    )), f)
    l = beat(((FIRST, 0.), (36, 1.), (45, 1.), (LAST, 0.)), f)
    return (r, (l*x for x in (.31, .08, .05, .65, 0., 0.)))


def key(fc, t, value, left, right, step):
    p = fc.keyframe_points.insert(t, value, options={"FAST"})
    p.interpolation = "BEZIER"
    p.handle_left_type = p.handle_right_type = "FREE"
    p.handle_left = (t-step/3, value-left*step/3)
    p.handle_right = (t+step/3, value+right*step/3)


def write(scene, subdivisions=SUBDIV):
    rig = scene.objects[RIG]
    track, = rig.animation_data.nla_tracks
    strip = track.strips["Cast"]
    action, slot = strip.action, strip.action_slot
    assert action.name == "Cast" and strip.frame_start == 1 and strip.frame_end == 61
    curves = action.layers[0].strips[0].channelbag(slot).fcurves
    paths = {n: rig.pose.bones[n].path_from_id("rotation_quaternion") for n in (*ARM_R, *ARM_L)}
    fs = [i/subdivisions for i in range(FIRST*subdivisions, LAST*subdivisions+1)]
    frame_set(scene, FIRST)
    stock_clav = tuple(rig.pose.bones[ARM_R[0]].rotation_quaternion)
    assert stock_clav == (1.0, 0.0, 0.0, 0.0)
    for n in paths:
        b = rig.pose.bones[n]
        assert b.rotation_mode == "QUATERNION" and not b.constraints
        assert tuple(b.location) == (0.,0.,0.) and tuple(b.scale) == (1.,1.,1.)
    samples = {}
    for f in fs[1:-1]:
        frame_set(scene, f)
        samples[f] = edit(rig, *profile(f))
    h = 1/subdivisions
    for n, path in paths.items():
        for j in range(4):
            fc = curves.find(path, index=j)
            if n == ARM_R[0]:
                assert fc is None
                fc = curves.new(path, index=j)
                bounds = (stock_clav[j], stock_clav[j])
                slopes = (0., 0.)
            else:
                assert fc and not fc.modifiers
                p0, p1 = (next(p for p in fc.keyframe_points if p.co.x == t) for t in (FIRST, LAST))
                bounds = (p0.co.y, p1.co.y)
                slopes = ((p0.handle_right.y-p0.co.y)/(p0.handle_right.x-p0.co.x),
                          (p1.co.y-p1.handle_left.y)/(p1.co.x-p1.handle_left.x))
                for k in reversed(range(len(fc.keyframe_points))):
                    p = fc.keyframe_points[k]
                    if FIRST < p.co.x < LAST:
                        fc.keyframe_points.remove(p, fast=True)
                p0, p1 = (next(p for p in fc.keyframe_points if p.co.x == t) for t in (FIRST, LAST))
                p0.handle_right = (FIRST+h/3, bounds[0]+slopes[0]*h/3)
                p1.handle_left = (LAST-h/3, bounds[1]-slopes[1]*h/3)
            values = [bounds[0], *(samples[t][n][j] for t in fs[1:-1]), bounds[1]]
            if n == ARM_R[0]:
                key(fc, FIRST, bounds[0], 0., 0., h)
                key(fc, LAST, bounds[1], 0., 0., h)
            for i, t in enumerate(fs[1:-1], 1):
                slope = (values[i+1]-values[i-1])/(2*h)
                key(fc, t, values[i], slope, slope, h)
            fc.update()
    frame_set(scene, 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--subdivisions", type=int, choices=(16,64), default=SUBDIV,
                        help="64 reproduces the failed retry; give it a separate scratch output.")
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    dst = args.output.resolve()
    if dst.exists():
        parser.error("Refusing to overwrite a source/candidate.")
    if args.subdivisions != SUBDIV and dst == OUTPUT.resolve():
        parser.error("The denser failed retry must use a separate scratch output.")
    if hashlib.sha256(BASE.read_bytes()).hexdigest() != BASE_SHA:
        parser.error("Approved pressure study hash changed.")
    bpy.ops.wm.open_mainfile(filepath=str(BASE), load_ui=False)
    write(selected_scene(SCENE), args.subdivisions)
    bpy.ops.wm.save_as_mainfile(filepath=str(dst), compress=True, relative_remap=False)
    print(dst, hashlib.sha256(dst.read_bytes()).hexdigest(), flush=True)


if __name__ == "__main__":
    main()
