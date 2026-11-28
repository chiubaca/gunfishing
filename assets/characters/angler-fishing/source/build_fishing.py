"""Build the Tideglass fishing performance from the accepted V4 + Tideglass sources.

Blender 4.5 LTS, from the repository root:
  blender -b -t 4 --python-exit-code 1 --python assets/characters/angler-fishing/source/build_fishing.py
Use -- --output-root /path/to/candidate for a non-delivery build.

The timeline contains consecutive, separately editable synchronized NLA takes.
Authoring controls below are in Blender armature space. IK is solved as an
offline two-link construction, so the baked actions need no constraints,
custom drivers, or extra nodes in the exported scene.
"""

import argparse
from math import cos, pi, radians, sin
from pathlib import Path
import runpy
import struct
import sys
from types import SimpleNamespace

import bpy
from mathutils import Matrix, Quaternion, Vector


ASSET = Path(__file__).resolve().parents[1]
TIDEGLASS = ASSET.parents[1] / "props" / "tideglass-rod"
FPS = 30
TAKES = {"Cast": (1, 54), "Reel": (65, 34), "Pull": (109, 73)}
LABELS = {
    "Cast": {8: "Load", 19: "Backstop", 25: "Release", 31: "Tip rebound", 50: "Ready"},
    "Reel": {0: "Knob home", 9: "Quarter", 17: "Half", 26: "Three quarters"},
    "Pull": {12: "Brace", 24: "Under load", 37: "High stop", 56: "Lower", 72: "Ready"},
}
V, Q = Vector, Quaternion
X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))
PINCH_CENTER = V((.236, -.201, .221))  # rod rest space, behind the porcelain end cap
PINCH_RADIUS = .022
# Real vertices on the left skin in armature bind space (not bone tails).
INDEX_PAD = V((1.85, -.17328241, 2.58159137))  # Digit 0 • tip.001 vertex 29
THUMB_PAD = V((1.62, -.31637308, 2.558))      # Thumb • exposed tip.001 vertex 44

