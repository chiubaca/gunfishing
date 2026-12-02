"""Compare reopened Cast and protected takes in evaluated Blender space."""
import gzip
import hashlib
import argparse
import json
import math
import sys
from collections import defaultdict
from itertools import combinations
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
A = HERE.parents[1]
sys.path[:0] = [str(A / p) for p in (
    "review/cast-arm-diagnosis", "review/rough-pull-sleeve-pressure", "source/rough-cast-arms-v2",
)]
from evaluate import (DIGITS, GEAR, H, OBLIQUE, PARTS, SCENE, TORSO, W, Surface, angle, project,
                      projection, ring_stats, set_frame, selected_scene)
from build_rough import CONTROLS, OFFSET
from build_cast import ARM_L, ARM_R, FIRST, LAST, SUBDIV
from measure_pressure import scope as protected_scope, Geo, action_hash, witness, inside, prior
from measure_rough import CORK, GAUNTLET, RIGHT_PADS, SOLES

BASE = A / "source/rough-pull-sleeve-pressure/pull-sleeve-pressure-study.blend"
V1 = A / "source/rough-v1/angler-minnow-rough-v1.blend"
BASE_SHA = "815f2e4c7fa07bca14bb5fea0f34ac54a20d50eb8988559ffd9558fcd0f0b11e"
V1_SHA = "093110226fe2cf658678428ccb2d597c6d6d3a2e4097eeeed8b63720d88af4e4"
RIG = "Angler | skeleton"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def open_scene(p):
    bpy.ops.wm.open_mainfile(filepath=str(p), load_ui=False)
    return selected_scene(SCENE)


def frame_range(start, end):
    return [i / 4 for i in range(round(start * 4), round(end * 4)+1)]


def coordinates(ev, world=False):
    m = ev.to_mesh()
    if m is None:
        return np.empty((0, 3), dtype=np.float32)
    try:
        a = np.empty(len(m.vertices)*3, dtype=np.float32)
        m.vertices.foreach_get("co", a)
        a.shape = (-1, 3)
        if world:
            mat = np.array(ev.matrix_world, dtype=np.float64)
            a = a @ mat[:3, :3].T + mat[:3, 3]
        return a
    finally:
        ev.to_mesh_clear()


def evaluated_digest(s, frames, original_cast=False):
    result = {}
    objs = sorted(s.objects, key=lambda o: o.name)
    for f in frames:
        set_frame(s, f)
        dg = bpy.context.evaluated_depsgraph_get()
        rig = s.objects[RIG].evaluated_get(dg)
        h = hashlib.sha256()

        def add(v):
            h.update(np.array(v, dtype=np.float32).tobytes())

        for b in rig.pose.bones:
            add(b.matrix)
        for n in sorted(rig.keys()):
            if isinstance(rig[n], (float, int)):
                if original_cast and n not in CONTROLS:
                    assert (n == "Minnow Reel v3 left grip" or n.startswith("Minnow Pull | ")) and rig[n] == 0
                    continue
                add([rig[n]])
        for ob in objs:
            ev = ob.evaluated_get(dg)
            h.update(ob.name.encode())
            add(ev.matrix_world)
            add([ev.hide_render, ev.hide_viewport])
            if ob.type == "CAMERA":
                add([ev.data.ortho_scale, ev.data.lens, ev.data.shift_x, ev.data.shift_y])
            if ob.type in ("MESH", "CURVE"):
                h.update(coordinates(ev).tobytes())
            if ob.type == "MESH" and ob.data.shape_keys:
                blocks = ob.data.shape_keys.evaluated_get(dg).key_blocks
                if not original_cast:
                    add([k.value for k in blocks])
                else:
                    assert not any(k.value for k in blocks if k.name.startswith("Pull pressure"))
        result[f] = h.hexdigest()
    return result


def combined(data):
    return hashlib.sha256("".join(data.values()).encode()).hexdigest()


def preflight():
    assert sha(BASE) == BASE_SHA and sha(V1) == V1_SHA
    fs = frame_range(1, 61)
    v1 = evaluated_digest(open_scene(V1), fs, original_cast=True)
    base = evaluated_digest(open_scene(BASE), fs, original_cast=True)
    diffs = [f for f in fs if base[f] != v1[f]]
    assert not diffs, f"Cast pressure study unexpectedly differs from rough v1: {diffs}"
    return {"CastQuarterSamples": len(fs), "rough_v1": combined(v1), "approved_base": combined(base)}


