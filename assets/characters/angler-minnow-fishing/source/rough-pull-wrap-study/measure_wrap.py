"""Before/after evaluated-mesh audit; does not modify either source."""
import argparse
from array import array
import hashlib
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector as V

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from apply_wrap import (ALL_GATES, BASE, BASE_SHA, BLANK, FIRST, HERE, KEY, LAST, LEFT,
                        LOADED, OFFSET, OPEN_KEY, OUTPUT, PALM, PULL, RIG, SCENE, SLEEVE, TIP,
                        apply_wrap, center, digest, outside_curve, pull_bag, selected_scene,
                        set_frame, surface, world)
from build_rough import CAST, REEL
from measure_pull import closed, curve_record, inside, samples, tree
from measure_rough import signature
sys.path.insert(0, str(HERE.parent/"rough-reel-v2"))
from measure_reel import action_hash, eval_hash, hash_value, object_contract

REPORT = HERE.parents[1]/"review/rough-pull-wrap-study/measurements.json"
CUFF = "Glove • squared gauntlet.001"
PADS = (*TIP, PALM)
DIGIT_MESHES = (*TIP,*SLEEVE)
HAND_MESHES = (*PADS,*SLEEVE,CUFF)
STEP = .125


def scope(s, rig, rod):
    set_frame(s,1)
    rig_sig = signature(s,s.objects,rig,rod)
    bag = pull_bag(rig)
    new = {f'["{n}"]' for n in ALL_GATES}
    names = {KEY,OPEN_KEY}
    allowed = {f'pose.bones["{n}"].rotation_quaternion' for n in LEFT}
    geometry = []
    for o in sorted(s.objects,key=lambda a:a.name):
        if o.type!="MESH":
            continue
        d = o.data
        ks = d.shape_keys.key_blocks if d.shape_keys else ()
        keys = [(k.name,k.relative_key.name,k.mute,tuple(tuple(v.co) for v in k.data))
                for k in ks if not (o.name in DIGIT_MESHES and k.name in names)]
        geometry.append((o.name,keys,tuple(tuple(v.co) for v in d.vertices),
                         [(p.material_index,p.use_smooth,tuple(p.vertices)) for p in d.polygons],
                         [(u.name,u.active_render,[tuple(v.uv) for v in u.data]) for u in d.uv_layers],
                         [m.name for m in d.materials],[(m.name,m.type) for m in o.modifiers]))
    driver = object_contract(s)
    for n in DIGIT_MESHES:
        row = driver[n]
        driver[n] = (*row[:-1],[d for d in row[-1] if d[1] not in {f'key_blocks["{k}"].value' for k in names}])
    anim = {
        "cast_reel_actions_sha256":{n:action_hash(bpy.data.actions[n]) for n in ("Cast","Reel")},
        "protected_pull_curves_sha256":hash_value([curve_record(c) for c in bag.fcurves
                                                 if c.data_path not in allowed|new]),
        "outside_keys_values_and_both_handles_sha256":hash_value([
            (path,i,[k for k in ks if not FIRST < k[0][0]+PULL[0]-1 < LAST])
            for c in bag.fcurves if c.data_path in allowed for path,i,_,_,ks in [curve_record(c)]]),
        "meshes_UVs_slots_weights_rest_and_socket_sha256":hash_value((rig_sig,geometry)),
        "original_object_wiring_sha256":hash_value(driver),
        "strip_and_scene_timing": (s.render.fps,s.render.fps_base,s.frame_start,s.frame_end,
            s.frame_preview_start,s.frame_preview_end,[(m.name,m.frame) for m in s.timeline_markers],
            [(tr.name,tr.mute,tr.is_solo,st.name,st.action.name,st.action_slot.identifier,
              [getattr(st,k) for k in ("frame_start","frame_end","action_frame_start","action_frame_end",
               "repeat","scale","mute","blend_type","influence","extrapolation","use_reverse","use_animated_time")])
             for tr in rig.animation_data.nla_tracks for st in tr.strips]),
        "cast_reel_evaluated_sha256":{n:eval_hash(s,rig,b) for n,b in (("Cast",CAST),("Reel",REEL))},
    }
    return anim


