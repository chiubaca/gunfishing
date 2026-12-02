"""Reopen the frozen candidate; render RGBA stills or one-to-one motion frames.

blender -b --factory-startup -t 4 --python-exit-code 1 --python render.py \
    -- /private/scratch stills neutral masks cast reel pad pull transfer
"""
import argparse
from pathlib import Path
import sys

import bpy
from mathutils import Vector as V


sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import BASE, BASE_SHA, EQUIPPED, OUT, SOLO, sha

FULL = "Rough | full figure oblique"
PAD = "Rough | fixed pad-side relative to reel"
OFFSET = "Minnow | fit-v3 attachment offset"
SOLO_VIEWS = {
    "profile": "01 • Side", "top": "02 • Top", "reel-end": "03 • Front reel",
    "three-quarter": "04 • Hero 3/4", "reel-detail": "05 • Left-hand reel detail",
}
TIMELINE = {
    "cast": (1, 61), "reel": (81, 224), "pad": (81, 224),
    "pull": (245, 303), "transfer": (245, 303),
}


def evidence_cam(scene, name, center, direction, scale, parent=None, up=None):
    d = V(direction).normalized()
    cam = bpy.data.objects.new(name, bpy.data.cameras.new(name))
    scene.collection.objects.link(cam)
    cam.parent = parent
    cam.location = V(center) + d*9
    if up is None:  # existing rough pad/transfer camera convention
        cam.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    else:
        from mathutils import Matrix
        x = V(up).cross(d).normalized()
        cam.rotation_euler = Matrix((x, d.cross(x), d)).transposed().to_euler()
    cam.data.type, cam.data.ortho_scale = "ORTHO", scale
    cam.data.clip_start, cam.data.clip_end = .03, 100.
    return cam


def select(scene):
    bpy.context.window.scene = scene
    return scene


def render(target, scene, camera, size, frame):
    scene.camera = camera
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.compression = 20
    scene.frame_set(int(frame), subframe=frame % 1)
    target.parent.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(target)+".png"
    bpy.ops.render.render(write_still=True, scene=scene.name)


def masked_render(dst, scene, cam, size, f, keep):
    # Only for alpha/raster diagnostics; standard evidence never hides a part.
    flags = {o:o.hide_render for o in scene.objects if o.type in {"MESH","CURVE"}}
    try:
        for o, state in flags.items():
            o.hide_render = state or not keep(o)
        render(dst, scene, cam, size, f)
    finally:
        for o, state in flags.items():
            o.hide_render = state


def main(root, jobs, start, end, samples):
    assert sha(BASE) == BASE_SHA
    loaded = BASE if jobs == ["neutral"] else OUT
    bpy.ops.wm.open_mainfile(filepath=str(loaded), load_ui=False)
    solo, eq = [bpy.data.scenes[n] for n in (SOLO,EQUIPPED)]
    if jobs != ["neutral"]:
        assert all(s.render.engine == "BLENDER_EEVEE_NEXT" for s in (solo,eq))
        for s in (solo,eq):
            s.eevee.taa_render_samples = samples
            s.render.use_persistent_data = True
    else:
        # The accepted rough scene's saved clay presentation, not a
        # recolour of the candidate. Use the exact same cameras and frames.
        assert eq.render.engine == "BLENDER_WORKBENCH"
        solo.display.render_aa = eq.display.render_aa = "16"

    floor = eq.objects["Rough | ground registration"]
    ob = eq.objects[FULL]
    pad = eq.objects[PAD]
    for job in jobs:
        if job in {"stills", "neutral"}:
            select(solo)
            views = tuple(SOLO_VIEWS) if job == "stills" else ("three-quarter", "reel-detail")
            for kind in views:
                cam = solo.objects[SOLO_VIEWS[kind]]
                render(root/job/kind, solo, cam, (cam["width"],cam["height"]), 1)
            if job == "stills":
                lure = evidence_cam(solo, "Review | lure close-up", (.269,0,.010), (.16,-1,.10),
                                    .65, solo.objects["Hanging set | tip departure"], (-1,0,0))
                render(root/job/"lure", solo, lure, (680,708), 1)
            select(eq)
            floor.hide_render = False
            eq.use_preview_range = False
            for f in ((1, 23, 30, 31, 42, 90, 117, 245, 253, 262, 289, 303)
                      if job == "stills" else (90,)):
                render(root/job/f"gameplay-f{f:03}", eq, ob, (960,780), f)
            floor.hide_render = True
            for f in ((81, 90, 99, 108, 116, 117) if job == "stills" else (90,)):
                render(root/job/f"reverse-grip-f{f:03}", eq, pad, (880,714), f)
            floor.hide_render = False
        elif job == "masks":
            select(solo)
            cam = solo.objects[SOLO_VIEWS["profile"]]
            for group, prefix in (("filament", "Line |"), ("guides", "Guide ")):
                masked_render(root/job/f"profile-{group}", solo, cam, (1344,440), 1,
                              lambda o: o.name.startswith(prefix))
            select(eq)
            for f in (1, 30, 31, 81):
                masked_render(root/job/f"gameplay-filament-f{f:03}", eq, ob, (960,780), f,
                              lambda o: o.name.startswith("Line |"))
            for f in (30, 31):
                masked_render(root/job/f"gameplay-local-hang-f{f:03}", eq, ob, (960,780), f,
                              lambda o: o.name.startswith(("Line | static drop", "Lure |")))
        else:
            select(eq)
            eq.use_preview_range = False
            f1, f2 = TIMELINE[job]
            cam = ob if job not in {"pad","transfer"} else pad
            if job == "transfer":
                cam = evidence_cam(eq, "Review | matched Pull dorsal", (-.01,.21,.657),
                                   (1,.72,.12), 1.39, eq.objects[OFFSET])
            floor.hide_render = job in {"pad","transfer"}
            for f in range(max(f1, start or f1), min(f2, end or f2)+1):
                render(root/job/f"{f:04}", eq, cam, (704,540 if job == "transfer" else 572), f)
            floor.hide_render = False


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("jobs", nargs="+", choices=["stills","neutral","masks",*TIMELINE])
    parser.add_argument("--start", type=int)
    parser.add_argument("--end", type=int)
    parser.add_argument("--samples", type=int, default=12)
    a = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    main(a.root.resolve(), a.jobs, a.start, a.end, a.samples)