# Timing controls, in elapsed frames at FPS. Joint target variations are not
# applied to the socket itself; the accepted rigid cork attachment is retained.
# Columns: pelvis (X,Y,Z offsets,Z yaw,X pitch), spine/chest (yaw,pitch,side tilt),
# right wrist position, right elbow pole, rod (azimuth from -Y, elevation, roll),
# released left wrist, left grasp blend, signed rod deflection.
READY = (
    (-.018, .016, -.075, 2, -2), (9, -4, -1),
    (-.410, -.640, 2.692), (-1, 2.64, .991), (95, 23, 56.37),
    (.60, -.36, 2.13), 1, .06,
)
# Unwrapped roll angles follow the leading elbow through the casting arc;
# both versions of ready have precisely the same physical hand orientation.
READY_END = (*READY[:4], (READY[4][0], READY[4][1], READY[4][2]-360), *READY[5:])
CAST = {
    0: READY,
    5: ((-.04, .025, -.09, 0, -1), (3, -3, -3),
        (-.545, -.470, 2.691), (-1, 1.55, -1.37), (34, 14, -57), (.55, -.44, 2.23), 0, .04),
    10: ((-.10, .08, -.11, -10, 1), (-17, 2, -8),
         (-.850, -.382, 2.595), (-1, 1.49, -1.73), (-54, 31, -96), (.61, -.29, 2.12), 0, -.04),
    19: ((-.15, .11, -.13, -18, 3), (-31, 7, -10),
         (-1.052, -.158, 2.690), (-1, 1.88, -1.41), (-134, 45, -120), (.61, -.20, 2.09), 0, -.38),
    21: ((-.115, .06, -.11, -10, 0), (-21, 4, -6),
         (-.940, -.308, 2.727), (-1, 1.9, -.84), (-108, 65, -133), (.63, -.29, 2.12), 0, -.58),
    25: ((.052, -.075, -.097, 10, -7), (16, -10, 2),
         (-.508, -.618, 2.664), (-1, 1.9, -.33), (-28, 25, -145), (.67, -.47, 2.20), 0, -.86),
    28: ((.093, -.113, -.13, 17, -10), (24, -13, 6),
         (-.362, -.698, 2.482), (-1, 1.64, .63), (-7, 16, -174), (.65, -.51, 2.18), 0, .95),
    32: ((.074, -.091, -.109, 13, -8), (20, -9, 3),
         (-.394, -.681, 2.460), (-1, 1.02, .65), (4, 25, -193), (.64, -.44, 2.16), 0, -.47),
    37: ((.03, -.056, -.084, 8, -4), (14, -6, 0),
         (-.366, -.744, 2.497), (-1, .85, .65), (26, 31, -209), (.59, -.42, 2.24), 0, .24),
    43: ((-.008, -.012, -.079, 3, -3), (10, -5, -1),
         (-.300, -.756, 2.532), (-1, 1.52, .65), (52, 28, -230), (.52, -.46, 2.35), 0, -.05),
    51: READY_END,
    54: READY_END,
}
PULL = {
    0: READY,
    6: ((-.032, -.015, -.10, 1, -3), (6, -6, -1),
        (-.356, -.495, 2.622), (-1, 1.40, -2.11), (45, 6, -39), (.53, -.37, 2.15), 0, .19),
    13: ((-.08, .055, -.19, -5, 3), (0, 4, -5),
         (-.464, -.507, 2.531), (-1, 1.46, -2.23), (7, 5, -65), (.59, -.37, 2.00), 0, .70),
    21: ((-.10, .15, -.214, -10, 7), (-10, 9, -8),
         (-.620, -.489, 2.464), (-1, 1.48, -2.16), (-14, 14, -78), (.60, -.29, 1.98), 0, .92),
    31: ((-.12, .19, -.135, -11, 8), (-13, 12, -10),
         (-.837, -.550, 2.567), (-1, 1.9, -.306), (-25, 53, -177), (.61, -.23, 2.02), 0, .99),
    38: ((-.11, .176, -.105, -10, 7), (-12, 11, -9),
         (-.888, -.515, 2.713), (-1, 1.9, .253), (-23, 67, -204), (.61, -.25, 2.10), 0, .86),
    44: ((-.105, .165, -.12, -9, 6), (-10, 9, -8),
         (-.820, -.510, 2.707), (-1, 1.9, .515), (-18, 62, -205), (.61, -.27, 2.07), 0, .90),
    53: ((-.068, .097, -.135, -4, 2), (-3, 4, -5),
         (-.477, -.56, 2.582), (-1, 1.9, .65), (2, 40, -203), (.59, -.35, 2.13), 0, .61),
    61: ((-.031, .04, -.100, 1, -1), (5, -2, -2),
         (-.355, -.702, 2.525), (-1, 1.9, .65), (35, 30, -223), (.53, -.42, 2.27), 0, .25),
    71: READY_END,
    73: READY_END,
}


def axis(axis, degrees):
    return Q(axis, radians(degrees))


def unit(v):
    return V(v).normalized()


def local_rotation(bone, target):
    rest = bone.bone.matrix_local.to_quaternion()
    parent = bone.parent
    inherited = (parent.matrix.to_quaternion() @ parent.bone.matrix_local.to_quaternion().inverted()
                 if parent else Q())
    bone.rotation_quaternion = rest.inverted() @ inherited.inverted() @ target


def absolute_turn(bone, turn):
    local_rotation(bone, turn @ bone.bone.matrix_local.to_quaternion())


def update():
    bpy.context.view_layer.update()


def frame_interpolator(table):
    """Shape-preserving cubic through each authored scalar (no pose overshoot)."""
    times = sorted(table)
    flat = lambda fields: [v for field in fields for v in
                           (field if isinstance(field, tuple) else (field,))]
    series = list(zip(*(flat(table[k]) for k in times)))
    spans = [b - a for a, b in zip(times, times[1:])]

    def slopes(values):
        ds = [(b-a)/h for a, b, h in zip(values, values[1:], spans)]
        inner = []
        for h0, h1, a, b in zip(spans, spans[1:], ds, ds[1:]):
            w, w1 = 2*h1+h0, h1+2*h0
            inner.append((w+w1)/(w/a+w1/b) if a*b > 0 else 0)
        return (0, *inner, 0)

    tracks = [(vs, slopes(vs)) for vs in series]

    def sample(t):
        idx = next(i for i, b in enumerate(times[1:]) if t <= b)
        h = spans[idx]
        x = (t-times[idx])/h
        a, b, c, d = 2*x**3-3*x*x+1, x**3-2*x*x+x, -2*x**3+3*x*x, x**3-x*x
        v = [a*y[idx]+b*h*s[idx]+c*y[idx+1]+d*h*s[idx+1] for y, s in tracks]
        return (v[:5], v[5:8], v[8:11], v[11:14], v[14:17], v[17:20], *v[20:22])

    return sample


