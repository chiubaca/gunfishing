"""Blender 4.5: blender -b -P tools/build_angler_v3.py -- /path/to/reference.jpg
Construct full-volume quad-lofted costume, character and hair; bake multiview paint."""
import bpy as b, math, os, sys, json, tempfile, subprocess
from mathutils import Vector,Matrix
from math import sin,cos,pi,sqrt
from pathlib import Path
root=Path(__file__).resolve().parents[1];archive=root/'assets/characters/archive';out=archive/'angler-v3'
for folder in ('source','export','review'):(out/folder).mkdir(parents=True,exist_ok=True)
ref=Path(sys.argv[sys.argv.index('--')+1]).resolve()
b.ops.wm.open_mainfile(filepath=str(archive/'angler-v2/source/angler-v2.blend'))
s=b.context.scene;rig=b.data.objects['Angler | skeleton'];eq=b.data.collections['08 • Detachable equipment']
for c in list(b.data.collections):
 if c.name[:2] in ('01','02','03','04','05','06','07'):
  for o in list(c.objects):b.data.objects.remove(o,do_unlink=True)
  b.data.collections.remove(c)
def group(n):
 global col
 col=b.data.collections.new(n);s.collection.children.link(col)
def parse(st):
 if not isinstance(st,str):return st
 return [tuple(map(float,v.split(','))) for v in st.split()]
def reflect(poly,k,c=221):return [(c+k*(x-c),z) for x,z in parse(poly)]
specs={};faces=[];face_refs=[];hero=[];W=4096;cursor=[0,0,0];groups={}
def spec(n,F,B,S,bt=(-1,1538,1,0),ft=(1,0,1,0),st=(1,0,1,0)):
 specs[n]=dict(masks=[parse(F),parse(B),parse(S)],transform=[ft,bt,st]);return n
def sym(n,k,F,S,ratio=.94,B=None):
 F=reflect(F,k);bt=(-ratio,1317+221*ratio,1,0)
 B=[(bt[0]*x+bt[1],z) for x,z in F] if B is None else parse(B)
 return spec(n+str(k),F,B,S,bt)
def xyz(p):x,y,v=p;return ((x-221)*.01,(y-790)*.01,(463-v)*.01)
def weights(o,bn,vs):
 for i,p in enumerate(vs):
  w=bn(*p) if callable(bn) else [(bn,1)]
  for name,a in w:
   if a>1e-6:(o.vertex_groups.get(name) or o.vertex_groups.new(name=name)).add([i],a,'REPLACE')
def model(n,verts,polys,sk,bones,flip=False,density=1.8):
 me=b.data.meshes.new(n);me.from_pydata([xyz(p) for p in verts],[],polys);me.update()
 if flip:me.flip_normals()
 # Normalize winding on closed volumes.
 import bmesh
 bm=bmesh.new();bm.from_mesh(me);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
 if all(e.is_manifold for e in bm.edges) and bm.calc_volume(signed=True)<0:bmesh.ops.reverse_faces(bm,faces=list(bm.faces))
 if sk=='orbital' and sum(f.normal.y for f in bm.faces)>0:bmesh.ops.reverse_faces(bm,faces=list(bm.faces))
 bm.to_mesh(me);bm.free()
 me.update()
 o=b.data.objects.new(n,me);col.objects.link(o);o.parent=rig;hero.append(o);weights(o,bones,verts)
 mod=o.modifiers.new('Deform','ARMATURE');mod.object=rig
 uv=me.uv_layers.new(name='Paint atlas')
 for p in me.polygons:
  p.use_smooth=True
  vs=[me.vertices[i] for i in p.vertices];N=p.normal;axis=max(range(3),key=lambda j:abs(N[j]));ax=[j for j in range(3) if j!=axis]
  pts=[[v.co[j]*100*density for j in ax] for v in vs]
  mn=[min(v[j] for v in pts) for j in range(2)]
  q=[[a-mn[0]+2,bv-mn[1]+2] for a,bv in pts];w,h=[math.ceil(max(v[j] for v in q))+2 for j in range(2)]
  x,y,row=cursor
  if x+w>W:x=0;y+=row;row=0
  cursor[:]=x+w,y,max(row,h)
  for i,t in zip(p.loop_indices,q):uv.data[i].uv=((x+t[0])/W,1-(y+t[1])/8192)
  normals=[[v.normal.x,v.normal.y,v.normal.z] for v in vs]
  faces.append([sk(p.index) if callable(sk) else sk,(x,y,w,h),q,[verts[v.index] for v in vs],normals])
  face_refs.append((o,tuple(v.index for v in vs)))
 return o
def loft(n,rows,sk,bones,N=16,fn=None):
 vs=[]
 for j,(v,cx,w,front,back) in enumerate(rows):
  for i in range(N):
   a=2*pi*i/N;x=cx+w*sin(a);y=(back+front)/2-(back-front)/2*cos(a);z=v
   if fn:x,y,z=fn(x,y,z,a,j)
   vs.append((x,y,z))
 fs=[(j*N+i,j*N+(i+1)%N,(j+1)*N+(i+1)%N,(j+1)*N+i) for j in range(len(rows)-1) for i in range(N)]
 fs.extend([tuple(reversed(range(N))),tuple(range(len(vs)-N,len(vs)))])
 return model(n,vs,fs,sk,bones)
def mix(n,m,t):
 t=min(1,max(0,t));return [(n,1-t),(m,t)]
def torso(x,y,v):return mix('chest','spine',(v-194)/34) if v<229 else mix('spine','hips',(v-229)/27)
def leg(k):
 suf='.L' if k>0 else '.R'
 return lambda x,y,v:mix('hips','thigh'+suf,(v-272)/31) if v<328 else mix('thigh'+suf,'shin'+suf,(v-351)/24)
group('01 • Head & expression')
F='169,89 193,70 249,72 270,92 273,114 267,141 257,151 244,157 225,162 207,160 189,155 178,149 171,140 166,123'
S='741,84 758,69 802,89 818,125 802,148 775,158 753,161 744,153 737,141 734,130 740,126'
key=spec('face',F,None,S)
headrows=[(62,221,28,755,827),(76,221,48,747,839),(91,221,55,743,844),(105,221,57,741,846),(119,221,56.3,740.6,844),(125,221,55.8,739.65,841),(129.4,221,55.1,739,839),(133,221,54.2,738.4,836),(137.5,221,52.9,739,833),(144,221,48,741.2,825),(151,221,39.7,744.5,813),(156.2,221,29.5,747.1,800),(159.2,221,21,748.9,785),(161,221,14,751,776),(162,221,7,754.3,770),(162.35,221,2,758.7,764)]
def chin(x,y,v,a,j):
 # Forward muzzle and softened jaw rather than a spherical toy face.
 nose=5.7*math.exp(-((v-129.6)/5.1)**2-((x-221)/5.4)**2)*max(0,cos(a))
 ex=abs(x-221)
 if cos(a)>0:
  socket=min(1,max(0,(ex-6)/6))*min(1,max(0,(52-ex)/8))*min(1,max(0,(v-92)/8))*min(1,max(0,(138-v)/8))
  socket=socket*socket*(3-2*socket)
  plane=745.35+.145*(ex-24)+.023*max(0.,ex-27)**2+.002*max(0.,27-ex)**2+.004*(v-115)**2
  y=y*(1-socket)+plane*socket
 return x,y-nose,v-max(0,(v-135)/27)*3.8*(1-cos(a))*.5
head=loft('Face • cheek and jaw loops',headrows,key,'head',48,chin)
def face_y(x,v):
 for r,t in zip(headrows,headrows[1:]):
  if r[0]<=v<=t[0]:
   f=(v-r[0])/(t[0]-r[0]);w,lo,hi=[r[i]*(1-f)+t[i]*f for i in (2,3,4)]
   return .5*(hi+lo)-.5*(hi-lo)*sqrt(max(.015,1-((x-221)/w)**2))
 return 744
def tile(n,outline,depth,key,bn,rise=2,thick=1):
 poly=parse(outline);cx=sum(x for x,z in poly)/len(poly);cz=sum(z for x,z in poly)/len(poly)
 vs=[(cx,depth(cx,cz)-rise,cz)]+[(x,depth(x,z),z) for x,z in poly]+[(x,depth(x,z)+thick,z) for x,z in poly];L=len(poly)
 fs=[(0,i+1,(i+1)%L+1) for i in range(L)]+[(1+i,1+L+i,1+L+(i+1)%L,1+(i+1)%L) for i in range(L)]+[tuple(range(L+1,L*2+1))]
 return model(n,vs,fs,key,bn)
def solid(n):return spec('pigment:'+n,None,None,None)
def pipe(n,pts,radii,key,bn,N=8):
 pts=[Vector(p) for p in pts];vs=[]
 for i,p in enumerate(pts):
  t=(pts[min(len(pts)-1,i+1)]-pts[max(0,i-1)]).normalized();axis=Vector((1,0,0)) if abs(t.x)<.88 else Vector((0,1,0));a=t.cross(axis).normalized();d=t.cross(a).normalized()
  for j in range(N):vs.append(tuple(p+radii[i]*(a*cos(j*2*pi/N)+d*sin(j*2*pi/N))))
 fs=[(i*N+j,i*N+(j+1)%N,(i+1)*N+(j+1)%N,(i+1)*N+j) for i in range(len(pts)-1) for j in range(N)]
 fs.extend([tuple(range(N)),tuple(range(len(vs)-N,len(vs)))])
 return model(n,vs,fs,key,bn)
