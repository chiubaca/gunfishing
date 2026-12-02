"""Measure reopened .blends; no asset writes except the designated review JSON."""
from array import array
from collections import defaultdict
from itertools import combinations, product
import hashlib
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector as V

sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build_reel import BASE, BASE_SHA, FIT, HERE, OFFSET, OUTPUT, RIG, SCENE, digest
from build_rough import CAST, CONTROLS, PULL, REEL, flex_amount, selected_scene, surface, world
from measure_rough import SOLES, angular, mat, signature, stats, tree
from render_rough import frame_set

REVIEW = HERE.parents[1] / "review/rough-reel-v2"
DT = .25


def hash_value(v):
    return hashlib.sha256(repr(v).encode()).hexdigest()


def object_contract(scene):
    rows = {}
    for o in sorted(scene.objects,key=lambda x:x.name):
        ds = []
        for owner in (o,o.data,getattr(o.data,"shape_keys",None)):
            for f in (owner.animation_data.drivers if getattr(owner,"animation_data",None) else ()):
                d = f.driver
                ds.append((owner.name,f.data_path,f.array_index,d.type,d.expression,tuple(
                    (v.name,v.type,tuple((t.id.name if t.id else None,t.data_path,t.bone_target)
                                    for t in v.targets)) for v in d.variables)))
        rows[o.name] = (o.type,o.data.name if o.data else None,
                        o.parent.name if o.parent else None,o.parent_type,o.parent_bone,
                        mat(o.matrix_parent_inverse),ds)
    return rows


def action_hash(a):
    rows = []
    for lay in a.layers:
        for st in lay.strips:
            for b in st.channelbags:
                for f in b.fcurves:
                    keys = [(tuple(k.co),tuple(k.handle_left),tuple(k.handle_right),
                             k.interpolation,k.easing,k.handle_left_type,k.handle_right_type,k.type)
                            for k in f.keyframe_points]
                    rows.append((lay.name,b.slot.identifier,f.data_path,f.array_index,f.extrapolation,
                                 f.mute,f.group.name if f.group else None,keys,
                                 tuple(m.type for m in f.modifiers)))
    return hash_value((a.name,tuple(a.frame_range),a.use_frame_range,a.use_cyclic,rows))


def eval_hash(s, rig, bounds):
    h = hashlib.sha256()
    names = sorted(o.name for o in s.objects)
    for i in range(1+round((bounds[1]-bounds[0])/DT)):
        frame_set(s,bounds[0]+i*DT)
        deps = bpy.context.evaluated_depsgraph_get()
        h.update(array("f",(float(rig.evaluated_get(deps)[n]) for n in CONTROLS)).tobytes())
        for b in rig.evaluated_get(deps).pose.bones:
            h.update(array("f",(v for row in b.matrix for v in row)).tobytes())
        for n in names:
            if n=="Rough | ground registration":
                continue
            ev = s.objects[n].evaluated_get(deps)
            h.update(array("f",(v for row in ev.matrix_world for v in row)).tobytes())
            h.update(bytes((ev.hide_render,ev.hide_viewport)))
            if ev.type in ("MESH","CURVE"):
                m = ev.to_mesh()
                if m is not None:
                    data = array("f",[0])*(3*len(m.vertices))
                    m.vertices.foreach_get("co",data)
                    h.update(data.tobytes())
                    ev.to_mesh_clear()
    return {"step_frames":DT,"sample_count":i+1,"sha256":h.hexdigest()}


def sampled_distance(a,b,geo,bvhs):
    """Unsigned bidirectional sample distance; not exact triangle separation."""
    def points(g):
        v,t = g
        yield from v
        for i,j,k in t:
            yield (v[i]+v[j]+v[k])/3
    return min(bvhs[y].find_nearest(p)[3] for x,y in ((a,b),(b,a)) for p in points(geo[x]))