ONE_SHOTS = {k: frame_interpolator(v) for k, v in (("Cast", CAST), ("Pull", PULL))}


def solve_chain(upper, lower, target, pole):
    """Return the unfettered wrist/ankle position; never scale the bones."""
    start = upper.head.copy()
    vec = V(target) - start
    a, b = upper.bone.length, lower.bone.length
    dist = min(vec.length, a + b - .004)
    forward = vec.normalized()
    n = (V(pole) - forward * forward.dot(V(pole))).normalized()
    base = (a*a - b*b + dist*dist) / (2*dist)
    elbow = start + base * forward + (a*a-base*base)**.5 * n
    finish = start + dist * forward
    # Use a minimum swing from inherited rest direction at each joint,
    # retaining sleeve and forearm twist instead of imposing arbitrary roll.
    for joint, direction in ((upper, elbow-start), (lower, finish-elbow)):
        joint.rotation_quaternion = Q()
        update()
        rest = joint.matrix.to_quaternion()
        local_rotation(joint, (rest @ Y).rotation_difference(direction.normalized()) @ rest)
        update()
    return finish


def rod_basis(az, el):
    az, el = radians(az), radians(el)
    heading = V((sin(az), -cos(az), 0))
    direction = cos(el)*heading + sin(el)*Z
    x = sin(el)*heading - cos(el)*Z
    return Matrix((x, direction.cross(x), direction)).transposed().to_quaternion()


