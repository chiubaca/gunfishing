"""Check saved Pull action and evaluated contact/clearance against the frozen copy."""
import argparse
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector as V

sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build_pull import BASE, BASE_SHA, DIGITS, EDIT, OFFSET, OUTPUT, PULL, RIG, SCENE, Y, digest, selected_scene, set_frame
from build_rough import CAST, OBLIQUE, REEL, surface, world
from measure_rough import BLANK, CORK, GAUNTLET, LEFT_PADS, RIGHT_PADS, SOLES, angular, signature, tree
sys.path.insert(0,str(BASE.parent.parent/"rough-reel-v2"))
from measure_reel import action_hash, eval_hash, hash_value, object_contract, sampled_distance

REVIEW = BASE.parents[2]/"review/rough-pull-v2"
BUTT, KNOB, BEARING = "Butt cap.001","Single winding knob.001","Minnow rough | Knob bearing"
LEFT_CUFF = "Glove • squared gauntlet.001"
STEP, LOADED = .125,(255,287)
RAYS = tuple(V(p).normalized() for p in ((.833,.524,.176),(-.31,.923,-.229),(.151,-.384,.911)))


def samples(geo, div):
    vs, triangles = geo
    for i,j,k in triangles:
        a,b,c = vs[i],vs[j],vs[k]
        e,h = (b-a)/div,(c-a)/div
        for u in range(div+1):
            for v in range(div+1-u):
                yield a+e*u+h*v


def inside(p, t):
    """Odd/even unoriented crossings on three oblique rays of a closed mesh.

    Independent directions avoid counting a shared triangle edge twice or
    relying on winding/face normals. Called only after spatial bounds checks.
    """
    votes = 0
    for direction in RAYS:
        q = p
        count = 0
        while (hit := t.ray_cast(q,direction))[0] is not None:
            q = hit[0]+direction*.000008
            count += 1
            assert count < 96
        votes += count%2
    return votes >= 2


def center(v):
    return sum(v,V())/len(v)


def closed(triangles):
    count = Counter(tuple(sorted((p,q))) for a,b,c in triangles for p,q in ((a,b),(b,c),(c,a)))
    return bool(count) and set(count.values())=={2}


def pad_patch(name, solid, geo, bvhs, crossings, analyze):
    """BVH crossing plus unsigned surface gap / parity-classified pad samples."""
    t = bvhs[solid]
    pairs = crossings(name,solid)
    if not pairs or not analyze:
        return {"crossings":len(pairs)}
    # Find the deepest parity-confirmed sample over the pad surface (sampling
    # also includes triangles that are wholly inside across a crossing).
    vs, ts = geo[name]
    candidates = [(t.find_nearest(v),v) for v in samples((vs,ts),6)]
    candidates = [(n[3],n[0],v) for n,v in candidates if 2e-6<n[3]<.034]
    candidates.sort(key=lambda v:v[0],reverse=True)
    for d,q,v in candidates:
        if inside(v,t):
            return {"crossings":len(pairs),"sampled_depth_BU":d,"patch":q}
    # A graze smaller than the barycentric/ray resolution still has a
    # directly intersecting pad triangle, but depth is not certified.
    return {"crossings":len(pairs),"sampled_depth_BU":None,"patch":None}


def radial_blank(points, verts):
    assert len(verts)==550
    # Evaluated shaft is a 55 x 10 ring loft, including flex. Find the
    # closest local centerline segment to each pad independently.
    rings = [center(verts[i:i+10]) for i in range(0,len(verts),10)]
    def radial(p):
        best = (1e9,None)
        for a,b in zip(rings,rings[1:]):
            d = b-a
            q = a+d*max(0,min(1,(p-a).dot(d)/d.length_squared))
            if (p-q).length < best[0]:
                best = (p-q).length,p-q
        return best[1]
    a,b = (radial(p) for p in points)
    return math.degrees(a.angle(b))


