"""Read-only reboot audit. Blender invocation and metric definitions: README.md."""
import argparse
from array import array
import hashlib
import itertools
import json
from pathlib import Path
import sys

import bpy
from mathutils.bvhtree import BVHTree
from mathutils import Vector
import numpy as np

sys.dont_write_bytecode = True
ASSET = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ASSET / p) for p in (
    "review/rough-pull-v3c/integrated-checks", "source/rough-pull-hood-compression",
    "source/rough-pull-wrap-study")]
from apply_hood import ACTION, BASE, COTTON, EDIT_RANGE, EDIT_VERTICES, HOOD, KEY_NAMES, SCENE, SIDES, apply, sha
from limb import ARMESH, CAMS, closed, inside, set_frame, static, surface, witness, RIG, OFFSET, action_hash
from render_wrap import camera

NEAR = 2e-5
CAMERAS = (*CAMS, "Pull review | shoulder context")
VIS_EXTRAS = (254.28125, 264.34375, 259.75, 268.46875, 285.5)
# Uneven order on purpose; include reversals, repeated loaded and exterior jumps.
JUMPS = (270, 23.375, 250, 225, 287.0625, 1, 294, 117.75, 267.375,
         245, 303, 250, 294, 270, 247.999, 298.001, 259, 61, 270)


def digest(data):
    return hashlib.sha256(repr(data).encode()).hexdigest()


def view_setup(scene):
    collection = scene.collection.children["Minnow rough | mechanics and motion review"]
    return camera(collection, CAMERAS[-1], (-.24, .53, .60), (1, .72, .12), 2.35, scene.objects[OFFSET])


def open_scene(path):
    bpy.ops.wm.open_mainfile(filepath=str(path.resolve()), load_ui=False)
    scene = bpy.data.scenes[SCENE]
    bpy.context.window.scene = scene
    return scene


def scope(scene):
    checks = static(scene, scene.objects[RIG])
    # In this hood-only study every preexisting curve, including Pull arm/hand
    # curves, is protected. The stock shape/UV hash is split here to permit just
    # the new hood shape keys, not a change to hood UVs or material slots.
    checks.pop("shape_UV_slots")
    checks.pop("all_non_Pull_actions")  # includes the intentional added hood action
    checks["original actions"] = digest(sorted(
        (a.name, action_hash(a)) for a in bpy.data.actions if a.name != ACTION))
    checks["scene settings/inventory"] = digest(sorted((
        s.name, s.frame_start, s.frame_end, s.render.fps, s.render.fps_base,
        s.camera.name if s.camera else None, s.render.engine,
        s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage,
        sorted(s.objects.keys()), sorted((m.name, m.frame) for m in s.timeline_markers),
    ) for s in bpy.data.scenes))
    mesh = []
    for ob in sorted(bpy.data.objects, key=lambda v: v.name):
        if ob.type != "MESH":
            continue
        d = ob.data
        mesh.append((ob.name, tuple(tuple(v.co) for v in d.vertices),
                     tuple((tuple(p.vertices), p.material_index, p.use_smooth) for p in d.polygons),
                     tuple((u.name, u.active_render, tuple(tuple(v.uv) for v in u.data)) for u in d.uv_layers),
                     tuple(m.name if m else None for m in d.materials),
                     tuple((g.name, g.lock_weight) for g in ob.vertex_groups),
                     tuple(tuple((g.group, g.weight) for g in v.groups) for v in d.vertices),
                     tuple((m.name, m.type) for m in ob.modifiers),
                     tuple((k.name, k.relative_key.name, k.mute, tuple(tuple(v.co) for v in k.data))
                           for k in (d.shape_keys.key_blocks if d.shape_keys and ob.name != HOOD else ()))))
    checks["base mesh/UV/slots/weights/other shape data"] = digest(mesh)
    return checks


def flat(a):
    return array("f", (float(v) if v else 0.0 for row in a for v in row)).tobytes()


def rig_pose(rig, dg):
    ob = rig.evaluated_get(dg)
    return flat(ob.matrix_world) + b"".join(flat(b.matrix) for b in ob.pose.bones)


