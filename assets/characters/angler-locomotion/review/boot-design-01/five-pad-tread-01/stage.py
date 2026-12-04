"""Stage one neutral tread on the approved rebuilt lasts; check and render the saved files."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
import math
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "collar-cap-02/angler-boot-collar-cap-02.blend"
LOCK = "2bf0fcafaae0390251b6a4f1bc91ae0a3040828d8056264bb35b3c3ff0a609cb"
PRIMARY = HERE.parent / "primary-shape-01/angler-boot-primary-shape-01.blend"
PRIMARY_LOCK = "f6106f229b2b62884759ced7338d6f63ab4771358f3f5625ab3bf29648263719"
NEW = HERE / "angler-boot-five-pad-tread-01.blend"
SOLE = "Sole • moulded arch notch ."
UPPER = "Boot upper • panelled last ."
CAP = "Boot cap • forefoot reinforcement ."
COLLAR = "Boot collar • structured padding ."
RIG = "Angler | skeleton"
SIDES = "RL"
EPS = 2e-6
# Opening half-width, chevron lead (+Y toward heel), bevel inset, depth.
# Two forefoot divisions, one wider waist division, one heel division.
CHANNELS = (
    (-.411, .020, -.028, .009, .022),
    (-.231, .021, -.033, .009, .023),
    ( .079, .047, -.016, .011, .025),
    ( .347, .023,  .022, .009, .022),
)
MARKED = (
    ("Walk", 2, "L heel / R forefoot"), ("Walk", 18, "R heel / L forefoot"),
    ("Run", 3, "R"), ("Run", 4, "R"), ("Run", 11, "L"), ("Run", 12, "L"),
    ("Sprint", 4, "R"), ("Sprint", 4.25, "R"),
    ("Sprint", 10, "L"), ("Sprint", 10.25, "L"),
)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def require(value, *context):
    if not value:
        raise RuntimeError(context)


def bind():
    bpy.data.objects[RIG].data.pose_position = "REST"
    bpy.context.view_layer.update()


def hide_collars():
    for side in SIDES:
        o = bpy.data.objects[COLLAR + side]
        o.hide_render = True
        for layer in bpy.context.scene.view_layers:
            if o.name in layer.objects:
                o.hide_set(True, view_layer=layer)


def cross(a, b):
    return float(a[0]*b[1] - a[1]*b[0])


def area2(loop):
    return sum(cross(a, b) for a, b in zip(loop, loop[1:] + loop[:1]))


def inset(loop, width):
    """Inward miter of the eight-sided channel mouth, preserving its sweep."""
    result = []
    require(area2(loop) > 0, "expected CCW groove")
    for i, b in enumerate(loop):
        u, v = (b - loop[i-1]).normalized(), (loop[(i+1) % len(loop)] - b).normalized()
        n, m = Vector((-u.y, u.x)), Vector((-v.y, v.x))
        result.append(b + width*(n + m)/(1 + n.dot(m)))
    return result


def rails(o):
    """Read exact underside sections and boundary from the locked sole, not Sole 03."""
    mesh = o.data
    sign = -1 if o.name.endswith("R") else 1
    bottom = [p for p in mesh.polygons if p.index % 8 == 7]
    require(len(bottom) == 33 and all(not p.use_smooth and p.normal.z < -.65 for p in bottom),
            "unexpected underside", o.name)
    edge_count = Counter(e for p in bottom for e in p.edge_keys)
    boundary = set(i for e, count in edge_count.items() if count == 1 for i in e)
    rows = defaultdict(list)
    for i in boundary:
        rows[mesh.vertices[i].co.y].append(i)
    rows = [sorted(ids, key=lambda i: sign*mesh.vertices[i].co.x) for _, ids in sorted(rows.items())]
    require([len(r) for r in rows] == [1] + [2]*32 + [1], "changed underside sections")
    loop = [r[0] for r in rows] + [r[1] for r in reversed(rows[1:-1])]
    planar = [Vector((sign*mesh.vertices[i].co.x, mesh.vertices[i].co.y)) for i in loop]
    require({tuple(sorted((a, b))) for a,b in zip(loop, loop[1:] + loop[:1])}
            == {e for e,k in edge_count.items() if k == 1}, "boundary differs")
    return mesh, sign, bottom, rows, loop, planar


def tread(o):
    src, sign, bottom, rows, loop, points = rails(o)
    idx = {v:i for i,v in enumerate(loop)}
    r = [(src.vertices[a].co.y, sign*src.vertices[a].co.x, sign*src.vertices[b].co.x,
          src.vertices[a].co.z) for a,b in ((s[0],s[-1]) for s in rows)]
    ys, los, his, zs = np.array(r).T
    require(all(src.vertices[s[0]].co.z == src.vertices[s[-1]].co.z for s in rows), "uneven row")
    edges = []
    # Add constraints only at actual base-profile slope breaks. Flat bearing parts
    # are free to triangulate around the cut; no extra loops through the side wall.
    slopes = np.diff(zs) / np.diff(ys)
    for j, s in enumerate(rows[1:-1], 1):
        if abs(slopes[j] - slopes[j-1]) > 1e-5:
            edges.append(tuple(idx[i] for i in s))
    opening_ids, floor_ids, levels, edge_levels = [], [], [0.]*len(points), {}
    faces = [list(reversed(range(len(loop)))) if area2(points) < 0 else list(range(len(loop)))]

    def loc(u, y):
        lo, hi = np.interp(y, ys, los), np.interp(y, ys, his)
        return Vector((lo + u*(hi - lo), y))

    for y, half, sweep, bevel, depth in CHANNELS:
        mouth = [
            loc(.050, y), loc(.137, y-half), loc(.490, y+sweep-half), loc(.863, y-half),
            loc(.950, y), loc(.863, y+half), loc(.490, y+sweep+half), loc(.137, y+half),
        ]
        floor = inset(mouth, bevel)
        require(area2(mouth) > area2(floor) > 0, "bad inset", o.name, y)
        for ring, level, stamps in ((mouth, 0., opening_ids), (floor, depth, floor_ids)):
            first = len(points)
            points.extend(ring)
            levels.extend([level]*len(ring))
            ids = list(range(first, len(points)))
            stamps.append(len(faces))
            faces.append(ids)
            # Explicit constraints expose unambiguous height labels where a
            # Y break line crosses the mouth or the level floor perimeter.
            for a, b in zip(ids, ids[1:] + ids[:1]):
                edge_levels[len(edges)] = level
                edges.append((a, b))

    xy, out_edges, tris, vi, ei, fi = delaunay_2d_cdt(points, edges, faces, 1, 1e-8)
    vertex_levels = defaultdict(set)
    for e, origins in zip(out_edges, ei):
        for k in origins:
            if k in edge_levels:
                for j in e:
                    vertex_levels[j].add(edge_levels[k])
    verts = [tuple(v.co) for v in src.vertices]
    remap = []
    for i, ((x,y), origins) in enumerate(zip(xy, vi)):
        require(len(origins) <= 1, "collapsed design edge", o.name, i)
        if origins:
            idx_in = origins[0]
            depth = levels[idx_in]
            if idx_in < len(loop):
                remap.append(loop[idx_in])
                continue
        else:
            require(len(vertex_levels[i]) == 1, "crossing groove levels", o.name, i)
            depth = next(iter(vertex_levels[i]))
        remap.append(len(verts))
        verts.append((sign*x, y, np.interp(y, ys, zs)+depth))
    require(all(len(t) == 3 and 0 in f for t, f in zip(tris, fi)), "outside original underside")

    removed = {p.index for p in bottom}
    keep = [p for p in src.polygons if p.index not in removed]
    preserved = [tuple(p.vertices) for p in keep]
    cut = [tuple(remap[i] for i in (t[::-1] if sign == 1 else t)) for t in tris]
    require(len(set(i for t in cut for i in t) & set(loop)) == len(loop), "lost protected lip")

    # A real replacement underside: no second skin or coplanar original surface.
    name = src.name
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], preserved + cut)
    require(not mesh.validate(), "invalid replacement mesh", o.name)
    require(len(src.materials) == len(src.uv_layers) == 1 and not src.has_custom_normals, o.name)
    for mat in src.materials:
        mesh.materials.append(mat)
    for p, old in zip(mesh.polygons, keep):
        p.use_smooth, p.material_index = old.use_smooth, old.material_index
    old = src.uv_layers[0]
    uv = mesh.uv_layers.new(name=old.name)
    sample, = {tuple(l.uv) for l in old.data}
    for p, orig in zip(mesh.polygons, keep):
        for i, j in zip(p.loop_indices, orig.loop_indices):
            uv.uv[i].vector = old.uv[j].vector
    for p in mesh.polygons[len(keep):]:
        for i in p.loop_indices:
            uv.uv[i].vector = sample
    uv.active_render, uv.active_clone = old.active_render, old.active_clone
    src_edges = {e.key: e for e in src.edges}
    for e in mesh.edges:
        if e.key in src_edges:
            prior = src_edges[e.key]
            e.use_seam, e.use_edge_sharp = prior.use_seam, prior.use_edge_sharp
            e.select = prior.select
    for a,b in zip(mesh.vertices, src.vertices):
        a.select = b.select
    for a,b in zip(mesh.polygons, keep):
        a.select = b.select
    groups = [(g.name, g.lock_weight) for g in o.vertex_groups]
    require(groups == [(f"foot.{o.name[-1]}", False)] and o.vertex_groups.active_index == 0, o.name)
    o.data = mesh
    bpy.data.meshes.remove(src)
    mesh.name = name
    group = o.vertex_groups[0] if o.vertex_groups else o.vertex_groups.new(name=groups[0][0])
    require(group.name == groups[0][0], o.name, group.name)
    group.add(list(range(len(verts))), 1., "REPLACE")
    mesh.update()

    channels = []
    for a, b in zip(opening_ids, floor_ids):
        ta = [t for t, f in zip(tris, fi) if a in f]
        tb = [t for t, f in zip(tris, fi) if b in f]
        require(tb and len(tb) < len(ta), "no real groove", o.name, a)
        channels.append(dict(opening_area_BU2=sum(abs(area2([xy[i] for i in t]))/2 for t in ta),
                             floor_area_BU2=sum(abs(area2([xy[i] for i in t]))/2 for t in tb),
                             floor_triangles=len(tb), bevel_triangles=len(ta)-len(tb)))
    return dict(protected_faces=len(keep), original_underside_faces=len(bottom),
                original_vertices_retained=len(verts)-(len(xy)-len(loop)),
                replacement_underside_triangles=len(cut), channels=channels)


def snap():
    ns = tuple(prefix+s for prefix in (SOLE, COLLAR) for s in SIDES)
    return (old.snap(ns),
            {n:old.obj(bpy.data.objects[n]) for n in ns},
            {n:old.mesh(bpy.data.objects[n]) for n in ns})


def evaluated(name, dg):
    o = bpy.data.objects[name].evaluated_get(dg)
    m = o.data
    m.calc_loop_triangles()
    v = np.array([tuple(o.matrix_world @ p.co) for p in m.vertices])
    t = np.array([tuple(p.vertices) for p in m.loop_triangles])
    return v,t


def projected_intervals(v, t, axis, yy):
    """Outer and any internal spans in slices of projected triangle union."""
    a = v[t][:,:,[axis,1]]
    los, his = a[:,:,1].min(1), a[:,:,1].max(1)
    out = []
    for y in yy:
        p = a[(los < y) & (y < his)]
        q = p[:,[1,2,0],:]
        mask = (p[:,:,1] < y) != (q[:,:,1] < y)
        p,q = p[mask],q[mask]
        x = p[:,0] + (q[:,0]-p[:,0]) * (y-p[:,1]) / (q[:,1]-p[:,1])
        spans = []
        for lo, hi in sorted(map(sorted, x.reshape(-1,2))):
            if spans and lo <= spans[-1][1]+1e-8:
                spans[-1][1] = max(hi, spans[-1][1])
            else:
                spans.append([lo, hi])
        out.append(np.array(spans))
    return out


def geometry(side, sv, st):
    o = bpy.data.objects[SOLE+side]
    bm = bmesh.new()
    bm.from_mesh(o.data)
    require(all(e.is_manifold and e.is_contiguous for e in bm.edges), "not a closed manifold", side)
    vol = bm.calc_volume(signed=True)
    remaining = set(bm.verts)
    done = [remaining.pop()]
    while done:
        for e in done.pop().link_edges:
            for v in e.verts:
                if v in remaining:
                    remaining.remove(v)
                    done.append(v)
    bm.free()
    require(not remaining and vol > 0, "not single/outward", side)
    only = {tuple((o.vertex_groups[g.group].name, g.weight) for g in v.groups) for v in o.data.vertices}
    require(only == {((f"foot.{side}",1.),)}, "not rigid", side, only)
    tree = BVHTree.FromPolygons(sv.tolist(), st.tolist(), all_triangles=True)
    sets = [set(t) for t in st]
    crosses = sum(i < j and not sets[i]&sets[j] for i,j in tree.overlap(tree))
    xyz = sv[st]
    a = np.linalg.norm(np.cross(xyz[:,1]-xyz[:,0],xyz[:,2]-xyz[:,0]),axis=1)/2
    require(crosses == 0 and a.min() > 1e-8, "crossing or degenerate", side, crosses, a.min())
    return dict(vertices=len(sv), triangles=len(st), connected_components=1, closed_oriented_manifold=True,
                weights=f"100% foot.{side}", signed_volume_BU3=vol, self_crossing_non_neighbor_pairs=crosses,
                smallest_triangle_area_BU2=float(a.min()))


def bearing(v,t,ids=None):
    if ids is None:
        ids = np.ones(len(v), dtype=bool)
    z = float(v[ids,2].min())
    on = ids & (v[:,2] <= z+EPS)
    p = v[on]
    xy = v[t[on[t].all(1)],:2]
    ab,ac = xy[:,1]-xy[:,0], xy[:,2]-xy[:,0]
    area = np.abs(ab[:,0]*ac[:,1] - ab[:,1]*ac[:,0]).sum()/2
    return dict(minZ_BU=z, tangent_vertex_count=len(p), tangent_XYZ_min_BU=p.min(0).tolist(),
                tangent_XYZ_max_BU=p.max(0).tolist(), planar_support_projected_area_BU2=float(area))


def cut_sections():
    # Eight marked bent-pose witnesses plus Walk loaded and opposite phase;
    # full quarter-frame sweeps test changed minima between native keys.
    for clip, last in (("Walk",33), ("Run",17), ("Sprint",13)):
        for k in range(4*(last-1)+1):
            yield clip, 1+k/4


def measure():
    bind()
    dg = bpy.context.evaluated_depsgraph_get()
    main = {}
    for side in SIDES:
        sv, st = evaluated(SOLE+side, dg)
        uv, ut = evaluated(UPPER+side, dg)
        cv, ct = evaluated(CAP+side, dg)
        local = np.array([tuple(v.co) for v in bpy.data.objects[SOLE+side].data.vertices])
        tree = BVHTree.FromPolygons(sv.tolist(), st.tolist(), all_triangles=True)
        # The buried lower upper ring already has a measured seat in Primary Shape
        # 01. Repeat all 32 top rays at the unmodified junction in the exact files.
        seating = []
        for x,y,z in uv[:32]:
            hit, *_ = tree.ray_cast((x,y,1), (0,0,-1))
            require(hit is not None, "seat missed sole", side, x, y)
            seating.append(float(hit.z-z))
        bins = {"forefoot":local[:,1] <= -.065+EPS, "heel":local[:,1] >= .277-EPS}
        ys = np.linspace(sv[:,1].min(), sv[:,1].max(), 2049)
        yy = (ys[:-1]+ys[1:])*.5
        proj = [projected_intervals(sv,st,axis,yy) for axis in (0,2)]
        xy_area = sum((s[:,1]-s[:,0]).sum() for s in proj[0])*(ys[1]-ys[0])
        data = dict(topology=geometry(side,sv,st),
                    visible_boot_triangles=dict(sole=len(st), upper=len(ut), cap=len(ct),
                                                total=len(st)+len(ut)+len(ct)),
                    numerical_plan_footprint_BU2=xy_area, upper_seat_depth_range_BU=[min(seating),max(seating)],
                    bind=dict(sole=bearing(sv,st), **{k:bearing(sv,st,ix) for k,ix in bins.items()}))
        main[side] = dict(data=data, proj=proj, seating=seating, bins=bins, v=sv, bottom_tree=tree)

    bpy.data.objects[RIG].data.pose_position = "POSE"
    native = {}
    for clip, frame in cut_sections():
        review.pose(clip, frame)
        dg = bpy.context.evaluated_depsgraph_get()
        row = {}
        for side in SIDES:
            v,t = evaluated(SOLE+side,dg)
            item = dict(sole=bearing(v,t), **{k:bearing(v,t,ix) for k,ix in main[side]["bins"].items()})
            row[side] = (v, item)
        native[clip,frame] = row
    return main, native


def profile(side,s0,s1):
    """Witness unchanged perimeter arch/spring and actual recesses and pad faces."""
    # Authored lip vertices in the approved section grid: toe tip, waist peak,
    # heel tip; first 264 positions are verified unchanged, including these three.
    contact0 = s0["data"]["bind"]["sole"]["minZ_BU"]
    contact1 = s1["data"]["bind"]["sole"]["minZ_BU"]
    heights = {k:[float(s["v"][i,2]-contact) for s,contact in ((s0,contact0),(s1,contact1))]
               for k,i in (("toe_tip",0),("waist_peak",148),("heel_tip",260))}
    sign = -1 if side == "R" else 1
    ray_sites = [(.52,-.525),(.55,-.354),(.52,-.15),(.47,.258),(.47,.436)]
    hits = []
    for label, probes in (
        ("pad", [(x,y,0.) for x,y in ray_sites]),
        ("channel", [(x,y+sweep,depth) for (y,_,sweep,_,depth),x in
                     zip(CHANNELS,(.55,.54,.48,.47))]),
    ):
        for x,y,expected in probes:
            z = []
            for s in (s0,s1):
                hit,*_ = s["bottom_tree"].ray_cast((sign*x,y,-1),(0,0,1))
                require(hit is not None, "missing underside ray", side, x, y, label)
                z.append(float(hit.z))
            require(abs(z[1]-z[0]-expected)<EPS, "unexpected cut depth", side,x,y,expected,z)
            hits.append(dict(kind=label,world_XY_BU=[sign*x,y],before_after_Z_BU=z,cut_depth_BU=z[1]-z[0]))
    return dict(perimeter_rise_above_bind_minZ_BU=heights, underside_ray_witnesses=hits)


def compare(a, b):
    main0, native0 = a
    main1, native1 = b
    desc = {}
    for side in SIDES:
        s0,s1 = main0[side],main1[side]
        n = len(s0["v"])
        require(np.array_equal(s0["v"],s1["v"][:n]), "original sole vertices moved", side)
        sides = {}
        for k,p,q in zip(("footprint_XY", "true_side_YZ"), s0["proj"],s1["proj"]):
            require(all(x.shape == y.shape for x,y in zip(p,q)), "outline component changed", side, k)
            sides[k+"_max_boundary_delta_BU"] = max(float(np.max(np.abs(x-y))) for x,y in zip(p,q))
            require(sides[k+"_max_boundary_delta_BU"] < EPS, "outline changed", side, k, sides)
        seat = float(np.max(np.abs(np.array(s0["seating"])-s1["seating"])))
        require(seat < EPS, "seat changed", side, seat)
        d0,d1 = s0["data"],s1["data"]
        support = d0["bind"]["sole"]["planar_support_projected_area_BU2"]
        support1 = d1["bind"]["sole"]["planar_support_projected_area_BU2"]
        probes = [("Bind", d0["bind"], d1["bind"])]
        for key in native0:
            v0,i0 = native0[key][side]
            v1,i1 = native1[key][side]
            require(np.array_equal(v0,v1[:n]), "original sole vertices moved in native pose", side,key)
            probes.append((f"{key[0]} f{key[1]:g}", i0,i1))
        max_z, max_bounds = {}, {}
        for k in ("sole","forefoot","heel"):
            max_z[k] = max((abs(i0[k]["minZ_BU"]-i1[k]["minZ_BU"]), name) for name,i0,i1 in probes)
            max_bounds[k] = max((max(abs(x-y) for edge in ("min","max") for x,y in
                                           zip(i0[k][f"tangent_XYZ_{edge}_BU"],i1[k][f"tangent_XYZ_{edge}_BU"])), name)
                                for name,i0,i1 in probes)
            require(max_z[k][0] < EPS and max_bounds[k][0] < EPS,
                    "changed sampled bearing extrema", side, k, max_z[k],max_bounds[k])
        desc[side] = dict(**sides, upper_seat_max_delta_BU=seat, maximum_contact_minZ_delta_BU=max_z,
                          maximum_contact_tangent_bounds_delta_BU=max_bounds,
                          bind_support_area_change_BU2=support1-support,
                          bind_support_area_change_percent=(support1/support-1)*100,
                          profile=profile(side,s0,s1),
                          control=d0, candidate=d1)
    return desc


def stage():
    require(digest(BASE) == LOCK and digest(PRIMARY) == PRIMARY_LOCK, "input hash mismatch")
    old.load(PRIMARY)
    primary = {p+s:old.mesh(bpy.data.objects[p+s]) for s in SIDES for p in (SOLE,UPPER)}
    old.load(BASE)
    require(all(old.mesh(bpy.data.objects[n]) == m for n,m in primary.items()),
            "02 source not the approved Primary Shape 01 upper/sole")
    hide_collars()
    frozen, wrappers, meshes = snap()
    control = measure()
    old.load(BASE)
    hide_collars()
    recipe = {s:tread(bpy.data.objects[SOLE+s]) for s in SIDES}
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(NEW), compress=True)
    old.load(NEW)
    frozen1, wrappers1, meshes1 = snap()
    require(frozen == frozen1 and wrappers == wrappers1, "protected snapshot or wrapper changed")
    require(all(meshes[COLLAR+s] == meshes1[COLLAR+s] for s in SIDES), "collar geometry changed")
    for side in SIDES:
        n = SOLE+side
        m0,m1 = meshes[n],meshes1[n]
        keep_ids = [i for i in range(len(m0[7])) if i % 8 != 7]
        keep = [m0[7][i] for i in keep_ids]
        require(tuple(keep) == m1[7][:len(keep)], "protected deck/chamfer/wall face changed", side)
        require(m0[:2] == m1[:2] and m0[3:5] == m1[3:5] and
                [u[:3] for u in m0[2]] == [u[:3] for u in m1[2]], "sole contract changed", side)
        starts = [0]
        for p in m0[7]:
            starts.append(starts[-1]+len(p[0]))
        keep_uv = tuple(uv for j in keep_ids for uv in m0[2][0][3][starts[j]:starts[j+1]])
        require(keep_uv == m1[2][0][3][:len(keep_uv)], "protected face UV changed", side)
    candidate = measure()
    result = compare(control,candidate)
    old.load(BASE)
    hide_collars()
    for side in SIDES:
        tread(bpy.data.objects[SOLE+side])
        require(old.mesh(bpy.data.objects[SOLE+side]) == meshes1[SOLE+side], "rebuild differs", side)
    payload = dict(control_sha256=LOCK, primary_shape_sha256=PRIMARY_LOCK, candidate_sha256=digest(NEW),
                   script_sha256=digest(Path(__file__)), blender=bpy.app.version_string,
                   rebuilt_sole_mesh_snapshot_sha256=sha256(json.dumps({SOLE+s:meshes1[SOLE+s] for s in SIDES},
                                                          sort_keys=True).encode()).hexdigest(),
                   scope="Only the two outsole underside surfaces changed; rejected collars hidden in both. "
                         "Primary Shape uppers and the approved tapered caps. No ankle edits.",
                   channels=recipe, views=VIEWS, per_side=result,
                   native_sample_schedule="Both feet, Walk f1–33, Run f1–17, Sprint f1–13; "
                                          "step .25 frame (24 fps). Plus bind.",
                   native_pose_count=len(candidate[1]),
                   bearing_method="Regional minimum in the local sole sections Y <= -.065 (forefoot) and "
                                  "Y >= .277 (heel), with 2e-6 BU tolerance; reported coordinates are world. "
                                  "Area is world XY projection of triangles with all 3 vertices within "
                                  "2e-6 BU of the tested regional minZ, not pressure or forced floor contact.",
                   protected_checks=["exact source hashes", "saved snapshot of protected objects/meshes, "
                                     "armatures, actions, materials, atlas, sockets and scene",
                                     "original wall/chamfer/deck faces and all sole vertices retained",
                                     "rebuild matches reopened sole mesh snapshots"],
                   marked_native_samples=[dict(clip=a, frame=f, attention=w,
                                              by_side={s:dict(control=control[1][a,f][s][1],
                                                              candidate=candidate[1][a,f][s][1]) for s in SIDES})
                                          for a,f,w in MARKED])
    (HERE/"measurements.json").write_text(json.dumps(payload,indent=2)+"\n")
    print("Saved and verified:", payload["candidate_sha256"])


VIEWS = {
    "floor-up": ((0,-.06,0),(0,0,-7),(680,510),2.04),
    "true-side": ((.525,-.056,.35),(7,0,0),(680,375),1.42),
}


def render(folder):
    data = json.loads((HERE/"measurements.json").read_text())
    require(digest(BASE)==LOCK and digest(NEW)==data["candidate_sha256"], "render inputs changed")
    require(digest(Path(__file__))==data["script_sha256"], "render script differs")
    folder.mkdir(parents=True, exist_ok=True)
    for label,path in (("control",BASE),("candidate",NEW)):
        for k,(target, direction, (w,h), span) in VIEWS.items():
            old.load(path)
            hide_collars()
            bind()
            s,cam = review.setup()
            visible = {p+side for p in (SOLE,UPPER,CAP) for side in (SIDES if k=="floor-up" else "L")}
            for o in s.objects:
                if o.type == "MESH" and o.name not in visible:
                    o.hide_render = True
            if k == "true-side":
                review.render(s,cam,folder/f"{label}-{k}.png",target,direction,w,h,span)
            else:
                s.display.shading.studiolight_rotate_z = 0.
                cam.location = Vector(target)+Vector(direction)
                cam.rotation_euler = (math.pi,0,0)  # -Z vantage, toes up
                cam.data.type = "ORTHO"
                cam.data.ortho_scale = span
                s.render.resolution_x,s.render.resolution_y = w,h
                s.render.filepath = str(folder/f"{label}-{k}.png")
                bpy.ops.render.render(write_still=True)


def sheets(folder):
    from PIL import Image, ImageChops, ImageDraw, ImageFont
    for k,(title,sub) in {
        "floor-up": ("Five-pad tread 01 / floor-up",
                     "Bind · true underside (-Z), both boots, toes up · matched Blender clay"),
        "true-side": ("Five-pad tread 01 / true side",
                      "Bind · true outer side (+X), isolated left boot · matched Blender clay"),
    }.items():
        panels = [Image.open(folder/f"{label}-{k}.png").convert("RGB") for label in ("control","candidate")]
        if k == "true-side":
            print("True-side raw RGB differs in bounding box:", ImageChops.difference(*panels).getbbox())
        w,h = panels[0].size
        result = Image.new("RGB",(2*w+54,h+129),"#1e282b")
        d = ImageDraw.Draw(result)

        def write(x,y,text,size,bold=False):
            font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans"+
                                      ("-Bold" if bold else "")+".ttf", size)
            d.text((x,y),text,fill="#f1f3ec" if bold else "#c3d0d1",font=font)

        write(20,12,title,25,True)
        write(20,46,sub,15)
        write(20,67,"Approved rebuilt sole/upper + tapered cap; rejected collars hidden in both.",15)
        write(20,93,"CONTROL / SMOOTH REBUILT SOLE",15,True)
        write(w+34,93,"CANDIDATE / FOUR RECESSED CHANNELS",15,True)
        for i,image in enumerate(panels):
            result.paste(image,(20+i*(w+14),113))
        result.save(HERE/f"{k}.png",optimize=True)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "sheets":
        sheets(Path(sys.argv[2]))
    else:
        import bmesh
        import bpy
        from mathutils import Vector
        from mathutils.bvhtree import BVHTree
        from mathutils.geometry import delaunay_2d_cdt
        import numpy as np
        sys.dont_write_bytecode = True
        sys.path.insert(0, str(HERE.parent/"blockout"))
        import check as old
        import review
        args = sys.argv[sys.argv.index("--")+1:]
        if args[0] == "stage":
            stage()
        elif args[0] == "render":
            render(Path(args[1]))
        else:
            raise ValueError(args)
