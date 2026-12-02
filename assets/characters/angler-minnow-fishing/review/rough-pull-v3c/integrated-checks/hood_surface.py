"""Read-only cotton/hood surface occlusion and skin-witness burial depths."""
from pathlib import Path
import sys
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from limb import *

p,out=sys.argv[sys.argv.index('--')+1:];bpy.ops.wm.open_mainfile(filepath=str(Path(p).resolve()),load_ui=False)
s=bpy.data.scenes[SCENE];bpy.context.window.scene=s;set_frame(s,1)
rows={}; ns=[ob.name for ob in s.objects if ob.type in ('MESH','CURVE')]
for k in range(250*32,294*32+1):
 f=k/32;set_frame(s,f);dg=bpy.context.evaluated_depsgraph_get();geo={};trees={}
 def get(n):
  if n not in geo:
   geo[n]=surface(s.objects[n]);vv,tt=geo[n];trees[n]=BVHTree.FromPolygons(vv,tt,all_triangles=True) if tt else None
  return geo[n]
 def witnesses(a,b):
  v,t=get(a);w,u=get(b);ov=trees[a].overlap(trees[b]);
  return len(ov),[q for i,j in ov for q in witness([v[z] for z in t[i]],[w[z] for z in u[j]])]
 sa,sp=witnesses(ARMESH,HOOD);ca,cp=witnesses(COT,HOOD)
 mind=min((trees[COT].find_nearest(z)[3] for z in sp),default=None)
 x=dict(skin_hits=sa,skin_min_witness_distance_to_cotton_BU=mind,cotton_hits=ca,cotton_witnesses=len(cp));rows[f]=x
 if not cp: continue
 visible=[n for n in dict.fromkeys([COT,HOOD,*ns]) if not s.objects[n].evaluated_get(dg).hide_render]
 for cn in CAMS:
  cam=s.objects[cn].evaluated_get(dg);toward=cam.matrix_world.to_quaternion()@Vector((0,0,1));vis=0
  for z in cp:
   proj=world_to_camera_view(s,cam,z)
   if not(0<=proj.x<=1 and 0<=proj.y<=1 and cam.data.clip_start+2e-5<proj.z<cam.data.clip_end):continue
   origin=z+toward*(proj.z-cam.data.clip_start);limit=proj.z-cam.data.clip_start-2e-5
   for n in visible:
    get(n)
    if trees[n] and trees[n].ray_cast(origin,-toward,limit)[0] is not None:break
   else: vis+=1
  x[cn]=vis
Path(out).write_text(json.dumps(rows,indent=2,ensure_ascii=False)+'\n')
