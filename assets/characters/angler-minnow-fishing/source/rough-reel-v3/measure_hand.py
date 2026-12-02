"""Reopen v2 and v3. Measure anatomy, contacts, clearance, seam and scope."""
from array import array
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector as V

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_hand import (ARM, BASE, BASE_SHA, BEARING, CUFF, GATE, HERE, KEY, KNOB,
                        LEFT, OFFSET, OUTPUT, PALM, RIG, SCENE, digest)
sys.path.append(str(BASE.parent))
from build_rough import CAST, CONTROLS, PULL, REEL, X, Y, Z, selected_scene, surface, world
from measure_reel import action_hash, eval_hash, hash_value, object_contract, sampled_distance
from measure_rough import LEFT_PADS, angular, signature, signed_contact, stats, tree
from render_hand import PHASES
from render_rough import frame_set

REVIEW = HERE.parents[1] / "review/rough-reel-v3"
AXLE = "Minnow rough | Crank at actual axle"
PAD_AND_CORK = ("Fingerless palm", "Glove • squared gauntlet", "Thumb • exposed tip",
                *(f"Digit {i} • tip" for i in range(4)), "Cork profile proxy.001")
CORRECTED = (LEFT_PADS[1], *(f"Digit {i} • {p}.001" for i in range(4) for p in ("glove sleeve", "tip")))


def sha():
    return hashlib.sha256()


def pack(h, values):
    h.update(array("f", values).tobytes())


def is_left(o):
    return o.type == "MESH" and any(g.name in LEFT for g in o.vertex_groups)


def keyed(f):
    return (f.data_path,f.array_index,f.extrapolation,f.mute,f.group.name if f.group else None,
            [(tuple(k.co),tuple(k.handle_left),tuple(k.handle_right),k.interpolation,k.easing,
              k.handle_left_type,k.handle_right_type,k.type) for k in f.keyframe_points],
            tuple(m.type for m in f.modifiers))


def contracts(s, rig, rod, parts):
    o = s.objects
    reel = next(st for tr in rig.animation_data.nla_tracks for st in tr.strips if st.name=="Reel")
    curves = reel.action.layers[0].strips[0].channelbag(reel.action_slot).fcurves
    left_paths = {f'pose.bones["{n}"].rotation_quaternion' for n in LEFT}
    wiring = object_contract(s)
    drivers = {}
    for n, row in wiring.items():
        keep = []
        for d in row[-1]:
            if n in CORRECTED and d[1]==f'key_blocks["{KEY}"].value':
                drivers[n] = d
            else:
                keep.append(d)
        wiring[n] = (*row[:-1], keep)
    # Include original vertex data, deform weights, UV coordinates and all original
    # shape channels. An equivalent implicit Basis becomes explicit on new key owners.
    data = []
    for n in sorted(o.keys()):
        a = o[n]
        if a.type != "MESH":
            continue
        d = a.data
        bk = d.shape_keys.key_blocks if d.shape_keys else []
        keys = [(k.name, k.value, k.relative_key.name, k.mute, [tuple(v.co) for v in k.data])
                for k in bk if k.name not in {"Basis", KEY}]
        base = [tuple(v.co) for v in bk[0].data] if bk else [tuple(v.co) for v in d.vertices]
        data.append((n,base,keys,[[u.name, u.active_render, [tuple(v.uv) for v in u.data]] for u in d.uv_layers],
                     [(p.material_index,p.use_smooth) for p in d.polygons],
                     [(m.name,m.type) for m in a.modifiers]))
    return {
        "rest_socket_mesh_channels_sha256": hash_value(signature(s,o,rig,rod)),
        "original_shape_data_UVs_and_slots_sha256": hash_value(data),
        "object_contract_excluding_nine_Reel_drivers_sha256": hash_value(wiring),
        "drivers_added": drivers,
        "original_non_Reel_actions": {a.name:action_hash(a) for a in bpy.data.actions if a != reel.action},
        "non_left_Reel_fcurves_sha256": hash_value([keyed(f) for f in curves
                                                   if f.data_path not in left_paths|{f'["{GATE}"]'}]),
        "non_left_Reel_fcurve_count": sum(f.data_path not in left_paths|{f'["{GATE}"]'} for f in curves),
        "all_Reel_paths": [f.data_path for f in curves],
        "strip_FPS_preview": [s.render.fps/s.render.fps_base, s.frame_preview_start, s.frame_preview_end,
                              [(tr.name, st.name, st.action.name, st.action_slot.identifier,
                                [getattr(st,k) for k in ("frame_start","frame_end","action_frame_start",
                                     "action_frame_end","repeat","blend_type","extrapolation","scale",
                                     "use_reverse","influence","mute","use_animated_time")])
                               for tr in rig.animation_data.nla_tracks for st in tr.strips]],
        "Cast_quarter_frame_eval": eval_hash(s,rig,CAST),
        "Pull_quarter_frame_eval": eval_hash(s,rig,PULL),
        "gate_at_sample_and_left_keys": [(f, rig.get(GATE,0.0), [o[n].data.shape_keys.key_blocks[KEY].value
                    for n in parts if o[n].data.shape_keys and KEY in o[n].data.shape_keys.key_blocks])
                    for f in (1,61,80.75,81,116.75,117,189,224.75,225,225.25,245,303)
                    if frame_set(s,f) is None],
    }


