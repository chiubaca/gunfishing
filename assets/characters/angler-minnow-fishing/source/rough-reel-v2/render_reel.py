"""Render read-only scenes: ... --python render_reel.py -- /tmp/opencode/frames old|new [views]"""
import json
import sys
from pathlib import Path

import bpy

sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build_reel import BASE, HERE, OFFSET, OUTPUT, SCENE
from build_rough import OBLIQUE, PAD_CAM, REEL, camera, selected_scene
from render_rough import frame_set

REVIEW = HERE.parents[1] / "review/rough-reel-v2"


def main(folder, label, views):
    assert Path(bpy.data.filepath).resolve() == {"old":BASE,"new":OUTPUT}[label]
    s = selected_scene(SCENE)
    o = s.objects
    col = s.collection.children["Minnow rough | mechanics and motion review"]
    rod = o[OFFSET]
    cams = {
        "gameplay": o[OBLIQUE],
        "front": camera(col,"Evidence | Reel front",(.20,-.78,2.70),(0,-1,.065),6.25),
        "side": camera(col,"Evidence | Reel crank-side profile",(.03,-1.34,2.65),(1,0,.075),6.65),
        "crank": camera(col,"Evidence | Reel actual pad/knob orbit",(.25,.16,.43),(.36,-.58,.73),1.77,rod),
        "matched-pad": o[PAD_CAM],
        "vest": camera(col,"Evidence | Reel vest and cuff",(.03,-.54,2.56),(.62,-1,.16),2.75),
        "shoulder-R": camera(col,"Evidence | Reel right shoulder join",(-.31,-.23,2.67),(-1,-.78,.09),1.8),
        "shoulder-L": camera(col,"Evidence | Reel left shoulder join",(.31,-.21,2.69),(1,-.85,.09),1.8),
    }
    s.use_preview_range = False
    s.display.render_aa = "5"
    s.display.shading.color_type = "OBJECT"
    for a in s.objects:
        if a.type in ("MESH","CURVE"):
            a.color = (.69,.69,.69,1)
    o["Rough | ground registration"].color = (.44,.44,.44,1)
    for a in rod.children_recursive:
        if a.type in ("MESH","CURVE"):
            v = (.16 if a.name.startswith(("Blank","Single winding knob","Crank lever")) else
                 .30 if a.name.startswith(("Cork","Line")) else .47)
            a.color = (v,v,v,1)

    def put(dest,f,view,dim):
        dest.parent.mkdir(exist_ok=True,parents=True)
        s.camera = cams[view]
        s.render.resolution_x,s.render.resolution_y = dim
        o["Rough | ground registration"].hide_render = view in ("crank","matched-pad")
        frame_set(s,f)
        s.render.filepath = str(dest)
        bpy.ops.render.render(write_still=True)

    for job in views:
        if job in ("front","side","crank"):
            assert label=="new"
            for j,f in enumerate(range(REEL[0],REEL[1])):
                put(folder/job/f"{j:04d}.png",f,job,(704,672) if job!="crank" else (768,624))
        elif job=="sample":
            for f in (81,94.25,99,108,114):
                for view in cams:
                    put(folder/"sample"/f"{label}-{view}-{f:g}.png",f,view,(704,672))
        elif job=="joins":
            for view,f in (("shoulder-R",81),("shoulder-L",107),("vest",102)):
                put(folder/"stills"/f"{label}-{view}-{f:g}.png",f,view,(960,780))
        else:
            assert job=="stills"
            m = json.loads((REVIEW/"measurements.json").read_text())
            wrist = m[label]["wrist_L_deg"]["max"]["frame"]
            vest = m[label]["clearance"]["left_cuff_vs_vest_zip_and_torso"]["closest"]["frame"]
            frames = {
                "gameplay":(81,94.25,99,108,117),
                "front":(81,94.25,99,108,117),
                "side":(81,94.25,99,108,117),
                "matched-pad":(94.25,wrist,vest),
                "vest":(94.25,wrist,vest),
            }
            if label=="new":
                frames["crank"] = (81,90,99,108,116.75,117,117.25,224,225,wrist,vest)
            for view, times in frames.items():
                for f in sorted(set(times)):
                    put(folder/"stills"/f"{label}-{view}-{f:g}.png",f,view,
                        (864,828) if view in ("front","side") else (960,780))


if __name__=="__main__":
    root,label,*views = sys.argv[sys.argv.index("--")+1:]
    main(Path(root).resolve(),label,views)
