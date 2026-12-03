"""Verify the saved pair, not the proposal. No rendering and no fitting."""
from collections import Counter
import importlib.util
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from gate import (BASE, GLB, HERE, LOCKED, P, TO_G, Strain, crosses, locked,
                  mixer, parts, proposal, sprint_samples, tests)
import bpy
from mathutils import Matrix, Quaternion, Vector
import numpy as np

spec = importlib.util.spec_from_file_location("boot_flex_02_build",HERE/"build.py")
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)
FIELD,FIELD_SHA,STEM,canon,sha = build.FIELD,build.FIELD_SHA,build.STEM,build.canon,build.sha


def geometry(g,o):
    slots,tris = g.match(o)
    data = g.group(o)["attributes"]
    ids = [s[0] for s in slots]
    p,j,w = [g.access(data[k]) for k in ("POSITION","JOINTS_0","WEIGHTS_0")]
    for s in slots:
        assert all(np.all(a[s]==a[s[0]]) for a in (p,j,w)),(o.name,s)
    o.data.calc_loop_triangles()
    assert Counter(map(canon,tris))==Counter(canon(t.vertices) for t in o.data.loop_triangles)
    return np.c_[p[ids],np.ones(len(ids))],j[ids],w[ids],np.asarray(tris),slots


def posed(entry,m):
    p,j,w,*_ = entry
    return np.einsum("vk,vkij,vj->vi",w,m[j],p)[:,:3]


def bind_matrices(g):
    parents = {i:k for k,n in enumerate(g.nodes) for i in n.get("children",())}
    world = {}
    def matrix(i):
        if i not in world:
            n = g.nodes[i]
            x,y,z,w = n.get("rotation",(0,0,0,1))
            m = (Matrix(np.asarray(n["matrix"]).reshape(4,4).T) if "matrix" in n else
                 Matrix.LocRotScale(Vector(n.get("translation",(0,0,0))),
                                    Quaternion((w,x,y,z)),Vector(n.get("scale",(1,1,1)))))
            world[i] = matrix(parents[i])@m if i in parents else m
        return world[i]
    inv = g.access(g.doc["skins"][0]["inverseBindMatrices"]).reshape(-1,4,4).transpose(0,2,1)
    return np.array([P.Z_UP@matrix(i) for i in g.joints])@inv


def flags(o):
    d = o.data
    return ({e.key:(e.use_seam,e.use_edge_sharp,e.select,e.hide) for e in d.edges},
            [(a.name,a.active_render,a.active_clone) for a in d.uv_layers],
            d.uv_layers.active_index, [(g.name,g.lock_weight) for g in o.vertex_groups],
            o.vertex_groups.active_index)


def ordered_faces(actual,reference):
    # Keep B's IDs and the prior owner's IDs for comparable crossing reports,
    # but use the actual exported index buffer as the source of every face.
    a = {canon(t):t for t in actual}
    assert len(a)==len(actual)==len(reference)
    return np.array([a[canon(t)] for t in reference])


def matched_patch(g,o,base,new,cfg,base_flags):
    x,w,f,x2,w2,ff,owners,edges,j,changed = cfg
    p,joints,weights,tri,slots = new
    old_x = base[0][:,:3]@TO_G[:3,:3]
    new_x = p[:,:3]@TO_G[:3,:3]
    assert np.array_equal(new_x[:len(x)],old_x)
    assert np.array_equal(new_x,x2)
    b_w = np.sum(base[2]*(base[1]==j[1]),axis=1)
    n_w = np.sum(weights*(joints==j[1]),axis=1)
    assert np.array_equal(b_w,w)
    assert np.array_equal(n_w,w2)
    for i,a in enumerate(w2):
        if i<len(x) and i not in changed:
            assert np.array_equal(joints[i],base[1][i]) and np.array_equal(weights[i],base[2][i])
        else:
            key = (j[1],0,0,0) if a==1. else (j[0],0,0,0) if a==0. else (*j,0,0)
            mass = (1.,0.,0.,0.) if a in (0.,1.) else (1.-a,a,0.,0.)
            assert np.array_equal(joints[i],key) and np.array_equal(weights[i],np.float32(mass))
            got = {v.group:v.weight for v in o.data.vertices[i].groups}
            expected = {o.vertex_groups[g.nodes[g.joints[k]]["name"]].index: np.float32(m)
                        for k,m in zip(key,mass) if m>0.}
            assert got==expected
    edges0, *metadata = base_flags
    edges1, *actual = flags(o)
    assert actual==metadata
    for e,expected in edges1.items():
        a,b = e
        parent = tuple(edges[b-len(x)]) if a<len(x)<=b and a in edges[b-len(x)] else e
        assert expected==edges0.get(parent,(False,False,True,False)),(o.name,e)

    idx = g.access(40).reshape(-1,3)
    inv = {r:i for i,rs in enumerate(slots) for r in rs}
    corners = {canon([inv[r] for r in rr]):{inv[r]:r for r in rr} for rr in idx if all(r in inv for r in rr)}
    uv,norm = g.access(37),g.access(36)
    uv_err,norm_err = 0.,0.
    for t in o.data.loop_triangles:
        for v,k in zip(t.vertices,t.loops):
            r = corners[canon(t.vertices)][v]
            u,v0 = o.data.uv_layers[0].data[k].uv
            actual_n = np.array(o.data.corner_normals[k].vector)@TO_G[:3,:3].T
            uv_err = max(uv_err,float(np.linalg.norm(np.array([u,1-v0])-uv[r])))
            norm_err = max(norm_err,float(np.linalg.norm(actual_n-norm[r])))
    assert uv_err<2e-7 and norm_err<.00015,(o.name,uv_err,norm_err)

    f,ff = ordered_faces(base[3],f),ordered_faces(tri,ff)
    a_local = np.any(np.isin(f,changed),axis=1)
    b_local = np.any(np.isin(ff,changed+list(range(len(x),len(x2)))),axis=1)
    return (old_x,new_x,b_w,n_w,j,owners,Strain(old_x,f,a_local),Strain(new_x,ff,b_local),
            edges,changed,uv_err,norm_err)


