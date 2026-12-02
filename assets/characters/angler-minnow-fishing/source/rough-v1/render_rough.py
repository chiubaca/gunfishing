"""Render the reopened candidate, not the authoring solver.

blender -b .../angler-minnow-rough-v1.blend -t 4 --python-exit-code 1 \
    --python .../render_rough.py -- /private/frame-dir cast reel pull pad stills
"""
import json
import sys
from pathlib import Path

import bpy
HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
sys.dont_write_bytecode = True
from build_rough import CAST, REEL, PULL, OBLIQUE, PAD_CAM, OFFSET, SCENE, REVIEW, camera, selected_scene

TAKES = {"cast":(CAST[0],CAST[1]), "pull":(PULL[0],PULL[1]),
         "reel":(REEL[0],REEL[1]-1), "pad":(REEL[0],REEL[1]-1)}


def frame_set(scene, t):
    f = int(t)
    scene.frame_set(f,subframe=t-f)


def main(folder, jobs):
    s = selected_scene(SCENE)
    s.use_preview_range = False
    s.display.render_aa = "5"
    o = bpy.data.objects
    folder.mkdir(exist_ok=True,parents=True)
    col = s.collection.children["Minnow rough | mechanics and motion review"]
    # In-memory Workbench value separation, not saved materials or styling.
    s.display.shading.color_type = "OBJECT"
    for a in s.objects:
        if a.type in ("MESH","CURVE"):
            a.color = (.69,.69,.69,1)
    o["Rough | ground registration"].color = (.44,.44,.44,1)
    for a in o[OFFSET].children_recursive:
        if a.type in ("MESH","CURVE"):
            value = (.16 if a.name.startswith(("Blank","Single winding knob","Crank lever")) else
                     .30 if a.name.startswith(("Cork","Line")) else .47)
            a.color = (value,value,value,1)

    def render(dest, f, cam, size):
        s.camera = cam
        s.render.resolution_x,s.render.resolution_y = size
        s.render.filepath = str(dest)
        frame_set(s,f)
        # Low grip-only views can sit under the infinite review ground.
        # Hide it only when it would obscure a rod-relative study.
        ground = o["Rough | ground registration"]
        ground.hide_render = cam.name.startswith("Evidence |")
        bpy.ops.render.render(write_still=True)

    for name in jobs:
        target = folder/name
        target.mkdir(exist_ok=True)
        if name == "stills":
            # User-facing strips use the same fixed camera for each row. The
            # alternate grip views include actual cloth/cuff, not an overlay.
            r = o[OFFSET]
            pull = camera(col,"Evidence | Pull grip back",(.14,.14,.62),(.42,-.57,.71),1.66,r)
            under = camera(col,"Evidence | right wrap",(.035,0,.04),(.82,-.48,-.33),1.26,r)
            full = o[OBLIQUE]
            pad = o[PAD_CAM]
            manifest = [
                ("cast-pose",full,[1,11,23,30,31,36,48,61]),
                ("pull-pose",full,[245,253,255,262,275,287,303]),
                ("reel-pose",full,[81,90,99,108,116,117]),
                ("reel-pads",pad,[81,90,99,108,116.75,117,117.25]),
            ]
            worst = json.loads((REVIEW/"measurements.json").read_text())["still_frames"]
            cam_for = {"pad":pad,"full":full,"pull":pull,"under":under}
            manifest += [(key,cam_for[cam],[f]) for key,(cam,f) in worst.items()]
            labels = {}
            for key,cam,frames in manifest:
                files = []
                for i,f in enumerate(frames):
                    filename = f"{key}-{i:02d}.png"
                    render(target/filename,f,cam,(960,780))
                    files.append((filename,f))
                labels[key] = files
            (target/"labels.json").write_text(json.dumps(labels))
        else:
            first,last = TAKES[name]
            cam = o[PAD_CAM if name=="pad" else OBLIQUE]
            for i,f in enumerate(range(first,last+1)):
                render(target/f"{i:04d}.png",f,cam,(704,572))


if __name__=="__main__":
    path, *jobs = sys.argv[sys.argv.index("--")+1:]
    main(Path(path).resolve(),jobs)
