"""Transfer the concept's material accents to the character's fixed UV atlas.

Each study is registered in image space, then splatted through a hidden-surface
UV pass. Only high-confidence, visible surface samples contribute. The result is
one camera-independent texture, including on the exported skinned character.
"""
import os,sys,json
from pathlib import Path
import numpy as np
from scipy import ndimage as nd
from PIL import Image
root=Path(__file__).resolve().parents[1];tmp=Path(sys.argv[1]);out=Path(sys.argv[2])
ref=np.asarray(Image.open(root/'assets/characters/reference/angler-concept.jpg').convert('RGB')).astype(np.float32)
base=np.asarray(Image.open(tmp/'base.png').convert('RGB')).astype(np.float32)
ah,aw=base.shape[:2];total=np.zeros((ah,aw),np.float32);acc=np.zeros_like(base)
sem=np.load(tmp/'semantics.npy');names=json.loads((tmp/'names.json').read_text());regions=json.loads((tmp/'regions.json').read_text())
from PIL import ImageDraw
def maskpoly(pts,ox=0):
 im=Image.new('L',(460,480));ImageDraw.Draw(im).polygon([(x-ox,y) for x,y in pts],fill=255)
 return np.asarray(im)>0
def pg(t):return [tuple(map(float,p.split(','))) for p in t.split()]
quarter={
'pouch-':'183,267 207,265 213,273 208,280 201,314 194,316 168,312 173,290',
'pouch+':'271,267 282,268 286,277 296,310 284,315 280,305',
'sleeve-':'167,182 177,176 188,175 201,179 210,189 214,204 210,214 204,220 198,223 182,219 188,210 191,200 183,189',
'sleeve+':'265,181 275,177 290,184 294,189 291,207 285,217 273,215',
'roll-':'175,328 210,330 244,333 241,349 202,348 170,343',
'roll+':'249,334 283,330 289,345 260,349 247,349',
'sock-':'182,373 215,375 213,394 178,395','sock+':'234,375 268,374 269,394 235,395',
'knee-':'188,348 219,348 216,369 214,377 181,375 185,359','knee+':'241,349 269,348 267,366 268,376 235,375',
'bootcuff-':'170,394 185,391 217,393 221,399 218,415 170,416 168,411',
'bootcuff+':'229,395 249,392 275,392 280,397 280,415 231,416',
'shoe-':'172,415 218,416 222,425 231,431 237,443 236,447 166,447 166,435',
'shoe+':'231,416 279,416 291,426 305,429 315,435 318,447 237,447 232,437',
'sole-':'163,446 238,445 240,448 241,461 162,462','sole+':'243,447 319,446 320,461 242,462',
'cloth':'230,262 236,261 239,265 239,323 232,326 219,323 220,315',
'hoodback':'165,168 182,162 204,165 229,174 239,188 228,183 199,174 174,176',
}
def source_region(tag,name,cx):
 if name=='portrait':
  return maskpoly(pg(quarter[tag])) if tag in quarter else None
 if name=='rear-quarter':return None
 vi={'front':0,'back':1,'side-study':2}[name]
 if vi==2 and tag.endswith('-'):return None
 sgn='1' if tag.endswith('+') else '-1';cat=tag.rstrip('+-')
 rkey={'pouch':'case'+sgn,'sleeve':'sleeve'+sgn,'arm':'arm'+sgn,'sock':'sock'+sgn,'knee':'knee'+sgn,'roll':'shortroll'+sgn,'bootcuff':'boot cuff'+sgn,'shoe':'boot upper'+sgn,'sole':'sole'+sgn,'shorts':'shortleg'+sgn,'cloth':'belt cloth','vest':'vest leaf'+sgn,'collar':'hood facing'+sgn,'hoodback':'hood bag','belt':'belt','seat':'short seat'}.get(cat)
 if not rkey or rkey not in regions:return None
 pts=regions[rkey]['masks'][vi]
 if not pts:return None
 return maskpoly(pts,cx-230)
def source_filter(cat,im):
 R,G,B=im.transpose(2,0,1)
 if cat in ('vest','collar','hoodback','shorts','seat'):return (B>R*1.015)&(G>R*.97)&(B<191)
 if cat in ('pouch','belt'):return (R>G*1.12)&(G>B*1.08)&(R>63)&(B<155)
 if cat in ('arm','knee'):return (R>G*1.15)&(G>B*1.11)&(R>126)&(B<156)
 if cat in ('sock','sole','sleeve','cloth','roll'):return (R>123)&(G>86)&(B>47)&(R>B)
 if cat=='bootcuff':return (R>B*.82)&(R<154)&(G<127)
 if cat=='shoe':return (R>B*.82)&(G<180)&(R>36)&(B<133)
 return np.ones(R.shape,bool)
