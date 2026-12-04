"""One fit on the locked Five-pad Tread source; Blender only, no styling or export."""
from collections import Counter
from hashlib import sha256
import json
from math import acos, radians, sin, cos
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BASE = ROOT / "five-pad-tread-01/angler-boot-five-pad-tread-01.blend"
OUT = HERE / "angler-boot-fastening-fit-01.blend"
LOCK = "d1da64b8f0bb0f93417d45975c98352fa366e431ddc2e6ce15bc631ccb543687"
PINS = {
    "fastening-trials/trials.py": "08026a436be2bb25e9370a84e3747ba149bede9b231e5cdeaa93ca80cdc6546a",
    "fastening-trials/measurements.json": "8e142ae2b46f0bcfa704022f0eb4391b9586817e007ef95d0d2e6fe022922664",
    "fastening-trials/neutral-context.png": "415d491bcdc17004fe60d16ae26b34eae5271e4c233b700ada98b07bf0670a1d",
    "blockout/check.py": "b522582423e602b626b14271cebd61d4451d5012c6fe73327b6be40e8dbac1ab",
    "blockout/build.py": "ae3fa215e5ccd3c3a93304cf6084889263d8fa9ac605d8b75ec285305b79deb7",
    "blockout/review.py": "acba056e5c9db63c5af62b035310bbbbc1d66476925a709ec224783d837d9808",
    "sole-03/angler-boot-sole-03.blend": "88398be27120b7e490609ba382a62423a75e8f307fad3847965a779a7acb8511",
}
ROLES = ("instep strap", "square buckle")
SIDES = "RL"
UPPER = "Boot upper • panelled last ."
CAP = "Boot cap • forefoot reinforcement ."
SOLE = "Sole • moulded arch notch ."
RIG = "Angler | skeleton"
MARKED = (3, 4, 11, 12)
RUN_VIEWS = (510, 510, 1.39)
BIND_VIEWS = (650, 438, 2.56)


def name(role, side):
    return f"Boot fit 01 • {role} .{side}"


FAST = tuple(name(role, side) for side in SIDES for role in ROLES)


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def load(path):
    old.load(path)
    assert (bpy.context.scene.render.fps, bpy.context.scene.render.fps_base) == (24, 1)


def check_inputs():
    assert digest(BASE) == LOCK
    for p, h in PINS.items():
        assert digest(ROOT/p) == h, p


def get_reference():
    # Reconstruct only A on its locked host. No legacy fastening is copied as geometry.
    _, a_meshes = tr.load("raised")
    a = json.loads((ROOT/"fastening-trials/measurements.json").read_text())["variants"]["raised"]
    assert tr.content_hash(a_meshes) == a["geometry_sha256"]
    result = {}
    for side in SIDES:
        n = tr.name(ROLES[1], side)
        h = tr.content_hash(a_meshes[n])
        assert h == a["parts"][n], n
        g = tr.Geo(bpy.data.objects[n], world=False)
        result[side] = (g.x.copy(), a_meshes[n][7], h)
    return result


def clone_template(role, side):
    o = bpy.data.objects[tr.name(role, side)]
    assert o.hide_render and o.hide_get() and not o.hide_viewport
    c = o.copy()
    c.name = name(role, side)
    for collection in o.users_collection:
        collection.objects.link(c)
    c.data = o.data.copy()
    c.data.name = c.name
    c.hide_render = False
    for layer in bpy.context.scene.view_layers:
        if c.name in layer.objects:
            c.hide_set(False, view_layer=layer)
    assert c.name in bpy.context.scene.objects
    return c


