"""Compare the two saved Blender files, independently of staging and presentation."""
from collections import Counter
import json
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from build import CTRL, CTRL_GLB, NEW, LOCK, digest, names, UPPER, SOLE, CUFF
from review import POSES, EXTRA, pose


def arr(matrix):
    return tuple(map(tuple, matrix))


def obj(o):
    return (o.type, o.parent.name if o.parent else None, o.parent_type, o.parent_bone,
            arr(o.matrix_basis), arr(o.matrix_parent_inverse),
            o.hide_viewport, o.hide_render, o.hide_get(), tuple(c.name for c in o.users_collection),
            tuple((m.name, m.type, m.show_viewport, m.show_render,
                   m.object.name if m.type == "ARMATURE" else None,
                   m.use_deform_preserve_volume if m.type == "ARMATURE" else None)
                  for m in o.modifiers))


def load(p):
    bpy.ops.wm.open_mainfile(filepath=str(p), load_ui=False)


def mesh(o):
    d = o.data
    return (d.name, tuple(m.name for m in d.materials),
            tuple((u.name, u.active_render, u.active_clone, tuple(tuple(l.uv) for l in u.data))
                  for u in d.uv_layers), d.uv_layers.active_index,
            tuple((g.name, g.lock_weight) for g in o.vertex_groups),
            tuple(tuple((g.group, g.weight) for g in v.groups) for v in d.vertices),
            tuple(tuple(v.co) for v in d.vertices),
            tuple((tuple(p.vertices), p.use_smooth, p.material_index) for p in d.polygons),
            tuple((e.key, e.use_seam, e.use_edge_sharp) for e in d.edges),
            tuple(a.name for a in d.attributes),
            tuple((b.name, tuple(tuple(p.co) for p in b.points))
                  for b in d.shape_keys.key_blocks) if d.shape_keys else (),
            tuple(tuple(n.vector) for n in d.corner_normals) if d.has_custom_normals else ())


def snap(boots):
    act = {}
    for a in bpy.data.actions:
        act[a.name] = (tuple(a.frame_range), a.use_fake_user,
                       [(slot.identifier, slot.target_id_type,
                         [(f.data_path, f.array_index, f.extrapolation,
                           [(tuple(k.co), tuple(k.handle_left), tuple(k.handle_right), k.interpolation,
                             k.easing, k.handle_left_type, k.handle_right_type)
                            for k in f.keyframe_points]) for layer in a.layers for strip in layer.strips
                          if (channel := strip.channelbag(slot, ensure=False)) for f in channel.fcurves])
                        for slot in a.slots])
    arms = {}
    for o in bpy.context.scene.objects:
        if o.type == "ARMATURE":
            ad = o.animation_data
            arms[o.name] = (o.data.pose_position, tuple((b.name, arr(b.matrix_local), b.use_deform,
                            b.parent.name if b.parent else None, tuple(b.head_local), tuple(b.tail_local))
                           for b in o.data.bones),
                            (ad.action.name if ad.action else None,
                             ad.action_slot.identifier if ad.action_slot else None,
                             ad.use_nla, [(t.name,t.mute,[(s.name,s.action.name,s.frame_start,s.frame_end,
                                 s.action_frame_start,s.action_frame_end,s.influence,s.blend_type,s.scale,s.repeat)
                                 for s in t.strips]) for t in ad.nla_tracks]) if ad else None)
    mats = {m.name:(tuple(m.diffuse_color), m.use_nodes,
                    sorted((n.name, n.type, n.image.name if n.type == "TEX_IMAGE" and n.image else "")
                           for n in m.node_tree.nodes) if m.node_tree else [])
            for m in bpy.data.materials}
    textures = {im.name:(tuple(im.size), im.colorspace_settings.name,
                         __import__("hashlib").sha256(im.packed_file.data).hexdigest())
                for im in bpy.data.images if im.packed_file}
    objects = {o.name:obj(o) for o in bpy.context.scene.objects if o.name not in boots}
    meshes = {o.name:mesh(o) for o in bpy.context.scene.objects
              if o.type == "MESH" and o.name not in boots}
    sockets = {o.name:(o.empty_display_type, o.empty_display_size, dict(o.items()))
               for o in bpy.context.scene.objects if o.type == "EMPTY"}
    s = bpy.context.scene
    scene = (s.frame_current, s.frame_start,s.frame_end,s.render.fps,s.render.fps_base,
             s.camera.name,s.render.engine,s.render.use_freestyle,s.view_settings.view_transform)
    return objects,meshes,arms,act,mats,textures,sockets,scene


def eval_mesh(name, dg, with_tree=False):
    o = bpy.data.objects[name].evaluated_get(dg)
    x = [o.matrix_world @ v.co for v in o.data.vertices]
    tree = None
    if with_tree:
        o.data.calc_loop_triangles()
        tree = BVHTree.FromPolygons(x, [tuple(t.vertices) for t in o.data.loop_triangles], all_triangles=True)
    return np.array(x),tree


