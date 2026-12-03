"""Independent source and Three.js surface calculations at 32 steps per 24-fps frame."""
from pathlib import Path
import gzip,json,numpy as np
R=Path(__file__).parent
D=32; BAND=.003; P={'Idle':0,'Walk':1.782,'Run':4.2,'Sprint':8.478}
W={'Walk':((1,18),(17,34)),'Run':((1,5),(9,13)),'Sprint':((1,4),(7,10))}
F={k:tuple((i-1)*D for side in v for i in side) for k,v in W.items()}
B=json.loads((R/'runtime-data.json').read_bytes()); J=[json.loads((R/f'source-{l}.json').read_bytes()) for l in ['control','rough']]; S=[np.load(R/f'source-{l}.npz') for l in ['control','rough']]
traces={}; summary={}
for i,k in enumerate(J[0]['static']):
 assert J[0]['static'][k]==J[1]['static'][k],k
 print('Source unchanged',k, len(J[0]['static'][k]) if isinstance(J[0]['static'][k],dict) else 'match')
for n in P:
 q=J[1]['actions'][n];a=J[0]['actions'].get(n)
 print('Source',n,q['frames'],'cyclic',q['cyclic'],'fcurves',len(q['fcs']))
 if a:
  assert a['frames']==q['frames'] and a['fcs'].keys()==q['fcs'].keys()
  print('  changed curve counts by bone/channel:',{p:sum(1 for k in a['fcs'] if k.startswith(p+':') and a['fcs'][k]!=q['fcs'][k]) for p in sorted({k.rsplit(':',1)[0] for k in a['fcs'] if a['fcs'][k]!=q['fcs'][k]})})
for label in B:
 print('Browser loaded',label,B[label]['info'])
 for name,c in B[label]['clips'].items():
  print('Browser',name,'duration',c['duration'],'resolved',c['runtimeBindings'],'chronological 60Hz samples',c['chronologicalSamples'],'sampled component end delta',c['endpointMax'])
  assert c['runtimeBindings']==93 and c['endpointMax']<1e-5

def point_max(a,b):return float(np.max(np.linalg.norm(a-b,axis=-1)))
def low(a):return a[...,1].min(axis=-1)
def get_arrays(name,side,idx):
 label=['control','rough'][idx]; c=B[label]['clips'][name];p=P[name];a=np.array(c['data'][side]);s=S[idx][name][:,'LR'.index(side)].copy();num=len(a);N=num-1
 extra=np.zeros((num,1,3));extra[:,0,2]=p*np.arange(num)/(24*D);s+=extra
 period=np.array([0,0,p*N/(24*D)])
 if name=='Walk' and side=='R':
  a=np.concatenate((a,a[1:D+1]+period),axis=0);s=np.concatenate((s,s[1:D+1]+period),axis=0)
 return a,s,c,N

def drift(a,d):
 before,after=a[:-d:d],a[d::d];i=np.argmin(before[...,1]+after[...,1],axis=1);r=np.arange(len(i));return after[r,i,2]-before[r,i,2]
