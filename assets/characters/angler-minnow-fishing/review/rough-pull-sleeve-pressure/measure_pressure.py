"""Read-only, reopened comparison of the wrist base, local patch and hood-only study."""
import argparse
from collections import defaultdict
import gzip
import hashlib
from itertools import combinations
import json
from pathlib import Path
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np

sys.dont_write_bytecode = True
ASSET = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ASSET / p) for p in (
    "review/rough-pull-hood-compression", "source/rough-pull-sleeve-pressure")]
import measure as prior
from apply_pressure import ACTIONS, BASE, BASE_SHA, COTTON, GATE, HOOD, OUTPUT, sha, shapes
from limb import ALL_GATES, ARMESH, CONTROLS, RIG, action_hash, closed, inside, set_frame, witness

STUDY = ASSET / "source/rough-pull-hood-compression/angler-minnow-rough-pull-hood-compression.blend"
STUDY_SHA = "1b966287c1699dcc06dd3a49952c027f1cb8f2bf2d445e9197923121eaed30f5"
CAMERAS = tuple(prior.CAMS[:4])
STILLS = (250, 254, 259, 270, 280, 287, 294)
JUMPS = prior.JUMPS + (270, 288.625, 79.125, 259, 80.875, 289, 244.875, 270)
FLOOR = "Rough | ground registration"
WHOLE = (250, 294)
HOLD = (259, 287)
DENSE = tuple(i/32 for i in range(int(GATE[0]*32), int(GATE[1]*32)+1))
PHASES = {"Cast": (1, 61), "Reel": (81, 225), "Pull before gate": (245, GATE[0]),
          "Pull after gate": (GATE[1], 303)}
ROLES = ("wrist_base", "sleeve_pressure", "hood_only_study")
NEAR = 2e-5


def scope(s):
    # The legacy check allows only the hood's added keys. Extend that whitelist
    # to the cotton and hash every original action, including the full Pull.
    checks = prior.static(s, s.objects[RIG])
    checks.pop("shape_UV_slots")
    checks.pop("all_non_Pull_actions")
    checks["original actions including Pull"] = prior.digest(sorted(
        (a.name, action_hash(a)) for a in bpy.data.actions if a.name not in ACTIONS.values()))
    checks["rest mesh/UV/slots/weights/other shape keys"] = prior.digest([
        (ob.name, tuple(tuple(v.co) for v in d.vertices),
         tuple((tuple(p.vertices), p.material_index, p.use_smooth) for p in d.polygons),
         tuple((u.name, u.active_render, tuple(tuple(v.uv) for v in u.data)) for u in d.uv_layers),
         tuple(m.name if m else None for m in d.materials),
         tuple((g.name, g.lock_weight) for g in ob.vertex_groups),
         tuple(tuple((g.group, g.weight) for g in v.groups) for v in d.vertices),
         tuple((m.name, m.type) for m in ob.modifiers),
         tuple((k.name, k.relative_key.name, k.mute, tuple(tuple(v.co) for v in k.data))
               for k in (d.shape_keys.key_blocks if d.shape_keys and ob.name not in ACTIONS else ())))
        for ob in sorted(bpy.data.objects, key=lambda o: o.name) if ob.type == "MESH" for d in (ob.data,)])
    checks["scenes/cameras/materials inventory"] = prior.digest(sorted(
        (s.name, s.render.engine, s.render.resolution_x, s.render.resolution_y,
         s.render.resolution_percentage, s.camera.name if s.camera else "",
         tuple(sorted(s.objects.keys()))) for s in bpy.data.scenes))
    checks["material definitions"] = prior.digest(sorted(
        (m.name, tuple(m.diffuse_color), m.use_nodes, tuple(sorted(
            (n.name, n.bl_idname, tuple(
                (i.identifier, str(i.default_value) if isinstance(i.default_value, (bool, float, int, str))
                 else tuple(i.default_value) if hasattr(i.default_value, "__iter__")
                 else getattr(i.default_value, "name", None))
                for i in n.inputs if hasattr(i, "default_value")))
            for n in m.node_tree.nodes)) if m.node_tree else (),
         tuple(sorted((l.from_node.name,l.from_socket.identifier,l.to_node.name,l.to_socket.identifier)
                      for l in m.node_tree.links)) if m.node_tree else ()) for m in bpy.data.materials))
    return checks


