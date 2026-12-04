"""Two in-memory Blender diagnostics; also assembles the sheets under system Python."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "sole-03/angler-boot-sole-03.blend"
LOCK = "88398be27120b7e490609ba382a62423a75e8f307fad3847965a779a7acb8511"
LABELS = ("control", "raised", "inset")
RUN = tuple(a + d for a in (3, 11) for d in (-.25, 0, .25, .5, .75, 1, 1.25))
POSES = (("Bind", 0), ("Walk", 18)) + tuple(("Run", f) for f in RUN)
ROLES = ("instep strap", "square buckle")
UPPER = "Boot upper • panelled last ."
RIG = "Angler | skeleton"
GARMENTS = ("Leg • knee flex rings", "Sock • short cream rib", "Turned cream cuff")
FPS = 24
GRID = (-.275, -.251, -.224, -.198, -.171, -.145, -.119, -.094, -.07, -.035, 0,
        .035, .07, .094, .119, .145, .171, .198, .215, .231)
WIDTH = (-1, -.88, -.53, 0, .53, .88, 1)
OCT = ((-1, -.77), (-.77, -1), (.77, -1), (1, -.77),
       (1, .77), (.77, 1), (-.77, 1), (-1, .77))


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def content_hash(value):
    return sha256(json.dumps(value, separators=(",", ":"), sort_keys=True).encode()).hexdigest()


def name(role, side):
    return f"Boot blockout • {role} .{side}"


FAST = tuple(name(r, s) for s in "RL" for r in ROLES)


def ycentre(q):
    # Facing three quarters: the outer end is heelward, the inner end toe-ward.
    return -.265 + .137*q + .077*(q/.275)**2


def halfwidth(q):
    return .078 * (1 - .24*(q/.275)**6)


def crown(q, t):
    edge = max(0, min(1, (1-abs(t))/.18, (q-GRID[0])/.025, (GRID[-1]-q)/.025))
    slope = max(0, min(1, (.215-abs(q))/.091))
    return .003 + (.011 + .021*slope*(t+1)/2)*edge


def bind_direction(view):
    return {"front": (0, -7, .28), "three-quarter": (-4.2, -7, 2.2)}[view]


def run_direction(frame, side):
    earlier = frame - (8 if side == "L" else 0) <= 3.5
    return ((-7 if side == "R" else 7), -2.25 if earlier else -1.9, 1.1 if earlier else .85)


def frame_tag(action, frame):
    return action if action == "Bind" else f"{action} f{frame:g}"


def mesh_snapshot(o):
    return old.mesh(o)


def replace_mesh(o, coords, faces, weights, smooth):
    before = o.data
    groups = [(g.name,g.lock_weight) for g in o.vertex_groups]
    active = o.vertex_groups.active_index
    new = bpy.data.meshes.new(before.name)
    new.from_pydata(coords, [], faces)
    for m in before.materials:
        new.materials.append(m)
    assert len(before.uv_layers) == 1
    layer = before.uv_layers[0]
    uv = new.uv_layers.new(name=layer.name)
    assert all(tuple(x.uv) == tuple(layer.data[0].uv) for x in layer.data)
    for loop in uv.data:
        loop.uv = layer.data[0].uv
    uv.active_render = layer.active_render
    uv.active_clone = layer.active_clone
    bmesh_recalc(new)
    for p in new.polygons:
        p.use_smooth = smooth
    o.data = new
    n = before.name
    assert not before.users
    bpy.data.meshes.remove(before)
    new.name = n
    for group, locked in groups:
        o.vertex_groups.new(name=group).lock_weight = locked
    o.vertex_groups.active_index = active
    a, b = (o.vertex_groups[f"{bone}.{o.name[-1]}"] for bone in ("foot", "shin"))
    for i, w in enumerate(weights):
        if w < 1:
            a.add([i], 1-w, "REPLACE")
        if w > 0:
            b.add([i], w, "REPLACE")
    new.update()


def bmesh_recalc(mesh):
    b = bmesh.new()
    b.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(b, faces=list(b.faces))
    assert all(e.is_manifold and e.is_contiguous for e in b.edges)
    assert b.calc_volume(signed=True) > 0
    b.to_mesh(mesh)
    b.free()


class Geo:
    def __init__(self, o, world=True):
        d = o.data
        d.calc_loop_triangles()
        self.x = np.array([tuple(o.matrix_world @ v.co if world else v.co) for v in d.vertices])
        self.t = np.array([tuple(p.vertices) for p in d.loop_triangles])
        self.lo, self.hi = self.x.min(0), self.x.max(0)
        self.b = BVHTree.FromPolygons(self.x.tolist(), self.t.tolist(), all_triangles=True)

    def hit(self, origin, direction, limit=100):
        return self.b.ray_cast(origin, direction, limit)

    def intersects_bbox(self, g):
        return (self.hi >= g.lo).all() and (self.lo <= g.hi).all()


def build(side, mode):
    upper = bpy.data.objects[UPPER + side]
    base = Geo(upper, world=False)
    sign = -1 if side == "R" else 1
    shin_group = upper.vertex_groups[f"shin.{side}"].index
    shin = {v.index: next((g.weight for g in v.groups if g.group == shin_group), 0.)
            for v in upper.data.vertices}

    def point(q, t):
        x, y = sign*(.503 + q), ycentre(q) + t*halfwidth(q)
        p, _, i, _ = base.hit((x, y, 1.5), (0, 0, -1))
        assert p is not None and p.z > .19, (side, q, t)
        ids = base.t[i]
        a, b, c = base.x[ids]
        mat = np.stack((b[:2]-a[:2], c[:2]-a[:2]), axis=1)
        u, v = np.linalg.solve(mat, np.array(p[:2])-a[:2])
        w = (1-u-v)*shin[ids[0]] + u*shin[ids[1]] + v*shin[ids[2]]
        return p, max(0, min(1, w))

    # Closed common strap: buried underside, leather bevel, distributed upper weights.
    nr, nc = len(GRID), len(WIDTH)
    total = nr*nc
    pts, weights, faces = [], [], []
    for buried in (False, True):
        for q in GRID:
            for t in WIDTH:
                p, w = point(q, t)
                p.z += -.013 if buried else crown(q, t)
                pts.append(p)
                weights.append(w)
    for i in range(nr-1):
        for j in range(nc-1):
            k = i*nc+j
            f = (k, k+nc, k+nc+1, k+1)
            faces.extend((f, tuple(v+total for v in reversed(f))))
    rim = list(range(nc)) + [i*nc+nc-1 for i in range(1, nr)]
    rim += list(range(total-2, total-nc-1, -1)) + [i*nc for i in range(nr-2, 0, -1)]
    faces += [(a,b,b+total,a+total) for a,b in zip(rim, rim[1:]+rim[:1])]
    replace_mesh(bpy.data.objects[name(ROLES[0], side)], pts, faces, weights, True)

    # Both use one stiff, slightly crowned square hoop. The second differs only
    # in its depth: same X/Y footprint, lip and opening, no mesh cut on the upper.
    # Plane of the upper face rises to the rear for a stronger front projection.
    pts, faces = [], []
    for rw, rh, lift in ((.094,.071,-.002), (.098,.073,.017), (.091,.066,.025),
                         (.066,.046,.025), (.061,.041,.018), (.061,.041,-.002)):
        for x, y in OCT:
            q = x*rw
            t = y*rh/halfwidth(q)
            p, _ = point(q, t)
            p.z += crown(q, t) + lift - (.013 if mode == "inset" else 0)
            pts.append(p)
    for a in range(6):
        for i in range(8):
            j, b = (i+1) % 8, (a+1) % 6
            faces.append((8*a+i, 8*a+j, 8*b+j, 8*b+i))
    replace_mesh(bpy.data.objects[name(ROLES[1], side)], pts, faces, [0.]*len(pts), False)


def load(mode):
    assert digest(BASE) == LOCK
    bpy.ops.wm.open_mainfile(filepath=str(BASE), load_ui=False)
    s = bpy.context.scene
    assert s.render.fps == FPS and s.render.fps_base == 1
    frozen = old.snap(FAST)
    wrappers = {n: old.obj(bpy.data.objects[n]) for n in FAST}
    if mode != "control":
        for side in "RL":
            build(side, mode)
    assert frozen == old.snap(FAST), "Nonfastening static snapshots changed"
    assert wrappers == {n: old.obj(bpy.data.objects[n]) for n in FAST}
    meshes = {n: mesh_snapshot(bpy.data.objects[n]) for n in FAST}
    return frozen, meshes


def set_pose(action, frame):
    bpy.data.objects[RIG].data.pose_position = "REST" if action == "Bind" else "POSE"
    if action == "Bind":
        bpy.context.view_layer.update()
    else:
        review.pose(action, frame)


def excluded(n):
    return n.startswith(("Rod and reel", "Back net"))


def pose_lock(dg):
    # Byte digest of all untouched evaluated mesh positions (equipment included)
    # plus armature pose matrices; static snapshots cover topology/keys and state.
    h = sha256()
    for o in sorted(bpy.context.scene.objects, key=lambda o: o.name):
        if o.type == "MESH" and o.name not in FAST:
            e = o.evaluated_get(dg)
            arr = np.array([tuple(e.matrix_world @ v.co) for v in e.data.vertices], dtype="<f4")
            h.update(o.name.encode()); h.update(arr.tobytes())
    for b in bpy.data.objects[RIG].evaluated_get(dg).pose.bones:
        h.update(b.name.encode())
        h.update(np.array(b.matrix, dtype="<f4").tobytes())
    return h.hexdigest()


def geo_set(dg):
    return {o.name: Geo(o.evaluated_get(dg)) for o in bpy.context.scene.objects
            if o.type == "MESH" and not (excluded(o.name) or o.hide_render)}


def first_hit(geo, p, direction):
    # Orthographic rays toward p, also slightly beyond p for open aperture backing.
    orig = p + direction*5
    for n, g in geo.items():
        alt, _, _, dist = g.hit(orig, -direction, 6)
        if alt is not None:
            yield dist, n


def inside_samples(part, cloth):
    """Sample *cloth* surface in a closed accessory (never assume open cuffs are solid)."""
    tris = cloth.x[cloth.t]
    near = (tris.max(1) >= part.lo).all(1) & (tris.min(1) <= part.hi).all(1)
    ray = Vector((.371,.521,.769)).normalized()
    out = []
    for j in np.flatnonzero(near):
        for a in range(13):
            for b in range(13-a):
                p = (a*tris[j,0] + b*tris[j,1] + (12-a-b)*tris[j,2])/12
                if ((p < part.lo) | (p > part.hi)).any():
                    continue
                _, normal, _, _ = part.hit(p, ray)
                if normal is None or normal.dot(ray) <= 0:
                    continue
                _, other, _, _ = part.hit(p, -ray)
                if other is None or other.dot(ray) >= 0:
                    continue
                _, _, _, depth = part.b.find_nearest(p)
                if depth > 2e-5:
                    out.append((Vector(p),depth,int(j)))
    return out


def contact(part, cloth, visibility=None):
    if not part.intersects_bbox(cloth):
        return None
    pairs = part.b.overlap(cloth.b)
    pts = inside_samples(part, cloth)
    if not pairs and not pts:
        return None
    result = dict(pairs=len(pairs), crossed_other_triangles=len({j for _,j in pairs}),
                  interior_other_samples=len(pts),
                  max_sampled_inside_depth=round(max((p[1] for p in pts), default=0),8))
    if visibility and pairs:
        geo, direction, part_n, cloth_n = visibility
        hit_classes = Counter()
        # Interior points can't themselves be frontmost on a closed solid.
        # Instead trace the actual joining edge of each pair of triangles.
        for i,j in sorted(pairs):
            a,b = [[Vector(v) for v in g.x[g.t[k]]] for g,k in ((part,i),(cloth,j))]
            ends = []
            for tri, other in ((a,b),(b,a)):
                for start,end in zip(tri,tri[1:]+tri[:1]):
                    axis = end-start
                    hit = intersect_ray_tri(*other,axis,start,True)
                    if hit is not None and -.000005 <= (hit-start).dot(axis.normalized()) <= axis.length+.000005:
                        if not any((hit-p).length<.000005 for p in ends):
                            ends.append(hit)
            if len(ends)!=2:
                hit_classes["no stable cut segment"] += 1
                continue
            for t in (.18,.50,.82):
                p = ends[0].lerp(ends[1],t)
                dist, front = min(first_hit(geo,p,direction), default=(0,None))
                if front in (part_n, cloth_n) and abs(dist-5)<.00015:
                    label = "visible crossing"
                else:
                    label = "occluded by tested surfaces" if front in (part_n, cloth_n) else (
                        "occluded by " + (front or "no hit"))
                hit_classes[label] += 1
        result["outer_view_crossing_probes"] = dict(hit_classes)
    return result


def projected_without_contact(part, target, direction):
    """Same orthographic image rays through both surfaces, despite no sampled 3D contact."""
    cover = Counter()
    # Fixed probes on face centres plus vertices. Counts are descriptive only.
    for a in np.concatenate((part.x,part.x[part.t].mean(1))):
        q = Vector(a) + direction*5
        _, _, _, d = target.hit(q,-direction,6)
        if d is not None:
            _, _, _, p = part.hit(q,-direction,6)
            if p is not None:
                cover["garment in front" if d<p else "accessory in front"] += 1
    return dict(cover)


def projections(geo, side, mode, direction):
    strap, buckle = (name(r,side) for r in ROLES)
    g = geo[buckle]
    direction = Vector(direction).normalized()
    inds = slice(16,24) if mode == "control" else slice(24,32)
    ring = g.x[inds]
    centre = ring.mean(0)
    area = abs(sum(Vector(a-centre).cross(Vector(b-centre)).dot(direction)
                   for a,b in zip(ring, np.roll(ring,-1,axis=0)))/2)
    classes = Counter()
    for a,b in zip(ring,np.roll(ring,-1,axis=0)):
        for i in range(1,9):
            for j in range(1,9-i):
                p = Vector((a*i + b*j + centre*(9-i-j))/9)
                _, n = min(first_hit(geo,p,direction), default=(0,None))
                classes["strap backing" if n == strap else "rim first" if n == buckle else (n or "empty")] += 1
    return {"aperture_projected_area_BU2": round(area,8), "aperture_first_hit_samples": dict(classes)}


def bounds(x):
    return [x.min(0).tolist(), x.max(0).tolist()]


def self_cross(g):
    return sum(i<j and not (set(g.t[i]) & set(g.t[j])) for i,j in g.b.overlap(g.b))


def measure():
    report = dict(control_sha256=LOCK, script_sha256=digest(Path(__file__)),
                  blender=bpy.app.version_string, fps=FPS, variants={})
    lock_static, poses = None, {}
    meshes_by_mode = {}
    for mode in LABELS:
        snap, meshes = load(mode)
        if lock_static is None:
            lock_static = snap
        assert lock_static == snap
        meshes_by_mode[mode] = meshes
        data = report["variants"][mode] = dict(
            geometry_sha256=content_hash(meshes), parts={n:content_hash(m) for n,m in meshes.items()}, poses={})
        for action, f in POSES:
            set_pose(action, f)
            dg = bpy.context.evaluated_depsgraph_get()
            tag = frame_tag(action, f)
            lock = pose_lock(dg)
            assert lock == poses.setdefault(tag, lock), f"Nonfastening motion changed at {tag}"
            g = geo_set(dg)
            row = data["poses"][tag] = {}
            marked = "R" if f < 8 else "L"
            if action == "Run":
                upper = g[UPPER+marked]
                data.setdefault("run_camera_centres", {})[tag] = ((upper.lo+upper.hi)/2).tolist()
            for side in "RL":
                here = row[side] = {}
                same_boot = {n for n in g if n.endswith("."+side) and n.startswith(("Boot","Sole"))}
                here["boot_bounds"] = bounds(np.concatenate([g[n].x for n in sorted(same_boot)]))
                if action == "Bind":
                    here["aperture"] = {view: projections(g,side,mode,bind_direction(view))
                                        for view in ("front","three-quarter")}
                for role in ROLES:
                    n = name(role, side)
                    part = g[n]
                    crossing = self_cross(part)
                    assert mode == "control" or crossing == 0, (mode,tag,n,crossing)
                    desc = here[role] = dict(bounds=bounds(part.x), self_crossing_pairs=crossing,
                                             triangles=len(part.t), wardrobe={}, seating={}, adjoining_trim={},
                                             opposite_boot={}, projected_without_contact={})
                    view = Vector(run_direction(f, marked)).normalized() if action == "Run" and side == marked else None
                    for other, target in g.items():
                        if other == n:
                            continue
                        if other in same_boot:
                            bucket = ("seating" if other == UPPER+side or other in FAST else "adjoining_trim")
                        elif other.startswith(("Boot","Sole")):
                            bucket = "opposite_boot"
                        else:
                            bucket = "wardrobe"
                        seen = (g,view,n,other) if view is not None and bucket == "wardrobe" else None
                        if hit := contact(part,target,seen):
                            desc[bucket][other] = hit
                        elif seen and other.startswith(GARMENTS+("Denim •",)):
                            if seen_in_projection := projected_without_contact(part,target,view):
                                desc["projected_without_contact"][other] = seen_in_projection
        for side in "RL":
            old_bind = report["variants"]["control"]["poses"]["Bind"][side]["boot_bounds"]
            assert np.allclose(old_bind, data["poses"]["Bind"][side]["boot_bounds"], atol=2e-6,rtol=0)
    for s in "RL":
        a,b = (meshes_by_mode[m][name(ROLES[0],s)] for m in ("raised","inset"))
        assert a == b
        a,b = (meshes_by_mode[m][name(ROLES[1],s)] for m in ("raised","inset"))
        assert a[:6] == b[:6] and a[7:11] == b[7:11]
        diff = np.array(a[6]) - np.array(b[6])
        assert np.allclose(diff, (0,0,.013), atol=1e-7,rtol=0)
    report["protection"] = dict(static_snapshots_exact=True, checked_pose_mesh_and_bone_sha256=poses,
                                bind_boot_AABB_exact_within_2e_6=True,
                                raised_inset_strap_exact=True, buckle_delta_Z_BU=.013)
    report["camera_settings"] = {
        "Bind target": (0,-.075,.54),
        "Bind": {v:bind_direction(v) for v in ("front","three-quarter")},
        "Bind orthographic horizontal span": 2.56, "Bind pixels": (600,405),
        "Walk f18 gameplay target": (0,0,1.96),
        "Walk f18 direction": (9.7,6,4.84), "Walk f18 vertical FOV degrees": 41,
        "Walk f18 pixels": (810,630),
        "Run": {f"{f:g}": run_direction(f, "L" if f>=8 else "R") for f in RUN},
        "Run targets": "evaluated marked-side upper world AABB centres in Sole03",
        "Run orthographic span": 1.56, "Run pixels": (410,420),
        "shading": "blockout/review.py setup: Workbench, paint.sl studio, 16 AA, neutral 0.65, cavity, Standard"}
    (HERE/"measurements.json").write_text(json.dumps(report,indent=2)+"\n")
    print({m: report["variants"][m]["geometry_sha256"] for m in LABELS})


def render_all(directory):
    loaded = json.loads((HERE/"measurements.json").read_text())
    assert loaded["script_sha256"] == digest(Path(__file__))
    for mode in LABELS:
        _, meshes = load(mode)
        assert content_hash(meshes) == loaded["variants"][mode]["geometry_sha256"]
        s, cam = review.setup()
        set_pose("Bind", 0)
        for v in ("front","three-quarter"):
            review.render(s,cam,directory/f"{mode}-{v}.png",(0,-.075,.54),bind_direction(v),600,405,2.56)
        set_pose("Walk", 18)
        review.render(s,cam,directory/f"{mode}-walk.png",(0,0,1.96),(9.7,6,4.84),810,630)
        for f in RUN:
            side = "R" if f<8 else "L"
            set_pose("Run", f)
            dg = bpy.context.evaluated_depsgraph_get()
            g = Geo(bpy.data.objects[UPPER+side].evaluated_get(dg))
            target = (g.lo+g.hi)/2
            review.render(s,cam,directory/f"{mode}-run-{f:g}.png",target,run_direction(f,side),410,420,1.56)


def sheets(directory):
    from PIL import Image, ImageDraw, ImageFont, ImageOps
    data = json.loads((HERE/"measurements.json").read_text())

    def font(size, bold=False):
        return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans"+
                                  ("-Bold" if bold else "")+".ttf",size)

    def sheet(filename, title, note, rows, tile):
        w, h = tile
        out = Image.new("RGB",(32+3*w+20,111+len(rows)*(h+53)+10),"#1e282b")
        d = ImageDraw.Draw(out)
        d.text((16,12),title,font=font(26,True),fill="#f0f2ec")
        d.text((16,49),note,font=font(14),fill="#c2cfd0")
        for i, m in enumerate(("SOLE 03  /  CONTROL","A  /  SHALLOW RAISED","B  /  PARTLY INSET")):
            d.text((16+i*(w+10),82),m,font=font(14,True),fill="#f0f2ec")
        for k,(which,label,info) in enumerate(rows):
            y = 111+k*(h+53)
            d.text((16,y), label,font=font(15,True),fill="#f0f2ec")
            for i, m in enumerate(LABELS):
                x = 16+i*(w+10)
                im = Image.open(directory/f"{m}-{which}.png").convert("RGB")
                im = ImageOps.pad(im,(w,h),method=Image.Resampling.LANCZOS,color="#242e31")
                out.paste(im,(x,y+23))
                if info:
                    d.text((x,y+28+h),info[m],font=font(13),fill="#c2cfd0")
        out.save(HERE/filename,optimize=True)

    sheet("neutral-context.png","Angler boots / fastening relief",
          "Matched neutral bind views and Walk f18 context • Blender clay, not runtime",
          [("front","Bind / front",None),("three-quarter","Bind / front three-quarter",None),
           ("walk","Walk f18 / Riverside gameplay-distance approximation",None)],(460,320))
    for side, fs in (("R",RUN[:7]),("L",RUN[7:])):
        rows = []
        for f in fs:
            frame = f"Run f{f:g}"
            info = {}
            for mode in LABELS:
                p = data["variants"][mode]["poses"][frame][side]
                a,b = (len(p[k]["wardrobe"]) for k in ROLES)
                info[mode] = f"Intersected wardrobe meshes: strap {a}  /  buckle {b}"
            rows.append((f"run-{f:g}", frame+("  /  marked key" if f.is_integer() else ""),info))
        sheet(f"run-{side.lower()}.png",f"Angler boots / Run clearance — {'right' if side=='R' else 'left'}",
              "Matched outer obliques, 24 fps • counts include hidden crossings; zero is only at sampled poses",
              rows,(388,320))


if __name__ == "__main__":
    if len(sys.argv)>1 and sys.argv[1] == "sheets":
        sheets(Path(sys.argv[2]))
    else:
        import bmesh
        import bpy
        from mathutils import Vector
        from mathutils.bvhtree import BVHTree
        from mathutils.geometry import intersect_ray_tri
        import numpy as np
        sys.dont_write_bytecode = True
        sys.path.insert(0,str(HERE.parent/"blockout"))
        import check as old
        import review
        args = sys.argv[sys.argv.index("--")+1:]
        if args[0] == "measure":
            measure()
        elif args[0] == "render":
            render_all(Path(args[1]))
        else:
            raise ValueError(args)