def patch(geo, bvh, n, div, axial):
    vs,ts=geo
    overlaps = bvh.overlap(tree(geo))
    near = []
    for p in samples(geo,div):
        q,normal,_,d = bvh.find_nearest(p)
        # Signed normal only proposes samples. Parity is used to establish
        # inside independent of facet facing; unsigned distance is retained.
        near.append(((q-p).dot(normal),d,p,q))
    depth, q = None,None
    if overlaps:
        for _,d,p,y in sorted((r for r in near if r[0]>1e-6),key=lambda r:r[1],reverse=True):
            if inside(p,bvh):
                depth,q=d,y
                break
    minimum = min(v[1] for v in near)
    if n in TIP:
        # Distal lobe between the open seam and the final tip cap. Thumb
        # ring 0 is the thenar join; last ring is the terminal cap on both.
        size = 12 if n==TIP[-1] else 10
        pad_cross = sum(min(ts[j])>=size and min(ts[j])<len(vs)-size for _,j in overlaps)
        end_cross = sum(min(ts[j])>=len(vs)-size for _,j in overlaps)
        # Positive reach-back when the terminal cap turns toward the wrist
        # relative to the first visible skin ring; not a grip-length proxy.
        setback = axial.dot(center(vs[:size])-center(vs[-size:]))
    else:
        pad_cross,end_cross,setback = len(overlaps),None,None
    return ({"crossing_tri_pairs":len(overlaps), "distal_pad_crossings":pad_cross,
             "end_cap_crossings":end_cross, "inside_depth_BU":depth,
             "unsigned_sample_gap_BU":minimum, "terminal_setback_BU":setback,
             "patch_world_BU":list(q) if q is not None else None}, q)


def shaft_coordinates(points, vs):
    rings = [center(vs[i:i+10]) for i in range(0,len(vs),10)]
    def one(p):
        out = (math.inf,None,None)
        for i,(a,b) in enumerate(zip(rings,rings[1:])):
            d = b-a
            u = max(0.,min(1.,(p-a).dot(d)/d.length_squared))
            radial = p-a-d*u
            if radial.length_squared<out[0]:
                out = radial.length_squared,radial.normalized(),i+u
        return out[1:]
    return [one(p) if p is not None else (None,None) for p in points]


def matrices(h, matrices):
    for matrix in matrices:
        h.update(array("f",(v for row in matrix for v in row)).tobytes())


