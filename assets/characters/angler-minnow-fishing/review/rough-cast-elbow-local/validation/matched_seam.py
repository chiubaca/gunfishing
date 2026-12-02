"""Counterpart-aware screen-space check: measure actual visible same-camera seam relocation.

A center ray must reach the actual intersecting triangles; side rays spaced +/-0.10
native px normal to the projected seam must hit the two named counterparts first.
Report projected movement vs the nearest visible stock seam sample, not extra triangle IDs.
"""
import sys,os
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from surface_check import *

PAIRS=[(SL,'Hood • rolled throat -1'),(ARM,'Hood • rolled throat -1'),(SL,'Vest • right leaf'),(SL,'Undershirt • fitted linen')]

def measure(s,f):
    set_frame(s,f);dg=bpy.context.evaluated_depsgraph_get();cam=s.camera.evaluated_get(dg)
    camframe=np.array(cam.data.view_frame(scene=s)); mins=camframe.min(0);maxs=camframe.max(0)
    toward=cam.matrix_world.to_quaternion()@Vector((0,0,1)); horizontal=cam.matrix_world.to_quaternion()@Vector((1,0,0));vertical=cam.matrix_world.to_quaternion()@Vector((0,1,0)); inv=cam.matrix_world.normalized().inverted(); psize=(maxs[0]-mins[0])/W
    g={}; screen={}
    for o in s.objects:
        if o.type not in {'MESH','CURVE'}:continue
        e=o.evaluated_get(dg)
        if e.hide_render:continue
        v=Geo(e)
        if not len(v.tris):continue
        coords=v.world()@np.array(inv.to_3x3()).T+np.array(inv.translation)
        screen[o.name]=(coords[:,:2].min(0),coords[:,:2].max(0));g[o.name]=v
    def candidates(loc):return [n for n,(lo,hi) in screen.items() if lo[0]-.0001<=loc.x<=hi[0]+.0001 and lo[1]-.0001<=loc.y<=hi[1]+.0001]
    def nearest(loc, pt, names):
        z=-loc.z-cam.data.clip_start; origin=pt+toward*z
        near=float('inf'); name=None
        for n in names:
            _,_,_,dist=g[n].tree().ray_cast(origin,-toward,cam.data.clip_end-cam.data.clip_start)
            if dist is not None and dist<near:near=dist;name=n
        return z,near,name
    all={}
    for a,b in PAIRS:
        samples=[]; none=0
        for i,j in g[a].overlap(g[b]):
            sg=segment(g[a],g[b],i,j)
            if not sg:continue
            x,y=sg; qa=np.array(inv@x);qb=np.array(inv@y); tangent=qb[:2]-qa[:2]
            l=np.linalg.norm(tangent)/psize
            if l<.0001:continue
            dx,dy=np.array([-tangent[1],tangent[0]])*.10*psize/(l*psize)
            v=horizontal*dx+vertical*dy
            count=max(1,math.ceil(l/.075))
            for k in range(count):
                p=x.lerp(y,(k+.5)/count); loc=inv@p
                ns=candidates(loc)
                z,actual,n=nearest(loc,p,ns)
                if actual<z-EPS or n not in {a,b}:continue
                p0=inv@(p-v);p1=inv@(p+v)
                _,_,n0=nearest(p0,p-v,candidates(p0)); _,_,n1=nearest(p1,p+v,candidates(p1));
                if {n0,n1}=={a,b}:
                    samples.append([float((loc.x-mins[0])/psize),float((maxs[1]-loc.y)/psize),float(l/count),int(bool(set(g[a].tris[i])&ZONE[a]))])
        all[a+' × '+b]=samples
    return all

def collect(path,frames):
    s=open_scene(path); s.camera=s.objects[OBLIQUE];s.render.resolution_x=W;s.render.resolution_y=H;s.render.resolution_percentage=100
    return {f:measure(s,f) for f in frames}

if __name__=='__main__':
    start=pins();fs=list(map(float,sys.argv[sys.argv.index('--')+1:])); a=collect(BASE,fs);b=collect(CAND,fs)
    out={}
    for f in fs:
        out[f]={}
        for n in a[f]:
            x=np.asarray(a[f][n]).reshape(-1,4); y=np.asarray(b[f][n]).reshape(-1,4)
            q=np.min(norm(x[None,:,:2]-y[:,None,:2]),axis=1) if len(x) else np.full(len(y),999.)
            out[f][n]={'base_candidate_boundary_projected_arc_px':[float(z[:,2].sum()) for z in (x,y)],'candidate_arc_over_one_native_px_from_base_px':float(y[q>1,2].sum()),'candidate_moved_support_arc_over_one_px_from_base_px':float(y[(q>1)&(y[:,3]>0),2].sum()),'peak_distance_to_visible_base_seam_px':float(q.max()) if len(q) and len(x) else None,'base_samples_px':x.tolist(),'candidate_samples_px':y.tolist()}
    write(os.environ.get('SEAM_OUT','matched-seam.json.gz'),dict(pins_before=start,pins_after=pins(),resolution=[W,H],center_ray_epsilon_BU=EPS,flank_offset_native_px=.10,rows=out))
