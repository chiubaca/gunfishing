"""Extract read-only Y-up camera registrations from the frozen styled source."""
import json
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Vector

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "source/styled-v1"))
from render import EQUIPPED, FULL, OFFSET, OUT, PAD, SOLO, SOLO_VIEWS, evidence_cam, select, sha

PIN = "6da13c1cf60c28376510a844a83730c082b86d24bb0802609c4c6c9a1e31aa72"
assert sha(OUT) == PIN
bpy.ops.wm.open_mainfile(filepath=str(OUT), load_ui=False)
axis = Matrix.Rotation(-1.5707963267948966, 4, "X")
views = {}


def register(name, scene, camera, size, frame, model, role, anchor=None):
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.resolution_percentage = 100
    scene.frame_set(frame)
    deps = bpy.context.evaluated_depsgraph_get()
    cam = camera.evaluated_get(deps)
    assert cam.data.type == "ORTHO"
    world = cam.matrix_world.copy()
    anchor_world = anchor.evaluated_get(deps).matrix_world.copy() if anchor else None
    assert all(abs(x - 1) < 1e-5 for x in world.to_scale())
    corners = cam.data.view_frame(scene=scene)
    # Leave camera LOCAL axes alone (both engines look down local -Z, +Y up).
    # A glTF anchor, unlike a camera basis, is converted on both sides.
    converted = axis @ world
    relative = axis @ anchor_world.inverted() @ world if anchor else None
    views[name] = dict(
        sourceCamera=camera.name, model=model, role=role, sourceFrame=frame,
        size=size, aspect=size[0]/size[1],
        pixelAspect=[scene.render.pixel_aspect_x, scene.render.pixel_aspect_y],
        orthoScale=cam.data.ortho_scale,
        frustum=[min(v.x for v in corners), max(v.x for v in corners),
                 max(v.y for v in corners), min(v.y for v in corners)],
        clip=[cam.data.clip_start, cam.data.clip_end],
        position=list(converted.translation),
        direction=list(converted.to_3x3() @ Vector((0, 0, -1))),
        rotation=list(converted.to_quaternion()) [1:] + [converted.to_quaternion().w],
        anchor=anchor.name if anchor else None,
        anchorMatrix=[v for col in relative.col for v in col] if anchor else None,
        sourceAnchorWorld=[v for col in (axis @ anchor_world @ axis.inverted()).col for v in col]
        if anchor else None,
    )


solo = select(bpy.data.scenes[SOLO])
for name, camera_name in SOLO_VIEWS.items():
    camera = solo.objects[camera_name]
    register(name, solo, camera, (camera["width"], camera["height"]), 1, "solo", "fixed solo")
lure = evidence_cam(solo, "Review | lure close-up", (.269, 0, .010), (.16, -1, .10),
                    .65, solo.objects["Hanging set | tip departure"], (-1, 0, 0))
register("lure", solo, lure, (680, 708), 1, "solo", "fixed solo lure at f1")

eq = select(bpy.data.scenes[EQUIPPED])
ob, pad = eq.objects[FULL], eq.objects[PAD]
offset = eq.objects[OFFSET]
assert ob.parent is None and pad.parent == offset and pad.parent_type == "OBJECT"
assert not ob.constraints and not pad.constraints and not ob.animation_data and not pad.animation_data
register("gameplay", eq, ob, (960, 780), 90, "equipped", "fixed gameplay still")
register("reverse-grip", eq, pad, (880, 714), 90, "equipped", "rod-relative pad-side still", offset)
register("motion", eq, ob, (704, 572), 90, "equipped", "fixed gameplay playback")
register("pad", eq, pad, (704, 572), 90, "equipped", "rod-relative pad playback", offset)
transfer = evidence_cam(eq, "Review | matched Pull dorsal", (-.01, .21, .657),
                        (1, .72, .12), 1.39, offset)
register("transfer", eq, transfer, (704, 540), 245, "equipped", "rod-relative Pull dorsal", offset)

output = Path(sys.argv[sys.argv.index("--") + 1])
with output.open("x") as stream:
    json.dump(dict(sourceSHA256=PIN, views=views), stream, indent=2)
    stream.write("\n")
assert sha(OUT) == PIN
