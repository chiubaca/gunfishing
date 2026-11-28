"""Bake the supplied concept's colours onto the model's independent UV islands.
Run by build_angler_v3.py with source, geometry recipe and atlas destination."""
import sys, json, math
import numpy as np
from PIL import Image,ImageDraw
from scipy.ndimage import distance_transform_edt
src=np.asarray(Image.open(sys.argv[1]).convert('RGB'),dtype=np.float32)
data=json.load(open(sys.argv[2])); W,H=data['size']
atlas=np.zeros((H,W,3),dtype=np.uint8)
maps={}
def texture(key,view,poly):
 tag=(key,view)
 if tag not in maps:
  pts=np.array(poly);lo=pts.min(0).astype(int)-2;hi=pts.max(0).astype(int)+3;w,h=hi-lo
  mask=Image.new('L',(w,h));ImageDraw.Draw(mask).polygon([tuple(v) for v in pts-lo],fill=255)
  mask=np.array(mask)>0;im=src[lo[1]:hi[1],lo[0]:hi[0]].copy()
  # Extend interior colours past the source boundary, never sample the sheet background.
  exterior=(im[:,:,2]>im[:,:,0]+7)&(im[:,:,2]<95)&(im[:,:,0]>31)&(im[:,:,1]<68)&(np.abs(im[:,:,1]-im[:,:,0])<12)
  mask &= ~exterior
  yy,xx=np.mgrid[lo[1]:hi[1],lo[0]:hi[0]];R,G,B=im.transpose(2,0,1)
  blue=(B>R*1.04)&(G>R*.97)
  cream=(R>145)&(G>109)&(B>78)&(R>=B)
  tan=(R>G*1.16)&(G>B*1.13)
  dark=(R<92)&(G<78)&(B<82)&(R>B*.87)
  def keep(a):
   nonlocal_mask=mask&a
   if nonlocal_mask.any():mask[:]=nonlocal_mask
  if key=='cap':
   keep(cream&(G>149)&(R>171)&(R-G<69))
  if key=='brim':
   keep((R>151)&(G>90)&(R>B*1.08))
  if key.startswith(('bang','hair mass','opening')):
   keep(dark)
  if key=='strap' and view==2:keep(tan&(R<165)&(G<122))
  if key.startswith('face') and view==2:
   keep(tan&(R>185)&(G>109)&(G<199)&(B<144))
  if key in ('face','mouth') and view==0:
   # Natural skin behind the separate bandage and mouth; one marking per surface.
   keep(~(((xx>247)&(yy>130)&(yy<151))|((xx>205)&(xx<238)&(yy>140)&(yy<148))))
  if key.startswith('hood') or key.startswith('vest leaf'):
   keep(blue & (R<148))
  if key.startswith(('shortleg','short seat')):keep(blue&(G<112))
  if key.startswith('shortroll'):keep((R>120)&(G>89)&(B>65)&(R<249))
  if key.startswith('sleeve'):keep(cream & ((R-G)<52))
  if key.startswith(('handpalm','handcuff')):keep(dark)
  if key.startswith(('finger','arm')) or key=='neck':keep(tan & (R>135)&(G<202)&(B<145))
  if key.startswith('sock'):keep((R>177)&(G>130)&(B>79)&(R-G<66))
  if key.startswith('case'):keep(tan & (R>70)&(R<230)&(B<135))
  if key.startswith('boot cuff'):keep(dark | (tan & (R<150)))
  if key=='belt cloth':keep(cream)
  if not mask.any():mask[:]=True
  iy,ix=distance_transform_edt(~mask,return_distances=False,return_indices=True);maps[tag]=(im[iy,ix],lo)
 return maps[tag]
def sample(key,v,coords,poly):
 im,lo=texture(key,v,poly);p=np.clip(coords-lo,0,np.array(im.shape[1::-1])-1.0001);x,y=p[...,0],p[...,1];i=x.astype(int);j=y.astype(int);a=(x-i)[...,None];b=(y-j)[...,None]
 return (1-b)*((1-a)*im[j,i]+a*im[j,i+1])+b*((1-a)*im[j+1,i]+a*im[j+1,i+1])
def bary(q,a,b,c):
 u=b-a;v=c-a;d=q-a;det=u[0]*v[1]-u[1]*v[0]
 if abs(det)<1e-8:return np.zeros((*q.shape[:-1],3))
 s=(d[...,0]*v[1]-d[...,1]*v[0])/det;t=(u[0]*d[...,1]-u[1]*d[...,0])/det
 return np.stack([1-s-t,s,t],axis=-1)
def shape(X,Y,points,soft=.44):
 inside=np.zeros(X.shape,dtype=bool);dist=np.full(X.shape,1e5)
 for a,b in zip(points,points[1:]+points[:1]):
  dx=b[0]-a[0];dy=b[1]-a[1];ex=X-a[0];ey=Y-a[1];t=np.clip((ex*dx+ey*dy)/(dx*dx+dy*dy+1e-12),0,1)
  dist=np.minimum(dist,(ex-t*dx)**2+(ey-t*dy)**2)
  if abs(dy)>.00001:inside^=((a[1]>Y)!=(b[1]>Y))&(X<a[0]+dx*ey/dy)
 return np.clip(.5+np.where(inside,1,-1)*np.sqrt(dist)/(2*soft),0,1)
