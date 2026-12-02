"""Frame-resolved right-shape and bilateral collision/visibility audit of frozen Cast."""
import sys, itertools, math
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
from evaluate import Surface, projection, IDS
from measure_pressure import Geo, witness
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from bpy_extras.object_utils import world_to_camera_view
from collections import defaultdict

FLOOR='Rough | ground registration'
EPS=2e-5
ZONE={ARM:set(range(24,60)),SL:set(range(60,96))}
LIMBS=LEFT|RIGHT
CLOSED={*PARTS.values(),*(n+'.001' for n in PARTS.values())}

def norm(x): return np.linalg.norm(x,axis=-1)
def stat(x): return [float(np.min(x)),float(np.median(x)),float(np.max(x))]
def sign(g,p):
    p=np.asarray(p).reshape(-1,3); a,b,c=(g.world()[g.tris[:,i]][None,:,:]-p[:,None,:] for i in range(3))
    dot=lambda u,v:np.einsum('...i,...i->...',u,v)
    na,nb,nc=map(norm,(a,b,c))
    w=np.abs(np.arctan2(dot(a,np.cross(b,c)),na*nb*nc+dot(a,b)*nc+dot(b,c)*na+dot(c,a)*nb).sum(axis=1))/(2*np.pi)
    return np.where(w>.5,-1,1)*np.array([g.tree().find_nearest(x)[3] for x in p])

def section(arm,sleeve):
    # Idealized section at fitted rim plane; also independently test actual cloth triangles.
    rim=sleeve.world()[-12:].astype(float); center=rim.mean(0)
    vh=np.linalg.svd(rim-center)[2]; basis=vh[:2]; n=vh[2]
    rp=(rim-center)@basis.T
    tv=arm.world()[arm.tris]-center
    h=tv@n
    p=[]
    for t,d in zip(tv[(h.min(axis=1)<0)&(h.max(axis=1)>=0)],h[(h.min(axis=1)<0)&(h.max(axis=1)>=0)]):
        hits=[(q + (r-q)*(x/(x-y)))@basis.T for q,r,x,y in zip(t,np.roll(t,-1,axis=0),d,np.roll(d,-1)) if (x<0)!=(y<0)]
        if len(hits)==2:p.extend(hits+[(hits[0]+hits[1])/2])
    if not p:return None
    p=np.asarray(p); u,v=rp,np.roll(rp,-1,axis=0); e=v-u; rel=p[:,None,:]-u
    t=np.clip((rel*e).sum(-1)/(e*e).sum(-1),0,1)
    dist=norm(rel-t[...,None]*e).min(axis=1)
    x,y=p[:,0,None],p[:,1,None]; cross=((u[:,1]>y)!=(v[:,1]>y)) & (x < (v[:,0]-u[:,0])*(y-u[:,1])/(v[:,1]-u[:,1]+1e-100)+u[:,0]); inside=cross.sum(1)%2==1
    return [float(np.where(inside,dist,-dist).min()),int((~inside).sum()),len(p),float(np.max(abs((rim-center)@n)))]

def segment(a,b, i,j):
    points=witness([Vector(v) for v in a.world()[a.tris[i]]],[Vector(v) for v in b.world()[b.tris[j]]])
    if len(points)<3:return None
    x,y=max(itertools.combinations(points[:-1],2), key=lambda p:(p[0]-p[1]).length_squared)
    return (x,y) if (x-y).length>1e-6 else None

def selfcross(g):
    # Discard adjacent-triangle topology hits, but retain pairs with segment outside any common vertex.
    result=[]
    for i,j in g.tree().overlap(g.tree()):
        if i>=j:continue
        a,b=g.tris[i],g.tris[j]; common=set(a)&set(b)
        if len(common)>=2:continue
        sg=segment(g,g,i,j)
        if not sg:continue
        if len(common)==1 and min((v-Vector(g.world()[next(iter(common))])).length for v in sg)<EPS and any((v-Vector(g.world()[next(iter(common))])).length<EPS for v in sg[1:]):
            # Still a real fold if the other endpoint is outside the shared vertex.
            if (sg[0]-sg[1]).length<=EPS:continue
        result.append((tuple(sorted(a.tolist())),tuple(sorted(b.tolist()))))
    return sorted(set(tuple(sorted(k)) for k in result))

