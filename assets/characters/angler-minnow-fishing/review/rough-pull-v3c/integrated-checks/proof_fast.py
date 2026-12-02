"""Read-only fine field replay, exact guards, thumb hashes, and lift clock."""
import sys
from pathlib import Path
sys.dont_write_bytecode=True
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'digit-check'))
sys.path.insert(0,str(D.parents[2]/'source/rough-pull-shoulder-study'))
from check_digits import *
from check_shoulder import CHAIN,LOC,ROT,SHIFT,LIMB,clavicle_window_is_exact,angular
from measure_wrap import CAST,REEL
import numpy as np
from mathutils import Quaternion

paths=sys.argv[sys.argv.index('--')+1:];out,*inputs=paths
scope_path='pose.bones["digit1.L"].rotation_quaternion'
seq=sorted({f/4 for a,b in (CAST,REEL) for f in range(a*4,b*4+1)}|grid(32,245,303)|grid(256,252,255)|grid(256,287,290)|{62,80.875,225.125,244.875,303.125,310})
allowed_mesh=set((*PADS,*SLEEVE,*LIMB))
exterior=lambda f: not 250<f<294

def rec(path):
 bpy.ops.wm.open_mainfile(filepath=str(Path(path).resolve()),load_ui=False);s=selected_scene(SCENE);o=s.objects;rig=o[RIG];set_frame(s,1)
 index_bone='digit1.L'
 thumb={k.name:hashlib.sha256(repr([tuple(v.co) for v in k.data]).encode()).hexdigest() for k in o[THUMB].data.shape_keys.key_blocks}
 fixed,keys,actions=scope(s,o,rig);bag=pull_bag(rig)
 idx=[bag.fcurves.find(scope_path,index=i) for i in range(4)]
 def idxq(f):return Quaternion(tuple(c.evaluate(f-SHIFT) for c in idx))
 ind={f:idxq(f) for f in seq if 250<=f<=294}
 os=sorted(o,key=lambda x:x.name); h={};clock={};wrist={};palm={}
 for f in seq:
  set_frame(s,f);dg=bpy.context.evaluated_depsgraph_get();r=rig.evaluated_get(dg);bones=r.pose.bones
  hash=hashlib.sha256(); protect=exterior(f)
  for n in sorted(bones.keys()):
   b=bones[n];
   if protect or (n not in CHAIN and not any(p.name=='hand.L' for p in b.parent_recursive)):hash.update(matrix(b.matrix))
  hash.update(canonical([r[k] for k in (*CONTROLS,*ALL_GATES)]))
  for x in os:
   if not protect and x.name in allowed_mesh:continue
   e=x.evaluated_get(dg);hash.update(matrix(e.matrix_world));hash.update(bytes((e.hide_render,e.hide_viewport)))
   if e.type not in ('MESH','CURVE'):continue
   m=e.to_mesh()
   if m is None:continue
   m.calc_loop_triangles();vx=np.empty(len(m.vertices)*3,dtype=np.float32);ix=np.empty(len(m.loop_triangles)*3,dtype=np.int32)
   m.vertices.foreach_get('co',vx);m.loop_triangles.foreach_get('vertices',ix);vx[vx==0]=0;hash.update(vx.tobytes());hash.update(ix.tobytes());e.to_mesh_clear()
  h[f]=hash.hexdigest()
  if 250<=f<=294:
   w=r.matrix_world@bones['hand.L'].matrix;wrist[f]=np.array(w)
   xyz=[]
   for n in sorted(set((*PADS,*SLEEVE))-set(INDEX)):
    e=o[n].evaluated_get(dg);m=e.to_mesh();xyz.extend(tuple(e.matrix_world@v.co) for v in m.vertices);e.to_mesh_clear()
   palm[f]=np.asarray(xyz)
  if f in (250,254,255,256,287,294):clock[f]=dict(wrist=list(bones['hand.L'].head), blank=[(k,r[k]) for k in CONTROLS if 'oad' in k],open_cup=[(k.name,k.value) for k in o[THUMB].data.shape_keys.key_blocks if 'open' in k.name])
 return dict(fixed=fixed,keys=keys,actions=actions,evals=h,thumb=thumb,clock=clock,ind=ind,wrist=wrist,palm=palm)

a,b,c=[rec(x) for x in inputs]; ed={}
for n,p,q in (('candidate_vs_rounded',a,b),('rounded_vs_v3b',b,c)):
 ed[n]={'diff_fixed':differences(p['fixed'],q['fixed']),'diff_shape':{k:differences(p['keys'].get(k,{}),q['keys'].get(k,{})) for k in differences(p['keys'],q['keys'])},'protected_samples':len(seq),'exterior_samples':sum(exterior(f) for f in seq),'exact_diff_frames':[f for f in seq if p['evals'][f]!=q['evals'][f]],'nonPull_action_diff':[k for k in differences(p['actions'],q['actions']) if k!='Pull']}
for n,p in (('candidate',a),('rounded',b),('v3b',c)):ed[n]={'clock':p['clock'],'thumb':p['thumb']}
ed['wrist_translation_and_0p25_transform_bound_BU']={}
for k,filt in (('splice_and_inside',lambda f:True),('loaded',lambda f:255<=f<=287)):
 vals=[(f,a['wrist'][f],b['wrist'][f]) for f in a['wrist'] if filt(f)]
 ed['wrist_translation_and_0p25_transform_bound_BU'][k]={'translation':max((np.linalg.norm(m[:3,3]-n[:3,3]),f) for f,m,n in vals),'bound':max((np.linalg.norm(m[:3,3]-n[:3,3])+.25*np.linalg.norm(m[:3,:3]-n[:3,:3],ord=2),f) for f,m,n in vals),'non_index_hand_vertex_displacement':max((np.linalg.norm(a['palm'][f]-b['palm'][f],axis=1).max(),f) for f,m,n in vals)}
Path(out).write_text(json.dumps(ed,indent=2,ensure_ascii=False)+'\n')