def scan(path):
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False)
    s = selected_scene(SCENE)
    o = s.objects
    rig,rod = o[RIG],o[OFFSET]
    scope_row = scope(s,rig,rod)
    b = rig.pose.bones
    h_protect, h_outside, h_left = (hashlib.sha256() for _ in range(3))
    gear = sorted(n.name for n in rod.children_recursive if n.type in {"MESH","CURVE"} and
        not n.name.startswith(("Lure |","Line | static")) and n.name!=BLANK)
    activation = []
    activation_keys = [(n,k) for n in DIGIT_MESHES for k in (KEY,OPEN_KEY)
                       if k in o[n].data.shape_keys.key_blocks]
    outside = [a+i*.25 for a,z in ((CAST[0],CAST[1]),(REEL[0],REEL[1]),(PULL[0],FIRST),(LAST,PULL[1]))
               for i in range(1+round((z-a)/.25))]
    outside += [62,70,80.875,225.125,235,303.125,310]
    for f in outside:
        set_frame(s,f)
        gate = [rig.get(g,0) for g in ALL_GATES]
        key = [o[n].data.shape_keys.key_blocks[k].value for n,k in activation_keys]
        if any(gate) or any(key):
            activation.append((f,gate,key))
    rows = []
    for i in range(1+round((PULL[1]-PULL[0])/STEP)):
        f = PULL[0]+i*STEP
        set_frame(s,f)
        meshes = {n:surface(o[n]) for n in (*HAND_MESHES,BLANK)}
        new = {n:tree(x) for n,x in meshes.items()}
        v = meshes[BLANK]
        assert len(v[0])==550
        if i==0:
            assert closed(v[1])
        matrices(h_protect,(n.matrix for n in b if n.name not in LEFT))
        matrices(h_protect,(world(o[n]) for n in (*gear,OFFSET)))
        h_protect.update(array("f",(x for p in v[0] for x in p)).tobytes())
        for h in ((h_left,h_outside) if not FIRST<f<LAST else (h_left,)):
            matrices(h,(b[n].matrix for n in LEFT))
            for n in HAND_MESHES:
                h.update(array("f",(x for p in meshes[n][0] for x in p)).tobytes())
        wrist = b["hand.L"].matrix
        axial = (wrist @ b["hand.L"].bone.matrix_local.inverted()).to_quaternion()@V((1,0,0))
        analyze = LOADED[0]<=f<=LOADED[1]
        d, qr = {},[]
        for n in (*PADS,*SLEEVE):
            d[n],q = patch(meshes[n],new[BLANK],n,7 if analyze and n in PADS else 4,axial)
            if n in PADS:
                qr.append(q)
        sa = shaft_coordinates(qr,v[0])
        for n,(vec,u) in zip(PADS,sa):
            d[n]["shaft_ring_station"] = u
        opos = {}
        if all(x is not None for x,_ in sa[:4]):
            mean = sum((x for x,_ in sa[:4]),V()).normalized()
            for i,n in enumerate(PADS[-2:],4):
                if sa[i][0] is not None:
                    opos[n] = math.degrees(mean.angle(sa[i][0]))
        overlaps = {}
        for n in gear:
            g = surface(o[n])
            if not g[1]:
                continue
            bt = tree(g)
            for a in HAND_MESHES:
                if m:=bt.overlap(new[a]):
                    overlaps[f"{a} × {n}"] = len(m)
        within_hand = {}
        for j,a in enumerate(HAND_MESHES):
            for n in HAND_MESHES[j+1:]:
                if m:=new[n].overlap(new[a]):
                    within_hand[f"{a} × {n}"] = len(m)
        rows.append({
            "frame":f,
            "left_wrist_bend_deg":math.degrees(b["forearm.L"].y_axis.angle(b["hand.L"].y_axis)),
            "crank_phase_rad":float(rig["Crank phase"]),
            "corrective_values":[float(rig.get(g,0)) for g in ALL_GATES],
            "left_wrist_world_BU":list(wrist.translation), "contacts":d,
            "opposition_to_four_finger_mean_deg":opos, "other_hand_rod_crossings":overlaps,
            "hand_construction_and_self_crossings":within_hand,
        })
    scope_row["unchanged_Pull_evaluated_sha256"] = h_protect.hexdigest()
    scope_row["left_evaluated_outside_and_edges_sha256"] = h_outside.hexdigest()
    return {"source_sha256":digest(path),"scope":scope_row,"left_eval_sha256":h_left.hexdigest(),
            "nonzero_gate_or_shape_outside":activation,"samples":rows}


def segments(f):
    out = []
    for t in f:
        if out and t-out[-1][1]==STEP:
            out[-1][1] = t
        else:
            out.append([t,t])
    return out


def summarize(data):
    rows = data["samples"]
    held = [r for r in rows if LOADED[0]<=r["frame"]<=LOADED[1]]
    transit = [r for r in rows if FIRST<r["frame"]<LAST and r not in held]
    by_pad = {}
    def vals(n,key):
        return [p for r in held if (p:=r["contacts"][n][key]) is not None]
    def span(v):
        return [min(v),max(v)] if v else None
    for n in PADS:
        by_pad[n] = {
            "loaded_pad_surface_crossing_samples":sum(r["contacts"][n]["distal_pad_crossings"]>0 for r in held),
            "loaded_inside_depth_BU":span(vals(n,"inside_depth_BU")),
            "loaded_end_cap_crossing_samples":sum((r["contacts"][n]["end_cap_crossings"] or 0)>0 for r in held),
            "loaded_terminal_setback_BU":span(vals(n,"terminal_setback_BU")),
            "inside_and_surface_crossing_frames":segments(r["frame"] for r in rows
                 if r["contacts"][n]["distal_pad_crossings"] and r["contacts"][n]["inside_depth_BU"] is not None),
        }
    def worst(items,names,key):
        return max(((r["contacts"][n][key] or 0,r["frame"],n) for r in items for n in names),default=None)
    return {
        "by_pad":by_pad,
        "simultaneous_all_six_pad_surface_crossing_samples":sum(all(r["contacts"][n]["distal_pad_crossings"]>0
                                                                  for n in PADS) for r in held),
        "loaded_count":len(held),
        "loaded_opposition_deg":{n:span([v for r in held
             if (v:=r["opposition_to_four_finger_mean_deg"].get(n)) is not None]) for n in PADS[-2:]},
        "peak_loaded_wrist_deg_at_frame":max((r["left_wrist_bend_deg"],r["frame"]) for r in held),
        "peak_window_wrist_deg_at_frame":max((r["left_wrist_bend_deg"],r["frame"]) for r in (*held,*transit)),
        "max_transit_inside_depth_BU_at_frame_and_surface":worst(transit,(*PADS,*SLEEVE),"inside_depth_BU"),
        "max_loaded_sleeve_inside_depth_BU_at_frame_and_surface":worst(held,SLEEVE,"inside_depth_BU"),
        "loaded_nonblank_hand_equipment_crossings": {
            k:segments(r["frame"] for r in held if k in r["other_hand_rod_crossings"])
            for k in sorted({k for r in held for k in r["other_hand_rod_crossings"]})},
    }