def strap(side):
    """Broad diagonal strip over a radial saddle. Upper's own skin follows the wings."""
    upper = bpy.data.objects[UPPER + side]
    surface = tr.Geo(upper, world=False)
    sign = -1 if side == "R" else 1
    widx = upper.vertex_groups[f"shin.{side}"].index
    weights = np.array([next((g.weight for g in v.groups if g.group == widx), 0.)
                        for v in upper.data.vertices])
    qs = np.linspace(-1., 1., 21)
    ts = tr.WIDTH
    coords, ws, anchors, faces = [], [], [], []
    width = len(ts)
    size = len(qs)*width
    for q in qs:
        # Toe-ward on the inner end, heel-ward on the outer end (mirrored in X).
        angle = radians(q*(78 if q < 0 else 85))
        outward = Vector((sign*sin(angle), 0, cos(angle)))
        for t in ts:
            y = -.286 + .032*q + .060*q*q + t*.096*(1-.20*q**6)
            axis = Vector((sign*.503, y, .228))
            p, _, tri, _ = surface.hit(axis + .9*outward, -outward, .9)
            assert p is not None, (side,q,t)
            ids = surface.t[tri]
            a,b,c = surface.x[ids]
            u,v = np.linalg.lstsq(np.stack((b-a,c-a),axis=1),np.array(p)-a,rcond=None)[0]
            bary = np.array((1-u-v,u,v))
            w = float(np.clip(bary @ weights[ids],0,1))
            edge = min(1., (1-abs(t))/.12, (1-abs(q))/.10)
            lift = .005 + .014*edge
            coords.append(p+outward*float(lift))
            anchors.append(dict(ids=ids.tolist(), bary=bary.tolist(), bind_outward=tuple(outward)))
            ws.append(w)
    back = []
    for p, a in zip(coords,anchors):
        anchor = Vector(np.array(a["bary"]) @ surface.x[a["ids"]])
        back.append(anchor - .012*Vector(a["bind_outward"]))
    for i in range(len(qs)-1):
        for j in range(width-1):
            k = i*width+j
            f = (k,k+width,k+width+1,k+1)
            faces.extend((f,tuple(v+size for v in reversed(f))))
    rim = list(range(width)) + [i*width+width-1 for i in range(1,len(qs))]
    rim += list(range(size-2,size-width-1,-1)) + [i*width for i in range(len(qs)-2,0,-1)]
    faces += [(a,b,b+size,a+size) for a,b in zip(rim,rim[1:]+rim[:1])]
    obj = clone_template(ROLES[0],side)
    tr.replace_mesh(obj,coords+back,faces,ws+ws,True)
    return obj, anchors, ws


def height(surface, xy):
    x,y = xy
    p,_,_,_ = surface.hit((x,y,1.5),(0,0,-1))
    assert p is not None, xy
    return p.z


def normal(xyz):
    x,y,z = np.asarray(xyz).T
    a,b,_ = np.linalg.lstsq(np.stack((x,y,np.ones(len(x))),axis=1),z,rcond=None)[0]
    return Vector((-a,-b,1.)).normalized()


def ring_area(ring):
    p = ring - ring.mean(0)
    return float(np.linalg.norm(np.cross(p,np.roll(p,-1,axis=0)).sum(0))/2)


def pair_dist(xyz):
    return np.linalg.norm(xyz[:,None]-xyz[None,:],axis=-1)


def buckle(side, ref, leather):
    xyz, polys, ref_hash = ref
    skin = tr.Geo(leather, world=False)
    sign = -1 if side == "R" else 1
    base_ids = list(range(8))+list(range(40,48))
    p = xyz[base_ids]
    mid = xyz[24:32].mean(0)
    centre = np.array((sign*.503,-.286))
    n0 = normal(p)
    n1 = normal([[*(xy+centre-mid[:2]),height(skin,xy+centre-mid[:2])] for xy in p[:,:2]])
    rot = n0.rotation_difference(n1)
    m = np.array(rot.to_matrix())
    assert abs(np.linalg.det(m)-1.) < 1e-6
    coords = (xyz-mid) @ m.T + np.array((*centre,0.))
    need = [height(skin,(x,y))-z for x,y,z in coords[base_ids]]
    # Fixed relief seat: median of underside witnesses, with a shallow .004 BU grip.
    # No wardrobe measurements or motion-driven offsets are used to pick the placement.
    coords[:,2] += np.median(need) - .004
    o = clone_template(ROLES[1],side)
    tr.replace_mesh(o,coords,[row[0] for row in polys],[0.]*len(coords),False)
    fitted = tr.Geo(o,world=False).x
    assert [tuple(p.vertices) for p in o.data.polygons] == [row[0] for row in polys]
    delta = float(abs(pair_dist(xyz)-pair_dist(fitted)).max())
    assert delta < 3e-7
    assert abs(ring_area(xyz[24:32])-ring_area(fitted[24:32])) < 5e-8
    return dict(A_reference_part_sha256=ref_hash, rigid_pair_distance_max_delta_BU=delta,
                A_and_fitted_aperture_vector_area_BU2=[ring_area(a[24:32]) for a in (xyz,fitted)],
                A_and_fitted_outer_width_BU=[float(pair_dist(a[8:16]).max()) for a in (xyz,fitted)],
                A_and_fitted_aperture_perimeter_BU=[
                    float(np.linalg.norm(a[24:32]-np.roll(a[24:32],-1,axis=0),axis=1).sum())
                    for a in (xyz,fitted)],
                aperture_clear_side_lengths_A_and_fitted_BU=[
                    np.linalg.norm(a[24:32]-np.roll(a[24:32],-1,axis=0),axis=1).tolist()
                    for a in (xyz,fitted)],
                A_bind_XYZ_AABB_BU=tr.bounds(xyz), fitted_bind_XYZ_AABB_BU=tr.bounds(fitted),
                rotation_matrix=m.tolist(), rotation_angle_degrees=float(acos(np.clip((np.trace(m)-1)/2,-1,1))*180/np.pi),
                translation_BU=(np.array((*centre,np.median(need)-.004))-m@mid).tolist(),
                fitted_instep_normal=tuple(n1))


