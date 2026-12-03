"""Summaries (repo-root invocation). Accepts plain or gzipped probe JSON."""
import gzip,json,math
from pathlib import Path
folder=Path(__file__).parent

def load(name):
 p=folder/(name+'.json')
 if p.exists(): return json.loads(p.read_bytes())
 with gzip.open(str(p)+'.gz','rt') as f:return json.load(f)
S=load('source-data');R=load('runtime-data');D=S['div']
P={'Walk':1.782,'Run':4.2,'Sprint':8.478}
# Absolute envelope band from the accepted source checker. Use contiguous
# near-plane integer keys bracketing each load phase; don't omit subframe sink.
TOL=.003

def lo(a):return min(v[1] for v in a)
def drift(a,b):
 j=min(range(len(a)),key=lambda i:a[i][1]+b[i][1])
 return b[j][2]-a[j][2]
def describe(x):return f'net={sum(x):+.7f} abs_total={sum(map(abs,x)):.7f} max_abs={max(map(abs,x)):.7f}'
def val(i,y):return f'{y[i]:+.7f}@f{1+i/D:.5f}'
def extent(inds,y):return ' .. '.join(val(f(inds,key=y.__getitem__),y) for f in (min,max))
def rng(a):return [[round(min(q[k] for q in a),7),round(max(q[k] for q in a),7)] for k in range(3)]
for key in ['l','f','rest','onlyLoc','onlyFish','map']:
 payload=R[key]
 if key=='f':payload={**payload,'clips':[dict(name=c['name'],count=c['count'],nonJointCount=len(c['nonJoint'])) for c in payload['clips']]}
 print(key,json.dumps(payload))
