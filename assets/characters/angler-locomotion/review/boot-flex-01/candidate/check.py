"""Read back the exact staged model; use recorded and phase-matched Three.js skinning."""
from collections import defaultdict
import copy
import importlib.util
import json
import math
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import bpy
from mathutils import Matrix, Vector
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build import BASE, GLB, HERE, LANDMARKS, REVIEW, STEM, digest, locked, parts

spec = importlib.util.spec_from_file_location("garment_probe", REVIEW/"garment-01/candidate/probe.py")
P = importlib.util.module_from_spec(spec)
spec.loader.exec_module(P)
from probe import Shape, WEIGHTS, camera, visible

P.STEM["flex"] = STEM
TICKS = (*range(314,321),519,*range(606,611),628)
TO_G = np.array(P.Z_UP.inverted())
CLIPS = {"Idle":72, "Walk":32, "Run":16, "Sprint":12}
TEST_PHASES = 96


def tests():
    rows, labels = [], []
    def add(label, times, weights, rest_t=0., moving=1.):
        r = copy.deepcopy(P.ROWS[0])
        r.update(tick=len(rows),clipTimes=times,weights=weights,movingWeight=moving)
        r["rest"]["time"] = rest_t
        rows.append(r)
        labels.append(label)
    for clip,n in CLIPS.items():
        for i in range(n*4):
            k = list(CLIPS).index(clip)-1
            add((clip,i/4+1), [i/96 if j==k else 0. for j in range(3)],
                [float(j==k) for j in range(3)],i/96 if k<0 else 0.,float(k>=0))
    for v in (0.,.25,.5,.75,1.):
        for i in range(TEST_PHASES):
            p = i/TEST_PHASES
            add(("Blend",v,p), [p*CLIPS["Walk"]/24,p*CLIPS["Run"]/24,0.],[1-v,v,0.])
    return rows, labels


def validated(native=False):
    raw = locked()
    manifest = json.loads(STEM.with_suffix(".json").read_text())
    for e,sha in manifest["sha"].items():
        assert digest(STEM.with_suffix(e).read_bytes())==sha
    bpy.ops.wm.open_mainfile(filepath=str(BASE.with_suffix(".blend")), load_ui=False)
    topo = P.topology(parts())
    boots = {s:P.Boot(parts(),s,topo) for s in "LR"}
    rig, mesh = P.rig_snapshot(), P.mesh_snapshot()
    ctrl = P.Replay("control",topo)
    bpy.ops.wm.open_mainfile(filepath=str(STEM.with_suffix(".blend")), load_ui=False)
    assert P.rig_snapshot() == rig
    new = P.mesh_snapshot()
    assert new.keys() == mesh.keys()
    rebuilt = GLB(raw[".glb"])
    flex = P.Replay("flex",topo)
    changes = manifest["changed"]
    for n,b in mesh.items():
        a = new[n]
        if n not in changes:
            assert a==b,n
            continue
        obs = {i for i,(x,y) in enumerate(zip(b["weights"],a["weights"])) if x!=y}
        assert obs == {x["vertex"] for x in changes[n]} and all(a[k]==b[k] for k in b if k!="weights"),n
        o = bpy.data.objects[n]
        assert len(o.modifiers)==1 and not o.modifiers[0].use_deform_preserve_volume
        for x in changes[n]:
            if n.startswith("Boot upper"):
                p = o.matrix_world@o.data.vertices[x["vertex"]].co
                assert p.z>LANDMARKS["foot_lock_z"] and p.y>LANDMARKS["toe_y"]
            expected = {g.name:x[g.name.split(".")[0]] for g in o.vertex_groups
                        if x[g.name.split(".")[0]]>0.}
            assert a["weights"][x["vertex"]]==expected
        for attr in ("JOINTS_0","WEIGHTS_0"):
            ac = rebuilt.group(o)["attributes"][attr]
            ids = [i for x in changes[n] for i in x["glb_rows"]]
            rebuilt.access(ac)[ids] = flex.runtime.access(ac)[ids]
    assert rebuilt.serialize()==STEM.with_suffix(".glb").read_bytes()
    assert np.array_equal(ctrl.poses,flex.poses)
    for n,(p,j,w) in ctrl.data.items():
        assert np.array_equal(p, flex.data[n][0])
        if n not in changes:
            assert np.array_equal(flex.data[n][1],j) and np.array_equal(flex.data[n][2],w)
    extra = None
    if native:
        rows, labels = tests()
        orig = P.SAMPLES
        try:
            with TemporaryDirectory(prefix="phase-",dir=HERE) as tmp:
                P.SAMPLES = Path(tmp)/"samples.jsonl"
                P.SAMPLES.write_text("\n".join(map(json.dumps,rows)))
                replay = P.Replay("flex",topo)
                extra = replay, labels
        finally:
            P.SAMPLES = orig
    return ctrl,flex,boots,topo,manifest,extra


