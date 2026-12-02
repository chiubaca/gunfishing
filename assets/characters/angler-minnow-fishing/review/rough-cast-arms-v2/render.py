"""Render native gameplay and locked alternate angles from the reopened sources."""
import argparse
from pathlib import Path
import sys

import bpy
from mathutils import Vector

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from audit import A, BASE, RIG, open_scene, sha
from evaluate import H, W, JOINTS, OBLIQUE, camera, set_frame, set_neutral

STILLS = (36, 41, 42, 43, 48)


def cameras(scene, ref):
    return {
        "game": (scene.objects[OBLIQUE], (W, H)),
        "reverse": (camera(scene, "Review | fixed reverse", *ref["reverse"]), (650, 560)),
        "right": (camera(scene, "Review | fixed right", *ref["right"]), (650, 560)),
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("candidate", type=Path)
    p.add_argument("scratch", type=Path)
    p.add_argument("--stills", action="store_true")
    args = p.parse_args(sys.argv[sys.argv.index("--")+1:])
    args.scratch.mkdir(parents=True, exist_ok=True)
    scene = open_scene(BASE)
    set_frame(scene, 42)
    rig = scene.objects[RIG]
    joints = [[rig.matrix_world @ rig.pose.bones[f"{n}.{side}"].head for n in JOINTS] for side in "RL"]
    r, l = joints
    side = l[0] - r[0]
    side.z = 0
    side.normalize()
    forward = Vector((side.y, -side.x, 0))
    vertical = Vector((0, 0, .12))
    ref = {
        "reverse": ((sum(r+l, Vector())/6) + Vector((.08, 0, -.03)), side+forward*.67+vertical, 2.35),
        "right": ((sum(r, Vector())/3) + Vector((0, -.09, -.04)), -side-forward*.30+vertical, 1.7),
    }
    for label, path in (("before", BASE), ("after", args.candidate.resolve())):
        scene = open_scene(path)
        set_neutral(scene)
        print(label, sha(path), flush=True)
        for name, (cam, size) in cameras(scene, ref).items():
            folder = args.scratch / label / name
            folder.mkdir(parents=True, exist_ok=True)
            scene.camera = cam
            scene.render.resolution_x, scene.render.resolution_y = size
            frames = STILLS if name != "game" or args.stills else range(1, 62)
            for f in frames:
                set_frame(scene, f)
                scene.render.filepath = str(folder / f"{f:04d}.png")
                bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