def keydata(p, mask=None):
    return [tuple(p.co), tuple(p.handle_left) if mask != "left" else None,
            tuple(p.handle_right) if mask != "right" else None,
            p.handle_left_type, p.handle_right_type, p.interpolation, p.easing,
            p.amplitude, p.back, p.period]


def channels(rig):
    s = rig.animation_data.nla_tracks[0].strips["Cast"]
    return {(f.data_path, f.array_index): (f.extrapolation, f.mute,
            [keydata(p) for p in f.keyframe_points],
            [keydata(p, "right" if p.co.x == FIRST else "left" if p.co.x == LAST else None)
             for p in f.keyframe_points if p.co.x <= FIRST or p.co.x >= LAST])
            for f in s.action.layers[0].strips[0].channelbag(s.action_slot).fcurves}


def compare_channels(old, new):
    edit = {f'pose.bones["{n}"].rotation_quaternion' for n in (*ARM_L, *ARM_R)}
    added = sorted(new.keys() - old.keys())
    changed = sorted(k for k in old if old[k] != new[k])
    assert all(k[0] in edit and old[k][3] == new[k][3] and old[k][:2] == new[k][:2] for k in changed)
    assert set(k[0] for k in added+changed) == edit
    assert len(added) == 4 and len(changed) == 24
    for path in added:
        ex, mute, ks, _ = new[path]
        assert ex == "CONSTANT" and not mute and ks[0][0][0] == FIRST and ks[-1][0][0] == LAST
    return {"added": added, "changed": changed}


def mesh_surface(s, name, dg):
    return Surface(s.objects[name], dg)


def min_signed(a, b):
    """Sample vertices plus triangle centers and 3 edge midpoints (not a continuous bound)."""
    tri = a.points[a.tris]
    p = np.concatenate([a.points, tri.mean(axis=1), (tri+np.roll(tri, 1, axis=1)).reshape(-1, 3)/2])
    return float(b.signed_nearest(p).min())


def contacts(s, dg, limbs, exposure=False):
    # All visible non-limb mesh/curve obstacles, including the deflected blank,
    # all guides, lines, the face/cap, and wardrobe details and belt accessories.
    other = [o for o in s.objects if o.type in ("MESH", "CURVE") and o.name not in limbs
             and o.name != "Rough | ground registration" and not o.evaluated_get(dg).hide_render]
    geo = {o.name: Geo(o.evaluated_get(dg)) for o in other}
    geo.update({n: Geo(s.objects[n].evaluated_get(dg)) for n in limbs})
    aabb = {n: g for n, g in geo.items() if len(g.tris)}
    for g in aabb.values():
        g.world()
    pairs = {}
    exposure_log = {}
    for a, b in [(a, b.name) for a in limbs for b in other] + list(combinations(limbs, 2)):
        if a in aabb and b in aabb and (ov := aabb[a].overlap(aabb[b])):
            pair = " × ".join((a, b))
            pairs[pair] = len(ov)
            if exposure and a.startswith("Arm •") and b in TORSO.values():
                sleeve = aabb[PARTS["sleeve"] + (".001" if a.endswith(".001") else "")]
                g,t = aabb[a],aabb[b]
                vert_g, vert_t = g.points(), t.points()
                points = [p for i,j in ov for p in witness(
                    [vert_g[k] for k in g.tris[i]], [vert_t[k] for k in t.tris[j]])]
                outside = [p for p in points if not inside(p,sleeve.tree())]
                if outside:
                    cam = s.objects[OBLIQUE].evaluated_get(dg)
                    v = cam.matrix_world.to_quaternion() @ Vector((0,0,1))
                    count = 0
                    for p in outside:
                        x,y,z = project(s,cam,p)
                        dist = z-cam.data.clip_start
                        if not (0<=x<W and 0<=y<H and dist>1e-4):
                            continue
                        origin = p+v*dist
                        if not any(k.tree().ray_cast(origin,-v,dist-1e-4)[0] is not None
                                   for k in aabb.values()):
                            count += 1
                    exposure_log[pair] = {"outside_sleeve":len(outside), "unobscured_in_gameplay":count}
    return (pairs,exposure_log) if exposure else pairs