def hidden_contract():
    hidden = []
    for s in SIDES:
        for n in [tr.name(role,s) for role in (*ROLES,"faceted toe cap","heel loop")] + [
            "Boot collar • structured padding ."+s, "Boot Cuff ."+s
        ]:
            o = bpy.data.objects[n]
            assert o.hide_render and o.hide_get(), n
            hidden.append(n)
    return hidden


def protected_pose(dg):
    h = sha256()
    for o in sorted(bpy.context.scene.objects,key=lambda a:a.name):
        if o.type == "MESH" and o.name not in FAST:
            a = o.evaluated_get(dg)
            h.update(o.name.encode())
            h.update(np.array([tuple(a.matrix_world @ p.co) for p in a.data.vertices],dtype="<f4").tobytes())
    for b in bpy.data.objects[RIG].evaluated_get(dg).pose.bones:
        h.update(b.name.encode())
        h.update(np.array(b.matrix,dtype="<f4").tobytes())
    return h.hexdigest()


def topology(o):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    assert all(e.is_manifold and e.is_contiguous for e in bm.edges), o.name
    v = bm.calc_volume(signed=True)
    remaining = set(bm.verts)
    todo = [remaining.pop()]
    while todo:
        for e in todo.pop().link_edges:
            for p in e.verts:
                if p in remaining:
                    remaining.remove(p)
                    todo.append(p)
    assert not remaining and v > 0, o.name
    bm.free()
    d = o.data
    d.calc_loop_triangles()
    w = [{o.vertex_groups[g.group].name:g.weight for g in p.groups} for p in d.vertices]
    side = o.name[-1]
    assert all(abs(sum(row.values())-1) < 1e-6 for row in w)
    assert all(set(row) <= {f"foot.{side}",f"shin.{side}"} for row in w)
    if o.name == name(ROLES[1],side):
        assert all(row == {f"foot.{side}":1.} for row in w)
    shins = [row.get(f"shin.{side}",0.) for row in w]
    return dict(vertices=len(d.vertices), triangles=len(d.loop_triangles),
                closed_oriented_manifold=True, connected_components=1, signed_volume_BU3=v,
                shin_weight_range=[min(shins),max(shins)], mixed_foot_shin_vertices=sum(0<w<1 for w in shins),
                mesh_sha256=tr.content_hash(old.mesh(o)))


def wardrobe(n):
    return n.startswith(tr.GARMENTS+("Denim •",))


def cut_probes(g, n, other, view):
    """Prior diagnostic's intersection-segment/occlusion test, retaining marker XYZ."""
    a,b = g[n],g[other]
    pairs = a.b.overlap(b.b) if a.intersects_bbox(b) else []
    visible = []
    counts = Counter()
    for i,j in sorted(pairs):
        ends = []
        x,y = [[Vector(p) for p in obj.x[obj.t[k]]] for obj,k in ((a,i),(b,j))]
        for t,oth in ((x,y),(y,x)):
            for p,q in zip(t,t[1:]+t[:1]):
                axis = q-p
                hit = intersect_ray_tri(*oth,axis,p,True)
                if hit is not None and -5e-6 <= (hit-p).dot(axis.normalized()) <= axis.length+5e-6:
                    if not any((hit-e).length < 5e-6 for e in ends):
                        ends.append(hit)
        if len(ends) != 2:
            counts["no stable cut segment"] += 1
            continue
        for v in (.18,.50,.82):
            hit = ends[0].lerp(ends[1],v)
            dist,front = min(tr.first_hit(g,hit,view),default=(0,None))
            if front in (n,other) and abs(dist-5)<.00015:
                visible.append(hit)
                counts["visible crossing"] += 1
            else:
                counts["occluded by "+(front or "no hit")] += 1
    return dict(pairs=len(pairs), outer_view_crossing_probes=dict(counts)),visible


