import bpy, math, os
from mathutils import Vector
from math import sin,cos,pi
b=bpy
b.ops.wm.read_factory_settings(use_empty=True)
s=b.context.scene
def group(n):
 global col
 col=b.data.collections.new(n);s.collection.children.link(col)
def mat(n,h):
 rgb=[int(h[i:i+2],16)/255 for i in (0,2,4)]
 c=tuple(((v+.055)/1.055)**2.4 if v>.04045 else v/12.92 for v in rgb)+(1,)
 m=b.data.materials.new(n);m.diffuse_color=c;m.use_nodes=True
 next(x for x in m.node_tree.nodes if x.type=='BSDF_PRINCIPLED').inputs['Base Color'].default_value=c
 return m
skin,ear,hair,h2,ink,white,iris,cap,seam,vest,hood,navy,tee,leather,dark,gold,sole,aqua= [mat(*v.split(':')) for v in 'Honey:F2AD70 Blush:D88758 Espresso:35282D Cocoa:463338 Ink:251F2B Pearl:FFF6E4 Hazel:785040 Canvas:F4DCB4 Topstitch:C7A27D Indigo:365C77 DeepSea:29465F Denim:354659 Linen:FFEDD6 Saddle:9C6138 Hide:493B40 Brass:F0BB67 Crepe:D99B59 Lagoon:8BC7CA'.split()]
def finish(o,n,m):
 for c in list(o.users_collection):c.objects.unlink(o)
 col.objects.link(o);o.name=n;o.data.materials.append(m);return o
def orb(n,p,sc,m):
 small=max(sc)<.25
 b.ops.mesh.primitive_uv_sphere_add(segments=10 if small else 16,ring_count=6 if small else 9,location=p);o=b.context.object;o.scale=sc
 for f in o.data.polygons:f.use_smooth=True
 return finish(o,n,m)
def box(n,p,d,m,r=.04):
 b.ops.mesh.primitive_cube_add(size=1,location=p);o=b.context.object;o.dimensions=d;b.ops.object.transform_apply(location=False,rotation=False,scale=True)
 mod=o.modifiers.new('Rounded corners','BEVEL');mod.width=r;mod.segments=2;o.modifiers.new('Face normals','WEIGHTED_NORMAL')
 return finish(o,n,m)
def mesh(n,v,f,m):
 me=b.data.meshes.new(n);me.from_pydata(v,[],f);me.update();o=b.data.objects.new(n,me);col.objects.link(o);me.materials.append(m)
 for p in me.polygons:p.use_smooth=True
 return o
def rings(n,rows,m,N=16,a=0,end=2*pi):
 closed=abs(end-a-2*pi)<.00001;K=N if closed else N+1;v=[]
 for z,x,y,w,d in rows:
  for i in range(K):
   t=a+(end-a)*i/N;v.append((x+w*sin(t),y-d*cos(t),z))
 f=[(j*K+i,j*K+(i+1)%K,(j+1)*K+(i+1)%K,(j+1)*K+i) for j in range(len(rows)-1) for i in range(N)]
 if closed:f += [tuple(reversed(range(K))),tuple(range(len(v)-K,len(v)))]
 o=mesh(n,v,f,m)
 if not closed:
  mod=o.modifiers.new('Fabric thickness','SOLIDIFY');mod.thickness=.018
 return o
def stroke(n,pts,m,r):
 c=b.data.curves.new(n,'CURVE');c.dimensions='3D';c.bevel_depth=r;c.bevel_resolution=0;c.resolution_u=3
 sp=c.splines.new('BEZIER');sp.bezier_points.add(len(pts)-1)
 for bp,p in zip(sp.bezier_points,pts):bp.co=p;bp.handle_left_type=bp.handle_right_type='AUTO'
 o=b.data.objects.new(n,c);col.objects.link(o);c.materials.append(m);return o
def tube(n,p,q,r1,r2,m):
 p,q=Vector(p),Vector(q);delta=q-p;b.ops.mesh.primitive_cone_add(vertices=12,radius1=r1,radius2=r2,depth=delta.length,location=(p+q)/2);o=b.context.object;o.rotation_euler=delta.to_track_quat('Z','Y').to_euler()
 for f in o.data.polygons:f.use_smooth=True
 mod=o.modifiers.new('Rolled edge','BEVEL');mod.width=.015;mod.segments=1;return finish(o,n,m)
