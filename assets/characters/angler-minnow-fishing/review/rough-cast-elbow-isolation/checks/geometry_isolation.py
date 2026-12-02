import sys
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from isocommon import *
from surface_check import (Geo, Vector, norm, stat, section, sign, segment, selfcross, sample_seam, EPS, ZONE, TORSO, CU, PAL, geometry)
from detail_check import side_orientation,BINDING
import math,itertools
from collections import defaultdict
import evaluate

DENSE=FRAMES(31,53,32)
PAIRS=list(itertools.product((ARM,SL), (TORSO['hood_R'],TORSO['vest_R'],TORSO['shirt'],BINDING)))+[(ARM,SL)]
SEP=' × '

def tri(g,i):return tuple(sorted(map(int,g.tris[i])))

def scenegeo(s):
    dg=bpy.context.evaluated_depsgraph_get(); cam=s.camera.evaluated_get(dg); g={}
    for o in s.objects:
        if o.type not in {'MESH','CURVE'}:continue
        e=o.evaluated_get(dg)
        if e.hide_render:continue
        q=Geo(e)
        if len(q.tris):g[o.name]=q
    return cam,g

def camera(s,cam,g):
    cf=np.array(cam.data.view_frame(scene=s)); lo=cf.min(0);hi=cf.max(0); inv=cam.matrix_world.normalized().inverted(); q=cam.matrix_world.to_quaternion(); psize=(hi[0]-lo[0])/W
    xyz={n:v.world()@np.array(inv.to_3x3()).T+np.array(inv.translation) for n,v in g.items()}
    return dict(lo=lo,hi=hi,inv=inv,q=q,psize=psize,xyz=xyz,scale=cam.data.clip_end-cam.data.clip_start)

def cross(g,a,b,ov):
    return [(i,j,sg) for i,j in ov if (sg:=segment(g[a],g[b],i,j)) is not None]

def boundaries(cam,g,c,intersections):
    lo,hi,inv,q,psize,xyz,scale=(c[k] for k in ('lo','hi','inv','q','psize','xyz','scale'))
    toward,horizontal,vertical=(q@Vector(v) for v in ((0,0,1),(1,0,0),(0,1,0)))
    screen={n:(v[:,:2].min(0),v[:,:2].max(0)) for n,v in xyz.items()}
    def nearest(p):
        loc=inv@p; z=-loc.z-cam.data.clip_start; origin=p+toward*z
        best=(float('inf'),None)
        for n,(ax,ay) in screen.items():
            if not (ax[0]-.0001<=loc.x<=ay[0]+.0001 and ax[1]-.0001<=loc.y<=ay[1]+.0001):continue
            _,_,_,d=g[n].tree().ray_cast(origin,-toward,min(scale,best[0]+1e-6))
            if d is not None and d<best[0]:best=(d,n)
        return loc,z,*best
    out={}
    for (a,b),r in intersections.items():
        samples=[]
        for i,j,(x,y) in r:
            t=(np.array(inv@y)-np.array(inv@x))[:2]; length=np.linalg.norm(t)/psize
            if length<.0001:continue
            dx,dy=np.array([-t[1],t[0]])*.10/length; v=horizontal*dx+vertical*dy
            count=max(1,math.ceil(length/.075)); ta,tb=tri(g[a],i),tri(g[b],j)
            for k in range(count):
                p=x.lerp(y,(k+.5)/count); loc,z,d,n=nearest(p)
                if d<z-EPS or n not in {a,b} or not (lo[0]<=loc.x<=hi[0] and lo[1]<=loc.y<=hi[1]):continue
                if {nearest(p-v)[-1],nearest(p+v)[-1]}=={a,b}:
                    samples.append([(loc.x-lo[0])/psize,(hi[1]-loc.y)/psize,length/count,ta,tb])
        out[SEP.join((a,b))]=samples
    return out