def other_pose(scene, dg):
    h = hashlib.sha256()
    for ob in sorted(scene.objects, key=lambda o: o.name):
        if ob.name in {HOOD, CAMERAS[-1]}:
            continue
        ev = ob.evaluated_get(dg)
        h.update(ob.name.encode())
        h.update(flat(ev.matrix_world))
        h.update(bytes((ev.hide_viewport, ev.hide_render)))
        if ev.type in {"MESH", "CURVE"}:
            m = ev.to_mesh()
            if m is not None:
                buf = np.empty(len(m.vertices)*3, dtype=np.float32)
                m.vertices.foreach_get("co", buf)
                buf[buf == 0] = 0
                h.update(buf.tobytes())
                ev.to_mesh_clear()
    return h.hexdigest()


def seam(verts, tris, other, ot, pairs):
    """One geometric segment per intersecting triangle pair (no coplanar estimate)."""
    for i, j in pairs:
        pts = witness([verts[k] for k in tris[i]], [other[k] for k in ot[j]])
        if len(pts) >= 3:
            a, b = max(itertools.combinations(pts[:-1], 2), key=lambda t: (t[0]-t[1]).length_squared)
            if (b-a).length > 1e-7:
                yield a, b


def segment_exits_solid(points, solid):
    if len(points) < 3:
        return False
    a,b = max(itertools.combinations(points[:-1],2),key=lambda t:(t[0]-t[1]).length_squared)
    delta = b-a
    length = delta.length
    return length > 1e-7 and solid.ray_cast(a,delta,length)[0] is not None


def visibility(scene, dg, segments, check):
    out = {}
    for name in CAMERAS:
        ob = scene.objects[name].evaluated_get(dg)
        assert ob.data.type == "ORTHO"
        inv = ob.matrix_world.normalized().inverted()
        toward = ob.matrix_world.to_quaternion() @ Vector((0, 0, 1))
        frame = ob.data.view_frame(scene=scene)
        lo = (min(p.x for p in frame), min(p.y for p in frame))
        hi = (max(p.x for p in frame), max(p.y for p in frame))
        if name == CAMERAS[-1]:
            hi = (2.35/2, 2.35/2*650/900)
            lo = (-hi[0], -hi[1])
        exposed = 0.
        for a, b in segments:
            length = (b-a).length
            for frac in (.125, .375, .625, .875):
                p = a.lerp(b, frac)
                proj = inv @ p
                depth = -proj.z - ob.data.clip_start
                if not (lo[0] <= proj.x <= hi[0] and lo[1] <= proj.y <= hi[1] and
                        NEAR < depth < ob.data.clip_end-ob.data.clip_start):
                    continue
                if check(p + toward * depth, -toward, depth - NEAR):
                    exposed += length/4
        out[name] = exposed
    return out


def interior_depth(verts, tris, solid, box, fine=False):
    """Barycentric grid (1/2 or 1/6) of the hood, tested by closed-mesh parity."""
    n = 6 if fine else 2
    lo, hi = box
    sampled = []
    for i, j, k in tris:
        a, b, c = verts[i], verts[j], verts[k]
        if any(max(a[q], b[q], c[q]) < lo[q] or min(a[q], b[q], c[q]) > hi[q] for q in range(3)):
            continue
        db, dc = (b-a)/n, (c-a)/n
        sampled.extend((a+u*db+v*dc, (i,j,k), (n-u-v,u,v))
                       for u in range(n+1) for v in range(n+1-u))
    found = []
    for p, tri, coords in sampled:
        if not all(lo[q] <= p[q] <= hi[q] for q in range(3)):
            continue
        hit, normal, _, depth = solid.find_nearest(p)
        if depth > 1e-6 and (p-hit).dot(normal) < 0 and inside(p, solid):
            found.append((depth, tri, coords))
    return max(found, default=(0., (), ()))


def edges(tris):
    return sorted({tuple(sorted((i,j))) for x in tris for i,j in zip(x, (*x[1:], x[0]))})


def gap(a, ta, treea, b, tb, treeb):
    """Triangle-surface gap for disjoint closed meshes: vertex/face + interior edge/edge."""
    best = min(min(tree.find_nearest(v)[3] for v in pts) for pts, tree in ((a,treeb),(b,treea)))
    eb = np.asarray(b)[edges(tb), :]
    y, yy = eb[:,0], eb[:,1]
    w = yy-y
    eylo, eyhi = np.minimum(y, yy), np.maximum(y, yy)
    b2 = np.einsum("ij,ij->i",w,w)
    for i,j in edges(ta):
        x, xx = np.asarray(a[i]), np.asarray(a[j])
        cand = np.flatnonzero(np.all((eylo <= np.maximum(x,xx)+best) &
                                    (eyhi >= np.minimum(x,xx)-best),axis=1))
        if not cand.size:
            continue
        v, d = xx-x, x-y[cand]
        a2, cross = v@v,w[cand]@v
        denom = a2*b2[cand]-cross*cross
        ok = denom > 1e-22
        if not ok.any():
            continue
        c, d, cross, denom = cand[ok], d[ok], cross[ok], denom[ok]
        dv, dw = d@v, np.einsum("ij,ij->i",d,w[c])
        s = (cross*dw-b2[c]*dv)/denom
        t = (a2*dw-cross*dv)/denom
        ok = (s>0)&(s<1)&(t>0)&(t<1)
        if ok.any():
            best = min(best, float(np.min(np.linalg.norm(d[ok]+s[ok,None]*v-t[ok,None]*w[c[ok]],axis=1))))
    return best


