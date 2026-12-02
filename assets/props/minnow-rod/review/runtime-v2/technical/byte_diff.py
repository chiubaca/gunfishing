"""Compare binary static prefix and decoded animation clocks of the v1/v2 equipped pair."""
import copy, hashlib, json, sys
from pathlib import Path
import numpy as np
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[3]/'source/runtime-v1'))
from glb import GLB

def h(b): return hashlib.sha256(b).hexdigest()
def clock(g,a):
 d=g.doc
 return {(d['nodes'][c['target']['node']]['name'],c['target']['path']):(g.array(s['input']).ravel(),g.array(s['output']).reshape(len(g.array(s['input'])), -1),s['interpolation']) for c in a['channels'] for s in (a['samplers'][c['sampler']],)}
def split(g):
 d=copy.deepcopy(g.doc); anim=d.pop('animations'); inds={s[k] for a in anim for s in a['samplers'] for k in ('input','output')}; i=min(inds)
 assert inds==set(range(i,len(d['accessors'])))
 acc=d['accessors'][i:]; del d['accessors'][i:]
 views={a['bufferView'] for a in acc}; v=min(views); assert views==set(range(v,len(d['bufferViews'])))
 offset=d['bufferViews'][v]['byteOffset']; del d['bufferViews'][v:]; d['buffers'][0]['byteLength']=offset
 return d,anim,offset
p,q=map(GLB,sys.argv[1:]); a,pa,i=split(p); b,qa,j=split(q); assert i==j and p.bin[:i]==q.bin[:j]
mat=[x for x in a['materials'] if 'KHR_materials_unlit' in x.get('extensions',{})]; assert len(mat)==1
old=mat[0]['extensions'].pop('KHR_materials_specular'); assert a==b, [k for k in a if a[k]!=b.get(k)]
res=dict(static_bin_prefix_bytes=i,static_bin_sha256=h(p.bin[:i]),static_json_equal_after_removing_v1_unlit_material_specular=old, binary_blob_sizes=[len(p.bin),len(q.bin)],animations={})
for x,y in zip(pa,qa,strict=True):
 assert x['name']==y['name'] and x['extras']==y['extras']; name=x['name']; pc,qc=clock(p,x),clock(q,y); assert pc.keys()==qc.keys(); row=dict(extras=x['extras'],channels=len(pc)); delta={}; spans=[]; gate=None
 for k,(t,v,it) in pc.items():
  tt,vv,jt=qc[k]; assert it==jt and tt[0]==0 and np.all(np.diff(tt)>0) and float(tt[-1])==float(t[-1]); assert np.isfinite(vv).all()
  if k[1]=='scale':
   assert it=='STEP' and t.tobytes()==tt.tobytes() and v.tobytes()==vv.tobytes(); gate=dict(node=k[0],times=tt.tolist(),scale=vv.tolist());
  if name=='Reel': assert t.tobytes()==tt.tobytes() and v.tobytes()==vv.tobytes()
  loc=np.searchsorted(tt,t); assert np.all(loc<len(tt)); at=tt[loc]==t; assert at.all()
  diff=abs(v-vv[loc]); z=float(diff.max()); delta[k[1]]=max(delta.get(k[1],0),z); spans.append((len(t),len(tt)))
  assert z < 2e-6,(name,k,z)
 row.update(duration=float(tt[-1]),max_key_counts=[max(x) for x in zip(*spans)],v1_keys_present_in_v2=True,shared_key_max_abs_component_delta=delta,gate=gate,reel_channels_byte_equal=name=='Reel')
 res['animations'][name]=row
print(json.dumps(res,ensure_ascii=False,indent=2))