def raster(g,c):
    # Only the box covering the actual R skin/sleeve plus padding; full scene competes in depth.
    lo,hi,sz,xyz=(c[k] for k in ('lo','hi','psize','xyz')); win=np.array([W,H]); p={n:np.c_[(v[:,0]-lo[0])/sz,(hi[1]-v[:,1])/sz,-v[:,2]] for n,v in xyz.items()}
    pp=np.concatenate([p[ARM],p[SL]])
    origin=np.maximum(0,np.floor(pp.min(0)[:2]-12).astype(int)); corner=np.minimum(win,np.ceil(pp.max(0)[:2]+12).astype(int)); w,h=corner-origin
    depth=np.full((h,w),np.inf); own=np.full((h,w),-1,np.int16); ti=own.copy(); independent={}
    names=sorted(p)
    for jid,n in enumerate(names):
        v=p[n];mn=v.min(0)[:2];mx=v.max(0)[:2]
        if (mx<origin).any() or (mn>=corner).any():continue
        t=v[g[n].tris]; a=np.maximum(origin,np.ceil(t.min(1)[:,:2]-.5).astype(int)); b=np.minimum(corner,np.floor(t.max(1)[:,:2]-.5).astype(int)+1)
        alone=np.full((h,w),-1,np.int16) if n in (ARM,SL) else None
        temp=np.full((h,w),np.inf) if alone is not None else None
        for i in np.flatnonzero((b>a).all(1)):
            (ax,ay,az),(bx,by,bz),(cx,cy,cz)=t[i];x0,y0=a[i];x1,y1=b[i]
            den=(bx-ax)*(cy-ay)-(by-ay)*(cx-ax)
            if abs(den)<1e-12:continue
            yy,xx=np.ogrid[y0:y1,x0:x1];xx,yy=xx+.5-ax,yy+.5-ay
            u=(xx*(cy-ay)-yy*(cx-ax))/den;v1=(yy*(bx-ax)-xx*(by-ay))/den
            z=np.where((u>=0)&(v1>=0)&(u+v1<=1),az+u*(bz-az)+v1*(cz-az),np.inf)
            sl=np.s_[y0-origin[1]:y1-origin[1],x0-origin[0]:x1-origin[0]]
            d=depth[sl]; ok=z<d; d[ok]=z[ok]; own[sl][ok]=jid;ti[sl][ok]=i
            if alone is not None:
                d=temp[sl]; ok=z<d; d[ok]=z[ok]; alone[sl][ok]=i
        if alone is not None:independent[n]=alone
    packed={'origin':origin.tolist(),'names':names,'owner':own.tolist(),'tri_index':ti.tolist(),'isolated':{n:m.tolist() for n,m in independent.items()}}
    return packed