class Geo:
    def __init__(self, ev):
        d = ev.to_mesh(preserve_all_data_layers=False)
        if d is None:
            self.tris = []
            return
        try:
            d.calc_loop_triangles()
            self.tris = np.empty((len(d.loop_triangles),3),dtype=np.int32)
            d.loop_triangles.foreach_get("vertices", self.tris.ravel())
            self.local = np.empty((len(d.vertices),3),dtype=np.float32)
            d.vertices.foreach_get("co", self.local.ravel())
        finally:
            ev.to_mesh_clear()
        self.v = None
        self.mat = np.asarray(ev.matrix_world, dtype=np.float64)
        self._tree = None

    def world(self):
        if self.v is None:
            # Blender's float32 vector coordinate convention, as in prior.surface.
            self.v = np.asarray(self.local @ self.mat[:3,:3].T + self.mat[:3,3], dtype=np.float32)
            self.lo, self.hi = self.v.min(0), self.v.max(0)
        return self.v

    def points(self):
        return [Vector(v) for v in self.world()]

    def faces(self):
        return self.tris.tolist()

    def tree(self):
        if self._tree is None:
            self._tree = BVHTree.FromPolygons(self.world().tolist(), self.faces(), all_triangles=True)
        return self._tree

    def overlap(self, other):
        self.world()
        other.world()
        if (self.lo > other.hi).any() or (self.hi < other.lo).any():
            return []
        return self.tree().overlap(other.tree())


def update_hash(h, ob, g):
    h.update(ob.name.encode())
    h.update(prior.flat(ob.matrix_world))
    h.update(bytes((ob.hide_render, ob.hide_viewport)))
    if g is not None and hasattr(g, "local"):
        v = g.local.copy()
        v[v == 0] = 0
        h.update(v.tobytes())
        h.update(g.tris.tobytes())


def read_pose(s, objects, collect):
    dg = bpy.context.evaluated_depsgraph_get()
    rig = s.objects[RIG].evaluated_get(dg)
    h = hashlib.sha256(prior.rig_pose(s.objects[RIG],dg))
    h.update(np.asarray([rig[k] or 0.0 for k in (*CONTROLS,*ALL_GATES)], dtype=np.float64).tobytes())
    fabrics, g = hashlib.sha256(), {}
    for raw in (objects if collect else [s.objects[n] for n in ACTIONS]):
        ob = raw.evaluated_get(dg)
        geo = Geo(ob) if ob.type in {"MESH","CURVE"} else None
        update_hash(fabrics if raw.name in ACTIONS else h, ob, geo)
        if raw.name in ACTIONS:
            # Garment object transforms and visibility are also protected in Pull.
            update_hash(h, ob, None)
        if geo is not None and len(geo.tris):
            g[ob.name] = (geo, ob.hide_render)
    return dg, g, h.hexdigest() if collect else None, fabrics.hexdigest()


def saved_keys(s, specs):
    out = {}
    for name, entries in specs.items():
        ob = s.objects[name]
        d, coordinates = ob.data, {}
        assert d.shape_keys is not None
        ks = d.shape_keys.key_blocks
        rest = np.asarray([tuple(v.co) for v in d.vertices])
        basis = ks["Basis"]
        assert np.array_equal(rest, np.asarray([tuple(v.co) for v in basis.data]))
        assert tuple(k.name for k in ks)[1:] == tuple(x[0] for x in entries)
        an = d.shape_keys.animation_data
        assert len(an.drivers) == len(an.nla_tracks) == 0 and an.action.name == ACTIONS[name]
        bag = an.action.layers[0].strips[0].channelbag(an.action_slot)
        assert len(bag.fcurves) == len(entries)
        for label, offsets, timing in entries:
            k = ks[label]
            assert not k.mute and k.relative_key == basis
            expected = [v.co.copy() for v in d.vertices]
            for i, offset in offsets:
                expected[i] = expected[i] + offset
            assert all(x.co == y for x,y in zip(k.data,expected,strict=True))
            delta = np.asarray([tuple(v.co) for v in k.data])-rest
            fc = bag.fcurves.find(k.path_from_id("value"))
            ps = list(fc.keyframe_points)
            assert fc.extrapolation == "CONSTANT" and not fc.mute and not fc.modifiers
            assert tuple(tuple(p.co) for p in ps) == timing
            assert GATE[0] <= ps[0].co.x < ps[-1].co.x <= GATE[1]
            assert ps[0].co.y == ps[-1].co.y == 0
            assert all(0 <= p.co.y <= 1 and p.interpolation == "BEZIER" and
                       p.handle_left_type == p.handle_right_type == "FREE" and
                       p.handle_left.y == p.co.y == p.handle_right.y for p in ps)
            assert all(a.co.x < a.handle_right.x < b.handle_left.x < b.co.x for a,b in zip(ps,ps[1:]))
            coordinates[label] = dict(changed_vertices=np.flatnonzero(np.any(delta,axis=1)).tolist(),
                                      max_local_BU=float(np.linalg.norm(delta,axis=1).max()), profile=timing)
        out[name] = coordinates
    return out


