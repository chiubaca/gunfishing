"""Read-only byte/accessor, topology and pose audit of exact exports; output here only."""
import collections as C, hashlib, json, os, struct, subprocess
from pathlib import Path
import bpy
from mathutils.bvhtree import BVHTree
import numpy as np

D=Path(__file__).resolve().parent; R=D.parents[1]
B=R/'boot-flex-01/candidate/angler-boot-flex-01'; N=D.parent/'candidate/angler-boot-flex-02'
SHAS=('b1dc92e7c517ab7912ff7b82d030b15e490790a9ea1e1722933dd98d7703bbf1','94d57a73c5e597dee32ab22df976cfecfbc8fc2e743a51e2f412dae5e13a2447')
TO=np.array([[1,0,0],[0,0,1],[0,-1,0]]) # row-vector GLB -> Blender

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
class G:
 def __init__(self,t,expected):
  self.path=t.with_suffix('.glb'); self.sha=sha(self.path); assert self.sha==expected
  raw=self.path.read_bytes(); magic,version,length,n,kind=struct.unpack_from('<4sIII4s',raw)
  assert (magic,version,length,kind)==(b'glTF',2,len(raw),b'JSON') and n%4==0
  b,k=struct.unpack_from('<I4s',raw,20+n); assert b%4==0 and k==b'BIN\0' and 28+n+b==length
  self.d=json.loads(raw[20:20+n]); self.blob=raw[28+n:]; self.nodes=self.d['nodes']; self.skin=self.d['skins'][0]; self.names=[self.nodes[i]['name'] for i in self.skin['joints']]
  self.a=[self.load(a) for a in self.d['accessors']]
 def load(self,a):
  types={5121:'u1',5123:'<u2',5125:'<u4',5126:'<f4'}; dims={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}
  v=self.d['bufferViews'][a['bufferView']]; dt=np.dtype(types[a['componentType']]); nc=dims[a['type']]; off=a.get('byteOffset',0); start=v.get('byteOffset',0)+off
  assert dt.itemsize*nc*a['count']+off<=v['byteLength'] and start%dt.itemsize==0 and v['buffer']==0 and 'byteStride' not in v and 'sparse' not in a
  return np.frombuffer(self.blob,dt,count=a['count']*nc,offset=start).reshape(-1,nc)
 def mesh_for(self,obj):
  prefix=obj.users_collection[0].name[:2]; keyname={'06':'Shorts and utility belt','07':'Legs and trail boots'}[prefix]
  key=next(n for n in self.nodes if n.get('mesh') is not None and n['name']==keyname); assert key['skin']==0 and not set(key)&{'matrix','rotation','scale','translation'}
  pr,=self.d['meshes'][key['mesh']]['primitives']; at=pr['attributes']; return ([self.a[at[k]] for k in ('POSITION','NORMAL','TEXCOORD_0','JOINTS_0','WEIGHTS_0')],self.a[pr['indices']].reshape(-1,3),pr)

def ordered(t):
 t=tuple(map(int,t)); i=t.index(min(t)); return t[i:]+t[:i]