def run(mode):
    head=pins(); s=open_scene(PATHS[mode]); s.camera=s.objects[OBLIQUE]; s.render.resolution_x=W;s.render.resolution_y=H;s.render.resolution_percentage=100
    rest={n:np.array([tuple(v.co) for v in s.objects[n].data.vertices]) for n in (ARM,SL)}
    frames=DENSE if mode in ('left-only','skin-only') else FOCUS
    if mode!='left-only':
        with gzip.open(OUT/'geometry-left-only.json.gz','rt') as jf: base=json.load(jf)['frames']
    framesout={}
    for i,f in enumerate(frames):
        set_frame(s,f);cam,g=scenegeo(s); a,sl,cu,pa=(g[n] for n in (ARM,SL,CU,PAL)); actual={}; contact={}
        for n in (ARM,SL):
            for m in g:
                if m==n or (n==SL and m==ARM):continue
                pairs=g[n].overlap(g[m]); cc=cross(g,n,m,pairs)
                if cc:
                    actual[n,m]=cc
                    contact[SEP.join((n,m))]=[[tri(g[n],ii),tri(g[m],jj),float((x-y).length)] for ii,jj,(x,y) in cc]
        raw={(n,m):g[n].overlap(g[m]) for n,m in PAIRS}; raw.update({(n,m):g[n].overlap(g[m]) for n,m in itertools.product((ARM,SL),TORSO.values())}); seam,_=sample_seam(s,cam,g,raw,list(g))
        joins=[(sl,a,sl.world()[-12:].mean(0)),(cu,a,cu.world()[:12].mean(0)),(cu,pa,cu.world()[-12:].mean(0)),(sl,a,a.world()[:12].mean(0)),(sl,a,sl.world()[:12].mean(0))]
        r=a.world().reshape(-1,12,3); rs=rest[ARM].reshape(-1,12,3)
        def rings(r,rs,k):
            return dict(longitudinal=[stat(x) for x in (norm(np.diff(r,axis=0))/norm(np.diff(rs,axis=0)))[k[0]:k[-1]]],circumferential=[stat(x) for x in (norm(np.roll(r,-1,axis=1)-r)/norm(np.roll(rs,-1,axis=1)-rs))[k]],opposed_BU=[stat(x) for x in norm(r[:,:6]-r[:,6:])[k]])
        row=dict(contact=contact,world_visible_quadrature=seam,hem=section(a,sl),join_signed_and_BVH=[[float(sign(y,p)[0]),len(x.overlap(y))] for x,y,p in joins],rings={ARM:rings(r,rs,[2,3,4]),SL:rings(sl.world().reshape(-1,12,3),rest[SL].reshape(-1,12,3),[5,6,7])},self_segments={n:selfcross(g[n]) for n in (ARM,SL)})
        row['orientation']={}
        for n in (ARM,SL):
            zzz={}; v=g[n].world();t=g[n].tris
            for diag,tt in [('native',t),('left-only',t if mode=='left-only' else np.array(base[str(float(f))]['native_tris'][n]))]:
                u=v[tt]; areas=norm(np.cross(u[:,1]-u[:,0],u[:,2]-u[:,0])); side=tt[(tt.min(1)//12!=tt.max(1)//12)]; zz=side_orientation(v,side)*np.sign(side_orientation(rest[n],side)); support=np.array([bool(set(x)&ZONE[n]) for x in side]);
                zzz[diag]=dict(min_radial=float(zz.min()),min_radial_affected=float(zz[support].min()),min_radial_stock_support=float(zz[~support].min()),inward=[sorted(x) for x in side[zz<-.05].tolist()],collapsed=[sorted(x) for x in tt[areas<1e-9].tolist()]);
                if diag=='left-only' and mode!='left-only':
                    bv=np.array(base[str(float(f))]['world'][n]); bu=bv[tt]; vnorm=np.cross(u[:,1]-u[:,0],u[:,2]-u[:,0]);bnorm=np.cross(bu[:,1]-bu[:,0],bu[:,2]-bu[:,0]); lab=np.array([bool(set(x)&ZONE[n]) for x in tt]); dot=(vnorm*bnorm).sum(1)/np.maximum(norm(vnorm)*norm(bnorm),1e-20);rat=areas/np.maximum(norm(bnorm),1e-20)
                    zzz[diag].update(min_normal_dot=float(dot[lab].min()),min_area_ratio=float(rat[lab].min()),negative_normal_ids=[sorted(x) for x in tt[lab&(dot<0)].tolist()])
            row['orientation'][n]=zzz
        row['native_tris']={n:g[n].tris.tolist() for n in (ARM,SL)}; row['world']={n:g[n].world().tolist() for n in (ARM,SL)}
        if f in FOCUS:
            c=camera(s,cam,g); row['flank_samples']=boundaries(cam,g,c,{p:actual.get(p,[]) for p in PAIRS}); row['raster']=raster(g,c)
            row['camera_arm_sleeve_xyz']={n:c['xyz'][n].tolist() for n in (ARM,SL)}
        framesout[f]=row
        if i%128==0 or i==len(frames)-1:print(mode,f,flush=True)
    save('geometry-'+mode+'.json.gz',dict(pins_before=head,pins_after=pins(),frames=framesout,hem_plane='positive is inside',join_order=['sl distal center in skin','cu proximal center in skin','cu distal center in palm','arm proximal center in sleeve','sleeve proximal center in skin'],radial_threshold=-.05,area2_threshold_BU2=1e-9,ray_threshold_BU=EPS,segment_threshold_BU=1e-6,flank_spacing_px=.10,flank_step_max_px=.075,resolution=[W,H],camera=OBLIQUE))

if __name__=='__main__':run(sys.argv[-1])