def part_paint(region,mask,source,cat,xx,yy):
 if mask.sum()<22 or region.sum()<14:return None
 srcmask=region&source_filter(cat,source)
 if srcmask.sum()<15:return None
 # Extend the interior shade into both UV and source-image gutters. Clamping
 # source coordinates inside the part prevents seams from other clothing.
 iy,ix=nd.distance_transform_edt(~srcmask,return_distances=False,return_indices=True);tex=source[iy,ix]
 l,r=bounds(mask);sl,sr=bounds(region)
 iy=np.where(mask.any(1))[0];sy=np.where(region.any(1))[0]
 Y=np.clip(sy[0]+.6+(yy-iy[0])*(sy[-1]-sy[0]-1.2)/max(1,iy[-1]-iy[0]),sy[0],sy[-1])
 L=np.interp(Y,np.arange(480),sl);R=np.interp(Y,np.arange(480),sr);u=(xx-l[:,None])/np.maximum(1,(r-l)[:,None])
 X=L+.65+np.clip(u,0,1)*np.maximum(0,R-L-1.3)
 return lookup(tex,X,Y)
views=[('front',221,15,420),('portrait',551,426,689),('side-study',790,711,913),('rear-quarter',1056,915,1162),('back',1317,1168,1466)]
def lookup(im,x,y):
 c=[y,x]
 if im.ndim==2:return nd.map_coordinates(im,c,order=1,mode='nearest',prefilter=False)
 return np.stack([nd.map_coordinates(im[:,:,j],c,order=1,mode='nearest',prefilter=False) for j in range(im.shape[2])],-1)
def foreground(im):
 bg=np.median(im[:8],axis=(0,1));mask=np.max(np.abs(im-bg),axis=-1)>14
 mask[464:]=False;mask[:14]=False
 lab,n=nd.label(nd.binary_closing(mask,iterations=1))
 if n:mask=lab==np.argmax(np.bincount(lab.ravel())[1:])+1
 return nd.binary_fill_holes(mask)
def bounds(m):
 n=np.any(m,axis=1);rows=np.arange(m.shape[0])
 l=np.interp(rows,rows[n],np.argmax(m,axis=1)[n]);r=np.interp(rows,rows[n],(m.shape[1]-1-np.argmax(m[:,::-1],axis=1))[n])
 return nd.median_filter(l,5),nd.median_filter(r,5)
def register(a,b,mask,tmask,name):
 h,w=a.shape[:2];yy,xx=np.mgrid[0:h,0:w].astype(np.float32)
 l,r=bounds(mask);ll,rr=bounds(tmask)
 c=(l+r)/2;cc=(ll+rr)/2
 width=nd.gaussian_filter1d(np.clip((rr-ll+1)/(r-l+1),.70,1.35),2)
 dx=np.clip((xx-c[:,None])*(width[:,None]-1)+nd.gaussian_filter1d(cc-c,3)[:,None],-24,24).astype('f');dy=np.zeros_like(dx)
 if name=='front':dx*=.16
 # Smooth colour and silhouette agreement, with coarse-to-fine local updates.
 A=np.concatenate([a*.82,mask[:,:,None]*145],axis=-1)/255
 B=np.concatenate([b*.82,tmask[:,:,None]*145],axis=-1)/255
 for blur,window,step in [(4.2,7,4.0),(2.4,4.2,2.6),(1.15,2.8,1.6),(.68,1.9,.9)]:
  aa=nd.gaussian_filter(A,(blur,blur,0));bb=nd.gaussian_filter(B,(blur,blur,0))
  for rep in range(4):
   m=lookup(bb,xx+dx,yy+dy);gy,gx=np.gradient(m,axis=(0,1));it=m-aa
   def avg(m):return nd.gaussian_filter(m.sum(-1),window)
   a11=avg(gx*gx)+.00015;a22=avg(gy*gy)+.00015;a12=avg(gx*gy);bx=-avg(gx*it);by=-avg(gy*it);det=a11*a22-a12*a12
   dx=nd.gaussian_filter(dx+np.clip((bx*a22-by*a12)/det,-step,step)*.72,.64)
   dy=nd.gaussian_filter(dy+np.clip((by*a11-bx*a12)/det,-step,step)*.72,.64)
   dx=np.clip(dx,-25,25);dy=np.clip(dy,-13,13)
 return xx+dx,yy+dy