def seam_report(s, rig):
    def at(t):
        frame_set(s,t)
        b = rig.pose.bones
        out = {n:rig.matrix_world@b[n].matrix for n in (*LEFT,"hips","hand.R","foot.L","foot.R")}
        out.update({n:world(s.objects[n]) for n in (AXLE,BEARING,KNOB,OFFSET)})
        # Measure the moving contact lobes, not just the skeleton.
        for n,j,num in ((LEFT_PADS[0],10,10),(LEFT_PADS[1],36,12)):
            vs = surface(s.objects[n])[0]
            out[n] = out["hand.L"].copy()
            out[n].translation = sum(vs[j:j+num],V())/num
        return out
    all_seams = {}
    for l,r in ((117,117),(153,153),(189,189),(225,81)):
        h = .025
        a,b,c,d = (at(t) for t in (l-2*h,l-h,r+h,r+2*h))
        exact_l, exact_r = at(l), at(r)
        prior, after = at(l-1), at(r+1)
        rows = {}
        for n in a:
            av,bv,cv,dv = (m[n].translation for m in (a,b,c,d))
            incoming, outgoing = (bv-av)*24/h, (dv-cv)*24/h
            wi, wo = (angular(p[n].to_quaternion(),q[n].to_quaternion(),h/24) for p,q in ((a,b),(c,d)))
            rows[n] = {
                "boundary_position_BU": (exact_l[n].translation - exact_r[n].translation).length,
                "boundary_angle_deg": math.degrees(angular(exact_l[n].to_quaternion(),exact_r[n].to_quaternion(),1).length),
                "extrapolated_boundary_jump_BU": (2*bv-av-2*cv+dv).length,
                "linear_velocity_delta_BU_s": (incoming - outgoing).length,
                "angular_velocity_delta_deg_s": math.degrees((wi-wo).length),
                "incoming_outgoing_encoded_step_BU": [(prior[n].translation-exact_r[n].translation).length,
                                                      (after[n].translation-exact_r[n].translation).length],
            }
        all_seams[f"{l}->{r}"] = rows
    return all_seams


