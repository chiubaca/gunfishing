"""Extra neutral palmar camera for the Pull v3a playback; does not save a blend."""
import argparse
from pathlib import Path
import sys

import bpy

sys.dont_write_bytecode = True
ASSET = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ASSET/"source/rough-pull-wrap-study"))
from render_wrap import OFFSET, PALM, PULL, SCENE, SLEEVE, TIP, camera, fname, selected_scene, set_frame


def main(root, version):
    scene = selected_scene(SCENE)
    rod = scene.objects[OFFSET]
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.resolution_percentage = 100
    scene.render.resolution_x, scene.render.resolution_y = 704, 618
    scene.display.render_aa = "8"
    sh = scene.display.shading
    sh.color_type, sh.show_cavity, sh.background_type = "OBJECT", True, "WORLD"

    glove = set()
    rod_children = set(rod.children_recursive)
    for obj in scene.objects:
        if obj.type not in {"MESH", "CURVE"}:
            continue
        if obj.name.endswith(".001") and obj.name.startswith(("Fingerless", "Glove", "Digit", "Thumb")):
            glove.add(obj)
        shade = .65
        if obj in rod_children:
            shade = .18 if obj.name.startswith(("Blank", "Line", "Single winding knob")) else .31
        if obj.name in (*SLEEVE, PALM):
            shade = .37
        if obj.name in TIP:
            shade = .81
        obj.color = (shade, shade, shade, 1)

    assert {*SLEEVE, PALM, *TIP} <= {obj.name for obj in glove}
    # Supplemental isolation only: the matched gameplay, dorsal and underside
    # evidence preserves the full character. Do not hide the shaft, line or reel.
    for obj in scene.objects:
        if obj.type in {"MESH", "CURVE"} and obj not in glove | rod_children:
            obj.hide_render = True

    col = scene.collection.children["Minnow rough | mechanics and motion review"]
    scene.camera = camera(col, "Pull v3a | palmar close", (-.025, .12, .67), (-1, -.64, .1), 1.16, rod)
    out = root/version/"palmar-close"
    out.mkdir(parents=True, exist_ok=True)
    for f in (*range(PULL[0], PULL[1]+1), 254.5, 288.5):
        set_frame(scene, f)
        scene.render.filepath = str(out/fname(f))
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("version", choices=("old", "new"))
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    main(args.root.resolve(), args.version)
