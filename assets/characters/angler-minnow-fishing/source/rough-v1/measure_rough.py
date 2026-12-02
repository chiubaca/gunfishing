"""Sample motion contracts on the *saved* candidate at 1/4-frame intervals."""
import hashlib
import json
import math
import sys
from collections import defaultdict
from itertools import product
from pathlib import Path

import bpy
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree

sys.path.insert(0,str(Path(__file__).resolve().parent))
sys.dont_write_bytecode = True
from build_rough import (
    CAST, FIT, FPS, OFFSET, OUTPUT, PULL, REEL, RELEASE, REVIEW, RIG,
    SCENE, Y, flex_amount, selected_scene, surface, world,
)
from render_rough import frame_set

LEFT_PADS = ("Digit 0 • tip.001","Thumb • exposed tip.001")
RIGHT_PADS = tuple(f"Digit {i} • tip" for i in range(4)) + ("Thumb • exposed tip","Fingerless palm")
KNOB_NAME = "Single winding knob.001"
CORK = "Cork profile proxy.001"
BLANK = "Blank | bowed taper.001"
SOLES = tuple(f"Sole • moulded arch notch .{s}" for s in "RL")
GAUNTLET = "Glove • squared gauntlet"


def tree(g):
    return BVHTree.FromPolygons(*g,all_triangles=True)


def signed_contact(g, bvh, n=8):
    """Minimum signed normal gap among barycentric samples against the actual mesh."""
    vs, triangles = g
    best = (math.inf, None)
    for i,j,k in triangles:
        a, b, c = vs[i],vs[j],vs[k]
        db, dc = (b-a)/n,(c-a)/n
        for u in range(n+1):
            for v in range(n+1-u):
                p = a+u*db+v*dc
                q, normal, _, d = bvh.find_nearest(p)
                sd = math.copysign(d,(p-q).dot(normal))
                if sd < best[0]:
                    best = sd, q
    return best


def mat(m):
    return [list(row) for row in m]


def signature(s, o, rig, rod):
    mesh_data = {}
    for a in s.objects:
        if a.type != "MESH" or a.name.startswith("Rough |"):
            continue
        d = a.data
        keys = d.shape_keys.key_blocks if d.shape_keys else ()
        original = [(b.name,b.value,[tuple(p.co) for p in b.data])
                    for b in keys if b.name.startswith("Minnow fit")]
        verts = [tuple(v.co) for v in d.vertices]
        mesh_data[a.name] = hashlib.sha256(repr((
            verts, [tuple(p.vertices) for p in d.polygons],
            [u.name for u in d.uv_layers], [m.name for m in d.materials],
            [[(g.group,g.weight) for g in v.groups] for v in d.vertices],
            [g.name for g in a.vertex_groups], original,
        )).encode()).hexdigest()
    socket = o["Rod | grip socket"]
    return {
        "bones":{b.name:(b.parent.name if b.parent else None,mat(b.matrix_local))
                 for b in rig.data.bones},
        "socket":(socket.parent.name,socket.parent_type,socket.parent_bone,
                  mat(socket.matrix_basis),mat(socket.matrix_parent_inverse)),
        "attachment":(rod.parent.name,mat(rod.matrix_basis),mat(rod.matrix_parent_inverse)),
        "mesh_data":mesh_data,
    }


def extremum(rows, fun, mode=max):
    f = mode(rows,key=lambda t:fun(rows[t]))
    return {"frame":f,"value":fun(rows[f])}


def stats(rows, fun):
    return {"min":extremum(rows,fun,min),"max":extremum(rows,fun)}


def angular(a,b,h):
    delta = b@a.inverted()
    if delta.w<0:
        delta.negate()
    # atan2 stays stable on very small rotations.
    xyz = V(delta[1:])
    return xyz.normalized() * (2*math.atan2(xyz.length,delta.w)/h)