def collect(s, scratch, role):
    rig = s.objects[RIG]
    game = s.objects[OBLIQUE]
    objects = {f"{k}_{side}": s.objects[n + (".001" if side=="L" else "")]
               for side in "RL" for k, n in (list(PARTS.items()) + [(n, n) for n in DIGITS])}
    objects.update({k: s.objects[n] for k, n in (TORSO | GEAR).items()})
    limbs = [o.name for k, o in objects.items() if k.endswith(("_R", "_L")) and k not in TORSO]
    tracked = sorted(set(limbs) | set(SOLES) | {o.name for o in s.objects[OFFSET].children_recursive}
                     | {OFFSET, "Rod | grip socket", "Line | static drop.001"})
    protected_meshes = set(tracked) - set(limbs)
    protected_meshes |= {objects[f"{n}_R"].name for n in ("palm", *DIGITS)}
    s.render.resolution_x, s.render.resolution_y = W, H
    s.camera = game
    set_frame(s, 1)
    rig.data.pose_position = "REST"
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    rest = {k:Surface(o, dg).rings() for k,o in objects.items()
            if k.rsplit("_", 1)[0] in PARTS}
    rig.data.pose_position = "POSE"
    bpy.context.view_layer.update()
    rows, visibility, motion = {}, {}, {}
    # Cast-wide equipment/feet comparisons, with detailed collisions in the
    # modified window plus its pre-release and post-blend edges.
    for f in frame_range(1, 61):
        set_frame(s, f)
        dg = bpy.context.evaluated_depsgraph_get()
        r = rig.evaluated_get(dg)
        obs = {n: s.objects[n].evaluated_get(dg) for n in tracked}
        state = motion[f] = {
            "world": {k: np.array(o.matrix_world, dtype=np.float64) for k,o in obs.items()
                      if k in protected_meshes},
            "meshes": {k: coordinates(o, world=True) for k,o in obs.items()
                       if (k in protected_meshes or 30.75 <= f <= 53) and o.type in ("MESH","CURVE")},
            "bones": {b.name: np.array(r.matrix_world@b.matrix, dtype=np.float64) for b in r.pose.bones},
            "visibility": {k: bool(o.hide_render) for k, o in obs.items()},
            "controls": {n: r[n] for n in CONTROLS},
        }
        if not 30.75 <= f <= 53:
            continue
        surfaces = {k: Surface(o, dg) for k,o in objects.items()}
        pairs, exposed = contacts(s, dg, limbs, exposure=True)
        row = rows[f] = {"pairs": pairs, "skin_wardrobe_witnesses": exposed}
        for side in "RL":
            names = [f"{n}.{side}" for n in ("upper_arm","forearm","hand")]
            b = [r.pose.bones[n] for n in names]
            heads = [r.matrix_world@u.head for u in b]
            tails = [r.matrix_world@u.tail for u in b]
            p = np.array([project(s, game, h) for h in heads])
            a = surfaces["arm_"+side]
            sl = surfaces["sleeve_"+side]
            cu = surfaces["cuff_"+side]
            palm = surfaces["palm_"+side]
            sr, ar, cr, pr = (g.rings() for g in (sl,a,cu,palm))
            row[side] = dict(
                joint_px=p.tolist(),
                projected_bend_deg=angle(p[1,:2]-p[0,:2],p[2,:2]-p[1,:2]),
                bend_deg=math.degrees((heads[1]-heads[0]).angle(heads[2]-heads[1])),
                length_error_BU=max(abs((y-x).length-u.bone.length) for x,y,u in zip(heads,tails,b)),
                gaps_BU=[(tails[i]-heads[i+1]).length for i in range(2)],
                span_r3_BU=ring_stats(ar,rest["arm_"+side])["opposite_vertex_span_min_median_max_BU"][3],
                edges_r2_r3_ratio=ring_stats(ar,rest["arm_"+side])["neighbor_edge_ratio_to_bind_min_median_max"][2],
                join_center_signed_BU=[float(target.signed_nearest(np.array([rr.mean(axis=0)]))[0])
                                       for rr,target in ((sr[-1],a),(cr[0],a),(cr[-1],palm))],
                join_pairs=[sl.crossings(a),cu.crossings(a),cu.crossings(palm)],
            )
        row["right_pad_cork_signed_sample_BU"] = {
            name: min_signed(mesh_surface(s, name, dg), surfaces["cork"]) for name in RIGHT_PADS}
        cu, co = surfaces["cuff_R"], surfaces["cork"]
        assert not cu.crossings(co), (role,f,"right gauntlet/cork")
        row["right_gauntlet_cork_gap_BU"] = prior.gap(cu.points,cu.tris,cu.bvh,co.points,co.tris,co.bvh)
        row["left_shirt_sample_BU"] = {k: min_signed(surfaces[k+"_L"], surfaces["shirt"])
                                       for k in ("cuff", "palm")}
        if f % 1 == 0:
            v = visibility[f] = projection(s, game, objects, scratch, f, f)
            owner = np.load(scratch/"matched-owner.npy")
            v["visible_L_join_pixel_edges"] = []
            for a,b in ((8,9),(9,10),(10,11)):
                x,y = owner==a,owner==b
                v["visible_L_join_pixel_edges"].append(int(
                    (x[1:] & y[:-1]).sum() + (y[1:] & x[:-1]).sum() +
                    (x[:,1:] & y[:,:-1]).sum() + (y[:,1:] & x[:,:-1]).sum()))
            if f == 42:
                (scratch / "matched-owner.npy").rename(scratch / f"{role}-owner-f42.npy")
            else:
                (scratch / "matched-owner.npy").unlink()
    return rows, visibility, motion


