"""Frozen rough Reel v2 -> Reel-only left-hand v3. No export or styling."""
import argparse
import hashlib
import math
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Quaternion, Vector as V

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "rough-v1"))
from build_rough import OFFSET, REEL, RIG, SCENE, X, Y, Z, mtx, selected_scene, world

BASE = HERE.parent / "rough-reel-v2/angler-minnow-rough-reel-v2.blend"
BASE_SHA = "c4793a6eac821630c4de4fb65db51553ff0520e8976f5a94b3792f734438b877"
OUTPUT = HERE / "angler-minnow-rough-reel-v3.blend"
BEARING = "Minnow rough | Knob bearing"
KNOB = "Single winding knob.001"
KEY = "Minnow Reel v3 | left knob wrap"
GATE = "Minnow Reel v3 left grip"
ARM = ("upper_arm.L", "forearm.L", "hand.L")
DIGITS = ("digit1.L", "digit2.L", "digit3.L", "digit4.L", "thumb.L")
LEFT = ARM + DIGITS
PALM = "Fingerless palm.001"
CUFF = "Glove • squared gauntlet.001"
# Coordinates of the bearing relative to the wrist, in the anatomical
# straight-hand frame (+X fingertips, +Y pinky, +Z dorsal).
GRIP = V((.310, -.153, -.156))


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def qturn(axis, deg):
    return Quaternion(axis, math.radians(deg))


def hand_frame():
    dorsal = V((0, .40, .92)).normalized()
    aim = V((-.45, -.82, .35))
    forward = (aim - dorsal * aim.dot(dorsal)).normalized()
    return Matrix((forward, dorsal.cross(forward), dorsal)).transposed()


# Sweep the existing mesh rings; first glove ring stays on its metacarpal.
# The first and last exposed rings still overlap the glove seam / close the tip.
# Only the distal structure needs this, since each whole digit has one bone.
# Index contact wraps from the axial end and underneath, thumb from above.
INDEX = (
    (.21000, -.12800, -.02000), (.22373, -.11189, -.06619), (.22880, -.08041, -.17788),
    (.22684, -.08900, -.14790), (.25010, -.13283, -.22808), (.29771, -.14392, -.23909),
    (.31413, -.14734, -.23050),
)
THUMB = (
    (.13000, -.11000, -.05000), (.18599, -.16648, -.05491), (.26173, -.21768, -.03775),
    (.34099, -.20363, -.07684), (.36065, -.20943, -.08145),
)
# Stagger the three free fingers and fold toward the palm, not the camera.
SUPPORT = (
    ((.210,-.051,-.008),(.297,-.046,-.046),(.319,-.044,-.094),
     (.313,-.045,-.075),(.331,-.045,-.170),(.272,-.046,-.189),(.251,-.048,-.181)),
    ((.210,.026,-.010),(.284,.026,-.034),(.291,.025,-.078),
     (.290,.025,-.059),(.281,.025,-.134),(.235,.026,-.151),(.219,.027,-.142)),
    ((.210,.103,-.022),(.263,.101,-.042),(.274,.102,-.080),
     (.271,.103,-.061),(.263,.105,-.115),(.222,.107,-.123),(.211,.108,-.114)),
)
BEND = (-39, -38, -34, -33, -8)


def center(vs):
    return sum(vs, V()) / len(vs)


