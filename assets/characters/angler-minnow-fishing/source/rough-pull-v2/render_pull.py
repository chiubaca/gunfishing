"""Render fixed gameplay cameras and rod-relative evidence without saving the scene."""
import argparse
from pathlib import Path
import sys

import bpy

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_pull import OFFSET, PULL, SCENE, selected_scene, set_frame
from build_rough import OBLIQUE, camera


def main(folder, version, test):
    s = selected_scene(SCENE)
    o = s.objects
    s.render.engine = "BLENDER_WORKBENCH"
    s.display.render_aa = "5"
    s.display.shading.color_type = "OBJECT"
    s.render.image_settings.file_format = "PNG"
    for a in s.objects:
        if a.type in ("MESH","CURVE"):
            a.color = (.69,.69,.69,1)
    ground = o["Rough | ground registration"]
    ground.color = (.44,.44,.44,1)
    rod = o[OFFSET]
    for a in rod.children_recursive:
        if a.type in ("MESH","CURVE"):
            v = (.16 if a.name.startswith(("Blank","Single winding knob","Crank lever")) else
                 .30 if a.name.startswith(("Cork","Line")) else .47)
            a.color = (v,v,v,1)
    col = s.collection.children["Minnow rough | mechanics and motion review"]
    side = camera(col,"Evidence | support side",(.10,.14,.43),(.59,-.57,.68),2.10,rod)

    def render(label, cam, f, size, out):
        d = folder/version/label
        d.mkdir(parents=True,exist_ok=True)
        s.camera = cam
        ground.hide_render = cam != o[OBLIQUE]
        s.render.resolution_x,s.render.resolution_y = size
        s.render.filepath = str(d/out)
        set_frame(s,f)
        bpy.ops.render.render(write_still=True)

    if test:
        for f in (249,253,255,262,275,293):
            render("wide",o[OBLIQUE],f,(704,572),f"{f:03}.png")
        for key, direction in {
            "side-a":(.48,.36,.80), "side-b":(.59,-.57,.68),
            "side-c":(-.60,.21,.78), "side-d":(.69,.65,.29),
        }.items():
            view = camera(col,f"Evidence | {key}",(.10,.12,.43),direction,2.03,rod)
            for f in (251,255,262,275):
                render(key,view,f,(640,520),f"{f:03}.png")
        return

    for f in range(PULL[0],PULL[1]+1):
        render("wide",o[OBLIQUE],f,(704,572),f"{f-PULL[0]:04}.png")
        if version=="new" or f in (255,275):
            render("close",side,f,(784,636),f"{f-PULL[0]:04}.png")


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",type=Path)
    p.add_argument("version",choices=("old","new"))
    p.add_argument("--test",action="store_true")
    a = p.parse_args(sys.argv[sys.argv.index("--")+1:])
    main(a.folder.resolve(),a.version,a.test)