def sprint(raw_b,raw_c,frames,poses_b,poses_c,checks):
    results = {}
    for n,c in checks.items():
        s = n[-1]
        _,_,w0,w1,j,owners,a,b,*_ = c
        target = 4. if s=="R" else 10.
        data = []
        for frame,m0,m1 in zip(frames,poses_b,poses_c):
            p,q = posed(raw_b[n],m0),posed(raw_c[n],m1)
            c0,c1 = crosses(p,a.f),crosses(q,b.f)
            d0,d1 = a.measure(p,m0,w0,j),b.measure(q,m1,w1,j)
            data.append({"frame":float(frame),"B":dict(d0,crossings=c0),"patch":dict(d1,crossings=c1),
                         "new_crossings":[[i,k] for i,k in c1 if tuple(sorted((owners[i],owners[k]))) not in c0],
                         "vertices_212_to_218_foot_frame":[(np.c_[z[212:219],np.ones(7)]@np.linalg.inv(m[j[0]]@TO_G).T)[:,:3].tolist()
                                                          for z,m in ((p,m0),(q,m1))]})
        at = next(d for d in data if d["frame"]==target)
        results[s] = {
            "exact":at,"around_exact_1_32_frame":[d for d in data if 0<abs(d["frame"]-target)<=2/32],
            "B_crossing_samples":sum(bool(d["B"]["crossings"]) for d in data),
            "patch_crossing_samples":[[d["frame"],d["patch"]["crossings"]] for d in data if d["patch"]["crossings"]],
            "patch_negative_local_face_samples":[d["frame"] for d in data if d["patch"]["negative_local_faces"]],
            "minimum":{key:min(data,key=lambda d:d["patch"][key])
                       for key in ("min_edge","min_area","min_signed_local_area","edge_214_215")}}
    return results


def run_witness(raw_b,raw_c,checks,poses,labels):
    out = {}
    for n,c in checks.items():
        *_,edges,changed,uv,norm = c
        data = []
        for m,label in zip(poses,labels):
            if label[0]!="Run":
                continue
            p,q = posed(raw_b[n],m),posed(raw_c[n],m)
            d = np.linalg.norm(q[:len(p)]-p,axis=1)
            assert not d[np.setdiff1d(np.arange(len(p)),changed)].any()
            mid = np.linalg.norm(q[len(p):]-p[edges].mean(axis=1),axis=1)
            data.append({"frame":label[1],"posterior_old_max_delta_u":float(d.max()),
                         "posterior_new_midpoint_vs_B_max_delta_u":float(mid.max())})
        out[n[-1]] = {"witness":next(d for d in data if d["frame"]==(3. if n.endswith("R") else 11.)),
                      "max":max(data,key=lambda d:max(v for k,v in d.items() if k!="frame"))}
    return out


def source_eval(labels,poses,data):
    scene = bpy.context.scene
    rig = bpy.data.objects["Angler | skeleton"]
    result = {}
    for (name,f),m in zip(labels,poses):
        rig.animation_data.action = bpy.data.actions[name]
        rig.animation_data.action_slot = bpy.data.actions[name].slots[0]
        scene.frame_set(int(f))
        dg = bpy.context.evaluated_depsgraph_get()
        for n,g in data.items():
            o = bpy.data.objects[n].evaluated_get(dg)
            observed = np.asarray([o.matrix_world@v.co for v in o.data.vertices])
            err = float(np.linalg.norm(posed(g,m)-observed,axis=1).max())
            if err>result.get(name,(0.,))[0]:
                result[name] = (err,f,n)
    assert all(v[0]<.00005 for v in result.values()),result
    return result


