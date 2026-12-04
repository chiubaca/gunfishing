"""Reproduce one native, in-memory ankle weight diagnostic. No Blender saves."""
from collections import Counter
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
STRESS = ((3, "R"), (4, "R"), (11, "L"), (12, "L"))
WALK = (1, 5, 9, 11.25, 12.75, 13, 13.25, 14.5, 16.75, 17, 17.25, 17.5,
        17.75, 18, 18.25, 21, 25, 27.5, 28.75, 29, 29.25, 33)
SPRINT = (1, 1.5, 2.25, 3, 3.5, 3.75, 4, 4.25, 4.5, 5, 5.25, 7, 7.5,
          8.25, 9, 9.5, 9.75, 10, 10.25, 10.5, 11, 11.25, 13)
POSES = [(None, 0)]+[(a,f) for a,frames in
          (("Run",[q/4 for q in range(4,69)]),("Walk",WALK),("Sprint",SPRINT)) for f in frames]
PITCH = .0125
GARMENT = ("Sock •", "Leg •", "Turned cream cuff", "Denim •")


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def setup():
    global band, pri, old, review, cc, bpy, np, Vector
    sys.dont_write_bytecode = True
    band = module("shaft_band", HERE.parent/"shaft-band-01/stage.py")
    band.setup()
    pri, old, review = band.pri, band.old, band.review
    bpy, np, Vector = band.bpy, band.np, band.Vector
    cc = module("collar_cap", HERE.parent/"collar-cap-01/stage.py")
    cc.pri, cc.bpy, cc.np, cc.Vector, cc.BVHTree = pri, bpy, np, Vector, band.BVHTree


def load():
    old.load(band.BASE)
    band.hide(band.EXCLUDED, True)
    assert not any(n.startswith(band.BAND) for n in bpy.data.objects.keys())
    assert all(not band.visible(bpy.data.objects[n]) for n in band.EXCLUDED + pri.DECOR)
    assert all(band.visible(bpy.data.objects[band.CAP+s]) for s in band.BOOTS)


def save_json(name, data):
    (HERE/name).write_text(json.dumps(data, separators=(",", ":"), ensure_ascii=False,
                                      allow_nan=False)+"\n")


def self_indices(t, bvh):
    sets = [set(tri) for tri in t]
    return sorted((i, j) for i, j in bvh.overlap(bvh) if i < j and not sets[i]&sets[j])


def weight_map(side):
    o = bpy.data.objects[pri.UPPER+side]
    assert len(o.data.vertices) == 13*32+2*49
    rows = [list(range(i*32, (i+1)*32)) for i in range(13)]
    rows += [list(range(416,465)), list(range(465,514))]
    return [dict(indices=[ids[0], ids[-1]],
                 bind_yz=[np.min([tuple(o.data.vertices[i].co)[1:] for i in ids],0).tolist(),
                          np.max([tuple(o.data.vertices[i].co)[1:] for i in ids],0).tolist()],
                 skin=[dict(items, vertices=n) for items,n in
                       Counter(tuple(sorted(band.weights(o,i).items())) for i in ids).items()])
            for ids in rows]


def cap_support(side):
    """Find every host polygon contributing to the saved 01/02 toe patch."""
    d = bpy.data.objects[pri.UPPER+side].data
    active = []
    for p in d.polygons:
        if p.index >= 128:
            break
        xyz = [d.vertices[i].co for i in p.vertices]
        if min(v.y+.22*(v.z-.162)+.423 for v in xyz) < 0:
            active.append(p.index)
    return active, sorted({i for p in active for i in d.polygons[p].vertices})