def max_vertex_delta(a,b):
    if not len(a):
        return 0.0
    return float(np.linalg.norm(b-a, axis=-1).max())


def compare_motion(base, cand):
    peaks = {}
    def keep(k, value, f, subject):
        if k not in peaks or value > peaks[k]["value"]:
            peaks[k] = dict(value=value, frame=f, object=subject)
    for f, x in base.items():
        y = cand[f]
        assert x["visibility"] == y["visibility"] and x["controls"] == y["controls"], f
        for n, m in x["bones"].items():
            new = y["bones"][n]
            digit = n.startswith(("digit", "thumb"))
            if n not in (*ARM_R,*ARM_L) and not digit:
                assert np.array_equal(m,new), (f,n,"protected bones")
            if n == "hand.R" or (n.endswith(".R") and digit):
                keep("right_hand_and_digits_translation_BU", float(np.linalg.norm(new[:3,3]-m[:3,3])), f, n)
                # Rotation from a stable axis-chord rather than a near-1 acos.
                keep("right_hand_and_digits_axis_angle_deg", math.degrees(
                    2*math.asin(np.linalg.norm(new[:3,:3]-m[:3,:3],axis=0).max()/2)), f, n)
        for n, a in x["meshes"].items():
            d = max_vertex_delta(a,y["meshes"][n])
            if n in SOLES:
                keep("outsole_max_delta_BU", d, f, n)
                assert d == 0, (n,f)
            elif n in x["world"]:
                keep("rod_socket_and_digit_meshes_BU", d, f, n)
            else:
                keep("edited_mesh_world_delta_BU", d, f, n)
        for n, m in x["world"].items():
            keep("held_equipment_origin_BU", float(np.linalg.norm(y["world"][n][:3,3]-m[:3,3])), f, n)
    for k in ("right_hand_and_digits_translation_BU","rod_socket_and_digit_meshes_BU","held_equipment_origin_BU"):
        assert peaks[k]["value"] < 5e-5, (k,peaks[k])
    assert peaks["right_hand_and_digits_axis_angle_deg"]["value"] < .002
    soles = {n: {"minimum_Z_BU": float(min(x["meshes"][n][:,2].min() for x in base.values())),
                 "baseline_and_candidate_exact_at_all_samples": True} for n in SOLES}
    # Identical vertices entail identical toe-anchor drift. Report stock drift
    # for the f1 foremost grounded point on each outsole.
    for n in SOLES:
        p = base[1.]["meshes"][n]
        grounded = np.flatnonzero(p[:,2] < p[:,2].min()+.0002)
        ix = grounded[np.argmin(p[grounded,1])]
        soles[n]["foremost_ready_toe_drift_BU"] = float(max(
            np.linalg.norm(x["meshes"][n][ix]-p[ix]) for x in base.values()))
        soles[n]["minimum_floor_gap_BU"] = soles[n]["minimum_Z_BU"]-.002
    return peaks, soles