def zero_keys(s, dg):
    return all(k.value == 0 for n in ACTIONS for d in (s.objects[n].data.shape_keys,)
               if d for k in list(d.evaluated_get(dg).key_blocks)[1:])


def camera_visibility(s, dg, segments, trees):
    per_view = {}
    for name in CAMERAS:
        ob = s.objects[name].evaluated_get(dg)
        assert ob.data.type == "ORTHO"
        inv = ob.matrix_world.normalized().inverted()
        direction = ob.matrix_world.to_quaternion() @ Vector((0,0,1))
        # Same horizontal/vertical framing as the 704x572 proof renders.
        half = ob.data.ortho_scale/2
        start, end = ob.data.clip_start, ob.data.clip_end
        exposed = 0.
        for a,b in segments:
            length = (b-a).length
            for u in (.125,.375,.625,.875):
                p = a.lerp(b,u)
                x,y,z = inv @ p
                depth = -z-start
                if (abs(x) <= half and abs(y) <= half*572/704 and NEAR < depth < end-start
                        and all(t.ray_cast(p+direction*depth,-direction,depth-NEAR)[0] is None for t in trees)):
                    exposed += length/4
        per_view[name] = exposed
    return per_view


def sample(s, dg, geo, f, masks):
    c, h, sk = [geo[n][0] for n in (COTTON, HOOD, ARMESH)]
    cverts,hverts,skin = c.points(),h.points(),sk.points()
    ct,ht,st = c.faces(),h.faces(),sk.faces()
    tc,th,ts = c.tree(),h.tree(),sk.tree()
    assert f != DENSE[0] or (closed(ct) and closed(ht) and closed(st))
    crossings = h.overlap(c)
    skh = h.overlap(sk)
    skc = c.overlap(sk)
    polylines = [witness([hverts[k] for k in ht[i]],[skin[k] for k in st[j]]) for i,j in skh]
    witnesses = [p for line in polylines for p in line]
    ext = [p for p in witnesses if not inside(p,tc)]
    checked = sorted(i for i,t in enumerate(ct) if masks[COTTON].intersection(t))
    touched = set(checked)
    pairs_touched = sorted((i,j) for i,j in skc if i in touched)
    side = {"cotton_self":0,"hood_self":0}
    for label, bv, tris in (("cotton_self",tc,ct), ("hood_self",th,ht)):
        side[label] = sum(i<j and not set(tris[i]).intersection(tris[j]) for i,j in bv.overlap(bv))
    segments = list(prior.seam(hverts,ht,cverts,ct,crossings))
    row = dict(cotton_hood_triangle_pairs=len(crossings), cotton_hood_seam_BU=sum((b-a).length for a,b in segments),
               skin_hood_triangle_pairs=len(skh), skin_hood_witnesses=len(witnesses),
               skin_hood_exterior_witnesses=len(ext),
               skin_hood_segments_exiting_cotton=sum(prior.segment_exits_solid(line,tc) for line in polylines),
               max_exterior_skin_hood_witness_BU=max((tc.find_nearest(p)[3] for p in ext),default=0.),
               min_skin_hood_witness_to_cotton_BU=min((tc.find_nearest(p)[3] for p in witnesses),default=None),
               cotton_patch_skin_triangle_pairs=pairs_touched, **side)
    # Candidate-only new bare skin is a different test from hood/skin seam burial.
    row["cotton_patch_vertex_nearest_raw_skin_BU"] = min(ts.find_nearest(cverts[i])[3] for i in masks[COTTON])
    if 250 <= f <= 294 and f*4 == int(f*4):
        depth, tri, bary = prior.interior_depth(hverts,ht,tc,(c.lo,c.hi),fine=True)
        row.update(sampled_hood_burial_in_cotton_BU=depth, deepest_hood_triangle=tri,
                   deepest_hood_barycentric_over_6=bary)
    if not crossings:
        row["contains_vertices"] = any(inside(p,tc) for p in hverts) or any(inside(p,th) for p in cverts)
        if f in STILLS:
            row["exact_disjoint_surface_gap_BU"] = prior.gap(hverts,ht,th,cverts,ct,tc)
    if f in STILLS:
        row["hood_v56_signed_BU"] = {
            n: t.find_nearest(hverts[56])[3]*(-1 if inside(hverts[56],t) else 1)
            for n,t in ((COTTON,tc),(ARMESH,ts))}
    others = {}
    ov, ot = [], []
    for name,(g,hidden) in geo.items():
        if name in {COTTON,HOOD,FLOOR} or hidden:
            continue
        if name != ARMESH:
            for actor, this in ((COTTON,c),(HOOD,h)):
                pairs = this.overlap(g)
                if pairs:
                    others[f"{actor} × {name}"] = len(pairs)
        if segments:
            offset = len(ov)
            ov.extend(g.world().tolist())
            ot.extend((g.tris+offset).tolist())
    row["other_contacts_triangle_pairs"] = others
    row["camera_exposed_crossing_BU"] = (
        camera_visibility(s,dg,segments,(tc,th,BVHTree.FromPolygons(ov,ot,all_triangles=True)))
        if segments else dict.fromkeys(CAMERAS,0.))
    return row