def apply_sweep(obj, rig, wrist, poses, centers, tangents, size, hold_root=False, flex_bulk=1):
    if not obj.data.shape_keys:
        obj.shape_key_add(name="Basis", from_mix=False)
    bk = obj.data.shape_keys.key_blocks
    baseline = bk[1] if len(bk) == 2 else bk[0]
    assert len(bk) in (1, 2) and obj.data.users == 1
    assert baseline == bk[0] or baseline.value == 1
    key = obj.shape_key_add(name=KEY, from_mix=False)
    key.relative_key = baseline
    mesh_to_arm = rig.matrix_world.inverted() @ obj.matrix_world
    arm_to_mesh = mesh_to_arm.inverted()
    skin = {n: poses[n] @ rig.data.bones[n].matrix_local.inverted() for n in poses}
    for j, (p, tangent) in enumerate(zip(centers, tangents)):
        ids = range(j * size, (j + 1) * size)
        source = [mesh_to_arm @ bk[0].data[i].co for i in ids]
        c = center(source)
        x = V(tangent).normalized()
        if obj.name.startswith(("Digit 1", "Digit 2", "Digit 3")):
            # Maintain the side-to-side axis through the return bend.
            # A shortest arc from X can reverse a section near -X.
            if j == 2 and "glove sleeve" in obj.name and flex_bulk < .9:
                # Ease the small glove's end plane into the skin section;
                # the greater turn is past the sleeve, not inside its cap.
                x = X.lerp(x, .64).normalized()
            y = (Y - x * x.dot(Y)).normalized()
            turn = Matrix((x,y,x.cross(y))).transposed()
        else:
            turn = X.rotation_difference(x)
        for i, v in zip(ids, source):
            if j == 0 and hold_root:
                continue
            m = Matrix(((0, 0, 0, 0),) * 4)
            for g in obj.data.vertices[i].groups:
                name = obj.vertex_groups[g.group].name
                m += skin[name] * g.weight
            delta = v - c
            delta.z *= flex_bulk
            key.data[i].co = arm_to_mesh @ m.inverted() @ (wrist + V(p) + turn @ delta)
    # The saved default outside the Reel strip is exactly 0. Blender's
    # single-property driver requires no Python execution or frame handler.
    f = key.driver_add("value")
    f.driver.type = "AVERAGE"
    v = f.driver.variables.new()
    v.name, v.type = "reel", "SINGLE_PROP"
    v.targets[0].id, v.targets[0].data_path = rig, f'["{GATE}"]'


def sculpt(s, rig, curls):
    poses = {"hand.L": rig.data.bones["hand.L"].matrix_local.copy()}
    wrist = poses["hand.L"].translation
    for n, q in curls.items():
        poses[n] = rig.data.bones[n].matrix_local @ q.to_matrix().to_4x4()
    for i, rows in enumerate((INDEX, *SUPPORT)):
        c = list(map(V, rows))
        # Overlapping rings from the sleeve and skin share the sweep tangent.
        # Order by station, not by object, for a continuous silhouette at the seam.
        order = (0, 1, 3, 2, 4, 5, 6)
        t = {}
        for k, idx in enumerate(order):
            t[idx] = c[order[min(k + 1, 6)]] - c[order[max(k - 1, 0)]]
        for j, part in enumerate(("glove sleeve", "tip")):
            js = range(0, 3) if j == 0 else range(3, 7)
            apply_sweep(s.objects[f"Digit {i} • {part}.001"], rig, wrist, poses,
                        [c[k] for k in js], [t[k] for k in js], 10, hold_root=not j,
                        flex_bulk=(1, 1, .88, .80)[i])
    c = list(map(V, THUMB))
    apply_sweep(s.objects["Thumb • exposed tip.001"], rig, wrist, poses, c,
                [c[min(j+1, 4)]-c[max(j-1, 0)] for j in range(5)], 12)