def compare_pairs(base, cand):
    p = defaultdict(lambda: dict(base_peak=[0,None], candidate_peak=[0,None],
                                candidate_only=[], baseline_only=[], increased=[]))
    for f, x in base.items():
        a, b = x["pairs"], cand[f]["pairs"]
        for k in a.keys()|b.keys():
            r = p[k]
            for name, val in (("base_peak", a.get(k,0)), ("candidate_peak", b.get(k,0))):
                if val > r[name][0]:
                    r[name] = [val,f]
            if k not in a:
                r["candidate_only"].append(f)
            if k not in b:
                r["baseline_only"].append(f)
            if b.get(k,0) > a.get(k,0):
                r["increased"].append(f)
    return dict(sorted(p.items()))


def endpoint_steps(base,cand):
    stats = {}
    for f in (FIRST,LAST):
        direction = 1 if f==FIRST else -1
        t = f+direction*.25
        stats[f] = {n:[float(np.linalg.norm(tr[t]["bones"][n][:3,3]-tr[f]["bones"][n][:3,3]))
                       for tr in (base,cand)] for n in (*ARM_R,*ARM_L)}
    return stats


def compare_off_grid(candidate, subdivisions=SUBDIV):
    # Midpoints of the actual knot grid, including first and last intervals.
    grid = 2*subdivisions
    frames = [f/grid for f in range(FIRST*grid+1,LAST*grid,2)]
    samples, extrema = [], [[0.,None],[0.,None]]
    for path in (BASE,candidate):
        s = open_scene(path)
        data = []
        for f in frames:
            set_frame(s,f)
            dg = bpy.context.evaluated_depsgraph_get()
            r = s.objects[RIG].evaluated_get(dg)
            h = np.array(r.matrix_world @ r.pose.bones["hand.R"].matrix,dtype=np.float64)
            p = coordinates(s.objects["Blank | bowed taper.001"].evaluated_get(dg),world=True)
            data.append((h,p))
        samples.append(data)
    for f, ((h,p),(hh,pp)) in zip(frames,zip(*samples)):
        extrema[0] = max(extrema[0],[float(np.linalg.norm(hh[:3,3]-h[:3,3])),f])
        extrema[1] = max(extrema[1],[max_vertex_delta(p,pp),f])
    return dict(samples=len(frames), subdivisions=subdivisions, limit_BU=5e-5,
                passed=max(v[0] for v in extrema)<5e-5,
                max_right_hand_origin_delta_BU_frame=extrema[0], max_blank_vertex_delta_BU_frame=extrema[1])


def exposure_regression(before,after):
    return {f:{k:v for k,v in pairs.items() if k not in before.get(f,{})}
            for f,pairs in after.items() if any(k not in before.get(f,{}) for k in pairs)}