def markers(points):
    if not points:
        return []
    p = np.array(points)
    first = int(np.linalg.norm(p-p.mean(0),axis=1).argmin())
    j = int(np.linalg.norm(p-p[first],axis=1).argmax())
    return [p[first].tolist()] + ([p[j].tolist()] if np.linalg.norm(p[first]-p[j]) > .055 else [])


def foot_transform(side, dg):
    rig = bpy.data.objects[RIG].evaluated_get(dg)
    p = rig.pose.bones[f"foot.{side}"]
    return np.array(rig.matrix_world @ p.matrix @ p.bone.matrix_local.inverted() @ rig.matrix_world.inverted())


def stability(g, side, anchors, bind_xyz, dg):
    strap_n,buckle_n = (name(r,side) for r in ROLES)
    leather,hoop,u = (g[n] for n in (strap_n,buckle_n,UPPER+side))
    size = len(anchors)
    u_mid = np.array([np.array(a["bary"])@u.x[a["ids"]] for a in anchors])
    axis = leather.x[:size]-leather.x[size:]
    thickness = np.linalg.norm(axis,axis=1)
    axis /= thickness[:,None]
    top = np.sum((leather.x[:size]-u_mid)*axis,axis=1)
    back = np.sum((leather.x[size:]-u_mid)*axis,axis=1)
    foot = foot_transform(side,dg)
    expected = bind_xyz[buckle_n]@foot[:3,:3].T + foot[:3,3]
    err = float(np.linalg.norm(hoop.x-expected,axis=1).max())
    assert err < 3e-6, (side,err)
    edges = np.unique(np.sort(np.concatenate([leather.t[:,[0,1]],leather.t[:,[1,2]],leather.t[:,[0,2]]]),axis=1),axis=0)
    edge_len = lambda p: np.linalg.norm(p[edges[:,0]]-p[edges[:,1]],axis=1)
    e = edge_len(leather.x)/edge_len(bind_xyz[strap_n])
    area = lambda a: np.linalg.norm(np.cross(a[:,1]-a[:,0],a[:,2]-a[:,0]),axis=1)/2
    ar = area(leather.x[leather.t])/area(bind_xyz[strap_n][leather.t])
    return dict(buckle_foot_transform_max_error_BU=err,
                buckle_pair_distance_max_delta_BU=float(abs(pair_dist(hoop.x)-pair_dist(bind_xyz[buckle_n])).max()),
                strap_edge_length_ratio_range=[float(e.min()),float(e.max())],
                strap_tri_area_ratio_range=[float(ar.min()),float(ar.max())],
                strap_shell_span_range_BU=[float(thickness.min()),float(thickness.max())],
                strap_top_above_paired_upper_range_BU=[float(top.min()),float(top.max())],
                strap_back_above_paired_upper_range_BU=[float(back.min()),float(back.max())],
                strap_back_witnesses_outside_upper=int((back > 2e-5).sum()))