class Performance:
    def __init__(self, hero, socket, rod):
        self.p, self.socket, self.r = hero.pose.bones, socket, rod.pose.bones
        self.hand_fit = (self.p["hand.R"].matrix.inverted() @ socket.matrix_world).copy()
        self.right_digits = {b.name: b.rotation_quaternion.copy() for b in self.p
                             if b.parent == self.p["hand.R"]}
        crank = self.r["crank"].bone.matrix_local
        self.knob_at_rest = crank.inverted() @ PINCH_CENTER
        for b in list(self.p) + list(self.r):
            b.rotation_mode = 'QUATERNION'
            b.location = (0, 0, 0)
            b.rotation_quaternion = Q()
        self.fingers_open = [axis(Y, a) for a in (24, 32, 41, 51)]
        self.fingers_closed = [axis(Z, d) @ axis(Y, a)
                               for a, d in ((78.24, -11.72), (70.25, .46), (75.25, 1), (81.25, 5))]

    def hand_l_fit(self):
        """Left grasp in socket space. The reference is the turning knob, not
        the axle: all left digits retain their offsets around the knob section
        as it orbits, without spinning the wrist with the crank.
        """
        x = unit((-.7336, -1.2336, -1))
        y = Q(x, 1.0624) @ x.cross(Y).normalized()
        basis = Matrix((x, y, x.cross(y))).transposed().to_quaternion()
        p = self.p
        digit = p["digit1.L"].bone.head_local
        wrist_rest = p["hand.L"].bone.head_local
        pad = digit-wrist_rest+self.fingers_closed[0] @ (INDEX_PAD-digit)
        rim_angle = -1.20389
        edge = PINCH_RADIUS * V((cos(rim_angle), 0, sin(rim_angle)))
        wrist_offset = edge - .00097*Y - basis @ pad
        thumb_head = p["thumb.L"].bone.head_local
        thumb_dir = basis.inverted() @ (-edge+.00003*Y-wrist_offset) + wrist_rest-thumb_head
        thumb = (THUMB_PAD-thumb_head).rotation_difference(thumb_dir)
        return basis, wrist_offset, thumb

    def values(self, name, t):
        if name != "Reel":
            return (*ONE_SHOTS[name](t), 0)
        phase = (t % TAKES["Reel"][1]) / TAKES["Reel"][1] * 2*pi
        s, c = sin(phase), 1-cos(phase)
        return (
            (-.018+.012*s, .016+.012*c, -.075-.011*c, 2+1.5*s, -2-.8*c),
            (9+1.6*s, -4-1.2*c, -1+.8*s),
            # Draw the rod in on the far half of the winding circle. Keeping
            # the right wrist extended here put the knob beyond the left arm's
            # usable reach and the exposed pads peeled away from it.
            (READY[2][0]+.035*c, READY[2][1]+.107*c, READY[2][2]+.009*s),
            READY[3], (READY[4][0]+c, READY[4][1]+1.4*s, READY[4][2]+s), READY[5], 1, .06+.018*c,
            -phase if t < TAKES["Reel"][1] else -2*pi,
        )

    def pose(self, name, t):
        pelvis, torso, wrist, pole, rod_angles, free_l, grasp, load, crank = self.values(name, t)
        p, r = self.p, self.r
        hx, hy, hz, yaw, pitch = pelvis
        hip = p["hips"]
        hip.location = hip.bone.matrix_local.to_3x3().inverted() @ V((hx, hy, hz))
        absolute_turn(hip, axis(Z, yaw) @ axis(X, pitch))
        update()
        for bone, mul in (("spine", .61), ("chest", 1)):
            ty, tx, lean = torso
            absolute_turn(p[bone], axis(Z, ty*mul) @ axis(X, tx*mul) @ axis(Y, lean*mul))
            update()
        # Keep the line of sight on the water; the heavy cap follows the chest
        # by just a fraction with a tiny counter-rotation during the load.
        absolute_turn(p["head"], axis(Z, max(-16, min(14, ty*.43))) @ axis(X, tx*.31+2))
        for side, sign in (("R", -1), ("L", 1)):
            clav = p[f"clavicle.{side}"]
            rest = clav.bone.matrix_local.to_quaternion()
            body = p["chest"].matrix.to_quaternion() @ p["chest"].bone.matrix_local.to_quaternion().inverted()
            local_rotation(clav, body @ axis(Y, sign*(3 if side == "L" else
                                                      (wrist[2]-2.50)*23+4))
                           @ axis(Z, (7-16*grasp) if side == "L" else -4) @ rest)
            update()
        for side, sign in (("R", -1), ("L", 1)):
            foot = p[f"foot.{side}"]
            solve_chain(p[f"thigh.{side}"], p[f"shin.{side}"], foot.bone.head_local, (sign*.25, -1, .04))
            absolute_turn(foot, Q())
            update()
        solve_chain(p["upper_arm.R"], p["forearm.R"], wrist, pole)
        az, el, roll = rod_angles
        rod_q = rod_basis(az, el) @ axis(Z, roll)
        local_rotation(p["hand.R"], rod_q @ self.hand_fit.to_quaternion().inverted())
        for digit, rot in self.right_digits.items():
            p[digit].rotation_quaternion = rot

        # Positive deflection is gravity/line-side (opposes the lift).
        # Cast winds the same flex chain in both directions with decreasing
        # rebound; the grip and reel housing never bend.
        bend_axis = (rod_q @ Z).cross(-Z)
        if bend_axis.length < .001:
            bend_axis = rod_q @ X
        bend_axis = rod_q.inverted() @ bend_axis.normalized()
        for i, gain in enumerate((8, 12, 15, 14), 1):
            b = r[f"flex.{i}"]
            b.rotation_quaternion = axis(b.bone.matrix_local.to_quaternion().inverted() @ bend_axis,
                                         load*gain)
        r["crank"].rotation_quaternion = Q(Y, crank)
        update()

        # Left hand is driven by the *posed* crank, including right shoulder,
        # wrist and grab fit, not by a separate world-space guess at its orbit.
        basis, offset, thumb_closed = self.hand_l_fit()
        # Roll the pinch slightly around the knob axis on the far half of
        # the turn. The index and thumb stay on the same circular section,
        # while the cuff/forearm dodge the first open line guide.
        avoid_guide = axis(Y, -28*(1-cos(crank))*.5)
        basis, offset = avoid_guide @ basis, avoid_guide @ offset
        knob = r["crank"].matrix @ self.knob_at_rest
        grip_wrist = self.socket.matrix_world @ (knob + offset)
        hand = p["hand.L"]
        solve_chain(p["upper_arm.L"], p["forearm.L"], V(free_l).lerp(grip_wrist, grasp),
                    V((.87, .14, -.84)).lerp(V((1, -.46, .55)), grasp))
        fore = p["forearm.L"].matrix.to_quaternion() @ Y
        forward = (fore*.76 + V((-.19, -.29, -.16))).normalized()
        upright = V((.18, -.95, .16))
        side = upright.cross(forward).normalized()
        free_q = Matrix((forward, side, forward.cross(side))).transposed().to_quaternion()
        fitted_q = self.socket.matrix_world.to_quaternion() @ basis
        hand_rest = hand.bone.matrix_local.to_quaternion()
        local_rotation(hand, (free_q.slerp(fitted_q, grasp)) @ hand_rest)
        hand_delta = free_q.slerp(fitted_q, grasp)
        update()
        for i, (opened, closed) in enumerate(zip(self.fingers_open, self.fingers_closed), 1):
            absolute_turn(p[f"digit{i}.L"], hand_delta @ opened.slerp(closed, grasp))
        absolute_turn(p["thumb.L"], hand_delta @ axis(X, -9).slerp(thumb_closed, grasp))
        update()
        return (grip_wrist, knob, grasp)