def scan(path):
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False)
    s = selected_scene(SCENE)
    rig,rod = (s.objects[n] for n in (RIG,OFFSET))
    o = s.objects
    actors = sorted(a.name for a in rig.children_recursive if a.type=="MESH" and a not in rod.children_recursive)
    left_parts = [n for n in actors if is_left(o[n])]
    riginfo = contracts(s,rig,rod,left_parts)
    earlier = set(o["Hanging set | tip departure.001"].children_recursive)
    eq = sorted(a.name for a in rod.children_recursive if a.type=="MESH" and a not in earlier)
    comparisons = sorted({tuple(sorted((a,b))) for a in left_parts for b in actors+eq if a!=b})
    torso = [n for n in actors if n.startswith(("Vest","Shirt","Torso","Strap","Scarf","Collar","Belt","Undershirt"))]
    gaps = {"cuff_to_vest_zip_torso": [(CUFF,n) for n in torso],
            "cuff_to_equipment": [(CUFF,n) for n in eq],
            "cuff_to_palm_join": [(CUFF,PALM)],
            "index_glove_to_actual_knob": [("Digit 0 • glove sleeve.001",KNOB)]}
    overlaps, distance = defaultdict(list), defaultdict(list)
    rows, heights = {}, {}
    internal = defaultdict(list)
    unchanged, right = sha(), sha()
    # Rest .L geometry can have the opposite around-the-ring enumeration
    # from the procedural loft. Resolve anatomical landmarks on the actual
    # rest vertex positions. Rest +Z is opposite the finger flexion (-Z).
    palm_object = o[PALM]
    to_rest = rig.matrix_world.inverted() @ palm_object.matrix_world
    rest_palm = [to_rest @ v.co for v in palm_object.data.vertices]
    dorsal_pairs = []
    for j in (0,12,24,36):
        ring = range(j,j+12)
        dorsal_pairs.append((max(ring,key=lambda i:rest_palm[i].z),min(ring,key=lambda i:rest_palm[i].z)))
    times = sorted({81+i*.25 for i in range(577)} | set(PHASES))
    for f in times:
        frame_set(s,f)
        inv = world(rod).inverted()
        bones = rig.pose.bones
        wp = rig.matrix_world @ bones["hand.L"].matrix
        anatomical = wp @ bones["hand.L"].bone.matrix_local.inverted()
        palm = surface(o[PALM])[0]
        d = sum((palm[i]-palm[j] for i,j in dorsal_pairs),V()).normalized()
        t = world(o[BEARING]).translation
        ax = world(o[AXLE])
        out = (t-ax.translation)
        axle_y = (ax.to_3x3()@Y).normalized()
        outboard = axle_y if out.dot(axle_y)>0 else -axle_y
        radial = lambda p: p-outboard*p.dot(outboard)
        up = radial(Z).normalized()
        d_to_knob = radial(out)
        # World-height clock has vertical projected into the crank orbit plane.
        phase = math.degrees(math.atan2(d_to_knob.dot(outboard.cross(up)),d_to_knob.dot(up)))
        crow = [surface(o[n]) for n in LEFT_PADS]
        kgeo = surface(o[KNOB])
        kb = tree(kgeo)
        contact = [signed_contact(g,kb,9) for g in crow]
        idx, th = (p-t for _,p in contact)
        forward = (anatomical.to_3x3()@X).normalized()
        distal_glove = max(p.dot(forward) for p in palm)
        free = {digit: max(v.dot(forward)-distal_glove for v in surface(o[f"Digit {i} • tip.001"])[0])
                for i,digit in enumerate(("middle","ring","pinky"),1)}
        rows[f] = {
            "dorsal_dot_axial_outboard": d.dot(outboard),
            "dorsal_dot_same_v2_crank_camera": d.dot((world(rod).to_3x3()@V((.36,-.58,.73))).normalized()),
            "mesh_and_rest_axis_dorsal_dot": d.dot((anatomical.to_3x3()@Z).normalized()),
            "wrist_axis_break_deg": math.degrees(bones[ARM[1]].y_axis.angle(bones[ARM[2]].y_axis)),
            "elbow_bend_deg": math.degrees(bones[ARM[0]].y_axis.angle(bones[ARM[1]].y_axis)),
            "index_signed_BU": contact[0][0],
            "thumb_signed_BU": contact[1][0],
            "index_radial_height_BU": radial(idx).dot(up),
            "thumb_radial_height_BU": radial(th).dot(up),
            "thumb_above_index_world_BU": (th-idx).z,
            "pad_radial_opposition_deg": math.degrees(radial(idx).angle(radial(th))),
            "crank_world_height_phase_deg": phase,
            **{f"{k}_beyond_glove_BU":v for k,v in free.items()},
        }
        heights[f] = d_to_knob.z
        # Hash protected evaluations over the complete four-turn strip.
        for n in CONTROLS:
            pack(unchanged,[rig[n]])
        for b in bones:
            if b.name not in LEFT:
                pack(unchanged,(v for row in b.matrix for v in row))
        for n in (OFFSET,AXLE,BEARING,KNOB,"Rod | grip socket"):
            pack(unchanged,(v for row in world(o[n]) for v in row))
        for n in sorted(set(actors+eq)-set(left_parts)):
            vs, _ = surface(o[n])
            pack(unchanged,(v for p in vs for v in p))
        for n in PAD_AND_CORK:
            vs, _ = surface(o[n],inv)
            pack(right,(v for p in vs for v in p))
        if f>117:
            continue
        geo = {n:surface(o[n]) for n in actors+eq}
        trees = {n:tree(g) for n,g in geo.items()}
        for n in CORRECTED:
            ts = [set(t) for t in geo[n][1]]
            if num:=sum(i<j and not (ts[i]&ts[j]) for i,j in trees[n].overlap(trees[n])):
                internal[n].append([f,num])
        bounds = {n:([min(v[i] for v in vs) for i in range(3)],
                     [max(v[i] for v in vs) for i in range(3)]) for n,(vs,_) in geo.items()}

        def lower(a,b):
            lo,hi = bounds[a]
            lo2,hi2 = bounds[b]
            return math.sqrt(sum(max(0,lo[i]-hi2[i],lo2[i]-hi[i])**2 for i in range(3)))

        hits = {}
        for a,b in comparisons:
            if lower(a,b)==0 and (num:=len(trees[a].overlap(trees[b]))):
                overlaps[a,b].append([f,num])
                hits[a,b] = num
        for k, ps in gaps.items():
            best = (math.inf,None)
            for a,b in sorted(ps,key=lambda p:lower(*p)):
                if lower(a,b)>best[0]:
                    break
                num = hits.get(tuple(sorted((a,b))),0)
                dis = 0 if num else sampled_distance(a,b,geo,trees)
                if dis<best[0]:
                    best = (dis, [a,b,num])
            distance[k].append([f,best[0],best[1]])
    return {
        "sha256":digest(path),"contracts":riginfo,
        "protected_Reel_evaluated_scene_sha256":unchanged.hexdigest(),
        "right_grip_and_cork_rod_space_vertex_sha256":right.hexdigest(),
        "scalar_summary": {k:stats(rows,lambda r:r[k]) for k in rows[81]},
        "phase_rows": {f:rows[f] | {"bearing_height_from_axle_radial_BU":heights[f]} for f in PHASES},
        "clearance": {k:{"closest":min(v,key=lambda r:r[1]),"samples":v} for k,v in distance.items()},
        "left_overlap_pair_count_tested":len(comparisons),
        "left_equipment_overlaps": [" × ".join((a,b)) for a,b in overlaps if a in eq or b in eq],
        "corrected_mesh_nonadjacent_internal_crossings":internal,
        "left_overlaps": {" × ".join(p):{"samples":v,"peak":max(v,key=lambda r:r[1])}
                          for p,v in overlaps.items()},
        "seams":seam_report(s,rig), "quarter_frame_rows": rows,
    }