def coll(ar, scene, dg, vis, dep, anchors):
    cotton, ct = ar[COTTON]
    verts, tris = ar[HOOD]
    skin, st = ar[ARMESH]
    make = lambda g,t: BVHTree.FromPolygons(g,t,all_triangles=True)
    h, c, sk = make(verts,tris), make(cotton,ct), make(skin,st)
    cp = h.overlap(c)
    sp = h.overlap(sk)
    skin_polylines = [witness([verts[k] for k in tris[i]], [skin[k] for k in st[j]]) for i,j in sp]
    skin_pts = [p for hits in skin_polylines for p in hits]
    skin_outside = [p for p in skin_pts if not inside(p,c)]
    skin_crosses_cotton = sum(segment_exits_solid(pts,c) for pts in skin_polylines)
    min_inside = min((c.find_nearest(p)[3] for p in skin_pts),default=None)
    row = dict(cotton_pairs=len(cp), skin_pairs=len(sp), skin_witnesses=len(skin_pts),
               skin_exterior_witnesses=len(skin_outside), min_skin_to_cotton_BU=min_inside,
               skin_seam_segments_crossing_cotton=skin_crosses_cotton,
               skin_exterior_witness_max_gap_BU=max((c.find_nearest(p)[3] for p in skin_outside), default=0.))
    row["nonadjacent_self_pairs"] = sum(
        i<j and not set(tris[i]).intersection(tris[j]) for i,j in h.overlap(h))
    if dep:
        cv = np.asarray(cotton)
        depth, tri, weights = interior_depth(verts, tris, c, (cv.min(0),cv.max(0)), fine=True)
        row.update(hood_inside_cotton_BU=depth, depth_triangle=tri, depth_barycentric_numerator_over_6=weights)
    if anchors and not cp:
        assert not any(inside(p,c) for p in verts) and not any(inside(p,h) for p in cotton)
        row["disjoint_gap_BU"] = gap(verts,tris,h,cotton,ct,c)
    if not vis:
        return row
    segments = list(seam(verts,tris,cotton,ct,cp))
    row["cotton_seam_length_BU"] = sum((b-a).length for a,b in segments)
    hv = np.asarray(verts)
    hood_hi, hood_lo = hv.max(0), hv.min(0)
    contexts, occ_v, occ_t = {}, [], []
    for a in scene.objects:
        if a.name in {HOOD,COTTON} or a.type not in {"MESH","CURVE"} or a.evaluated_get(dg).hide_render:
            continue
        p, t = ar[ARMESH] if a.name == ARMESH else surface(a)
        if not t:
            continue
        if a.name not in {ARMESH,"Rough | ground registration"}:
            pv = np.asarray(p)
            if np.all(pv.max(0) >= hood_lo) and np.all(pv.min(0) <= hood_hi):
                n = len(h.overlap(make(p,t)))
                if n:
                    contexts[a.name] = n
        base = len(occ_v)
        occ_v.extend(p)
        occ_t.extend(tuple(i+base for i in f) for f in t)
    row["other_hood_contact_pairs"] = contexts
    if segments:
        occ = make(occ_v,occ_t)
        check = lambda p,d,length: all(tree.ray_cast(p,d,length)[0] is None for tree in (c,h,occ))
        row["exposed_seam_BU"] = visibility(scene,dg,segments,check)
    else:
        row["exposed_seam_BU"] = dict.fromkeys(CAMERAS,0.)
    return row


