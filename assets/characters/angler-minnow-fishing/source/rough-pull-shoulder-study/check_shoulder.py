"""Read-only, matched saved-source audit for the shoulder study.

blender -b --factory-startup -t 2 --python-exit-code 1 --python check_shoulder.py \
    -- --candidate NEW.blend --report audit.json
"""
from array import array
import argparse
from collections import defaultdict
import hashlib
import itertools
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from apply_shoulder import (BASE, BASE_SHA, CHAIN, FIRST, LAST, LOC, OUTPUT,
                            ROT, SCENE, RIG, SHIFT, digest, outside_curve, pull_bag, set_frame)
from measure_wrap import (ALL_GATES, CAST, REEL, OFFSET, PADS, SLEEVE, action_hash,
                          closed, curve_record, inside, object_contract, signature)
from build_rough import CONTROLS

LIMB = ("Arm • bending loops.001", "Sleeve • folded cotton.001",
        "Glove • squared gauntlet.001")
HAND = (*PADS, *SLEEVE)
HOOD = "Hood • rolled throat 1"
CHEEK = "Face • cheek and jaw loops"
JOIN = {HOOD, "Vest • left leaf", "Undershirt • fitted linen", "Fingerless palm.001",
        *LIMB}
EPS = .00005


def static(s, rig):
    set_frame(s, 1)
    bag = pull_bag(rig)
    protected = [curve_record(fc) for fc in bag.fcurves
                 if fc.data_path not in {*ROT.values(), LOC}]
    ext = [curve_record(fc)[:4]+(outside_curve(fc),) for fc in bag.fcurves
           if fc.data_path in {ROT[n] for n in CHAIN[1:]}]
    shape_uv = []
    for ob in sorted(s.objects, key=lambda a: a.name):
        if ob.type != "MESH":
            continue
        d = ob.data
        shape_uv.append((ob.name, [(k.name, k.relative_key.name, k.mute,
                                    [tuple(v.co) for v in k.data])
                                   for k in d.shape_keys.key_blocks] if d.shape_keys else [],
                         [(u.name, u.active_render, [tuple(v.uv) for v in u.data]) for u in d.uv_layers],
                         [(p.material_index, p.use_smooth) for p in d.polygons],
                         [(m.name, m.type) for m in ob.modifiers]))
    timing = (s.render.fps, s.render.fps_base, s.frame_start, s.frame_end,
              s.frame_preview_start, s.frame_preview_end, [(m.name,m.frame) for m in s.timeline_markers],
              [(tr.name, tr.mute, tr.is_solo, st.name, st.action.name, st.action_slot.identifier,
                tuple(getattr(st,k) for k in
                      ("frame_start","frame_end","action_frame_start","action_frame_end",
                       "repeat","scale","mute","blend_type","influence","extrapolation",
                       "use_reverse","use_animated_time")))
               for tr in rig.animation_data.nla_tracks for st in tr.strips])
    actions = {a.name: action_hash(a) for a in bpy.data.actions if a.name != "Pull"}
    return {n: hashlib.sha256(repr(value).encode()).hexdigest() for n, value in
            dict(protected_Pull_curves=protected, exterior_quaternion_keys_and_handles=ext,
                 original_objects_and_drivers=object_contract(s), shape_UV_slots=shape_uv,
                 rest_mesh_weights_socket=signature(s, s.objects, rig, s.objects[OFFSET]),
                 scene_and_NLA_timing=timing, all_non_Pull_actions=actions).items()}


