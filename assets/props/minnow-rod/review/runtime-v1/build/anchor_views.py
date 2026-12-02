"""Pin review framing against the frozen approved Blender file.

Usage: blender -b --factory-startup -t 6 --python-exit-code 1
  --python anchor_views.py -- /private/scratch/views [--render]
"""
import json
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Vector

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parents[3]
sys.path.insert(0,str(HERE/"source/runtime-v1"))
from export import C, CLIPS, EQ, EQ_ROD, SHA, SOLO, SOURCE, frame, select_scene, sha


def evidence_cam(scene, name, center, direction, width, parent, up=None):
    d = Vector(direction).normalized()
    cam = bpy.data.objects.new(name,bpy.data.cameras.new(name))
    scene.collection.objects.link(cam)
    cam.parent = parent
    cam.location = Vector(center) + d*9
    if up is None:
        cam.rotation_euler = d.to_track_quat("Z","Y").to_euler()
    else:
        x=Vector(up).cross(d).normalized()
        cam.rotation_euler=Matrix((x,d.cross(x),d)).transposed().to_euler()
    cam.data.type,cam.data.ortho_scale="ORTHO",width
    cam.data.clip_start, cam.data.clip_end=.03,100

WINDOWS = [
    ("profile",None,1,"01 • Side",(1344,440)),
    ("three-quarter",None,1,"04 • Hero 3/4",(1344,780)),
    ("crank",None,1,"05 • Left-hand reel detail",(880,760)),
    ("lure",None,1,"Runtime anchor | lure",(680,708)),
    ("cast-f30","Cast",30,"Rough | full figure oblique",(960,780)),
    ("cast-f31","Cast",31,"Rough | full figure oblique",(960,780)),
    ("reel-f90","Reel",90,"Rough | full figure oblique",(960,780)),
    ("reel-f90-pad","Reel",90,"Rough | fixed pad-side relative to reel",(880,714)),
    ("pull-f270-pad","Pull",270,"Runtime anchor | Pull",(880,714)),
]


def main(directory,render=False):
    out=Path(directory).absolute()
    out.mkdir(parents=True,exist_ok=True)
    assert sha(SOURCE)==SHA
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE),load_ui=False)
    solo=select_scene(SOLO)
    evidence_cam(solo,"Runtime anchor | lure",(.269,0,.010),(.16,-1,.10),.65,
                 solo.objects["Hanging set | tip departure"],(-1,0,0))
    eq=select_scene(EQ)
    evidence_cam(eq,"Runtime anchor | Pull",(-.01,.21,.657),(1,.72,.12),1.39,eq.objects[EQ_ROD])
    eq.objects["Rough | ground registration"].hide_render=True
    rows=[]
    for key,label,f,name,size in WINDOWS:
        scene=select_scene(EQ if label else SOLO)
        cam=scene.objects[name]
        scene.camera=cam
        scene.render.resolution_x,scene.render.resolution_y=size
        scene.render.resolution_percentage=100
        frame(scene,f)
        dg=bpy.context.evaluated_depsgraph_get()
        camera=cam.evaluated_get(dg)
        # Three.js cameras use Blender's camera-local axes without swizzling;
        # only the camera world transform needs the global axis correction.
        m=C@camera.matrix_world
        proj=camera.calc_matrix_camera(dg,x=size[0],y=size[1])
        column=lambda x:[x[r][c] for c in range(4) for r in range(4)]
        rows.append({"name":key,"clip":label,"source_frame":f,"size":size,
                     "time":(f-CLIPS[label][0])/24 if label else 0,
                     "cameraMatrix":column(m),"projection":column(proj)})
        if render:
            scene.render.film_transparent=True
            scene.eevee.taa_render_samples=24
            scene.render.image_settings.color_mode="RGBA"
            scene.render.filepath=str(out/f"{key}-source.png")
            bpy.ops.render.render(write_still=True)
    (out/"anchors.json").write_text(json.dumps(rows,indent=2)+"\n")


if __name__=="__main__":
    a=sys.argv[sys.argv.index("--")+1:]
    main(a[0],"--render" in a)