def scan(path):
    s = open_scene(path)
    s0 = scope(s)
    ob = s.objects[HOOD]
    keys = ob.data.shape_keys
    shape_info = None
    if keys:
        basis, *others = keys.key_blocks
        rest = np.array([tuple(v.co) for v in ob.data.vertices])
        assert np.array_equal(rest, np.array([tuple(v.co) for v in basis.data]))
        assert tuple(k.name for k in others) == KEY_NAMES
        shape_info = {}
        for k in others:
            delta = np.array([tuple(v.co) for v in k.data])-rest
            mask = np.flatnonzero(np.any(delta != 0.,axis=1)).tolist()
            assert set(mask) <= EDIT_VERTICES and k.relative_key == basis
            shape_info[k.name] = {"changed_indices":mask,"max_local_BU":float(np.linalg.norm(delta,axis=1).max())}
        try:
            apply(s)
        except ValueError as e:
            shape_info["second_apply_rejected"] = str(e)
        else:
            raise AssertionError("Second application was not rejected.")
    view_setup(s)
    # Compare every 1/32 frame for geometry and collision; 1/8 frame for ray exposure/context;
    # 1/4 frame for penetration-depth sampling.
    set_frame(s, 1)
    base_frame, res, jumps = {}, {}, []
    for raw in range(245*32,303*32+1):
        f = raw/32
        set_frame(s,f)
        dg = bpy.context.evaluated_depsgraph_get()
        base_frame[f] = {"pose":rig_pose(s.objects[RIG],dg)}
        if raw % 32 == 0 or f in VIS_EXTRAS:
            base_frame[f]["others"] = other_pose(s,dg)
        gh = surface(ob)
        base_frame[f]["hood"] = np.asarray(gh[0])
        base_frame[f]["tris"] = gh[1]
        if not 248 <= f <= 296:
            continue
        ar = {HOOD:gh, COTTON:surface(s.objects[COTTON]), ARMESH:surface(s.objects[ARMESH])}
        if f == 248.:
            assert all(closed(t) for _,t in ar.values())
        vis = raw % 4 == 0 or f in VIS_EXTRAS
        res[f] = coll(ar,s,dg,vis,raw%8 == 0, f in (250,294))
    for f in JUMPS:
        set_frame(s,f)
        dg = bpy.context.evaluated_depsgraph_get()
        jumps.append((f,np.asarray(surface(ob)[0]), rig_pose(s.objects[RIG],dg), other_pose(s,dg)))
    return s0, shape_info, base_frame, res, jumps


def peak(rows, field, largest=True):
    f = (max if largest else min)(rows, key=lambda g:rows[g][field])
    return {"f":f,"value":rows[f][field]}