def collect(stem,g):
 bpy.ops.wm.open_mainfile(filepath=str(stem.with_suffix('.blend')),load_ui=False)
 out={}
 for o in bpy.context.scene.objects:
  if o.type!='MESH' or not o.name.startswith(('Boot upper','Sole','Boot Cuff','Boot collar','Boot • saddle rivet','Turned cream cuff','Sock •','Leg •')): continue
  (p,n,uv,j,w),f,pr=g.mesh_for(o); q=p@TO; xyz=np.array([o.matrix_world@v.co for v in o.data.vertices]); rows=[]
  for v,x in zip(o.data.vertices,xyz):
   near=np.flatnonzero(np.linalg.norm(q-x,axis=1)<2e-6)
   expected={g.names.index(o.vertex_groups[t.group].name):t.weight for t in v.groups if t.weight>1e-7}
   def match(r):
    ws={int(k):float(a) for k,a in zip(j[r],w[r]) if a>1e-7}; return ws.keys()==expected.keys() and all(abs(ws[k]-a)<2e-6 for k,a in expected.items())
   rows.append([r for r in near if match(r)])
  assert all(rows),o.name
  inv={r:i for i,s in enumerate(rows) for r in s}; assert len(inv)==sum(map(len,rows)),o.name
  src=o.data; src.calc_loop_triangles(); sf={ordered(t.vertices):dict(zip(t.vertices,t.loops)) for t in src.loop_triangles}
  export={ordered([inv[r] for r in t]):{inv[r]:int(r) for r in t} for t in f if all(r in inv for r in t)}
  assert export.keys()==sf.keys(),(o.name,len(export),len(sf))
  rr=np.array([s[0] for s in rows]); assert all(all(np.array_equal(a[s],np.repeat(a[[s[0]]],len(s),axis=0)) for a in (p,j,w)) for s in rows)
  uv_err=normal_err=0.
  for face, rs in export.items():
   for v,r in rs.items():
    u,vv=src.uv_layers[0].data[sf[face][v]].uv; normal=np.array(src.corner_normals[sf[face][v]].vector)
    uv_err=max(uv_err,float(np.linalg.norm(uv[r]-[u,1-vv]))); normal_err=max(normal_err,float(np.linalg.norm(n[r]@TO-normal)))
  if o.name.startswith('Boot upper'): assert uv_err<2e-7 and normal_err<1.5e-4
  out[o.name]=dict(p=p[rr],j=j[rr],w=w[rr],f=np.array(list(export)),rows=rows,export=export,n=n,uv=uv,uv_err=uv_err,normal_err=normal_err,xyz=q[rr],pr=pr,source_weight_match_max=2e-6)
 return out