def make_take(scene, actors, perf, name):
    start, duration = TAKES[name]
    action = bpy.data.actions.new(name)
    action.use_fake_user = True
    for rig in actors:
        ad = rig.animation_data_create()
        ad.action = action
        ad.action_slot = action.slots.new(id_type="OBJECT", name=rig.name)
    prior = {}
    for frame in range(duration+1):
        perf.pose(name, frame)
        for rig in actors:
            for b in rig.pose.bones:
                # Rigid quaternion keys in one continuous hemisphere lift.
                q = b.rotation_quaternion.copy()
                tag = (rig.name, b.name)
                if tag in prior and q.dot(prior[tag]) < 0:
                    q.negate()
                b.rotation_quaternion = prior[tag] = q
                b.keyframe_insert("rotation_quaternion", frame=frame+1, group=b.name)
            if rig == actors[0]:
                rig.pose.bones["hips"].keyframe_insert("location", frame=frame+1, group="hips")
    layer = action.layers[0]
    for rig in actors:
        ad = rig.animation_data
        slot = ad.action_slot
        for curve in layer.strips[0].channelbag(slot).fcurves:
            for key in curve.keyframe_points:
                key.interpolation = 'LINEAR'
        ad.action = None
        track = ad.nla_tracks.new()
        track.name = name
        strip = track.strips.new(name, start, action)
        strip.action_slot = slot
        strip.blend_type = 'REPLACE'
        strip.extrapolation = 'HOLD_FORWARD'
        strip.name = name
        strip.frame_end = start+duration
    for frame, label in LABELS[name].items():
        scene.timeline_markers.new(f"{name} · {label}", frame=start+frame)


def make_candidate():
    eq = runpy.run_path(str(TIDEGLASS / "source/equip-tideglass.py"))
    hero, socket, rod_rig, rod, heroes = eq["load_assembly"](
        SimpleNamespace(dummy=False, rod=TIDEGLASS / "source/tideglass-rod.blend"))
    hero.animation_data_clear()
    rod_rig.animation_data_clear()
    scene = bpy.context.scene
    scene.timeline_markers.clear()
    scene.render.fps = FPS
    scene.render.fps_base = 1
    scene.frame_start, scene.frame_end = 1, max(a+b for a, b in TAKES.values())
    perf = Performance(hero, socket, rod_rig)
    return eq, scene, hero, socket, rod_rig, rod, heroes, perf