def delta(apply):
    """Single predeclared profile, using only the previously mixed rows 4/5/6.

    Reduce the peak .40 step and start the bend earlier off the cap seat. Row 4
    eases over four sectors out of the locked seat; rows 5/6 are circumferential.
    """
    assert cap_support("R") == cap_support("L")
    cap_ids = set(cap_support("R")[1])
    cap_cols = sorted(i%32 for i in cap_ids if i//32 == 4)
    recipe = {}
    for side in band.BOOTS:
        o = bpy.data.objects[pri.UPPER+side]
        for r, source, target in ((4,.08,.22),(5,.35,.43),(6,.75,.69)):
            for c in range(32):
                i = r*32+c
                expect = {f"foot.{side}": 1-source, f"shin.{side}": source}
                before = band.weights(o,i)
                assert before.keys() == expect.keys() and all(abs(before[k]-exp)<3e-8
                                                                for k,exp in expect.items())
                d = min(min((c-k)%32, (k-c)%32) for k in cap_cols)
                t = min(1.,d/4) if r==4 else 1.
                if not t:
                    assert i in cap_ids
                    continue
                shin = source+(target-source)*t*t*(3-2*t)
                assert i not in cap_ids
                pair = tuple(float(x) for x in np.float32((1-shin, shin)))
                if side == "R":
                    recipe[i] = pair
                else:
                    assert recipe[i] == pair
                if apply:
                    for name, w in zip(("foot","shin"),pair):
                        o.vertex_groups[f"{name}.{side}"].add([i],w,"REPLACE")
        if apply:
            for i, pair in recipe.items():
                assert tuple(band.weights(o,i)[f"{b}.{side}"] for b in ("foot","shin")) == pair
                assert abs(sum(pair)-1) < 1e-7
            assert all(0 < band.weights(o,c+128)[f"shin.{side}"] <
                       band.weights(o,c+160)[f"shin.{side}"] <
                       band.weights(o,c+192)[f"shin.{side}"] < 1 for c in range(32))
    if apply:
        bpy.context.view_layer.update()
    return recipe


def diagnose():
    load()
    diag = dict(blender=bpy.app.version_string, source_sha256=band.BASE_SHA,
                weights={s:weight_map(s) for s in band.BOOTS},
                cap_support={s:cap_support(s) for s in band.BOOTS}, marks={})
    rig = bpy.data.objects[pri.RIG]
    diag["action_ranges"] = {n:list(bpy.data.actions[n].frame_range) for n in ("Walk","Run","Sprint")}
    diag["mods"] = {s:[(m.type, m.use_deform_preserve_volume) for m in
                       bpy.data.objects[pri.UPPER+s].modifiers] for s in band.BOOTS}
    for frame,side in STRESS:
        band.set_pose(("Run",frame,side))
        dg = bpy.context.evaluated_depsgraph_get()
        up = bpy.data.objects[pri.UPPER+side]
        v,t,f,tree = band.geom(up,dg)
        hits = self_indices(t,tree)
        locations = sorted(set(tuple(sorted((int(f[i]),int(f[j])))) for i,j in hits))
        pose = rig.evaluated_get(dg).pose.bones
        foot, shin = (pose[f"{name}.{side}"] for name in ("foot","shin"))
        inv = foot.matrix.inverted()
        local = np.array([tuple(inv @ (rig.matrix_world.inverted() @ Vector(p))) for p in v])
        skin = [b.matrix @ b.bone.matrix_local.inverted() for b in (foot,shin)]
        deriv = np.array([tuple(inv.to_3x3() @
                               (skin[1] @ p.co - skin[0] @ p.co)) for p in up.data.vertices])
        lens = np.linalg.norm(np.diff(local[:8*32].reshape(8,32,3),axis=0),axis=2)
        diag["marks"][f"Run f{frame} {side}"] = dict(
            triangle_pairs=len(hits), face_pairs=locations,
            per_face_band_row_pairs=dict(Counter(f"{i//32}/{j//32}" for i,j in
                                                 (sorted((f[i],f[j])) for i,j in hits))),
            contributors=sorted({(p//32,p%32) for e in locations for p in e if p<384}),
            blend_vertex_sensitivity_foot_local_XYZ_per_unit_shin=deriv[128:224].tolist(),
            connecting_edge_lengths_BU=lens.tolist())
    save_json("baseline-localization.json",diag)


def signature(a):
    return sha256(a.tobytes()).hexdigest()


def frame_key(mark):
    a,f = mark
    return f"{a} f{f:g}" if a else "Bind"


def world_buffer():
    dg = bpy.context.evaluated_depsgraph_get()
    rig = bpy.data.objects[pri.RIG].evaluated_get(dg)
    bone = np.array([tuple(map(tuple,b.matrix)) for b in rig.pose.bones])
    parts = {}
    for o in sorted(bpy.context.scene.objects,key=lambda o:o.name):
        if not band.visible(o):
            continue
        e = o.evaluated_get(dg)
        d = e.data
        d.calc_loop_triangles()
        v = np.empty(3*len(d.vertices),np.float32)
        d.vertices.foreach_get("co",v)
        # Match pipeline's Blender float32 matrix-vector multiplication exactly.
        pts = np.array([tuple(e.matrix_world @ Vector(p)) for p in v.reshape(-1,3)])
        t = np.empty(3*len(d.loop_triangles),np.int32)
        d.loop_triangles.foreach_get("vertices",t)
        f = np.empty(len(d.loop_triangles),np.int32)
        d.loop_triangles.foreach_get("polygon_index",f)
        parts[o.name] = (pts,t.reshape(-1,3),f)
    assert set(band.CASE) <= parts.keys()
    return bone, parts


def snapshot():
    scene_state, collections = band.filesnap(pri.SHAPES[:2])
    uppers = {}
    for s in band.BOOTS:
        o = bpy.data.objects[pri.UPPER+s]
        m = old.mesh(o)
        uppers[s] = (old.obj(o),m[:5]+m[6:],m[5])
    return (scene_state,collections),uppers


def buffers(apply, recipe=None):
    load()
    if apply:
        assert delta(True)==recipe
    scene, u = snapshot()
    result = {}
    for mark in POSES:
        band.set_pose(mark if mark[0] else None)
        result[frame_key(mark)] = world_buffer()
    return scene,u,result


def straddles(a, b):
    """Edge intersections of triangle batch a with plane batch b."""
    n = np.cross(b[:,1]-b[:,0],b[:,2]-b[:,0])
    nl = np.linalg.norm(n,axis=1)
    n /= np.maximum(nl,1e-30)[:,None]
    d = np.einsum("ijk,ik->ij",a-b[:,:1],n)
    d[np.abs(d)<1e-9] = 0
    k = [1,2,0]
    den = d-d[:,k]
    fraction = np.divide(d,den,out=np.zeros_like(d),where=den!=0)
    good = ((d*d[:,k])<=0)&(den!=0)
    p = a + fraction[...,None]*(a[:,k]-a)
    return n, good, p


def exact_segments(v,t,pairs):
    """Intersect both triangle/plane intervals on the common 3D line.

    Excludes grazing/coplanar contacts from segment measurements. Does not
    treat stacked triangles or total intersection length as penetration depth.
    """
    if not pairs:
        return np.empty((0,2,3)), []
    a,b = (v[t[np.array(pairs)[:,i]]] for i in (0,1))
    na,ma,pa = straddles(a,b)
    nb,mb,pb = straddles(b,a)
    u = np.cross(na,nb)
    norm = np.linalg.norm(u,axis=1)
    u /= np.maximum(1e-30,norm)[:,None]
    ref = pa[np.arange(len(a)),ma.argmax(1)]
    xa, xb = (np.einsum("ijk,ik->ij",p-ref[:,None],u) for p in (pa,pb))
    lo = np.maximum(np.where(ma,xa,np.inf).min(1),np.where(mb,xb,np.inf).min(1))
    hi = np.minimum(np.where(ma,xa,-np.inf).max(1),np.where(mb,xb,-np.inf).max(1))
    k = np.flatnonzero((norm>1e-8)&(hi-lo>1e-7))
    return ref[k,None]+np.stack((lo[k],hi[k]),axis=1)[...,None]*u[k,None],k


def intersection(g):
    v,t,f,bvh = g
    pairs = self_indices(t,bvh)
    seg, k = exact_segments(v,t,pairs)
    if len(seg):
        lens = np.linalg.norm(seg[:,1]-seg[:,0],axis=1)
        p = seg.reshape(-1,3)
        i,j = pairs[k[int(lens.argmax())]]
        key = lambda i: band_name(int(f[i]))
        by_zone = Counter("/".join(sorted((key(pairs[h][0]),key(pairs[h][1])))) for h in k)
        extent = dict(bbox_BU=pri.bounds(p), bbox_diagonal_BU=float(np.linalg.norm(np.ptp(p,axis=0))),
                      segment_length_sum_BU=float(lens.sum()),
                      longest=dict(length_BU=float(lens.max()), end_world_XYZ_BU=seg[lens.argmax()].tolist(),
                                   triangle_ids=[i,j],polygon_ids=[int(f[i]),int(f[j])]))
    else:
        by_zone, extent = {}, None
    return dict(bvh_pairs=len(pairs), noncoplanar_segment_pairs=len(seg), segment_pairs_by_zone=by_zone,
                distinct_face_pairs=len({tuple(sorted((f[i],f[j]))) for i,j in pairs}),extent=extent)


def band_name(poly):
    if poly < 384:
        return f"wall_{poly//32}"
    return "foot_closure" if poly<448 else "shaft_inner_closure"


def volume(q):
    q = q-q[0,0]
    return float(np.einsum("ij,ij->i",q[:,0],np.cross(q[:,1],q[:,2])).sum()/6)


def shape(g, rest):
    v,t,f,_ = g
    l = v[:8*32].reshape(8,32,3)[3:8]
    s = l-l.mean(1,keepdims=True)
    area = np.linalg.norm(np.cross(s,np.roll(s,-1,axis=1)).sum(1)*.5,axis=1)
    # Close rows 3–7 with artificial fans for the section-volume witness only.
    # Blender recalculated global face winding; orient the fans from the actual
    # directed boundary edges, not a presumed L/R winding.
    ts = t[(f>=3*32)&(f<7*32)]
    bucket = np.concatenate((ts[:,[0,1]],ts[:,[1,2]],ts[:,[2,0]]))
    caps = []
    for r,line in ((3,l[0]),(7,l[-1])):
        a,b = bucket[((bucket//32)==r).all(1)].T
        assert len(a)==32
        caps.append(np.stack((v[b],v[a],np.broadcast_to(line.mean(0),v[a].shape)),axis=1))
    e = np.diff(l,axis=0)
    lengths = np.linalg.norm(e,axis=2)
    ratio = lengths/rest
    norm = e/np.maximum(1e-30,lengths[...,None])
    meridian_dots = (norm[1:]*norm[:-1]).sum(2)
    min_i = np.unravel_index(ratio.argmin(),ratio.shape)
    k = np.unravel_index(meridian_dots.argmin(),meridian_dots.shape)
    return dict(upper_signed_tetra_volume_BU3=volume(v[t]),
                transition_signed_fan_volume_BU3=volume(np.concatenate([v[ts],*caps])),
                ring_area_vector_magnitudes_BU2=area.tolist(),
                smallest_meridian_edge=dict(posed_to_bind=float(ratio.min()),
                    row=int(3+min_i[0]),sector=int(min_i[1]), endpoints_world_XYZ_BU=
                    l[min_i[0]:min_i[0]+2,min_i[1]].tolist()),
                sharpest_meridian_turn=dict(degrees=float(np.degrees(np.arccos(
                    np.clip(meridian_dots[k],-1,1)))), row=int(4+k[0]),sector=int(k[1]),
                    polyline_world_XYZ_BU=l[k[0]:k[0]+3,k[1]].tolist()))


def geometries(buffer):
    return {n:(v,t,f,band.tree(v,t)) for n,(v,t,f) in buffer.items()}


def joined(parts):
    vertices, tris, ids = [], [], []
    offset = 0
    for n,(v,t,*_) in parts.items():
        vertices.append(v)
        tris.append(t+offset)
        ids.extend([n]*len(t))
        offset += len(v)
    return band.tree(np.concatenate(vertices),np.concatenate(tris)),ids


def projections(before, after, side):
    """Depth-test identical ortho grids against all placed meshes.

    Loss to clothing means same-boot first hit -> visible skin/cloth first
    hit in the same fixed ray; not total visible sock above the rim.
    """
    nick = [p+side for p in (pri.UPPER,pri.SOLE,band.CAP)]
    v = before[nick[0]][0]
    origin = (v.min(0)+v.max(0))/2
    world = np.concatenate([parts[n][0] for n in nick for parts in (before,after)])
    boot = [joined({n:parts[n] for n in nick})[0] for parts in (before,after)]
    scene = [joined({n:g for n,g in parts.items() if n not in nick}) for parts in (before,after)]
    result = {}
    sign = 1 if side=="L" else -1
    for name,d in (("outer",(sign*7,-2,.9)),("front",(-5.7,-9.9,4.84)),
                   ("inside",(-sign*7,-2,.9))):
        d = np.array(d)/np.linalg.norm(d)
        x = np.cross([0.,0.,1.],d)
        x /= np.linalg.norm(x)
        y = np.cross(d,x)
        xy = (world-origin) @ np.array([x,y]).T
        xy0 = np.floor(xy.min(0)/PITCH).astype(int)
        xy1 = np.ceil(xy.max(0)/PITCH).astype(int)
        xs,ys = [PITCH*(np.arange(lo,hi)+.5) for lo,hi in zip(xy0,xy1)]
        rays = (origin+10*d+ys[:,None,None]*y+xs[None,:,None]*x).reshape(-1,3)
        direct = -Vector(d)
        added, removed, coverage0, coverage1, foreground0, foreground1 = (0,)*6
        new, recovered, witness = Counter(), Counter(), {}
        for p in rays:
            bp, tp = [b.ray_cast(p,direct,20.) for b in boot]
            b0, b1 = bp[0] is not None, tp[0] is not None
            coverage0 += b0
            coverage1 += b1
            removed += b0 and not b1
            added += b1 and not b0
            if not (b0 or b1) or bp[3] == tp[3]:
                continue
            g0,g1 = [s.ray_cast(p,direct,20.) for s,_ in scene]
            old_front = b0 and (g0[0] is None or bp[3]<g0[3])
            new_front = b1 and (g1[0] is None or tp[3]<g1[3])
            foreground0 += old_front and not new_front
            foreground1 += new_front and not old_front
            if old_front and not new_front and g1[0] is not None:
                part = scene[1][1][g1[2]]
                if part.startswith(GARMENT):
                    new[part] += 1
                    gap = tp[3]-g1[3] if b1 else None
                    if part not in witness or (gap is not None and
                         (witness[part]["cloth_ahead_of_trial_boot_BU"] is None or
                          gap>witness[part]["cloth_ahead_of_trial_boot_BU"])):
                        witness[part] = dict(world_XYZ_BU=list(g1[0]),
                                             cloth_ahead_of_trial_boot_BU=gap)
            if new_front and not old_front and g0[0] is not None:
                part = scene[0][1][g0[2]]
                if part.startswith(GARMENT):
                    recovered[part] += 1
        result[name] = dict(silhouette_BU2=[coverage0*PITCH**2,coverage1*PITCH**2],
                            silhouette_gained_lost_samples=[added,removed],
                            frontend_boot_gained_lost_samples=[foreground1,foreground0],
                            new_garment_pixels=dict(new), restored_boot_over_garment_pixels=dict(recovered),
                            new_garment_witness=witness)
    return result


def measure_side(g, side, rest):
    u,s,c = (g[p+side] for p in (pri.UPPER,pri.SOLE,band.CAP))
    other_names = sorted(n for n in g if n not in (pri.UPPER+side,pri.SOLE+side,band.CAP+side))
    # Record confirmed triangle witnesses separately from intentional inner
    # facing/mouth and the fixed upper-to-sole junction insertion.
    contacts = {}
    for n in other_names:
        p = u[3].overlap(g[n][3])
        if p:
            contacts[n] = dict(bvh_pairs=len(p),
                external_pairs=int(sum(u[2][i]<9*32 for i,j in p)),
                transition_pairs=int(sum(3*32<=u[2][i]<7*32 for i,j in p)))
    rim_faces = u[1][(u[2]>=7*32)&(u[2]<12*32)]
    rim_points = band.surface_samples(u[0][7*32:13*32],rim_faces-7*32)
    cloth = [n for n in g if n.startswith(GARMENT) and n.endswith(".001")== (side=="L")]
    rim = {n:min(g[n][3].find_nearest(p)[3] for p in rim_points) for n in cloth}
    eo = bpy.data.objects[band.CAP+side].evaluated_get(bpy.context.evaluated_depsgraph_get())
    attach = cc.section(band.CAP+side, (*c[:2],c[3],eo),
                        (*u[:2],u[3],None),(*s[:2],s[3],None))
    return dict(self_crossings=intersection(u), shape=shape(u,rest), contacts=contacts,
                cap_fit=attach, cap_upper_pair_count=len(c[3].overlap(u[3])),
                cap_sole_pair_count=len(c[3].overlap(s[3])),
                sole_minZ_BU=float(s[0][:,2].min()),protected_rim_to_garment_min_sampled_BU=rim)


def compare():
    assert json.loads((HERE/"baseline-localization.json").read_text())["source_sha256"]==band.BASE_SHA
    old.load(band.PRIMARY)
    raw_primary = band.meshes_snapshot(pri.SHAPES)
    old.load(band.BASE)
    assert band.meshes_snapshot(pri.SHAPES)==raw_primary
    load()
    recipe = delta(False)
    frozen0,u0,base = buffers(False)
    frozen1,u1,trial = buffers(True,recipe)
    assert frozen0==frozen1
    for side in band.BOOTS:
        meta,mesh,w0 = u0[side]
        assert (meta,mesh) == u1[side][:2]
        w1 = u1[side][2]
        assert {i for i in range(len(w0)) if w0[i]!=w1[i]}==recipe.keys()
    proof, results = {}, {}
    bind_eval_delta = {}
    rest = {side: np.linalg.norm(np.diff(base["Bind"][1][pri.UPPER+side][0][:256].reshape(
                                         8,32,3)[3:8],axis=0),axis=2) for side in band.BOOTS}
    for mark in POSES:
        key = frame_key(mark)
        bones0, p0 = base[key]
        bones1, p1 = trial[key]
        assert np.array_equal(bones0,bones1) and p0.keys()==p1.keys()
        locked = {}
        for n,(v,t,f) in p0.items():
            q,w,p = p1[n]
            # Blender can choose a different diagonal on a posed quad. Mesh
            # polygon connectivity itself is asserted above in the data lock.
            if not n.startswith(pri.UPPER):
                assert np.array_equal(t,w) and np.array_equal(f,p)
                assert np.array_equal(v,q), (key,n)
                locked[n] = signature(v)
            elif key=="Bind":
                assert np.array_equal(t,w) and np.array_equal(f,p)
                # A weighted sum of rest-identity matrices can differ by a
                # float32 ULP. Unposed stored bind vertices are checked exact
                # by snapshot; log the evaluated residual, not a bit claim.
                bind_eval_delta[n] = float(np.linalg.norm(v-q,axis=1).max())
                assert bind_eval_delta[n]<2e-6, (n,bind_eval_delta[n])
        proof[key] = dict(bones_sha256=signature(bones1),
            protected_visible_meshes_world_xyz_sha256=pri.content_hash(locked), soles_caps_rims={})
        g0,g1 = map(geometries,(p0,p1))
        rec = results[key] = {}
        band.set_pose(mark if mark[0] else None)  # for saved cap fit-role labels
        for s in band.BOOTS:
            a,b = p0[pri.UPPER+s][0],p1[pri.UPPER+s][0]
            untouched = sorted(set(range(len(a)))-recipe.keys())
            assert np.array_equal(a[untouched],b[untouched]), (key,s)
            proof[key]["soles_caps_rims"][s] = dict(
                sole=locked[pri.SOLE+s], cap=locked[band.CAP+s], rim=signature(a[224:416]),
                entire_untouched_upper_subset=signature(a[untouched]))
            left, right = (measure_side(g,s,rest[s]) for g in (g0,g1))
            assert left["sole_minZ_BU"]==right["sole_minZ_BU"]
            assert left["protected_rim_to_garment_min_sampled_BU"]==right["protected_rim_to_garment_min_sampled_BU"]
            assert left["cap_sole_pair_count"]==right["cap_sole_pair_count"]
            coverage = projections(g0,g1,s) if key!="Bind" else None
            rec[s] = dict(baseline=left, trial=right, views=coverage)
        if key=="Bind":
            for s, p in rec.items():
                a,b = p["baseline"],p["trial"]
                assert a["self_crossings"]["noncoplanar_segment_pairs"]==\
                       b["self_crossings"]["noncoplanar_segment_pairs"]==0, s
                for k in ("exposed_shell_to_upper_BU","backing_to_upper_BU",
                          "bottom_shell_rim_to_sole_BU"):
                    assert np.allclose(a["cap_fit"][k],b["cap_fit"][k],atol=2e-6,rtol=0), (s,k)
        if key=="Bind" or mark[1]%1==0:
            print(f"Compared {key}",flush=True)
    data = dict(blender=bpy.app.version_string, source_sha256=band.BASE_SHA,
        primary_sha256=band.PRIMARY_SHA, script_sha256=band.digest(Path(__file__)),
        reference_run_png_sha256=band.digest(band.HERE/"stress-run.png"),
        baseline_localization_sha256=band.digest(HERE/"baseline-localization.json"),
        protected_source_snapshot_sha256=pri.content_hash(frozen0),
        trial_group_weights_sha256=pri.content_hash({s:u1[s][2] for s in band.BOOTS}),
        recipe_sha256=pri.content_hash(recipe), mirrored_foot_shin_recipe=recipe,
        bind_max_evaluated_upper_xyz_delta_BU=bind_eval_delta,
        frame_fps=24, projection_pitch_BU=PITCH, lock_proof=proof, results=results)
    save_json("measurements.json",data)


def render(directory):
    data = json.loads((HERE/"measurements.json").read_text())
    assert data["script_sha256"]==band.digest(Path(__file__))
    directory.mkdir(parents=True,exist_ok=True)
    cameras = {}
    for mode in ("baseline","trial"):
        load()
        recipe = delta(mode=="trial")
        assert pri.content_hash(recipe)==data["recipe_sha256"]
        scene,cam = review.setup()
        for frame,side in STRESS:
            band.set_pose(("Run",frame,side))
            if mode=="baseline":
                points,_ = pri.evaluated(pri.UPPER+side,bpy.context.evaluated_depsgraph_get())
                cameras[frame] = ((points.min(0)+points.max(0))*.5,
                                  (7 if side=="L" else -7,-2,.9))
            centre,direction = cameras[frame]
            review.render(scene,cam,directory/f"{mode}-{frame}.png",centre,direction,475,375,1.48)
        band.set_pose(("Run",4,"R"))
        # Whole-character front oblique / 41° approximation, same as Primary 01.
        centre,direction,_,_ = pri.VIEWS["gameplay"]
        review.render(scene,cam,directory/f"{mode}-context.png",centre,direction,495,385)


def sheets(directory):
    from PIL import Image, ImageDraw, ImageFont

    def sheet(filename,title,rows,w,h):
        im = Image.new("RGB",(2*w+42,98+(h+31)*len(rows)+15),"#1e282b")
        draw = ImageDraw.Draw(im)

        def text(x,y,value,size,bold=False):
            f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans"
                                   + ("-Bold" if bold else "")+".ttf",size)
            draw.text((x,y),value,font=f,fill="#e5efef")

        text(14,10,title,23,True)
        text(14,44,"Native Blender clay · bare upper + approved cap in both columns",15)
        text(14,73,"LOCKED BASELINE",14,True)
        text(w+28,73,"ONE WEIGHT-ONLY TRIAL",14,True)
        for i,(key,label) in enumerate(rows):
            y = 98+i*(h+31)
            text(14,y,label,14,True)
            for j,mode in enumerate(("baseline","trial")):
                with Image.open(directory/f"{mode}-{key}.png") as source:
                    im.paste(source.convert("RGB"),(14+j*(w+14),y+24))
        im.save(HERE/filename,optimize=True)

    sheet("stress-run.png","Run / ankle bend at matched poses",
          [(f,f"Run f{f} ({s}) · outer oblique") for f,s in STRESS],475,375)
    sheet("gameplay-scale.png","Run / whole character at gameplay scale",
          [("context","Run f4 · fixed 41° approximation, not a runtime capture")],495,385)


if __name__ == "__main__":
    if sys.argv[1:2]==["sheets"]:
        sheets(Path(sys.argv[2]))
    else:
        setup()
        args = sys.argv[sys.argv.index("--")+1:]
        if args == ["diagnose"]:
            diagnose()
        elif args == ["compare"]:
            compare()
        elif len(args)==2 and args[0]=="render":
            render(Path(args[1]))
        else:
            raise SystemExit("Expected -- diagnose | -- compare | -- render DIRECTORY")
