"""Apply the Pull throat corrective once; never change the incoming file.

Use --input/--output via Blender, or call apply(scene) without opening/saving.
The study is authored in scene-frame time, not on the rig's Pull action.
"""
import argparse
import hashlib
from pathlib import Path
import struct
import sys

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "rough-pull-v3c" / "angler-minnow-rough-pull-v3c-study.blend"
BASE_SHA = "49258f789a2c78b0bbd63a7462225057d08adccfbe5b66730c57c3da234f09fa"
SCENE = "02 | Minnow rough motion"
HOOD = "Hood • rolled throat 1"
COTTON = "Sleeve • folded cotton.001"
ACTION = "Pull | rolled throat pressure — study"
MAIN = "Pull pressure — loaded"
EDGE = "Pull pressure — splice"
KEY_NAMES = (MAIN, EDGE)
RINGS = 10
SIDES = 11
EDIT_VERTICES = frozenset(range(2 * SIDES, 8 * SIDES))
EDIT_RANGE = (248.5, 295.5)
REST_SHA = "367632273d7135bdad484c96fd09872fd56c3cf007e85b564c6f0f177d2b2e9d"


def rest_sha(mesh):
    h = hashlib.sha256()
    for v in mesh.vertices:
        h.update(struct.pack("<3f", *v.co))
    for p in mesh.polygons:
        indices = tuple(p.vertices)
        h.update(struct.pack(f"<{len(indices)+1}I", len(indices), *indices))
    return h.hexdigest()


def patch_delta(coords, weights, shift, squash, axis):
    """Translate successive collar cross-sections, with mild axial flattening."""
    shift = Vector(shift)
    axis = Vector(axis).normalized()
    for r, weight in enumerate(weights):
        start = r * SIDES
        tube = coords[start:start + SIDES]
        center = sum(tube, Vector((0, 0, 0))) / SIDES
        for i, co in enumerate(tube, start):
            if weight:
                yield i, weight * (shift - squash * (co - center).dot(axis) * axis)


def profile(key, points):
    """C1 smoothstep segments, constant zero outside, no overshooting handles."""
    for f, weight in points:
        key.value = weight
        key.keyframe_insert(data_path="value", frame=f)
    keys = key.id_data
    anim = keys.animation_data
    bag = anim.action.layers[0].strips[0].channelbag(anim.action_slot)
    curve = bag.fcurves.find(key.path_from_id("value"))
    curve.extrapolation = "CONSTANT"
    for i, point in enumerate(curve.keyframe_points):
        frame, value = points[i]
        previous = points[i-1][0] if i else frame - 1
        following = points[i+1][0] if i+1 < len(points) else frame + 1
        point.interpolation = "BEZIER"
        point.handle_left_type = point.handle_right_type = "FREE"
        point.handle_left = frame - (frame-previous)/3, value
        point.handle_right = frame + (following-frame)/3, value
    curve.update()
    key.value = 0.0


def apply(scene):
    if scene.name != SCENE or COTTON not in scene.objects:
        raise ValueError("Expected the Minnow rough motion scene and folded cotton.")
    ob = scene.objects.get(HOOD)
    if ob is None or ob.type != "MESH" or ob.data.users != 1:
        raise ValueError("Expected the private rolled throat mesh.")
    if [s.name for s in bpy.data.scenes if ob.name in s.objects] != [SCENE]:
        raise ValueError("The hood is unexpectedly used in other scenes.")
    if ob.data.shape_keys or ACTION in bpy.data.actions:
        raise ValueError("Corrective already applied or an unexpected shape/action exists.")
    if rest_sha(ob.data) != REST_SHA:
        raise ValueError("Hood rest coordinates/topology do not match the pinned input.")
    if len(ob.data.vertices) != RINGS * SIDES or tuple((m.name, m.type) for m in ob.modifiers) != (("Deform", "ARMATURE"),):
        raise ValueError("Unexpected hood modifier/topology contract.")
    if not any(m.frame == 245 and m.name == "PULL / ready" for m in scene.timeline_markers):
        raise ValueError("Unexpected Pull scene clock.")

    rest = [v.co.copy() for v in ob.data.vertices]
    ob.shape_key_add(name="Basis", from_mix=False)
    shapes = (
        # Keep the front shoulder falloff shallow enough that the compressed
        # patch cannot wrap past the cotton cap and catch exposed skin.
        (MAIN, (0, 0, .07, .22, .56, .92, .74, .14, 0, 0),
         (-.025, -.008, .024), .27, (-1, 0, .55),
         ((251.875, 0), (254, 1), (288.5, 1), (291, 0))),
        (EDGE, (0, 0, 0, 0, .45, 1, .50, 0, 0, 0),
         (0, 0, .006), 0, (0, 0, 1),
         ((248.5, 0), (249.5, 1), (250.5, 1), (251.5, 0),
          (293, 0), (293.75, 1), (294.375, 1), (295.5, 0))),
    )
    for name, weights, shift, squash, axis, points in shapes:
        key = ob.shape_key_add(name=name, from_mix=False)
        for i, delta in patch_delta(rest, weights, shift, squash, axis):
            if i not in EDIT_VERTICES:
                raise ValueError("A correction escaped the contact ring mask.")
            key.data[i].co = rest[i] + delta
        profile(key, points)
    action = ob.data.shape_keys.animation_data.action
    action.name = ACTION
    return ob


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=BASE)
    parser.add_argument("--expect-sha", default=BASE_SHA,
                        help="Required explicit SHA for an alternate approved, pose-compatible input.")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    inp, out = args.input.resolve(), args.output.resolve()
    if out.exists() or inp == out:
        parser.error("Refusing to overwrite an input or existing output.")
    if sha(inp) != args.expect_sha:
        parser.error("Input SHA-256 does not match the approved pin.")
    bpy.ops.wm.open_mainfile(filepath=str(inp))
    apply(bpy.data.scenes[SCENE])
    out.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(out), compress=True)
    print(f"INPUT  {args.expect_sha}  {inp}\nOUTPUT {sha(out)}  {out}")


if __name__ == "__main__":
    main()