def scan(path):
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False)
    s = selected_scene(SCENE)
    o = s.objects
    rig, rod = o[RIG],o[OFFSET]
    track = rig.animation_data.nla_tracks[0]
    rigsig = signature(s,o,rig,rod)
    contract = {
        "scene_objects_and_driver_wiring_sha256":hash_value(object_contract(s)),
        "rest_socket_offset_mesh_shape_weights_uv_names_material_slots_sha256":hash_value(rigsig),
        "actions":{a.name:action_hash(a) for a in sorted(bpy.data.actions,key=lambda a:a.name)},
        "strips":{st.name:{k:getattr(st,k) for k in ("frame_start","frame_end","action_frame_start",
                   "action_frame_end","repeat","blend_type","extrapolation","scale","use_reverse",
                   "influence","mute","use_animated_time")} for st in track.strips},
        "fps":s.render.fps/s.render.fps_base,
        "preview":[s.frame_preview_start,s.frame_preview_end],
        "clips":{n:eval_hash(s,rig,b) for n,b in (("Cast",CAST),("Pull",PULL))},
    }
    # Broad snapshot intersections, including garment/boot/retained gear and
    # all rod meshes. Flag changes against motion v1, not against a neutral T-pose.
    rod_children = set(rod.children_recursive)
    actor = sorted(a.name for a in rig.children_recursive if a.type=="MESH" and a not in rod_children)
    hidden = set(o["Hanging set | tip departure.001"].children_recursive)
    mech = sorted(a.name for a in rod_children-hidden if a.type=="MESH")
    vest = [n for n in actor if n.startswith(("Vest","Shirt","Torso","Strap","Scarf","Collar","Belt"))]
    cuff = "Glove • squared gauntlet.001"
    groups = {
        "left_cuff_vs_vest_zip_and_torso":list(product((cuff,),vest)),
        "left_cuff_vs_zip_pull":[(cuff,"Shirt • zip pull")],
        "left_cuff_vs_vest_leaves":list(product((cuff,),("Vest • left leaf","Vest • right leaf"))),
        "left_forearm_mesh_vs_vest_zip_and_torso":list(product(("Arm • bending loops.001",),vest)),
        "rod_meshes_vs_vest_zip_and_torso":list(product(mech,vest)),
    }
    measured = set(actor+mech)
    pairs = sorted(set(tuple(sorted(p)) for p in product(actor,mech)) | set(combinations(actor,2)))
    rel = defaultdict(list)
    gaps = defaultdict(list)
    rows = {}
    sole0 = {}
    for i in range(145):
        f = REEL[0]+i*DT
        frame_set(s,f)
        geo = {n:surface(o[n]) for n in sorted(measured)}
        bvhs = {n:tree(g) for n,g in geo.items()}
        bounds = {n:([min(v[i] for v in vs) for i in range(3)],
                     [max(v[i] for v in vs) for i in range(3)]) for n,(vs,_) in geo.items()}
        def aabb_distance(a,b):
            lo,hi = bounds[a]
            lo2,hi2 = bounds[b]
            return sum(max(0,lo[j]-hi2[j],lo2[j]-hi[j])**2 for j in range(3))**.5
        hits = {}
        for a,b in pairs:
            if aabb_distance(a,b)==0:
                num = len(bvhs[a].overlap(bvhs[b]))
                if num:
                    rel[a,b].append([f,num])
                    hits[a,b] = num
        for label, ps in groups.items():
            depth = [(hits.get(tuple(sorted((a,b))),0),a,b) for a,b in ps]
            p,a,b = max(depth)
            if p:
                gaps[label].append({"frame":f,"surface_gap_BU":0.,"triangle_pairs":p,"pair":[a,b]})
                continue
            lo,a,b = math.inf,None,None
            for x,y in sorted(ps,key=lambda p:aabb_distance(*p)):
                if aabb_distance(x,y)>lo:
                    break
                d = sampled_distance(x,y,geo,bvhs)
                if d<lo:
                    lo,a,b = d,x,y
            gaps[label].append({"frame":f,"surface_gap_BU":lo,"triangle_pairs":0,"pair":[a,b]})
        b = rig.pose.bones
        rw = world(rod)
        tip = world(o["Minnow rough | Flex guide 4"]).translation
        soles = {k:geo[n][0] for k,n in zip("RL",SOLES)}
        for k, vs in soles.items():
            sole0.setdefault(k,vs)
        rows[f] = {
            **{f"wrist_{k}_deg":math.degrees(b["forearm."+k].y_axis.angle(b["hand."+k].y_axis))
               for k in "LR"},
            **{f"elbow_{k}_bend_deg":math.degrees(b["upper_arm."+k].y_axis.angle(b["forearm."+k].y_axis))
               for k in "LR"},
            **{f"knee_{k}_bend_deg":math.degrees(b["thigh."+k].y_axis.angle(b["shin."+k].y_axis))
               for k in "LR"},
            **{f"sole_{k}_gap_BU":min(v.z for v in vs)-.002 for k,vs in soles.items()},
            **{f"sole_{k}_drift_BU":max((v-u).length for v,u in zip(vs,sole0[k])) for k,vs in soles.items()},
            "foot_lateral_BU":b["foot.L"].head.x-b["foot.R"].head.x,
            "foot_stagger_BU":b["foot.R"].head.y-b["foot.L"].head.y,
            "hips_xyz_BU":tuple(b["hips"].head),
            "right_wrist_xyz_BU":tuple(b["hand.R"].head),
            "left_wrist_xyz_BU":tuple(b["hand.L"].head),
            "left_elbow_xyz_BU":tuple(b["forearm.L"].head),
            "right_wrist_minus_chest_y_BU":b["hand.R"].head.y-b["chest"].head.y,
            "rod_axis_unit_xyz":tuple(rw.to_quaternion()@V((0,0,1))),
            "tip_guide_xyz_BU":tuple(tip),
            "load_tip_delta_BU":abs(float(rig["Blank load"]))*math.hypot(*flex_amount(3.312)),
        }
    def compress(items):
        blocks = []
        for f,n in items:
            if not blocks or f-blocks[-1][1]>DT:
                blocks.append([f,f])
            else:
                blocks[-1][1] = f
        return {"sample_count":len(items),"hit_scene_frame_ranges_first_cycle":blocks,
                "peak_frame_and_triangle_pairs":max(items,key=lambda x:x[1])}
    seams = {}
    names = ("hips","chest","head","upper_arm.L","forearm.L","hand.L","forearm.R","hand.R","foot.R","foot.L")
    def at(t):
        frame_set(s,t)
        return {n:rig.matrix_world@rig.pose.bones[n].matrix for n in names} | {
            n:world(o[n]) for n in ("Minnow rough | Crank at actual axle","Minnow rough | Knob bearing",OFFSET)}
    for l,r in ((117,117),(153,153),(189,189),(225,81)):
        h = .025
        a,b,c,d = [at(t) for t in (l-2*h,l-h,r+h,r+2*h)]
        l0,r0 = at(l),at(r)
        incoming,outgoing = at(l-1),at(r)
        after = at(r+1)
        seams[f"{l}->{r}"] = {}
        for n in a:
            av,bv,cv,dv = (m[n].translation for m in (a,b,c,d))
            wa,wb = (angular(m[n].to_quaternion(),q[n].to_quaternion(),h/24)
                     for m,q in ((a,b),(c,d)))
            seams[f"{l}->{r}"][n] = {
                "endpoint_position_BU":(l0[n].translation-r0[n].translation).length,
                "endpoint_angle_deg":math.degrees(angular(l0[n].to_quaternion(),r0[n].to_quaternion(),1).length),
                "extrapolated_boundary_jump_BU":(2*bv-av-2*cv+dv).length,
                "delta_velocity_BU_s":((bv-av)-(dv-cv)).length*24/h,
                "delta_angular_velocity_deg_s":math.degrees((wb-wa).length),
                "adjacent_encoded_frame_displacements_BU":[(incoming[n].translation-outgoing[n].translation).length,
                    (after[n].translation-outgoing[n].translation).length],
            }
    scalar = {k:stats(rows,lambda r:r[k]) for k,v in rows[REEL[0]].items() if isinstance(v,(float,int))}
    scalar.update({k:[stats(rows,lambda r:r[k][j]) for j in range(3)]
                   for k,v in rows[REEL[0]].items() if isinstance(v,tuple)})
    return {"source_sha256":digest(path),"contracts":contract,**scalar,"seams":seams,
            "clearance":{k:{"closest":min(v,key=lambda x:(x["surface_gap_BU"],-x["triangle_pairs"])),
                            "per_frame":v} for k,v in gaps.items()},
            "overlap_actor_mesh_count":len(actor),"overlap_equipment_mesh_count":len(mech),
            "overlap_pair_count":len(pairs),"overlap_pairs":{" × ".join(k):compress(v) for k,v in rel.items()},
            "sample_rows":rows}