def collect(path, name, scratch):
    s = prior.open_scene(path)
    objects = sorted(s.objects,key=lambda ob:ob.name)
    specs = shapes([v.co.copy() for v in s.objects[HOOD].data.vertices])
    masks = {n:{i for _, deltas, _ in specs[n] for i,d in deltas if d.length} for n in ACTIONS}
    keys = saved_keys(s,specs) if name == "sleeve_pressure" else None
    static = scope(s) if name != "hood_only_study" else {}
    set_frame(s,1)
    meta = {}
    arrays = defaultdict(list)
    rows = {}
    for f in DENSE:
        set_frame(s,f)
        dg, geo, protect, fabrics = read_pose(s,objects,True)
        meta[f] = (protect,fabrics)
        if f in GATE and name != "hood_only_study":
            assert zero_keys(s,dg)
        for n in (*ACTIONS,ARMESH):
            g = geo[n][0]
            arrays[n].append(g.world())
            arrays[n+" triangles"].append(g.tris)
        rows[f] = sample(s,dg,geo,f,masks)
        if f in STILLS:
            print(name,f,rows[f]["cotton_hood_triangle_pairs"],
                  rows[f]["camera_exposed_crossing_BU"],flush=True)
    exterior, jumps = {}, []
    if name != "hood_only_study":
        for tag,(start,end) in PHASES.items():
            h = hashlib.sha256()
            frames = list(range(round(start*8),round(end*8)+1))
            for i in frames:
                set_frame(s,i/8)
                dg, _, _, fabric = read_pose(s,objects,False)
                assert zero_keys(s,dg),(tag,i/8)
                h.update(fabric.encode())
            exterior[tag] = {"hash":h.hexdigest(),"poses":len(frames)}
        for f in JUMPS:
            set_frame(s,f)
            dg, _, protect, fabric = read_pose(s,objects,True)
            if not GATE[0] < f < GATE[1]:
                assert zero_keys(s,dg)
            jumps.append((f,protect,fabric))
    polygons = {p.index: list(p.vertices) for p in s.objects[COTTON].data.polygons
                if masks[COTTON].intersection(p.vertices)}
    data = dict(sha256=sha(path), scope=static, static_profile=keys, patch_polygons=polygons,
                dense_hashes=meta, frames=rows,jumps=jumps,exterior=exterior)
    scratch.mkdir(exist_ok=True,parents=True)
    with gzip.open(scratch/f"{name}.json.gz","wt",encoding="utf-8") as file:
        json.dump(data,file,ensure_ascii=False)
    np.savez_compressed(scratch/f"{name}.npz",**arrays)


