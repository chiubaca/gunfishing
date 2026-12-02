"""Check native left loft orientations relative to their own ring axes and rest winding.
Inherited construction fold directions are reported, not equated to topology edits.
"""
import sys
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
from detail_check import side_orientation
from measure_pressure import Geo
NAMES=[n+'.001' for n in PARTS.values()]

def sample(path):
    s=open_scene(path); out={}; rest={n:np.array([tuple(v.co) for v in s.objects[n].data.vertices]) for n in NAMES}
    for f in FRAMES(31,53,32):
        set_frame(s,f);dg=bpy.context.evaluated_depsgraph_get();row={}
        for n in NAMES:
            g=Geo(s.objects[n].evaluated_get(dg)); t=g.tris; v=g.world();
            raw=t[(t.min(1)//12!=t.max(1)//12)]; q=side_orientation(rest[n],raw); t=raw[abs(q)>.05]; q=q[abs(q)>.05]
            z=side_orientation(v,t)*np.sign(q)
            pts=v[g.tris]; area2=np.linalg.norm(np.cross(pts[:,1]-pts[:,0],pts[:,2]-pts[:,0]),axis=1)
            row[n]=dict(min_radial_dot=float(z.min()),inward_radial_triangles=sorted(tuple(sorted(ids)) for ids in t[z<-.05].tolist()),ignored_ambiguous_rest_radial_triangles=len(raw)-len(t),native_collapsed_triangles=int(np.sum(area2<1e-9)))
        out[f]=row
    return out

if __name__=='__main__':
    p=pins(); a,b,c=(sample(x) for x in (BASE,CAND,STUDY));
    unmatched=[f for f in b if 32<=f<=52 and b[f]!=c[f]]
    write('left-orientation.json.gz',dict(base=a,candidate=b,study=c,candidate_vs_study_inside_mismatch=unmatched,pins_before=p,pins_after=pins(),rest_and_inward_abs_threshold=.05,collapse_double_area_BU2=1e-9))
    assert not unmatched, unmatched