group('01 • Face')
rings('Head | sculpted jaw',[(z,0,y,w,d) for z,y,w,d in [(3.04,-.035,.19,.22),(3.1,-.04,.36,.31),(3.22,-.03,.53,.408),(3.39,0,.62,.465),(3.64,.012,.653,.501),(3.9,.025,.655,.51),(4.15,.025,.58,.455),(4.29,.02,.38,.34),(4.34,.02,.12,.12)]],skin)
orb('Neck',(0,0,3.01),(.18,.18,.25),skin)
for k in (-1,1):
 orb('Ear',(k*.625,.005,3.46),(.148,.117,.197),skin);orb('Ear | concha',(k*.674,-.091,3.465),(.079,.03,.119),ear)
 for n,x,y,z,sc,m in [('Lash rim',.252,-.449,3.635,(.151,.055,.178),ink),('Eye',.251,-.463,3.623,(.143,.054,.16),white),('Iris',.24,-.505,3.622,(.088,.029,.135),iris),('Pupil',.24,-.524,3.633,(.062,.018,.102),ink),('Catchlight',.215,-.542,3.689,(.029,.009,.032),white)]:
  o=orb(n,(k*x,y,z),sc,m);o.rotation_euler.z=k*.28
 stroke('Brow',[(k*.12,-.475,3.833),(k*.25,-.455,3.855),(k*.377,-.39,3.841)],hair,.024)
orb('Nose',(0,-.455,3.464),(.059,.067,.054),skin)
stroke('Mouth', [(-.096,-.451,3.321),(0,-.457,3.315),(.092,-.451,3.323)],leather,.009)
group('02 • Swept hair')
orb('Hair | back volume',(0,.16,3.8),(.676,.475,.607),hair)
def lock(n,rows,m):
 return rings(n,rows,m,10)
for k in (-1,1):
 for j in range(4):
  y=-.23+j*.17
  lock('Layered side lock',[(3.34+.044*j,k*(.60+.047*j),y+.08,.009,.009),(3.55+.035*j,k*.59,y,.104,.116),(3.82,k*.566,y-.015,.145,.14),(4.04,k*.49,y,.116,.12)],h2 if j==1 else hair)
for i,(x,z,rx,tx) in enumerate([(-.44,3.67,.19,-.63),(-.22,3.81,.235,-.56),(.10,3.71,.228,-.105),(.36,3.81,.165,.46),(.48,3.72,.13,.65)]):
 y=-.485+.26*abs(x)
 lock('Fringe | swept point',[(z,tx,y-.035,.006,.006),(z+.09,tx*.72+x*.28,y-.033,rx*.47,.058),(3.987,x,y,rx,.102),(4.13,x+.035,y+.055,rx*.79,.096),(4.19,x+.026,y+.12,rx*.32,.05)],h2 if i in (1,3) else hair)
group('03 • Backward ball cap')
rows=[(4.007,0,.03,.701,.558),(4.055,0,.03,.715,.566),(4.17,0,.03,.699,.558),(4.32,0,.03,.637,.518),(4.45,0,.03,.516,.425),(4.545,0,.03,.352,.3),(4.60,0,.03,.139,.12),(4.612,0,.03,.025,.022)]
rings('Panelled canvas crown',rows,cap)
for t in [-2.48,-1.10,1.10,2.48,pi]:
 stroke('Felled panel seam',[(x+(w+.002)*sin(t),y-(d+.002)*cos(t),z) for z,x,y,w,d in rows],seam,.006)
o=orb('Rear curved visor',(0,.556,4.01),(.707,.572,.051),cap);o.rotation_euler.x=-.145
orb('Crown button',(0,.03,4.617),(.081,.075,.034),seam)
orb('Front adjustment opening',(0,-.521,4.073),(.255,.023,.113),hair)
box('Adjustment strap',(0,-.552,4.031),(.52,.046,.081),leather,.024)
box('Strap keeper',(-.144,-.58,4.031),(.041,.019,.082),gold,.009)
for x in [.04,.108,.175]:orb('Strap eyelet',(x,-.576,4.031),(.011,.005,.011),dark)
group('04 • Shirt and vest')
body=[(2.10,0,0,.443,.271),(2.18,0,0,.46,.286),(2.43,0,0,.403,.265),(2.72,0,0,.468,.282),(2.835,0,.008,.452,.25),(2.91,0,0,.214,.177)]
rings('Linen undershirt',body,tee)
vrows=[(z+.018,x,y,w+.033,d+.024) for z,x,y,w,d in body]
rings('Open fishing vest',vrows,vest,24,.30,2*pi-.30)
for k in [-1,1]:
 stroke('Bound placket',[(k*(w+.003)*sin(.30),y-d*cos(.30)-.005,z) for z,x,y,w,d in vrows],hood,.014)
 stroke('Welt pocket',[(k*.37,-.211,2.43),(k*.285,-.256,2.326)],hood,.022)
 stroke('Hood folded collar',[(k*.087,-.292,2.68),(k*.193,-.249,2.829),(k*.347,-.141,2.946),(k*.332,.072,2.964),(k*.18,.241,2.906),(0,.282,2.89)],hood,.071)
orb('Hood | draped back',(0,.225,2.738),(.403,.179,.255),hood)
def fish(x,y,z,sz,m):
 orb('Fish patch | body',(x,y,z),(.076*sz,.015,.04*sz),m)
 mesh('Fish patch | tail',[(x-.055*sz,y,z),(x-.112*sz,y,z+.045*sz),(x-.112*sz,y,z-.045*sz)],[(0,1,2)],m)
 orb('Patch eye',(x+.042*sz,y-.015,z+.009*sz),(.008,.006,.008),ink)
