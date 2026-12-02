"""Independent scene/attribute inventory on the exact frozen GLBs."""
import io,sys,json,hashlib
from pathlib import Path
from collections import Counter
from PIL import Image
import numpy as np
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[3]/'source/runtime-v1'))
from glb import GLB
out={}
for path in sys.argv[1:]:
 g=GLB(path); d=g.doc; nodes=d['nodes']; par={}; seen=set(); roots=d['scenes'][d['scene']]['nodes']; mats=d['materials']
 def visit(i):
  assert i not in seen
  seen.add(i)
  for j in nodes[i].get('children',[]): par[j]=i; visit(j)
 for i in roots: visit(i)
 assert seen==set(range(len(nodes))) and len(d['scenes'])==1
 assert not d.get('cameras') and not d.get('extensions',{}).get('KHR_lights_punctual')
 assert not any(n in d.get('name','').lower() for d in nodes for n in ('ground','camera','landing net'))
 assert len(d['buffers'])==1 and 'uri' not in d['buffers'][0]
 def chain(i):
  return (chain(par[i]) if i in par else [])+[nodes[i]['name']]
 rods={}; weights=Counter(); materials=Counter(); tr=Counter(); morph=Counter(); err=0.; minw=1.; maxw=0.; images=[]; ts=[]
 for i,n in enumerate(nodes):
  if 'mesh' not in n: continue
  ps=d['meshes'][n['mesh']]['primitives']; assert len(ps)==1
  p=ps[0]; a=p['attributes']; f=g.array(p['indices']).ravel(); v=g.array(a['POSITION']); assert p.get('mode',4)==4 and len(f)%3==0 and f.min()>=0 and f.max()<len(v)
  m=mats[p['material']]; rod=m['name'].startswith('Minnow v1 |'); materials[m['name']]+=1; tr['rod' if rod else 'Angler']+=len(f)//3
  assert np.linalg.norm(np.cross(v[f[1::3]]-v[f[::3]],v[f[2::3]]-v[f[::3]]),axis=1).min()>0 or not rod
  if rod: rods[n['name']]=dict(triangles=len(f)//3, chain=chain(i)); assert 'skin' not in n
  if 'baseColorTexture' in m['pbrMetallicRoughness']:
   uv=g.array(a['TEXCOORD_0']); assert np.isfinite(uv).all() and len(uv)==len(v)
   if rod: assert uv.min()>=0 and uv.max()<=1
  if tg:=p.get('targets'):
   morph['mesh_nodes']+=1; morph['targets']+=len(tg)
   for target in tg: morph['with_normal']+=('NORMAL' in target)
  if 'skin' in n:
   k=len(d['skins'][n['skin']]['joints']); groups=sorted(int(s[8:]) for s in a if s.startswith('WEIGHTS_'))
   assert groups==list(range(len(groups))) and groups
   j=np.hstack([g.array(a[f'JOINTS_{s}']) for s in groups]); w=np.hstack([g.array(a[f'WEIGHTS_{s}']) for s in groups]); assert j.shape==w.shape and len(w)==len(v) and j.max()<k and j.min()>=0
   for row,jrow in zip(w,j): assert len(set(jrow[row>0]))==np.count_nonzero(row)
   err=max(err,float(abs(w.sum(axis=1)-1).max())); minw=min(minw,float(w.min()));maxw=max(maxw,float(w.max())); weights.update(Counter(map(int,(w>0).sum(axis=1))))
 assert 1200<=tr['rod']<=2000 and len(rods)==39 and err<2e-6 and minw>=0 and maxw<=1
 for im in d['images']:
  assert 'uri' not in im and im['mimeType']=='image/png'; blob=g.view(im['bufferView']); img=Image.open(io.BytesIO(blob)).convert('RGBA'); alpha=img.getchannel('A').getextrema()
  assert alpha==(255,255)
  images.append(dict(name=im['name'],sha256=hashlib.sha256(blob).hexdigest(),size=img.size,alpha_range=alpha))
 for a in d.get('animations',[]): ts.append(dict(name=a['name'],channels=len(a['channels']),sampler_key_counts=Counter(d['accessors'][s['input']]['count'] for s in a['samplers'])))
 forbidden=[m['name'] for m in d['materials'] if {'KHR_materials_unlit','KHR_materials_specular'}<=set(m.get('extensions',{}))]
 out[path]=dict(nodes=len(nodes),scenes=len(d['scenes']),roots=[nodes[i]['name'] for i in roots],triangles=tr,material_mesh_counts=materials,morphs=morph,animations=ts,influence_histogram=weights,max_weight_sum_error=err,weights_range=[minw,maxw] if weights else None,skins=[len(s['joints']) for s in d.get('skins',[])],rod=rods,images=images,forbidden_extension_pair=forbidden)
print(json.dumps(out,ensure_ascii=False,indent=2))
sys.exit(2 if any(x['forbidden_extension_pair'] for x in out.values()) else 0)