def static(g,h,bb,nn):
 diff={i for i,(a,b) in enumerate(zip(g.d['accessors'],h.d['accessors'],strict=True)) if a!=b}; assert diff==set(range(35,41))
 assert h.blob[:len(g.blob)]==g.blob and {k:v for k,v in g.d.items() if k not in {'accessors','bufferViews','buffers'}}=={k:v for k,v in h.d.items() if k not in {'accessors','bufferViews','buffers'}}
 assert h.d['bufferViews'][:len(g.d['bufferViews'])]==g.d['bufferViews']
 assert all(np.array_equal(g.a[k],h.a[k]) for k in range(len(g.a)) if k not in diff)
 pc,nc,uv,j,w,i=(h.a[k] for k in range(35,41)); i=i.ravel(); assert i.min()==0 and i.max()<len(pc) and len(np.unique(i))==len(pc) and len(i)%3==0
 normal_error=np.max(abs(np.linalg.norm(nc,axis=1)-1)); sum_error=np.max(abs(w.sum(axis=1)-1)); assert np.isfinite(np.c_[pc,nc,uv,w]).all() and normal_error<1e-4 and sum_error<1e-6 and (w>=0).all() and (w<=1).all() and j.max()<len(h.names)
 def extent(p): return [p.min(0).tolist(),p.max(0).tolist()]
 def global_extent(g):
  p=np.concatenate([g.a[pr['attributes']['POSITION']] for m in g.d['meshes'] for pr in m['primitives']]); return extent(p)
 assert extent(pc)==extent(g.a[35]) and global_extent(g)==global_extent(h)
 fa=pc[i.reshape(-1,3)]; areas=np.linalg.norm(np.cross(fa[:,1]-fa[:,0],fa[:,2]-fa[:,0]),axis=1)/2; assert areas.min()>0
 group={}; protected=[]; allowed_old=set(); patch_tri=[set(),set()]; vertices=[]
 for s in 'RL':
  name=next(k for k in bb if k.startswith('Boot upper') and k.endswith(s)); a,b=bb[name],nn[name]; l=len(a['p']); assert np.array_equal(a['p'],b['p'][:l]); assert extent(a['p'])==extent(b['p'])
  ch=np.flatnonzero(np.any(a['w']!=b['w'][:l],axis=1)|np.any(a['j']!=b['j'][:l],axis=1)); rem=a['export'].keys()-b['export'].keys(); add=b['export'].keys()-a['export'].keys(); kept=a['export'].keys()&b['export'].keys()
  changed_support=set.union(*(set(t) for t in rem)); assert set(ch)<=changed_support
  # Reconstruct split parents geometrically, then check that each removed triangle is replaced on its own plane with UV interpolation.
  edges={tuple(sorted((t[i],t[(i+1)%3]))) for t in rem for i in range(3)}; parents={}
  for v in range(l,len(b['p'])):
   hits=[e for e in edges if np.linalg.norm(b['p'][v]-a['p'][list(e)].mean(0))<2e-7]; assert len(hits)==1,(name,v,hits); parents[v]=hits[0]
  owners=C.defaultdict(list); uv_mid=0.; normal_kept=0.; old_uv=0.
  for face in add:
   src=set.union(*(set(parents.get(v,(v,))) for v in face)); candidates=[r for r in rem if src<=set(r)]; assert len(candidates)==1,(name,face,candidates); parent,=candidates; owners[parent].append(face)
   ra,rb=a['export'][parent],b['export'][face]; pa=a['p'][list(parent)]; pb=b['p'][list(face)]; assert np.dot(np.cross(pa[1]-pa[0],pa[2]-pa[0]),np.cross(pb[1]-pb[0],pb[2]-pb[0]))>0
   for v,row in rb.items(): uv_mid=max(uv_mid,float(np.linalg.norm(b['uv'][row]-a['uv'][[ra[t] for t in parents.get(v,(v,))]].mean(0))))
  for face in kept:
   for v, ra in a['export'][face].items():
    rb=b['export'][face][v]; old_uv=max(old_uv,float(np.linalg.norm(a['uv'][ra]-b['uv'][rb]))); normal_kept=max(normal_kept,float(np.linalg.norm(a['n'][ra]-b['n'][rb])))
  assert set(owners)==rem and uv_mid<2e-7 and old_uv<2e-7
  for parent, children in owners.items():
   def area(p,f):
    a,b,c=p[list(f)]; return np.linalg.norm(np.cross(b-a,c-a))
   assert abs(sum(area(b['p'],f) for f in children)/area(a['p'],parent)-1)<1e-5
  toe=set(np.flatnonzero(a['xyz'][:,1]<=-.220)); assert not toe&changed_support and not toe&set(ch)
  toe_faces=[t for t in kept if set(t)&toe]; assert all(all(a['export'][t][v]==b['export'][t][v] and np.array_equal(a['n'][a['export'][t][v]],b['n'][b['export'][t][v]]) for v in t) for t in toe_faces)
  vertices.extend([r for vert in b['rows'] for r in vert]); allowed_old |= {r for vert in a['rows'] for r in vert}
  for q,z in zip((a,b),patch_tri): z.update(ordered([rs[v] for v in f]) for f,rs in q['export'].items())
  group[s]=dict(vertices=[l,len(b['p'])],split_rows=[sum(map(len,a['rows'])),sum(map(len,b['rows']))],triangles=[len(a['f']),len(b['f'])],changed_old_ids=ch.tolist(),retessellated=[len(rem),len(add)],toe_vertices=len(toe),toe_touching_triangles=len(toe_faces),retessellation_region=extent(a['xyz'][sorted(changed_support)]),weight_region=extent(a['xyz'][ch]),bbox=extent(a['p']),max_UV_error_new_vs_parent=uv_mid,max_UV_error_kept=old_uv,max_normal_delta_kept=normal_kept,source_normal_err=b['normal_err'],source_uv_err=b['uv_err'])
  for q in (a,b):
   q['local']=np.any(np.isin(q['f'],list(ch)+list(parents)),axis=1)
  a['parent_edges']=np.array(list(parents.values())); a['changed']=ch
 for k in range(35,40):
  keep=np.setdiff1d(np.arange(len(g.a[k])),list(allowed_old)); assert np.array_equal(g.a[k][keep],h.a[k][keep])
 assert np.array_equal(g.a[35],h.a[35][:len(g.a[35])]); assert set(range(len(g.a[35]),len(h.a[35])))<=set(vertices)
 assert all(C.Counter(ordered(t) for t in q.a[40].reshape(-1,3) if ordered(t) not in p)==C.Counter(ordered(t) for t in g.a[40].reshape(-1,3) if ordered(t) not in patch_tri[0]) for q,p in [(h,patch_tri[1])]);
 for k in bb:
  if not k.startswith('Boot upper'):
   a,b=bb[k],nn[k]; assert np.array_equal(a['p'],b['p']) and np.array_equal(a['j'],b['j']) and np.array_equal(a['w'],b['w']) and a['export']==b['export'],k; protected.append(k)
 return dict(hashes=[g.sha,h.sha],exact_BIN_prefix=len(g.blob),changed_accessors=sorted(diff),glb_lower_mesh_indices=[int(i.min()),int(i.max())],vertices_B_N=[len(g.a[35]),len(pc)],triangles_B_N=[len(g.a[40])//3,len(i)//3],changed_primitive_bbox=extent(pc),global_raw_Yup_bbox=global_extent(h),normal_unit_error=float(normal_error),weight_sum_error=float(sum_error),min_triangle_area=float(areas.min()),uv_range=extent(uv),joint_index_range=[int(j.min()),int(j.max())],checked_protected_parts=protected,clips=[(a['name'],len(a['channels']),len(a['samplers'])) for a in g.d['animations']],per_side=group)

def sampled(g,h):
 rows=[]; names=[]
 def add(label,times,w):
  rows.append(dict(model='locomotion',tick=len(rows),clipTimes=times,weights=w,movingWeight=1,rest=dict(clip='Idle',time=0))); names.append(label)
 for clip,count,sub,k in [('Sprint',12,32,2),('Run',16,16,1),('Walk',32,4,0)]:
  for i in range(count*sub):
   add((clip,1+i/sub),[i/(sub*24) if h==k else 0 for h in range(3)],[int(h==k) for h in range(3)])
 for w in (.25,.5,.75,.9):
  for ph in np.arange(96)/96:
   add(('WalkRun',w,float(ph)),[float(ph)*32/24,float(ph)*16/24,0],[1-w,w,0])
 for w in (.25,.5,.75):
  for ph in np.arange(96)/96:
   add(('RunSprint',w,float(ph)),[0,float(ph)*16/24,float(ph)*12/24],[0,1-w,w])
 for line in (R/'rough-01/gameplay/candidate-samples.jsonl').read_text().splitlines():
  row=json.loads(line)
  if row['model']=='locomotion' and row['tick'] in {*range(314,321),519,*range(606,611),628,676,686,746,747,748,758}:
   names.append(('Riverside',row['tick'])); rows.append(dict(row,tick=len(rows)))
 inp=D/'samples.jsonl'; inp.write_text('\n'.join(map(json.dumps,rows)))
 node=Path.home()/'.nvm/versions/node/v22.21.1/bin/node'; replay=R/'rough-02/boot-diagnosis/replay-pose.mjs'; packs=[]
 for q in (g,h):
  out=subprocess.check_output([node,replay,q.path,inp]); m=np.frombuffer(out,np.float64).reshape(len(rows),len(g.names),4,4).transpose(0,1,3,2); assert np.isfinite(m).all(); packs.append(m)
 assert np.array_equal(*packs)
 return names,packs[0]

def skin(q,M): return np.einsum('vi,vkji,vk->vj',np.c_[q['p'],np.ones(len(q['p']))],M[q['j']],q['w'])[:,:3]
def tri_vec(p,f):
 q=p[f]; return np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0])