def compare(base, cand):
    sb, _, a, ca, ja = base
    sc, keys, b, cb, jb = cand
    checks = {k:sb[k] == sc[k] for k in sb}
    region = sorted(set(range(len(a[245]["hood"]))) - EDIT_VERTICES)
    rest_tris = np.asarray(a[245]["tris"])
    ed = np.asarray(edges(a[245]["tris"]))
    deltas, steps = {}, []
    prev = None
    for f,x in a.items():
        av,bv = x["hood"], b[f]["hood"]
        d = bv-av
        cov = np.linalg.norm(d,axis=1)
        assert np.array_equal(av[region],bv[region]), f
        if not EDIT_RANGE[0] < f < EDIT_RANGE[1]:
            assert np.array_equal(av,bv), f
        assert x["pose"] == b[f]["pose"] and x.get("others") == b[f].get("others"), f
        at,bt = av[rest_tris],bv[rest_tris]
        an = np.cross(at[:,1]-at[:,0], at[:,2]-at[:,0])
        bn = np.cross(bt[:,1]-bt[:,0], bt[:,2]-bt[:,0])
        al,bl = np.linalg.norm(an,axis=1),np.linalg.norm(bn,axis=1)
        normal = np.einsum("ij,ij->i",an,bn)/(al*bl)
        ae = np.linalg.norm(av[ed[:,0]]-av[ed[:,1]],axis=1)
        be = np.linalg.norm(bv[ed[:,0]]-bv[ed[:,1]],axis=1)
        rings = []
        for i in range(0,len(av),SIDES):
            aa,bb = av[i:i+SIDES],bv[i:i+SIDES]
            area = lambda v: np.linalg.norm(np.sum(np.cross(v,np.roll(v,1,axis=0)),axis=0))/2
            rings.append(area(bb)/area(aa))
        deltas[f] = dict(max_delta_BU=float(cov.max()), max_vertex=int(cov.argmax()),
                         min_triangle_area_ratio=float(np.min(bl/al)), min_normal_dot=float(normal.min()),
                         min_edge_ratio=float(np.min(be/ae)), max_edge_ratio=float(np.max(be/ae)),
                         min_ring_area_ratio=float(min(rings)), max_ring_area_ratio=float(max(rings)))
        if prev is not None:
            steps.append((f,float(np.max(np.linalg.norm(d-prev,axis=1)))))
        prev = d
    repeats={}
    for (f,av,ap,ao),(g,bv,bp,bo) in zip(ja,jb,strict=True):
        assert f == g and ap == bp and ao == bo
        if not EDIT_RANGE[0] < f < EDIT_RANGE[1]:
            assert np.array_equal(av,bv), f
        if f in repeats:
            assert np.array_equal(repeats[f],bv), f
        repeats[f]=bv
        if f in b:  # direct jump must match the same time in ordered dense sampling
            assert np.array_equal(b[f]["hood"],bv), f
    new_pairs = {}
    for f, r in cb.items():
        if "other_hood_contact_pairs" in r:
            new_pairs.update({(n,f):v for n,v in r["other_hood_contact_pairs"].items()
                              if n not in ca[f]["other_hood_contact_pairs"]})
    maxima = {field:peak(deltas,field,not field.startswith("min_")) for field in (
        "max_delta_BU", "min_normal_dot", "min_triangle_area_ratio", "min_edge_ratio",
        "max_edge_ratio","min_ring_area_ratio","max_ring_area_ratio")}
    checks["no mesh movement outside contact mask or time window"] = True
    checks["same rig matrices (dense) and other evaluated objects (integer+jumps)"] = True
    checks["direct timeline jumps exact at repeats and outside gate"] = True
    checks["no nonadjacent hood self intersections or flipped triangles"] = (
        maxima["min_normal_dot"]["value"] > 0 and not any(r["nonadjacent_self_pairs"] for r in cb.values()))
    checks["both splice surface gaps > 0"] = all(cb[f].get("disjoint_gap_BU",0.) > 0 for f in (250,294))
    checks["no new sampled hood counterpart collision"] = not new_pairs
    checks["sampled raw-skin/hood seams buried in the cotton"] = not any(
        r["skin_exterior_witnesses"] or r["skin_seam_segments_crossing_cotton"] for r in cb.values())
    checks["zero sampled exterior seam in all measured cameras"] = not any(
        any(v>0 for v in row.get("exposed_seam_BU",{}).values()) for row in cb.values())
    assert keys and all(checks[k] for k in sb), checks
    return dict(checks=checks, shape_keys=keys, new_other_hood_pair_poses=[
                    {"other":n,"f":f,"triangle_pairs":v} for (n,f),v in new_pairs.items()],
                extrema=maxima, max_corrective_step_1_32_BU=max(steps,key=lambda x:x[1]),
                boundary_steps_1_32_BU={str(f):[(g,d) for g,d in steps if f <= g <= f+1/32]
                                        for f in EDIT_RANGE},
                dense_pose_count=len(a), direct_jump_frames=JUMPS,
                extra_skin_escapes=[f for f,r in cb.items() if r["skin_exterior_witnesses"] or
                                    r["skin_seam_segments_crossing_cotton"]])


def overview(rows, lower, upper):
    source = {f:r for f,r in rows.items() if lower <= f <= upper}
    vis = {f:r for f,r in source.items() if "exposed_seam_BU" in r}
    depths = {f:r for f,r in source.items() if "hood_inside_cotton_BU" in r}
    gap0=min(((f,r["min_skin_to_cotton_BU"]) for f,r in source.items()
              if r["min_skin_to_cotton_BU"] is not None), default=None,key=lambda x:x[1])
    cams={}
    for name in CAMERAS:
        arc = [(f,r["exposed_seam_BU"][name]) for f,r in vis.items()]
        cams[name] = {"hit_poses":sum(v>0 for _,v in arc),"average_exposed_seam_BU":sum(v for _,v in arc)/len(arc),
                      "peak_exposed_seam_f_BU":max(arc,key=lambda x:x[1])}
    peak_d=peak(depths,"hood_inside_cotton_BU")
    drow=depths[peak_d["f"]]
    return dict(samples=len(source),vis_samples=len(vis),cotton_hit_poses=sum(r["cotton_pairs"]>0 for r in source.values()),
                cotton_pair_peak=peak(source,"cotton_pairs"),cotton_seam_peak=peak(vis,"cotton_seam_length_BU"),
                skin_hit_poses=sum(r["skin_pairs"]>0 for r in source.values()),skin_pair_peak=peak(source,"skin_pairs"),
                skin_witnesses=sum(r["skin_witnesses"] for r in source.values()),
                skin_exterior_witnesses=sum(r["skin_exterior_witnesses"] for r in source.values()),
                skin_seam_segments_crossing_cotton=sum(r["skin_seam_segments_crossing_cotton"] for r in source.values()),
                nearest_skin_witness_to_cotton_f_BU=gap0,
                max_sampled_hood_in_cotton_BU=peak_d, deepest_hood_triangle=drow["depth_triangle"],
                deepest_hood_barycentric_numerator_over_6=drow["depth_barycentric_numerator_over_6"],views=cams)