fish(.253,-.265,2.651,.85,gold)
fish(0,.577,4.132,1.65,vest)
group('05 • Sleeves and hands')
for k in [-1,1]:
 def arm(n,a,c,r,t,m):
  tube(n,(k*a,0,2.717),(k*c,0,2.717),r,t,m)
 arm('Bare forearm',.64,1.23,.144,.113,skin);arm('Short sleeve',.425,.818,.206,.178,tee);arm('Turned sleeve edge',.757,.831,.185,.184,cap)
 arm('Gauntlet',1.141,1.353,.153,.139,dark);arm('Wrist binding',1.15,1.202,.161,.158,ink)
 orb('Fingerless mitt',(k*1.431,-.006,2.716),(.199,.145,.083),dark)
 for j in range(4):
  y=-.097+j*.062;L=[.139,.157,.144,.114][j]
  orb('Exposed fingertip',(k*(1.55+L*.34),y,2.714),(L,.037,.045),skin)
 o=orb('Thumb',(k*1.453,-.14,2.67),(.106,.058,.053),skin);o.rotation_euler.z=-k*.45
group('06 • Belt and shorts')
rings('Shorts | seat',[(1.62,0,.014,.32,.097),(1.71,0,.008,.413,.18),(1.90,0,0,.452,.255),(2.106,0,0,.421,.262)],navy)
rings('Leather belt',[(1.986,0,0,.456,.281),(2.09,0,0,.451,.281)],leather)
box('Brass buckle',(0,-.29,2.039),(.206,.052,.136),gold,.024);box('Buckle inset',(0,-.32,2.039),(.144,.013,.081),dark,.013);box('Prong',(.033,-.335,2.04),(.088,.014,.017),gold,.006)
for k in [-1,1]:
 x=k*.266
 rings('Tailored short leg',[(1.29,k*.308,0,.247,.254),(1.48,k*.297,0,.236,.258),(1.74,x,0,.234,.267),(1.91,k*.226,0,.226,.253)],navy)
 rings('Turned shorts cuff',[(1.28,k*.31,0,.254,.261),(1.402,k*.302,0,.252,.267)],seam)
 box('Belt loop',(k*.285,-.22,2.039),(.048,.041,.122),sole,.012)
 o=box('Hip pocket',(k*.454,-.102,1.805),(.152,.299,.322),leather,.038);o.rotation_euler.y=-k*.105
 box('Pocket flap',(k*.481,-.119,1.905),(.153,.303,.119),sole,.029);orb('Pocket stud',(k*.493,-.272,1.907),(.024,.012,.024),gold)
group('07 • Boots and socks')
for k in [-1,1]:
 x=k*.334
 rings('Calf',[(.52,x,0,.134,.144),(.88,x,0,.152,.163),(1.018,x,-.009,.148,.153),(1.09,x,-.017,.151,.156),(1.16,x,-.008,.154,.158),(1.325,x,0,.171,.175)],skin)
 rings('Ribbed sock',[(.497,x,0,.147,.155),(.829,x,0,.159,.168),(.86,x,0,.153,.161)],tee)
 box('Crepe outsole',(x,-.079,.084),(.444,.651,.167),sole,.062)
 box('Boot | toe box',(x,-.104,.209),(.417,.601,.249),leather,.101)
 orb('Toe guard',(x,-.285,.213),(.201,.142,.113),sole)
 rings('Boot upper',[(.17,x,.014,.194,.216),(.36,x,.011,.185,.201),(.487,x,0,.158,.168),(.651,x,.008,.174,.171)],leather)
 rings('Padded boot collar',[(.484,x,.006,.189,.189),(.509,x,.006,.202,.196),(.672,x,.006,.199,.19),(.696,x,.006,.185,.18)],dark)
 box('Collar tab',(x+k*.117,-.151,.592),(.089,.051,.168),hair,.019)
 for z,y in [(.347,-.174),(.40,-.165)]:
  stroke('Waxed lace',[(x-.086,y,z),(x,y-.035,z+.01),(x+.086,y,z+.016)],dark,.013)
def discard(prefix):
 for o in list(b.data.objects):
  if o.name.startswith(prefix):b.data.objects.remove(o,do_unlink=True)
discard(('Lash rim','Eye','Iris','Pupil','Catchlight','Brow','Mouth','Fringe','Layered side','Bare forearm','Exposed fingertip','Fingerless mitt','Thumb','Toe guard','Waxed lace'))
col=b.data.collections['01 • Face']
head=b.data.objects['Head | sculpted jaw']
def fy(x,z):
 ok,loc,*_=head.ray_cast(Vector((x,-2,z)),Vector((0,1,0)))
 return loc.y if ok else -.4
def applique(n,poly,m,offset):
 x=sum(i for i,j in poly)/len(poly);z=sum(j for i,j in poly)/len(poly)
 points=[(x,z)]+poly
 o=mesh(n,[(i,fy(i,j)-offset,j) for i,j in points],[(0,i+1,(i+1)%len(poly)+1) for i in range(len(poly))],m)
 if o.data.polygons[0].normal.y>0:o.data.flip_normals()
 return o