def contact_record(pads, solid, geo, bvhs, crossing, rd, knob, analyze):
    row = {p:pad_patch(p,solid,geo,bvhs,crossing,analyze) for p in pads}
    if analyze and len(pads)==2 and all(v.get("patch") is not None for v in row.values()):
        points = [v["patch"] for v in row.values()]
        if solid==BLANK:
            angle = radial_blank(points,geo[BLANK][0])
        else:
            ax = rd.to_quaternion()@Y
            a,b = (p-knob for p in points)
            angle = math.degrees((a-ax*a.dot(ax)).angle(b-ax*b.dot(ax)))
        row["opposition_deg"] = angle
    for p in pads:
        row[p].pop("patch",None)
    return row


def curve_record(f):
    return (f.data_path,f.array_index,f.extrapolation,f.mute,
            [(tuple(k.co),tuple(k.handle_left),tuple(k.handle_right),k.interpolation,
              k.easing,k.handle_left_type,k.handle_right_type,k.type) for k in f.keyframe_points])


def scope(s,rig,rod):
    strips = [st for tr in rig.animation_data.nla_tracks for st in tr.strips]
    pull = next(st for st in strips if st.name=="Pull")
    paths = {f'pose.bones["{n}"].rotation_quaternion' for n in EDIT}
    curves = pull.action.layers[0].strips[0].channelbag(pull.action_slot).fcurves
    base_shapes = []
    for o in sorted(s.objects,key=lambda o:o.name):
        if o.type!="MESH":
            continue
        d = o.data
        keys = [(k.name,k.relative_key.name,k.mute,[tuple(v.co) for v in k.data])
                for k in d.shape_keys.key_blocks] if d.shape_keys else []
        base_shapes.append((o.name,keys,[(u.name,tuple(tuple(v.uv) for v in u.data)) for u in d.uv_layers],
                            [(p.material_index,p.use_smooth) for p in d.polygons],
                            [(m.name,m.type) for m in o.modifiers]))
    return {
        "action_sha256":{a.name:action_hash(a) for a in bpy.data.actions},
        "protected_Pull_curves_sha256":hash_value([curve_record(f) for f in curves if f.data_path not in paths]),
        "Pull_curve_paths":sorted((f.data_path,f.array_index) for f in curves),
        "rest_mesh_weights_socket_sha256":hash_value(signature(s,s.objects,rig,rod)),
        "driver_and_object_wiring_sha256":hash_value(object_contract(s)),
        "all_shape_geometry_and_UV_slot_sha256":hash_value(base_shapes),
        "strip_scene_timing":[s.render.fps,s.render.fps_base,s.frame_start,s.frame_end,
            s.frame_preview_start,s.frame_preview_end,[(m.name,m.frame) for m in s.timeline_markers],
            [(st.name,st.action.name,st.action_slot.identifier,[getattr(st,k) for k in
              ("frame_start","frame_end","action_frame_start","action_frame_end","repeat","scale",
               "mute","blend_type","influence","extrapolation")]) for st in strips]],
        "clip_evaluated_sha256": {n:eval_hash(s,rig,rg) for n,rg in (("Cast",CAST),("Reel",REEL))},
    }