mouth=tile('Expression • relaxed smile','208,142 210.2,142.8 215,143.75 222,144.05 229,143.55 234.4,142.25 236,141.2 235.1,142.7 230,144.15 222,144.84 215,144.45 210,143.5',lambda x,z:face_y(x,z)-.70,solid('smile'),'head',.06,.08)
mouth.shape_key_add(name='Basis')
for n,a,h in [('Reel effort',.67,1.65),('Victory grin',1.13,2.2)]:
 kk=mouth.shape_key_add(name=n)
 for pt in kk.data:
  x,y,z=pt.co;v=463-z*100;vv=143+(v-143)*h;xx=221+x*100*a;pt.co=xyz((xx,face_y(xx,vv)-.42,vv))
neck=spec('neck','211,159 232,158 235,179 210,181','1306,157 1330,157 1331,178 1305,178','770,155 796,146 802,173 772,179')
loft('Neck',[(152,221,11,768,801),(165,221,11,767,802),(184,221,15,766,805)],neck,'neck')
for k in (-1,1):
 ke=sym('ear',k,'269,119 276,115 283,120 285,128 282,137 274,145 264,145 262,140','790,119 797,114 810,113 816,118 818,128 810,139 800,145 791,145 785,139')
 def pinna(u,v,d):return (221+k*(56.5+.73*u+.684*d),802+.684*u-.73*d,130+v)
 bounds=[(-13,-7),(-9,-13.5),(-2,-16.6),(5,-16.4),(11,-13.8),(15.1,-9.2),(16.5,-2.8),(15.9,3.3),(12.6,9.3),(7.3,13.2),(1.5,15.7),(-4.7,16.1),(-10,13.4),(-14.3,8.1),(-15.5,1.9),(-15.2,-3.3)]
 vs=[];N=len(bounds)
 for r,d in [(.50,-4.2),(.88,-2.9),(1,-.4),(.977,1.75),(.86,3.7),(.73,2.85),(.60,.72),(.40,.03),(.065,.28)]:
  for u,v in bounds:vs.append(pinna(u*r,v*r,d))
 fs=[(j*N+i,j*N+(i+1)%N,(j+1)*N+(i+1)%N,(j+1)*N+i) for j in range(8) for i in range(N)]+[tuple(range(N)),tuple(range(8*N,9*N))]
 model('Ear shell '+str(k),vs,fs,solid('pinna'),'head')
 pipe('Ear • inner fold',[pinna(u,v,d) for u,v,d in [(-10,5,2),(-6.3,6.3,2.2),(-3.8,5.7,2.2),(-2,3.8,2),(-2.5,1.7,1.7)]],[1.05,1.8,1.65,1.15,.45],solid('ear fold'),'head')
# In the quarter view the iris looks down the character's forward axis, not
# along the cheek normal. Build tapered orbital shells with a convex outer
# white and a flatter corneal centre; the rim meets the skin all around.
orbital=spec('orbital',None,None,None)
boundary=[(178.05,121.0),(177.15,116.0),(176.9,110.35),(178.0,105.6),(180.75,102.2),(184.9,99.5),(189.2,98.4),(193.9,98.6),(198.2,99.75),(202.4,102.15),(206.0,104.8),(208.2,107.8),(209.4,112.2),(209.5,119.6),(208.2,125.7),(205.4,129.2),(202.2,130.7),(197.1,131),(191.7,130.2),(187.3,128.8),(182.8,126.2),(180.1,123.3)]
for k in (-1,1):
 vs=[];N=len(boundary);L=6
 for j in range(L):
  r=1-j/(L-.5)
  for bx,bz in boundary:
   X=198.45+(bx-198.45)*r;v=115.3+(bz-115.3)*r;x=X if k<0 else 444-X
   ok,loc,_,_=head.ray_cast(Vector(xyz((x,685,v))),Vector((0,1,0)))
   surface=loc.y*100+790 if ok else face_y(x,v)
   vs.append((x,surface-.65-.06*(1-r*r),v))
 fs=[(j*N+i,j*N+(i+1)%N,(j+1)*N+(i+1)%N,(j+1)*N+i) for j in range(L-1) for i in range(N)]
 fs.append(tuple(range((L-1)*N,L*N)))
 model('Eye • forward cornea '+('L' if k>0 else 'R'),vs,fs,orbital,'head',density=3.5)
group('02 • Sculpted locks')
kh=spec('hair mass','161,106 167,81 194,61 246,56 274,79 288,113 279,117 268,118 258,139 260,153 237,150 190,153 173,153 179,139 164,128','1257,123 1377,121 1365,154 1345,154 1339,163 1328,158 1318,170 1306,159 1290,164 1286,154 1267,156','768,76 837,85 870,133 839,145 843,157 817,153 822,161 799,156 779,151')
loft('Hair • occipital mass',[(47,221,35,763,840),(63,221,52,751,850),(82,221,62,747,860),(101,221,67,748,863),(119,221,64,767,866),(137,221,55,794,857),(147,221,44,800,845),(152,221,23,808,834)],kh,'head',28,lambda x,y,v,a,j:(x,y,v-max(0,(v-101)/51)*(17+18*cos(a))))
def hairpatch(n,pts,depth,sil=None):
 pts=parse(pts);k=spec('bang'+n,pts,None,sil) if sil else spec('bang'+n,pts,None,None)
 return tile(n,pts,depth,k,'head',3.8,4)
def sweep_lock(k,n,rows,ky):
 vs=[];N=8
 for j,(x,y,z,w,d) in enumerate(rows):
  x0,y0,*_=rows[max(0,j-1)];x1,y1,*_=rows[min(j+1,len(rows)-1)]
  outward=Vector((k*(y1-y0),-abs(x1-x0),0)).normalized()
  for side,up in [(-.5,-.82),(.46,-1),(.89,-.72),(.97,-.12),(.99,.41),(.13,1),(-.72,.66),(-.91,-.04)]:
   vs.append(tuple(Vector((221+k*x,y,z))+outward*d*side*.59+Vector((0,0,w*up))))
 fs=[(j*N+i,j*N+(i+1)%N,(j+1)*N+(i+1)%N,(j+1)*N+i) for j in range(len(rows)-1) for i in range(N)]
 fs.extend([tuple(range(N)),tuple(range(len(vs)-N,len(vs)))])
 model(n,vs,fs,solid(ky),'head')
for k in (-1,1):
 sweep_lock(k,'Temple • outward swept leaf',[(27,747,71.2,6.5,3.6),(38,752,76.7,8.4,5.6),(49,760,83.2,10.5,6.9),(59.7,771.1,90.1,8.8,7.4),(69,783,95.4,5.7,6.5),(76.8,793,97.8,2.65,4.7),(84,801.5,97.7,.24,.40)],'lock II')
for k in (-1,1):
 pts=reflect('248,73 261,79 274,90 282,101 280,116 273,124 269,133 267,119 263,108 257,99',k)
 kt=spec('bang temple'+str(k),pts,None,None)
 vs=[];N=16
 for v,lo,hi,bulk in [(73,748,780,4.0),(82,747.8,790,6.1),(94,751.8,798.6,6.8),(105,758.5,800,6.3),(115,770.5,796,5.1),(124.5,776.7,790.7,3.5),(133.8,780.8,782,.60)]:
  for i in range(N):
   a=i*2*pi/N;y=(lo+hi)/2-(hi-lo)*cos(a)/2
   ok,loc,_,_=head.ray_cast(Vector(xyz((221+k*110,y,v))),Vector((-k,0,0)))
   dx=abs(loc.x)*100 if ok else 43.
   vs.append((221+k*(dx+1.6+bulk*sin(a)),y,v))
 fs=[(j*N+i,j*N+(i+1)%N,(j+1)*N+(i+1)%N,(j+1)*N+i) for j in range(6) for i in range(N)]
 fs.extend([tuple(range(N)),tuple(range(6*N,7*N))])
 model('Temple • tapered cheek lock',vs,fs,kt,'head')