def oval(n,x,z,w,h,m,off):
 return applique(n,[(x+w*cos(t*pi/8),z+h*sin(t*pi/8)) for t in range(16)],m,off)
for k in [-1,1]:
 def sided(n,coords,m,off):return applique(n,[(k*x,z) for x,z in coords],m,off)
 eye=[(.104,3.66),(.146,3.733),(.23,3.779),(.331,3.783),(.418,3.747),(.411,3.625),(.374,3.547),(.299,3.509),(.214,3.515),(.141,3.559)]
 sided('Eye | ink silhouette',eye,ink,.012)
 sided('Eye | ivory',[(.26+(x-.26)*.897,3.631+(z-3.641)*.887) for x,z in eye],white,.022)
 oval('Eye | chestnut',k*.256,3.637,.092,.117,iris,.034)
 oval('Eye | dark brown',k*.252,3.65,.069,.099,ink,.046)
 oval('Eye | glint',k*.228,3.704,.027,.03,white,.055)
 sided('Brow | angled',[(.105,3.808),(.31,3.874),(.434,3.862),(.324,3.912),(.157,3.877)],hair,.025)
 oval('Cheek | apricot',k*.429,3.441,.07,.027,ear,.009)
applique('Canvas cheek strip',[(.338,3.408),(.443,3.448),(.48,3.381),(.371,3.342)],cap,.024)
for x in [.369,.435]:oval('Bandage perforation',x,3.375+(x-.369)*.52,.007,.007,seam,.033)
lip=[(-.121,3.323),(-.052,3.305),(.028,3.31),(.131,3.347),(.106,3.317),(.029,3.285),(-.055,3.288)]
mouth=applique('Expression | smile',lip,dark,.016);mouth.shape_key_add(name='Basis')
for name,sx,sz in [('Reel effort',.55,2.2),('Victory grin',1.32,1.65)]:
 key=mouth.shape_key_add(name=name)
 for v in key.data:
  x,y,z=v.co;x*=sx;z=3.315+(z-3.315)*sz;v.co=(x,fy(x,z)-.017,z)
col=b.data.collections['02 • Swept hair']
def blade(name,base,mid,tip,w,d,m):
 A,B,C=map(Vector,(base,mid,tip));right=Vector((w,0,0));front=Vector((0,-d,0))
 v=[A-right*.66,A+front*.6,A+right*.66,A-front*.7,B-right,B+front,B+right,B-front*.7,C]
 f=[(0,3,2,1)]+[(i,(i+1)%4,4+(i+1)%4,4+i) for i in range(4)]+[(4+i,4+(i+1)%4,8) for i in range(4)]
 o=mesh(name,v,f,m);o.data.flip_normals()
 for p in o.data.polygons:p.use_smooth=False
for k in [-1,1]:
 for j in range(4):
  y=-.23+j*.169
  blade('Temple | jagged lock',(k*.49,y,4.065),(k*.585,y-.035,3.78-j*.025),(k*(.568+.056*j),y+.054,3.413+.048*j),.139,.125,hair if j%2==0 else h2)
for x,z,tx,w,y in [(-.48,3.749,-.767,.172,-.335),(-.274,3.78,-.573,.217,-.416),(.079,3.698,-.094,.223,-.488),(.36,3.827,.47,.153,-.415),(.506,3.735,.697,.14,-.315)]:
 blade('Fringe | chisel lock',(x+.07,y+.10,4.153),(x,y,3.968),(tx,y-.046,z),w,.099,hair if x<.2 else h2)
for j in range(7):
 t=(j-3)*.38;x=.57*sin(t);y=.13+.403*cos(t)
 blade('Nape | swept tuft',(x,y-.05,3.91),(x,y+.015,3.59),(x*1.19+.037,y+.027,3.295+.115*abs(sin(t))),.147,.087,h2 if j in [1,5] else hair)
col=b.data.collections['04 • Shirt and vest']
for k in [-1,1]:
 stroke('Vest | hem binding',[(k*.146,-.279,2.154),(k*.299,-.235,2.15),(k*.432,-.111,2.159)],hood,.018)
 stroke('Vest | pocket facing',[(k*.271,-.251,2.333),(k*.376,-.184,2.45)],vest,.019)
 stroke('Hood cord',[(k*.125,-.309,2.756),(k*.132,-.311,2.665),(k*.11,-.303,2.599)],cap,.009)
 tube('Cord tip',(k*.11,-.303,2.598),(k*.107,-.304,2.56),.012,.012,gold)