def prep(q):
 f=q['f']; e=np.unique(np.sort(np.concatenate([f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]]),axis=1),axis=0); q['e']=e
 q['rest_len']=np.linalg.norm(q['xyz'][e[:,0]]-q['xyz'][e[:,1]],axis=1); assert q['rest_len'].min()>0
 q['rest_cross']=tri_vec(q['xyz'],f); q['rest_area']=np.linalg.norm(q['rest_cross'],axis=1)
 q['rest_dir']=q['rest_cross']/q['rest_area'][:,None]
 q['local_e']=np.any(np.isin(e,list(set(f[q['local']].ravel()))),axis=1)
 assert np.count_nonzero(np.all(e==[214,215],axis=1))==1; q['land_edge']=np.flatnonzero(np.all(e==[214,215],axis=1))[0]
 return q

def bvh(p,f): return BVHTree.FromPolygons(p,f,all_triangles=True,epsilon=0.)
def stats(q,p,M,J):
 f,e=q['f'],q['e']; t=bvh(p,f); pairs=sorted({tuple(sorted((i,j))) for i,j in t.overlap(t) if not set(f[i])&set(f[j])})
 er=np.linalg.norm(p[e[:,0]]-p[e[:,1]],axis=1)/q['rest_len']; areaV=tri_vec(p,f)/q['rest_area'][:,None]; ar=np.linalg.norm(areaV,axis=1)
 m0,m1=M[J,:3,:3]@TO; w=np.sum(q['w']*(q['j']==J[1]),axis=1)[f].mean(1)
 u,_,vt=np.linalg.svd(m0+w[:,None,None]*(m1-m0)); nor=np.einsum('tij,tj->ti',u@vt,q['rest_dir']); sign=np.sum(nor*areaV,axis=1)
 loc=q['local']; local=np.flatnonzero(loc); eloc=np.flatnonzero(q['local_e']); eide=eloc[er[eloc].argmin()]; eidx=eloc[er[eloc].argmax()]; aid=local[ar[local].argmin()]; z=q['land_edge']
 result=dict(pairs=pairs,local_min_edge=float(er[eide]),local_min_edge_id=e[eide].tolist(),local_max_edge=float(er[eidx]),local_max_edge_id=e[eidx].tolist(),local_min_area=float(ar[aid]),local_min_area_id=f[aid].tolist(),local_min_signed=float(sign[loc].min()),nonpositive_local=int((sign[loc]<=0).sum()),edge_214_215=float(er[z]),edge_214_215_u=float(er[z]*q['rest_len'][z]))
 return result,t