def main():
    manifest = json.loads(STEM.with_suffix(".json").read_text())
    assert manifest["B_locked"]==LOCKED
    for suffix in LOCKED:
        assert sha(STEM.with_suffix(suffix).read_bytes())==manifest["sha"][suffix]
    assert sha(FIELD.read_bytes())==FIELD_SHA==manifest["field_sha256"]
    b = locked()
    rig0,mesh0 = P.rig_snapshot(),P.mesh_snapshot()
    field = json.loads(FIELD.read_bytes())
    raw_b = {o.name:geometry(b,o) for o in parts()}
    configs = {o.name:(proposal(b,o,field),flags(o)) for o in parts() if o.name.startswith("Boot upper")}
    g = GLB(STEM.with_suffix(".glb").read_bytes())
    assert g.buf[:len(b.buf)]==b.buf
    assert set(g.doc)==set(b.doc)
    assert all(g.doc[key]==b.doc[key] for key in b.doc if key not in ("accessors","bufferViews","buffers"))
    assert g.doc["bufferViews"][:len(b.doc["bufferViews"])]==b.doc["bufferViews"]
    assert {i for i,(a,c) in enumerate(zip(b.doc["accessors"],g.doc["accessors"])) if a!=c}==set(range(35,41))
    assert np.array_equal(bind_matrices(b),bind_matrices(g))

    bpy.ops.wm.open_mainfile(filepath=str(STEM.with_suffix(".blend")),load_ui=False)
    assert P.rig_snapshot()==rig0
    mesh1 = P.mesh_snapshot()
    assert mesh0.keys()==mesh1.keys() and all(mesh1[n]==m for n,m in mesh0.items() if n not in configs)
    raw_c = {o.name:geometry(g,o) for o in parts()}
    checks = {}
    bind_err = {}
    neutral = bind_matrices(g)
    for o in parts():
        n = o.name
        err = float(np.linalg.norm(posed(raw_c[n],neutral)-np.array([o.matrix_world@v.co for v in o.data.vertices]),axis=1).max())
        assert err<.00005,(n,err)
        bind_err[n] = err
        if n in configs:
            checks[n] = matched_patch(g,o,raw_b[n],raw_c[n],*configs[n])
            changed = set(checks[n][-3])
            assert {i for i,(u,v) in enumerate(zip(mesh0[n]["weights"],mesh1[n]["weights"])) if u!=v}==changed
            assert mesh0[n]["materials"]==mesh1[n]["materials"]
        else:
            assert all(np.array_equal(a,c) for a,c in zip(raw_b[n][:4],raw_c[n][:4]))

    rows,frames = sprint_samples()
    extra,labels = tests()
    extra_ids = [i for i,l in enumerate(labels)
                 if l[0]=="Run" or (l[0]!="Blend" and float(l[1]).is_integer())]
    labels = [labels[i] for i in extra_ids]
    all_rows = [dict(r,tick=i) for i,r in enumerate(rows+[extra[i] for i in extra_ids])]
    m0 = mixer(BASE.with_suffix(".glb"),all_rows)
    m1 = mixer(STEM.with_suffix(".glb"),all_rows)
    assert np.array_equal(m0,m1)
    sub = sprint(raw_b,raw_c,frames,m0[:len(rows)],m1[:len(rows)],checks)
    extra_poses = m1[len(rows):]
    integer = [i for i,l in enumerate(labels) if float(l[1]).is_integer()]
    payload = {
        "sha":manifest["sha"],"field_sha256":FIELD_SHA,"B_locked":LOCKED,
        "sprint_samples_per_side":len(rows),"sprint_subframe_step":1/32,
        "all_31_export_pose_matrices_exact_B":True,
        "unchanged_parts_position_joint_weight_index_data_exact_B":True,
        "Run_unmodified_pose_samples":sum(l[0]=="Run" for l in labels),
        "Run_local_geometry":run_witness(raw_b,raw_c,checks,extra_poses,labels),
        "bind_max_error_u_by_part":bind_err,
        "source_pose_parity_integer_frames":len(integer),
        "source_pose_max_error_u_frame_part":source_eval([labels[i] for i in integer],extra_poses[integer],raw_c),
        "source_corner_parity_on_readback":{n:{"UV":c[-2],"normal":c[-1]} for n,c in checks.items()},
        "sprint":sub,
    }
    (HERE/"sprint-export.json").write_text(json.dumps(payload,indent=2)+"\n")
    prior = json.loads((HERE/"sprint-in-memory.json").read_text())
    for side,data in sub.items():
        at = data["exact"]
        assert len(at["B"]["crossings"])==3 and not at["patch"]["crossings"]
        assert at["patch"]["edge_214_215"]>at["B"]["edge_214_215"]
        assert not data["patch_crossing_samples"] and not data["patch_negative_local_face_samples"],(side,data)
        for k,value in data["minimum"].items():
            assert abs(value["patch"][k]-prior[side]["minimum"][k]["patch"][k])<2e-6,(side,k)
        print(f"Sprint f{at['frame']:g} {side} edge 214–215: "
              f"{at['B']['edge_214_215']:.5%} → {at['patch']['edge_214_215']:.5%}; "
              f"3 → 0 intersections; none intersect or flip in {len(rows)} samples.",flush=True)
    print("Saved-pair bind, source, split UV/normal and protected GLB checks passed.",flush=True)


if __name__=="__main__":
    main()