def write(path, data):
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n")


def extrema(points, which=max):
    return list(which(points,key=lambda x:x[1])) if points else None


def summarize(rows, span):
    subset = {f:r for f,r in rows.items() if span[0]<=f<=span[1]}
    peaks = {k:extrema([(f,r[k]) for f,r in subset.items() if r.get(k) is not None])
             for k in ("cotton_hood_triangle_pairs","cotton_hood_seam_BU","skin_hood_triangle_pairs",
                       "sampled_hood_burial_in_cotton_BU","max_exterior_skin_hood_witness_BU",
                       "cotton_self","hood_self")}
    depths = peaks["sampled_hood_burial_in_cotton_BU"]
    if depths:
        peaks["hood_burial_witness"] = [subset[depths[0]][k] for k in
                                       ("deepest_hood_triangle","deepest_hood_barycentric_over_6")]
    views = {}
    for n in CAMERAS:
        v = [(f,r["camera_exposed_crossing_BU"][n]) for f,r in subset.items()]
        views[n] = dict(mean_BU=sum(d for _,d in v)/len(v),peak_f_BU=extrema(v),
                        exposed_samples=sum(d>0 for _,d in v))
    return dict(samples=len(subset), crossing_samples=sum(r["cotton_hood_triangle_pairs"]>0 for r in subset.values()),
                no_crossing_but_contains_samples=sum(r.get("contains_vertices",False) for r in subset.values()),
                skin_hood_witnesses=sum(r["skin_hood_witnesses"] for r in subset.values()),
                skin_hood_exterior_witnesses=sum(r["skin_hood_exterior_witnesses"] for r in subset.values()),
                skin_hood_segments_exiting_cotton=sum(r["skin_hood_segments_exiting_cotton"] for r in subset.values()),
                min_skin_hood_witness_to_cotton_f_BU=extrema(
                    [(f,r["min_skin_hood_witness_to_cotton_BU"]) for f,r in subset.items()
                     if r["min_skin_hood_witness_to_cotton_BU"] is not None],min),
                min_patch_vertex_to_skin_f_BU=extrema(
                    [(f,r["cotton_patch_vertex_nearest_raw_skin_BU"]) for f,r in subset.items()],min),
                peaks_f_value=peaks,views=views)


def shape_metrics(a,b,name,mask):
    av,bv = (x[name].astype(np.float64) for x in (a,b))
    at,bt = (x[name+" triangles"] for x in (a,b))
    assert len(av) == len(bv) == len(DENSE)
    d = bv-av
    axis = np.arange(len(av))[:,None,None]
    avf,bvf = av[axis,at],bv[axis,at]  # Matching triangle indices for face-shape comparison.
    cross = lambda vv: np.cross(vv[:,:,1]-vv[:,:,0],vv[:,:,2]-vv[:,:,0])
    an,bn = map(cross,(avf,bvf))
    area0,area1 = (np.linalg.norm(n,axis=2) for n in (an,bn))
    dot = (an*bn).sum(2)/(area0*area1)
    def vol(vv):
        vv = vv-vv.mean((1,2),keepdims=True)
        return np.abs(np.einsum("...j,...j->...",vv[:,:,0],np.cross(vv[:,:,1],vv[:,:,2])).sum(1)/6)
    volume0,volume1 = vol(avf),vol(bv[axis,bt])
    step = np.linalg.norm(np.diff(d,axis=0),axis=2).max(1)
    displacement = np.linalg.norm(d,axis=2)
    moved = np.flatnonzero((displacement > 0).any(0)).tolist()
    dr = int(np.argmax(displacement.max(1)))
    ring_size = 12 if name == COTTON else 11
    def ring_areas(v):
        rings = v.reshape(len(v),-1,ring_size,3)
        rings = rings-rings.mean(2,keepdims=True)
        return np.linalg.norm(np.cross(rings,np.roll(rings,1,axis=2)).sum(2),axis=2)*.5
    rings = ring_areas(bv)/ring_areas(av)
    return dict(triangulation_mismatch_samples=int(np.any(at!=bt,axis=(1,2)).sum()),
                evaluated_moved_vertices=moved, exact_unchanged_vertices=len(av[0])-len(moved),
                max_outside_mask_delta_BU=float(displacement[:,sorted(set(range(len(av[0])))-mask)].max()),
                max_world_delta=dict(f=DENSE[dr],BU=float(displacement.max()),vertex=int(displacement[dr].argmax())),
                max_step_1_32_f_BU=extrema(list(zip(DENSE[1:],step.tolist()))),
                gate_adjacent_steps_BU=[float(step[0]),float(step[-1])],
                min_triangle_area_ratio_f=extrema(list(zip(DENSE,(area1/area0).min(1).tolist())),min),
                min_triangle_normal_dot_f=extrema(list(zip(DENSE,dot.min(1).tolist())),min),
                ring_area_ratio_min_max=[float(rings.min()),float(rings.max())],
                closed_volume_ratio_min_max=[float((volume1/volume0).min()),float((volume1/volume0).max())],
                closed_volume_at_stills_BU3={f:[float(volume0[DENSE.index(f)]),float(volume1[DENSE.index(f)])]
                                             for f in STILLS})