def nearest(T,points): return np.array([T.find_nearest(c)[3] for c in points]);
def side_keys(s,parts):
 def key(prefix,suf): return next(n for n in parts if n.startswith(prefix) and n.endswith(suf))
 suffix='.001' if s=='L' else ''
 def numbered(prefix): return next(n for n in parts if n.startswith(prefix) and (n.endswith('.001') if s=='L' else not n.endswith('.001')))
 return dict(upper=key('Boot upper',s),sole=key('Sole',s),cuff=key('Boot Cuff',s),split=numbered('Boot collar • centre split'),keeper=numbered('Boot collar • keeper'),roll=numbered('Turned cream cuff'),sock=numbered('Sock •'),skin=numbered('Leg •'))
def sweep(g,h,bb,nn):
 names,mat=sampled(g,h); data={}; details={}
 for s in 'RL':
  keys=side_keys(s,bb); J=[g.names.index(q+'.'+s) for q in ('foot','shin')]; a,b=[prep(z[keys['upper']]) for z in (bb,nn)]; trees0={k:bvh(bb[n]['xyz'],bb[n]['f']) for k,n in keys.items()}
  candidates=np.flatnonzero((a['xyz'][:,1]>.30)&(a['xyz'][:,2]<.39)); heel_ids=candidates[nearest(trees0['sole'],a['xyz'][candidates])<.045]; assert len(heel_ids)>0
  result=[]
  for label,m in zip(names,mat):
   p,q=skin(a,m),skin(b,m); A,T0=stats(a,p,m,J); B,T1=stats(b,q,m,J)
   stable={k:skin(bb[n],m) for k,n in keys.items() if k!='upper'}; trees={k:bvh(stable[k],bb[keys[k]]['f']) for k in ('sole','cuff','roll','sock','skin')}
   shared=stable['cuff'][72:96]; cuff0,cuff1=[nearest(t,shared) for t in (T0,T1)]; heel0,heel1=[nearest(trees['sole'],points[heel_ids]) for points in (p,q)]
   cloth={k:[len(trees[k].overlap(t)) for t in (T0,T1)] for k in ('roll','sock','skin')}
   # Trim and collar deform identically; also compare trim nearest distance to entire (cuff OR upper) boot shell.
   trim=np.r_[stable['split'],stable['keeper']]; ct=nearest(trees['cuff'],trim); trim0,trim1=[np.minimum(nearest(t,trim),ct) for t in (T0,T1)]
   d=np.linalg.norm(p-q[:len(p)],axis=1); mids=np.linalg.norm(q[len(p):]-p[a['parent_edges']].mean(1),axis=1)
   vals=dict(pose=label,B=A,N=B,max_upper_move=float(d.max()),max_upper_move_vertex=int(d.argmax()),max_midpoint_vs_B=float(mids.max()),cuff_max_dist=[float(cuff0.max()),float(cuff1.max())],cuff_worst_dist_increase=float((cuff1-cuff0).max()),heel_max_dist=[float(heel0.max()),float(heel1.max())],heel_worst_dist_increase=float((heel1-heel0).max()),trim_max_dist=[float(trim0.max()),float(trim1.max())],trim_worst_dist_increase=float((trim1-trim0).max()),upper_cross_pairs=cloth)
   result.append(vals)
   if (label[0]=='Sprint' and abs(label[1]-(4 if s=='R' else 10))<=.0625) or (label[0]=='Run' and label[1]==(3 if s=='R' else 11)):
    foot=m[J[0]].copy(); inv=np.linalg.inv(foot)
    def footspace(y): return (np.c_[y,np.ones(len(y))]@inv.T)[:,:3]@TO
    vals['same_material_212_to_218_footframe']=[footspace(z[212:219]).tolist() for z in (p,q)]
  details[s]=result
  data[s]={'heel_probe_vertices':heel_ids.tolist(),'by_group':{}}
  for k in dict.fromkeys(n[0] for n in names):
   v=[r for r in result if r['pose'][0]==k]; report=dict(count=len(v),crossing_samples=[sum(bool(r[z]['pairs']) for r in v) for z in ('B','N')],nonpositive_local_samples=[sum(bool(r[z]['nonpositive_local']) for r in v) for z in ('B','N')]);
   for field,fn in [('local_min_edge',min),('local_max_edge',max),('local_min_area',min),('local_min_signed',min)]:
    report[field]=[(r['pose'],r[z][field]) for z in ('B','N') for r in [fn(v,key=lambda r:r[z][field])]]
   for field in ('max_upper_move','cuff_worst_dist_increase','heel_worst_dist_increase','trim_worst_dist_increase'):
    r=max(v,key=lambda r:r[field]); report[field]=[r['pose'],r[field]]
   report['upper_more_intersections_samples']={k:sum(r['upper_cross_pairs'][k][1]>r['upper_cross_pairs'][k][0] for r in v) for k in ('roll','sock','skin')}
   data[s]['by_group'][k]=report
  data[s]['selected']=[r for r in result if 'same_material_212_to_218_footframe' in r or r['pose'][0]=='Riverside']
 return dict(sampler='Existing read-only Three GLTFLoader/AnimationMixer pose reader; independently decoded and skinned accessors',exact_equal_pose_matrices=[len(names),len(g.names)],sides=data),details