o=box('Zip pull',(.147,-.30,2.193),(.038,.019,.066),gold,.007);o.rotation_euler.y=-.22
def badge(n,x,y,z,w,m,back=False):
 outline=[(-.99,.51),(-.96,-.49),(-.51,-.16),(-.18,-.42),(.34,-.40),(.8,-.17),(1,0),(.75,.23),(.36,.38),(.10,.62),(-.12,.38),(-.45,.24),(-.53,.12)]
 v=[(x+a*w,y,z+d*w) for a,d in outline];o=mesh(n,v,[tuple(range(len(v)))],m)
 if o.data.polygons[0].normal.y*(1 if back else -1)<0:o.data.flip_normals()
 orb(n+' | eye',(x+.50*w,y+(.005 if back else -.005),z+.09*w),(.009,.006,.009),cap if back else hood)
discard(('Fish patch','Patch eye'))
badge('Embroidered fry',.266,-.279,2.667,.074,gold)
col=b.data.collections['03 • Backward ball cap']
badge('Bluegill cap badge',0,.604,4.168,.151,vest,True)
col=b.data.collections['05 • Sleeves and hands']
for k in [-1,1]:
 # Cross-sections continue through the elbow beneath the sleeve.
 arm=rings('Arm | elbow loops',[(d,0,0,ry,rz) for d,ry,rz in [(.40,.158,.159),(.65,.161,.148),(.818,.155,.145),(.893,.144,.133),(.95,.143,.132),(1.02,.147,.134),(1.19,.127,.114),(1.30,.108,.101)]],skin,12)
 for v in arm.data.vertices:
  a,c,d=v.co;v.co=(k*d,a,2.717+k*c)
 orb('Fingerless palm',(k*1.445,-.006,2.712),(.221,.166,.098),dark)
 for j in range(4):
  y=-.126+j*.079;l=[.168,.185,.169,.131][j]
  orb('Finger sleeve',(k*1.553,y,2.714),(.101,.042,.055),dark)
  orb('Fingertip',(k*(1.57+l*.50),y*1.06,2.70),(l*.68,.038,.044),skin)
 o=orb('Thumb leather',(k*1.421,-.136,2.68),(.107,.068,.063),dark);o.rotation_euler.z=-k*.52
 o=orb('Thumb tip',(k*1.49,-.194,2.652),(.084,.055,.05),skin);o.rotation_euler.z=-k*.52
col=b.data.collections['07 • Boots and socks']
for o in col.objects:
 if o.name.startswith(('Crepe','Boot |')):
  o.scale.x*=1.18;o.scale.y*=1.15
 if o.name.startswith('Boot |'):o.data.materials[0]=dark
for k in [-1,1]:
 x=k*.334
 for z,y in [(.326,-.199),(.415,-.147)]:
  box('Instep leather strap',(x,y,z),(.33,.092,.06),leather,.018)
  box('Boot buckle',(x+k*.117,y-.046,z),(.059,.019,.059),gold,.011)
col=b.data.collections['06 • Belt and shorts']
badge('Tackle pouch badge',-.456,-.267,1.811,.061,aqua)
group('08 • Detachable equipment')
def socket(n,p):
 o=b.data.objects.new(n,None);col.objects.link(o);o.location=p;o.empty_display_size=.08;return o
def adopt(root,objects):
 b.context.view_layer.update()
 for o in objects:
  if o!=root:
   w=o.matrix_world.copy();o.parent=root;o.matrix_world=w
net=socket('Net | grip socket',(-.36,.362,2.13))
P=Vector((-.36,.362,2.13));U=Vector((.54,0,.842)).normalized();V=Vector((U.z,0,-U.x));C=P+U*1.04
tube('Net | ash handle',P,P+U*.84,.045,.038,leather)
def loop_pos(t,layer):
 return C+V*(.265*layer*cos(t))+U*(.33*layer*sin(t))+Vector((0,.25*(1-layer),0))
for i in range(16):
 a=i*pi/8;d=(i+1)*pi/8
 tube('Net | golden hoop',loop_pos(a,1),loop_pos(d,1),.023,.023,sole)
 for j in range(3):
  layer=1-j*.28;shift=(j%2)*pi/16
  for step in [-1,1]:
   p=loop_pos(a+shift,layer);q=loop_pos(a+shift+step*pi/16,layer-.28)
   stroke('Net | knotted twine',[p,q],cap,.007)
stroke('Net | gathered foot',[loop_pos(i*pi/8,.16) for i in range(17)],seam,.008)
adopt(net,list(col.objects))
rod=socket('Rod | grip socket',(2.31,-.033,.36));before=set(col.objects)
P=Vector(rod.location)
def rodp(z):return P+Vector((-.23*(z/3.25)**2,0,z))
tube('Rod | wooden butt',rodp(-.29),rodp(.43),.057,.051,leather)
for z in [-.29,.08,.41]:tube('Rod | ferrule',rodp(z),rodp(z+.04),.059,.059,gold)
for i in range(7):
 z=.45+i*.40;tube('Rod | tapered graphite',rodp(z),rodp(z+.4),.037-i*.0042,.033-i*.0042,vest)
 if i%2==0:
  p=rodp(z+.33)
  stroke('Rod | guide ring',[p+Vector((.032+.035*cos(j*pi/4),0,.039*sin(j*pi/4))) for j in range(9)],gold,.009)