def target(s, rig, rod, action_frame):
    # Sample the next copy of the same turn, not Cast or an unanimated frame,
    # for derivatives at the action boundaries.
    phase = (action_frame - 1) % 36
    frame = REEL[0] + 36 + phase
    s.frame_set(math.floor(frame), subframe=frame % 1)
    b = rig.pose.bones
    a = math.tau * phase / 36
    shoulder = b[ARM[0]].head.copy()
    ua, fr = b[ARM[0]].length, b[ARM[1]].length
    rw = world(rod)
    bearing = world(s.objects[BEARING]).translation
    roll = 4 + 22 * math.cos(a) + 5 * math.sin(a)
    grip_q = rw.to_quaternion() @ qturn(Y, roll) @ hand_frame().to_quaternion()
    da = rig.matrix_world.to_quaternion().inverted() @ grip_q
    wrist = rig.matrix_world.inverted() @ (bearing - grip_q @ GRIP)
    qh = da @ b[ARM[2]].bone.matrix_local.to_quaternion()
    aim = (wrist - shoulder).normalized()
    distance = (wrist - shoulder).length
    assert abs(ua-fr) + .003 < distance < ua+fr-.003, (action_frame, distance, ua, fr)
    d = (ua*ua + distance*distance - fr*fr)/(2*distance)
    h = qh @ Y
    pole = (-h + aim * aim.dot(h)).normalized()
    elbow = shoulder + d * aim + (ua*ua - d*d)**.5 * pole
    u, f = (elbow - shoulder).normalized(), (wrist - elbow).normalized()
    v2_upper = b[ARM[0]].matrix.to_quaternion()
    qu = (v2_upper @ Y).rotation_difference(u) @ v2_upper
    # Transport the hand's roll up the forearm, swing into elbow position.
    # Keep the upper arm's own roll transport independent of this pronation.
    ref = da @ b[ARM[1]].bone.matrix_local.to_quaternion()
    qf = (ref @ Y).rotation_difference(f) @ ref
    new = {b[ARM[0]].parent.name: b[ARM[0]].parent.matrix.copy()}
    basis = {}
    for n, q, p in zip(ARM, (qu, qf, qh), (shoulder, elbow, wrist)):
        bone = b[n]
        parent = new[bone.parent.name]
        inherited = parent @ bone.parent.bone.matrix_local.inverted() @ bone.bone.matrix_local
        new[n] = mtx(q, p)
        mat = inherited.inverted() @ new[n]
        assert mat.translation.length < 5e-5, (action_frame, n, tuple(mat.translation))
        basis[n] = mat.to_quaternion()
    return basis


def write_left(bag, s, rig, rod, curls):
    times = [1 + i*.5 for i in range(73)]
    dt = .04
    mid, lo, hi = [[target(s, rig, rod, t+d) | curls for t in times] for d in (0, -dt, dt)]
    for name in LEFT:
        path = f'pose.bones["{name}"].rotation_quaternion'
        curves = [bag.fcurves.find(path, index=i) for i in range(4)]
        assert all(curves)
        values, slopes = [], []
        for m, a, b in zip(mid, lo, hi):
            q, l, r = m[name].copy(), a[name].copy(), b[name].copy()
            if values and q.dot(values[-1]) < 0:
                q.negate()
            for k in (l, r):
                if k.dot(q) < 0:
                    k.negate()
            values.append(q)
            slopes.append(tuple((y-x)/(2*dt) for x, y in zip(l, r)))
        assert values[-1].dot(values[0]) > .999999
        for i, f in enumerate(curves):
            assert not f.modifiers
            f.keyframe_points.clear()
            f.keyframe_points.add(len(times))
            for k, t, q, dq in zip(f.keyframe_points, times, values, slopes):
                k.co = (t, q[i])
                k.interpolation = "BEZIER"
                k.handle_left_type = k.handle_right_type = "FREE"
                k.handle_left = (t-1/6, q[i]-dq[i]/6)
                k.handle_right = (t+1/6, q[i]+dq[i]/6)
            f.update()
    prop = bag.fcurves.new(f'["{GATE}"]')
    for t in (1, 37):
        prop.keyframe_points.insert(t, 1).interpolation = "CONSTANT"


def main(output):
    assert output.resolve() != BASE and not output.exists(), "Use a new output or checkpoint the old one."
    assert digest(BASE) == BASE_SHA
    bpy.ops.wm.open_mainfile(filepath=str(BASE), load_ui=False)
    s = selected_scene(SCENE)
    rig, rod = (s.objects[n] for n in (RIG, OFFSET))
    strip = next(st for tr in rig.animation_data.nla_tracks for st in tr.strips if st.name == "Reel")
    bag = strip.action.layers[0].strips[0].channelbag(strip.action_slot)
    curls = {name: qturn(X, angle) for name, angle in zip(DIGITS, BEND)}
    rig[GATE] = 0.0
    rig.id_properties_ui(GATE).update(min=0, max=1, default=0)
    write_left(bag, s, rig, rod, curls)
    sculpt(s, rig, curls)
    # Restore the baseline presentation frame. Never save with the animated
    # custom property covering a non-Reel default.
    s.frame_set(1)
    assert rig[GATE] == 0
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(output), compress=True)
    assert digest(BASE) == BASE_SHA
    print("Saved", output, digest(output), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    main(args.output.resolve())