def run():
 g,h=[G(stem,sh) for stem,sh in zip((B,N),SHAS)]; print('hashed',g.sha,h.sha,flush=True)
 bb,nn=collect(B,g),collect(N,h); print('mapped',sorted(bb),flush=True)
 stat=static(g,h,bb,nn); stat['blend_hashes']=[sha(t.with_suffix('.blend')) for t in (B,N)]; print('static PASS',flush=True)
 (D/'integrity.json').write_text(json.dumps(stat,indent=2)+'\n')
 poses,rows=sweep(g,h,bb,nn); (D/'pose-summary.json').write_text(json.dumps(poses,indent=2)+'\n'); (D/'pose-detail.jsonl').write_text('\n'.join(json.dumps(dict(side=s,**r)) for s,v in rows.items() for r in v)+'\n'); print('pose audit completed',len(rows['R']),flush=True)
 bpy.ops.wm.read_factory_settings(use_empty=True); print('Blender import',bpy.ops.import_scene.gltf(filepath=str(h.path)),flush=True)
 print('imported objects',len(bpy.data.objects),'meshes',len(bpy.data.meshes),'armatures',len(bpy.data.armatures),'materials',[(m.name,m.use_nodes) for m in bpy.data.materials],'images',[(i.name,tuple(i.size)) for i in bpy.data.images],flush=True)
run()