def hull_hits(a, b, data):
    """Conservative patch-vs-skin proof at each pose, independent of parity.

    Old and new polygon vertices bound every intermediate tessellation.
    Clip skin triangles against enclosing planes of the endpoint hull.
    Skipping a degenerate plane can only overcount possible hits.
    """
    av,bv = (x[COTTON].astype(np.float64) for x in (a,b))
    raw = a[ARMESH].astype(np.float64)
    idx = a[ARMESH+" triangles"]
    tri = raw[np.arange(len(raw))[:,None,None],idx]
    low,high = tri.min(2),tri.max(2)
    tolerance = 2e-6
    hits = []
    total_polygon_poses = 0
    for label,poly in data.items():
        ends = np.concatenate((av[:,poly],bv[:,poly]),axis=1)
        moving = np.any(av[:,poly]!=bv[:,poly],axis=(1,2))
        total_polygon_poses += int(moving.sum())
        use = np.all((low <= ends.max(1)[:,None,:]+tolerance) &
                     (high >= ends.min(1)[:,None,:]-tolerance),axis=2) & moving[:,None]
        first,second,third = np.asarray(list(combinations(range(2*len(poly)),3))).T
        for i in np.flatnonzero(use.any(1)):
            points = ends[i]
            normals = np.cross(points[second]-points[first],points[third]-points[first])
            lens = np.linalg.norm(normals,axis=1)
            normals = normals[lens>1e-12]/lens[lens>1e-12,None]
            # Support at the maximal projection in both directions makes
            # every plane enclosing, not just directions of true facets.
            normals = np.concatenate((normals,-normals))
            offsets = (points @ normals.T).max(0)+tolerance
            for j in np.flatnonzero(use[i]):
                q = list(tri[i,j])
                for normal,d in zip(normals,offsets):
                    z = [float(v@normal-d) for v in q]
                    if min(z)>0:
                        q = []
                        break
                    if max(z)<=0:
                        continue
                    clipped = []
                    for k,v in enumerate(q):
                        if (z[k]>0)!=(z[k-1]>0):
                            clipped.append(q[k-1]+(v-q[k-1])*(z[k-1]/(z[k-1]-z[k])))
                        if z[k]<=0:
                            clipped.append(v)
                    q = clipped
                if q:
                    hits.append([DENSE[i],int(label),int(j)])
    return dict(moved_polygon_poses=total_polygon_poses, plane_padding_BU=tolerance, potential_skin_hits=hits)