def verify_gates(base, candidate):
    """Independent exterior replay and analytic saved-curve smoothness check."""
    intervals = {"Cast":(1,61),"Reel":(81,225),
                 "Pull before gate":(245,EDIT_RANGE[0]),"Pull after gate":(EDIT_RANGE[1],303)}
    logs = {}
    for name,path in (("base",base),("compression",candidate)):
        s = open_scene(path)
        ob = s.objects[HOOD]
        keys = ob.data.shape_keys
        phases = {}
        for phase,(lo,hi) in intervals.items():
            h = hashlib.sha256()
            frames = [i/8 for i in range(round(lo*8),round(hi*8)+1)]
            for f in frames:
                set_frame(s,f)
                dg = bpy.context.evaluated_depsgraph_get()
                ev = ob.evaluated_get(dg)
                if keys:
                    assert all(keys.evaluated_get(dg).key_blocks[k].value == 0 for k in KEY_NAMES), f
                h.update(flat(ev.matrix_world) + bytes((ev.hide_render,ev.hide_viewport)))
                h.update(flat(surface(ob)[0]))
            phases[phase] = {"poses":len(frames),"evaluated_sha256":h.hexdigest()}
        logs[name] = phases
        if keys:
            anim = keys.animation_data
            assert len(anim.drivers) == len(anim.nla_tracks) == 0
            bag = anim.action.layers[0].strips[0].channelbag(anim.action_slot)
            assert len(bag.fcurves) == len(KEY_NAMES)
            profiles = {}
            for k in KEY_NAMES:
                fc = bag.fcurves.find(keys.key_blocks[k].path_from_id("value"))
                ps = fc.keyframe_points
                assert fc.extrapolation == "CONSTANT" and not fc.modifiers and not fc.mute
                assert ps[0].co.y == ps[-1].co.y == 0
                assert EDIT_RANGE[0] <= ps[0].co.x < ps[-1].co.x <= EDIT_RANGE[1]
                for kp in ps:
                    assert 0 <= kp.co.y <= 1 and kp.interpolation == "BEZIER"
                    assert kp.handle_left_type == kp.handle_right_type == "FREE"
                    assert kp.co.y == kp.handle_left.y == kp.handle_right.y
                for a,b in zip(ps, list(ps)[1:]):
                    assert a.co.x < a.handle_right.x < b.handle_left.x < b.co.x
                profiles[k] = [list(p.co) for p in ps]
    assert logs["base"] == logs["compression"], logs
    return dict(exterior_1_8_frame=logs["base"], identical=True, zero_outside_gate=True,
                saved_Bezier_C1_no_overshoot=True, saved_profiles=profiles)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base", type=Path, default=BASE)
    p.add_argument("--candidate", type=Path, required=True)
    p.add_argument("--report", type=Path, required=True)
    p.add_argument("--gates-only", action="store_true")
    args = p.parse_args(sys.argv[sys.argv.index("--")+1:])
    head = dict(blender=bpy.app.version_string, base_sha256=sha(args.base), candidate_sha256=sha(args.candidate))
    if args.gates_only:
        head.update(verify_gates(args.base,args.candidate))
        args.report.write_text(json.dumps(head,indent=2,ensure_ascii=False)+"\n")
        return
    b = scan(args.base)
    c = scan(args.candidate)
    comp = compare(b,c)
    for name, run in (("base",b),("compression",c)):
        head[name] = dict(pull=overview(run[3],250,294),hold=overview(run[3],259,287),
                          anchor_frames={f:run[3][f] for f in (250,294)})
    result = dict(**head, validation=comp)
    args.report.write_text(json.dumps(result, indent=2, ensure_ascii=False)+"\n")
    print(json.dumps(dict(result=result["validation"]["checks"],
                          base=head["base"]["pull"], compression=head["compression"]["pull"]),indent=2,ensure_ascii=False))


if __name__ == "__main__":
    main()