tube('Reel | mount',rodp(.21),rodp(.21)+Vector((.118,0,0)),.025,.023,dark)
p=rodp(.19)+Vector((.141,0,0))
tube('Reel | spool',p+Vector((0,-.069,0)),p+Vector((0,.065,0)),.084,.084,hood)
for y in [-.072,.066]:
 tube('Reel | brass rim',p+Vector((0,y,0)),p+Vector((0,y+.013,0)),.102,.102,gold)
stroke('Reel | crank',[p+Vector((0,-.09,0)),p+Vector((.065,-.103,.024)),p+Vector((.076,-.128,.024))],dark,.013)
orb('Reel | crank knob',p+Vector((.076,-.141,.024)),(.025,.03,.023),leather)
adopt(rod,set(col.objects)-before)
group('09 • Studio')
def aim(o,p):o.rotation_euler=(Vector(p)-o.location).to_track_quat('-Z','Y').to_euler()
b.ops.object.camera_add(location=(2.55,-11,4.12));cam=b.context.object;cam.name='Portrait • orthographic';aim(cam,(0,0,2.31));cam.data.type='ORTHO';cam.data.ortho_scale=5.46;s.camera=cam
for p,energy,size in [((-3,-5,7),480,5),((4,-3,5),310,4),((1,4,7),670,3)]:
 b.ops.object.light_add(type='AREA',location=p);o=b.context.object;o.data.energy=energy;o.data.shape='DISK';o.data.size=size;aim(o,(0,0,2.4));o.hide_set(True)
world=b.data.worlds.new('Slate studio');s.world=world;world.use_nodes=True;bg=next(n for n in world.node_tree.nodes if n.type=='BACKGROUND');bg.inputs[0].default_value=(.12,.156,.214,1);bg.inputs[1].default_value=.6
s.render.engine='BLENDER_EEVEE_NEXT'
s.view_settings.view_transform='Standard'
palette={skin:'EFA66E',vest:'365C7D',navy:'263B52',tee:'F4E6D1',leather:'875735',sole:'D6A05E',ink:'292A32',aqua:'87C9D6',hair:'30242A',h2:'443039',ear:'E89168',iris:'66412C'}
def lin(x):
 v=int(x,16)/255;return ((v+.055)/1.055)**2.4 if v>.04045 else v/12.92
for m in list(b.data.materials):
 if not m.use_nodes:continue
 nt=m.node_tree;bs=next((n for n in nt.nodes if n.type=='BSDF_PRINCIPLED'),None)
 if not bs:continue
 if m in palette:
  h=palette[m];m.diffuse_color=tuple(lin(h[i:i+2]) for i in (0,2,4))+(1,)
 c=m.diffuse_color[:];bs.inputs['Base Color'].default_value=c;bs.inputs['Roughness'].default_value=.88
 outnode=next(n for n in nt.nodes if n.type=='OUTPUT_MATERIAL')
 dif=nt.nodes.new('ShaderNodeBsdfDiffuse');rgb=nt.nodes.new('ShaderNodeShaderToRGB');ramp=nt.nodes.new('ShaderNodeValToRGB');em=nt.nodes.new('ShaderNodeEmission')
 dif.location=(-680,40);rgb.location=(-470,40);ramp.location=(-240,40);em.location=(30,40);bs.location=(20,-180);outnode.location=(250,40)
 cr=ramp.color_ramp;cr.interpolation='EASE'
 for idx,(pos,mul) in enumerate([(.12,(.54,.49,.56)),(.28,(.54,.49,.56)),(.34,(.83,.81,.82)),(.61,(.83,.81,.82)),(.70,(1.04,1.01,.98))]):
  e=cr.elements[idx] if idx<2 else cr.elements.new(pos);e.position=pos;e.color=tuple(min(1,a*d) for a,d in zip(c,mul))+(1,)
 for src,dst in [(dif.outputs[0],rgb.inputs[0]),(rgb.outputs[0],ramp.inputs[0]),(ramp.outputs[0],em.inputs[0]),(em.outputs[0],outnode.inputs[0])]:nt.links.new(src,dst)
bg.inputs[0].default_value=(.062,.093,.135,1);bg.inputs[1].default_value=.9
s.render.resolution_x=800;s.render.resolution_y=880;s.render.resolution_percentage=100
if hasattr(s,'eevee'):
 s.eevee.taa_render_samples=32
 if hasattr(s.eevee,'use_gtao'):s.eevee.use_gtao=True
group('00 • Skeleton')
armdata=b.data.armatures.new('Angler • deformation bones');rig=b.data.objects.new('Angler | skeleton',armdata);col.objects.link(rig);b.context.view_layer.objects.active=rig;rig.select_set(True);b.ops.object.mode_set(mode='EDIT')
def bone(n,h,t,parent=None):
 e=armdata.edit_bones.new(n);e.head=h;e.tail=t
 if parent:e.parent=armdata.edit_bones[parent]