kc0=spec('bang main','208,65 222,60 241,61 245,66 242,79 236,92 229,100 212,109 212,98 208,88 205,78',None,None)
loft('Fringe • central swept lock',[(57.5,228,10.5,743,759),(63,226.5,18.8,737.5,762),(74,225.2,20,729.9,759),(83,224.3,18.9,725.8,751.8),(92,223.5,13.8,723.6,742.7),(99,220.8,9.7,723.6,735.5),(105,216,4.6,724.8,730.4),(110,211.3,.55,726.5,728)],kc0,'head',18)
loft('Fringe • narrow return',[(63,224,9,743,757),(78,222.9,8.0,740,752),(91,219.8,5.1,738,747.8),(102,217.4,2.25,737.6,744),(112.5,216.7,.38,738.4,739.2)],solid('lock III'),'head',10)
loft('Fringe • swept cowlick',[(65.4,276,.55,740,742),(68.5,269,5.5,739,751),(71.2,263,8.8,739.2,753),(75,256.4,8.5,742,758),(79,250.3,4.8,748,762)],solid('lock II'),'head',10)
for k in (-1,1):
 for label,stops in [('I',[(38,750,72,2.3,2),(45,751,80,5.6,3),(53.4,756,89,8.4,4.6),(58.5,765,99,7.6,4.5),(58.8,775.5,109.5,5.6,3.6),(55.5,780.7,122.3,.6,.7)]),('II',[(43,757,74,2,2),(54,763,82,6.5,3.4),(61,775,90,8.1,4.4),(65,791,99,7.3,4.1),(66,805,104,5,3.5),(67.8,817,110,.55,.7)]),('III',[(51,769,77,2.2,1.8),(61,785,84,6,3),(64,804,95,7.7,4),(64,815,108,5.8,2.6),(58.5,829,124,.45,.55)])]:
  if label!='III':continue
  key=solid('lock '+label);vs=[]
  for d,y,v,w,h in stops:
   vs.extend([(221+k*(d-1.6),y,v-w),(221+k*(d+h*.64),y-1,v-w*.65),(221+k*(d+h),y,v+w*.1),(221+k*(d+.5),y,v+w),(221+k*(d-h),y+.9,v+w*.2)])
  N=5;L=len(stops);fs=[(j*N+i,j*N+(i+1)%N,(j+1)*N+(i+1)%N,(j+1)*N+i) for j in range(L-1) for i in range(N)]+[tuple(range(N)),tuple(range((L-1)*N,L*N))]
  model('Temple • layered sweep '+label,vs,fs,key,'head')
 for j in range(3):
  c=221+k*(34+j*8);y=831-j*9;v=153-j*5
  loft('Nape point',[(v-29,c,10,y-13,y+14),(v-11,c,12,y-10,y+14),(v+4,c+k*7,.45,y+9,y+10)],kh,'head',7)
 for j in range(3):
  # Swept shingled locks flare rearward below the bill.
  cx=221+k*(44-13*j);sy=834+6*j;v=137+j*2.1
  loft('Nape • overlapping vane',[(v-21,cx,9,sy-9,sy+12),(v-9,cx+k*2.5,13.2,sy-10,sy+14),(v+2,cx+k*3.7,11.1,sy-4,sy+18),(v+14,cx+k*7,.6,sy+20,sy+22)],kh,'head',9)
loft('Nape • centre point',[(126,221,20,821,842),(139,221,23.5,820,851),(149,219,21.5,821,848),(159,221,11,823,843),(167,222,1,829,832)],kh,'head',12)
group('03 • Cap')
kc=spec('cap','154,83 157,58 166,42 183,29 203,23 222,20 240,24 262,35 275,50 283,69 287,85 271,74 250,61 242,48 235,38 222,31 207,34 196,41 189,51 188,65 171,75','1251,94 1255,58 1265,42 1285,29 1307,24 1328,24 1350,30 1368,45 1377,61 1382,94 1378,102 1364,108 1342,111 1316,113 1291,110 1265,105','745,61 748,46 760,33 779,27 802,26 823,31 846,45 863,62 871,83 871,112 856,109 815,92 783,76')
levels=[(.008,1),(.23,.978),(.45,.909),(.64,.796),(.80,.638),(.91,.475),(.971,.29),(1,.05)]
rows=[(0,221,67*r,806-63*r,806+67*r) for h,r in levels]
def crown(x,y,z,a,j):
 h,r=levels[j];bottom=88.4-30*cos(a);d=min(a,2*pi-a)
 notch=29*max(0,1-(d/.55)**2)**.57 if d<.55 else 0
 hh=h+(1-h)*notch/(bottom-20);idx=0
 while idx<len(levels)-2 and levels[idx+1][0]<hh:idx+=1
 h0,r0=levels[idx];h1,r1=levels[idx+1];rr=r0+(r1-r0)*(hh-h0)/(h1-h0)
 return 221+67*rr*sin(a),806+(67 if cos(a)<0 else 63)*rr*(-cos(a)),(bottom-notch)*(1-h)+20*h
loft('Crown • tilted six panels',rows,kc,'head',40,crown)
loft('Crown • covered button',[(19,221,3.8,809,815),(20.2,221,6,806,817),(22,221,5.9,806,817),(22.6,221,4.6,808,816)],solid('button'),'head',16)
ko=spec('opening','189,49 194,39 204,33 219,30 232,31 243,38 248,48 245,57 194,59',None,'738,35 751,38 765,43 772,47 768,54 746,53')
loft('Forelock emerging through opening',[(25.4,243,.55,727.5,729),(28.6,236,6.8,730,744),(31.5,225,14.3,734,758),(35,220,20.4,738,766),(41,219,25.5,741.5,768),(48,219,29.1,742.8,768),(57,220,29,746,767)],ko,'head',24)
ks=spec('strap','190,52 202,49 219,47 241,50 253,54 274,63 272,68 248,64 234,60 217,60 200,62 189,64',None,'743,54 753,55 764,57 779,63 784,65 781,71 770,68 754,64 742,63')
vs=[];N=20
for r in range(4):
 for i in range(N):
  t=i/(N-1);a=-.51+1.44*t;x=221+67*sin(a);base=57+13*(1-cos(a))*2.3;y=804-65*cos(a)
  vs.append((x,y+(2.1 if r>=2 else 0),base+(-7 if r in [0,3] else 3)))
fs=[(r*N+i,r*N+i+1,((r+1)%4)*N+i+1,((r+1)%4)*N+i) for r in range(4) for i in range(N-1)]+[(0,N,2*N,3*N),(N-1,2*N-1,3*N-1,4*N-1)]
model('Snapback • curved adjustment strap',vs,fs,ks,'head')
def snappt(x,v,off):
 a=math.asin((x-221)/67);return (x,804-65*cos(a)-off,v+13*(1-cos(a))*2.3)
pipe('Cap • antique brass slide',[snappt(x,v,.75) for x,v in [(205.1,50.2),(211.9,50.2),(213,51.5),(212.9,59),(211.6,60.6),(205.1,60.6),(204.2,59.5),(204.2,51.5),(205.1,50.2)]],[.73]*9,solid('cap slide'),'head',6)
kb=spec('brim','137,129 145,117 155,110 164,125 156,140 145,139','1239,123 1248,105 1261,101 1285,110 1316,114 1354,109 1380,100 1388,112 1395,128 1390,135 1372,141 1341,143 1306,141 1267,142 1249,137','829,100 864,113 883,124 903,139 900,145 880,146 860,141 842,132 821,112')
vs=[];N=33
plan=[]
for i in range(181):
 a=i*pi*.493/180;cs=cos(a);si=sin(a)
 plan.append((806+98.7*cs+6.4*si,(64.2+27*cs**.40)*si))
def billwidth(s):
 # Full transverse span of the outer boundary at this longitudinal station.
 cuts=[]
 for (a,x0),(d,x1) in zip(plan,plan[1:]):
  if min(a,d)<=s<=max(a,d) and abs(d-a)>1e-6:cuts.append(x0+(x1-x0)*(s-a)/(d-a))
 return max(cuts+[6.])
for row in range(7):
 for i in range(N):
  a=(-.493+i/(N-1)*.986)*pi;cs=cos(a);r,h=[(0,0),(.80,0),(.968,-.38),(1,.55),(.968,2.1),(.80,2.8),(0,3.3)][row]
  wx=64.2+27*r*cs**.40;dy=62+36.7*r
  side=abs(sin(a));sy=806+dy*cs+6.4*r*side
  stations=[(806,87),(850,107),(868,116),(875,119),(881,122),(887,126.4),(894,131.1),(899,135.2),(902.4,138.7),(904,139.7),(906,139.1)]
  j=next((i for i in range(len(stations)-1) if sy<=stations[i+1][0]),len(stations)-2)
  ya,za=stations[j];yb,zb=stations[j+1]
  top=za+(zb-za)*(sy-ya)/(yb-ya)
  # Crown the bill across its width. From either side this reveals the canvas
  # top instead of presenting the underside as a thick brown wedge.
  bottom_stations=[(806,95),(850,134),(868,145.5),(878,147),(889,147.4),(896,146.9),(902,145.0),(904,142.5),(906,141.1)]
  jj=next((i for i in range(len(bottom_stations)-1) if sy<=bottom_stations[i+1][0]),len(bottom_stations)-2)
  ya,za=bottom_stations[jj];yb,zb=bottom_stations[jj+1];low=za+(zb-za)*(sy-ya)/(yb-ya)
  cross=min(1,wx*side/billwidth(sy))
  rimx=(64.2+27*cs**.40)*side
  corners=[(0,0),(17,.1),(30,1.1),(42,2.8),(54,4.4),(62,6.2),(68,7.1),(73,6.0),(77,2.1),(83,.0)]
  ci=next((i for i in range(len(corners)-1) if rimx<=corners[i+1][0]),len(corners)-2)
  l0,l1=corners[ci:ci+2];q=max(0,min(1,(rimx-l0[0])/(l1[0]-l0[0])));q=q*q*(3-2*q)
  lift=l0[1]+(l1[1]-l0[1])*q
  vs.append((221+wx*sin(a),sy,top+max(0,low-top-2.15)*cross**1.62*r**.63+h-lift*r**1.75))
