"""Read the saved files and reuse Sole 02's topology and pose stress checks."""
import importlib.util
import json
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Vector

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import build
from build import BASE, OUT, LOCK, SOLE, digest, open_blend

# The existing check resolves its own ``build`` and Design 01 helpers.
sys.modules.pop("build")
spec = importlib.util.spec_from_file_location("sole02_check", build.CONTROL/"check.py")
prior = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prior)
sys.modules["build"]=build
old=prior.old


def eval_counts(side):
    dg=bpy.context.evaluated_depsgraph_get()
    out={}
    for n in old.names(side,False):
        d=bpy.data.objects[n].evaluated_get(dg).data
        d.calc_loop_triangles()
        out[n]=len(d.loop_triangles)
    return dict(sole=out[SOLE+side], full_boot=sum(out.values()))


def skirt(o):
    b=prior.tree(*prior.solid_mesh(o))
    cap=bpy.data.objects[f"Boot blockout • faceted toe cap .{o.name[-1]}"]
    pts=prior.points(cap)
    lap=[]
    for i in (0,1,2,3,4,5,6,7,8,9,17,18,26,27,35,36,44,45,53,54,62,63,71):
        x,y,z=pts[i]
        hit,*_=b.ray_cast(Vector((x,y,.27)),Vector((0,0,-1)))
        lap.append([i,None if hit is None else float(hit.z-z)])
    return lap


def snapshot_soles(report, rings=None):
    d={}
    for s in "RL":
        o=bpy.data.objects[SOLE+s]
        g=prior.topo(o,False)
        # Sole 02's strict mode hard-codes a 16-pad plan. Keep its generic
        # strict tests but not that pad count.
        assert g["euler"]==2 and g["signed_volume"]>0 and g["min_edge"]>1e-5 and g["min_triangle_area"]>1e-9
        x,t=prior.solid_mesh(o)
        links=[set() for _ in x]
        for a,b,c in t:
            links[a].update((b,c))
            links[b].update((c,a))
            links[c].update((a,b))
        seen,todo={0},[0]
        while todo:
            found=links[todo.pop()]-seen
            seen.update(found)
            todo.extend(found)
        assert len(seen)==len(x),o.name
        g["connected_components"]=1
        b=prior.tree(x,t)
        assert not [(a,c) for a,c in b.overlap(b) if a<c and not (set(t[a]) & set(t[c]))], o.name
        assert all(g["floor_components_area"][p] and min(g["floor_components_area"][p])>.002
                   for p in ("forefoot","heel"))
        if rings:
            sign=1 if s=="L" else -1
            border = rings[s]
            segments = np.array(list(zip(border,border[1:]+border[:1])))
            a=segments[:,0]
            e=segments[:,1]-a
            ring_poly=list(map(Vector,border))
            xy=x[:,:2]*[sign,1]
            for v in xy:
                # Exact max envelope can allow added stations, but no
                # vertex can extend beyond it. All old corners still exist.
                if not build.s02.contains(v,ring_poly):
                    frac=np.clip(np.sum((v-a)*e,axis=1)/np.sum(e*e,axis=1),0,1)
                    assert np.min(np.linalg.norm(v-a-e*frac[:,None],axis=1))<2e-6,(s,v)
            assert all(np.linalg.norm(xy-a,axis=1).min()<2e-6 for a in border)
        counts=eval_counts(s)
        assert counts["sole"]==g["triangles"]
        floor=x[abs(x[:,2]-.004)<prior.EPS]
        lap=skirt(o)
        report[s]=dict(mesh=g,bounds=old.box(x),floor_vertex_bounds=old.box(floor),evaluated_triangles=counts,
                       toe_lower_skirt_vertex_lap=lap)
        d[s]=(old.obj(o),old.mesh(o))
    return d