def compare(scratch, report):
    info = {}
    rows = {}
    for n in ROLES:
        with gzip.open(scratch/f"{n}.json.gz","rt",encoding="utf-8") as f:
            info[n] = json.load(f)
        rows[n] = {float(k):v for k,v in info[n]["frames"].items()}
    b,c = (info[n] for n in ROLES[:2])
    br,cr = (rows[n] for n in ROLES[:2])
    shape = {}
    with np.load(scratch/f"{ROLES[0]}.npz") as a, np.load(scratch/f"{ROLES[1]}.npz") as d:
        for n in ACTIONS:
            mask = {i for entry in c["static_profile"][n].values() for i in entry["changed_vertices"]}
            shape[n] = shape_metrics(a,d,n,mask)
        swept = hull_hits(a,d,c["patch_polygons"])
        # Vertex 56 belongs to hood ring 5. Project the ring onto its
        # two principal cross-section axes for a scale comparison.
        ring = a[HOOD][DENSE.index(287),55:66].astype(np.float64)
        ring -= ring.mean(0)
        _, _, axes = np.linalg.svd(ring,full_matrices=False)
        ring_spans = np.ptp(ring @ axes[:2].T,axis=0).tolist()
    new_skin, new_contacts, intensified = [], [], defaultdict(list)
    new_self = []
    for f in cr:
        x,y = br[f],cr[f]
        added = sorted(set(map(tuple,y["cotton_patch_skin_triangle_pairs"]))
                       -set(map(tuple,x["cotton_patch_skin_triangle_pairs"])))
        if added:
            new_skin.append([f,added])
        new_self.extend([f,k,x[k],y[k]] for k in ("cotton_self","hood_self") if y[k] > x[k])
        bx,cy = x["other_contacts_triangle_pairs"],y["other_contacts_triangle_pairs"]
        new_contacts.extend([f,n,v] for n,v in cy.items() if n not in bx)
        for n,v in cy.items():
            if n in bx and v>bx[n]:
                intensified[n].append([f,bx[n],v])
    protected_diffs = [f for f,(p,h) in b["dense_hashes"].items() if c["dense_hashes"][f][0] != p]
    repeat = {}
    expected = {float(k):tuple(v) for k,v in c["dense_hashes"].items()}
    jump_diffs = []
    for (f,bp,bg),(cf,cp,cg) in zip(b["jumps"],c["jumps"],strict=True):
        # Some protected baseline secondary evaluations are history-dependent.
        # Compare like traversal for protected objects; fabric must also match
        # the ordered scan and any previous visits to the same frame.
        if f != cf or bp != cp or (
                not GATE[0] < f < GATE[1] and bg != cg) or (
                f in expected and expected[f][1] != cg) or (f in repeat and repeat[f] != cg):
            jump_diffs.append(f)
        repeat[f] = cg
    results = {n:dict(sha256=info[n]["sha256"],pull=summarize(rows[n],WHOLE),
                      hold=summarize(rows[n],HOLD),anchors_and_proof_stills={
                          f:rows[n][f]
                          for f in STILLS}) for n in ROLES}
    diffs = [k for k in b["scope"] if c["scope"][k]!=b["scope"][k]]
    deep = -br[287]["hood_v56_signed_BU"][COTTON]
    skin_deep = -br[287]["hood_v56_signed_BU"][ARMESH]
    budget_c,budget_h = (shape[n]["max_world_delta"]["BU"] for n in (COTTON, HOOD))
    checks = {
        "stock static data and original actions":not diffs,
        "all other poses/rig/rod and garment transforms/visibility exact":not protected_diffs,
        "exterior gates exact incl direct jumps": b["exterior"]==c["exterior"] and not jump_diffs,
        "no movement outside shape masks":all(v["max_outside_mask_delta_BU"]==0 for v in shape.values()),
        "no new sampled garment counterpart starts":not new_contacts,
        "both fixed splice poses have positive cotton/hood gap":all(
            cr[f].get("exact_disjoint_surface_gap_BU",0)>0 and not cr[f].get("contains_vertices")
            for f in (250,294)),
        "no geometric cotton/hood crossing or containment":not any(
            r["cotton_hood_triangle_pairs"] or r.get("contains_vertices")
            for f,r in cr.items() if 250<=f<=294),
        "zero camera exposed crossing arc":not any(
            any(r["camera_exposed_crossing_BU"].values()) for f,r in cr.items() if 250<=f<=294),
        "skin/hood intersection remains buried":not any(
            r["skin_hood_exterior_witnesses"] or r["skin_hood_segments_exiting_cotton"] for r in cr.values()),
        "no new sampled proximal skin loss or patch skin crossing":not (new_skin or swept["potential_skin_hits"]),
        "no new sampled self crossing, flip or triangle collapse":not new_self and all(
            v["min_triangle_normal_dot_f"][1]>0 and v["min_triangle_area_ratio_f"][1]>.50
            for v in shape.values()),
    }
    measures = dict(blender=bpy.app.version_string, results=results, checks=checks, shape_metrics=shape,
                    dense_replay=dict(poses=len(DENSE),protected_diffs=protected_diffs,
                                      original_data_diffs=diffs,exterior=b["exterior"],
                                      direct_jump_frames=JUMPS,direct_jump_diffs=jump_diffs),
                    saved_profiles=c["static_profile"], newly_touched_skin_pairs=new_skin,
                    swept_cotton_patch_vs_arm=swept, increased_self_crossings=new_self,
                    new_other_contact_starts=new_contacts,
                    increased_existing_contact_counts={
                        n:dict(poses=len(v),worst_frame_before_after=max(v,key=lambda a:a[2]-a[1]))
                        for n,v in intensified.items()},
                    separation_limit_at_f287_BU=dict(hood_v56_base_burial_in_cotton=deep,
                        hood_v56_base_burial_in_raw_arm=skin_deep, max_patch_delta_cotton=budget_c,
                        max_patch_delta_hood=budget_h, guaranteed_remaining_burial_under_these_budgets=deep-budget_c-budget_h,
                        minimum_cotton_budget_with_hood_fixed_to_tested_budget=deep-budget_h,
                        minimum_hood_budget_with_cotton_fixed_to_tested_budget=deep-budget_c,
                        base_hood_ring5_principal_cross_section_spans=ring_spans,
                        candidate_hood_v56_in_cotton=cr[287]["hood_v56_signed_BU"][COTTON],
                        candidate_hood_v56_in_raw_arm=cr[287]["hood_v56_signed_BU"][ARMESH]))
    write(report,measures)
    # Per-sample evidence, without binary masks/hashes used only for cross-file comparison.
    with gzip.GzipFile(str(report.parent/"dense-frames.json.gz"),"wb",mtime=0) as z:
        z.write(json.dumps(rows,
                           ensure_ascii=False,separators=(",",":")).encode())
    print(json.dumps(checks,indent=2),flush=True)


