"""Build the bounded Pull fabric study from the pinned wrist base, once."""
import argparse
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "rough-pull-hood-compression"))
from apply_hood import COTTON, HOOD, SCENE, patch_delta, profile, sha

BASE = HERE.parent / "rough-pull-v3d" / "wrist-corrected-base.blend"
BASE_SHA = "f843ef3677de28b2472814941bbc3c1b345215dcc47fccd1915d4671c49e4db3"
OUTPUT = HERE / "pull-sleeve-pressure-study.blend"
GATE = (248.5, 295.5)
ACTIONS = {COTTON: "Pull | folded cotton — local pressure",
           HOOD: "Pull | rolled throat — local relief"}

# Depth, tangential fold spread, axial bias, circumferential centre/width,
# longitudinal centre/width. Distal rings and the back/underside stay stock.
COTTON_PATCH = (.018, .007, .005, 7.35, 1.55, 4.30, 1.65)
# Chest-local translation and a mild flattening along the pressure axis.
ROLL_PATCH = (-.0015, -.0185, .0124, .24)

COTTON_TIMING = ((252.5, 0), (254.25, 1), (287.25, 1), (289.375, 0))
ROLL_TIMING = ((251.625, 0), (254.125, 1), (288.5, 1), (291.5, 0))
SPLICE_TIMING = ((248.5, 0), (249.5, 1), (250.5, 1), (251.5, 0),
                 (293, 0), (293.75, 1), (294.375, 1), (295.5, 0))


def cotton_delta():
    depth, spread, axial, sector, width, ring, ring_width = COTTON_PATCH
    for i in range(96):
        r, j = divmod(i, 12)
        if not 3 <= r <= 5:
            continue
        dist = j - sector
        angular = max(0, 1 - (dist / width)**2)**2
        longitudinal = max(0, 1 - ((r - ring) / ring_width)**2)**2
        if not angular or not longitudinal:
            continue
        angle = j * math.tau / 12
        normal = Vector((0, math.sin(angle), -math.cos(angle)))
        tangent = Vector((0, math.cos(angle), math.sin(angle)))
        yield i, angular * longitudinal * (
            Vector((axial, 0, 0)) - depth * normal + spread * dist * tangent)


def shapes(hood_rest):
    x, y, z, squash = ROLL_PATCH
    return {
        COTTON: (("Pull pressure — cotton", list(cotton_delta()), COTTON_TIMING),),
        HOOD: (
            ("Pull pressure — roll", list(patch_delta(
                hood_rest, (0, 0, .07, .22, .56, .92, .74, .14, 0, 0),
                (x, y, z), squash, (-1, 0, .55))), ROLL_TIMING),
            ("Pull pressure — splice", list(patch_delta(
                hood_rest, (0, 0, 0, 0, .45, 1, .50, 0, 0, 0),
                (0, 0, .006), 0, (0, 0, 1))), SPLICE_TIMING),
        ),
    }


def apply(scene):
    if scene.name != SCENE or not any(m.name == "PULL / ready" and m.frame == 245
                                     for m in scene.timeline_markers):
        raise ValueError("Expected the pinned rough motion scene/clock.")
    for name, n in ((COTTON, 96), (HOOD, 110)):
        ob = scene.objects[name]
        if (ob.type != "MESH" or ob.data.users != 1 or ob.data.shape_keys
                or len(ob.data.vertices) != n or list(ob.users_scene) != [scene]
                or tuple((m.name, m.type) for m in ob.modifiers) != (("Deform", "ARMATURE"),)
                or ACTIONS[name] in bpy.data.actions):
            raise ValueError(f"Unexpected mesh contract or already applied: {name}")
    for name, keys in shapes([v.co.copy() for v in scene.objects[HOOD].data.vertices]).items():
        ob = scene.objects[name]
        basis = ob.shape_key_add(name="Basis", from_mix=False)
        for label, delta, points in keys:
            key = ob.shape_key_add(name=label, from_mix=False)
            for i, offset in delta:
                key.data[i].co = basis.data[i].co + offset
            profile(key, points)
        ob.data.shape_keys.animation_data.action.name = ACTIONS[name]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    out = args.output.resolve()
    if out.exists():
        parser.error("Refusing to overwrite an existing file.")
    if sha(BASE) != BASE_SHA:
        parser.error("Wrist-base SHA-256 is not the approved pin.")
    bpy.ops.wm.open_mainfile(filepath=str(BASE), load_ui=False)
    apply(bpy.data.scenes[SCENE])
    bpy.ops.wm.save_as_mainfile(filepath=str(out), compress=True, relative_remap=False)
    print(f"INPUT {sha(BASE)}  {BASE}\nOUTPUT {sha(out)}  {out}")


if __name__ == "__main__":
    main()