def at(replay,pose):
    return {n:np.einsum("vk,vkij,vj->vi",w,pose[j],p)[:,:3]
            for n,(p,j,w) in replay.data.items()}


def measure_fixed(rest, part, topo):
    o = bpy.data.objects[part]
    p = rest[part]
    edges = np.asarray([tuple(e.vertices) for e in o.data.edges])
    triangles = np.asarray(topo[part][0])
    tri = p[triangles]
    return edges, triangles, np.linalg.norm(p[edges[:,1]]-p[edges[:,0]],axis=1), triangle_areas(tri), volume(tri)


def triangle_areas(t):
    return .5*np.linalg.norm(np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]),axis=1)


def volume(t):
    t = t - t[:,0].mean(axis=0)
    return abs(float(np.einsum("ij,ij->", t[:,0],np.cross(t[:,1],t[:,2]))/6))


def strains(p,fixed):
    edges, tri, lengths, areas, v = fixed
    r = np.linalg.norm(p[edges[:,1]]-p[edges[:,0]],axis=1)/lengths
    a = triangle_areas(p[tri])/areas
    return {"edge_percentile_5_50_95":np.percentile(r,(5,50,95)).tolist(),
            "edge_min_max":[float(r.min()),float(r.max())],
            "min_edge_verts":edges[r.argmin()].tolist(),"max_edge_verts":edges[r.argmax()].tolist(),
            "area_min_max":[float(a.min()),float(a.max())],
            "volume_fraction":volume(p[tri])/v}


def angles(poses,ind,s):
    f, sh = (poses[ind[k+"."+s]]@TO_G for k in ("foot","shin"))
    rel = np.linalg.solve(f[:3,:3],sh[:3,:3])
    # Signed flex: shin-axis forward (towards toe/−Y) in foot rest frame.
    pitch = math.degrees(math.atan2(-rel[1,2],rel[2,2]))
    total = math.degrees(math.acos(np.clip((np.trace(rel)-1)/2,-1,1)))
    return pitch,total


def shell_overlap(boot,p,topo,find):
    c,u = [boot.boot[k] for k in ("collar","upper")]
    coll,up = find[c],find[u]
    lower = p[c][72:96]
    ds = [up.bvh.find_nearest(q)[3] for q in lower]
    return {"crossed_triangle_pairs":len(coll.bvh.overlap(up.bvh)),
            "lower_ring_in_upper":sum(up.contains(Vector(q)) for q in lower),
            "lower_ring_to_upper_max_u":max(ds)}


def wall(pts,boot,topo,find):
    """Bilateral posed-shell crossing samples, independent of the old rigid-wall pose.

    A sampled point must lie outside the union and beyond a side-facing
    triangle; visible witnesses are additionally tested on the actual camera ray.
    Ordinary openings above the rim are excluded using the posed collar axis.
    """
    a,b,c = [boot.boot[k] for k in ("collar","upper","sole")]
    centers = pts[a].reshape(4,24,3).mean(axis=1)
    collar_axis = Vector(centers[0]-centers[-1]).normalized()
    top = Vector(centers[0])
    ta = np.asarray([collar_axis.dot(Vector(q)-top) for q in pts[a][:24]])
    out, samples = {}, []
    for part,n in boot.body.items():
        p = pts[n]
        tri = boot.sampler[part]
        for key,shell in (("collar",a),("upper",b)):
            shape = find[shell]
            pairs = [(i,j) for i,j in find[n].bvh.overlap(shape.bvh) if key!="collar" or j in boot.wall]
            name = f"{boot.side}/{part}/{key}"
            out[name] = {"wall_pairs":len(pairs),"samples":0,"max_u":0.,"strict_px":0.,"witness":None}
            if not pairs:
                continue
            for tid in sorted({i for i,_ in pairs}):
                v = p[tri[tid]]
                area = float(triangle_areas(v[None])[0])
                for w in WEIGHTS:
                    q = Vector(np.asarray(w)@v)
                    if (q-top).dot(collar_axis)>float(ta.max())-.003:
                        continue
                    h, norm, face, d = shape.bvh.find_nearest(q)
                    if not .003<d<.13 or (q-h).dot(norm)<.002:
                        continue
                    if key=="collar" and (face not in boot.wall or abs(norm.dot(collar_axis))>.85):
                        continue
                    if any(find[s].contains(q) for s in (a,b,c)):
                        continue
                    samples.append({"side":boot.side,"boot":key,"part":part,"part_name":n,
                                    "tri":tid,"pos":list(q),"outside_by":d,"area_share":area/len(WEIGHTS)})
                    out[name]["samples"]+=1
                    out[name]["max_u"]=max(out[name]["max_u"],d)
    return out,samples