summary={}
for name,p in P.items():
 print('\n',name,'speed',p)
 src=S['series'][name]; rt=R['clips'][name]; glb=rt['series']; n=len(src)-1
 print('Runtime duration/tracks/unique input times/interpolants/endpoint max:', rt['duration'],rt['tracks'],len(rt['times']),rt['interpolants'],rt['endpointMax'])
 for side in 'LR':
  a0=[r[side] for r in src]; a1=[r[side] for r in glb]; anchor=0 if side=='L' else n//2
  travel=p*n/(24*D); a0+=a0[1:n//2+1]; a1+=[[(x,y,z+travel) for x,y,z in r] for r in a1[1:n//2+1]]
  ys=list(map(lo,a0)); yg=list(map(lo,a1))
  keys=[]
  for i in range(anchor,anchor+n//2+D*3,D):
   if abs(ys[i])>TOL:break
   keys.append(i)
  assert len(keys)>1 and all(abs(yg[i])<TOL for i in keys)
  begin,end=keys[0],keys[-1]; span=list(range(begin,end+1)); between=[i for i in span if i%D]
  print(side,f'key-bracket f{begin/D+1:g}..{end/D+1:g}; dt={(end-begin)/(24*D):.7f}s; root travel={p*(end-begin)/(24*D):.7f}')
  for label,a,y in [('source',a0,ys),('GLB',a1,yg)]:
   added=lambda i:p*i/(24*D) if label=='source' else 0
   leaps=lambda ix:[drift(a[i],a[j])+added(j)-added(i) for i,j in zip(ix,ix[1:])]
   dk=leaps(keys); dd=leaps(span); print(label,'per-frame signed ΔZ:',','.join(f'{x:+.7f}' for x in dk),'  ',describe(dk))
   print(label,'fine same-point increments:',describe(dd))
   print(label,'support envelope',extent(span,y),'between only',extent(between,y),'below/near/above:',sum(y[i]<-TOL for i in span),sum(abs(y[i])<=TOL for i in span),sum(y[i]>TOL for i in span),'of',len(span),'cycle min/max',extent(range(n+1),y))
   print(label,'envelope following last support key:', ' '.join(val(i,y) for i in range(end,end+D+1,D//4)))
  err=lambda i:max(math.dist((x,y,z+p*i/(24*D)),b) for (x,y,z),b in zip(a0[i],a1[i]))
  print('source/export point parity max key/fine', max(err(i) for i in range(0,n+1,D)),max(err(i) for i in span), '(stance)')
 y=rt['legsLowest']; print('any skinned legs/boots vertex Y min/max:',extent(range(n+1),y))
 # Non-overlap of both soles at least above band proxy for an actual airborne pose.
 airborne=[i for i,row in enumerate(glb[:-1]) if all(lo(row[k])>TOL for k in 'LR')]
 print('GLB samples both soles >+band:',len(airborne),'of',n)
C=R['cross'];A=C['sweep'];real=C['realtime'];
for k in C.keys()-{'sweep','realtime'}:
 payload=C[k]
 if k=='reverseInventoryOnly':payload=[dict(name=r['name'],notInMappedJOINTSet=len(r['missing'])) for r in payload]
 print('cross',k,json.dumps(payload))
print('1x sequential',len(real),'time endpoints',real[0]['t'],real[-1]['t'],'max time skew',max(abs(x['t']-x['otherT']) for x in real),'max joint matrix',max(x['diff'] for x in real))
print('dense all common joint matrix max',max(r['allJointMatrixMax'] for r in A))
print('dense eyes forward z from head range',min(min(r['eyeFront']) for r in A),max(max(r['eyeFront']) for r in A))
for b in A[0]['bones']:
 a=[r['bones'][b][0] for r in A];f=[r['bones'][b][1] for r in A];
 print(b,'Loc World XYZ',rng(a),'Minnow World XYZ',rng(f),'trajectory max err',max(map(math.dist,a,f)))
for side in 'LR':
 a=[r['locSoles'][side] for r in A];f=[r['fishSoles'][side] for r in A]
 print(side,'sole World XYZ',rng([v for row in f for v in row]),'max pointwise mismatch',max(math.dist(v,w) for aa,ff in zip(a,f) for v,w in zip(aa,ff)),'envelope error',max(abs(lo(aa)-lo(ff)) for aa,ff in zip(a,f)))
 begin=(0 if side=='L' else 16*D); ix=list(range(begin,begin+17*D+1,D)); length=len(f)-1
 wrap=lambda i: [(x,y,z+(i//length)*P['Walk']*length/(24*D)) for x,y,z in f[i%length]] if i>length else f[i]
 print(side,'cross key signed support drift', describe([drift(wrap(i),wrap(j)) for i,j in zip(ix,ix[1:])]))
K=len(A[0]['towels'][0]);dis=[[math.dist(a,b) for a,b in zip(*r['towels'])] for r in A];ii,jj=max(((i,j) for i in range(len(A)) for j in range(K)),key=lambda ij:dis[ij[0]][ij[1]])
print('Towel world difference max',dis[ii][jj],f'f{1+ii/D:g} vertex {jj}', 'Loc/Minnow points',[r[jj] for r in A[ii]['towels']], 'first-frame max',max(dis[0]))
# Reference perspective estimate (not a rendered-visibility verdict): demo
# away-from-bank camera, no heading lag, landscape height 720, steady +Z.
def dot(a,b):return sum(x*y for x,y in zip(a,b))
def norm(a):return [x/math.sqrt(dot(a,a)) for x in a]
forward=norm([-6,-4.84,-9.7]); right=norm([-forward[2],0,forward[0]])
up=[right[1]*forward[2]-right[2]*forward[1], right[2]*forward[0]-right[0]*forward[2],right[0]*forward[1]-right[1]*forward[0]]
def screen(x,t):
 p=[x[0]-6,x[1]-6.8,x[2]-9.7-t*P['Walk']];k=720/(2*math.tan(math.radians(41/2)))/dot(p,forward)
 return [dot(p,right)*k,dot(p,up)*k]
print('Towel maximum projected separation for stated camera at 720 px height:',max(math.dist(screen(a,r['t']),screen(b,r['t'])) for r in A for a,b in zip(*r['towels'])))
# Compact retained numerical series. Full per-vertex arrays can be regenerated.
series={}
for name,p in P.items():
 series[name]={}
 for k,rows in [('source',S['series'][name]),('GLB',R['clips'][name]['series'])]:
  series[name][k]={}
  for side in 'LR':
   sole=[row[side] for row in rows]
   series[name][k][side]={'envelopeY':[lo(a) for a in sole],'supportProxyDeltaZ':[drift(a,b)+(p/(24*D) if k=='source' else 0) for a,b in zip(sole,sole[1:])]}
 series[name]['GLB']['fullLegsMinY']=R['clips'][name]['legsLowest']
with gzip.open(folder/'series.json.gz','wt') as f:
 json.dump(dict(fps=24,subsamplesPerFrame=D,pace=P,gaits=series,walkCross=[{k:x[k] for k in ['t','bones','allJointMatrixMax','towels','eyeFront']} for x in A],crossChronological=real,inventory={'loc':R['l'],'minnow':R['f'],'jointMap':R['common'],'footMap':R['map']}),f,separators=(',',':'))