def main():
    assert digest(BASE)==BASE_SHA
    hashes = {str(p.name):digest(p) for p in (BASE,FIT,OUTPUT)}
    old,new = (scan(p) for p in (BASE,OUTPUT))
    assert hashes=={str(p.name):digest(p) for p in (BASE,FIT,OUTPUT)}
    a,b = old["contracts"],new["contracts"]
    checks = {k:a[k]==b[k] for k in a.keys()-{"actions"}}
    checks.update({f"action_{k}_exact":a["actions"][k]==b["actions"][k] for k in ("Cast","Pull")})
    checks["replaced_only_Reel_action"] = list(a["actions"])==list(b["actions"]) and a["actions"]["Reel"]!=b["actions"]["Reel"]
    extras = sorted(new["overlap_pairs"].keys()-old["overlap_pairs"].keys())
    removed = sorted(old["overlap_pairs"].keys()-new["overlap_pairs"].keys())
    result = dict(frozen_hashes_before_and_after=hashes,checks=checks,sample_interval_frames=DT,
                  first_cycle_inclusive=[81,117],all_repeat_starts=[81,117,153,189],
                  v2_new_intersecting_object_pairs=extras,v1_only_intersecting_object_pairs=removed,
                  old=old,new=new)
    (REVIEW/"measurements.json").write_text(json.dumps(result,indent=2)+"\n")
    print("Contract checks",checks,"\nNew overlaps",extras,"\nRemoved",removed,flush=True)
    assert all(checks.values())


if __name__=="__main__":
    main()