def main():
    assert "--verify-only" in sys.argv and digest(BASE)==LOCK
    report={"sha256":{p.name:digest(p) for p in (BASE,OUT)}}
    open_blend(BASE)
    snap=old.snap(prior.SOLES)
    rings={s:[np.array(v) for v in build.ring(bpy.data.objects[SOLE+s])] for s in "RL"}
    report["sole_02"]={}
    originals=snapshot_soles(report["sole_02"])
    base,fit0=prior.samples()
    open_blend(OUT)
    for a,b,label in zip(snap,old.snap(prior.SOLES),prior.LABELS):
        assert a==b,label
    report["exact_saved_file_snapshots"]=prior.LABELS
    report["sole_03"]={}
    saved=snapshot_soles(report["sole_03"],rings)
    report["max_planform_corners_and_bounds_retained"]=True
    for s in "RL":
        a,b=report["sole_02"][s],report["sole_03"][s]
        for key in ("min","max"):
            assert np.allclose(a["bounds"][key],b["bounds"][key],rtol=0,atol=prior.EPS)
            assert np.allclose(a["floor_vertex_bounds"][key],b["floor_vertex_bounds"][key],rtol=0,atol=prior.EPS)
        for (i,old_lap),(_,new_lap) in zip(a["toe_lower_skirt_vertex_lap"],b["toe_lower_skirt_vertex_lap"]):
            assert i>=9 or abs(new_lap-old_lap)<prior.EPS,(s,i,old_lap,new_lap)
            if old_lap is not None and old_lap>1e-4:
                assert new_lap is not None and new_lap>1e-4,(s,i,old_lap,new_lap)
        tags=lambda v:(v[0],v[1][:2],v[1][3:5],[(u[:3]) for u in v[1][2]])
        assert tags(saved[s])==tags(originals[s]),s
        b["triangle_reduction_fraction"]=1-b["evaluated_triangles"]["sole"]/a["evaluated_triangles"]["sole"]
    new,fit1=prior.samples()
    report["clearance"]={}
    failures=[]
    for (action,f),before in fit0.items():
        item={"marked_side":prior.STRESS[action,f],"requested_pose":(action,f) in prior.FIT}
        for s in "RL":
            a,b=before[s],fit1[action,f][s]
            item[s]={}
            for n in sorted(a.keys()|b.keys()):
                h0,h1=a.get(n,{}),b.get(n,{})
                summarize=lambda h:dict(triangle_pairs=h.get("pairs",0),
                    cloth_triangles_on_boundary=len(h.get("triangles",[])),
                    sampled_cloth_points_inside=len(h.get("inside",set())),
                    max_sampled_inside_distance=h.get("depth",0.))
                added=len(h1.get("inside",set())-h0.get("inside",set()))
                row=dict(sole_02=summarize(h0),sole_03=summarize(h1),newly_inside_sample_points=added)
                item[s][n]=row
                if not h0 or added or h1.get("depth",0.)>h0["depth"]+prior.EPS:
                    failures.append((action,f,s,n,row))
        report["clearance"][f"{action} f{f:g}"]=item
    report["sole_min_Z"]={"poses":len(prior.SCHEDULE),"step_frame":.25,
                          "clips":"Walk 1–33, Run 1–17, Sprint 1–13, 24 fps",
                          "Walk_f18_sole_bounds":{"sole_02":base["Walk",18],"sole_03":new["Walk",18]}}
    for s in "RL":
        dz,key=max((abs(base[k][s]["min"][2]-new[k][s]["min"][2]),k) for k in prior.SCHEDULE)
        if dz>=prior.EPS:
            failures.append(("min Z",s,dz,key))
        report["sole_min_Z"][s]={"max_abs_delta":dz,"pose":key}
    build.main()
    assert all(saved[s][1]==old.mesh(bpy.data.objects[SOLE+s]) for s in "RL")
    report["rebuild_matches_saved_outsole_meshes"]=True
    report["failures"]=failures
    (HERE/"measurements.json").write_text(json.dumps(report,indent=2)+"\n")
    assert not failures,failures
    print("Saved-file validation passes. Counts:",[v["evaluated_triangles"] for v in report["sole_03"].values()])


if __name__=="__main__":
    main()