def clavicle_window_is_exact(rig):
    qpath = ROT[CHAIN[0]]
    bag = pull_bag(rig)
    if not all(bag.fcurves.find(qpath,index=i) for i in range(4)):
        return False
    for fc in bag.fcurves:
        if fc.data_path not in (qpath,LOC):
            continue
        val = float(fc.data_path==qpath and fc.array_index==0)
        before = [k for k in fc.keyframe_points if k.co.x+SHIFT<=FIRST]
        after = [k for k in fc.keyframe_points if k.co.x+SHIFT>=LAST]
        if (fc.modifiers or fc.mute or fc.extrapolation!="CONSTANT" or not before or not after
                or before[-1].co.x+SHIFT!=FIRST or after[0].co.x+SHIFT!=LAST
                or any(k.co.y!=val or k.handle_right.y!=val or k.handle_left.y!=val
                       for k in (*before,*after))):
            return False
    return True


def key(n, m):
    return n+" × "+m


class Geo:
    def __init__(self, verts, tris, world):
        self.v = verts @ world[:3,:3].T + world[:3,3]
        self.tris = tris
        self.lo = self.v.min(axis=0)
        self.hi = self.v.max(axis=0)
        self.tree = None

    def tree_get(self):
        if self.tree is None:
            self.tree = BVHTree.FromPolygons(self.v.tolist(), self.tris, all_triangles=True)
        return self.tree


def in_bounds(p, g):
    return np.all((g.lo <= p) & (p <= g.hi), axis=1)


def pairs_at(geo, names, is_closed, want_depth):
    contacts, depth = {}, {}
    for a,b in names:
        if a not in geo or b not in geo:
            continue
        ga,gb = geo[a],geo[b]
        if np.any(ga.lo > gb.hi) or np.any(gb.lo > ga.hi):
            continue
        ta,tb = ga.tree_get(),gb.tree_get()
        overlap = len(ta.overlap(tb))
        k = key(a,b)
        if overlap:
            contacts[k] = overlap
            if not want_depth or b not in JOIN | {CHEEK}:
                continue
        results = []
        for source, solid, name in ((ga,gb,b),(gb,ga,a)):
            if not is_closed[name]:
                continue
            vertices = source.v[in_bounds(source.v,solid)]
            if want_depth and b in JOIN | {CHEEK}:
                # Add triangle centers and edge midpoints, and retain the
                # largest parity-confirmed sampled inward surface distance.
                tv = source.v[source.tris]
                extra = np.concatenate((tv.mean(axis=1), (tv[:,0]+tv[:,1])*.5,
                                        (tv[:,0]+tv[:,2])*.5, (tv[:,1]+tv[:,2])*.5))
                vertices = np.concatenate((vertices, extra[in_bounds(extra,solid)]))
                for p in map(Vector, vertices.tolist()):
                    bt = solid.tree_get()
                    q,normal,_,d = bt.find_nearest(p)
                    if d > 1e-6:
                        results.append((d,p,bt))
            elif not overlap and any(inside(Vector(v), solid.tree_get()) for v in vertices.tolist()):
                contacts[k] = -1  # containment with no triangle-surface crossing
                break
        for d,p,bt in sorted(results,key=lambda r:r[0],reverse=True):
            if inside(p,bt):
                contacts.setdefault(k,-1)
                depth[k] = d
                break
    return contacts,depth


def packed_mat(h, mat):
    h.update(array("f",(v if v else 0. for row in mat for v in row)).tobytes())