def scan(p,boots,topo,row=None):
    find = {n:Shape(p[n],*topo[n]) for boot in boots.values() for n in (*boot.body.values(),*boot.boot.values())}
    output,samples,seams = {},[],{}
    for s,b in boots.items():
        sub,hit = wall(p,b,topo,find)
        output.update(sub)
        samples.extend(hit)
        seams[s] = shell_overlap(b,p,topo,find)
    if row:
        for hit in visible(row,p,topo,samples):
            depth = hit["boot_behind"]
            if depth is None or not .001<depth<.18:
                continue
            target = output["{side}/{part}/{boot}".format(**hit)]
            target["strict_px"]+=hit["pixels"]
            if not target["witness"] or target["witness"]["pixels"]<hit["pixels"]:
                target["witness"]=hit
    return output,seams


def source_eval(native,labels,topo,flex):
    # Compare evaluated Blender Armature meshes to the exact GLB at integer source keys.
    scene = bpy.context.scene
    rig = bpy.data.objects["Angler | skeleton"]
    parts_ = [o.name for o in parts()]
    result = {}
    for i,label in enumerate(labels):
        if label[0]=="Blend" or not float(label[1]).is_integer():
            continue
        name,f = label
        rig.animation_data.action = bpy.data.actions[name]
        rig.animation_data.action_slot = bpy.data.actions[name].slots[0]
        scene.frame_set(int(f))
        dg = bpy.context.evaluated_depsgraph_get()
        p = at(flex,native.poses[i])
        for n in parts_:
            o = bpy.data.objects[n].evaluated_get(dg)
            observed = np.asarray([o.matrix_world@v.co for v in o.data.vertices])
            error = float(np.linalg.norm(p[n]-observed,axis=1).max())
            if error>result.get(name,(0.,))[0]:
                result[name] = (error,f,n)
    assert all(v[0]<.00005 for v in result.values()),result
    return result