fs=[(r*N+i,r*N+i+1,((r+1)%7)*N+i+1,((r+1)%7)*N+i) for r in range(7) for i in range(N-1)]+[tuple(r*N for r in range(7)),tuple((r+1)*N-1 for r in range(7))]
billkeys=[solid(x) for x in ('visor canvas','visor canvas','visor welt','visor honey','visor underside','visor underside','visor underside')]
model('Rear visor • cambered bill',vs,fs,lambda j:billkeys[min(6,j//(N-1))],'head')
def fishpatch(n,x,y,z,w,bn,base,dy):
 outline=[(-1,.46),(-.52,.15),(-.25,.38),(.08,.43),(.22,.62),(.44,.46),(.55,.38),(.81,.22),(1,0),(.82,-.24),(.45,-.39),(.10,-.43),(-.02,-.55),(-.14,-.39),(-.43,-.24),(-.54,-.15),(-1,-.48),(-.88,0)]
 pts=[(x+a*w,z-d*w) for a,d in outline];o=tile(n,pts,y,solid(base),bn,.06,.14)
 px=x+.59*w;pz=z-.08*w;r=max(.29,w*.049)
 tile(n+' • eye',[(px+cos(a*pi/4)*r,pz+sin(a*pi/4)*r) for a in range(8)],lambda x,z:y(x,z)+dy,solid('embroidered eye'),bn,.06,.1)
def caprear(x,v):
 # Follow the tapered crown's back wall.
 jj=0
 while jj<len(levels)-2 and (116*(1-levels[jj+1][0])+20*levels[jj+1][0])>v:jj+=1
 h0,r0=levels[jj];h1,r1=levels[jj+1];t=min(1,max(0,((116-v)/96-h0)/(h1-h0)));r=r0+(r1-r0)*t
 return 806+67*r*sqrt(max(.08,1-((x-221)/(67*r))**2))+1.0
group('04 • Hooded vest and linen')
ki=spec('shirt','194,175 209,180 222,184 235,178 246,176 247,247 231,251 211,250 197,247','1281,180 1351,181 1349,248 1284,247','749,227 757,196 770,176 795,178 818,242 816,248 746,248')
body=[(172,221,17,770,807),(178,221,44,766,821),(190,221,52,758,826),(204,221,43,753,825),(223,221,40,750,823),(239,221,42,746,824),(249.8,221,47,744,826)]
loft('Undershirt • fitted linen',body,ki,torso)
kv=spec('vest','171,248 177,228 182,207 177,187 170,178 182,171 207,187 212,196 210,247 195,250','1270,247 1278,224 1280,192 1272,180 1286,169 1347,171 1360,179 1350,199 1356,225 1364,247 1341,250 1290,249','747,245 752,222 760,199 770,180 814,178 827,242 827,248')
# Front leaves have separate paint masks; back panels meet at center back.
for k in (-1,1):
 F='233,247 234,224 233,197 237,189 260,174 270,179 263,194 260,213 265,231 270,246 263,249 243,250'
 key=sym('vest leaf',k,F,'745,244 751,224 760,195 773,180 815,183 824,221 829,246 812,250 753,250',1)
 specs[key]['masks'][1]=specs[kv]['masks'][1]
 vs=[];N=19
 for j,(v,c,w,lo,hi) in enumerate(body):
  for i in range(N):
   u=i/(N-1);opening=[.81,.72,.36,.265,.27,.25,.25][j]
   a=opening+(pi-opening)*u
   vs.append((221+k*(w+2.7)*sin(a),(hi+lo)/2-((hi-lo)/2+2.6)*cos(a),v-1.7+1.4*sin(a)))
 fs=[(j*N+i,j*N+i+1,(j+1)*N+i+1,(j+1)*N+i) for j in range(len(body)-1) for i in range(N-1)]
 o=model('Vest • '+('left' if k>0 else 'right')+' leaf',vs,fs,key,torso)
 # Collar leaf shaped from the shawl edge down to the opening.
 p=reflect('222,201 232,184 241,172 242,164 249,161 260,164 268,170 265,178 258,183 248,188 236,193',k)
 collar=sym('hood facing',k,'223,199 232,182 241,172 242,164 249,161 260,164 267,170 264,178 257,183 247,188 236,193','759,191 762,180 773,169 795,163 810,166 798,176 778,185',1)
 route=[(2.4,751.8,199.0,1.25,.9),(8.7,754,193.8,3.5,2.4),(16.7,757.8,187.9,5.5,3.4),(25.2,762.5,182.5,7.4,4.2),(35.4,769.5,177.2,8.3,4.9),(40.8,779.5,172.7,8.1,5.2),(39.8,793.2,169.6,8.9,5.6),(31.3,805.6,165.7,8.4,5.0),(17.2,816,165,7.2,4.4),(0,820.5,166.7,7.2,4.5)]
 centers=[Vector((221+k*d+(-2.0 if k>0 else .5)*max(0,1-d/18),y+(-1.4 if k>0 else 1.0)*max(0,1-d/22),v+(1.5 if k>0 else -1.3)*max(0,1-d/19))) for d,y,v,w,h in route]
 section=[(-1,0),(-.88,.54),(-.56,.88),(-.13,1),(.18,.85),(.53,.37),(.85,.20),(1,0),(.77,-.40),(.04,-.51),(-.79,-.35)]
 vs=[];N=len(section)
 for j,(d,y,v,w,h) in enumerate(route):
  t=(centers[min(j+1,len(route)-1)]-centers[max(0,j-1)]).normalized()
  n=Vector((k*d*.33,y-790,-16));n=(n-t*n.dot(t)).normalized();u=t.cross(n).normalized()*k
  for a,c in section:vs.append(tuple(centers[j]+u*a*w+n*c*h))
 fs=[(j*N+i,j*N+(i+1)%N,(j+1)*N+(i+1)%N,(j+1)*N+i) for j in range(len(route)-1) for i in range(N)]
 fs+=[tuple(range(N)),tuple(range(len(vs)-N,len(vs)))]
 hoodkeys=[solid(q) for q in ['hood edge','hood shell','hood shell','hood shell','hood turn','hood lining','hood piping','hood edge','hood edge','hood edge','hood edge']]
 model('Hood • rolled throat '+str(k),vs,fs,lambda j:hoodkeys[j%N],'chest')
hood=spec('hood bag','243,166 250,164 264,170 264,178 249,182','1268,179 1278,168 1294,164 1313,170 1337,165 1357,165 1366,177 1358,188 1344,203 1328,214 1317,217 1304,211 1284,194','781,169 797,163 815,161 833,165 851,170 852,182 846,196 834,211 822,217 813,207 802,190')
hoodbag=loft('Hood • draped back',[(162,221,22,792,829),(169,221,39,790,846),(177,221,48,793,851),(185,221,42,802,846),(196,221,33,810,841),(207,221,20,814,834),(216,221,6,816,827)],hood,'chest',24)
vs=[];N=35
for row,(t,puff) in enumerate([(0,.1),(.16,2.5),(.58,4.8),(.93,3.7),(1,2.8),(1,.35),(0,-.9)]):
 for i in range(N):
  u=2*i/(N-1)-1;c=1-u*u;x=221+u*(34+8*t)
  v=(168.4+2.3*c)*(1-t)+(176.3+12.8*c**1.15)*t+(2.5*c+.22 if row==5 else 0)
  ok,loc,_,_=hoodbag.ray_cast(Vector(xyz((x,900,v))),Vector((0,-1,0)))
  dep=790+100*loc.y if ok else 824+11*c
  vs.append((x,dep+puff*(.4+.6*c),v))
fs=[(r*N+i,r*N+i+1,((r+1)%7)*N+i+1,((r+1)%7)*N+i) for r in range(7) for i in range(N-1)]
fs.extend([tuple(r*N for r in range(7)),tuple((r+1)*N-1 for r in range(7))])
hd=[solid('hood shell'),solid('hood turn'),solid('hood shell'),solid('hood edge'),solid('hood edge'),solid('hood edge'),solid('hood shell')]
model('Hood • overlapping back cowl',vs,fs,lambda j:hd[min(6,j//(N-1))],'chest')
fishpatch('Vest • brass fry',247,lambda x,z:747+(x-221)*.19,204.5,7.3,'chest','gold fry',-.44)
for k in (-1,1):
 pipe('Shirt • collar binding',[(221+k*d,y,z) for d,y,z in [(15.5,762.6,184.7),(12.5,759.8,189.3),(7.5,755.8,196.6),(1,752.4,203.9)]],[.51,.50,.49,.40],solid('binding'),'chest',6)
pipe('Shirt • zip pull',[(221,751.9,204.1),(219.7,751.2,206.1),(220.4,750.8,209.4),(221.8,750.6,210.2),(223.1,751.1,208.2),(221.8,751.6,205.3),(221,751.9,204.1)],[.57]*7,solid('brass'),'chest',7)
def vestfront(x,z):
 v=z+1.3
 for r,t in zip(body,body[1:]):
  if r[0]<=v<=t[0]:
   q=(v-r[0])/(t[0]-r[0]);w,lo,hi=[r[i]*(1-q)+t[i]*q for i in (2,3,4)]
   return .5*(hi+lo)-(.5*(hi-lo)+2.6)*sqrt(max(.04,1-((x-221)/(w+2.7))**2))
 return 750
for k in (-1,1):
 poly=reflect('254,223 257,222 264,233 263,236 260,234',k)
 tile('Vest • slanted welt',poly,lambda x,z:vestfront(x,z)-.85,solid('welt'),torso,.6,1)
 pts=[(221+k*d,vestfront(221+k*d,v)-.53,v) for d,v in [(32.2,224),(34.2,227),(37.2,231.5),(39.5,234)]]
 pipe('Welt • topstitch',pts,[.13,.29,.28,.11],solid('stitch'),torso,6)
 pts=[(221+k*d,vestfront(221+k*d,v)-.44,v) for d,v in [(12.6,199),(11.9,208),(10.9,223),(11.4,237),(12.1,247)]]
 pipe('Vest • bound inside edge',pts,[.50,.60,.6,.63,.53],solid('welt'),torso,7)
group('05 • Arms and gloves')
def armLoft(n,k,rows,key,fn,N=12):
 # Cross-sections along the arm, tracing elbow flex loops and tapered fingers.
 vs=[]
 for x,y,v,ry,rz in rows:
  for i in range(N):
   a=2*pi*i/N;vs.append((221+k*x,y+ry*sin(a),v+rz*cos(a)))
 fs=[(j*N+i,j*N+(i+1)%N,(j+1)*N+(i+1)%N,(j+1)*N+i) for j in range(len(rows)-1) for i in range(N)]
 fs+=[tuple(reversed(range(N))),tuple(range(len(vs)-N,len(vs)))]
 return model(n,vs,fs,key,fn)
for k in (-1,1):
 suf='.L' if k>0 else '.R'
 def armw(x,y,z,k=k,suf=suf):
  d=abs(x-221)
  if d<59:return mix('clavicle'+suf,'upper_arm'+suf,(d-39)/18)
  if d<108:return mix('upper_arm'+suf,'forearm'+suf,(d-79)/15)
  return mix('forearm'+suf,'hand'+suf,(d-124)/12)
 sk=sym('arm',k,'291,183 306,184 327,185 337,187 336,208 302,208 290,205','765,196 780,188 797,191 806,204 800,216 767,213',.80)
 armLoft('Arm • bending loops',k,[(44,791,193,15,15),(63,791,193,15,15),(80,790,195,14.0,13.7),(86,789,195.6,13.5,13.2),(94,789,196.4,13.9,13.3),(112,788,197.2,12,12),(127,787,198,10,10)],sk,armw)
 sl=sym('sleeve',k,'257,180 267,176 277,178 284,175 299,177 300,190 298,204 296,218 285,217 276,214 264,214 260,207','764,181 775,176 792,174 805,181 814,193 813,206 804,220 785,226 768,216 760,205',.91)
 armLoft('Sleeve • folded cotton',k,[(39,790,195,14,14),(45,791,196,22.3,20.7),(51,790,194,23,18.6),(57,790,195.4,21,17.8),(64,789,196.1,21.8,19.8),(73.8,788,196,20.7,19.7),(78,788,196.3,20.4,20.2),(80,788,196,19,18.8)],sl,armw)
 gw=sym('handcuff',k,'332,182 350,186 353,190 352,212 331,210 328,205','766,194 780,188 794,189 805,197 810,206 804,219 778,223 764,217',.82)
 armLoft('Glove • squared gauntlet',k,[(108,789,196,14,14),(111,789,196,15,16),(127,787,198,13.6,14),(132,786,198,13,12.6)],gw,armw,12)
 gp=sym('handpalm',k,'350,191 359,190 373,190 386,193 387,201 381,207 369,209 356,207 347,207','769,200 778,195 796,194 806,199 811,211 802,220 777,222 769,216',.78)
 armLoft('Fingerless palm',k,[(126,787,198,12,10),(138,786,198.5,15,9.8),(150,786,198,15.8,8.5),(158,786,198,15.3,7.4)],gp,'hand'+suf)
 for j in range(4):
  y=774.2+j*7.7;d=[186,190,187,181][j];z=198.3+abs(j-1.4)*1.18
  gf=sym('finger'+str(j),k,'378,193 386,193 403,195 410,198 409,203 402,205 383,203 377,202','768,206 775,205 800,203 810,208 808,217 780,221 768,216',.75)
  bn=lambda x,y,v,j=j,suf=suf:mix('hand'+suf,'digit'+str(j+1)+suf,(abs(x-221)-151)/9)
  armLoft('Digit %s • glove sleeve'%j,k,[(151,y,z,4.35,7.1),(161,y,z,4.15,6.4),(166,y,z+.3,4,5.9)],gp,bn,10)
  armLoft('Digit %s • tip'%j,k,[(164,y,z,3.7,5.4),(d-6,y,z+1.7,3.55,4.4),(d-1,y,z+2.3,2.6,3.2),(d,y,z+2.4,.8,1.4)],gf,bn,10)
 gt=sym('fingerthumb',k,'369,205 376,202 384,205 385,212 379,215 368,212','757,215 764,211 774,211 774,219 764,224 755,224',.75)
 armLoft('Thumb • exposed tip',k,[(143,776,203,6,6),(150,769,206,6.2,6.1),(157,764,208.7,5.8,5.8),(162,762,209.6,4.2,4.8),(164,762,209.4,2,2.6)],gt,'thumb'+suf,12)
group('06 • Shorts and utility belt')
shorts=spec('short seat','184,268 255,268 257,300 240,309 224,314 207,312 189,305','1278,271 1356,272 1356,302 1335,312 1316,314 1291,308 1279,304','753,273 820,269 826,285 826,303 817,316 757,312')
vs=[];fs=[];N=32
def bridge(A,B):
 for i in range(len(A)):fs.append((A[i],A[(i+1)%len(A)],B[(i+1)%len(A)],B[i]))
for j,(v,w,lo,hi) in enumerate([(262,40.5,753,823),(270,43.3,752,826),(285,46,751,827),(300,49.0,751,829)]):
 ring=[]
 for i in range(N):
  a=i*2*pi/N;ring.append(len(vs));vs.append((221+w*sin(a),.5*(lo+hi)-.5*(hi-lo)*cos(a),v+4.5*abs(cos(a))**5*(j/3)**2))
 if j:bridge(prev,ring)
 else:fs.append(tuple(ring))
 prev=ring
hips=ring;inseam=[]
for j in range(1,8):
 t=j/8;inseam.append(len(vs));vs.append((221,829-78*t,304.5+13.5*sin(pi*t)))
for k in (-1,1):
 prev=[hips[(k*j)%N] for j in range(17)]+inseam
 for v,c,w,lo,hi in [(310,26.3,26,751.8,828.6),(318.6,28.8,27.1,752.3,829),(333,32.1,28.4,754.5,830.5),(344.5,34,28,755,830.5)]:
  rr=[]
  for i in range(24):
   a=-pi/4+i*2*pi/24
   x=221+k*(c+w*sin(a));y=(hi+lo)/2-(hi-lo)/2*cos(a)
   zv=v+(7.8 if v<311 else 2.2 if v<320 else 0)*max(0,-sin(a))**2
   rr.append(len(vs));vs.append((x,y,zv))
  bridge(prev,rr);prev=rr
 fs.append(tuple(prev))
def pantweights(x,y,z):
 h=min(1,max(0,(z-276)/39));l=min(1,max(0,.5+(x-221)/13))
 return [('hips',1-h),('thigh.L',h*l),('thigh.R',h*(1-l))]
model('Denim • joined seat and inseam',vs,fs,spec('denim',None,None,None),pantweights)
for k in (-1,1):
 ke=sym('shortleg',k,'223,276 253,273 256,292 263,317 273,321 278,334 265,340 229,340 224,327 222,312','755,281 822,278 829,300 824,316 828,333 758,335 754,311',.95)
 ck=sym('shortroll',k,'226,334 248,332 282,327 286,344 259,349 231,352','755,332 781,331 826,330 832,344 811,345 755,347',.95)
 loft('Turned cream cuff',[(332,221+k*33,29,753,832),(334,221+k*33.5,30.1,753,833),(349,221+k*35,30.1,753,833),(350,221+k*35,29.4,754,832)],ck,leg(k),20,lambda x,y,z,a,j:(x,y,z-4.2*sin(a)*k))
bk=spec('belt','176,254 203,252 239,252 263,256 266,270 241,269 202,271 172,273','1274,256 1358,255 1361,271 1271,272','753,256 818,256 824,272 751,273')
loft('Utility belt',[(252,221,41,752,823),(254.5,221,43,751,824),(268.8,221,44,750,826),(271.5,221,42.5,751,824)],bk,'hips',28)
buckle=spec('buckle','209,254 235,254 235,272 209,272',None,None)
def belt_y(x):return 787.8-38*sqrt(max(.035,1-((x-221)/44.4)**2))
corner=[(210.6,254.5),(233.6,254.5),(235,256.0),(235,269.4),(233.5,271),(210.4,271),(209,269.5),(209,256.2)]
pipe('Buckle • brass rim',[(x,belt_y(x)-2.0,v) for x,v in corner+[corner[0]]],[1.52]*9,solid('brass'),'hips',8)
pipe('Buckle • pin',[(233.9,747.8,262.4),(227.8,747.35,262.4),(224.8,747.5,262.4)],[1.05,1.12,.68],solid('brass'),'hips',8)
for k in (-1,1):
 pts=reflect('248,255 255,255 259,269 252,270',k)
 tile('Belt • leather keeper',pts,lambda x,z:belt_y(x)-.85,solid('flap'),'hips',.90,1.4)
 # A visible folded leather hanger supports each pouch.
 pts=reflect('253,260 260,259 267,275 258,277',k)
 tile('Pouch • suspension loop',pts,lambda x,z:belt_y(x)-.98+(z-267)*.10,solid('saddle'),'hips',1.05,2)
 pts=reflect('251,253 256,253 260,270 254,271',k)
 tile('Belt • rear keeper',pts,lambda x,z:788+38.8*sqrt(max(.03,1-((x-221)/44.2)**2)),solid('rear keeper'),'hips',-.75,-1.0)
for k in (-1,1):
 # Right hip carries the broad tackle case, left hip a narrower sheath.
 if k>0:F='248,268 255,264 280,267 285,276 292,307 289,313 259,314 255,306'
 else:F='151,309 159,286 166,273 176,269 183,270 178,284 164,313 160,315 149,313'
 sk=spec('case'+str(k),F,'1251,281 1256,269 1267,266 1271,276 1264,300 1254,316 1247,314' if k>0 else '1363,266 1371,271 1383,307 1382,315 1372,314 1363,293','747,278 752,269 778,266 790,269 792,304 789,313 750,316 746,310',(-.95,1527,1,0))
 p=parse(F);cx=sum(i for i,v in p)/len(p)
 if k>0:
  def casept(u,d,v):
   t=(v-266)/47
   return (263+9*t+.69*u+.724*d,766.7+.724*u-.69*d,v+u*.087)
  def casebody(n,rows,ky):
   vs=[];N=16
   for v,r,rad,off in rows:
    for j in range(N):
     a=j*2*pi/N;u=r*math.copysign(abs(sin(a))**.40,sin(a));d=off+rad*math.copysign(abs(cos(a))**.4,cos(a));vs.append(casept(u,d,v))
   fs=[(i*N+j,i*N+(j+1)%N,(i+1)*N+(j+1)%N,(i+1)*N+j) for j in range(N) for i in range(len(rows)-1)]+[tuple(range(N)),tuple(range(len(vs)-N,len(vs)))]
   model(n,vs,fs,ky,'hips')
  casebody('Tackle case • bevelled leather',[(265.7,15,6,0),(268,18.7,8.1,0),(278,19,9,0),(309,19.5,9.4,0),(313,18,8.4,0)],solid('saddle'))
  casebody('Tackle case • overlapping flap',[(265,16.3,6.7,1),(266.5,18.9,8.4,1),(274,19.1,9,1),(281.1,17.8,9.6,1),(283.3,15.8,8.9,1)],solid('flap'))
  def plaque(n,poly,d,ky):
   pts=parse(poly);vs=[casept(u,d,v) for u,v in pts]+[casept(u,d-.65,v) for u,v in pts];N=len(pts)
   return model(n,vs,[tuple(range(N)),tuple(range(N,N*2))]+[(j,(j+1)%N,(j+1)%N+N,j+N) for j in range(N)],solid(ky),'hips')
  plaque('Tackle case • lagoon fish','-11,293 -6,295 -2,292 1,291 2,289 5,291 7,292 11,295 12,297 9,299 6,300 2,301 0,302 -1,300 -5,299 -6,298 -11,301 -9,297',9.75,'aqua fry')
  plaque('Tackle case • patch eye','7.3,294.3 8.5,294.5 8.8,295.7 7.6,296.1',10,'embroidered eye')
  plaque('Tackle case • brass catch','-3,277 3,277 3.1,283.3 -2.6,283.3',11.1,'brass')
 else:
  def sheathpt(u,d,v):
   f=(v-267)/46
   return (174.5-17.6*f-.14*u-.99*(d*1.08),766.4+.99*u-.14*(d*1.08),v+.075*u)
  def sheath(n,rows,key):
   vs=[];N=12
   for v,w,dp in rows:
    for j in range(N):
     a=j*2*pi/N;vs.append(sheathpt(w*math.copysign(abs(sin(a))**.52,sin(a)),dp*math.copysign(abs(cos(a))**.46,cos(a)),v))
   fs=[(j*N+i,j*N+(i+1)%N,(j+1)*N+(i+1)%N,(j+1)*N+i) for j in range(len(rows)-1) for i in range(N-1,-1,-1)]+[tuple(range(N)),tuple(range(len(vs)-N,len(vs)))]
   model(n,vs,fs,solid(key),'hips')
  sheath('Utility sheath • pouch',[(268,12,5.8),(272,17,8.2),(282,17.4,8.6),(301,16.8,9.2),(309,16.4,9.7),(313,14.8,8.5)],'saddle')
  sheath('Utility sheath • lid',[(267,12,6),(268.5,16.4,8.7),(276,17.7,10.4),(280,15.4,10.1)],'flap')
  gus=[(-16.3,4.8,279.8),(-17.25,.8,280),(-16.4,-5.2,280),(-15.7,-5.7,303.6),(-15.75,-3.9,309.6),(-14.9,.3,312.5),(-15.5,4.3,310.7),(-16.0,6.4,307.8)]
  vs=[sheathpt(-17.8,.8,299.6)]+[sheathpt(u-.52,d,v) for u,d,v in gus]
  fs=[(0,i+1,(i+1)%len(gus)+1) for i in range(len(gus))]
  model('Utility sheath • folded gusset',vs,fs,solid('gusset leather'),'hips')
  pipe('Utility sheath • turned lower seam',[sheathpt(u-.52,d+.14,v) for u,d,v in [(-16.2,5.1,281.2),(-16.1,5.7,293.6),(-16,6.5,307.6),(-15.5,4.3,310.7),(-14.9,.3,312.5)]],[.34,.47,.49,.47,.29],solid('stitch'),'hips',6)
  def pouchside(u,d,v):
   return sheathpt(u,d*(1-(abs(u)/16.4)**(2/.52))**(.52/2),v)
  line=[pouchside(u,8.78,v) for u,v in [(-12,310.7),(-8.5,310.1),(-3.5,309.3),(2,309.4),(6.5,309.9),(10,311.0)]]
  pipe('Utility sheath • lower fold',line,[.22,.43,.63,.58,.44,.18],solid('stitch'),'hips',6)
  pipe('Utility sheath • flap undercut',[pouchside(u,9.4,280.75+.04*u) for u in [-13,-9,-4,1,5,9,13]],[.2,.58,.77,.79,.77,.53,.20],solid('gusset leather'),'hips',6)
  vs=[sheathpt(u,d,z) for u,d,z in [(-2.4,10.55,275),(2.4,10.55,275),(2.3,9.7,286.4),(.3,9.65,288.6),(-2.5,9.7,287)]]
  model('Utility sheath • latch tongue',vs,[tuple(range(5))],solid('cuff leather'),'hips')
  pipe('Utility sheath • buckle', [sheathpt(u,10.8,z) for u,z in [(-3,275.4),(3,275.4),(3,281),(-3,281),(-3,275.4)]],[.72]*5,solid('brass'),'hips')
  # The load-bearing strap passes over the belt and returns into the gusset.
  # In quarter view its daylight gap separates the belt from the satchel.
  path=[(36.6,773,262.4),(36.5,773.3,254.9),(38.0,773.1,252.5),(41.6,773.0,252.9),(43.3,773.4,256.7),(45.1,774.1,261.2),(49.5,775.7,265.6),(54.3,777.5,269.6),(55.6,778.2,273.0)]
  vs=[];N=8
  for j,(d,y,v) in enumerate(path):
   t=Vector(path[min(len(path)-1,j+1)])-Vector(path[max(0,j-1)])
   normal=Vector((t.z,0,-t.x)).normalized()
   for u,g in [(-3.15,-.68),(-3.45,-.25),(-3.45,.70),(-2.90,1.12),(2.90,1.12),(3.45,.70),(3.45,-.25),(3.15,-.68)]:
    dd,yy,zz=Vector((d,y,v))+Vector((.23,1,0))*u+normal*g
    vs.append((221-dd,yy,zz))
  fs=[(j*N+i,j*N+(i+1)%N,(j+1)*N+(i+1)%N,(j+1)*N+i) for j in range(len(path)-1) for i in range(N)]
  fs.extend([tuple(range(N)),tuple(range(len(vs)-N,len(vs)))])
  model('Utility sheath • folded belt hanger',vs,fs,solid('hanger tan'),'hips')
  pipe('Utility sheath • hanger keeper',[(221-d,775.3+u,266.2+dv) for d,u,dv in [(50.7,-4,-1.1),(52.4,4,-1.1),(53.8,4,1.4),(52.1,-4,1.4),(50.7,-4,-1.1)]],[.52]*5,solid('cap slide'),'hips',6)
cloth=spec('belt cloth','185,264 195,262 199,267 195,288 191,323 186,326 175,324 176,313',None,None)
tile('Belt • hanging linen towel','187,265 193,260 198,264 198,270 195,290 192,321 190,326 175,323 176,317 181,295',lambda x,z:746-(z-265)*.05,cloth,'hips',1.8,1.6)
group('07 • Legs and trail boots')
for k in (-1,1):
 suf='.L' if k>0 else '.R'
 sk=sym('knee',k,'241,349 269,348 272,358 276,368 277,378 245,378 244,369','779,348 819,348 818,357 822,368 822,377 780,377 778,361',.87)
 loft('Leg • knee flex rings',[(342,221+k*36,15.5,774,821),(350,221+k*36,15.8,774,820),(358,221+k*37.1,15.1,776,820),(366,221+k*38.1,15.1,780,822),(375,221+k*39.3,15.4,781,822.3),(378,221+k*39.7,14.4,783,821),(395,221+k*42.5,13.7,784,823)],sk,leg(k))
 sock=sym('sock',k,'245,375 275,372 280,389 281,399 249,400','782,376 822,375 825,394 786,397',.87)
 loft('Sock • short cream rib',[(375,221+k*39.7,15.9,780,823),(378,221+k*40.2,16.6,780,824),(398,221+k*43,16.6,782,826)],sock,'shin'+suf)
 for typ,F,side,rows in [
 ('boot upper','246,410 284,408 287,423 293,430 300,442 300,450 245,449 243,438','738,442 742,432 759,424 769,416 778,411 829,409 834,427 838,444 833,450 738,450',[(407,41,18,772,830),(416,43,20,768,833),(422,45.3,21.7,760,834),(426.3,48,24,746,835),(431,50.2,26.6,738.3,837),(438,52,29,733.1,838),(446.4,53.2,30.8,732,838),(449,53.2,31,732,838)]),
 ('boot cuff','239,396 242,393 282,390 289,394 291,411 288,417 244,421','772,394 775,391 833,391 836,395 836,411 833,417 772,418',[(392,42,22,773,832),(395,43,25,771,835),(412,44,26,771,836),(417,44.5,24,773,833)]),
 ('sole','243,446 268,446 306,444 310,448 310,461 244,462','731,447 735,443 833,442 839,445 839,458 836,463 731,462',[(445,55,31.2,732,838),(448,55,34.2,730,840),(460.7,55,34.2,730,840),(462.6,55,33.7,731,839)])]:
  kk=sym(typ,k,F,side,.86)
  def shoe(x,y,z,a,j):
   # Square toe box, round corners; duck-foot stance towards the toes.
   cx=221+k*rows[j][1];rad=rows[j][2];half=(rows[j][4]-rows[j][3])*.5;cy=rows[j][3]+half
   return cx+rad*math.copysign(abs(sin(a))**.63,sin(a))-k*2.4*cos(a)*(-1),cy-half*math.copysign(abs(cos(a))**.64,cos(a)),z-(1.9*k*sin(a) if typ=='boot cuff' else 0)
  if typ=='sole':
   sections=[(730.8,57.2,17.5),(731.7,57.2,25),(733.7,57,29.5),(738,56.8,32),(746,56.1,32.7),(761,55.8,32.8),(779,54.5,32.8),(792,53.2,32.45),(795,52.9,32.4),(797.4,52.7,32.35),(799.4,52.6,32.3),(802.3,52.4,32.25),(817,51,31.7),(833.8,49.6,30.4),(838.2,49.3,28),(839.3,49.2,22)]
   path=sections+[(y,c,-w) for y,c,w in sections[::-1]]
   vs=[];N=len(path)
   for j,(v,shrink) in enumerate([(445.1,.955),(446.1,.989),(447.7,1),(460.9,.998),(462.6,.975)]):
    for y,c,w in path:
     notch=(3.8 if 797.0<=y<=799.9 else 0) if j>=3 else 0
     # The tiny arch is cut into the actual outsole, not painted on the profile.
     vs.append((221+k*(c+w*shrink),785.1+(y-785.1)*(1-(1-shrink)*.32),v-notch))
   fs=[(j*N+i,j*N+(i+1)%N,(j+1)*N+(i+1)%N,(j+1)*N+i) for j in range(4) for i in range(N)]
   fs.append(tuple(range(N)))
   for ii in range(len(sections)-1):
    fs.append((4*N+ii,4*N+ii+1,5*N-2-ii,5*N-1-ii))
   model('Sole • moulded arch notch '+suf,vs,fs,kk,'foot'+suf)
   continue
  if typ!='boot upper':
   loft(typ.title()+' '+suf,[(v,221+k*c,w,f,bk) for v,c,w,f,bk in rows],kk,'foot'+suf,24,shoe)
   continue
  # Last the shoe longitudinally. The toe box, saddle and ankle quarters
  # belong to one sealed upper; there are no crossing strips or intersections.
  lasts=[(731.7,56,3.3,445.5),(733,56,12.5,439.5),(737,55.4,21.4,432.5),(743,54.5,26.5,428.4),(751,53.3,29.3,425.9),(761,51.4,30,425.0),(770,49.8,29.2,422.3),(778,48,27.2,416.1),(786,46,24.2,408.9),(800,43.7,22.2,403.8),(817,42.7,21.8,404.8),(830,42.7,21.3,408.2),(835,43,18,417.4),(838,43.9,12,436),(838.7,44.1,4,445.4)]
  def lastpt(y,a):
   j=0
   while j<len(lasts)-2 and y>lasts[j+1][0]:j+=1
   l,t=lasts[j:j+2];f=min(1,max(0,(y-l[0])/(t[0]-l[0])));c,w,h=[l[i]*(1-f)+t[i]*f for i in (1,2,3)]
   return 221+k*(c+w*sin(a)),y,448-(448-h)*max(0,cos(a))**.69
  vs=[];N=19
  for y,*_ in lasts:
   for i in range(N):vs.append(lastpt(y,pi*(i/(N-1)-.5)))
  fs=[(j*N+i,j*N+i+1,(j+1)*N+i+1,(j+1)*N+i) for j in range(len(lasts)-1) for i in range(N-1)]
  fs.extend([(j*N,(j+1)*N,(j+2)*N-1,(j+1)*N-1) for j in range(len(lasts)-1)])
  fs.extend([tuple(range(N)),tuple(range(len(vs)-N,len(vs)))])
  model('Boot upper • panelled last '+suf,vs,fs,solid('panel shoe'),'foot'+suf)
  for sideSign in [-1,1]:
   px,py,pz=lastpt(776,sideSign*1.15)
   loft('Boot • saddle rivet',[(pz-.88,px,.6,py-.50,py+.5),(pz-.18,px,1.1,py-.9,py+.9),(pz+.8,px,.72,py-.67,py+.67)],solid('brass'),'foot'+suf,8)
 # A shaped ankle wrap and heel-side keeper cover the joint at the top of the boot.
 cuffdetail=reflect('257,394 263,393 262,415 257,416',k)
 tile('Boot collar • centre split',cuffdetail,lambda x,z:770+.004*(abs(x-221)-42)**2,solid('cuff leather'),'foot'+suf,.7,1.4)
 tab=reflect('282,394 286,394 288,414 282,416',k)
 tile('Boot collar • keeper',tab,lambda x,z:771.5+.053*(abs(x-221)-42)**2,solid('stitch'),'foot'+suf,.75,1.2)
# Bake soft contact occlusion and key-light visibility in object space.
# The result follows animated meshes and is available in the game-engine export.
from mathutils.bvhtree import BVHTree
verts=[];polys=[]
for ob in hero:
 off=len(verts);verts.extend(v.co.copy() for v in ob.data.vertices);polys.extend([tuple(off+i for i in f.vertices) for f in ob.data.polygons])
tree=BVHTree.FromPolygons(verts,polys)
hemi=[]
for j in range(26):
 h=(j+.5)/26;rr=sqrt(1-h*h);a=j*2.39996323;hemi.append((rr*cos(a),rr*sin(a),h))
keydirs=[Vector(v).normalized() for v in [(-.58,-.78,.98),(-.72,-.72,.83),(-.45,-.73,1.18),(-.8,-.91,1.2),(-.43,-.91,.91)]]
lighting={}
for ob in hero:
 vals=[]
 for v in ob.data.vertices:
  n=v.normal.normalized();t=n.orthogonal().normalized();d=n.cross(t);p=v.co+n*.010;occ=0
  for a,f,h in hemi:
   hit=tree.ray_cast(p,t*a+d*f+n*h,.30)[3]
   if hit is not None:occ+=(1-hit/.30)**1.3
  lit=sum(tree.ray_cast(p,d,.99)[0] is None for d in keydirs)/len(keydirs)
  vals.append([occ/len(hemi),lit])
 lighting[ob.name]=vals
for f,(ob,idx) in zip(faces,face_refs):f.append([lighting[ob.name][i] for i in idx])
H=2**math.ceil(math.log2(cursor[1]+cursor[2]));print('ATLAS',W,H,flush=True)
for o in hero:
 for loop in o.data.uv_layers.active.data:
  u,v=loop.uv;loop.uv=(u,1-(1-v)*8192/H)
with tempfile.TemporaryDirectory(dir='/tmp/opencode') as tmp:
 recipe=Path(tmp)/'islands.json';recipe.write_text(json.dumps(dict(size=[W,H],specs=specs,faces=faces)));png=Path(tmp)/'paint.png'
 subprocess.run(['/usr/bin/python3',str(root/'tools/angler_paint.py'),str(ref),str(recipe),str(png)],check=True)
 atlas=b.data.images.load(str(png));atlas.name='Angler • hand-painted model atlas';atlas.pack()
mat=b.data.materials.new('Character • illustrated colour');mat.use_nodes=True;nt=mat.node_tree
bs=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED');outn=next(n for n in nt.nodes if n.type=='OUTPUT_MATERIAL')
tex=nt.nodes.new('ShaderNodeTexImage');tex.image=atlas;tex.location=(-580,40);em=nt.nodes.new('ShaderNodeEmission');em.location=(-130,150);mixn=nt.nodes.new('ShaderNodeMixShader');mixn.inputs[0].default_value=.10;mixn.location=(130,80);outn.location=(350,80)
bs.inputs['Roughness'].default_value=.94;bs.inputs['Specular IOR Level'].default_value=.12
def link(a,i,d,j):nt.links.new(a.outputs[i],d.inputs[j])
link(tex,'Color',bs,'Base Color');link(tex,'Color',em,'Color');link(em,0,mixn,1);link(bs,0,mixn,2);link(mixn,0,outn,0)
# A thin warm rim on the lit silhouette, as in the painted turnaround.
# Use the actual geometric facing so highlights travel across the turning model.
geo=nt.nodes.new('ShaderNodeNewGeometry');geo.location=(-1100,300)
screen=nt.nodes.new('ShaderNodeVectorTransform');screen.vector_type='NORMAL';screen.convert_from='WORLD';screen.convert_to='CAMERA';screen.location=(-890,350);link(geo,'Normal',screen,'Vector')
light=nt.nodes.new('ShaderNodeVectorMath');light.operation='DOT_PRODUCT';light.inputs[1].default_value=(-.78,.63,.02);light.location=(-680,370);link(screen,'Vector',light,0)
facing=nt.nodes.new('ShaderNodeVectorMath');facing.operation='DOT_PRODUCT';facing.location=(-865,570);link(geo,'Incoming',facing,0);link(geo,'Normal',facing,1)
absolute=nt.nodes.new('ShaderNodeMath');absolute.operation='ABSOLUTE';absolute.location=(-660,580);link(facing,'Value',absolute,0)
def rampnode(node,output,p0,p1,a,b,loc):
 r=nt.nodes.new('ShaderNodeValToRGB');r.location=loc;r.color_ramp.interpolation='EASE'
 for e,pos,val in zip(r.color_ramp.elements,(p0,p1),(a,b)):e.position=pos;e.color=(val,val,val,1)
 link(node,output,r,0);return r
edge=rampnode(absolute,0,.075,.31,.88,0,(-460,610));sun=rampnode(light,'Value',.10,.74,.02,1,(-460,390))
rim=nt.nodes.new('ShaderNodeMath');rim.operation='MULTIPLY';rim.location=(-200,520);link(edge,0,rim,0);link(sun,0,rim,1)
oi=nt.nodes.new('ShaderNodeObjectInfo');lvl=nt.nodes.new('ShaderNodeMath');lvl.operation='MULTIPLY';link(oi,'Color',lvl,0);link(rim,0,lvl,1)
accent=nt.nodes.new('ShaderNodeMixRGB');accent.location=(0,400);accent.inputs[2].default_value=(1.18,.98,.80,1)
link(lvl,0,accent,0);link(tex,'Color',accent,1);link(accent,0,em,'Color')
nt.nodes.active=tex
for o in hero:
 o.data.materials.append(mat);n=o.name.lower()
 val=.18 if any(w in n for w in ('buckle','ey','keeper','patch','stud','welt','flap','brass','fish','ear •','strap stud','toe','tongue')) else (.28 if 'temple' in n or 'fringe' in n or 'rolled throat' in n else .46 if 'boot' in n else 1.)
 if 'vest •' in n or 'rolled throat' in n or 'rear visor' in n:val=min(val,.16)
 o.color=(val,val,val,1)
# Restore an anatomically aligned rest skeleton without transforming the mesh bind pose.
b.context.view_layer.objects.active=rig;b.ops.object.mode_set(mode='EDIT')
eb=rig.data.edit_bones
def align(n,p,q):eb[n].head=xyz(p);eb[n].tail=xyz(q)
align('hips',(221,793,291),(221,792,246));align('spine',(221,792,246),(221,792,213));align('chest',(221,792,213),(221,792,178));align('neck',(221,792,178),(221,790,155));align('head',(221,790,155),(221,790,35))
for k in (-1,1):
 su='.L' if k>0 else '.R'
 def a(n,p,q):align(n+su,(221+k*p[0],*p[1:]),(221+k*q[0],*q[1:]))
 a('clavicle',(0,792,181),(44,791,193));a('upper_arm',(44,791,193),(87,790,195));a('forearm',(87,790,195),(130,787,198));a('hand',(130,787,198),(154,786,199))
 for j,d in enumerate([186,190,187,181]):
  y=774.2+j*7.7;a('digit'+str(j+1),(153,y,199),(d,y,202))
 a('thumb',(143,776,203),(164,762,210));a('thigh',(25,793,289),(37,797,359));a('shin',(37,797,359),(44,801,420));a('foot',(44,801,420),(58,745,450))
b.ops.object.mode_set(mode='OBJECT')
cam=s.camera
def look(cam,p):cam.rotation_euler=(Vector(p)-cam.location).to_track_quat('-Z','Y').to_euler()
def aim(pos,center=(0,0,2.22),scale=5.11):
 cam.location=pos;look(cam,center);cam.data.ortho_scale=scale
aim((-7.5,-10,3.18))
s.render.use_freestyle=True
ls=b.context.view_layer.freestyle_settings.linesets
ls=ls[0] if len(ls) else ls.new('Illustration • contour')
if not ls.linestyle:ls.linestyle=b.data.linestyles.new('Fine sepia outline')
ls.select_crease=False;ls.select_border=True;ls.select_silhouette=True;ls.linestyle.color=(.067,.035,.035);ls.linestyle.alpha=.58;ls.linestyle.thickness=.68
for a in b.context.screen.areas:
 if a.type=='VIEW_3D':
  sp=a.spaces.active;sp.region_3d.view_rotation=cam.rotation_euler.to_quaternion();sp.region_3d.view_distance=7.7;sp.region_3d.view_location=(0,0,2.22);sp.shading.color_type='TEXTURE'
for o in hero:
 assert all(v.groups for v in o.data.vertices)
tris=sum(sum(len(f.vertices)-2 for f in o.data.polygons) for o in hero);print('V3 TRIANGLES',tris)
ground=next(n for n in s.world.node_tree.nodes if n.type=='BACKGROUND');ground.inputs[0].default_value=(.033,.041,.064,1);ground.inputs[1].default_value=1
b.data.texts.new('Artist paint regions.json').write(json.dumps(specs))
eq.hide_render=True;eq.hide_viewport=True
s.render.filepath='//../review/portrait.png';b.context.preferences.filepaths.save_version=0
b.ops.object.select_all(action='DESELECT');b.context.view_layer.objects.active=rig
b.ops.wm.save_as_mainfile(filepath=str(out/'source/angler-v3.blend'))
# Export portable base colour; studio ramps remain in the native file.
link(bs,0,outn,0);eq.hide_render=False;eq.hide_viewport=False
for m in b.data.materials:
 if m==mat or not m.use_nodes:continue
 bs0=next((n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED'),None);on=next((n for n in m.node_tree.nodes if n.type=='OUTPUT_MATERIAL'),None)
 if bs0 and on:m.node_tree.links.new(bs0.outputs[0],on.inputs[0])
b.ops.object.select_all(action='DESELECT')
for obj in hero+[rig]+list(eq.objects):obj.select_set(True)
b.ops.export_scene.gltf(filepath=str(out/'export/angler-v3.glb'),use_selection=True,export_animations=False)
b.ops.wm.open_mainfile(filepath=str(out/'source/angler-v3.blend'))
s=b.context.scene;cam=s.camera;rig=b.data.objects['Angler | skeleton'];pb=rig.pose.bones['head']
for name,pos,headyaw in [('front',(0,-10,2.22),0),('portrait',(-10.4,-8.1,2.86),-12),('cheek-quarter',(6,-10,3.04),0),('side',(10,0,2.22),0),('side-study',(10,-.35,2.40),12),('back',(0,10,2.22),0),('rear-quarter',(9,5.6,2.80),0),('loadout',(3.1,-11,3.3),0)]:
 # Reference studies turn the head independently of the torso. The source file,
 # game export, and cardinal inspection views all remain in the neutral bind pose.
 axis=pb.bone.matrix_local.to_3x3().inverted()@Vector((0,0,1))
 rest=pb.bone.matrix_local
 turn=Matrix.Translation(rest.translation)@Matrix.Rotation(math.radians(headyaw),4,'Z')@Matrix.Translation(-rest.translation)
 if headyaw==-12:
  hinge=Vector((0,.06,3.25))
  turn=turn@Matrix.Translation(hinge)@Matrix.Rotation(math.radians(7.0),4,'Y')@Matrix.Rotation(math.radians(-2),4,'X')@Matrix.Translation(-hinge)
 pb.matrix_basis=rest.inverted()@turn@rest
 aim(pos)
 if name=='loadout':
  b.data.collections['08 • Detachable equipment'].hide_render=False;aim(pos,(.30,0,2.22),5.72)
 s.render.filepath=str(out/'review'/(name+'.png'));b.ops.render.render(write_still=True)
