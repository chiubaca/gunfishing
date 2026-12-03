"""Matching lower-body views of the exact GLB skinning, using the locked unlit atlas."""
import json
from pathlib import Path
import sys

import bpy
from mathutils import Vector
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from check import P, HERE, TICKS, at, camera, validated, angles


def frames(ctrl,flex,native,labels,boots,metrics,live_only,native_only):
    for t in (() if native_only else TICKS):
        s = "L" if t==628 else "R"
        a = ctrl.poses[t]
        aim = center(ctrl,a,boots[s])
        vec = camera(P.ROWS[t])[0].translation - aim
        vec.z = 0
        vec.x = (1 if s=="L" else -1)*abs(vec.x)
        v = vec.normalized()
        v.z=.18
        yield f"t{t:04}-side", a, aim, v, s, None
    if live_only:
        return
    ext = metrics["native_extrema"]
    # For each limb, both directions of signed ankle flex. Worst picked from
    # every native clip and all matched gait blend samples.
    for s in "LR":
        sign=1 if s=="L" else -1
        for way in ("forward","back"):
            v,(i,label) = max((entry for k,entry in ext.items() if k.endswith(f"/{s}/pitch_{way}")),
                               key=lambda e:e[0])
            pose = native.poses[i]
            aim = center(ctrl,pose,boots[s])
            for variant,vector in (("front",(0,-1,.2)),("rear",(0,1,.2)),
                                   ("side",(sign,0,.16)),("3q",(sign,-.82,.31))):
                yield f"rom-{s}-{way}-{variant}",pose,aim,Vector(vector).normalized(),s,label
    # Same high-fold normalized phase for all five rows; 3Q outer view.
    phase = max((j for j,t in enumerate(labels) if t[:2]==("Blend",.75)),
                key=lambda j:angles(native.poses[j],flex.index,"R")[0])
    phase_value = labels[phase][2]
    for i,t in enumerate(labels):
        if t[0]=="Blend" and t[2]==phase_value:
            pose=native.poses[i]
            yield (f"blend-{round(t[1]*100):03}-3q",pose,center(ctrl,pose,boots["R"]),
                   Vector((-1,-.82,.31)).normalized(),"R",t)


def center(replay,pose,b):
    p=at(replay,pose)
    xyz = np.concatenate([p[b.body["sock"]],p[b.boot["upper"]],p[b.body["roll"]],p[b.boot["sole"]]])
    return Vector((xyz.max(axis=0)+xyz.min(axis=0))*.5)


def run():
    live_only = "--live-only" in sys.argv
    native_only = "--native-only" in sys.argv
    ctrl,flex,boots,topo,manifest,(native,labels) = validated(native=True)
    P.load("control")
    scene = bpy.context.scene
    objects = {n:bpy.data.objects[n] for n in topo}
    for o in scene.objects:
        if o.type=="MESH":
            o.hide_render=o.name not in objects
    inverses={n:o.matrix_world.inverted() for n,o in objects.items()}
    for o in objects.values():
        for m in o.modifiers:
            m.show_render=m.show_viewport=False
    mat = bpy.data.materials["Character • illustrated colour"]
    ns, ls = mat.node_tree.nodes, mat.node_tree.links
    node = ns.new("ShaderNodeEmission")
    ls.new(next(n for n in ns if n.type=="TEX_IMAGE").outputs["Color"],node.inputs["Color"])
    ls.new(node.outputs[0],next(n for n in ns if n.type=="OUTPUT_MATERIAL").inputs["Surface"])
    scene.render.engine="BLENDER_EEVEE_NEXT"
    scene.eevee.taa_render_samples=1
    scene.render.use_freestyle=False
    scene.render.resolution_x=360
    scene.render.resolution_y=264
    scene.render.resolution_percentage=100
    scene.view_settings.view_transform="Standard"
    scene.render.image_settings.file_format="PNG"
    scene.world.use_nodes=True
    scene.world.node_tree.nodes.get("Background").inputs["Color"].default_value=(.17,.215,.25,1)
    cam=scene.camera
    cam.data.type="ORTHO"
    cam.data.ortho_scale=1.85
    output=HERE/"detail-frames"
    output.mkdir(exist_ok=True)
    metrics = None if live_only else json.loads((HERE/"flex-measurements.json").read_text())
    report={}
    for name,pose,aim,axis,s,label in frames(ctrl,flex,native,labels,boots,metrics,live_only,native_only):
        report[name]={"limb":s,"clip_pose":label,"camera_axis":list(axis),"camera_aim":list(aim),
                      "signed_and_total_angle_deg":angles(pose,flex.index,s)}
        cam.location=aim+axis*9
        cam.rotation_euler=(aim-cam.location).to_track_quat("-Z","Y").to_euler()
        for mode,replay in (("control",ctrl),("flex",flex)):
            for n,xyz in at(replay,pose).items():
                o=objects[n]
                o.data.vertices.foreach_set("co",np.asarray([inverses[n]@Vector(v) for v in xyz],dtype=np.float32).ravel())
                o.data.update()
            bpy.context.view_layer.update()
            scene.render.filepath=str(output/f"{name}-{mode}.png")
            bpy.ops.render.render(write_still=True)
    suffix="-live" if live_only else "-native" if native_only else ""
    (output/f"poses{suffix}.json").write_text(json.dumps(report,indent=2)+"\n")


if __name__=="__main__":
    run()
