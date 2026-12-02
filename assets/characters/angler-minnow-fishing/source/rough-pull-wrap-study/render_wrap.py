"""Render matched frozen gameplay and rod-space grip contacts, without saving."""
import argparse
from pathlib import Path
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from apply_wrap import OFFSET, PALM, PULL, RIG, SCENE, SLEEVE, TIP, selected_scene, set_frame, world
from build_rough import OBLIQUE, camera
from mathutils import Vector as V

GRIP = (245,250,251,252,253,254,255,262,275,287,288,289,291,294,303)
INSERT = (251.5,252.5,253.5,254.5,287.5,288.5,289.5)
UNDER = (252,254,255,262,275,287,289,291)
GAME = (245,250,252,253,254,255,262,275,287,289,291,294,303)


def fname(f):
    return f"{f:05.1f}.png" if f%1 else f"{int(f)-PULL[0]:04d}.png"


def main(root, version):
    s = selected_scene(SCENE)
    o = s.objects
    s.render.engine = "BLENDER_WORKBENCH"
    s.render.film_transparent = False
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGB"
    s.render.resolution_percentage = 100
    s.display.render_aa = "8"
    shade = s.display.shading
    shade.color_type = "OBJECT"
    shade.show_cavity = True
    shade.background_type = "WORLD"
    for a in s.objects:
        if a.type in {"MESH","CURVE"}:
            a.color = (.65,.65,.65,1)
    rod = o[OFFSET]
    for a in rod.children_recursive:
        if a.type in {"MESH","CURVE"}:
            v = .18 if a.name.startswith(("Blank","Line","Single winding knob")) else .31
            a.color = (v,v,v,1)
    for n in TIP:
        o[n].color = (.81,.81,.81,1)
    for n in (*SLEEVE,PALM):
        o[n].color = (.37,.37,.37,1)
    floor = o["Rough | ground registration"]
    floor.color = (.44,.44,.44,1)
    col = s.collection.children["Minnow rough | mechanics and motion review"]
    # Fixed offsets in the unchanged equipment frame. Both versions get
    # exactly these cameras; neither camera follows the revised fingers.
    dorsal = camera(col,"Wrap review | dorsal",(-.01,.21,.657),(1,.72,.12),1.39,rod)
    palmar = camera(col,"Wrap review | underside",(-.025,.12,.74),(-1,-.64,.10),1.28,rod)
    game = o[OBLIQUE]

    def render(view, cam, f, size):
        dst = root/version/view
        dst.mkdir(parents=True,exist_ok=True)
        s.camera = cam
        floor.hide_render = cam!=game
        s.render.resolution_x,s.render.resolution_y = size
        set_frame(s,f)
        s.render.filepath = str(dst/fname(f))
        bpy.ops.render.render(write_still=True)

    for f in range(PULL[0],PULL[1]+1):
        render("gameplay",game,f,(704,572))
        render("dorsal",dorsal,f,(704,540))
    for f in INSERT:
        render("dorsal",dorsal,f,(704,540))
    for f in UNDER:
        render("underside",palmar,f,(704,540))
    crops = {}
    for f in GAME:
        render("gameplay-detail",game,f,(1760,1430))
        # Crop the actual gameplay camera image with a center based on the
        # protected rod transform, identical for old and new. No camera move.
        p = world_to_camera_view(s,game,world(rod)@V((.05,.135,.56)))
        crops[str(f)] = [round(p.x*1760),round((1-p.y)*1430)]
    import json
    (root/version/"crop-centers.json").write_text(json.dumps(crops,indent=2)+"\n")


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    p.add_argument("version",choices=("old","new"))
    args = p.parse_args(sys.argv[sys.argv.index("--")+1:])
    main(args.root.resolve(),args.version)