def sample(path, anchors=None):
    load(path)
    fitted = anchors is not None
    rows,locks,views = {},{},{}
    bind_xyz = {}
    for action,f in tr.POSES:
        tr.set_pose(action,f)
        tag = tr.frame_tag(action,f)
        dg = bpy.context.evaluated_depsgraph_get()
        locks[tag] = protected_pose(dg)
        g = tr.geo_set(dg)
        if fitted and action == "Bind":
            bind_xyz = {n:g[n].x.copy() for n in FAST}
        marked = "R" if f<8 else "L"
        if action == "Run":
            up = g[UPPER+marked]
            views[tag] = dict(target=((up.lo+up.hi)/2).tolist(),direction=tr.run_direction(f,marked))
        row = rows[tag] = {}
        for side in SIDES:
            host = [p+side for p in (UPPER,CAP,SOLE)]
            fit = [name(r,side) for r in ROLES]
            item = row[side] = {"host": {}, "fastening": {}}
            direction = tr.bind_direction("front") if action == "Bind" else tr.run_direction(f,side)
            view = Vector(direction).normalized()
            for n in host:
                summary = dict(triangles=len(g[n].t), bounds=tr.bounds(g[n].x), wardrobe={})
                item["host"][n] = summary
                for other in g:
                    if not wardrobe(other):
                        continue
                    d,pts = cut_probes(g,n,other,view)
                    if d["pairs"]:
                        summary["wardrobe"][other] = dict(**d, mark_xyz_BU=markers(pts))
            if not fitted:
                continue
            item["stability"] = stability(g,side,anchors[side],bind_xyz,dg)
            if action == "Bind":
                alias = {tr.name(ROLES[FAST.index(n)%2],n[-1]) if n in FAST else n:x for n,x in g.items()}
                item["aperture"] = {v:tr.projections(alias,side,"raised",tr.bind_direction(v))
                                    for v in ("front","three-quarter")}
            for role,n in zip(ROLES,fit):
                s = item["fastening"][role] = dict(
                    triangles=len(g[n].t), bounds=tr.bounds(g[n].x),
                    self_crossing_pairs=tr.self_cross(g[n]), wardrobe={}, projected_without_contact={},
                    intentional_seating={}, other_boot_contact={}, own_host_non_seat={})
                for other,x in g.items():
                    if n == other:
                        continue
                    if other in [p+t for p in (UPPER,CAP,SOLE) for t in SIDES] or other in FAST:
                        seat = ((role == ROLES[0] and other == UPPER+side) or
                                other == name(ROLES[ROLES.index(role)^1],side))
                        bucket = ("other_boot_contact" if other[-1] != side else
                                  "intentional_seating" if seat else "own_host_non_seat")
                    else:
                        bucket = "wardrobe"
                    if d := tr.contact(g[n],x):
                        if bucket != "intentional_seating":
                            cut,pts = cut_probes(g,n,other,view)
                            assert cut["pairs"] == d["pairs"]
                            d.update(cut, mark_xyz_BU=markers(pts))
                        s[bucket][other] = d
                    elif bucket == "wardrobe" and wardrobe(other):
                        if projected := tr.projected_without_contact(g[n],x,view):
                            s["projected_without_contact"][other] = projected
    return rows,locks,views


def stage():
    check_inputs()
    ref = get_reference()
    load(BASE)
    snap = old.snap(())
    hidden = hidden_contract()
    saved_frame = bpy.context.scene.frame_current, bpy.context.scene.frame_subframe
    saved_mode = bpy.data.objects[RIG].data.pose_position
    tr.set_pose("Bind",0)
    anchors, placement, weights = {},{},{}
    for side in SIDES:
        o, anchors[side], w = strap(side)
        placement[side] = buckle(side,ref[side],o)
        weights[side] = dict(foot_only_top_vertices=sum(v < 1e-7 for v in w),
                             mixed_top_vertices=sum(1e-7 <= v < 1-1e-7 for v in w),
                             shin_share_range=[min(w),max(w)])
    bpy.data.objects[RIG].data.pose_position = saved_mode
    bpy.context.scene.frame_set(saved_frame[0],subframe=saved_frame[1])
    bpy.context.view_layer.update()
    assert old.snap(FAST) == snap
    expected = {n: old.mesh(bpy.data.objects[n]) for n in FAST}
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT),compress=True)
    load(OUT)
    assert old.snap(FAST) == snap and hidden_contract() == hidden
    for side in SIDES:
        for r in ROLES:
            n = name(r,side)
            o = bpy.data.objects[n]
            lg = bpy.data.objects[tr.name(r,side)]
            assert not (o.hide_render or o.hide_get()) and old.mesh(o) == expected[n]
            assert old.mesh(o)[1] == old.mesh(lg)[1]
            assert [u[:3] for u in old.mesh(o)[2]] == [u[:3] for u in old.mesh(lg)[2]]
            assert [g.name for g in o.vertex_groups] == [g.name for g in lg.vertex_groups]
    parts = {n:topology(bpy.data.objects[n]) for n in FAST}
    bare,p0,v0 = sample(BASE)
    fit,p1,v1 = sample(OUT,anchors)
    assert v0 == v1 and p0 == p1
    for f in bare:
        for side in SIDES:
            p,q = (src[f][side]["host"] for src in (bare,fit))
            for n in p:
                assert (p[n]["triangles"],p[n]["bounds"]) == (q[n]["triangles"],q[n]["bounds"])
                assert {k:v["pairs"] for k,v in p[n]["wardrobe"].items()} == {
                    k:v["pairs"] for k,v in q[n]["wardrobe"].items()}
    check_inputs()
    payload = dict(
        input_sha256=LOCK, candidate_sha256=digest(OUT), script_sha256=digest(Path(__file__)),
        pinned_dependencies=PINS, blender=bpy.app.version_string, fps=24,
        local_geometry_sha256=tr.content_hash(expected), protected_static_snapshots_match=True,
        protected_evaluated_world_meshes_and_bone_matrices_sha256=p0, protected_hidden_objects=hidden,
        placement=placement, strap_bind_barycentric_weights=weights, added_parts=parts,
        cameras=dict(
            bind=dict(target=(0,-.075,.54),directions={v:tr.bind_direction(v) for v in ("front","three-quarter")},
                      pixels=BIND_VIEWS[:2],horizontal_span_BU=BIND_VIEWS[2]),
            walk18=dict(target=(0,0,1.96),direction=(9.7,6,4.84),vertical_FOV=41,pixels=(810,630)),
            run=dict(poses=v0,pixels=RUN_VIEWS[:2],horizontal_span_BU=RUN_VIEWS[2])),
        marked_run_keys=dict(R=(3,4),L=(11,12)),
        note="Run visibility uses each side's outer-orthographic direction; Bind front; Walk oblique pose proxy, "
             "not gameplay ray visibility. Wardrobe list includes visible non-boot meshes. Depth probes use closed "
             "accessories only. Host garment counts are BVH surface intersections, not volume or severity.",
        poses={f:dict(bare=bare[f],fitted=fit[f]) for f in bare})
    (HERE/"measurements.json").write_text(json.dumps(payload,indent=2)+"\n")
    print("Diagnostic saved",payload["candidate_sha256"])