def full(candidate, scratch, pre):
    checks = {}
    files = (BASE, candidate)
    hashes = {str(p.name): sha(p) for p in files}
    take_frames = {"Cast exterior including anchors": [f for f in frame_range(1,61) if f <= FIRST or f >= LAST],
                   "Reel": frame_range(81,225), "Pull including pressure keys": frame_range(245,303)}
    results = []
    for role,path in zip(("before","after"), files):
        s = open_scene(path)
        static = protected_scope(s)
        # This previous scope helper covers approved fabric separately:
        # include all shape geometry, including the locally approved ones.
        static.pop("original actions including Pull")
        static.pop("all_non_Pull_actions", None)
        static["all actions except Cast"] = {
            a.name: action_hash(a) for a in bpy.data.actions if a.name!="Cast"}
        static["all shape rest geometry"] = hashlib.sha256(repr([
            (o.name, [(k.name,k.relative_key.name,k.mute,[tuple(v.co) for v in k.data])
                      for k in o.data.shape_keys.key_blocks])
            for o in sorted(s.objects,key=lambda o:o.name) if o.type=="MESH" and o.data.shape_keys
        ]).encode()).hexdigest()
        ch = channels(s.objects[RIG])
        takes = {n: evaluated_digest(s,fs) for n,fs in take_frames.items()}
        rows, vis, motion = collect(s,scratch,role)
        results.append((static,ch,takes,rows,vis,motion))
    (s0,c0,t0,b,bvis,bmotion),(s1,c1,t1,c,cvis,cmotion) = results
    assert s0 == s1, [k for k in s0 if s0[k] != s1[k]]
    changes = compare_channels(c0,c1)
    for n,fs in take_frames.items():
        assert t0[n] == t1[n], (n,[f for f in fs if t0[n][f] != t1[n][f]])
        checks[n] = dict(samples=len(fs), exact=True, evaluated_hash=combined(t0[n]))
    peaks,soles = compare_motion(bmotion,cmotion)
    release = {f: {"rig_flag": cmotion[f]["controls"]["Local lure visible"], "hidden": {
        n:x for n,x in cmotion[f]["visibility"].items() if n.startswith(("Line","Lure"))}}
        for f in (30.75,31.)}
    assert release[30.75]["rig_flag"] == 1 and release[31.]["rig_flag"] == 0
    comparison = dict(preflight=pre, file_sha256=hashes, channels=changes, exact=checks,
                      static=s1, release=release, extrema=peaks, soles=soles,
                      endpoint_steps=endpoint_steps(bmotion,cmotion), pairs=compare_pairs(b,c))
    for role, data, vis in (("before",b,bvis),("after",c,cvis)):
        comparison[role] = dict(
            max_end_gap_BU=max(max(r[s]["gaps_BU"]) for r in data.values() for s in "RL"),
            max_limb_length_error_BU=max(r[s]["length_error_BU"] for r in data.values() for s in "RL"),
            worst_cap_center_signed_BU={s:[max(r[s]["join_center_signed_BU"][j] for r in data.values())
                                          for j in range(3)] for s in "RL"},
            cap_join_zero_crossings={s:[f for f,r in data.items() if 0 in r[s]["join_pairs"]] for s in "RL"},
            min_gauntlet_cork_gap_BU=min(
                [r["right_gauntlet_cork_gap_BU"],f] for f,r in data.items()),
            max_pad_cork_signed_sample_BU={n:max(r["right_pad_cork_signed_sample_BU"][n] for r in data.values())
                                          for n in RIGHT_PADS},
            unobscured_skin_cloth_samples={f:{k:v["unobscured_in_gameplay"]
                                              for k,v in r["skin_wardrobe_witnesses"].items()
                                              if v["unobscured_in_gameplay"]}
                                            for f,r in data.items()
                                            if any(v["unobscured_in_gameplay"] for v in r["skin_wardrobe_witnesses"].values())},
            detail={f: {"geometry": data[f], "visibility": vis[f]} for f in (36,41,42,43,48)},
        )
    for p in files:
        assert sha(p) == hashes[p.name]
    comparison["off_grid"] = compare_off_grid(candidate)
    comparison["hood_or_torso_exposure_regression"] = exposure_regression(
        comparison["before"]["unobscured_skin_cloth_samples"],
        comparison["after"]["unobscured_skin_cloth_samples"])
    (scratch/"audit.json").write_text(json.dumps(comparison,ensure_ascii=False,indent=2)+"\n")
    (scratch/"quarter-frames.json.gz").write_bytes(gzip.compress(json.dumps(
        {"before": b, "after": c, "visibility_before":bvis, "visibility_after":cvis},
        ensure_ascii=False,separators=(",",":")).encode(),mtime=0))
    print("Protected scope, Cast exterior, Reel, Pull, hand, digit and rod trajectory checks pass.", flush=True)
    if not comparison["off_grid"]["passed"] or comparison["hood_or_torso_exposure_regression"]:
        raise ValueError("Blocked: between-key rod path and/or new shoulder exposure. Audit written.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", type=Path)
    parser.add_argument("--scratch", type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    pre = preflight()
    print(json.dumps(pre, indent=2), flush=True)
    if args.candidate:
        args.scratch.mkdir(parents=True, exist_ok=True)
        full(args.candidate.resolve(), args.scratch, pre)