def ablation(path, report):
    """Component attribution on the same verified-wrist candidate, never saved."""
    s = prior.open_scene(path)
    objects = sorted(s.objects,key=lambda ob:ob.name)
    specs = shapes([v.co.copy() for v in s.objects[HOOD].data.vertices])
    masks = {n:{i for _,ds,_ in specs[n] for i,d in ds if d.length} for n in ACTIONS}
    time_grid = (253.75, 254., 254.28125, 256.25, 259., 259.75, 264.34375,
                 268.46875, 269.25, 270., 272.625, 280., 285.5, 287., 288.625, 290.)
    variants = {}
    for label, mute in (("paired",None), ("cotton_off",COTTON), ("loaded_roll_off",HOOD)):
        for n in ACTIONS:
            for k in list(s.objects[n].data.shape_keys.key_blocks)[1:]:
                k.mute = (n == mute and k.name == specs[n][0][0])
        set_frame(s,1)
        grid = {}
        for f in time_grid:
            set_frame(s,f)
            dg, geo, _, _ = read_pose(s,objects,True)
            grid[f] = sample(s,dg,geo,f,masks)
        variants[label] = summarize(grid,WHOLE)
        variants[label]["frames"] = grid
    write(report,dict(blender=bpy.app.version_string, test="in-memory mute, no saved change",
                      candidate_sha256=sha(path), sample_frames=time_grid, variants=variants))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--scratch",type=Path,required=True)
    p.add_argument("--role",choices=ROLES)
    p.add_argument("--ablation",action="store_true")
    p.add_argument("--candidate",type=Path,default=OUTPUT)
    p.add_argument("--report",type=Path)
    args = p.parse_args(sys.argv[sys.argv.index("--")+1:])
    if args.ablation:
        assert args.report and not args.role
        ablation(args.candidate,args.report)
    elif args.role:
        path = dict(zip(ROLES,(BASE,args.candidate,STUDY),strict=True))[args.role]
        if args.role != "sleeve_pressure":
            assert sha(path) == (BASE_SHA if args.role == "wrist_base" else STUDY_SHA)
        collect(path,args.role,args.scratch)
    else:
        assert args.report
        compare(args.scratch,args.report)


if __name__ == "__main__":
    main()