def render(directory):
    data = json.loads((HERE/"measurements.json").read_text())
    assert data["script_sha256"] == digest(Path(__file__))
    check_inputs()
    assert data["candidate_sha256"] == digest(OUT)
    directory.mkdir(parents=True,exist_ok=True)
    # Record exact screen locations of representative world-space cut markers.
    from bpy_extras.object_utils import world_to_camera_view
    all_marks = {}
    for mode,path in (("bare",BASE),("fitted",OUT)):
        load(path)
        hidden_contract()
        s,cam = review.setup()
        tr.set_pose("Bind",0)
        for v in ("front","three-quarter"):
            review.render(s,cam,directory/f"{mode}-{v}.png",(0,-.075,.54),tr.bind_direction(v),*BIND_VIEWS)
        tr.set_pose("Walk",18)
        review.render(s,cam,directory/f"{mode}-walk.png",(0,0,1.96),(9.7,6,4.84),810,630)
        for f in tr.RUN:
            tr.set_pose("Run",f)
            side = "R" if f < 8 else "L"
            tag = tr.frame_tag("Run",f)
            view = data["cameras"]["run"]["poses"][tag]
            review.render(s,cam,directory/f"{mode}-run-{f:g}.png",view["target"],view["direction"],*RUN_VIEWS)
            s.view_layers[0].update()
            posed = data["poses"][tag][mode][side]
            groups = [("host",p["wardrobe"]) for p in posed["host"].values()]
            groups += [(role,v[b]) for role,v in posed["fastening"].items()
                       for b in ("wardrobe","own_host_non_seat","other_boot_contact")]
            marks = all_marks[f"{mode}-{f:g}"] = {}
            for group,contacts in groups:
                for other,info in contacts.items():
                    for p in info["mark_xyz_BU"]:
                        x,y,_ = world_to_camera_view(s,cam,Vector(p))
                        marks.setdefault(group,[]).append([x,1-y,other])
    (directory/"marks.json").write_text(json.dumps(all_marks))


