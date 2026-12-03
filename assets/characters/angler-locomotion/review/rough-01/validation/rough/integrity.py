"""Independent GLB byte and channel integrity (does not import worker acceptance code)."""
import json,struct,hashlib
from pathlib import Path
import numpy as np
R=Path(__file__).resolve().parent
asset=R.parents[3]; target=R.parents[1]/'candidate/angler-locomotion-rough.glb';control=asset/'export/angler-locomotion.glb'
assert hashlib.sha256(target.read_bytes()).hexdigest()=='9485979dc7ff4356b282561756d71e045f4bf55fa4a78fa3861788c9980c083b'
class Glb:
 def __init__(self,p):
  blob=p.read_bytes(); magic,ver,total=struct.unpack_from('<4sII',blob); assert (magic,ver,total)==(b'glTF',2,len(blob))
  n,kind=struct.unpack_from('<I4s',blob,12); assert kind==b'JSON'
  self.j=j=json.loads(blob[20:20+n]); sz,k=struct.unpack_from('<I4s',blob,20+n); self.bin=blob[28+n:]; assert k==b'BIN\0' and sz==len(self.bin) and 0<=sz-j['buffers'][0]['byteLength']<=3
  assert len(j['buffers'])==1 and all(v.get('buffer',0)==0 and v.get('byteOffset',0)+v['byteLength']<=j['buffers'][0]['byteLength'] for v in j['bufferViews'])
 def read(self,i):
  a=self.j['accessors'][i];v=self.j['bufferViews'][a['bufferView']]; width={'SCALAR':1,'VEC3':3,'VEC4':4}[a['type']]; assert a['componentType']==5126 and not a.get('sparse') and 'byteStride' not in v
  assert a.get('byteOffset',0)+a['count']*width*4<=v['byteLength']
  x=np.frombuffer(self.bin,'<f4',a['count']*width,v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,width); assert np.all(np.isfinite(x));return x
 def tracks(self):
  j=self.j;joints=set(j['skins'][0]['joints']); assert len(joints)==31
  out={}
  for take in j['animations']:
   name=take['name']; out[name]={}; assert len(take['channels'])==93
   for ch in take['channels']:
    no,path=(ch['target'][x] for x in ('node','path'));s=take['samplers'][ch['sampler']]; key=(j['nodes'][no]['name'],path); assert no in joints and key not in out[name]
    t=self.read(s['input']).ravel(); x=self.read(s['output']); mode=s.get('interpolation','LINEAR'); assert len(t)==len(x) and t[0]==0 and np.all(np.diff(t)>0) and mode in ('LINEAR','STEP')
    assert x.shape[1]==(4 if path=='rotation' else 3)
    out[name][key]=(t,x,mode)
   assert set(out[name])=={(j['nodes'][n]['name'],p) for n in joints for p in ('translation','rotation','scale')}
  return out
C,Q=Glb(control),Glb(target);a,z=C.j,Q.j
assert a.keys()==z.keys(); fields=[]
for k in sorted(a):
 if k in ('buffers','animations','bufferViews','accessors'):continue
 assert a[k]==z[k],k; fields.append(k)
for k in ('bufferViews','accessors'):assert a[k]==z[k][:len(a[k])]; print(k,'original/preserved',len(a[k]),'rough',len(z[k]))
assert Q.bin[:len(C.bin)]==C.bin; print('matching non-animation JSON fields:',fields,'; matching original binary prefix bytes:',len(C.bin),'; rough bytes:',len(Q.bin))
print('images/materials/skins/mesh nodes:',len(z['images']),len(z['materials']),len(z['skins']),sum('mesh' in n for n in z['nodes']))
c,q=C.tracks(),Q.tracks(); lengths={'Idle':72,'Walk':32,'Run':16,'Sprint':12}; assert q.keys()==lengths.keys()
for name,tt in q.items():
 changes=[]; endpoint=0; leg_keys=0; swing=0; bad_norm=0
 for (bone,path),(t,values,mode) in tt.items():
  assert abs(t[-1]-lengths[name]/24)<1e-6
  e=np.max(np.abs(values[-1]-values[0])); e=min(e,np.max(np.abs(values[-1]+values[0]))) if path=='rotation' else e;endpoint=max(endpoint,e)
  if path=='rotation':bad_norm=max(bad_norm,max(abs(np.linalg.norm(values,axis=1)-1)))
  if name not in c:continue
  ct,cv,cm=c[name][bone,path]
  if cm==mode and np.array_equal(ct,t) and np.array_equal(cv,values):continue
  changes.append(bone+'.'+path)
  assert path=='rotation'
  if bone.startswith(('upper_arm.','forearm.','hand.')):continue
  assert name!='Walk' and bone.startswith(('thigh.','shin.','foot.')) and cm==mode=='LINEAR'
  end=5 if name=='Run' else 4; off=lengths[name]//2 if bone.endswith('.R') else 0
  idx=np.searchsorted(t,ct); assert np.array_equal(t[idx],ct)
  assert np.all(np.any(np.stack([np.all(values[idx]==cv,axis=1),np.all(values[idx]==-cv,axis=1)]),axis=0)); leg_keys+=len(ct)
  new=np.setdiff1d(t,ct);assert np.all((new>off/24)&(new<(off+end-1)/24));swing+=len(new)
 assert endpoint<1e-5 and bad_norm<1e-5
 print(name,'channels',len(tt),'duration',float(t[-1]),'max endpoint abs component',float(endpoint),'max quaternion norm residual',float(bad_norm),'unique timestamps',len(np.unique(np.concatenate([v[0] for v in tt.values()]))),'unchanged whole-frame leg keys',leg_keys,'added strict-interior leg times',swing,'changed tracks',changes)