def scan(path):
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False)
    s = bpy.data.scenes[SCENE]
    bpy.context.window.scene = s
    rig = s.objects[RIG]
    contracts = static(s,rig)
    objs = sorted(s.objects, key=lambda x:x.name)
    mesh_names = [ob.name for ob in objs if ob.type in {"MESH", "CURVE"}]
    weighted = [ob.name for ob in objs if ob.type == "MESH" and
                any(g.name in CHAIN[:-1] for g in ob.vertex_groups)]
    assert set(weighted) == set(LIMB)
    candidates = list(itertools.product(LIMB, [n for n in mesh_names if n not in LIMB]))
    candidates += list(itertools.combinations(LIMB,2))
    clip_frames = [i/4 for a,b in (CAST,REEL) for i in range(a*4,b*4+1)]
    samples = sorted(set(clip_frames + [62., 80.875, 225.125, 244.875, 303.125, 310.]
                         + [i/32 for i in range(245*32,303*32+1)]))
    hashes, hits, depth, pose, is_closed = {}, {}, {}, {}, {}
    # Match preroll and traversal order for hidden driven rod children.
    set_frame(s, 1)
    for j,f in enumerate(samples):
        mid = FIRST < f < LAST
        middle_strip = FIRST <= f <= LAST
        set_frame(s,f)
        dep = bpy.context.evaluated_depsgraph_get()
        r = rig.evaluated_get(dep)
        bones = r.pose.bones
        h = hashlib.sha256()
        h.update(array("f", (r[n] for n in (*CONTROLS,*ALL_GATES))).tobytes())
        for b in sorted(bones,key=lambda b:b.name):
            if not mid or (b.name not in CHAIN and not any(p.name=="hand.L" for p in b.parent_recursive)):
                packed_mat(h, b.matrix)
        geo = {}
        palm_and_digits = []
        for ob in objs:
            ev = ob.evaluated_get(dep)
            protect = not mid or ob.name not in {*LIMB, *HAND}
            if protect:
                packed_mat(h,ev.matrix_world)
                h.update(bytes((ev.hide_render,ev.hide_viewport)))
            if ob.type not in {"MESH","CURVE"}:
                continue
            m = ev.to_mesh()
            if m is None:
                continue
            vec = np.empty((len(m.vertices),3),dtype=np.float32)
            m.vertices.foreach_get("co",vec.ravel())
            if protect:
                vec[vec==0] = 0.0
                h.update(vec.tobytes())
            m.calc_loop_triangles()
            tv = np.empty((len(m.loop_triangles),3),dtype=np.int32)
            m.loop_triangles.foreach_get("vertices",tv.ravel())
            if protect:
                h.update(tv.tobytes())
            if len(vec) and (ob.name in HAND or (middle_strip and not ev.hide_render)):
                if ob.name not in is_closed:
                    is_closed[ob.name] = closed(tv.tolist())
                g = Geo(vec,tv,np.array(ev.matrix_world))
                if ob.name in HAND:
                    palm_and_digits.append(g.v)
                if middle_strip and len(tv) and not ev.hide_render:
                    geo[ob.name]=g
            ev.to_mesh_clear()
        hashes[f] = h.hexdigest()
        wrist = r.matrix_world @ bones["hand.L"].matrix
        cs,sh,el = (bones[n].head.copy() for n in CHAIN[:3])
        pose[f] = {"hand": np.concatenate(palm_and_digits), "wrist": np.array(wrist),
                   "chest": np.array(bones["chest"].matrix),
                   "clavicle_q": bones[CHAIN[0]].matrix.to_quaternion(),
                   "upper_q": bones[CHAIN[1]].matrix.to_quaternion(),
                   "fore_q": bones[CHAIN[2]].matrix.to_quaternion(), "clavicle": cs,
                   "shoulder": sh, "elbow": el,
                   "wrist_bend": math.degrees(bones["forearm.L"].y_axis.angle(bones["hand.L"].y_axis))}
        if middle_strip:
            hits[f], depth[f] = pairs_at(geo, candidates, is_closed, f*4==round(f*4))
        if j%512==0:
            print(path.name, j, "/", len(samples), flush=True)
    return contracts,hashes,hits,depth,pose,sorted({k[1] for k in candidates})


def peak(rows):
    a,b=max(rows, key=lambda r:r[1])
    return {"scene_frame":a,"value":b}


def span(frames):
    groups=[]
    for t in frames:
        if groups and t==groups[-1][-1]+1/32:
            groups[-1][-1]=t
        else:
            groups.append([t,t])
    return groups


def angular(a,b):
    c=a.rotation_difference(b)
    return math.degrees(2*math.atan2(Vector((c.x,c.y,c.z)).length, abs(c.w)))


