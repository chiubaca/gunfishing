"""Render supplemental full-scene clearance stills; never save a blend."""
import argparse
from pathlib import Path
import sys

import bpy

sys.dont_write_bytecode = True
ASSET = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ASSET/"source/rough-pull-wrap-study"))
from render_wrap import OFFSET, PALM, SCENE, SLEEVE, TIP, camera, fname, selected_scene, set_frame

ELBOW = (262, 275, 280, 283)
RELEASE_INSERTS = (288, 288.5)


def main(root, version):
    scene = selected_scene(SCENE)
    rod = scene.objects[OFFSET]
    collection = scene.collection.children["Minnow rough | mechanics and motion review"]
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.resolution_percentage = 100
    scene.display.render_aa = "8"
    shade = scene.display.shading
    shade.color_type, shade.show_cavity, shade.background_type = "OBJECT", True, "WORLD"
    rod_children = set(rod.children_recursive)
    for obj in scene.objects:
        if obj.type not in {"MESH", "CURVE"}:
            continue
        value = .65
        if obj in rod_children:
            value = .18 if obj.name.startswith(("Blank", "Line", "Single winding knob")) else .31
        if obj.name in (*SLEEVE, PALM):
            value = .37
        if obj.name in TIP:
            value = .81
        obj.color = (value, value, value, 1)
    # Match v3a's rod-space views: only the registration floor is suppressed.
    scene.objects["Rough | ground registration"].hide_render = True
    shots = (
        ("elbow-wide", (-.24, .53, .60), (1, .72, .12), 2.35, (900, 650), ELBOW),
        ("underside", (-.025, .12, .74), (-1, -.64, .10), 1.28, (704, 540), RELEASE_INSERTS),
    )
    for name, center, direction, width, size, frames in shots:
        scene.camera = camera(collection, f"Pull clearance | {name}", center, direction, width, rod)
        scene.render.resolution_x, scene.render.resolution_y = size
        out = root/f"context-{version}"/name
        out.mkdir(parents=True, exist_ok=True)
        for f in frames:
            set_frame(scene, f)
            scene.render.filepath = str(out/fname(f))
            bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("version", choices=("old", "new"))
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    main(args.root.resolve(), args.version)