def main(candidate,dest):
    assert digest(BASE)==BASE_SHA
    old,new = (scan(p) for p in (BASE,candidate))
    preserve = {k:old["scope"][k]==v for k,v in new["scope"].items()}
    a,z = summarize(old),summarize(new)
    compar = {k:segments(r["frame"] for p,r in zip(old["samples"],new["samples"])
              if FIRST<r["frame"]<LAST and k in r["other_hand_rod_crossings"] and k not in p["other_hand_rod_crossings"])
              for k in sorted({k for r in new["samples"] for k in r["other_hand_rod_crossings"]})}
    compar = {k:v for k,v in compar.items() if v}
    checks = {
        "protected_curves_assets_evaluated_equal":all(preserve.values()),
        "zero_activation_outside_bounded_window":not new["nonzero_gate_or_shape_outside"],
        "stationary_crank":all(abs(r["crank_phase_rad"])<1e-7 for r in new["samples"]),
        "full_loaded_4_pads_thumb_palm":z["simultaneous_all_six_pad_surface_crossing_samples"]==z["loaded_count"]
            and all(v["loaded_inside_depth_BU"] and .0001<v["loaded_inside_depth_BU"][0]
                    <=v["loaded_inside_depth_BU"][1]<.010 for v in z["by_pad"].values()),
        "thumb_and_palm_oppose":all(v and v[0]>95 for v in z["loaded_opposition_deg"].values()),
        "four_tips_return_instead_of_projecting_and_end_caps_clear":all(
            z["by_pad"][n]["loaded_terminal_setback_BU"][0]>.035
            and not z["by_pad"][n]["loaded_end_cap_crossing_samples"] for n in TIP[:4]),
        "loaded_nonblank_equipment_clear":not z["loaded_nonblank_hand_equipment_crossings"],
        "wrist_under_45deg_in_window":z["peak_window_wrist_deg_at_frame"][0]<45,
        "no_deep_transit_blank_interference":z["max_transit_inside_depth_BU_at_frame_and_surface"][0]<.012,
        "no_new_transit_rod_crossing_pairs":not compar,
    }
    dest.write_text(json.dumps({"step_frames":STEP,"loaded_hold_scene_frames":LOADED,
        "gate_row_order":ALL_GATES,
        "checks":checks,"preservation":preserve,"new_hand_equipment_crossing_intervals":compar,
        "frozen_summary":a,"study_summary":z,"frozen":old,"study":new},indent=1)+"\n")
    print(json.dumps({"checks":checks,"study":z,"new_hand_equipment_crossing_intervals":compar,
                      "preservation":preserve},indent=1),flush=True)