def audit(candidate, report):
    assert digest(BASE)==BASE_SHA
    a,b,c,d,p,names = scan(BASE)
    aa,bb,cc,dd,pp,names_2 = scan(candidate)
    exact_window = clavicle_window_is_exact(bpy.context.scene.objects[RIG])
    assert names==names_2 and set(b)==set(bb) and set(c)==set(cc) and set(p)==set(pp)
    changed_contract = sorted(k for k in a if a[k]!=aa[k])
    protected_diffs = [f for f in b if b[f]!=bb[f]]
    metric = defaultdict(list)
    loaded_hand = []
    loaded_wrist = []
    selected={}
    previous = None
    for f,row in p.items():
        r=pp[f]
        hd=np.linalg.norm(r["hand"]-row["hand"],axis=1).max()
        # Report translation and largest directional displacement at a .25 BU
        # radius about the wrist, in addition to individual hand/digit meshes.
        wr0,wr1=row["wrist"],r["wrist"]
        wd=np.linalg.norm(wr1[:3,3]-wr0[:3,3])
        wd_bound=wd+.25*np.linalg.norm(wr1[:3,:3]-wr0[:3,:3],ord=2)
        v=Vector(r["elbow"]-row["elbow"])
        ch=r["chest"]
        sc_delta = r["shoulder"]-row["shoulder"]
        deltas={
            "hand_geometry_delta_BU":hd, "wrist_head_delta_BU":wd,
            "wrist_transform_bound_at_radius_0p25_BU":wd_bound,
            "wrist_bend_deg":r["wrist_bend"], "base_wrist_bend_deg":row["wrist_bend"],
            "clavicle_rotation_deg":angular(r["clavicle_q"],row["clavicle_q"]),
            "upper_arm_rotation_deg":angular(r["upper_q"],row["upper_q"]),
            "forearm_rotation_deg":angular(r["fore_q"],row["fore_q"]),
            "clavicle_head_travel_BU":(r["clavicle"]-row["clavicle"]).length,
            "shoulder_travel_BU":sc_delta.length,
            "shoulder_outboard_BU":float(np.dot(np.array(sc_delta),ch[:3,0])),
            "shoulder_forward_BU":float(np.dot(np.array(sc_delta),ch[:3,2])),
            "elbow_travel_BU":v.length,"elbow_vertical_BU":float(np.dot(np.array(v),ch[:3,1])),
        }
        for k,x in deltas.items():
            if k not in {"wrist_bend_deg","base_wrist_bend_deg"} or 245<=f<=303:
                metric[k].append((f,x))
        if previous and FIRST < f <= LAST:
            f0,s0,e0=previous
            metric["extra_shoulder_speed_BU_per_second"].append((f,24*(sc_delta-s0).length/(f-f0)))
            metric["extra_elbow_speed_BU_per_second"].append((f,24*(v-e0).length/(f-f0)))
        previous = f,sc_delta,v
        if 255<=f<=287:
            loaded_hand.append((f,hd))
            loaded_wrist.append((f,r["wrist_bend"]))
        if f in (250,252,255,259,262,269.25,275,280,285,287,288.5,290,292,294):
            selected[f]=dict(deltas, baseline_elbow=list(row["elbow"]), new_elbow=list(r["elbow"]),
                             baseline_shoulder=list(row["shoulder"]), new_shoulder=list(r["shoulder"]),
                             baseline_wrist=list(wr0[:3,3]), new_wrist=list(wr1[:3,3]),
                             base_contacts=c[f], candidate_contacts=cc[f])
    cols={}
    for k in sorted(set().union(*(set(r) for r in itertools.chain(c.values(),cc.values())))):
        pairs_0 = [(f,r[k]) for f,r in c.items() if k in r]
        pairs_1 = [(f,r[k]) for f,r in cc.items() if k in r]
        new = [f for f,r in cc.items() if k in r and k not in c[f]]
        depth_0 = [(f,r[k]) for f,r in d.items() if k in r]
        depth_1 = [(f,r[k]) for f,r in dd.items() if k in r]
        inc = [(f,x-d[f].get(k,0)) for f,x in depth_1 if x-d[f].get(k,0)>EPS]
        cols[k] = {
            "baseline_samples":len(pairs_0),"candidate_samples":len(pairs_1),
            "baseline_intervals":span([f for f,_ in pairs_0]),"candidate_intervals":span([f for f,_ in pairs_1]),
            "new_samples":len(new),"new_intervals":span(new),
            "baseline_peak_triangle_pairs":peak(pairs_0) if pairs_0 else None,
            "candidate_peak_triangle_pairs":peak(pairs_1) if pairs_1 else None,
            "baseline_peak_sampled_depth_BU":peak(depth_0) if depth_0 else None,
            "candidate_peak_sampled_depth_BU":peak(depth_1) if depth_1 else None,
            "peak_depth_increase_BU":peak(inc) if inc else None,
        }
    maxima = {k:peak(v) for k,v in metric.items()}
    maxima["loaded_hand_geometry_delta_BU"] = peak(loaded_hand)
    maxima["loaded_wrist_bend_deg"] = peak(loaded_wrist)
    maxima["elbow_lowest_delta_BU"] = peak([(f,-x) for f,x in metric["elbow_vertical_BU"]])
    check = {
        "static_and_exterior_keys_exact": not changed_contract,
        "clavicle_curves_neutral_outside_open_interval": exact_window,
        "protected_and_exterior_evaluated_exact": not protected_diffs,
        "hand_and_wrist_within_tolerance": bool(max(maxima[k]["value"] for k in
            ("hand_geometry_delta_BU","wrist_transform_bound_at_radius_0p25_BU")) < EPS),
        "Pull_wrist_below_45_deg": maxima["wrist_bend_deg"]["value"] < 45.,
        "no_new_collision_samples": not any(col["new_samples"] for col in cols.values()),
        "no_cheek_crossing": not any(v["candidate_samples"] for k,v in cols.items() if CHEEK in k),
        "bending_arm_clear_of_rolled_hood": cols.get(key(LIMB[0],HOOD),{}).get("candidate_samples",0)==0,
    }
    data = dict(baseline_sha256=digest(BASE),candidate_sha256=digest(candidate),checks=check,
                changed_contracts=changed_contract,contract_hashes=a,protected_mismatched_frames=protected_diffs,
                evaluated_sample_count=len(p),pull_collision_sample_count=len(c),collision_obstacles=names,
                limb_meshes=list(LIMB),peak_measurements=maxima,selected_poses=selected,contacts=cols,
                methodology=("1/32 frame collision sweep including f250/f294. Counts use triangle BVH intersection "
                             "and closed-mesh parity containment (-1). Depth uses parity-confirmed vertices, "
                             "centroids and edge midpoints on a 1/4 frame grid; not continuous or volumetric. "
                             "The two cream turned cuffs are leg meshes and are tested as frozen obstacles. "
                             "The forearm-weighted squared gauntlet is tested as limb, not frozen as hand skin. "
                             "Fingerless palm, glove digits and exposed digits including rounded thumb are all "
                             "measured against the same frozen pose. Index-line graze is outside this audit."))
    report.write_text(json.dumps(data,indent=2)+"\n")
    print(json.dumps({"checks":check,"peak_measurements":maxima},indent=2),flush=True)
    return all(check.values())


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--candidate",type=Path,default=OUTPUT)
    p.add_argument("--report",type=Path,required=True)
    p.add_argument("--strict",action="store_true",help="Fail after writing evidence if a gate is false.")
    args=p.parse_args(sys.argv[sys.argv.index("--")+1:])
    passed = audit(args.candidate.resolve(),args.report.resolve())
    if args.strict and not passed:
        raise RuntimeError("Shoulder study failed at least one acceptance gate; see report.")