def box(points):
    lo, hi = points.min(0), points.max(0)
    return {"min":lo.tolist(),"max":hi.tolist(),"size":(hi-lo).tolist()}


def probes(original, mode, contacts=None):
    s = bpy.context.scene
    rig = bpy.data.objects["Angler | skeleton"]
    if mode == "bind":
        rig.data.pose_position = "REST"
        bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    res = {}
    for side in "RL":
        ns = names(side,original)
        sole = eval_mesh(SOLE+side,dg)[0]
        pts = np.concatenate([eval_mesh(n,dg)[0] for n in ns])
        item = {"boot":box(pts),"sole":box(sole)}
        if contacts is not None:
            item["retained_control_contact_count"] = int(sum(
                np.min(np.linalg.norm(sole-p,axis=1))<1e-6 for p in contacts[side]))
        res[side] = item
    if mode == "bind":
        rig.data.pose_position = "POSE"
        bpy.context.view_layer.update()
    return res


def contacts():
    rig = bpy.data.objects["Angler | skeleton"]
    rig.data.pose_position = "REST"
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    idx = {}
    for side in "RL":
        sole = eval_mesh(SOLE+side,dg)[0]
        idx[side] = np.flatnonzero(sole[:,2]<.00401)
    rig.data.pose_position = "POSE"
    bpy.context.view_layer.update()
    return idx


def samples(original, contact_ids):
    ns = {s:names(s,original) for s in "RL"}
    fit = {(a, float(f+d)):side for a,f,side in POSES for d in (-.5,0,.5)}
    fit.update({(a,f):s for a,f,s in EXTRA})
    candidates = [(a,1+k/4) for a,count in (("Walk",32),("Run",16),("Sprint",12))
                  for k in range(4*count+1)]
    nonboot = ("Leg • knee flex rings", "Leg • knee flex rings.001", "Sock • short cream rib",
               "Sock • short cream rib.001","Turned cream cuff","Turned cream cuff.001",
               "Denim • joined seat and inseam")
    out,fits,cloth,primary = {},{},{},{}
    for a,f in candidates:
        pose(a,f)
        dg = bpy.context.evaluated_depsgraph_get()
        row = {}
        trees = {n:eval_mesh(n,dg,True) for n in ns["R"]+ns["L"]}
        env = {n:eval_mesh(n,dg,True)[1] for n in nonboot}
        for side in "RL":
            own = ns[side]
            if not original:
                for part in own[3:]:
                    hit = {n:len(p) for n,b in env.items()
                           if (p := trees[part][1].overlap(b))}
                    if hit:
                        cloth.setdefault(part, []).append([a,f,hit])
            # Same-pose source overlaps matter; don't conflate existing
            # ankle compression with accessory clearance failures.
            if (a,f) in fit and fit[a,f] == side:
                primary[f"{a} {f:g} {side}"] = {
                    part:{n:len(p) for n,b in env.items()
                          if (p := trees[part][1].overlap(b))} for part in own[:3]}
        for side in "RL":
            seg = {n:trees[n][0] for n in ns[side]}
            sole, upper, cuff = [seg[p+side] for p in (SOLE, UPPER, CUFF)]
            idx = contact_ids[side]
            row[side] = {"sole_min_z":float(sole[:,2].min()),
                         "boot_min_z":float(min(t[:,2].min() for t in seg.values())),
                         "contact_vertices":sole[idx] if original else sole,
                         "protected_upper":upper[95:],"cuff":cuff}
        if (a,f) in fit:
            side = fit[a,f]
            own = ns[side]
            fits[f"{a} {f:g} {side}"] = {
                "side":side, "boot":box(np.concatenate([trees[n][0] for n in own])),
                "upper_214_215_length":float(np.linalg.norm(trees[own[0]][0][214]-trees[own[0]][0][215])),
                "accessory_other_foot_intersections": {} if original else
                {n:{other:len(b) for other in ns["L" if side == "R" else "R"]
                    if (b:=trees[n][1].overlap(trees[other][1]))}
                 for n in own[3:]}}
        out[a,f] = row
    return out,fits,cloth,primary