def measure(full=False):
    ctrl,flex,boots,topo,manifest,extra = validated(native=True)
    native,labels = extra
    source = source_eval(native,labels,topo,flex)
    rest = {n:p[:, :3]@TO_G[:3,:3] for n,(p,j,w) in ctrl.data.items()}
    # rest is written GLB Y-up -> Blender Z-up; transpose/multiply conventions are explicit.
    fixed = {b.boot[k]:measure_fixed(rest,b.boot[k],topo) for b in boots.values() for k in ("collar","upper")}
    keys = [r for r in P.ROWS if r["model"]=="locomotion"]
    selected,maxima,out_native = {},{},{}
    worst = {}
    increments = defaultdict(lambda:defaultdict(lambda:defaultdict(lambda:defaultdict(float))))
    low_error = 0.

    def record(d,k,v,label):
        if k not in d or d[k][0]<v:
            d[k]=(v,label)

    def compare(m,label,row=None):
        p,q = at(ctrl,m),at(flex,m)
        res, edges = {},{}
        for s,b in boots.items():
            pitch,total = angles(m,flex.index,s)
            u,c,so = [b.boot[k] for k in ("upper","collar","sole")]
            assert np.array_equal(p[so],q[so])
            locked_toe = rest[u][:,1]<=LANDMARKS["toe_y"]
            assert np.array_equal(p[u][locked_toe],q[u][locked_toe])
            assert all(np.array_equal(p[n],q[n]) for n in b.body.values())
            sh = m[flex.index["shin."+s]]
            point = ctrl.data[c][0][:24]
            target = point @ sh[:3,:].T
            foot_err = np.linalg.norm(p[c][:24]-q[c][:24],axis=1)
            a,b0 = np.linalg.norm(p[c][:24]-target,axis=1),np.linalg.norm(q[c][:24]-target,axis=1)
            deforms = {k:strains(q[n],fixed[n]) for k,n in (("cuff",c),("upper",u))}
            trim_res = {}
            for n in b.trim:
                if n not in manifest["changed"]:
                    assert np.array_equal(p[n],q[n])
                    continue
                offsets = []
                for x in manifest["changed"][n]:
                    h = x["trim_parent"]
                    verts = topo[c][0][h["face"]]
                    tgt = np.asarray(h["barycentric"]) @ q[c][list(verts)]
                    offsets.append(float(np.linalg.norm(q[n][x["vertex"]]-tgt))-h["offset_u"])
                trim_res[n]=max(offsets)
            res[s]={"ankle_pitch_deg":pitch,"ankle_total_deg":total,
                    "rim_motion_relative_to_foot_u_mean_max":[float(foot_err.mean()),float(foot_err.max())],
                    "rim_shin_target_error_u_control_flex":[float(a.mean()),float(b0.mean())],
                    "distortion":deforms, "trim_parent_max_positive_offset_delta":trim_res}
        a,sa = scan(p,boots,topo,row)
        b,sb = scan(q,boots,topo,row)
        edges.update(control=sa,flex=sb)
        return res, (a,b),edges

    for i,row in enumerate(keys):
        t=row["tick"]
        m=ctrl.poses[t]
        for s,b in boots.items():
            for r in (ctrl,flex):
                p=r.points(t,(*b.boot.values(),*b.trim))
                low=min(float(np.min(p[n][mask,2])) for n in p if np.any(mask:=r.data[n][0][:,1]<=.18))
                low_error=max(low_error,abs(low-row["feet"][s]["low"][1]))
            assert np.array_equal(ctrl.points(t,[b.boot["sole"]])[b.boot["sole"]],
                                  flex.points(t,[b.boot["sole"]])[b.boot["sole"]])
        if t not in (0,*TICKS,870) and not full:
            continue
        measures,walls,seams = compare(m,t,row)
        if t in (0,*TICKS,870):
            selected[t]={"boot":measures,"wall":dict(zip(("control","flex"),walls)),"cuff_upper_seam":seams}
        for mode,d in zip(("control","flex"),walls):
            for k,v in d.items():
                out=increments["live"][mode][k]
                out["ticks_with_visible_witness"]+=v["strict_px"]>0.
                out["ticks_with_sample"]+=v["samples"]>0
                out["sum_px_proxy"]+=v["strict_px"]
                record(maxima,f"{mode}/{k}/visible_px_proxy",v["strict_px"],t)
        if i%200==0:
            print("Riverside tick",t,flush=True)
    assert low_error<.00003,low_error

    for i,label in enumerate(labels):
        m = native.poses[i]
        # Chosen worst poses use the full quarter-frame/native and phase-matched grids.
        name = str(label[:2] if label[0]=="Blend" else label[0])
        for s in "LR":
            pitch,total = angles(m,flex.index,s)
            for key,x in (("pitch_forward",pitch),("pitch_back",-pitch),("total_rotation",total)):
                record(worst,f"{name}/{s}/{key}",x,(i,label))
        measures,walls,seams = compare(m,label)
        for s,ms in measures.items():
            for k,v in ms["distortion"].items():
                vals={"edge_compression":1-v["edge_min_max"][0],"edge_stretch":v["edge_min_max"][1]-1,
                      "triangle_compression":1-v["area_min_max"][0],"volume_loss":1-v["volume_fraction"]}
                for tag,x in vals.items():
                    record(worst,f"{name}/{s}/{k}/{tag}",x,(i,label))
            record(worst,f"{name}/{s}/seam_lower_ring_gap_increase",
                   seams["flex"][s]["lower_ring_to_upper_max_u"]-seams["control"][s]["lower_ring_to_upper_max_u"],(i,label))
            for n,x in ms["trim_parent_max_positive_offset_delta"].items():
                record(worst,f"{name}/{s}/trim_gap_increase/{n}",x,(i,label))
        for mode,d in zip(("control","flex"),walls):
            for k,v in d.items():
                out=increments[name][mode][k]
                out["poses_with_sample"]+=v["samples"]>0
                record(worst,f"{name}/{mode}/{k}/excess_u",v["max_u"],(i,label))
        if i%150==0:
            print("Native or phase",label,flush=True)
    for key,(_, (i,label)) in worst.items():
        if key.endswith(("pitch_forward","pitch_back","total_rotation")):
            out_native[i]=label
    payload={"source_GLTF_pose_parity_max_u_frame_part":source,"poses":{"native":sum(n*4 for n in CLIPS.values()),
         "blend":TEST_PHASES*5,"locomotion":len(keys),"live_wall_scan":len(keys) if full else len(selected)},
         "rest_geometry_identical":True,"all_31_live_joint_matrices_equal":True,
         "soles_exact_on_all_replay_and_native_samples":True,"locked_toe_and_trim_rivet_held":True,
         "max_reconstructed_browser_low_sole_error_u":low_error,"selected":selected,
         "survey":increments,"live_maxima":maxima,"native_extrema":worst,"native_pose_index":out_native}
    payload["candidate_glb_sha256"]=manifest["sha"][".glb"]
    (HERE/("flex-measurements.json" if full else "trial-measurements.json")).write_text(json.dumps(payload,indent=2)+"\n")


if __name__=="__main__":
    measure("--full" in sys.argv)