bone('root',(0,0,0),(0,0,.28))
bone('hips',(0,0,1.76),(0,0,2.13),'root');bone('spine',(0,0,2.13),(0,0,2.47),'hips');bone('chest',(0,0,2.47),(0,0,2.89),'spine');bone('neck',(0,0,2.89),(0,0,3.13),'chest');bone('head',(0,0,3.13),(0,0,4.51),'neck')
for k,suf in [(-1,'.R'),(1,'.L')]:
 def branch(n,h,t,par):
  bone(n+suf,(k*h[0],h[1],h[2]),(k*t[0],t[1],t[2]),par)
 branch('clavicle',(0,0,2.77),(.43,0,2.717),'chest')
 for i,(n,x1,x2,par) in enumerate([('upper_arm',.43,.91,'clavicle'),('forearm',.91,1.31,'upper_arm'),('hand',1.31,1.56,'forearm')]):branch(n,(x1,0,2.717),(x2,0,2.717),par+suf)
 for j,l in enumerate([.168,.185,.169,.131]):
  y=-.126+j*.079;branch('digit'+str(j+1),(1.543,y,2.714),(1.57+l,y*1.06,2.696),'hand'+suf)
 branch('thumb',(1.39,-.114,2.685),(1.55,-.207,2.65),'hand'+suf)
 branch('thigh',(.265,0,1.82),(.33,-.02,1.09),'hips');branch('shin',(.33,-.02,1.09),(.334,0,.43),'thigh'+suf);branch('foot',(.334,0,.43),(.334,-.36,.16),'shin'+suf)
b.ops.object.mode_set(mode='OBJECT');armdata.display_type='STICK';rig.show_in_front=True
def blend(a,d,t):
 t=min(1,max(0,t));return [(a,1-t),(d,t)]
def weights(o,g,p,center):
 x,y,z=p;u=abs(x);suf='.L' if center.x>=0 else '.R';n=o.name
 if g in ['02','03'] or g=='01' and not n.startswith('Neck'):return [('head',1)]
 if g=='01':return blend('neck','head',(z-3.07)/.09)
 if g=='04':
  if n.startswith('Hood'):return [('chest',1)]
  if z>2.64 and u>.28:return blend('chest','clavicle'+('.L' if x>0 else '.R'),(u-.28)/.23*.76)
  return blend('spine','chest',(z-2.31)/.32) if z>2.29 else blend('hips','spine',(z-2.07)/.22)
 if g=='05':
  if n.startswith(('Thumb','Fingertip','Finger sleeve')):
   digit='thumb' if n.startswith('Thumb') else 'digit'+str(min(range(4),key=lambda j:abs(center.y-(-.126+j*.079)))+1)
   return blend('hand'+suf,digit+suf,(u-(1.39 if digit=='thumb' else 1.53))/.065)
  if u<.54:return blend('clavicle'+suf,'upper_arm'+suf,(u-.34)/.2)
  if u<1.14:return blend('upper_arm'+suf,'forearm'+suf,(u-.824)/.163)
  return blend('forearm'+suf,'hand'+suf,(u-1.254)/.11)
 if g=='06':
  if n.startswith(('Tailored','Turned shorts','Shorts |')):return blend('thigh'+('.L' if x>=0 else '.R'),'hips',(z-1.62)/.27)
  return [('hips',1)]
 if n.startswith(('Calf','Ribbed')):return blend('shin'+suf,'thigh'+suf,(z-1.013)/.154)
 return [('foot'+suf,1)]
def bakeobj(o):
 if o.type=='CURVE' or o.modifiers:
  b.ops.object.select_all(action='DESELECT');o.select_set(True);b.context.view_layer.objects.active=o;b.ops.object.convert(target='MESH')
b.context.view_layer.update()
hero=[]
for cg in sorted(b.data.collections,key=lambda c:c.name):
 g=cg.name[:2]
 if g not in [f'0{i}' for i in range(1,9)]:continue
 for o in list(cg.objects):
  if o.type not in ['MESH','CURVE']:continue
  bakeobj(o)
  if g=='08':continue
  hero.append(o);points=[o.matrix_world@v.co for v in o.data.vertices];center=sum(points,Vector())/len(points)
  for i,p in enumerate(points):
   for n,w in weights(o,g,p,center):
    if w>.00001:
     vg=o.vertex_groups.get(n) or o.vertex_groups.new(name=n);vg.add([i],w,'REPLACE')
  o.parent=rig;mod=o.modifiers.new('Deform • adventurer','ARMATURE');mod.object=rig
netmat=net.matrix_world.copy();net.parent=rig;net.parent_type='BONE';net.parent_bone='chest';b.context.view_layer.update();net.matrix_world=netmat
# Consolidate the net into one detachable mesh. Give the rod its own flex chain.
def join_parts(parts,name):
 b.ops.object.select_all(action='DESELECT')
 for obj in parts:obj.select_set(True)
 b.context.view_layer.objects.active=parts[0];b.ops.object.join();parts[0].name=name
 return parts[0]