for name,cx,x0,x1 in views:
 rgb=np.asarray(Image.open(root/'assets/characters/archive/angler-v3/review'/(name+'.png')).convert('RGB')).astype('f')
 yy,xx=np.mgrid[0:480,0:460].astype('f');mref=np.full((480,460,3),[46,50,64],np.float32)
 X=(xx+cx-230).astype(int);valid=(X>=x0)&(X<=x1);mref[valid]=ref[yy[valid].astype(int),X[valid]]
 # Pixel scale is fixed by the orthographic camera and 1 cm art-unit geometry.
 scale=rgb.shape[0]/511
 render=lookup(rgb,(xx-230)*scale+rgb.shape[1]/2-.5,(yy-241)*scale+rgb.shape[0]/2-.5)
 mask=foreground(render);tmask=foreground(mref);mx,my=register(render,mref,mask,tmask,name)
 art=lookup(mref,mx,my);inside=lookup(nd.distance_transform_edt(tmask).astype('f'),mx,my)
 raw=art-render;err=np.max(np.abs(raw),axis=-1)
 # Large discordant colour transitions often mean that the two poses occlude
 # different surfaces (e.g. fingers over a rolled sleeve). Don't copy those.
 conf=np.clip((inside-.62)/1.45,0,1)*np.clip((139-err)/65,0,1)
 edge=np.minimum(1,nd.distance_transform_edt(mask)*.61);conf*=edge
 # Remove residual sub-pixel outline errors while retaining painted seams.
 clipped=np.clip(raw,[-69,-72,-70],[76,70,65])
 fg=(conf>.15).astype('f');den=nd.gaussian_filter(fg,1.45)+.001
 smooth=nd.gaussian_filter(clipped*fg[...,None],(1.45,1.45,0))/den[...,None]
 delta=(.46*smooth+.54*clipped)*.94
 if name=='front':
  # Frontal face landmarks are in the original sculpt coordinates. Preserve
  # the actual asymmetry of its upper lids rather than symmetrizing the concept.
  xm=xx+cx-230
  eyezone=np.clip((z0:=yy-83)/4,0,1)*np.clip((132-yy)/4,0,1)*np.clip((52-np.abs(xm-221))/5,0,1)
  orig=mref-render
  delta=delta*(1-eyezone[...,None])+np.clip(orig,-160,160)*eyezone[...,None]*.88
  conf=np.maximum(conf,eyezone*.96)
 if name in ('portrait','side-study','rear-quarter'):
  # Protect separately shaped face features; use these studies for the side
  # planes, garment folds and hair highlights, not duplicate eyes/bandages.
  eyeport=np.clip((yy-82)/4,0,1)*np.clip((152-yy)/5,0,1)
  conf*=1-.71*eyeport
 uv=np.load(tmp/(name+'.npy'));hh,ww=uv.shape[:2]
 sy=np.rint((yy-241)*hh/511+hh/2-.5).astype(int).clip(0,hh-1);sx=np.rint((xx-230)*hh/511+ww/2-.5).astype(int).clip(0,ww-1);sub=uv[sy,sx]
 cls=sem[np.int32((1-sub[...,1])*ah).clip(0,ah-1),np.int32(sub[...,0]*aw).clip(0,aw-1)];cls[sub[...,3]<.8]=0
 olddelta=delta.copy();oldconf=conf.copy();delta[:]=0;conf[:]=0
 for idx,tag in enumerate(names):
  hit=cls==idx
  if idx==0 or not hit.any():continue
  cat=tag.rstrip('+-');region=source_region(tag,name,cx)
  # Skin, inked features, brass, trimmed leather and rubber have expressly
  # drawn boundaries. Keep their authored single edges; the reference paint
  # refines fabric interiors rather than overpainting the finished hardware.
  if cat not in ('vest','sleeve','cloth','hair','cap','brim'):continue
  if region is not None:
   artpart=part_paint(region,hit,mref,cat,xx,yy)
   if artpart is None:continue
   diff=artpart-render
   # Keep closures/logos and underlying structural edges if source and model
   # use different materials here. Only hand-painted tonal and fold detail
   # from the corresponding garment is transferred.
   blend={'pouch':.69,'shoe':.78,'sleeve':.80,'arm':.77,'knee':.73,'roll':.78,'sock':.62,'sole':.64,'cloth':.71,'bootcuff':.66,'belt':.71,'vest':.60,'hoodback':.74,'shorts':.49,'seat':.48,'collar':.71}.get(cat,.5)
   if name=='side-study' and cat in ('vest','arm','sleeve','shorts','seat','collar'):continue
   if name=='back' and cat in ('sleeve','arm','knee','sock','shoe','sole','bootcuff','pouch','vest','shorts','roll','seat'):
    blend*=.45
   if name=='portrait' and cat in ('roll','sock','sleeve','pouch','sole'):blend*=.75
   err=np.max(np.abs(diff),axis=-1);valid=np.clip((108-err)/43,0,1)
   interior=nd.distance_transform_edt(hit)
   conf[hit]=np.clip((interior[hit]-.3)/1.4,0,1)*valid[hit]
   delta[hit]=np.clip(diff[hit],-37,38)*blend*.62
  elif cat=='face':
   if name=='front':
    x0=xx+cx-230
    eye=(np.abs(x0-221)<51)&(yy>82)&(yy<132)
    direct=np.clip(mref-render,-165,165)
    delta[hit]=np.where(eye[...,None],direct*.91,np.clip(direct,-27,29)*.48)[hit]
    conf[hit]=np.where(eye,1,.72)[hit]*np.clip(nd.distance_transform_edt(hit)[hit]/1.1,0,1)
   elif name=='portrait':
    delta[hit]=np.clip(olddelta[hit],-20,18)*.30;conf[hit]=oldconf[hit]
  elif cat in ('hair','cap','brim','strap'):
   mx=.14 if cat in ('cap','brim') else .19
   delta[hit]=np.clip(olddelta[hit],-24,26)*mx;conf[hit]=oldconf[hit]
 Image.fromarray(np.uint8(np.clip(render+delta*conf[:,:,None],0,255))).save(tmp/(name+'-registration.jpg'))
 # Reject UV discontinuities and unfiltered mixed pixels from UV island edges.
 ok=(uv[:,:,3]>.98)&(uv[:,:,2]>.15)&(uv[:,:,0]>0)&(uv[:,:,1]>0)
 jump=np.maximum(np.abs(np.diff(uv[:,:,:2],axis=0,prepend=uv[0:1,:,:2])).max(-1),np.abs(np.diff(uv[:,:,:2],axis=1,prepend=uv[:,:1,:2])).max(-1))
 ok&=~(jump>.024)
 iy,ix=np.nonzero(ok);U=uv[iy,ix,0]*aw-.5;V=(1-uv[iy,ix,1])*ah-.5
 vis=uv[iy,ix,2].clip(0,1)
 coordx=(ix+.5-ww/2)/(hh/511)+230;coordy=(iy+.5-hh/2)/(hh/511)+241
 color=lookup(delta,coordx,coordy);wt=lookup(conf,coordx,coordy)*vis**3.2
 wt*=1.45 if name in ('front','back') else .92
 for i,j in [(0,0),(0,1),(1,0),(1,1)]:
  ui=np.floor(U).astype(int)+i;vi=np.floor(V).astype(int)+j;wgt=(1-np.abs(ui-U))*(1-np.abs(vi-V))*wt
  ci=vi.clip(0,ah-1)*aw+ui.clip(0,aw-1)
  np.add.at(total.ravel(),ci,wgt)
  for ch in range(3):np.add.at(acc[:,:,ch],(vi.clip(0,ah-1),ui.clip(0,aw-1)),wgt*color[:,ch])
 print(name,'visible samples',len(iy),flush=True)
# Fill just the projection gutters; original analytic colours remain wherever
# no view sees the surface. All registered colours live on the actual mesh UVs.
total=nd.gaussian_filter(total,.75)
for i in range(3):acc[:,:,i]=nd.gaussian_filter(acc[:,:,i],.75)
delta=acc/np.maximum(total[...,None],.001)
base+=delta*np.clip(total[...,None]*4.6,0,.96)
Image.fromarray(np.uint8(base.clip(0,255))).save(out,optimize=True)