def main():
    assert digest(BASE)==BASE_SHA
    old,new = (scan(p) for p in (BASE,OUTPUT))
    a,b = (item["contracts"] for item in (old,new))
    checks = {k:a[k]==b[k] for k in a if k not in {"drivers_added","all_Reel_paths","gate_at_sample_and_left_keys"}}
    checks["permitted_Reel_paths_only"] = b["all_Reel_paths"] == a["all_Reel_paths"] + [f'["{GATE}"]']
    checks["correctives_on_working_digits_only"] = not a["drivers_added"] and set(b["drivers_added"]) == set(CORRECTED)
    checks["gating"] = all(v == float(81<=f<=225) and len(ks)==len(CORRECTED) and all(k==v for k in ks)
                          for f,v,ks in b["gate_at_sample_and_left_keys"])
    for k in ("protected_Reel_evaluated_scene_sha256","right_grip_and_cork_rod_space_vertex_sha256"):
        checks[k] = old[k]==new[k]
    assert old["sha256"]==digest(BASE)==BASE_SHA and new["sha256"]==digest(OUTPUT)
    passes = {}
    ss = new["scalar_summary"]
    test = lambda k, lo,hi: lo <= ss[k]["min"]["value"] <= ss[k]["max"]["value"] <= hi
    passes["dorsal_outboard_and_visible_in_unchanged_camera"] = test("mesh_and_rest_axis_dorsal_dot",.99,1.001) and test("dorsal_dot_axial_outboard",.25,1.001) and test("dorsal_dot_same_v2_crank_camera",.2,1.001)
    passes["thumb_upper_hemisphere_and_index_under"] = test("thumb_radial_height_BU",.012,1) and test("index_radial_height_BU",-1,-.012)
    passes["signed_pads_and_opposition"] = all(test(f"{k}_signed_BU",-.006,0) for k in ("index","thumb")) and test("pad_radial_opposition_deg",130,180.0001)
    passes["wrist_axis_bend_below_32_deg"] = test("wrist_axis_break_deg",0,32)
    passes["no_new_unintended_equipment_mesh_crossings"] = set(new["left_equipment_overlaps"]) <= set(old["left_equipment_overlaps"])
    passes["no_corrected_surface_self_crossings"] = not new["corrected_mesh_nonadjacent_internal_crossings"]
    passes["cuff_clears_vest_zip_torso"] = new["clearance"]["cuff_to_vest_zip_torso"]["closest"][1]>0
    passes["Reel_seams_and_wrap"] = all(v["boundary_position_BU"]<.001 and v["boundary_angle_deg"]<.1
                    and v["extrapolated_boundary_jump_BU"]<.001 and v["linear_velocity_delta_BU_s"]<.05
                    and v["angular_velocity_delta_deg_s"]<5 for seam in new["seams"].values() for v in seam.values())
    report = {"preservation":checks,"acceptance":passes,"old":old,"new":new,
              "new_left_intersection_pairs":sorted(new["left_overlaps"].keys()-old["left_overlaps"].keys()),
              "v2_only_left_intersection_pairs":sorted(old["left_overlaps"].keys()-new["left_overlaps"].keys())}
    (REVIEW/"measurements.json").write_text(json.dumps(report,indent=2)+"\n")
    print("Preservation", checks, "\nTechnical checks", passes,
          "\nNew left intersections",report["new_left_intersection_pairs"],flush=True)
    assert all(checks.values()) and all(passes.values())


if __name__=="__main__":
    main()
