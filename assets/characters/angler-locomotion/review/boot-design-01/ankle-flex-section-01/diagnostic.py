"""One native copy-only section. Never saves a .blend or applies the prior delta."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
REF = HERE.parent / "ankle-weights-01"
LOCK = "2bf0fcafaae0390251b6a4f1bc91ae0a3040828d8056264bb35b3c3ff0a609cb"
INPUTS = {
    "diagnostic.py": "3ab3e95485fa73be20082a113cc53e6c9e78a3289da84136202d9e45234e25d5",
    "measurements.json": "55d1a09d55c4f707ca0c6b380528602af28dffdd105407cfe01cbbb7600b335d",
    "baseline-localization.json": "352dbce141e30357e5c39c4cbe8cc9316aa12c2020355e6097b663db6c967525",
    "stress-run.png": "d06668f001319ddbed7e1abd5de90234429945b39e3802cf68cba2ad2fe2506a",
}
ROWS = (0, 0, 0, 0, .08, .35, .75, 1, 1, 1, 1, 1, 1)
GRID = .005
DEPTH_RADIUS = .045


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def write(name, value):
    (HERE/name).write_text(json.dumps(value, ensure_ascii=False, allow_nan=False,
                                     separators=(",", ":"))+"\n")


def init():
    global prev, band, pri, review, bpy, np, Vector, localization
    import importlib.util

    sys.dont_write_bytecode = True
    for name, key in INPUTS.items():
        assert digest(REF/name) == key, name
    spec = importlib.util.spec_from_file_location("ankle_weight_reference", REF/"diagnostic.py")
    prev = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(prev)
    prev.setup()
    band, pri, review = prev.band, prev.pri, prev.review
    bpy, np, Vector = prev.bpy, prev.np, prev.Vector
    localization = json.loads((REF/"baseline-localization.json").read_text())
    assert band.BASE_SHA == localization["source_sha256"] == LOCK == digest(band.BASE)


def smoothstep(t):
    t = min(1., max(0., t))
    return t*t*(3-2*t)


def arc(c, first, flat0, flat1, last):
    c = (c-first) % 32 + first
    return smoothstep((c-first)/(flat0-first))*smoothstep((last-c)/(last-flat1))


def profile(o, side, faces):
    """Early outer take-up, longer curved carry, short compliant facing return."""
    seat = set(localization["cap_support"][side][1])
    assert list(map(list, prev.cap_support(side))) == localization["cap_support"][side]
    src = np.array([band.weights(o, i).get(f"shin.{side}",0.) for i in range(514)])
    assert np.allclose(src, [*np.repeat(ROWS,32), *([0]*49), *([1]*49)], rtol=0, atol=3e-8)
    out = src.copy()
    for c in range(32):
        outer = arc(c, 5, 9, 11, 16)
        instep = arc(c, -5, -1, 11, 17)
        seat_fade = arc(c, 3, 7, 11, 17)
        for r, target, a in ((2,.18,outer),(3,.38,outer),(4,.60,seat_fade),
                             (5,.74,instep),(6,.86,instep),(7,.94,instep),
                             (11,.88,instep),(12,.66,instep)):
            i = r*32+c
            if i not in seat:
                out[i] += (target-src[i])*a
    # Exterior rim/lip rows 8–10 stay exactly shin-rigid. The lower facing
    # connects to the already dense Coons lining. Diffuse only two interior
    # edge rings; deep and opposite-side anchors don't follow this change.
    adjacent = defaultdict(set)
    for face in faces[448:]:
        for a,b in zip(face, face[1:]+face[:1]):
            adjacent[a].add(b)
            adjacent[b].add(a)
    edge = {i for i in range(384,416) if out[i] != src[i]}
    work = set()
    for _ in range(2):
        edge = {j for i in edge for j in adjacent[i] if j>=465} - work
        work |= edge
    for _ in range(24):
        values = {i: .82*sum(out[j]-src[j] for j in sorted(adjacent[i]))/len(adjacent[i])
                  for i in sorted(work)}
        for i,d in values.items():
            out[i] = src[i]+d
    assert all(out[i] == src[i] for i in seat | set(range(256,352)))
    return src, out


def build(side):
    o = bpy.data.objects[pri.UPPER+side]
    source = o.data
    source.calc_loop_triangles()
    assert not source.has_custom_normals and not source.shape_keys
    assert len(source.polygons) == 512 and len(source.vertices) == 514
    old_faces = [tuple(p.vertices) for p in source.polygons]
    old_xyz = [tuple(v.co) for v in source.vertices]
    src, shin = profile(o,side,old_faces)
    changed = set(np.flatnonzero(src!=shin).tolist())
    seat_faces = set(localization["cap_support"][side][0])
    assert {k for k in seat_faces if set(old_faces[k]) & changed} == set()
    halves = {}
    # Each meridian rail interpolates a sign-aware cubic weight curve across
    # supported bands. Diagonal supports interpolate those two rail values.
    # Retain each original *bind triangle plane*, including nonplanar quads.
    def rail(r,c):
        q = shin[:416].reshape(13,32)[:,c]
        return pri.hermite(q[max(0,r-1)],q[r],q[r+1],q[min(12,r+2)],.5)

    def midpoint(a,b):
        key = tuple(sorted((a,b)))
        if key not in halves:
            r = min(a,b)//32
            halves[key] = (len(old_xyz)+len(halves),
                           tuple((x+y)/2 for x,y in zip(old_xyz[a],old_xyz[b])),
                           (rail(r,a%32)+rail(r,b%32))/2)
        return halves[key][0]

    def rail_cut(a,b):
        return a%32 == b%32 and abs(a-b)==32 and bool({a,b}&changed)

    triangulation = defaultdict(list)
    for tri in source.loop_triangles:
        triangulation[tri.polygon_index].append(tuple(tri.vertices))

    faces, parents = [], []
    for k,face in enumerate(old_faces):
        r = k//32
        if r not in (1,2,3,4,5,6,7,10,11) or not any(
              rail_cut(a,b) for a,b in zip(face,face[1:]+face[:1])):
            children = [face]
        else:
            assert k not in seat_faces
            edges = {frozenset((a,b)) for a,b in zip(face,face[1:]+face[:1])}
            children = []
            for tri in triangulation[k]:
                for pos in range(3):
                    a,b,c = tri[pos:]+tri[:pos]
                    if a//32 == b//32:
                        break
                else:
                    raise AssertionError(tri)
                # Canonical horizontal side, then 0/1/2 transverse cuts.
                def cut(x,y):
                    return midpoint(x,y) if (rail_cut(x,y) or frozenset((x,y)) not in edges) else None
                m,n = cut(b,c),cut(c,a)
                if m is not None and n is not None:
                    children.append((m,c,n))
                    # Same directed, deterministic diagonal on reflected boots.
                    if a < b:
                        children += [(a,b,m),(a,m,n)]
                    else:
                        children += [(a,b,n),(b,m,n)]
                elif m is not None:
                    children += [(a,b,m),(a,m,c)]
                elif n is not None:
                    children += [(a,b,n),(b,c,n)]
                else:
                    children.append(tri)
        faces.extend(children)
        parents.extend([k]*len(children))

    by_edge = {tuple(sorted((a,b))): value for (a,b),value in halves.items()}
    # Source-triangle iteration follows winding; canonicalize support IDs so
    # the serialized edge stencils and weight tables are genuinely mirrored.
    ordered = sorted(by_edge)
    remap = {by_edge[key][0]: j for j,key in enumerate(ordered, len(old_xyz))}
    faces = [tuple(remap.get(i,i) for i in face) for face in faces]
    verts = old_xyz+[by_edge[k][1] for k in ordered]
    weights = list(shin)+[by_edge[k][2] for k in ordered]
    name = source.name
    mesh = bpy.data.meshes.new(name+" / copy diagnostic")
    mesh.from_pydata(verts,[],faces)
    assert not mesh.validate()
    bm = pri.bmesh.new()
    bm.from_mesh(mesh)
    assert all(e.is_manifold and e.is_contiguous for e in bm.edges)
    assert bm.calc_volume(signed=True)>0
    bm.free()
    for material in source.materials:
        mesh.materials.append(material)
    for f,k in zip(mesh.polygons,parents):
        f.use_smooth = source.polygons[k].use_smooth
        f.material_index = source.polygons[k].material_index
    for old_uv in source.uv_layers:
        single, = {tuple(x.uv) for x in old_uv.data}  # approved clay/atlas swatch
        uv = mesh.uv_layers.new(name=old_uv.name)
        uv.uv.foreach_set("vector", list(single)*len(uv.uv))
        uv.active_render = old_uv.active_render
        uv.active_clone = old_uv.active_clone
    assert mesh.uv_layers.keys() == source.uv_layers.keys()
    assert list(mesh.materials) == list(source.materials)
    group_names = [(g.name,g.lock_weight) for g in o.vertex_groups]
    active = o.vertex_groups.active_index
    original_groups = [band.weights(o,i) for i in range(len(old_xyz))]
    o.data = mesh
    for group,locked in group_names:
        o.vertex_groups.new(name=group).lock_weight = locked
    for i,w in enumerate(weights):
        row = ({k:x for k,x in ((f"foot.{side}",1-w),(f"shin.{side}",w)) if x}
               if i in changed or i>=len(old_xyz) else original_groups[i])
        for k,x in row.items():
            o.vertex_groups[k].add([i], x,"REPLACE")
    o.vertex_groups.active_index = active
    assert not source.users
    bpy.data.meshes.remove(source)
    mesh.name = name
    mesh.update()
    got = [band.weights(o,i) for i in range(len(verts))]
    assert all(got[i]==original_groups[i] for i in range(len(old_xyz)) if i not in changed)
    assert all(abs(sum(w.values())-1.)<1e-7 for w in got)
    assert old_xyz == [tuple(v.co) for v in mesh.vertices[:514]]
    parent_array = np.array(parents)
    for k in range(512):
        ff = [faces[i] for i in np.flatnonzero(parent_array==k)]
        if len(ff)==1:
            assert ff == [old_faces[k]]
        if k in seat_faces or 256<=k<320 or 384<=k<448:
            assert ff == [old_faces[k]] and not (set(ff[0])&changed)
    recipe = dict(changed_existing_shin={i:got[i].get(f"shin.{side}",0.) for i in sorted(changed)},
                  new_edge_midpoints=ordered, new_shin=[w.get(f"shin.{side}",0.) for w in got[514:]],
                  mesh_sha256=pri.content_hash(prev.old.mesh(o)))
    return dict(faces=faces,parents=parents,old_faces=old_faces,recipe=recipe)


def load(construction):
    prev.load()
    assert all(prev.weight_map(s) == localization["weights"][s] for s in band.BOOTS)
    if construction:
        wrap = {s:prev.old.obj(bpy.data.objects[pri.UPPER+s]) for s in band.BOOTS}
        metadata = {s:build(s) for s in band.BOOTS}
        assert wrap == {s:prev.old.obj(bpy.data.objects[pri.UPPER+s]) for s in band.BOOTS}
        a,b = (metadata[s] for s in band.BOOTS)
        assert Counter((p,tuple(sorted(f))) for p,f in zip(a["parents"],a["faces"])) == \
               Counter((p,tuple(sorted(f))) for p,f in zip(b["parents"],b["faces"]))
        assert {k:v for k,v in a["recipe"].items() if k!="mesh_sha256"} == \
               {k:v for k,v in b["recipe"].items() if k!="mesh_sha256"}
        bpy.context.view_layer.update()
        return metadata
    metadata = {}
    for s in band.BOOTS:
        f = [tuple(p.vertices) for p in bpy.data.objects[pri.UPPER+s].data.polygons]
        metadata[s] = dict(faces=f, parents=list(range(len(f))), old_faces=f, recipe=None)
    return metadata


def local_frame(side, dg):
    rig = bpy.data.objects[pri.RIG].evaluated_get(dg)
    bone = rig.pose.bones[f"foot.{side}"]
    skin = rig.matrix_world @ bone.matrix @ bone.bone.matrix_local.inverted()
    q = np.array(skin.inverted(),dtype=float)
    if side=="R":
        q[0] *= -1
    return q[:3,:3],q[:3,3]


def transform(v,m):
    return v @ m[0].T + m[1]


def zone(k):
    if k<160:
        return "lower wall (0-4)"
    if k<224:
        return "flex wall (5-6)"
    if k<320:
        return "shaft/lip (7-9)"
    if k<384:
        return "facing (10-11)"
    return "sole underside" if k<448 else "lining closure"


def material_grid(v,t,f,meta,k,res=5):
    """Same parent-quad parameter grid, evaluate the actual posed triangulation."""
    a = np.linspace(0,1,res)
    y,x = np.meshgrid(a,a,indexing="ij")
    uv = np.stack((x,y,np.ones_like(x)),axis=-1)
    keys = dict(zip(meta["old_faces"][k],((0,0),(1,0),(1,1),(0,1))))
    coords = []
    q = np.zeros((*uv.shape[:2],3))
    valid = np.zeros(uv.shape[:2],bool)
    mids = meta["recipe"]["new_edge_midpoints"] if meta["recipe"] else []
    for tri in t[f==k]:
        for i in tri:
            if i not in keys:
                a,b = (keys[j] for j in mids[i-514])
                keys[i] = tuple((x+y)/2 for x,y in zip(a,b))
        coords.append([(*keys[i],1.) for i in tri])
    tt = t[f==k]
    W = np.einsum("xyi,tij->txyj",uv,np.linalg.inv(coords))
    for tri,w in zip(tt,W):
        inside = w.min(-1)>-1e-10
        q[inside] = w[inside] @ v[tri]
        valid |= inside
    assert valid.all(), k
    return q


def bounds(p):
    return [p.min(0).tolist(),p.max(0).tolist()]


def crossings(g,meta,m,reference_length):
    v,t,f,bvh = g
    parent_faces = np.array(meta["parents"])[f]
    pairs = prev.self_indices(t,bvh)
    lines,k = prev.exact_segments(v,t,pairs)
    local = transform(lines,m)
    buckets, face_lines = defaultdict(list), defaultdict(list)
    for j,ind in enumerate(k):
        a,b = sorted(parent_faces[list(pairs[ind])])
        buckets[(zone(a),zone(b))].append(j)
        face_lines[(int(a),int(b))].append(j)
    lens = np.linalg.norm(lines[:,1]-lines[:,0],axis=1)

    def extent(ids):
        if not len(ids):
            return None
        q = local[ids].reshape(-1,3)
        dia = float(np.linalg.norm(np.ptp(q,axis=0)))
        # Fixed-size pose-local occupancy along the curve (disconnected
        # patches can have a big bbox). Uniform geometry, not triangle tally.
        cover = set()
        for p,l in zip(local[ids],lens[ids]):
            u = np.linspace(0.,1.,max(2,int(np.ceil(l/(GRID/8)))+1))
            cover.update(map(tuple,np.floor((p[:1]+u[:,None]*(p[1]-p[0]))/GRID).astype(int)))
        return dict(bounds_mirrored_foot_space_BU=bounds(q), diameter_BU=dia,
                    diameter_over_sole_length=dia/reference_length,
                    curve_grid_cells_5mm_BU=len(cover), curve_length_BU=float(lens[ids].sum()),
                    curve_length_over_sole_length=float(lens[ids].sum())/reference_length)

    def penetration(ids, za, zb):
        """Crossing-conditioned normal-depth witnesses on a fixed material grid.

        Exclude projections off the side of a triangle/patch (oblique nearest
        point) and distant parts of the same patch. Not a collision solver or
        continuous penetration bound, and not computed for same-zone folds.
        """
        local_pairs = [tuple(parent_faces[i] for i in pairs[k[h]]) for h in ids]
        src = {za:set(),zb:set()}
        for ij in local_pairs:
            for p in ij:
                src[zone(p)].add(int(p))
        mark = lines[ids]
        start = mark[:,0]
        d = mark[:,1] - start
        dd = (d*d).sum(1)
        res = {}
        for own,opposing in ((za,zb),(zb,za)):
            target = band.tree(v,t[[zone(p)==opposing for p in parent_faces]])
            deepest = 0.
            witness = None
            for p in sorted(src[own]):
                q = material_grid(v,t,parent_faces,meta,p).reshape(-1,3)
                rel = q[:,None]-start
                u = np.clip((rel*d).sum(2)/dd,0,1)
                d2 = ((rel-u[...,None]*d)**2).sum(2)
                for x in q[d2.min(1) <= DEPTH_RADIUS**2]:
                    y,n,_,dist = target.find_nearest(x,DEPTH_RADIUS)
                    if y is None or dist<=deepest:
                        continue
                    signed = -(Vector(x)-y).dot(n)
                    if signed>deepest and signed>=.95*dist:
                        deepest=signed
                        witness=dict(source_parent=p, source_world_XYZ_BU=x.tolist(),
                                     target_world_XYZ_BU=list(y))
            res[own] = dict(negative_normal_BU=deepest,
                            negative_normal_over_sole_length=deepest/reference_length,
                            witness=witness)
        return res

    result = dict(extent=extent(np.arange(len(lines))), by_patch={}, marked_74_363=None)
    for (a,b),ids in sorted(buckets.items()):
        result["by_patch"][f"{a} x {b}"] = dict(extent=extent(ids), depth=(
            penetration(ids,a,b) if a!=b else None))
    if (ids := face_lines.get((74,363))):
        result["marked_74_363"] = dict(extent=extent(ids),endpoints_world_XYZ_BU=lines[ids].tolist())
    return result


def section(g):
    v,t,f,_ = g
    rings = v[:416].reshape(13,32,3)[1:9]
    q = rings-rings.mean(1,keepdims=True)
    area = np.linalg.norm(np.cross(q,np.roll(q,-1,axis=1)).sum(1)*.5,axis=1)
    tri = t[(f>=32)&(f<256)]
    edges = np.concatenate((tri[:,[0,1]],tri[:,[1,2]],tri[:,[2,0]]))
    return_faces = []
    for r in (1,8):
        a,b = edges[(edges//32==r).all(1)].T
        assert len(a)==32
        return_faces.append(np.stack((v[b],v[a],np.broadcast_to(rings[r-1].mean(0),v[a].shape)),axis=1))
    return dict(upper_signed_volume_BU3=prev.volume(v[t]),
                anchored_section_1_to_8_signed_volume_BU3=prev.volume(np.concatenate([v[tri],*return_faces])),
                ring_area_vectors_1_to_8_BU2=area.tolist())


def grid_triangles(q):
    a,b,c,d = q[:-1,:-1],q[:-1,1:],q[1:,1:],q[1:,:-1]
    tri = np.stack((np.stack((a,b,c),axis=-2),np.stack((a,c,d),axis=-2)),axis=-3)
    return tri.reshape(-1,3,3)


def samples(g,meta,ks):
    v,t,f,_ = g
    f = np.array(meta["parents"])[f]
    return np.stack([grid_triangles(material_grid(v,t,f,meta,k)) for k in ks])


def metric(tri):
    e = tri[...,1,:] - tri[...,0,:]
    f = tri[...,2,:] - tri[...,0,:]
    a = np.linalg.norm(e,axis=-1)
    b = (e*f).sum(-1)/a
    c = np.linalg.norm(np.cross(e,f),axis=-1)/a
    return np.stack((a,b,np.zeros_like(a),c),axis=-1).reshape(*a.shape,2,2)


def compression(q, inverse_rest, ks):
    s = np.linalg.svd(metric(q)@inverse_rest,compute_uv=False)
    minimum = s[...,1]
    where = np.unravel_index(minimum.argmin(),minimum.shape)
    area = s.prod(-1)
    return dict(minimum_principal_stretch=float(minimum.min()),
                p05_principal_stretch=float(np.quantile(minimum,.05)),
                p05_area_ratio=float(np.quantile(area,.05)),
                area_ratio_under_one_quarter_fraction=float((area<.25).mean()),
                worst_parent=ks[where[0]],worst_sample_world_centre_BU=q[where].mean(0).tolist())


def measure(g,s,meta,m,norm,ks,rest):
    u,sole,cap = (g[x+s] for x in (pri.UPPER,pri.SOLE,band.CAP))
    v,t,f,tree = u
    parents = np.array(meta["parents"])[f]
    evaluated_cap = bpy.data.objects[band.CAP+s].evaluated_get(bpy.context.evaluated_depsgraph_get())
    attach = prev.cc.section(band.CAP+s, (*cap[:2],cap[3],evaluated_cap),
                             (*u[:2],tree,None),(*sole[:2],sole[3],None))
    # Continuous strip/junction checks use intersections localized to named
    # parent arcs. Counts retained ONLY for the protected cap/sole witnesses.
    all_cap = cap[3].overlap(tree)
    all_sole = tree.overlap(sole[3])
    inner = t[(parents>=256)&(parents<320)]
    patches = band.surface_samples(v[256:352],inner-256)
    cloth = [n for n in g if n.startswith(prev.GARMENT) and n.endswith(".001")== (s=="L")]
    return dict(crossings=crossings(u,meta,m,norm), shape=section((v,t,parents,tree)),
                compression=compression(samples(u,meta,ks),rest,ks),
                sole_minZ_BU=float(sole[0][:,2].min()), cap_fit=attach,
                cap_upper_pair_count=len(all_cap), cap_sole_pair_count=len(cap[3].overlap(sole[3])),
                cap_upper_parents=sorted(set(int(parents[j]) for _,j in all_cap)),
                upper_sole_parents=sorted(set(int(parents[i]) for i,_ in all_sole)),
                rim_clearance_to_garments_min_sampled_BU={
                    n:min(g[n][3].find_nearest(p)[3] for p in patches) for n in cloth})


def bind_surface(before, after):
    """Symmetric nearest points at vertices, mid-edges and face centroids."""
    ranges = []
    for a,b in ((before,after),(after,before)):
        p = band.surface_samples(*a[:2])
        ranges.append(max(b[3].find_nearest(x)[3] for x in p))
    return ranges


def capture(meta):
    result, skin = {}, {}
    for mark in prev.POSES:
        band.set_pose(mark if mark[0] else None)
        key = prev.frame_key(mark)
        result[key] = prev.world_buffer()
        dg = bpy.context.evaluated_depsgraph_get()
        skin[key] = {s:local_frame(s,dg) for s in band.BOOTS}
    return result,skin


def verify():
    previous = json.loads((REF/"measurements.json").read_text())
    prev.old.load(band.PRIMARY)
    primary = band.meshes_snapshot(pri.SHAPES)
    meta0 = load(False)
    assert band.meshes_snapshot(pri.SHAPES) == primary
    protect = band.filesnap(tuple(pri.UPPER+s for s in band.BOOTS))
    base,skin = capture(meta0)
    meta1 = load(True)
    assert band.filesnap(tuple(pri.UPPER+s for s in band.BOOTS)) == protect
    trial,skin1 = capture(meta1)
    r0,r1 = [prev.geometries(p["Bind"][1]) for p in (base,trial)]
    ks, bind, norm, rest = {}, {}, {}, {}
    for s in band.BOOTS:
        n = pri.UPPER+s
        ks[s] = sorted({p for p in meta1[s]["parents"] if 32<=p<256 and
            set(meta1[s]["old_faces"][p]) & set(meta1[s]["recipe"]["changed_existing_shin"])})
        norm[s] = float(np.ptp(r0[pri.SOLE+s][0][:,1]))
        bind[s] = bind_surface(r0[n],r1[n])
        assert max(bind[s])<2e-6
        rest[s] = np.linalg.inv(metric(samples(r0[n],meta0[s],ks[s])))
    results, checks = {}, {}
    for mark in prev.POSES:
        key = prev.frame_key(mark)
        bones0,p0 = base[key]
        bones1,p1 = trial[key]
        assert np.array_equal(bones0,bones1) and p0.keys()==p1.keys()
        fixed = {n:q for n,q in p0.items() if not n.startswith(pri.UPPER)}
        assert all(np.array_equal(a,b) for n,q in fixed.items() for a,b in zip(q,p1[n]))
        checks[key] = dict(bone_sha256=prev.signature(bones0),
            fixed_visible_meshes_sha256=pri.content_hash({n:prev.signature(p[0]) for n,p in fixed.items()}),
            fixed_upper_xyz_sha256={})
        # Old evidence independently verifies the source pose and placed parts.
        assert checks[key]["bone_sha256"]==previous["lock_proof"][key]["bones_sha256"]
        assert checks[key]["fixed_visible_meshes_sha256"]==previous["lock_proof"][key][
            "protected_visible_meshes_world_xyz_sha256"]
        g0,g1 = map(prev.geometries,(p0,p1))
        results[key] = {}
        band.set_pose(mark if mark[0] else None)
        for s in band.BOOTS:
            assert all(np.array_equal(a,b) for a,b in zip(skin[key][s],skin1[key][s]))
            edited = meta1[s]["recipe"]["changed_existing_shin"]
            retained = [i for i in range(514) if i not in edited]
            u,v = (g[pri.UPPER+s][0] for g in (g0,g1))
            assert np.array_equal(u[retained],v[retained]), (key,s)
            checks[key]["fixed_upper_xyz_sha256"][s] = prev.signature(v[retained])
            a,b = [measure(g,s,m[s],skin[key][s],norm[s],ks[s],rest[s])
                   for g,m in ((g0,meta0),(g1,meta1))]
            old = previous["results"][key][s]["baseline"]
            assert a["sole_minZ_BU"] == b["sole_minZ_BU"] == old["sole_minZ_BU"]
            assert a["cap_sole_pair_count"] == b["cap_sole_pair_count"]
            assert a["rim_clearance_to_garments_min_sampled_BU"] == b["rim_clearance_to_garments_min_sampled_BU"]
            assert np.allclose(a["cap_fit"]["bottom_shell_rim_to_sole_BU"],
                               b["cap_fit"]["bottom_shell_rim_to_sole_BU"],atol=1e-7,rtol=0)
            if a["crossings"]["extent"]:
                assert abs(a["crossings"]["extent"]["curve_length_BU"] -
                    old["self_crossings"]["extent"]["segment_length_sum_BU"]) < 2e-6, (key,s)
            else:
                assert old["self_crossings"]["extent"] is None
            views = prev.projections(g0,g1,s)
            results[key][s] = dict(baseline=a, diagnostic=b, coverage=views)
        if key=="Bind" or mark[1]%1==0:
            print(f"Compared {key}",flush=True)
    recipe = {s:dict(**meta1[s]["recipe"],new_faces_with_original_parent=[
                    (p,f) for p,f in zip(meta1[s]["parents"],meta1[s]["faces"])
                    if f != meta1[s]["old_faces"][p]]) for s in band.BOOTS}
    write("delta.json",dict(source_sha256=LOCK, sides=recipe))
    marks = select_marks(results)
    write("measurements.json",dict(blender=bpy.app.version_string, source_sha256=LOCK,
        primary_sha256=band.PRIMARY_SHA, reference_sha256=INPUTS, script_sha256=digest(Path(__file__)),
        delta_sha256=digest(HERE/"delta.json"), protected_snapshot_sha256=pri.content_hash(protect),
        fps=24, coverage_ray_pitch_BU=prev.PITCH, crossing_grid_pitch_BU=GRID,
        depth_search_radius_BU=DEPTH_RADIUS, bind_sole_length_BU=norm, bind_bidirectional_sample_max_BU=bind,
        compression_parent_polygons=ks, render_marks=marks, lock_proof=checks, results=results))


def select_marks(results):
    def size(s,f):
        q = results[f"Run f{f:g}"][s]["diagnostic"]["crossings"]["extent"]
        return (q["curve_length_BU"] if q else 0.)

    marks = [("Bind",0,"R","standing outer view")]
    for s,f0 in (("R",3),("L",11)):
        near = [f0+i/4 for i in range(-2,7) if i not in (0,2,4)]
        worst = max(near,key=lambda f:size(s,f))
        marks += [("Run",f,s,what) for f,what in sorted([
            (f0,"original witness"),(f0+.5,"half-frame mark"),
            (f0+1,"original neighbor"),(worst,"worst other nearby quarter-frame by curve length")])]
        overall = max((q/4 for q in range(4,69)),key=lambda f:size(s,f))
        if overall not in [m[1] for m in marks if m[2]==s]:
            marks.append(("Run",overall,s,"worst full-cycle quarter-frame by curve length"))
    return marks


def render(directory):
    data = json.loads((HERE/"measurements.json").read_text())
    assert data["script_sha256"]==digest(Path(__file__)) and data["delta_sha256"]==digest(HERE/"delta.json")
    recipe = json.loads((HERE/"delta.json").read_text())["sides"]
    directory.mkdir(parents=True,exist_ok=True)
    cameras = {}
    for mode,apply in (("baseline",False),("diagnostic",True)):
        meta=load(apply)
        if apply:
            for s in band.BOOTS:
                assert recipe[s]["mesh_sha256"] == meta[s]["recipe"]["mesh_sha256"]
        scene,cam = review.setup()
        for i,(action,frame,side,_) in enumerate(data["render_marks"]):
            band.set_pose((action,frame,side) if action!="Bind" else None)
            if not apply:
                v,_ = pri.evaluated(pri.UPPER+side,bpy.context.evaluated_depsgraph_get())
                cameras[i] = ((v.min(0)+v.max(0))/2,(7 if side=="L" else -7,-2,.9))
            review.render(scene,cam,directory/f"{mode}-{i}.png",*cameras[i],475,375,1.48)
        band.set_pose(("Run",4,"R"))
        centre,direction,_,_ = pri.VIEWS["gameplay"]
        review.render(scene,cam,directory/f"{mode}-context.png",centre,direction,495,385)
    write("cameras.json",dict(closeups=[
        dict(mark=mark,centre=list(cameras[i][0]),offset=cameras[i][1],ortho_span=1.48,resolution=[475,375])
        for i,mark in enumerate(data["render_marks"])],
        gameplay=dict(mark=["Run",4,"R"], centre=centre,offset=direction,
                      perspective_degrees=41,resolution=[495,385])))


def sheets(directory):
    from PIL import Image, ImageDraw, ImageFont

    data = json.loads((HERE/"measurements.json").read_text())

    def sheet(filename,title,rows,w,h):
        im = Image.new("RGB",(2*w+42,98+(h+31)*len(rows)+15),"#1e282b")
        draw = ImageDraw.Draw(im)

        def text(x,y,content,size,bold=False):
            f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans"+
                                   ("-Bold" if bold else "")+".ttf",size)
            draw.text((x,y),content,font=f,fill="#e5efef")

        text(14,10,title,23,True)
        text(14,44,"Matched native Blender clay · bare shaft + approved toe cap",15)
        text(14,73,"LOCKED BASELINE",14,True)
        text(w+28,73,"ONE SUPPORTED FLEX SECTION",14,True)
        for i,(key,label) in enumerate(rows):
            y = 98+i*(h+31)
            text(14,y,label,14,True)
            for j,mode in enumerate(("baseline","diagnostic")):
                with Image.open(directory/f"{mode}-{key}.png") as p:
                    im.paste(p.convert("RGB"),(14+j*(w+14),y+24))
        im.save(HERE/filename,optimize=True)

    sheet("stress-run.png","Ankle flex section / matched native poses",
          [(i, f"{a} f{f:g} ({s}) · {why}" if a!="Bind" else f"Bind ({s}) · {why}")
           for i,(a,f,s,why) in enumerate(data["render_marks"])],475,375)
    sheet("gameplay-scale.png","Run / whole character at gameplay scale",
          [("context","Run f4 · fixed 41° perspective approximation, not runtime")],495,385)


if __name__ == "__main__":
    if sys.argv[1:2]==["sheets"]:
        sheets(Path(sys.argv[2]))
    else:
        init()
        args = sys.argv[sys.argv.index("--")+1:]
        if args==["verify"]:
            verify()
        elif len(args)==2 and args[0]=="render":
            render(Path(args[1]))
        else:
            raise SystemExit("Use -- verify | -- render DIRECTORY | sheets DIRECTORY (Python)")