def curve(points):
 p=np.array(points);out=[]
 for i in range(len(p)):
  a,b,c,d=p[(i-1)%len(p)],p[i],p[(i+1)%len(p)],p[(i+2)%len(p)]
  for t in (0,.25,.5,.75):
   out.append(tuple(.5*((2*b)+(-a+c)*t+(2*a-5*b+4*c-d)*t*t+(-a+3*b-3*c+d)*t**3)))
 return out
orbit=curve([(179,112),(180.5,106),(184,102.8),(190,101.1),(197,101.6),(202.8,104.7),(206.3,108.8),(207.9,119.4),(206.2,126.4),(202.7,129),(197,129.7),(190.1,128.6),(183.1,125),(180.3,120.6)])
lid=curve([(179.7,118.9),(178.2,113.5),(178.7,107.6),(181.8,103.3),(186,100.7),(190.3,99.8),(195,100.1),(200.4,102.6),(204.6,105.4),(207.9,110.2),(204.3,107.2),(199.6,104.3),(195.1,102.4),(189.9,102.1),(185.6,103.4),(182.2,106.7),(180,111.3)])
# Bake actual geometric cast shadows to the hand-painted atlas. Short contact
# shadows remain crisp at the hairline, pocket flap and rolled hems instead of
# spanning whole faces as interpolated vertex-darkening can.
sunvec=np.array([-.41,-.69,-.60]);sunvec/=np.linalg.norm(sunvec)
right=np.cross(sunvec,np.array([0.,0.,1.]));right/=np.linalg.norm(right);up=np.cross(right,sunvec);mat=np.stack([right,up,sunvec],axis=1)
mid=np.array([221,790,240]);resolution=2.6;shadow_size=1408
zbuff=np.full((shadow_size,shadow_size),-1e4,np.float32);hairbuf=zbuff.copy()
def proj(p):
 q=(p-mid)@mat;q[...,:2]=q[...,:2]*resolution+shadow_size/2
 return q
for sk,_,_,points,_,_ in data['faces']:
 pp=proj(np.array(points));ishead=sk.startswith(('bang','opening','hair mass','strap','cap','pigment:lock')) or sk=='brim'
 for j in range(1,len(pp)-1):
  tri=pp[[0,j,j+1]];x0,y0=np.floor(tri[:,:2].min(0)).astype(int).clip(0,shadow_size-1);x1,y1=np.ceil(tri[:,:2].max(0)).astype(int).clip(0,shadow_size-1)
  gy,gx=np.mgrid[y0:y1+1,x0:x1+1];bb=bary(np.stack([gx+.5,gy+.5],-1),*tri[:,:2]);height=np.where(bb.min(-1)>-1e-5,bb@tri[:,2],-1e4)
  block=zbuff[y0:y1+1,x0:x1+1];np.maximum(block,height,out=block)
  if ishead:
   block=hairbuf[y0:y1+1,x0:x1+1];np.maximum(block,height,out=block)
