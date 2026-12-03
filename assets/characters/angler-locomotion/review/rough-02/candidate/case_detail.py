"""Orthographic left-side view of the same t525 posed surfaces; no saved scene changes."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import bpy as b
from mathutils import Vector as V
from bpy_extras.object_utils import world_to_camera_view

sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from validate import oldcheck,probe,delta,rows,HERE


def main():
    oldcheck.CANDIDATE=delta.IN_GLB
    s,_,objs,topo,accepted,_=oldcheck.setup()
    row=rows("candidate")[525]
    for o in s.objects:
        if o.type=="MESH":
            o.hide_render=o.name not in topo
    mat=b.data.materials["Character • illustrated colour"]
    ns,links=mat.node_tree.nodes,mat.node_tree.links
    unlit=ns.new("ShaderNodeEmission")
    links.new(next(n for n in ns if n.type=="TEX_IMAGE").outputs["Color"],unlit.inputs["Color"])
    links.new(unlit.outputs[0],next(n for n in ns if n.type=="OUTPUT_MATERIAL").inputs["Surface"])
    s.world.use_nodes=True
    s.world.node_tree.nodes.get("Background").inputs["Color"].default_value=(.2,.29,.36,1.)
    s.render.engine="BLENDER_EEVEE_NEXT"
    s.eevee.taa_render_samples=16
    s.render.use_freestyle=False
    s.render.resolution_x,s.render.resolution_y,s.render.resolution_percentage=440,380,100
    s.view_settings.view_transform="Standard"
    s.render.image_settings.file_format="PNG"
    cam=s.camera
    cam.data.type="ORTHO"
    cam.data.ortho_scale=1.50
    hands,targets=oldcheck.collision_groups(objs)
    vis=hands["L"]+targets["L case"]
    panels=[]
    with tempfile.TemporaryDirectory(prefix="case-stills-",dir=HERE) as temp:
        for i,(label,p) in enumerate((("Rough 01 / staged Rough 02",delta.IN_GLB),
                                     ("Rejected Idle trial A",HERE/"trial-idleA.glb"),
                                     ("Rejected Idle arm B",HERE/"trial-armB.glb"))):
            v=probe.Poses(accepted,"candidate",p)
            points=v.deform(v.pose(row),topo)
            aim=V(points["Tackle case • bevelled leather"].mean(axis=0))
            cam.location=aim+V((1.,-.36,.15))*10
            cam.rotation_euler=(aim-cam.location).to_track_quat("-Z","Y").to_euler()
            for n,pose in points.items():
                ob=b.data.objects[n]
                inv=ob.matrix_world.inverted()
                for vert,xyz in zip(ob.data.vertices,pose):
                    vert.co=inv@V(xyz)
                ob.data.update()
                for mod in ob.modifiers:
                    mod.show_render=mod.show_viewport=False
            b.context.view_layer.update()
            geom=oldcheck.shapes(points,topo,vis)
            depth,n,other,at=0.,None,None,None
            for a in hands["L"]:
                for z in targets["L case"]:
                    for obj,wall in ((a,z),(z,a)):
                        d,vv=geom[wall].deepest_vertex_of(geom[obj])
                        if d>depth:
                            depth,n,other,at=d,obj,wall,vv
            xy=None if at is None else list(world_to_camera_view(s,cam,V(at)))[:2]
            s.render.filepath=str(Path(temp)/f"{i}.png")
            b.ops.render.render(write_still=True)
            panels.append((s.render.filepath,label,f"{depth:.5f} u sampled depth",xy))
        dest=HERE/"idle-case-detail.jpg"
        subprocess.run(["python3","-c",SHEET,str(dest),json.dumps(panels)],check=True)


SHEET="""
import json,sys
from PIL import Image,ImageDraw,ImageFont
w=440; h=380
sheet=Image.new("RGB",(3*w,h+132),"#1c2933"); d=ImageDraw.Draw(sheet)
def text(x,y,s,sz):
 d.text((x,y),s,font=ImageFont.truetype("DejaVuSans.ttf",sz),fill="#f4e9cc")
text(12,12,"t0525 | Walk → rest | matched replay pose, diagnostic L-side camera",24)
for i,(path,label,note,xy) in enumerate(json.loads(sys.argv[2])):
 x=i*w; y=51
 sheet.paste(Image.open(path).convert("RGB"),(x,y))
 if xy is not None:
  a=x+w*xy[0]; b=y+h*(1-xy[1])
  d.ellipse((a-5,b-5,a+5,b+5),fill="#ef4acf",outline="#211425")
 text(x+12,y+h+8,label,18)
 text(x+12,y+h+32,note,16)
text(12,h+108,"Magenta shows the sampled inside vertex through the surface. These are rejected edits, not included in the staged pair.",15)
sheet.save(sys.argv[1],quality=94,subsampling=0)
"""


if __name__=="__main__":
    main()
