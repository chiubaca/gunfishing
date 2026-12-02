"""Render exact pinned sources using the neutral isolation packet's camera setup."""
from pathlib import Path
import sys
import json
import importlib.util

import bpy
import numpy as np
from mathutils import Vector

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
A = HERE.parents[1]
sys.path.insert(0, str(A / "source/rough-cast-outer-hem"))
from build import CONTROL, CONTROL_SHA, CANDIDATE, sha
sys.path.insert(0, str(A / "review/rough-cast-arms-v2"))
from audit import RIG, open_scene
from evaluate import OBLIQUE, W, H, JOINTS, OFFSET, camera, set_frame, set_neutral

spec = importlib.util.spec_from_file_location("isolation_render", HERE.parent / "rough-cast-elbow-isolation/render.py")
iso = importlib.util.module_from_spec(spec)
spec.loader.exec_module(iso)

CAST = tuple(range(1,62))
FOCUS = (36,41,42,43,48)


def throwing_camera_settings(s):
    set_frame(s,42)
    r,l = [[s.objects[RIG].matrix_world @ s.objects[RIG].pose.bones[f"{n}.{side}"].head
            for n in JOINTS] for side in "RL"]
    side = l[0]-r[0]
    side.z = 0
    side.normalize()
    forward = Vector((side.y,-side.x,0))
    return (sum(r, Vector())/3 + Vector((0,-.09,-.04)), -side-forward*.30+Vector((0,0,.12)), 1.7)


def run(root, role, cand_pin, stills=False, candidate=CANDIDATE):
    source, pin = {"control": (CONTROL, CONTROL_SHA), "outer-hem": (candidate, cand_pin)}[role]
    assert sha(source) == pin and sha(CONTROL) == CONTROL_SHA
    s = open_scene(CONTROL)
    right_setup = throwing_camera_settings(s)
    if role != "control":
        s = open_scene(source)
    assert s.camera == s.objects[OBLIQUE] and s.render.fps == 24 and s.render.fps_base == 1
    set_neutral(s)
    right = camera(s,"Review | fixed right",*right_setup)
    report = dict(source=str(source.relative_to(A)) if source.is_relative_to(A) else str(source), sha256=pin,
                  blender=bpy.app.version_string, settings=iso.settings(s), cameras={}, frames={}, rig_rod_motion={}, gear_visibility={})
    for view, cam, size, frames in (("game",s.objects[OBLIQUE],(W,H),FOCUS if stills else CAST),
                                     ("right",right,(650,560),FOCUS)):
        out = root/role/view
        out.mkdir(parents=True,exist_ok=False)
        s.camera = cam
        s.render.resolution_x,s.render.resolution_y = size
        rec = iso.camera_record(cam)
        report["cameras"][view] = {**rec,"native_px":size}
        report["frames"][view] = frames
        for f in frames:
            set_frame(s,f)
            assert iso.camera_record(cam) == rec
            rig, rod = s.objects[RIG], s.objects[OFFSET]
            report["rig_rod_motion"][f] = iso.motion_digest(rig,rod)
            dg = bpy.context.evaluated_depsgraph_get()
            report["gear_visibility"][f] = {o.name: not o.evaluated_get(dg).hide_render
                                            for o in rod.children_recursive if o.type in ('MESH','CURVE')}
            for prefix in ("Blank |", "Line | spool", "Reel housing", "Cork profile"):
                assert any(n.startswith(prefix) and visible for n,visible in report["gear_visibility"][f].items())
            s.render.filepath = str(out/f"{f:04d}.png")
            bpy.ops.render.render(write_still=True)
    assert sha(source) == pin and sha(CONTROL) == CONTROL_SHA
    (root/role/"render.json").write_text(json.dumps(report,indent=2)+"\n")


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--")+1:]
    run(Path(args[0]).resolve(),args[1],args[2], "--stills" in args,
        Path(args[3]).resolve() if len(args)>3 and args[3]!="--stills" else CANDIDATE)