def scan(path, full_scope):
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False)
    s = selected_scene(SCENE)
    o = s.objects
    rig,rod = o[RIG],o[OFFSET]
    set_frame(s,1)
    contracts = scope(s,rig,rod) if full_scope else None
    rod_objs = set(rod.children_recursive)
    hidden = set(o["Hanging set | tip departure.001"].children_recursive)
    gear = sorted(a.name for a in rod_objs-hidden if a.type in ("MESH","CURVE"))
    actor = {a.name for a in rig.children_recursive if a.type=="MESH" and a not in rod_objs}
    arm = {n for n in actor if any(g.name in EDIT or g.name in {p[:-1]+"R" for p in DIGITS}
                                  for g in o[n].vertex_groups)}
    cloth = {n for n in actor if n.startswith(("Vest","Shirt","Undershirt","Hood","Welt","Belt","Pouch",
                                              "Utility","Tackle case","Denim","Buckle"))}
    gloves = [n for n in arm if n.startswith(("Fingerless","Glove","Digit","Thumb"))]
    hands = [[n for n in gloves if n.endswith(".001")==left] for left in (False,True)]
    pairs = sorted({tuple(sorted((a,b))) for a in gear for b in actor} |
                   {tuple(sorted((a,b))) for a in arm for b in actor if a!=b})
    cam = world(o[OBLIQUE])
    cx,cy = [cam.to_quaternion()@V(axis) for axis in ((1,0,0),(0,1,0))]
    px_per_BU = 704/o[OBLIQUE].data.ortho_scale
    rows, hits = {},defaultdict(list)
    end = {}
    prev = None
    for i in range(1+int((PULL[1]-PULL[0])/STEP)):
        f = PULL[0]+i*STEP
        set_frame(s,f)
        rd = world(rod)
        ri = rd.inverted()
        geo = {n:surface(o[n]) for n in sorted(actor|set(gear))}
        bvhs = {n:tree(g) for n,g in geo.items() if g[1]}
        if i==0:
            closed_solids = {n for n in {*cloth,CORK,BUTT,BLANK,KNOB,GAUNTLET} if closed(geo[n][1])}
            assert {CORK,BUTT,BLANK,KNOB,GAUNTLET} <= closed_solids
        bounds = {n:([min(v[j] for v in vs) for j in range(3)],
                     [max(v[j] for v in vs) for j in range(3)]) for n,(vs,_) in geo.items() if vs}
        def lower(a,b):
            la,ha = bounds[a]
            lb,hb = bounds[b]
            return math.sqrt(sum(max(0,la[j]-hb[j],lb[j]-ha[j])**2 for j in range(3)))
        cache = {}
        def crossing(a,b):
            k = (a,b) if a<b else (b,a)
            if k not in cache:
                if a not in bvhs or b not in bvhs:
                    return []
                la,ha = bounds[a]
                lb,hb = bounds[b]
                if ha[0]<lb[0] or hb[0]<la[0] or ha[1]<lb[1] or hb[1]<la[1] or ha[2]<lb[2] or hb[2]<la[2]:
                    return []
                if a>b:
                    a,b = b,a
                cache[k] = bvhs[a].overlap(bvhs[b])
            return cache[k]
        for a,b in pairs:
            if found:=crossing(a,b):
                hits[f"{a} × {b}"].append([f,len(found)])
        def closest(names,other):
            best = (math.inf,None,None)
            for low,a,b in sorted((lower(a,b),a,b) for a in names for b in other):
                if low>best[0]:
                    break
                if crossing(a,b):
                    return (0.,a,b)
                # For disjoint surfaces, an enclosed piece can still be a
                # collision. Open garment leaves only support the reverse
                # test (garment points inside a closed rod/cuff surface).
                if low==0:
                    for x,y in ((a,b),(b,a)):
                        if x in closed_solids and any(inside(v,bvhs[x]) for v in geo[y][0]
                            if all(bounds[x][0][j]<=v[j]<=bounds[x][1][j] for j in range(3))):
                            return (0.,a,b)
                d = sampled_distance(a,b,geo,bvhs)
                if d<best[0]:
                    best = (d,a,b)
            return best
        b = rig.pose.bones
        wrist = {k:math.degrees(b["forearm."+k].y_axis.angle(b["hand."+k].y_axis)) for k in "LR"}
        if i==0:
            sole_ref = {n:geo[n][0] for n in SOLES}
            right_ref = {n:[ri@p for p in geo[n][0]] for n in [*RIGHT_PADS,GAUNTLET]}
        rdiff = max((p-ri@v).length for n in right_ref for p,v in zip(right_ref[n],geo[n][0]))
        src = {n:b[n].matrix.copy() for n in (*EDIT,"hips","chest","foot.R","foot.L")}
        src["rod"] = rd
        relative = (b["forearm.L"].matrix.inverted() @ b["hand.L"].matrix).to_quaternion()
        if prev:
            prev_h, prev_e, prev_relative, prev_wrist = prev
            k = 24/STEP
            vel = {"wrist_BU_s":(b["hand.L"].head-prev_h).length*k,
                   "elbow_BU_s":(b["forearm.L"].head-prev_e).length*k,
                   "relative_wrist_deg_s":math.degrees(angular(prev_relative,relative,1).length)*k,
                   "wrist_axis_bend_deg_s":(wrist["L"]-prev_wrist)*k}
        else:
            vel = None
        prev = b["hand.L"].head.copy(),b["forearm.L"].head.copy(),relative,wrist["L"]
        if f in (245,302,302.875,303):
            end[f] = src
        delta = center(geo["Fingerless palm.001"][0])-center(geo["Fingerless palm"][0])
        elbow = b["forearm.L"].head.copy()
        overlap_px = max(0,max(cx.dot(v) for n in hands[0] for v in geo[n][0]) -
                              min(cx.dot(v) for n in hands[1] for v in geo[n][0]))*px_per_BU
        row = rows[f] = {
            "wrist_deg":wrist,"left_elbow_world_BU":list(elbow),"incoming_velocities":vel,
            "left_hand_world_BU":list(b["hand.L"].head),
            "gameplay_palm_centers_delta_px_at_704":[cx.dot(delta)*px_per_BU,cy.dot(delta)*px_per_BU],
            "gameplay_hand_overlap_horizontal_px_at_704":overlap_px,
            "right_grip_rod_space_max_delta_BU":rdiff,
            "right_grip":contact_record(RIGHT_PADS,CORK,geo,bvhs,crossing,rd,None,i==0),
            "left_knob":contact_record(LEFT_PADS,KNOB,geo,bvhs,crossing,rd,world(o[BEARING]).translation,
                                       i==0 or 299<=f<=303),
            "left_blank":contact_record(LEFT_PADS,BLANK,geo,bvhs,crossing,rd,None,
                                        LOADED[0]-1<=f<=LOADED[1]+1),
            "right_gauntlet_vs_cork_sampled_BU":closest([GAUNTLET],[CORK]),
            "cork_butt_vs_clothing_sampled_BU":closest([CORK,BUTT],cloth),
            "right_gauntlet_vs_clothing_sampled_BU":closest([GAUNTLET],cloth),
            "raised_load":float(rig["Blank load"]),
            "crank_rad":float(rig["Crank phase"]),
            "soles":{n:{"floor_BU":min(v.z for v in geo[n][0])-.002,
                        "xy_drift_BU":max((a-b).xy.length for a,b in zip(geo[n][0],sole_ref[n]))}
                     for n in SOLES},
        }
    def trajectory(t1,t2):
        return {n:{"distance_BU":(a.translation-end[t2][n].translation).length,
                   "turn_deg":math.degrees(angular(a.to_quaternion(),end[t2][n].to_quaternion(),1).length)}
                for n,a in end[t1].items()}
    print(path.name,len(rows),"Pull samples;",len(pairs),"mesh pairs per sample",flush=True)
    return {
        "sha256":digest(path),"scope":contracts,"pairs_tested":len(pairs),
        "wardrobe_tested":sorted(cloth),"gear_tested":gear,"peak_wrist":[*max((r["wrist_deg"]["L"],f) for f,r in rows.items())],
        "ending":{"ready_to_recovered":trajectory(245,303),"last_frame":trajectory(302,303),
                  "last_eighth_frame":trajectory(302.875,303)},
        "crossings":dict(hits),"samples":rows,
    }