def continuous_rotations(path, doc):
    """Lift glTF rotations onto a continuous quaternion path.

    Blender exports sampled rotation matrices, and the matrix-to-quaternion
    conversion can choose the other sign after the midpoint of a full turn.
    Keep the same orientations, accessors and times, but remove sign flips
    for runtimes that component-interpolate animation data.
    """
    data = bytearray(path.read_bytes())
    json_size, = struct.unpack_from("<I", data, 12)
    binary = 28 + json_size
    visited = set()
    for animation in doc["animations"]:
        for channel in animation["channels"]:
            if channel["target"]["path"] != "rotation":
                continue
            sampler = animation["samplers"][channel["sampler"]]
            # Optimized stationary channels are emitted as STEP; they have
            # no interpolated path and require no hemisphere correction.
            if sampler.get("interpolation") == "STEP":
                continue
            assert sampler.get("interpolation", "LINEAR") == "LINEAR"
            i = sampler["output"]
            if i in visited:
                continue
            visited.add(i)
            accessor = doc["accessors"][i]
            view = doc["bufferViews"][accessor["bufferView"]]
            assert accessor["componentType"] == 5126 and accessor["type"] == "VEC4"
            assert view.get("buffer", 0) == 0 and "sparse" not in accessor
            assert "min" not in accessor and "max" not in accessor
            first = binary + view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
            stride = view.get("byteStride", 16)
            prior = struct.unpack_from("<4f", data, first)
            for frame in range(1, accessor["count"]):
                offset = first + stride*frame
                q = struct.unpack_from("<4f", data, offset)
                if sum(a*b for a,b in zip(prior, q)) < 0:
                    q = tuple(-x for x in q)
                    struct.pack_into("<4f", data, offset, *q)
                prior = q
    path.write_bytes(data)


def verify_clips(doc):
    names = {b["name"]: i for i, b in enumerate(doc["nodes"])}
    assert names["Rod | grip socket"] in doc["nodes"][names["hand.R"]]["children"]
    assert names["Rod | casting rig"] in doc["nodes"][names["Rod | grip socket"]]["children"]
    assert sorted(len(s["joints"]) for s in doc["skins"]) == [6, 30]
    assert [a["name"] for a in doc["animations"]] == list(TAKES)
    for anim in doc["animations"]:
        label = anim["name"]
        end = TAKES[label][1]/FPS
        moving = set()
        for channel in anim["channels"]:
            sampler = anim["samplers"][channel["sampler"]]
            time = doc["accessors"][sampler["input"]]
            assert abs(time["min"][0]) < 1e-6 and abs(time["max"][0]-end) < 1e-6
            if channel["target"]["path"] == "rotation" and time["count"] > 2:
                moving.add(channel["target"]["node"])
        required = ("hips", "hand.R", "hand.L", "flex.4")
        if label == "Reel":
            required += ("crank",)
        assert {names[n] for n in required}.issubset(moving)


def publish(candidate, final):
    if final.exists():
        final.replace(final.with_suffix(final.suffix + ".bak"))
    candidate.replace(final)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-root", type=Path, default=ASSET)
    out = parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []).output_root
    out = out.resolve()
    for d in ("source", "export"):
        (out/d).mkdir(parents=True, exist_ok=True)
    eq, scene, hero, socket, rod_rig, rod, heroes, perf = make_candidate()
    for name in TAKES:
        make_take(scene, (hero, rod_rig), perf, name)
    scene.frame_set(1)

    # Make the authoring timeline easy to open at the shared ready stance.
    bpy.ops.object.select_all(action="DESELECT")
    hero.select_set(True)
    bpy.context.view_layer.objects.active = hero
    scene.camera.location = (.44, -10.5, 4.98)
    scene.camera.rotation_euler = (V((.29, -.33, 2.15))-scene.camera.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera.data.ortho_scale = 6.10
    src = out/"source/.angler-fishing-candidate.blend"
    bpy.context.preferences.filepaths.save_version = 0  # publish() checkpoints the previous final.
    bpy.ops.wm.save_as_mainfile(filepath=str(src), compress=True, copy=True)
    eq["batch_hero"](heroes)
    meshes = [o for o in hero.children if o.type == 'MESH'] + [rod]
    eq["portable_materials"](meshes)
    bpy.ops.object.select_all(action="DESELECT")
    for obj in [hero, socket, rod_rig, *meshes]:
        obj.select_set(True)
    scratch = out/"export/.angler-fishing-candidate.glb"
    bpy.ops.export_scene.gltf(
        filepath=str(scratch), use_selection=True, export_yup=True,
        export_animations=True, export_animation_mode="NLA_TRACKS",
        export_anim_slide_to_zero=True, export_current_frame=True,
        export_rest_position_armature=False, export_optimize_animation_size=True,
    )
    payload = eq["glb_json"](scratch)
    verify_clips(payload[0])
    eq["validate_v4_payload"](eq["glb_json"](eq["V4"]/"export/angler-v4.glb"), payload)
    continuous_rotations(scratch, payload[0])
    publish(src, out/"source/angler-fishing.blend")
    publish(scratch, out/"export/angler-fishing.glb")


if __name__ == "__main__":
    main()