def main():
    bpy.ops.wm.open_mainfile(filepath=str(FIT),load_ui=False)
    o = bpy.data.objects
    fs = selected_scene("02 | Angler static fit")
    fit_rig, fit_rod = o[RIG],o[OFFSET]
    sig = signature(fs,o,fit_rig,fit_rod)
    sig["authored_actions"] = len(bpy.data.actions)
    fit_rot = {s:world(fit_rod).inverted()@fit_rig.pose.bones["hand."+s].matrix for s in "RL"}
    mech = [a.name for a in fit_rod.children_recursive
            if a.type in ("MESH","CURVE") and not a.name.startswith(("Line","Guide"))]
    arms = [a.name for a in fit_rig.children if a.type=="MESH" and a.name.startswith(
        ("Digit","Thumb •","Fingerless palm","Glove •","Arm •","Sleeve •"))]
    body = [a.name for a in fit_rig.children if a.type=="MESH" and a.name.startswith(
        ("Vest","Shirt","Torso","Head","Cap","Collar","Scarf","Strap")) and a.name not in arms]
    soles = [a.name for a in fit_rig.children if a.name in SOLES]
    assert len(soles) == 2
    scan = set(mech+arms+body+soles)
    checked = set(product(arms+body,mech)) | {
        (a,b) for a,b in product(arms,arms+body) if a.endswith(".001") and not b.endswith(".001")
    }
    fit_g = {n:surface(o[n]) for n in scan if o[n].type=="MESH"}
    fit_b = {n:tree(g) for n,g in fit_g.items()}
    checked = sorted((a,b) for a,b in checked if a in fit_b and b in fit_b)
    baseline = {f"{a} × {b}":len(fit_b[a].overlap(fit_b[b])) for a,b in checked}

    bpy.ops.wm.open_mainfile(filepath=str(OUTPUT),load_ui=False)
    o = bpy.data.objects
    s = selected_scene(SCENE)
    rig, rod = o[RIG],o[OFFSET]
    actual = signature(s,o,rig,rod)
    checks = {k:actual[k]==sig[k] for k in actual}
    checks["independent_actions_only"] = sig["authored_actions"]==0 and sorted(a.name for a in bpy.data.actions)==["Cast","Pull","Reel"]
    checks["24fps"] = (s.render.fps,s.render.fps_base)==(24,1)
    step = .25
    ranges = {"Cast":CAST,"Reel":REEL,"Pull":PULL}
    data, trajectories, overlap, release_state = {}, {}, {}, {}
    arm_seam_labels = ("hand.L","forearm.L","upper_arm.L","hand.R","hips","chest","head")
    for clip,(first,last) in ranges.items():
        records, traj = {}, {}
        intersections = defaultdict(list)
        sole_start, sole_z0 = {}, {}
        for i in range(round((last-first)/step)+1):
            t = first+i*step
            frame_set(s,t)
            get = o
            b = rig.pose.bones
            rd = world(rod)
            n0 = world(get["Minnow rough | Knob bearing"])
            h = {n:rig.matrix_world@b[n].matrix for n in arm_seam_labels}
            geo = {n:surface(get[n]) for n in scan if n in fit_b}
            bvh = {n:tree(g) for n,g in geo.items()}
            row = records[t] = {}
            row["right_cork"] = {p:signed_contact(geo[p],bvh[CORK])[0] for p in RIGHT_PADS}
            row["gauntlet_gap_BU"] = signed_contact(geo[GAUNTLET],bvh[CORK],12)[0]
            row["gauntlet_crossings"] = len(bvh[GAUNTLET].overlap(bvh[CORK]))
            row["left_knob"] = {}
            if clip=="Reel":
                points = []
                for name in LEFT_PADS:
                    val, point = signed_contact(geo[name],bvh[KNOB_NAME],20)
                    row["left_knob"][name] = val
                    axis = rd.to_quaternion()@Y
                    pr = point-n0.translation
                    points.append(pr-axis*pr.dot(axis))
                row["pinch_opposition_deg"] = math.degrees(points[0].angle(points[1]))
                # Pad samples in the actual knob bearing space; relative motion
                # detects slippage hidden by a plausible-looking wrist path.
                w = n0.inverted()@h["hand.L"]
                if i==0:
                    wrist0 = w.translation.copy()
                row["wrist_knob_slip_BU"] = (w.translation-wrist0).length
            if clip=="Pull":
                row["left_blank"] = {p:signed_contact(geo[p],bvh[BLANK],20)[0] for p in LEFT_PADS}
            row["wrist_deg"] = {a:math.degrees(b["hand."+a].y_axis.angle(b["forearm."+a].y_axis)) for a in "RL"}
            row["soles"] = {}
            for n in soles:
                vs = geo[n][0]
                if i==0:
                    sole_start[n] = vs
                    sole_z0[n] = min(v.z for v in vs)
                row["soles"][n] = {
                    "largest_vertex_horizontal_displacement_BU":max((v-w).xy.length for v,w in zip(vs,sole_start[n])),
                    "min_height_above_floor_BU":min(v.z for v in vs)-.002,
                    "lowest_vertex_height_delta_BU":min(v.z for v in vs)-sole_z0[n],
                }
                if n.endswith(".R"):
                    toe = min((k for k,v in enumerate(sole_start[n]) if v.z < sole_z0[n]+.0002),
                              key=lambda k:sole_start[n][k].y)
                    row["soles"][n]["toe_contact_vertex_drift_BU"] = (vs[toe]-sole_start[n][toe]).length
            for a,m in checked:
                pairs = len(bvh[a].overlap(bvh[m]))
                if pairs:
                    intersections[f"{a} × {m}"].append((t,pairs))
            row["load"] = float(rig["Blank load"])
            line = get["Line | spool to tip guide.001"].evaluated_get(bpy.context.evaluated_depsgraph_get())
            center_errors = [(rd@line.data.splines[0].points[j].co.xyz -
                              world(get[f"Minnow rough | Flex guide {j}"]).translation).length
                             for j in range(1,5)]
            row["max_line_to_guide_error_BU"] = max(center_errors)
            row["tip_delta_BU"] = abs(row["load"])*math.hypot(*flex_amount(3.312))
            row["right_fixed_transform_error_BU"] = ((rd.inverted()@h["hand.R"]).translation-fit_rot["R"].translation).length
            row["left_fixed_start_error_BU"] = ((rd.inverted()@h["hand.L"]).translation-fit_rot["L"].translation).length
            proxy = get["Hanging set | tip departure.001"]
            is_visible = [(not a.hide_render,not a.hide_viewport) for a in proxy.children]
            release_state[t] = {"render":any(a for a,b in is_visible),"viewport":any(b for a,b in is_visible)}
            traj[t] = {**h, "lever":world(get["Minnow rough | Crank at actual axle"]), "knob":n0,
                       "flex_tip":world(get["Minnow rough | Flex guide 4"])}
        data[clip], trajectories[clip] = records,traj
        def support_pair(pair):
            return pair in {f"{p} × {BLANK}" for p in LEFT_PADS} and clip=="Pull"
        overlap[clip] = {pair:{
                "frames_with_crossings":len(hits),
                "first_scene_frame":hits[0][0],"last_scene_frame":hits[-1][0],
                "peak_frame_and_triangle_pairs":max(hits,key=lambda h:h[1]),
                "v4_triangle_pairs":baseline[pair],
                "intended_surfaces":pair in {f"{p} × {CORK}" for p in RIGHT_PADS}
                                 or (pair in {f"{p} × {KNOB_NAME}" for p in LEFT_PADS}
                                     and clip=="Reel") or support_pair(pair),
            } for pair,hits in intersections.items()}
        print(clip,len(records),"samples; overlap pairs",len(overlap[clip]),flush=True)

    seams, velocity = {}, {}
    def vector_speed(a,b,dt):
        return (b.translation-a.translation)/dt
    for clip, trajectory in trajectories.items():
        velocity[clip] = {}
        for n in trajectory[next(iter(trajectory))]:
            t_values = list(trajectory)
            segments = [(t0,t1,trajectory[t0][n],trajectory[t1][n]) for t0,t1 in zip(t_values,t_values[1:])]
            speed = max((vector_speed(a,b,step/FPS).length,t1) for _,t1,a,b in segments)
            angle = max((math.degrees(angular(a.to_quaternion(),b.to_quaternion(),step/FPS).length),t1)
                        for _,t1,a,b in segments)
            velocity[clip][n] = {"peak_BU_s_and_end_frame":speed,"peak_deg_s_and_end_frame":angle}
    trajectory = trajectories["Reel"]
    for f in (117,153,189):
        seams[f] = {}
        for n in trajectory[f]:
            h = 1/128
            def sample(t):
                frame_set(s,t)
                if n in arm_seam_labels:
                    return rig.matrix_world@rig.pose.bones[n].matrix
                ref = {"lever":"Crank at actual axle","knob":"Knob bearing","flex_tip":"Flex guide 4"}[n]
                return world(o[f"Minnow rough | {ref}"])
            a,b,c = (sample(t) for t in (f-h,f,f+h))
            ref = trajectory[81][n]
            v0,v1 = vector_speed(a,b,h/FPS),vector_speed(b,c,h/FPS)
            w0,w1 = angular(a.to_quaternion(),b.to_quaternion(),h/FPS),angular(b.to_quaternion(),c.to_quaternion(),h/FPS)
            seams[f][n] = {
                "cycle_start_position_error_BU":(ref.translation-b.translation).length,
                "cycle_start_angle_error_deg":math.degrees(angular(ref.to_quaternion(),b.to_quaternion(),1).length),
                "delta_linear_velocity_BU_s":(v1-v0).length,
                "delta_angular_velocity_deg_s":math.degrees((w1-w0).length),
                "linear_speed_before_after_BU_s":[v0.length,v1.length],
                "angular_speed_before_after_deg_s":[math.degrees(w.length) for w in (w0,w1)],
            }

    checks["lure_and_drop_only_before_release"] = all(
        flag== (t<RELEASE) for t,row in release_state.items() for flag in row.values()
    )
    reel = data["Reel"]
    pull = {t:r for t,r in data["Pull"].items() if 255<=t<=287}
    checks["right_gauntlet_clear_at_all_samples"] = all(
        r["gauntlet_gap_BU"]>0 and not r["gauntlet_crossings"] for rows in data.values() for r in rows.values()
    )
    checks["sole_floor_clear_at_all_samples"] = all(
        sample["min_height_above_floor_BU"]>=0 for rows in data.values()
        for r in rows.values() for sample in r["soles"].values()
    )
    checks["actual_moving_knob_contact_at_all_samples"] = all(
        r["left_knob"][p]<=0 for r in reel.values() for p in LEFT_PADS
    )
    checks["both_left_pull_pads_touch_actual_blank_during_loaded_hold"] = all(
        r["left_blank"][p]<=0 for t,r in pull.items() if 259<=t<=283 for p in LEFT_PADS
    )
    summary = {
        "right_cork_signed_BU":{clip:{p:stats(rows,lambda r:r["right_cork"][p])
                                      for p in RIGHT_PADS} for clip,rows in data.items()},
        "max_right_rigid_attach_error_BU":{clip:extremum(rows,lambda r:r["right_fixed_transform_error_BU"])
                                          for clip,rows in data.items()},
        "start_left_grip_error_BU":{clip:data[clip][f]["left_fixed_start_error_BU"]
                                   for clip,(f,_) in ranges.items()},
        "right_gauntlet_signed_BU":{clip:stats(rows,lambda r:r["gauntlet_gap_BU"])
                                   for clip,rows in data.items()},
        "right_gauntlet_max_crossing_pairs":{clip:extremum(rows,lambda r:r["gauntlet_crossings"])
                                            for clip,rows in data.items()},
        "left_knob_signed_BU":{p:stats(reel,lambda r:r["left_knob"][p]) for p in LEFT_PADS},
        "left_knob_opposition_deg":stats(reel,lambda r:r["pinch_opposition_deg"]),
        "left_wrist_actual_knob_slip_BU":extremum(reel,lambda r:r["wrist_knob_slip_BU"]),
        "loaded_left_blank_signed_BU":{p:stats(pull,lambda r:r["left_blank"][p]) for p in LEFT_PADS},
        "wrist_deg":{clip:{p:stats(rows,lambda r:r["wrist_deg"][p]) for p in "RL"} for clip,rows in data.items()},
        "soles":{clip:{n:{k:stats(rows,lambda r:r["soles"][n][k])
                         for k in next(iter(rows.values()))["soles"][n]} for n in soles} for clip,rows in data.items()},
        "max_line_to_guide_error_BU":{clip:extremum(rows,lambda r:r["max_line_to_guide_error_BU"])
                                      for clip,rows in data.items()},
        "max_tip_deflection_Blender_units_from_authored_flex":{clip:extremum(rows,lambda r:r["tip_delta_BU"])
                                                             for clip,rows in data.items()},
    }
    gear_overlap = {clip:{pair:v for pair,v in hits.items() if not v["intended_surfaces"]
                          and not v["v4_triangle_pairs"] and pair.split(" × ")[1] in mech}
                    for clip,hits in overlap.items()}
    stills = {
        "reel-worst-index":("pad",summary["left_knob_signed_BU"][LEFT_PADS[0]]["max"]["frame"]),
        "reel-worst-thumb":("pad",summary["left_knob_signed_BU"][LEFT_PADS[1]]["max"]["frame"]),
        "reel-worst-wrist":("pad",summary["wrist_deg"]["Reel"]["L"]["max"]["frame"]),
        "reel-wrist-94-25":("pad",94.25),
        "pull-worst-support":("pull",summary["loaded_left_blank_signed_BU"][LEFT_PADS[0]]["max"]["frame"]),
        "pull-peak-load":("pull",summary["max_tip_deflection_Blender_units_from_authored_flex"]["Pull"]["frame"]),
        "cast-right-grip-at-release":("under",RELEASE),
        "cast-max-right-adjustment":("full",json.loads((REVIEW/"source-check.json").read_text())
                                     ["max_right_wrist_target_adjustment_BU"]["Cast"]["action_frame"]),
        "cast-grounded-heel-lift":("full",36),
    }
    for clip, hits in gear_overlap.items():
        if hits:
            f,_ = max((k["peak_frame_and_triangle_pairs"] for k in hits.values()),key=lambda p:p[1])
            stills[clip.lower()+"-largest-equipment-overlap"] = ({"Reel":"pad","Pull":"pull","Cast":"full"}[clip],f)
    result = {
        "candidate_sha256":hashlib.sha256(OUTPUT.read_bytes()).hexdigest(),
        "fps":FPS, "scene_ranges_inclusive":ranges, "sample_step_frames":step,
        "samples_including_endpoints":{clip:len(rows) for clip,rows in data.items()},
        "tests":checks, "release_frame":RELEASE,
        "release_edge":{t:release_state[t] for t in (30,30.75,31,31.25,61,81,225,245,303)},
        "summary":summary,"seam_finite_difference_step_frames":1/128, "seams":seams,"velocities":velocity,
        "overlap_checked_pair_count":len(checked), "overlap_pairs":overlap,
        "still_frames":stills, "samples":data,
    }
    (REVIEW/"measurements.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({"checks":checks,"summary":{k:v for k,v in summary.items() if k!="soles"},
                      "new_equipment_overlaps":gear_overlap,"stills":stills},indent=2))


if __name__=="__main__":
    main()