def main():
    assert tuple(map(digest,(CTRL,CTRL_GLB))) == LOCK
    load(CTRL)
    snap0 = snap(names("R",True)+names("L",True))
    handles = {prefix+s:(obj(bpy.data.objects[prefix+s]),mesh(bpy.data.objects[prefix+s]))
               for prefix in (UPPER,SOLE,CUFF) for s in "RL"}
    idx = contacts()
    bind = probes(True,"bind")
    pose("Walk",18)
    dg = bpy.context.evaluated_depsgraph_get()
    witness = {s:eval_mesh(SOLE+s,dg)[0][idx[s]] for s in "RL"}
    stance = probes(True,"Walk 18",witness)
    base, fit0, _, primary0 = samples(True,idx)
    load(NEW)
    snap1 = snap(names("R",False)+names("L",False))
    for a,b, label in zip(snap0,snap1,("nonboot objects", "nonboot meshes", "armatures",
                          "actions", "materials", "packed textures", "sockets", "scene")):
        assert a == b, label
    static = {}
    for prefix in (UPPER,SOLE,CUFF):
        for s in "RL":
            n = prefix+s
            o=bpy.data.objects[n]
            meta, before = handles[n]
            after = mesh(o)
            assert obj(o) == meta and after[:2] == before[:2], n
            assert [u[0] for u in after[2]] == [u[0] for u in before[2]], n
            if prefix == UPPER:
                # Decoded split normals can change on the reshaped front although the
                # original stored split codes remain untouched.
                assert before[:6] == after[:6] and before[7:11] == after[7:11], (
                    n, [i for i in range(11) if i!=6 and before[i]!=after[i]])
                assert before[6][95:] == after[6][95:],n
                static[n] = {"moved_foot_only_rows":sum(a!=b for a,b in zip(before[6],after[6])),
                             "unchanged_weight_rows":len(after[6])}
            if prefix == CUFF:
                assert before == after,n
                static[n] = {"all_mesh_data_exact":True}
    triangles = {}
    for s in "RL":
        triangles[s]={}
        for n in names(s,False):
            d=bpy.data.objects[n].data
            d.calc_loop_triangles()
            triangles[s][n]=len(d.loop_triangles)
            if n.startswith("Boot blockout") or n.startswith(SOLE):
                assert set(Counter(e for p in d.polygons for e in p.edge_keys).values()) == {2},n
    bind1 = probes(False,"bind")
    pose("Walk",18)
    stance1 = probes(False,"Walk 18",witness)
    new,fit1,cloth,primary1 = samples(False,idx)
    sample_stats = {s:{"min_retained_sole_witnesses":len(idx[s]),
                       "max_sole_min_z_change":(0.,None),
                       "max_boot_min_z_lowering":(0.,None)} for s in "RL"}
    for k in new:
        for s in "RL":
            a,b = base[k][s],new[k][s]
            g = sample_stats[s]
            assert np.array_equal(a["protected_upper"],b["protected_upper"]), (k,s,"protected upper")
            assert np.array_equal(a["cuff"],b["cuff"]), (k,s,"protected cuff")
            retained = sum(np.linalg.norm(p-b["contact_vertices"],axis=1).min()<1e-6 for p in a["contact_vertices"])
            g["min_retained_sole_witnesses"] = min(g["min_retained_sole_witnesses"],int(retained))
            for dest,difference in (("max_sole_min_z_change",abs(b["sole_min_z"]-a["sole_min_z"])),
                                    ("max_boot_min_z_lowering",a["boot_min_z"]-b["boot_min_z"])):
                if difference>g[dest][0]:
                    g[dest] = (difference,k)
    for side in "RL":
        assert abs(stance1[side]["sole"]["min"][2] - stance[side]["sole"]["min"][2]) < 1e-6, (side,"stance sole Z")
    if "--verify-only" in sys.argv:
        import build
        final_names = names("R",False)+names("L",False)
        load(NEW)
        saved = [(obj(bpy.data.objects[n]),mesh(bpy.data.objects[n])) for n in final_names]
        build.main()
        rebuilt = [(obj(bpy.data.objects[n]),mesh(bpy.data.objects[n])) for n in final_names]
        assert saved == rebuilt, "rebuild did not match saved boot data"
    payload = {"sha256":{p.name:digest(p) for p in (CTRL,CTRL_GLB,NEW)},
               "rebuild_matches_saved_boot_snapshots": "--verify-only" in sys.argv,
               "unchanged_snapshots":["nonboot objects/meshes", "armatures", "actions",
                                       "materials", "packed textures", "sockets", "scene"],
               "unchanged_evaluated":"upper rows 95+ and whole cuff are point-identical on both boots at every sample",
               "geometry":static,"triangles":triangles,"bind":{"control":bind,"candidate":bind1},
               "stance_Walk_18":{"control":stance,"candidate":stance1},"sample_count":len(new),
               "sample_schedule":"Walk f1–33, Run f1–17, Sprint f1–13, step 0.25 frame at 24 fps",
               "contact_samples":sample_stats,
               "accessory_leg_sock_shorts_triangle_overlap":cloth,
               "primary_leg_sock_shorts_triangle_overlap":{"control":primary0,"candidate":primary1},
               "fit_samples":{k:{"control":fit0[k],"candidate":fit1[k]} for k in fit0}}
    (HERE/"measurements.json").write_text(json.dumps(payload,indent=2)+"\n")
    print(json.dumps({"candidate":digest(NEW),"contact":sample_stats,
                      "accessory_cloth_hit_samples":{k:len(v) for k,v in cloth.items()}},indent=2))


if __name__ == "__main__":
    main()