def geometry(vertices,tris):
    g=Geo.__new__(Geo); g.tris=tris; g.v=vertices; g.lo,g.hi=vertices.min(0),vertices.max(0); g._tree=None
    return g

def sample_seam(s,cam,g, pairs, vis, reference=None):
    # Per reference intersection segment quadrature. Same world sample evaluated against all occluders.
    frame=cam.data.view_frame(scene=s); lo=np.min(frame,axis=0);hi=np.max(frame,axis=0)
    inv=cam.matrix_world.normalized().inverted(); toward=cam.matrix_world.to_quaternion()@Vector((0,0,1)); clip=cam.data.clip_start
    totals=defaultdict(lambda:[0,0,0.,0.]); mapped=defaultdict(list)
    for (a,b),ov in pairs.items():
        if (a,b)!=(ARM,SL) and (a not in SHAPES or b not in TORSO.values()):continue
        arm,other=g[a],g[b]
        for i,j in ov:
            distal=(a,b)==(ARM,SL)
            if distal and int(other.tris[j].max())<60:continue
            sg=segment(arm,other,i,j)
            if not sg:continue
            zone=bool(set(arm.tris[i])&ZONE[a]); key=' × '.join((a,b))+(' | moved-support' if zone else ' | exact-support')
            if distal:
                key=('hem cap' if other.tris[j].min()>=84 else ('distal wall r6-r7' if other.tris[j].min()>=72 else 'sleeve wall <=r6'))+' | '+key
            row=totals[key]; span=(sg[1]-sg[0]).length
            for u in (.125,.375,.625,.875):
                p=sg[0].lerp(sg[1],u); w=span/4
                row[0]+=1; row[2]+=w
                c=inv@p; z=-c.z-clip
                if lo[0]<=c.x<=hi[0] and lo[1]<=c.y<=hi[1] and EPS<z<cam.data.clip_end-clip:
                    origin=p+toward*z
                    # Cheap projected AABB rejection is delegated to each BVH, occluders ordered nearby first.
                    if not any(g[n].tree().ray_cast(origin,-toward,z-EPS)[0] is not None for n in dict.fromkeys((SL,ARM,b,*vis))):
                        row[1]+=1; row[3]+=w
                        pp=world_to_camera_view(s,cam,p)
                        mapped[key].append((int(pp.x*W),int((1-pp.y)*H)))
    return dict(totals),{k:len(set(v)) for k,v in mapped.items()}