for face in data['faces']:
 key,box,q,xyz,nrm,lit=face;spec=data['specs'][key];u,v,w,h=box;q=np.array(q);xyz=np.array(xyz);nrm=np.array(nrm);lit=np.array(lit)
 yy,xx=np.mgrid[0:h,0:w];p=np.stack((xx+.5,yy+.5),-1)
 # Extend paint into the UV gutter by clamping barycentric coordinates.
 best=np.full((h,w),-1e6);pos=np.zeros((h,w,3));norm=pos.copy();lum=np.zeros((h,w,2))
 for k in range(1,len(q)-1):
  ids=[0,k,k+1];b=bary(p,*q[ids]);score=b.min(-1);sel=score>best
  b=np.maximum(b,0);b/=np.maximum(b.sum(-1,keepdims=True),1e-9)
  pos[sel]=(b@xyz[ids])[sel];norm[sel]=(b@nrm[ids])[sel];lum[sel]=(b@lit[ids])[sel];best[sel]=score[sel]
 x,y,z=pos.transpose(2,0,1);nx,ny,nz=norm.transpose(2,0,1)
 fo,bo,so=spec['transform'];F=np.stack((x*fo[0]+fo[1],z*fo[2]+fo[3]),-1)
 B=np.stack((x*bo[0]+bo[1],z*bo[2]+bo[3]),-1);S=np.stack((y*so[0]+so[1],z*so[2]+so[3]),-1)
 weights=[np.maximum(-ny,0)**3,np.maximum(ny,0)**3,np.abs(nx)**3]
 if key.startswith(('face','bang','mouth','ear','sideburn','forelock','opening','strap','cap','brim','hood')):
  # Use a single frontal illustration for the facial features instead of crossfading two eyes.
  if key.startswith(('face','mouth','bang','forelock','opening','strap','sideburn','ear')):
   weights[0]=np.clip((-.30-ny)*7,0,1);weights[2]=np.minimum(1-weights[0],weights[2]);weights[1]*=(1-weights[0])
 if key.startswith('arm') or key.startswith('hand') or key.startswith('finger'):
  weights[2]*=.18
 if key.startswith(('vest leaf','case','belt','short','boot','sole','arm','sock','knee','sleeve','hand','finger','hood','brim','hair mass','cap','strap')):
  # Prefer the describing view on broad front/back planes; side transitions
  # only around the silhouette, never across a buckle or garment graphic.
  a=np.clip((-ny-.24)/.52,0,1);d=np.clip((ny-.24)/.52,0,1)
  weights=[a,d,1-np.maximum(a,d)]
 if key.startswith('hood facing') or key in ['strap','opening'] or key.startswith('bang'):
  weights=[np.ones_like(x),np.zeros_like(x),np.zeros_like(x)]
 if key=='brim':
  # Bill top/underside: the broad neutral canvas from the side, not the ear or cap emblem.
  weights=[np.zeros_like(x),np.clip(ny*2,0,1),np.ones_like(x)*.7]
 if key.startswith('brim'):weights[1]+=np.maximum(nz,0)*.95
 if key.startswith('cap'):weights[0]+=np.maximum(-ny,0)*.25;weights[1]+=np.maximum(ny,0)*.25
 total=np.zeros((h,w));out=np.zeros((h,w,3))
 for i,(s,wgt,P) in enumerate(zip(spec['masks'],weights,[F,B,S])):
  if not s:continue
  if i==0:wgt=wgt+.001
  im=sample(key,i,P,s);out+=wgt[...,None]*im;total+=wgt
 col=out/np.maximum(total[...,None],1e-8)
 light=np.clip(.52-.24*nx-.29*ny+.40*nz,0,1)
 def shade(low,high,f):
  low=np.array(low);high=np.array(high);return low+(high-low)*f[...,None]
 if key.startswith('pigment:'):
  pigments={'smile':((155,90,51),(192,115,62)),'bluegill':((42,62,82),(59,94,123)),'gold fry':((200,137,76),(247,196,124)),'aqua fry':((104,151,164),(182,216,221)),'embroidered eye':((32,40,51),(57,62,68)),'cuff leather':((50,36,40),(87,59,57)),'brass':((160,101,60),(249,192,109)),'stitch':((124,84,66),(184,131,93)),'welt':((35,43,55),(71,82,91)),'button':((184,142,115),(248,217,188)),'ear rim':((192,110,75),(248,167,105)),'ear fold':((163,91,63),(223,142,88)),'saddle':((106,64,43),(170,108,63)),'flap':((117,66,40),(188,119,64))}
  pigments.update({'rear keeper':((143,91,52),(218,152,79)),'panel shoe':((77,49,43),(146,90,51)),'lock I':((40,28,31),(75,50,43)),'lock II':((36,26,30),(66,44,39)),'lock III':((44,30,32),(81,55,45)),'tongue':((54,42,43),(112,77,60)),'strap leather':((41,39,48),(86,76,75))})
  pigments.update({'pinna':((194,111,73),(251,163,96)),'binding':((135,99,76),(195,157,118)),'hood edge':((24,40,55),(47,63,77)),'hood shell':((36,57,79),(67,93,119)),'hood turn':((43,66,89),(87,113,137)),'hood lining':((75,90,103),(137,145,143)),'hood piping':((38,50,65),(88,100,108))})
  pigments['cap slide']=((148,103,76),(228,194,148))
  pigments['hanger tan']=((137,78,43),(223,151,77))
  pigments['gusset leather']=((85,47,37),(132,79,49))
  pigments.update({'visor canvas':((226,183,150),(247,209,174)),'visor welt':((200,139,78),(243,185,111)),'visor honey':((180,118,65),(232,163,86)),'visor underside':((133,82,51),(191,126,69))})
  col=shade(*pigments[key[8:]],light)
 if key.startswith(('handcuff','handpalm')):
  col=col*.22+.78*shade((39,34,40),(70,56,59),light)
 if key.startswith('finger'):
  col=.21*col+.79*shade((198,124,79),(252,176,107),light)
 if key.startswith('bang') or key in ('hair mass','opening'):
  col=.24*col+.76*shade((38,29,34),(69,48,43),light)
 if key.startswith('vest leaf') or key.startswith('shortleg') or key in ('short seat','hood bag'):
  base=shade((29,47,65),(57,83,108),light) if key.startswith('vest') else shade((31,42,59),(55,70,88),light)
  col=col*.77+base*.23
 if key=='brim':
  col=col*.09+.91*shade((114,67,48),(251,222,185),np.clip(.62+.56*nz+.08*ny,0,1))
 def overlay(C,mask):
  global col
  mask=np.asarray(mask).clip(0,1)[...,None];col=col*(1-mask)+np.asarray(C)*mask
 def ink(dist,width=.6):return np.clip((width+.38-np.abs(dist))/.76,0,1)
 if key=='cap':
  # Clean cotton canvas and five real panel seams, with the original embroidered
  # patch projected onto its intended rear panel only.
  col=shade((219,176,151),(250,214,183),np.clip(.45+.41*light+.14*nz,0,1))
  az=np.arctan2(x-221,-(y-806));rad=np.maximum(1,np.hypot(x-221,y-806))
  for th in [0,1.06,2.10,math.pi,-2.10,-1.06]:
   dist=((az-th+math.pi)%(2*math.pi)-math.pi)*rad
   overlay((160,116,96),ink(dist,.27)*.66)
   overlay((255,237,209),ink(dist+1,.23)*.37)
  px=1317-(x-221);py=z
  idx=np.clip(np.rint(px).astype(int),0,1535);idy=np.clip(np.rint(py).astype(int),0,1023);C=src[idy,idx]
  if z.min()<107 and z.max()>64 and np.max(ny)>.52:
   # A single tail, dorsal fin and inset eye remain readable at game-camera size.
   m=shape(px,py,curve([(1287,85),(1293,78),(1302,74),(1309,73),(1313,68),(1321,69),(1324,73),(1332,76),(1338,81),(1348,75),(1345,85),(1348,95),(1338,90),(1331,95),(1323,97),(1319,101),(1315,99),(1313,97),(1305,96),(1295,93)]))
   overlay(shade((40,64,87),(58,92,119),light),m*np.clip(ny*3,0,1));overlay((218,195,161),np.clip(1.44-np.hypot(px-1298,py-83.6),0,1)*np.clip(ny*3,0,1))
   gill=shape(px,py,curve([(1302,78),(1305,80.8),(1306,84.5),(1304.8,88.1),(1302.6,90.3),(1303.8,87),(1304.1,84.5),(1303.3,81.3)]))
   overlay((36,56,77),gill*m*.89)
   overlay((76,103,125),shape(px,py,[(1310,88),(1318,84.6),(1314,90.2)])*m*.72)
 if key=='strap':
  col=shade((103,65,47),(143,89,55),light)
  overlay(shade((211,174,145),(245,216,179),light),(x<207.8).astype(float))
  for px in [195.7,201.4,251,257,263]:
   py=55 if px<205 else 57+.015*(px-235)**2
   overlay((85,56,45),np.clip(1.0-((x-px)**2+(z-py)**2)**.5,0,1)*.82)
 if key=='face':
  # Preserve the drawn eye/brow contours in frontal UV space. Outside them
  # cheeks are shaded volumes; no side-view features can double up at the temple.
  dx=x-221
  skincol=shade((209,129,81),(255,179,110),np.clip(.24+.71*light+.12*(1-np.abs(dx)/62),0,1))
  art=sample(key,0,F,spec['masks'][0])
  ex=np.abs(dx)
  eye=np.clip((48-ex)/3,0,1)*np.clip((ex-5)/2,0,1)*np.clip((z-84)/2,0,1)*np.clip((133-z)/3.2,0,1)*np.clip((-.08-ny)*5.5,0,1)
  # Keep the apricot cheek ovals and subtle nose mark from the drawing.
  rouge=np.exp(-(((ex-38.3)/9.5)**2+((z-134)/6.1)**2))*np.clip(-ny*2,0,1)
  nose=np.exp(-((dx/7.5)**2+((z-130)/6.9)**2))*np.clip(-ny,0,1)
  col=skincol;overlay(art,np.maximum(rouge*.88,nose*.66))
  X0=np.where(x<222,x,444-x)
  shade_edge=np.interp(X0,[165,175,184,195,203,211,222],[130,115,100,90,84,114,105])
  clipface=np.clip((-ny+.01)*4,0,1)
  brow=shape(X0,z,[(176.5,94),(184.3,86.5),(187.7,87.2),(201.7,94.0),(211,98.9),(214.3,101.7),(213.5,104.5),(209.5,104.2),(201.6,100.8),(187.8,95.45),(181.9,93.55)])
  overlay((45,31,34),brow*clipface)
  # Adhesive follows the cheek curvature instead of a floating quad.
  u0=(dx-36.7)*.876+(z-140.4)*(-.48);v0=(dx-36.7)*.48+(z-140.4)*.876
  d=np.maximum(np.abs(u0)-6.4,np.abs(v0)-5.0)
  overlay(shade((224,167,121),(255,218,170),light),np.clip(.6-d,0,1)*np.clip(-ny*5,0,1))
  for uu in [-4.6,4.6]:
   for vv in [-2,1.7]:
    overlay((207,157,117),np.clip(.80-np.hypot(u0-uu,v0-vv),0,1)*np.clip(-ny*5,0,1))
 if key=='orbital':
  # One registered piece of eye art per fitted socket. Sample locally with
  # cubic reconstruction; do not stack an analytic eye or a second-view lash.
  from scipy.ndimage import map_coordinates
  from scipy.ndimage import gaussian_filter
  X=np.where(x<222,x,444-x)
  outer=np.clip((193-X)/13,0,1)
  adj=(2.9+1.45*outer)*np.clip((122-z)/16,0,1)
  zz=z-adj
  # The drawn lid has a shallow, oblique plateau across the outer white before
  # wrapping around the corner. Preserve the height at the inner canthus.
  zz-=2.05*np.exp(-((X-190.0)/5.6)**4)*np.clip((119-z)/13,0,1)
  sx=x+np.where(x<222,-1,1)*.8*outer
  escan=[gaussian_filter(src[94:135,170:272,ch],.52) for ch in range(3)]
  scan=np.stack([map_coordinates(ec,(zz-94,sx-170),order=3,mode='nearest') for ec in escan],axis=-1)
  skin=np.clip((scan[...,0]-scan[...,1]-54)/9,0,1)*np.clip((scan[...,1]-scan[...,2]-32)/12,0,1)*np.clip((scan[...,0]-167)/17,0,1)
  X=np.where(x<222,x,444-x)
  # Use the source for the contour, not its antialiased greys. The iris and
  # lash share a single ink boundary; no dark border around the lower white.
  eye_luma=scan@np.array([.30,.57,.13])
  iris=np.clip((122-eye_luma)/36,0,1)*np.clip((210-X)/1.4,0,1)
  # Keep the resting iris in place while the upper lid moves across it.
  raw_eye=map_coordinates(.30*escan[0]+.57*escan[1]+.13*escan[2],(z-94,x-170),order=3,mode='nearest')
  core=np.clip((1.16-(np.abs((X-198.5)/8.75)**2.5+np.abs((z-116.0)/14.9)**2.3))*5,0,1)
  iris=iris*(1-core)+np.maximum(iris,np.clip((117-raw_eye)/29,0,1))*core
  iris*=np.clip((1.22-(np.abs((X-198.6)/8.1)**2.45+np.abs((z-115.5)/14.0)**2.38))*7,0,1)
  col=shade((224,196,173),(255,239,214),np.clip((z-101.5)/6.3,0,1))
  lashline=np.interp(X,[178,180,183,186,190,194,198,202,205.5,208],[118,110,105.6,103.2,102.1,102.4,103.4,105.6,108.1,110.8])
  shade_width=3.15*np.clip((201-X)/7,0,1)+.86
  shelf=np.clip((lashline+shade_width-zz)/.95,0,1)
  overlay((191,163,143),shelf*.86)
  overlay(shade((212,132,80),(255,179,110),light),skin)
  iriscol=shade((25,21,25),(62,43,44),np.clip((z-106)/22,0,1))
  overlay(iriscol,iris)
  overlay((255,239,211),np.clip(1.25-np.hypot(X-194.7,z-111.6),0,1))
  X=np.where(sx<222,sx,444-sx)
  # Clip the white to the opening. Skin above the outer lash stays opaque
  # when the eyelid overlaps the stationary iris at a three-quarter angle.
  aperture=shape(X,zz-.64*np.exp(-((X-186)/7.8)**2),orbit,.42)
  surface=shade((216,134,79),(255,179,109),light)
  col=surface*(1-aperture[...,None])+col*aperture[...,None]
  zz=zz-.65*np.exp(-((X-187.8)/7.7)**2)
  # Single continuous tapered edge across the source scan's pixel-scale lash.
  overlay((36,26,28),shape(X,zz,lid,.42))
 if key.startswith('ear'):
  col=shade((188,114,76),(251,174,104),light)
  earx=np.abs(x-221);dist=((earx-56)/5.1)**2+((z-129)/9.4)**2
  overlay(shade((142,80,57),(205,122,75),light),np.clip((1-dist)*4,0,.8)*np.clip(-ny*3,0,1))
  side=((y-796)/11)**2+((z-129)/10)**2;overlay(shade((148,83,60),(214,133,86),light),np.clip((1-side)*4,0,.84)*np.abs(nx))
 if key=='neck' or key.startswith('arm') or key.startswith('knee'):
  col=shade((189,110,74),(253,173,100),np.clip(.20+.90*light,0,1))
  if key=='neck':overlay((167,92,61),np.clip((175-z)/9,0,.47))
  if key.startswith('knee'):overlay((191,111,73),np.clip((371-z)/7,0,.75))
 if key.startswith('hood facing'):col=.18*col+.82*shade((40,55,71),(78,108,133),light)
 if key.startswith('case'):col=.28*col+.72*shade((104,59,39),(165,104,59),light)
 if key.startswith('shortroll'):col=.15*col+.85*shade((161,123,106),(229,198,168),light)
 if key=='belt cloth':col=.24*col+.76*shade((186,147,126),(255,228,197),light)
 if key.startswith('sole'):col=.18*col+.82*shade((178,112,65),(245,177,94),light)
 if key.startswith('boot cuff'):col=.26*col+.74*shade((46,35,40),(79,54,53),light)
 if key.startswith('sock'):col=.08*col+.92*shade((201,157,124),(253,213,165),light)
 if key.startswith('sleeve'):col=.42*col+.58*shade((173,136,124),(255,228,198),light)
 if key.startswith('finger'):col=shade((191,117,78),(254,178,107),np.clip(light*1.16,0,1))
 if key.startswith('vest leaf'):
  col=shade((32,54,75),(69,98,126),light)
  ex=np.abs(x-221);fr=np.clip(-ny*3,0,1)
  overlay((43,65,86),shape(ex,z,[(15,201),(24,193),(19,208),(16,219)])*fr*.66)
  overlay((78,104,125),shape(ex,z,[(26,242),(36,228),(41,226),(34,235)])*fr*.59)
  overlay((30,49,65),np.clip((z-244.6)/2.8,0,.57))
  overlay((109,78,62),np.clip((6-np.abs(x-221))*1.4,0,1)*np.clip((z-204)/7,0,1)*np.clip(ny*3,0,1))
 if key.startswith('shortleg') or key=='short seat':
  col=shade((32,44,63),(57,73,93),light);dx=x-221;ex=np.abs(dx)
  overlay((32,44,59),shape(ex,z,[(0,298),(10,305),(25,300),(15,308),(5,311),(2,325)])*np.clip(-ny*2.5,0,1)*.68)
  if key=='short seat':overlay((65,77,87),ink(ex-3.1,.36)*((z>273)&(z<299))*np.clip(-ny*3,0,1)*.8)
  if key.startswith('shortleg'):overlay((116,103,88),ink(y-803,.50)*np.abs(nx)*.63)
 if key=='belt':
  col=shade((97,60,44),(166,110,71),light);ex=np.abs(x-221)
  overlay(shade((179,115,67),(232,167,94),light),np.clip(ny*2,0,1))
  overlay(shade((167,103,54),(234,166,80),light),np.clip(4.1-np.abs(ex-37.1),0,1))
  overlay((104,70,49),ink(z-268,.49)*.48)
 if key.startswith('boot upper'):
  # Leather vamp, crepe toe bumper, diagonal instep strap and edge binding.
  ex=np.abs(x-221);col=shade((68,44,44),(134,84,50),light)
  tc=((ex-55.8)/19.5)**2+((z-447.5)/11.8)**2
  edge=np.clip((1-tc)*12,0,1)*np.clip((755-y)*.6,0,1)
  overlay(shade((158,94,52),(230,152,75),light),edge)
  overlay((175,112,68),ink((tc-1)*9,.40)*np.clip((755-y)*.6,0,1)*.8)
  overlay((164,112,70),ink(y-822,.55)*.74)
 if key.startswith(('bang','hair mass','opening')):
  tilt=.29-.29*nx-.14*ny+.53*nz
  col=shade((39,29,34),(75,51,45),np.clip(tilt,0,1))*.93+col*.07
 if key.startswith('pigment:saddle') or key.startswith('pigment:flap'):
  overlay((88,56,44),np.clip((z-279)/3,0,.67) if key.endswith('flap') else np.clip((285-z)/4,0,.52)*np.clip((z-278)/3,0,1))
 if key.startswith(('sleeve','hood facing','handcuff','boot cuff','sole','cap','opening','bang','ear','vest leaf','shortleg','pigment:flap')):
  # The reference catches a narrow warm rim on the upper left-facing planes.
  sun=np.clip((-.48*nx+.21*ny+.85*nz-.84)*6,0,1)
  overlay((255,228,193),sun*(.23 if key.startswith(('cap','sleeve','sole')) else .16))
 if key.startswith('sleeve'):
  ex=np.abs(x-221);fr=np.clip(-ny*3,0,1)
  overlay((169,135,127),shape(ex,z,[(43,210),(57,198),(51,207),(65,202),(51,214),(43,214)])*fr*.63)
  overlay((253,230,201),shape(ex,z,[(51,208),(59,201),(67,197),(60,204)])*fr*.54)
  overlay((181,149,132),ink(ex-73.7,.44)*.60)
 if key.startswith('hood facing'):
  dx=np.abs(x-221);line=(z-195.8)+.64*dx
  overlay((109,137,154),ink(line,2.15)*np.clip(-ny*2.5,0,1)*.66)
 if key.startswith('pigment:lock'):
  overlay((112,78,60),np.clip((nz-.52)*2.2,0,.38)*np.clip((-nx+.6),0,1))
 if key=='brim':
  top=np.clip((nz+.02)/.43,0,1)
  col=shade((139,80,48),(235,190,150),top)
  if np.any(top>.6):overlay((250,211,172),np.clip((nz-.45)*1.5,0,.33))
 if key=='pigment:panel shoe':
  center=np.interp(y,[732,742,752,770,786,815,839],[56,54.7,53,49.8,46,42.7,44]);side=np.clip(np.abs(np.abs(x-221)-center)/28,0,1)
  goldedge=739.9+1.5*(1-side*side);start=753.8+12.5*side**1.6;end=765.6+21.3*side**1.6
  col=shade((77,48,44),(145,86,48),np.clip(.16+.88*light,0,1))
  toe=((np.abs(x-221)-61.2)/19.2)**2+((z-446.5)/12.9)**2+((y-732.2)/21)**2
  overlay(shade((137,77,49),(209,130,67),light),np.clip((1-toe)*15+.5,0,1))
  overlay((116,71,47),ink((toe-1)*9,.55)*.84)
  overlay(shade((52,44,48),(93,67,58),light),np.clip(y-end+.45,0,1)*np.clip((.57-side)*6,0,1))
  saddle=np.minimum(np.clip(y-start+.5,0,1),np.clip(end-y+.5,0,1))
  overlay(shade((42,39,49),(83,77,78),light),saddle)
  overlay((45,38,43),np.maximum(ink(y-start-.15,.55),ink(y-end+.10,.59))*.92)
  overlay((126,105,88),ink(y-start-1.52,.27)*saddle*.78)
  overlay((162,112,74),ink(y-822+2*side,.54)*.82)
 if key=='shirt':
  # Boat-neck opening and a single short centre crease.
  dx=np.abs(x-221);fr=np.clip(-ny*3,0,1);vneck=183-.24*dx
  overlay(shade((181,116,78),(243,160,98),light),np.clip((vneck-z)*1.3,0,1)*fr)
  overlay((190,149,122),ink(z-vneck-1,.76)*fr*.67)
 # Object-space contact shadows and deliberately limited light bands give
 # the painted volumes the same lighting language from any camera.
 ao,vis=lum.transpose(2,0,1);dot=nx*(-.48)+ny*(-.54)+nz*.69
 if not key.startswith('pigment:embroidered'):
  shadow=np.clip((.13-dot)/.15,0,1)*.115+np.clip((.56-vis)/.22,0,1)*.11
  shadow+=.13*np.clip((ao-.15)*3,0,1)
  if key in ('cap','brim','button'):shadow=.034*np.clip((.03-dot)/.18,0,1)+.06*np.clip((ao-.24)*3,0,1)
  if key.startswith('arm') or key.startswith('knee'):shadow*=.48
  shadow=np.minimum(shadow,.37)
  col=col*(1-shadow[...,None]*np.array([.67,.87,.81]))
  hot=np.clip((dot-.45)/.32,0,1)*np.clip((vis-.55)*2.2,0,1)
  col+=hot[...,None]*np.array([6.7,5.2,3.9])
  q=proj(pos);ii=np.clip(np.int32(q[...,0]),1,shadow_size-2);jj=np.clip(np.int32(q[...,1]),1,shadow_size-2);depth=hairbuf if key=='face' else zbuff
  hits=np.zeros_like(x)
  for di,dj in [(0,0),(1,0),(-1,0),(0,1),(0,-1)]:
   gap=depth[jj+dj,ii+di]-q[...,2]
   hits+=np.clip((gap-1.4)/1.65,0,1)*np.clip((61-gap)/9,0,1)
  hits/=5
  if key=='face':
   cutoff=114-6.5*np.clip(np.abs(x-218)/17,0,1)
   hits*=np.clip((cutoff-z)/1.6,0,1)
   # Keep the dark lash/iris clear, but a single warm shadow follows the
   # blocking lock onto the forehead and the top of the eye white.
   overlay(col*np.array([.92,.76,.72]),hits*.82)
  elif key not in ('cap','brim','belt cloth') and not key.startswith(('bang','pigment:lock','handpalm','finger')):
   overlay(col*np.array([.78,.77,.80]),hits*.75)
 # Registered paint is used only on the broad, unobstructed material interior.
 # This recovers the original canvas/leather highlights without projecting a
 # neighbouring hand, logo or piece of clothing into the wrong volume.
 if key.startswith(('vest leaf','sleeve','belt cloth')):
  blendwt=.29
  for vi,C,n in [(0,F,-ny),(1,B,ny)]:
   m=spec['masks'][vi]
   if not m:continue
   paint=sample(key,vi,C,m)
   contrast=np.max(np.abs(paint-col),axis=-1)
   valid=np.clip((107-contrast)/35,0,1)
   overlay(paint,np.clip((n-.37)/.45,0,1)*valid*blendwt)
 if key.startswith('hood facing'):
  dx=np.abs(x-221);fold=198.1-.61*dx-.0018*(dx-23)**2-z
  col=shade((37,53,72),(61,85,110),np.clip((light-.28)/.28,0,1))
  overlay((85,108,131),np.clip((fold+.5)/1.4,0,1)*np.clip((6.5-fold)/1.2,0,1)*.81)
  overlay((37,51,67),ink(fold+1.6,.76)*.90)
  overlay((188,180,165),ink(fold-5.7,.48)*np.clip(-ny*2,0,1)*.66)
 if key=='hood bag':
  dx=np.abs(x-221);fold=185.5-11.8*(dx/44)**1.8
  col=shade((37,55,75),(66,94,125),np.clip(.32+.53*light+.21*np.maximum(ny,0),0,1))
  overlay((29,44,61),np.clip(1.15-(z-fold)/2.5,0,1)*np.clip((z-fold+1.7)/1.4,0,1)*.88)
  lower=214-32.7*(dx/46)**1.6
  overlay((22,34,49),np.clip((z-lower+1)/2.2,0,.92))
  c=np.maximum(0,1-(dx/42)**2);under=176.3+12.8*c**1.15
  overlay((24,39,56),np.clip((z-under+1)/.8,0,1)*np.clip((under+4.65*c+1-z)/1.05,0,1)*np.clip(ny*4,0,1)*.94)
 if key=='denim':
  val=np.clip(.4+.26*light+.26*np.clip((dot-.08)/.16,0,1),0,1)
  col=shade((28,40,58),(63,77,95),val);ex=np.abs(x-221)
  # One continuous fly and a forked tension crease, on the joined surface.
  front=np.clip(-ny*3,0,1);back=np.clip(ny*3,0,1)
  fold=shape(ex,z,[(0,302),(9,305),(23,301.5),(14.5,308.2),(6,310),(1.3,322),(0,318)])
  overlay((30,41,57),fold*(.70*front+.74*back))
  overlay((30,42,59),ink(x-224,.58)*((z>271)&(z<300))*front*.84)
  overlay((80,86,93),ink(x-225.1,.3)*((z>270)&(z<298))*front*.58)
  overlay((31,43,57),ink(ex,.60)*np.clip((z-270)/3,0,1)*back*.87)
  overlay((130,111,89),ink(y-804.3,.63)*np.abs(nx)*.8)
  overlay((29,39,51),hits*.47)
 if key.startswith('sleeve'):
  ex=np.abs(x-221);fr=np.clip(-ny*3,0,1)
  col=shade((201,163,145),(254,230,204),np.clip(.35+.25*light+.43*np.clip((dot+.04)/.19,0,1),0,1))
  fold=shape(ex,z,[(41,212),(51,205),(59,193),(55,203),(64,198),(55,209),(64,207),(57,212),(45,216)])
  overlay((168,132,119),fold*fr*.77)
  overlay((238,216,196),shape(ex,z,[(47,208),(57,194),(61,191),(54,203)])*fr*.78)
  hem=209.8+.08*(ex-60)
  overlay((168,135,124),np.clip((z-hem)/1.4,0,.65)*np.clip(.7+.3*fr,0,1))
  overlay((192,160,141),ink(ex-73.8,.53)*.8)
  overlay((153,118,107),hits*.50)
 if key.startswith('sock'):
  col=shade((224,181,145),(255,222,178),np.clip(.32+.55*light+.14*nz,0,1))
  overlay((253,194,139),np.clip((380.1-z)/.8,0,.72))
 if key.startswith('sole'):
  col=shade((181,118,70),(240,171,91),np.clip(.45+.41*light+.22*nz,0,1));overlay((251,192,113),ink(z-447.1,.83)*.67)
 if key=='neck':
  col=shade((183,106,67),(242,157,93),light)
  overlay((145,72,49),np.clip((173-z)/1.55,0,.91))
 if key.startswith('handcuff'):
  ex=np.abs(x-221)
  overlay((32,30,38),ink(ex-128.1,1.0)*.77);overlay((104,82,73),ink(ex-111.8,.35)*.68)
 if key=='pigment:pinna':
  ex=np.abs(x-221)-56.5;sy=y-802
  ear_u=ex*.73+sy*.684;d0=ex*.684-sy*.73
  col=shade((175,97,62),(252,167,105),np.clip(.26+.81*light,0,1))
  bowl=np.clip((2.4-d0)/1.4,0,1)*np.clip((1-(ear_u/13.6)**2-((z-130)/13.5)**2)*8,0,1)
  overlay(shade((145,78,55),(196,109,70),light),bowl*.97)
  overlay((165,90,62),shape(ear_u,z-130,[(-13,-6),(-6.5,-13),(5.4,-13),(11,-8),(8,1.6),(1.8,4.4),(-4,4.1),(-6.7,8.6),(-11.3,7.8)])*np.clip((d0+.7)*1.5,0,.83))
 if key.startswith(('pigment:saddle','pigment:flap')):
  kside=np.where(x<221,-1,1)
  face_dot=np.where(kside<0,-.966*nx-.26*ny,.724*nx-.69*ny)
  gusset=np.clip((.68-face_dot)/.25,0,1)
  overlay(col*np.array([.74,.70,.69]),gusset*.92)
  edge_z=np.where(x<221,280.4,283.3)+(x-np.where(x<221,170.,270.))*.06
  if key.endswith('saddle'):overlay((83,47,35),np.clip((z-edge_z+.6)*1.8,0,1)*np.clip((edge_z+2.2-z)*1.8,0,1)*.87)
 if key=='shirt':
  col=shade((216,177,150),(250,218,184),np.clip(.28+.73*light,0,1))
  ex=np.abs(x-221)
  neckline=182.8-.20*ex
  overlay((229,146,91),np.clip((neckline-z)/.8,0,1))
  overlay((188,149,123),ink(z-neckline-1,.59)*.85)
  overlay((193,153,131),shape(x,z,[(208,238.5),(223,234),(235,223),(230,231),(218,237)])*.55)
  overlay((187,145,123),np.clip((z-244.5)/2.5,0,.73))
  overlay((185,147,125),hits*.48)
 if key in ('face','orbital','pigment:pinna') or key.startswith('arm'):
  if key!='orbital':col=np.clip(col*np.array([1.040,.994,.974]),0,255)
 if key.startswith('pigment:visor'):
  # Bound canvas wraps the nose of the visor. Its broad upper face holds a
  # consistent canvas value in rear view; only the turned edge is ochre.
  crest=np.interp(y,[840,868,875,881,887,894,899,902.4,904,907],[103,116,119,122,126.4,131.1,135.2,138.7,139.7,139])
  below=z-crest
  if key.endswith('canvas'):
   col=shade((234,195,159),(242,204,170),np.clip(.42+.28*nz+.18*light,0,1))
  elif key.endswith('underside'):
   col=shade((129,77,48),(180,116,68),np.clip(.35+.52*light,0,1))
  elif key.endswith('honey') or key.endswith('welt'):
   col=shade((191,126,64),(237,173,98),np.clip(.42+.45*light,0,1))
 if key in ('pigment:hood edge','pigment:hood lining'):
  inside=np.clip((.50-nz)/.30,0,1)
  overlay((23,36,49),inside*.56)
 if key in ('vest leaf1','vest leaf-1'):
  dx=np.abs(x-221)
  edge=200.8-.61*dx
  overlay((27,46,65),np.clip((edge+3.3-z)/1.2,0,.80)*np.clip((z-edge+2)/1.2,0,1)*np.clip(-ny*3,0,1))
  col+=np.clip(ny*1.7,0,1)[...,None]*np.array([11,16,21])
  armhole=shape(dx,z,[(37.7,182),(47.6,184),(45,209),(42.4,218),(38.2,223),(40.9,207),(38.3,211),(40.9,194.4)])
  overlay((31,53,75),armhole*(.42+.25*np.abs(nx)))
  vent=shape(dx,z,[(34.6,225.5),(38.1,227.6),(45.6,242.9),(42.9,241.9),(36.6,233.7)])
  overlay((41,62,81),vent*np.clip(-ny*2.0,0,1)*.74)
 if key=='face':
  ex=np.abs(x-221)
  accent=((ex-39.1)/8.05)**2+((z-134.9+(.048*(ex-39.1)))/4.2)**2
  overlay((243,143,85),np.clip((1-accent)*2.7,0,1)*np.clip(-ny*2.2,0,1)*.48)
 if key=='belt':
  back=np.clip(ny*2.7,0,1);overlay(shade((194,124,60),(232,157,79),np.clip(.60+.31*nz+.15*light,0,1)),back)
  overlay((153,97,52),ink((z-263.8)+.08*(x-221),.51)*np.clip(4.6-np.abs(x-221),0,1)*back*.79)
  overlay((151,96,51),ink(z-269.2,.5)*back*.65)
 atlas[v:v+h,u:u+w]=np.clip(col,0,255).astype('uint8')
Image.fromarray(atlas).save(sys.argv[3])