def sheets(directory):
    from PIL import Image, ImageDraw, ImageFont, ImageOps
    data = json.loads((HERE/"measurements.json").read_text())
    run = [float(k.removeprefix("Run f")) for k in data["poses"] if k.startswith("Run ")]
    mark = json.loads((directory/"marks.json").read_text())
    colors = {"host":"#54deec", ROLES[0]:"#ffd064", ROLES[1]:"#ff84b0"}
    fg, dim, bg = "#f0f2ee","#c1cdcd","#20292c"

    def font(sz,b=False):
        return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans"+
                                  ("-Bold" if b else "")+".ttf",sz)

    def panel(mode,v,w,h):
        raw = Image.open(directory/f"{mode}-{v}.png").convert("RGB")
        return ImageOps.pad(raw,(w,h),method=Image.Resampling.LANCZOS,color=bg)

    def text(x,y,line,size=15,b=False,fill=fg):
        draw.text((x,y),line,font=font(size,b),fill=fill)

    w,h = 550,365
    out = Image.new("RGB",(2*w+52,101+3*(h+39)+12),bg)
    draw = ImageDraw.Draw(out)
    text(18,13,"Angler boots / fastening fit 01",26,True)
    text(18,50,"Neutral clay · exact buckle: fastening-trials/neutral-context.png, center column A (shallow raised)",14,False,dim)
    for i,mode in enumerate(("bare","fitted")):
        text(18+i*(w+16),79,("FIVE-PAD TREAD / BARE","FIVE-PAD TREAD / SINGLE FIT")[i],15,True)
    for j,(view,label) in enumerate((("front","Bind / front"),("three-quarter","Bind / front three-quarter"),
                                     ("walk","Walk f18 / full character, Riverside camera approximation"))):
        y = 101+j*(h+39)
        text(18,y+3,label,15,True)
        for i,mode in enumerate(("bare","fitted")):
            out.paste(panel(mode,view,w,h),(18+i*(w+16),y+27))
    out.save(HERE/"neutral-context.png",optimize=True)

    for side in SIDES:
        fs = [f for f in run if (f < 8) == (side == "R")]
        w = h = 380
        out = Image.new("RGB",(2*w+52,135+len(fs)*(h+66)+10),bg)
        draw = ImageDraw.Draw(out)
        text(18,12,f"Angler boots / Run {side} clearance",26,True)
        text(18,49,"Dots mark exposed cuts in the matched outer view, not all 3D contacts.",15,False,dim)
        for x,k in ((18,"host"),(197,ROLES[0]),(367,ROLES[1])):
            text(x,75,"●  "+k,15,True,colors[k])
        for i,label in enumerate(("FIVE-PAD TREAD / BARE","FIVE-PAD TREAD / SINGLE FIT")):
            text(18+i*(w+16),108,label,15,True)
        for j,f in enumerate(fs):
            y = 135+j*(h+66)
            text(18,y,f"Run f{f:g} / {side}"+("  — marked native key" if f in MARKED else ""),15,True)
            for i,mode in enumerate(("bare","fitted")):
                x = 18+i*(w+16)
                yy = y+23
                out.paste(panel(mode,f"run-{f:g}",w,h),(x,yy))
                for k,ps in mark.get(f"{mode}-{f:g}",{}).items():
                    for px,py,_ in ps:
                        if 0<=px<=1 and 0<=py<=1:
                            cx,cy = x+px*w,yy+py*h
                            draw.ellipse((cx-4,cy-4,cx+4,cy+4),fill=colors[k],outline="#13202a",width=1)
                p = data["poses"][f"Run f{f:g}"][mode][side]
                n = len({k for a in p["host"].values() for k,d in a["wardrobe"].items() if d["pairs"]})
                counts = [sum(v["pairs"]>0 for v in a["wardrobe"].values())
                          for a in p["fastening"].values()]
                line = f"3D wardrobe meshes: host {n}" + (
                    f"  /  strap {counts[0]}  /  buckle {counts[1]}" if counts else "")
                text(x,yy+h+5,line,14,False,dim)
        out.save(HERE/f"run-{side.lower()}.png",optimize=True)


if __name__ == "__main__":
    if len(sys.argv)>1 and sys.argv[1] == "sheets":
        sheets(Path(sys.argv[2]))
    else:
        import bpy
        import bmesh
        import numpy as np
        from mathutils import Vector
        from mathutils.bvhtree import BVHTree
        from mathutils.geometry import intersect_ray_tri

        sys.dont_write_bytecode = True
        sys.path[:0] = [str(ROOT/"blockout"), str(ROOT/"fastening-trials")]
        import check as old
        import review
        import trials as tr
        for key in ("bpy","bmesh","np","Vector","BVHTree","intersect_ray_tri","old","review"):
            setattr(tr,key,globals()[key])
        args = sys.argv[sys.argv.index("--")+1:]
        if args == ["stage"]:
            stage()
        elif len(args) == 2 and args[0] == "render":
            render(Path(args[1]))
        else:
            raise ValueError(args)