def run(path,scratch,frames,baseline=None):
    s=open_scene(path); s.camera=s.objects[OBLIQUE];s.render.resolution_x=W;s.render.resolution_y=H;s.render.resolution_percentage=100
    base_arm=np.array([tuple(v.co) for v in s.objects[ARM].data.vertices]).reshape(-1,12,3)
    rest=np.diff(base_arm,axis=0)
    ring_edge=norm(np.roll(base_arm,-1,axis=1)-base_arm)
    rows={}; frozen={}; owners={}
    for idx,f in enumerate(frames):
        set_frame(s,f);dg=bpy.context.evaluated_depsgraph_get();cam=s.camera.evaluated_get(dg)
        g={}; vis=[]
        for o in s.objects:
            if o.type not in {'MESH','CURVE'}:continue
            e=o.evaluated_get(dg)
            if e.hide_render:continue
            q=Geo(e)
            if len(q.tris):g[o.name]=q;vis.append(o.name)
        geom={}
        for n in SHAPES:
            q=g[n];geom[n]=(q.world(),q.tris)
        if baseline is None:frozen[f]=geom
        raw={}; ovs={}; selfsets={}; core=sorted(LIMBS & g.keys()); contacts={}
        for a,b in [(a,b) for a in core for b in vis if b not in LIMBS]+list(itertools.combinations(core,2)):
            if (a,b)==(SL,ARM):a,b=b,a
            ov=g[a].overlap(g[b]);
            if ov:raw[a+' × '+b]=len(ov);ovs[(a,b)]=ov
        seam,px=sample_seam(s,cam,g,ovs,vis)
        row=rows[f]={'pairs_BVH':raw,'seams_count_total_visible_arc_BU':seam,'projected_seam_sample_pixels':px}
        for n in sorted((SHAPES.keys()|LEFT)&g.keys()):
            out=selfcross(g[n]);
            if out:selfsets[n]=out
        row['self_true_segment_nonadjacent']=selfsets
        for side in ('','.001'):
            a,sl,cu,pa=(g[n+side] for n in (ARM,SL,CU,PAL))
            r=a.world().reshape(-1,12,3)
            join=[(sl,a,sl.world()[-12:].mean(0)),(cu,a,cu.world()[:12].mean(0)),(cu,pa,cu.world()[-12:].mean(0))]
            row['L' if side else 'R']={
                'join_centers_signed_BU':[float(sign(y,p)[0]) for x,y,p in join],
                'join_triangle_pairs':[len(x.overlap(y)) for x,y,p in join],
                'r2_to_r3_r3_to_r4_longitudinal_ratio':[stat(x) for x in (norm(np.diff(r,axis=0))/norm(rest))[2:4]] if not side else None,
                'r2_r3_r4_circumferential_ratio':[stat(x) for x in (norm(np.roll(r,-1,axis=1)-r)/ring_edge)[2:5]] if not side else None,
                'r2_r3_r4_opposed_span_BU':[stat(x) for x in norm(r[:,:6]-r[:,6:])[2:5]],
                'rim_plane_min_margin_outside_count_sample_count_rim_nonplanarity':section(a,sl) if not side else None,
            }
        if baseline:
            oldrow,oldgeo=baseline[0][f],baseline[1][f]
            for (a,b), ov in ovs.items():
                key=a+' × '+b
                if key not in oldrow['pairs_BVH']:
                    points=[(i,j) for i,j in ov if segment(g[a],g[b],i,j)]
                    if points: contacts[key]=len(points)
            row['candidate_only_reconstructed_pair']=contacts
            row['shape_vs_base']={}
            for n,(v,t) in oldgeo.items():
                cur=g[n].world(); u=v[t];w=cur[t]
                x=np.cross(u[:,1]-u[:,0],u[:,2]-u[:,0]);y=np.cross(w[:,1]-w[:,0],w[:,2]-w[:,0]);mask=np.array([bool(set(k)&ZONE[n]) for k in t]);
                x=x[mask];y=y[mask]; ln=norm(x); lm=norm(y)
                row['shape_vs_base'][n]=[float(norm(cur-v).max()),float((lm/ln).min()),float(((x*y).sum(1)/np.maximum(ln*lm,1e-20)).min()),int(np.sum(lm<1e-9)),bool(np.array_equal(t,g[n].tris))]
            # Isolate right edits: swap only right arm and sleeve for evaluated baseline copies.
            hybrid=dict(g); hybrid.update({n:geometry(*v) for n,v in oldgeo.items()})
            pr={(a,b):hybrid[a].overlap(hybrid[b]) for a,b in itertools.product(SHAPES,TORSO.values())};pr[(ARM,SL)]=hybrid[ARM].overlap(hybrid[SL]);
            row['left_only_same_camera_seams'],row['left_only_seam_pixels']=sample_seam(s,cam,hybrid,pr,vis)
        if f in {32,36,41,42,43,44,48,52}:
            lab={f'{k}_{side}':s.objects[n+('.001' if side=='L' else '')] for k,n in (*PARTS.items(),*((x,x) for x in DIGITS)) for side in 'RL'}
            lab.update({k:s.objects[n] for k,n in TORSO.items()});
            row['ownership']=projection(s,cam,lab,scratch,f,f)
            owners[f]=np.load(scratch/'matched-owner.npy')
        if idx%128==0:print(path.name,f,flush=True)
    return rows,frozen,owners

if __name__=='__main__':
    p=pins(); scratch=Path(sys.argv[sys.argv.index('--')+1]); divisions=int(sys.argv[sys.argv.index('--')+2]); fs=FRAMES(31,53,divisions)
    ar,ag,ao=run(BASE,scratch,fs); br,_,bo=run(CAND,scratch,fs,(ar,ag));
    for f in bo:
        a,b=ao[f],bo[f]; br[f]['ownership_transitions_base_to_candidate']={f'{IDS[i] if i<len(IDS) else "background"} → {IDS[j] if j<len(IDS) else "background"}':int(np.sum((a==i)&(b==j))) for i,j in set(zip(a.ravel(),b.ravel())) if i!=j}
    write('surface-frames.json.gz',dict(definition={'divisions':divisions,'range':[31,53],'samples':len(fs),'ray_epsilon_BU':EPS,'min_segment_length_BU':1e-6,'fixed_camera':OBLIQUE},base=ar,candidate=br,pins_before=p,pins_after=pins()))
