"""Dedicated new-collar/visible seam check and diagnostic rest-relative orientation on arm loft."""
import sys
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from surface_check import *
from collections import Counter
import evaluate
BINDING='Shirt • collar binding'
# Extend the fixed-camera intersection visibility pass specifically for the added physical counterpart.
evaluate.TORSO['collar']=BINDING

def side_orientation(v,t):
    rings=v.reshape(-1,12,3); c=rings.mean(1); pts=v[t]
    normal=np.cross(pts[:,1]-pts[:,0],pts[:,2]-pts[:,0]); outward=(v[t]-c[t//12]).mean(1)
    return (normal*outward).sum(1)/np.maximum(norm(normal)*norm(outward),1e-20)

def one(s,pose,prior=None):
    geo={};vis=[]; dg=bpy.context.evaluated_depsgraph_get(); cam=s.camera.evaluated_get(dg)
    for o in s.objects:
        if o.type in {'MESH','CURVE'}:
            e=o.evaluated_get(dg)
            if not e.hide_render:
                v=Geo(e)
                if len(v.tris):geo[o.name]=v;vis.append(o.name)
    arm=geo[ARM]; sleeve=geo[SL]; collar=geo[BINDING]; ov=sleeve.overlap(collar)
    detail=[]; points=[]
    for i,j in ov:
        sg=segment(sleeve,collar,i,j)
        if sg:
            detail.append([sleeve.tris[i].tolist(),collar.tris[j].tolist(),(sg[0]-sg[1]).length])
            points.extend([sg[0],sg[1]])
    if ov:
        seam,pixels=sample_seam(s,cam,geo,{(SL,BINDING):ov},vis)
    else: seam,pixels={},{}
    # Compare native tessellation and held-baseline diagonal. Test winding against
    # radial direction from live ring centers, signed using the rest loft orientation.
    v=arm.world(); rest=np.array([tuple(a.co) for a in s.objects[ARM].data.vertices]); out={}
    for label,t in [('native',arm.tris),('base_diagonal',prior['triangles'] if prior else arm.tris)]:
        side=t[(t.min(1)//12>0)&(t.max(1)//12<6)&(t.min(1)//12!=t.max(1)//12)]
        z=side_orientation(v,side)*np.sign(side_orientation(rest,side));
        out[label]={'min_radial_dot':float(z.min()),'inward_triangles':sorted(tuple(sorted(row)) for row in side[z<-.05].tolist())}
    row={'arm_orientation':out,'triangles':arm.tris,'collar_child_contacts':detail,'collar_seams':seam,'collar_ray_pixels':pixels}
    return row

def collect(path,fs,base=None):
    s=open_scene(path); s.camera=s.objects[OBLIQUE];s.render.resolution_x=W;s.render.resolution_y=H;s.render.resolution_percentage=100
    r={}
    for f in fs:
        set_frame(s,f);r[f]=one(s,f,base[f] if base else None)
    return r

if __name__=='__main__':
    head=pins(); fs=FRAMES(31,53,32); b=collect(BASE,fs); c=collect(CAND,fs,b)
    for x in (b,c):
        for r in x.values(): del r['triangles']
    write('detail-frames.json.gz',{'base':b,'candidate':c,'pins_before':head,'pins_after':pins()})
