"""Matched, unstyled review evidence. Cameras are fixed to rod (not bearing) or world."""
import math
from pathlib import Path
import sys

import bpy

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_hand import BASE, OFFSET, OUTPUT, SCENE
from build_rough import OBLIQUE, PAD_CAM, camera, selected_scene

PHASES = (111, 83.25, 90, 92)  # world-high, descending side, problem downstroke, world-low
VIEWS = ("crank", "dorsal", "contact", "context", "right-contact")
RIGHT = {"Fingerless palm", "Glove • squared gauntlet", "Thumb • exposed tip",
         "Cork profile proxy.001", *(f"Digit {i} • {p}" for i in range(4) for p in ("glove sleeve","tip"))}


def render(folder, label, jobs):
    s = selected_scene(SCENE)
    rod = s.objects[OFFSET]
    col = rod.users_collection[0]
    cams = {
        # Exact v2 "crank" evidence camera transform and scale.
        "crank": camera(col, "Evidence | matched v2", (.25,.16,.43), (.36,-.58,.73), 1.77, rod),
        "dorsal": camera(col, "Evidence | dorsal", (.33,.24,.36), (.21,-.10,.97), 1.48, rod),
        "contact": camera(col, "Evidence | axial contact side", (.34,.225,.35), (.78,.09,-.27), 1.50, rod),
        "right-contact": camera(col, "Evidence | support pad side", (.08,.01,.08), (.28,.94,-.69), 1.12, rod),
        "context": s.objects[OBLIQUE],
        "pad": s.objects[PAD_CAM],
    }
    s.use_preview_range = False
    s.display.render_aa = "5"
    s.display.shading.color_type = "OBJECT"
    for o in s.objects:
        if o.type in {"MESH", "CURVE"}:
            v = .38 if o.name.startswith(("Fingerless palm","Glove","Digit")) and " • tip" not in o.name else .69
            o.color = (v,v,v,1)
    ground = s.objects["Rough | ground registration"]
    ground.color = (.44,.44,.44,1)
    for o in rod.children_recursive:
        if o.type in {"MESH", "CURVE"}:
            v = (.16 if o.name.startswith(("Blank","Single winding knob","Crank lever")) else
                 .30 if o.name.startswith(("Cork","Line")) else .47)
            o.color = (v,v,v,1)
    right_occluders = [o for o in s.objects if o.type in {"MESH","CURVE"} and o.name not in RIGHT and o!=ground]

    def put(dst, frame, view, size):
        dst.parent.mkdir(exist_ok=True, parents=True)
        s.camera = cams[view]
        s.render.resolution_x, s.render.resolution_y = size
        ground.hide_render = view != "context"
        s.frame_set(math.floor(frame), subframe=frame%1)
        s.render.filepath = str(dst)
        flags = {o: o.hide_render for o in right_occluders} if view == "right-contact" else {}
        try:
            for o in flags:
                o.hide_render = True
            bpy.ops.render.render(write_still=True)
        finally:
            for o, state in flags.items():
                o.hide_render = state

    for job in jobs:
        if job in {"right","stills"}:
            for view in (VIEWS if job=="stills" else ("right-contact",)):
                fs = PHASES if view != "right-contact" else (90,)
                for f in fs:
                    put(folder/"stills"/f"{label}-{view}-{f:g}.png", f, view, (880, 714))
        else:
            assert label == "v3" and job in {"crank","dorsal","contact","context"}
            for i, f in enumerate(range(81, 225)):
                put(folder/job/f"{i:04d}.png", f, job, (704, 572))


if __name__ == "__main__":
    root, label, *jobs = sys.argv[sys.argv.index("--")+1:]
    assert label in {"v2", "v3", "test"}
    if label != "test":
        assert Path(bpy.data.filepath).resolve() == {"v2":BASE, "v3":OUTPUT}[label]
    render(Path(root).resolve(), label, jobs)