def main(candidate, dest, quick):
    assert digest(BASE)==BASE_SHA
    old,new = [scan(p,not quick) for p in (BASE,candidate)]
    preserved = {}
    if not quick:
        preserved = {k:old["scope"][k]==v for k,v in new["scope"].items() if k!="action_sha256"}
        preserved["Cast_Reel_action_sha256"] = all(old["scope"]["action_sha256"][n]==new["scope"]["action_sha256"][n]
                                                   for n in ("Cast","Reel"))
    rows = new["samples"]
    loaded = [r for f,r in rows.items() if LOADED[0]<=f<=LOADED[1]]
    intervals = {}
    for item in ("left_knob","left_blank"):
        for name in LEFT_PADS:
            seg = []
            for f,r in rows.items():
                if r[item][name]["crossings"]:
                    if seg and f-seg[-1][1]==STEP:seg[-1][1]=f
                    else:seg.append([f,f])
            intervals[f"{item} / {name}"] = seg
    new_pairs = new["crossings"].keys()-old["crossings"].keys()
    # Separate intended pads, extant garment/skin construction joins and
    # new pair hits. All pairs, counts and frames are retained in the report.
    def new_equipment_pair(pair):
        names = set(pair.split(" × "))
        return bool(names & set(new["gear_tested"])) and not (
            BLANK in names and names & set(LEFT_PADS))
    checks = {
        "cork_and_butt_no_cloth_crossing_or_containment":all(r["cork_butt_vs_clothing_sampled_BU"][0]>0 for r in rows.values()),
        "right_gauntlet_no_cork_or_cloth_crossing":all(min(r[k][0] for k in (
            "right_gauntlet_vs_cork_sampled_BU","right_gauntlet_vs_clothing_sampled_BU"))>0 for r in rows.values()),
        "solid_right_cork_wrap":all(r["right_grip_rod_space_max_delta_BU"]<.00006 and
            all(r["right_grip"][n]["crossings"] for n in RIGHT_PADS) for r in rows.values()),
        "opposing_blank_contact_whole_loaded_interval":all(r["left_blank"].get("opposition_deg",0)>=125 and
            all(0<(r["left_blank"][n].get("sampled_depth_BU") or 0)<.010 for n in LEFT_PADS) for r in loaded),
        "one_knob_exit_and_reentry_for_each_pad":all(len(intervals[f"left_knob / {n}"])==2 for n in LEFT_PADS),
        "no_other_new_equipment_pairs":not any(new_equipment_pair(k) for k in new_pairs),
        "no_crank_turn":all(abs(r["crank_rad"])<.00001 for r in rows.values()),
        "left_wrist_under_45_degrees":new["peak_wrist"][0]<45,
        "soles_planted_and_clear":all(v["floor_BU"]>=0 and v["xy_drift_BU"]<.001 for r in rows.values() for v in r["soles"].values()),
        "recovered_and_settled_without_wrap":all(r["distance_BU"]<.002 and r["turn_deg"]<.25
            for row in (new["ending"]["ready_to_recovered"],new["ending"]["last_eighth_frame"]) for r in row.values()),
    }
    assert digest(BASE)==BASE_SHA
    dest.write_text(json.dumps({"step_frames":STEP,"loaded_scene_frames":LOADED,"preservation":preserved,
        "checks":checks,"contact_intervals_inclusive_sample_centers":intervals,"new_pair_names":sorted(new_pairs),
        "old":old,"new":new},indent=2)+"\n")
    print("Preservation:",preserved,"\nChecks:",checks,"\nContact:",intervals,"\nNew pairs:",sorted(new_pairs),flush=True)


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--candidate",type=Path,default=OUTPUT)
    p.add_argument("--results",type=Path,default=REVIEW/"measurements.json")
    p.add_argument("--quick",action="store_true",help="Omit action and evaluated-clip hashes.")
    a = p.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    main(a.candidate.resolve(),a.results.resolve(),a.quick)