def merge_probe(dest):
    """Simulate independent outer-arm repairs without touching either file."""
    bpy.ops.wm.open_mainfile(filepath=str(BASE),load_ui=False)
    s = selected_scene(SCENE)
    rig = s.objects[RIG]
    bag = pull_bag(rig)
    curves = [fc for fc in bag.fcurves if any(f'["{n}"]' in fc.data_path for n in LEFT)]
    original = hash_value([outside_curve(fc) for fc in curves])
    edits = [("upper_arm.L",3,247.5,.018),("forearm.L",2,248,-.023),
             ("forearm.L",1,297,.017),("hand.L",0,300,-.020)]
    for n,i,f,delta in edits:
        fc = bag.fcurves.find(f'pose.bones["{n}"].rotation_quaternion',index=i)
        k, = (k for k in fc.keyframe_points if k.co.x==f-PULL[0]+1)
        l,r = k.handle_left.copy(),k.handle_right.copy()
        k.co.y += delta
        k.handle_left,k.handle_right = (l.x,l.y+delta),(r.x,r.y+delta)

    def film():
        h = hashlib.sha256()
        frames = [a+i*STEP for a,z in ((PULL[0],FIRST),(LAST,PULL[1]))
                  for i in range(1+round((z-a)/STEP))]
        for f in frames:
            set_frame(s,f)
            matrices(h,(rig.pose.bones[n].matrix for n in LEFT))
            for n in HAND_MESHES:
                h.update(array("f",(x for p in surface(s.objects[n])[0] for x in p)).tobytes())
        return h.hexdigest(),len(frames)

    before = hash_value([outside_curve(fc) for fc in curves])
    eval_before, n_frames = film()
    apply_wrap(s)
    assert s.frame_current_final==PULL[1]
    after = hash_value([outside_curve(fc) for fc in curves])
    eval_after, _ = film()
    a = {"simulated_outer_keys_in_scene_time":edits,"outside_evaluation_sample_count":n_frames,
         "unmodified_v2_outer_curves_sha256":original,"modified_copy_outer_curves_before_sha256":before,
         "modified_copy_outer_curves_after_sha256":after,
         "modified_copy_outer_poses_and_eval_hand_meshes_before_sha256":eval_before,
         "modified_copy_outer_poses_and_eval_hand_meshes_after_sha256":eval_after,
         "pass":original!=before and before==after and eval_before==eval_after}
    dest.write_text(json.dumps(a,indent=2)+"\n")
    assert a["pass"]


def context_probe(candidate,dest):
    """Integer-frame diagnostic against nearby head/clothing meshes, not a clearance certification."""
    rows = []
    names = []
    for p in (BASE,candidate):
        bpy.ops.wm.open_mainfile(filepath=str(p),load_ui=False)
        s = selected_scene(SCENE)
        o = s.objects
        prefixes = ("Vest","Welt","Shirt","Undershirt","Hood","Face","Lip","Cheek","Nose","Mouth",
                    "Jaw","Eye","Iris","Pupil","Hair","Cap","Scarf","Torso","Chin")
        other = sorted(n.name for n in o if n.type=="MESH" and (n.name.startswith(prefixes) or (
            not n.name.startswith("Digit") and any(g.name in {"head","jaw","chest"} for g in n.vertex_groups))))
        names.append(other)
        tests = {}
        for f in range(FIRST+1,LAST):
            set_frame(s,f)
            hand = {n:tree(surface(o[n])) for n in HAND_MESHES}
            context = {n:tree(g) for n in other if (g:=surface(o[n]))[1]}
            tests[f] = {f"{a} × {b}":len(hits) for a,x in hand.items() for b,y in context.items()
                        if (hits:=x.overlap(y))}
        rows.append(tests)
    assert names[0]==names[1]
    crossings = {}
    for f,z in rows[1].items():
        for k,n in z.items():
            if k not in rows[0][f]:
                crossings.setdefault(k,[]).append([f,n])
    dest.write_text(json.dumps({"source_sha256":digest(candidate),
        "comparison_sha256":BASE_SHA,"frames":[FIRST+1,LAST-1],"step_frames":1,
        "context_meshes":names[0],"new_surface_crossings_frame_and_triangle_pair_count":crossings},
        indent=2)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--candidate",type=Path,default=OUTPUT)
    p.add_argument("--results",type=Path,default=REPORT)
    modes=p.add_mutually_exclusive_group()
    modes.add_argument("--merge-probe",action="store_true",help="Exercise independent outer keys; use a separate --results.")
    modes.add_argument("--context-probe",action="store_true",help="Scan nearby head/clothing; use a separate --results.")
    a=p.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    if a.merge_probe:
        assert a.results!=REPORT, "Specify a separate --results for the merge probe."
        merge_probe(a.results.resolve())
    elif a.context_probe:
        assert a.results!=REPORT, "Specify a separate --results for the context probe."
        context_probe(a.candidate.resolve(),a.results.resolve())
    else:
        main(a.candidate.resolve(),a.results.resolve())
