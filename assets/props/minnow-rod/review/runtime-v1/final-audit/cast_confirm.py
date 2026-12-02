"""Confirm Cast off-key extremes with evaluated triangle meshes; sample cork hold."""
import sys,json
from pathlib import Path
from collections import Counter
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[3]/'source/runtime-v1'))
from verify import *
path,out=map(Path,sys.argv[sys.argv.index('--')+1:]); p=Playback(path)
bpy.ops.wm.open_mainfile(filepath=str(SOURCE),load_ui=False); s=select_scene(EQ)
clock=max((r[2].astype(float) for r in p.anims['Cast']),key=len)
extras=(1,7.9375,8.0625,22.875,22.90625,22.9375,22.96875,23.,29.999,30.99999,31.,31.00001,61.)
res={'cork':Counter(),'cast_mismatches':[],'confirm':{},'extra_subframes':list(extras),'asset_sha256':sha(path)}
for f in sorted(set(extras)|{1+t*24 for t in (clock[:-1]+clock[1:])*.5}):
 frame(s,f); dg=bpy.context.evaluated_depsgraph_get(); p.set('Cast',(f-1)/24)
 v=p.verts(CORK); a=tree(source_mesh(s.objects[CORK],dg)); b=tree(v)
 for n in RIGHT:
    a0=bool(a.overlap(tree(source_mesh(s.objects[n],dg)))); b0=bool(b.overlap(tree(p.verts(n))))
    res['cork'][n+' source']+=a0; res['cork'][n+' runtime']+=b0
    if a0!=b0: res['cast_mismatches'].append([f,n,a0,b0])
 res['cork']['poses']+=1
 if f in extras:
    vals={}
    for n in [*PADS,*RIGHT,*CLOTH]:
        va,vb=source_mesh(s.objects[n],dg)[0],p.verts(n)[0]; vals[n]=max(cloud(va,vb),cloud(vb,va))
    m=np.array(C@s.objects[HANG].evaluated_get(dg).matrix_world@C.transposed()); vals['hanging origin BU']=float(np.linalg.norm(m[:3,3]-p.matrix(HANG)[:3,3]))
    vals['gate']=p.local[p.ns[GATE]][2].tolist(); res['confirm'][f]=vals
out.write_text(json.dumps(res,ensure_ascii=False,indent=2)+'\n'); print(res['cork'],res['cast_mismatches'])