def stats(a): return [float(abs(a).max()),float(a.sum()),float(abs(a).sum())]
for name in P:
 for j,side in enumerate('LR'):
  book={};prev=None
  for idx,label in enumerate(('control','rough')):
   if name not in B[label]['clips']:continue
   geom,source,clip,N=get_arrays(name,side,idx)
   if name=='Idle':
    for code,pos in [('source',source),('GLB',geom)]:
     mi=low(pos);movement=point_max(pos,pos[0]); assert len(pos)==2305 and movement<1e-6 and abs(mi).max()<1e-6
     print(name,side,code,'samples',len(pos),'Y',float(mi.min()),float(mi.max()),'point motion',movement)
    continue
   r=np.arange(F[name][j*2],F[name][j*2+1]+1); tr={};book[label]={}
   for n,a in [('source',source),('GLB',geom)]:
    s=a[r];mi=low(s); k=drift(s,D); d=drift(s,1); env=(float(mi.min()),1+r[mi.argmin()]/D,float(mi.max()),1+r[mi.argmax()]/D); count=int((abs(mi)<=BAND).sum()); vals=dict(Y=env,band=[count,len(mi)],key=stats(k),fine=stats(d));book[label][n]=vals
    print(name,side,label,n,'window',W[name][j],json.dumps(vals),'key dZ',np.array2string(k,precision=9));tr[n]=dict(Y=mi.tolist(),dZ=d.tolist(),keyDZ=k.tolist())
   traces[f'{name}-{side}-{label}']=tr
   lowGlb=low(geom[r]);print(name,side,label,'source→GLB maximum sole point difference: whole-frame',point_max(geom[:N+1:D],source[:N+1:D]),'within stance at 768Hz',point_max(geom[r],source[r]))
   print(name,side,label,'GLB anchor Y', {f:float(lowGlb[round((f-W[name][j][0])*D)]) for f in ([W[name][j][0]+.5]+([W[name][j][0]+1.25] if name=='Sprint' else []))})
   if prev:
    oldgeom,oldsource=prev;out=np.setdiff1d(np.arange(N+1),r[1:-1]); diffall=point_max(oldgeom,geom); dsall=point_max(oldsource,source);diffout=point_max(oldgeom[out],geom[out]);keypar=point_max(oldgeom[::D],geom[::D]); print(name,side,'control→rough runtime/source all-sample point delta',diffall,dsall,'GLB diff outside strict support, same whole-frame timeline',diffout,keypar)
    if name=='Walk':assert diffall==0 and dsall<1e-5
    else:
     assert diffout<1e-5 and keypar<1e-5
     before,after=[book[k]['GLB'] for k in ('control','rough')]; assert after['band'][0]==after['band'][1] and abs(after['key'][0]-before['key'][0])<2e-6 and after['fine'][2]<before['fine'][2]
     print(name,side,'runtime fine abs drop %',100*(1-after['fine'][2]/before['fine'][2]),'floor extrema after independently from dZ',after['Y'])
   prev=geom,source
  summary[name+'-'+side]=book
for l,b in B.items():
 for n,c in b['clips'].items():
  a=[np.array(c['data'][k]) for k in 'LR'];y=np.minimum(*[low(g) for g in a]);v=np.array(c['anyLegFloor']);i=v.argmin();print(l,n,'full legs floor min',v[i],'lowest mapped sole at that sample',y[i],'frame',1+i/D,'both above band, excl duplicate endpoint',int(np.sum(np.all([low(g[:-1])>BAND for g in a],axis=0))), '/',len(y)-1)
with gzip.open(R/'series.json.gz','wt') as f:json.dump(dict(summary=summary,traces=traces),f,separators=(',',':'))
# Seam is tested in the moving reference frame: remove exactly one cycle of root travel.
for name in P:
 for k in 'LR':
  for label in ('control','rough'):
   c=B[label]['clips'].get(name)
   if c is None:continue
   a=np.array(c['data'][k]); travel=np.array([0,0,P[name]*c['duration']]); dL=(a[-1]-a[-2])*24*D;dR=(a[1]-a[0])*24*D
   e=point_max(a[0],a[-1]-travel);assert e<1e-5
   print(name,k,label,'sole seam position err',e,'max one-sided velocity difference (unit/s, at ~1.302ms, diagnostic)',point_max(dR,dL))
   if name not in ('Run','Sprint'):continue
   keyEnd=W[name]['LR'.index(k)][1]; p=(keyEnd-1)*D; yy=low(a[p:p+D+1]); i=yy.argmin()
   print(name,k,label,'post-support first frame sole Y min',float(yy[i]),'at frame',keyEnd+i/D,'sampled count below -.003',int((yy < -BAND).sum()))
worker=json.loads((R.parents[1]/'candidate/measurements.json').read_bytes())
assert worker['sha256']=='9485979dc7ff4356b282561756d71e045f4bf55fa4a78fa3861788c9980c083b'
for n in ('Walk','Run','Sprint'):
 for k in 'LR':
  a=summary[n+'-'+k]['rough']['GLB'];g=worker['rough_sole'][n][k]
  print('same hash, Three/browser vs staged worker probe',n,k,'floor mins',a['Y'][0],g['min'],'fine totals',a['fine'][2],g['fine_sum'])