join_parts(list(net.children),'Back net | complete')
parts=list(rod.children);rd=b.data.armatures.new('Rod • flex chain');rr=b.data.objects.new('Rod | casting rig',rd);b.data.collections['08 • Detachable equipment'].objects.link(rr);rr.parent=rod
b.context.view_layer.objects.active=rr;b.ops.object.mode_set(mode='EDIT')
def rbone(n,a,c,par=None):
 e=rd.edit_bones.new(n);e.head=a;e.tail=c
 if par:e.parent=rd.edit_bones[par]
r0=Vector(rod.location);rbb=[.45,1.15,1.85,2.55,3.25]
rbone('grip',(0,0,-.29),(0,0,.45))
for i in range(4):rbone('flex.'+str(i+1),rodp(rbb[i])-r0,rodp(rbb[i+1])-r0,'grip' if i==0 else 'flex.'+str(i))
rbone('crank',(.141,0,.19),(.141,-.125,.19),'grip')
b.ops.object.mode_set(mode='OBJECT')
for o in parts:
 w=o.matrix_world.copy();o.parent=rr;o.matrix_world=w
 for v in o.data.vertices:
  h=(w@v.co-r0).z
  nm='crank' if o.name.startswith('Reel | crank') else 'grip'
  if o.name.startswith(('Rod | tapered','Rod | guide')):
   i=min(3,max(0,int((h-.45)/.70)));nm='flex.'+str(i+1)
   ww=blend('grip' if i==0 else 'flex.'+str(i),nm,(h-rbb[i]+.16)/.32)
  else:ww=[(nm,1)]
  for n,amount in ww:
   if amount>.00001:(o.vertex_groups.get(n) or o.vertex_groups.new(name=n)).add([v.index],amount,'REPLACE')
shaft=join_parts(parts,'Rod and reel | skinned');mod=shaft.modifiers.new('Flex and reel','ARMATURE');mod.object=rr
tris=sum(sum(len(p.vertices)-2 for p in o.data.polygons) for o in hero);print('HERO TRIANGLES:',tris)
assert all(v.groups for o in hero for v in o.data.vertices)
probe=next(o for o in hero if o.name.startswith('Fingertip') and o.location.x>0)
def sample():
 b.context.view_layer.update();ob=probe.evaluated_get(b.context.evaluated_depsgraph_get());return ob.matrix_world@ob.data.vertices[0].co
src=sample();pb=rig.pose.bones['upper_arm.L'];pb.rotation_mode='XYZ';pb.rotation_euler.x=.55
assert (sample()-src).length>.2,'arm pose smoke test';pb.rotation_euler.x=0;b.context.view_layer.update()
for a in b.context.screen.areas:
 if a.type=='VIEW_3D':
  sp=a.spaces.active;sp.region_3d.view_rotation=cam.rotation_euler.to_quaternion();sp.region_3d.view_distance=7.35;sp.region_3d.view_location=(0,0,2.31);sp.region_3d.view_perspective='ORTHO';sp.shading.color_type='MATERIAL';sp.overlay.show_overlays=False
b.ops.object.select_all(action='DESELECT')
out=os.path.abspath('assets/characters/archive/angler-v2')
for folder in ('source','export','review'):os.makedirs(out+'/'+folder,exist_ok=True)
s.render.filepath='//../review/portrait.png'
b.context.preferences.filepaths.save_version=0
b.ops.wm.save_as_mainfile(filepath=out+'/source/angler-v2.blend')
# Export a portable base-colour rendition; the native file retains Eevee light ramps.
for m in b.data.materials:
 if not m.use_nodes:continue
 ns=m.node_tree.nodes;bs=next((n for n in ns if n.type=='BSDF_PRINCIPLED'),None);outn=next((n for n in ns if n.type=='OUTPUT_MATERIAL'),None)
 if bs and outn:m.node_tree.links.new(bs.outputs[0],outn.inputs[0])
b.ops.object.select_all(action='DESELECT')
for o in hero+[rig]+list(b.data.collections['08 • Detachable equipment'].objects):o.select_set(True)
b.ops.export_scene.gltf(filepath=out+'/export/angler-v2.glb',use_selection=True,export_animations=False,export_yup=True)
b.ops.wm.open_mainfile(filepath=out+'/source/angler-v2.blend')
s=b.context.scene;cam=s.camera
for title,pos in [('portrait',(3.8,-11,4.04)),('front',(0,-11,2.31)),('side',(11,0,2.31)),('back',(0,11,2.31)),('loadout',(2.6,-11,3.45))]:
 cam.location=pos;aim(cam,(0,0,2.31));cam.data.ortho_scale=5.63
 if title!='loadout':
  for o in b.data.objects['Rod | grip socket'].children_recursive:o.hide_render=True
 else:
  for o in b.data.objects['Rod | grip socket'].children_recursive:o.hide_render=False
  aim(cam,(.31,0,2.31));cam.data.ortho_scale=5.74
 s.render.filepath=out+'/review/'+title+'.png';b.ops.render.render(write_still=True)
