"""One Blender-only shaft panel diagnostic; no alternative geometry or export."""
from collections import Counter
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "collar-cap-02/angler-boot-collar-cap-02.blend"
PRIMARY = HERE.parent / "primary-shape-01/angler-boot-primary-shape-01.blend"
BASE_SHA = "2bf0fcafaae0390251b6a4f1bc91ae0a3040828d8056264bb35b3c3ff0a609cb"
PRIMARY_SHA = "f6106f229b2b62884759ced7338d6f63ab4771358f3f5625ab3bf29648263719"
SAVED = HERE / "angler-boot-shaft-band-01.blend"
RESULT = HERE / "measurements.json"
CAP = "Boot cap • forefoot reinforcement ."
REJECTED = "Boot collar • structured padding ."
BAND = "Boot shaft panel • diagnostic ."
CASE = ("Tackle case • bevelled leather", "Tackle case • overlapping flap")
SOCK = "Sock • short cream rib"
BOOTS = "RL"
EXCLUDED = tuple(REJECTED+s for s in BOOTS)
BANDS = tuple(BAND+s for s in BOOTS)
MARKS = (("Sprint", 9.75, "L"), ("Sprint", 10, "L"), ("Sprint", 10.25, "L"),
         ("Sprint", 3.75, "R"), ("Sprint", 4, "R"), ("Sprint", 4.25, "R"),
         ("Run", 3, "R"), ("Run", 4, "R"), ("Run", 11, "L"), ("Run", 12, "L"))
N = 32
ROW = 7
# Fixed from the locked host: front to outer sector, ending before the rear
# case/shorts interaction. This is an open-arc panel, not a full wrap.
U = (30, 30.18, 42.82, 43)
H = (.14, .23, .77, .86)
EDGE, FACE, BACK = .00085, .0035, .0012


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def setup():
    global bpy, np, Vector, BVHTree, pri, old, review
    import bpy
    import bmesh
    import numpy as np
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree

    assert digest(BASE) == BASE_SHA and digest(PRIMARY) == PRIMARY_SHA
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(HERE.parent / "blockout"))
    import check as old
    import review
    spec = importlib.util.spec_from_file_location("primary_shape_01",
                                                 PRIMARY.parent / "stage.py")
    pri = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pri)
    pri.bpy, pri.bmesh, pri.np, pri.Vector, pri.BVHTree = bpy, bmesh, np, Vector, BVHTree


def hide(names, value):
    for name in names:
        o = bpy.data.objects[name]
        o.hide_set(value)
        o.hide_render = value
        o.hide_viewport = value
    bpy.context.view_layer.update()


def clip(poly, dim, line, sign):
    out = []
    for a, b in zip(poly, poly[1:]+poly[:1]):
        x, y = sign*(a[dim]-line), sign*(b[dim]-line)
        if x >= 0:
            out.append(a)
        if x*y < 0:
            t = x/(x-y)
            out.append(tuple(line if i == dim else a[i]+(b[i]-a[i])*t for i in range(2)))
    return out


def weights(obj, index):
    return {obj.vertex_groups[g.group].name: g.weight for g in obj.data.vertices[index].groups}


def panel(side):
    host = bpy.data.objects[pri.UPPER+side]
    src = host.data
    src.calc_loop_triangles()
    name = BAND+side
    new = bpy.data.meshes.new(name)
    vertices, front, back, pos, index, skin = [], [], [], [], {}, []
    p = [v.co.copy() for v in src.vertices]
    target = {f"shin.{side}": 1.}
    # Prove rather than assume the clipped faces all have the same host skin.
    # This constant field means barycentric attachment commutes with posing;
    # the adjacent foot/shin blend is below the patch and is not edited.
    assert all(weights(host, j) == target for j in range(N*ROW, N*(ROW+2)))
    sign = 1 if side == "L" else -1
    directions = {}
    for j in range(N*ROW, N*(ROW+2)):
        r, k = divmod(j, N)
        d = p[r*N+(k+1)%N] - p[r*N+(k-1)%N]
        directions[j] = (sign*Vector((d.y, -d.x, 0))).normalized()
        assert directions[j].dot(p[j]-Vector((sign*.433, .142, p[j].z))) > 0
    for tri in src.loop_triangles:
        r, sector = divmod(tri.polygon_index, N)
        if r != ROW:
            continue
        col = sector+(N if sector < U[0] else 0)
        if not U[0] <= col < U[-1]:
            continue
        js = tuple(tri.vertices)
        uv = [(col + (j%N != sector), j//N-ROW) for j in js]
        inv = np.linalg.inv(np.array([(x, y, 1.) for x, y in uv]).T)
        for u0, u1 in zip(U, U[1:]):
            for h0, h1 in zip(H, H[1:]):
                poly = clip(clip(clip(clip(uv, 0, u0, 1), 0, u1, -1), 1, h0, 1), 1, h1, -1)
                face = []
                for u, h in poly:
                    key = round(u, 10), round(h, 10)
                    if key not in index:
                        index[key] = len(vertices)
                        w = inv @ (u, h, 1.)
                        base = sum((p[j]*a for j, a in zip(js, w)), Vector())
                        outward = sum((directions[j]*a for j, a in zip(js, w)), Vector()).normalized()
                        bevel = max(0., min(1., (u-U[0])/(U[1]-U[0]), (U[-1]-u)/(U[-1]-U[-2]),
                                            (h-H[0])/(H[1]-H[0]), (H[-1]-h)/(H[-1]-H[-2])))
                        vertices.append(base + (EDGE+(FACE-EDGE)*bevel)*outward)
                        back.append(base-BACK*outward)
                        pos.append(base)
                        skin.append(weights(host, js[0]))
                    face.append(index[key])
                face = list(dict.fromkeys(face))
                if len(face) >= 3:
                    front.append(tuple(face))
    used = {j for face in front for j in face}
    assert used == set(range(len(vertices)))
    nv = len(vertices)
    perimeter = {}
    for face in front:
        for i, j in zip(face, face[1:]+face[:1]):
            key = tuple(sorted((i, j)))
            perimeter[key] = None if key in perimeter else (i, j)
    faces = front + [tuple(j+nv for j in reversed(face)) for face in front]
    faces += [(j, i, i+nv, j+nv) for edge in perimeter.values() if edge for i, j in (edge,)]
    new.from_pydata(vertices+back, [], faces)
    assert not new.validate()  # In particular no duplicate/degenerate recipe faces.
    bm = pri.bmesh.new()
    bm.from_mesh(new)
    pri.bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    assert all(e.is_manifold and e.is_contiguous for e in bm.edges)
    assert bm.calc_volume(signed=True) > 0
    bm.to_mesh(new)
    bm.free()
    for f in new.polygons:
        f.use_smooth = all(j<nv for j in f.vertices) or all(j>=nv for j in f.vertices)
    # Same clay / atlas convention as the existing unstyled upper.
    new.materials.append(src.materials[0])
    uv = new.uv_layers.new(name=src.uv_layers[0].name)
    for sample in uv.data:
        sample.uv = src.uv_layers[0].data[0].uv
    o = bpy.data.objects.new(name, new)
    host.users_collection[0].objects.link(o)
    o.parent, o.parent_type = host.parent, host.parent_type
    o.matrix_parent_inverse, o.matrix_basis = host.matrix_parent_inverse, host.matrix_basis
    m, = host.modifiers
    assert m.type == "ARMATURE" and m.use_vertex_groups and not m.use_bone_envelopes
    arm = o.modifiers.new(m.name, m.type)
    arm.object, arm.use_deform_preserve_volume = m.object, m.use_deform_preserve_volume
    for k in sorted({k for row in skin for k in row}):
        group = o.vertex_groups.new(name=k)
        for i, row in enumerate(skin):
            if k in row:
                group.add([i, i+nv], row[k], "REPLACE")
    assert all(weights(o, j) == skin[j%nv] for j in range(2*nv))
    heights = [p[j].z-p[j-N].z for j in range((ROW+1)*N, (ROW+2)*N) if U[0]<=((j%N-U[0])%N)+U[0]<=U[-1]]
    return dict(vertices_outer=nv, vertex_weight_field=target, offset_BU=[EDGE, FACE], backing_BU=BACK,
                minimum_local_setback_below_rim_row_BU=(1-H[-1])*min(heights),
                panel_height_range_BU=[(H[-1]-H[0])*min(heights), (H[-1]-H[0])*max(heights)],
                rest_max_Z_below_host_rim_max_Z_BU=max(p[j].z for j in range(8*N, 10*N))-
                    max(v.z for v in vertices))


def set_pose(mark):
    if mark is None:
        pri.bind()
    else:
        bpy.data.objects[pri.RIG].data.pose_position = "POSE"
        review.pose(*mark[:2])


def label(mark):
    return "Bind" if mark is None else f"{mark[0]} f{mark[1]:g} ({mark[2]})"


def filesnap(exclude=()):
    return old.snap(exclude), sorted((c.name, c.hide_viewport, c.hide_render)
                                     for c in bpy.data.collections)


def meshes_snapshot(names):
    return {n: (old.obj(bpy.data.objects[n]), old.mesh(bpy.data.objects[n])) for n in names}


def tree(v, t):
    return BVHTree.FromPolygons(v.tolist(), t.tolist(), all_triangles=True)


def geom(o, dg):
    v, t = pri.evaluated(o.name, dg)
    eo = o.evaluated_get(dg)
    return v, t, np.array([f.polygon_index for f in eo.data.loop_triangles]), tree(v, t)


def surface_samples(v, t):
    return np.concatenate((v, v[t].mean(1), ((v[t]+v[t[:, (1, 2, 0)]])/2).reshape(-1, 3)))


def near_signed(pts, bvh):
    dist = []
    for p in pts:
        q, n, _, _ = bvh.find_nearest(p)
        dist.append((Vector(p)-q).dot(n))
    return [min(dist), max(dist)]


def self_pairs(t, bvh):
    sets = [set(row) for row in t]
    return sum(i<j and not (sets[i]&sets[j]) for i, j in bvh.overlap(bvh))


def visible(o):
    return o.type == "MESH" and o.visible_get() and not o.hide_render and not (
        all(c.hide_render for c in o.users_collection))


def sample(recipe=None):
    proof, results = {}, {}
    for mark in (None, *MARKS):
        set_pose(mark)
        key = label(mark)
        dg = bpy.context.evaluated_depsgraph_get()
        s = bpy.context.scene
        placed = {o.name: o for o in s.objects if visible(o) and o.name not in BANDS}
        assert set(CASE) <= placed.keys()
        parts = {n: geom(o, dg) for n, o in placed.items()}
        proof[key] = dict(bones=pri.content_hash([tuple(map(tuple, b.matrix))
                                  for b in bpy.data.objects[pri.RIG].evaluated_get(dg).pose.bones]),
                          visible_mesh_world_xyz={n: sha256(g[0].tobytes()).hexdigest()
                                                  for n, g in sorted(parts.items())})
        if recipe is None:
            continue
        record = results[key] = dict(
            native_frame_subframe=[s.frame_current,s.frame_subframe],
            placed_tackle={n: dict(bounds_BU=pri.bounds(parts[n][0]),
                                   world_xyz_sha256=proof[key]["visible_mesh_world_xyz"][n],
                                   collection=[c.name for c in placed[n].users_collection],
                                   visible_viewport_and_render=visible(placed[n]),
                                   evaluated_armature=placed[n].modifiers[0].object.name) for n in CASE},
            boots={})
        for side in BOOTS:
            other = "R" if side == "L" else "L"
            host_names = [p+side for p in (pri.UPPER, pri.SOLE, CAP)]
            host = [parts[n] for n in host_names]
            v, t, _, bandtree = geom(bpy.data.objects[BAND+side], dg)
            uv, ut, uf, uppertree = host[0]
            nv = recipe[side]["vertices_outer"]
            exterior = (t<nv).all(1)
            backing = (t>=nv).all(1)
            kind = np.where(exterior, "face", np.where(backing, "back", "returns"))
            ext = surface_samples(v[:nv], t[exterior])
            back = surface_samples(v[nv:], t[backing]-nv)
            all_samples = surface_samples(v, t)
            row_tree = tree(uv, ut[(uf//N)==ROW])
            rim = uv[8*N:13*N]
            fits = record["boots"][side] = dict(
                upper_self_pairs_excluding_shared_vertices=self_pairs(ut, uppertree),
                band_self_pairs_excluding_shared_vertices=self_pairs(t, bandtree),
                band_exterior_to_local_upper_signed_witness_BU=near_signed(ext, row_tree),
                band_back_to_local_upper_signed_witness_BU=near_signed(back, row_tree),
                band_to_upper_pairs_by_surface=dict(Counter(kind[i] for i, j in bandtree.overlap(uppertree))),
                band_to_upper_pairs_by_host_row=dict(Counter(int(uf[j])//N for _,j in bandtree.overlap(uppertree))),
                opening_rows_8_through_12_world_xyz_sha256=sha256(rim.tobytes()).hexdigest(),
                band_vs_opposite_band_triangle_pairs=len(bandtree.overlap(
                    geom(bpy.data.objects[BAND+other], dg)[3])),
                target_contacts={})
            targets = {n for n in parts if n not in host_names[:1]}
            required = {n for n in targets if n.startswith(("Tackle case", SOCK,
                               "Turned cream cuff", "Denim", "Leg • knee flex rings"))}
            assert set(CASE) <= required and len(required) >= 9
            for n in sorted(targets):
                bv = parts[n][3]
                hits = [g[3].overlap(bv) if n != own else [] for g, own in zip(host, host_names)]
                bh = bandtree.overlap(bv)
                if n not in required and not bh and not any(hits) and n not in host_names:
                    continue
                base_tris = {j for pairs in hits for _, j in pairs}
                band_tris = {j for _, j in bh}
                item = fits["target_contacts"][n] = dict(
                    host_upper_sole_cap_pairs=[len(h) for h in hits],
                    band_pairs=len(bh), band_pairs_by_surface=dict(Counter(kind[i] for i, _ in bh)),
                    band_target_triangles=len(band_tris),
                    band_target_triangles_also_hit_by_host=len(band_tris & base_tris),
                    band_target_triangles_not_hit_by_host=len(band_tris - base_tris))
                if n in required:
                    item["band_min_sampled_unsigned_distance_BU"] = min(bv.find_nearest(q)[3] for q in all_samples)
                    # For closed sock/case components only, report any band
                    # vertices sampled inside, even without shell intersection.
                    if n.startswith((SOCK, "Tackle case")):
                        q, tris, _, _ = parts[n]
                        edges = Counter(tuple(sorted((i, j))) for f in tris.tolist()
                                        for i,j in zip(f, f[1:]+f[:1]))
                        oriented_volume = np.sum(q[tris[:,0]] *
                            np.cross(q[tris[:,1]], q[tris[:,2]]))/6
                        if all(k == 2 for k in edges.values()) and abs(oriented_volume)>1e-12:
                            lo, hi = q.min(0), q.max(0)
                            candidates = v[((v>lo)&(v<hi)).all(1)]
                            inside = 0
                            for point in candidates:
                                nearest, normal, _, _ = bv.find_nearest(point)
                                inside += (Vector(point)-nearest).dot(normal)*np.sign(oriented_volume) < -1e-6
                            item["band_vertices_inside_closed_target_witness"] = int(inside)
    return proof, results


def stage():
    old.load(PRIMARY)
    primary = meshes_snapshot(pri.SHAPES)
    old.load(BASE)
    assert primary == meshes_snapshot(pri.SHAPES)
    original = filesnap(EXCLUDED)
    hide(EXCLUDED, True)
    protected = filesnap()
    assert filesnap(EXCLUDED) == original
    control_eval, _ = sample()
    for n in CASE:
        assert control_eval["Bind"]["visible_mesh_world_xyz"][n] != \
            control_eval["Sprint f10 (L)"]["visible_mesh_world_xyz"][n]

    old.load(BASE)  # Leave native pose/settings untouched in the saved file.
    hide(EXCLUDED, True)
    recipe = {side: panel(side) for side in BOOTS}
    bpy.context.view_layer.update()
    added = meshes_snapshot(BANDS)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(SAVED), compress=True)
    old.load(SAVED)
    assert filesnap(BANDS) == protected and filesnap(BANDS+EXCLUDED) == original
    assert all(not visible(bpy.data.objects[n]) for n in EXCLUDED+pri.DECOR)
    assert meshes_snapshot(BANDS) == added and meshes_snapshot(pri.SHAPES) == primary
    cand_eval, results = sample(recipe)
    assert cand_eval == control_eval  # Includes both caps, opening, clothing and placed case.
    pri.bind()
    dg = bpy.context.evaluated_depsgraph_get()
    for side in BOOTS:
        v, t, _, _ = geom(bpy.data.objects[BAND+side], dg)
        recipe[side]["bind_topology"] = pri.topology(BAND+side, v, t)
        opening, _ = pri.evaluated(pri.UPPER+side, dg)
        recipe[side]["bind_opening_inner_row_10_XY_BU"] = np.ptp(opening[10*N:11*N, :2], 0).tolist()
    failures, other = [], []
    for pose, rec in results.items():
        for side, item in rec["boots"].items():
            if (item["band_self_pairs_excluding_shared_vertices"] or
                item["band_exterior_to_local_upper_signed_witness_BU"][0] <= 0 or
                item["band_back_to_local_upper_signed_witness_BU"][1] >= 0 or
                bool(set(item["band_to_upper_pairs_by_surface"])-{"returns"}) or
                item["band_vs_opposite_band_triangle_pairs"]):
                failures.append([pose, side, "panel seating/geometry"])
            for n, h in item["target_contacts"].items():
                if h["band_pairs"] or h.get("band_vertices_inside_closed_target_witness", 0):
                    if n.startswith((SOCK, "Tackle case")) or n.startswith((pri.UPPER, pri.SOLE, CAP)):
                        failures.append([pose, side, n, h["band_pairs"]])
                    else:
                        other.append([pose, side, n, h["band_pairs"]])
    out = dict(blender=bpy.app.version_string, source_sha256=BASE_SHA, primary_sha256=PRIMARY_SHA,
               diagnostic_sha256=digest(SAVED), script_sha256=digest(Path(__file__)),
               protected_snapshot_sha256=pri.content_hash(protected),
               saved_panel_snapshot_sha256=pri.content_hash(added),
               protected_assertions=["matches Primary 01 upper and sole snapshots",
                   "reopened 02 snapshot identical except rejected collar visibility and separate new meshes",
                   "saved band meshes equal single in-memory build",
                   "bit-identical bone matrices and every visible protected world mesh position at every mark"],
               pose_fps=24, recipe=recipe, results=results, protected_pose_hashes=cand_eval,
               fit_failures=failures, other_added_contacts=other,
               note="BVH triangle crossing pairs at fixed poses, not penetration depth or visible area. "
                    "Nearest distances use vertices, edge midpoints and face centroids, not continuous bounds. "
                    "Containment sign is sampled at vertices on closed targets only. Hidden rod/net excluded.")
    RESULT.write_text(json.dumps(out, indent=2, ensure_ascii=False)+"\n")
    print(f"Diagnostic {out['diagnostic_sha256']}; failures={failures}; other_added_contacts={other}")


def render(directory):
    data = json.loads(RESULT.read_text())
    assert digest(SAVED) == data["diagnostic_sha256"] and digest(Path(__file__)) == data["script_sha256"]
    directory.mkdir(parents=True, exist_ok=True)
    for mode, state in (("bare", True), ("panel", False)):
        old.load(SAVED)
        hide(BANDS, state)
        assert all(not visible(bpy.data.objects[n]) for n in EXCLUDED)
        assert all(visible(bpy.data.objects[n]) for n in CASE)
        s, cam = review.setup()
        set_pose(None)
        for view in ("front", "three-quarter", "gameplay"):
            p, d, (w, h), span = pri.VIEWS[view]
            review.render(s, cam, directory/f"{mode}-{view}.png", p, d, w, h, span)
        review.render(s, cam, directory/f"{mode}-shaft.png", (.429,.075,.64),
                      (4.2,-6,3.3), 660, 380, .86)
        for i, mark in enumerate(MARKS):
            action, frame, side = mark
            set_pose(mark)
            xyz, _ = pri.evaluated(pri.UPPER+side, bpy.context.evaluated_depsgraph_get())
            centre = (xyz.min(0)+xyz.max(0))/2
            direction = ((7 if side=="L" else -7), (-2 if action=="Run" else 3), .9)
            review.render(s, cam, directory/f"{mode}-stress{i}.png", centre, direction, 570, 450, 1.48)


def sheets(directory):
    from PIL import Image, ImageDraw, ImageFont
    d = json.loads(RESULT.read_text())
    blocked = bool(d["fit_failures"])

    def text(im, xy, s, size, bold=False):
        f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans"+
                               ("-Bold" if bold else "")+".ttf", size)
        ImageDraw.Draw(im).text(xy, s, font=f, fill="#e5efef")

    def sheet(name, title, rows, width, h):
        im = Image.new("RGB", (width*2+54, 103+(h+33)*len(rows)+14), "#1e282b")
        text(im, (20,12), title, 25, True)
        text(im, (20,46), "Matched Blender clay · rejected collars off · same cap, upper, sole and clothing", 15)
        text(im, (20,77), "BARE SHAFT + CAP", 15, True)
        text(im, (width+34,77), "PANEL + CAP / REJECTED" if blocked else "PANEL + CAP / DIAGNOSTIC", 15, True)
        for i, (key, row) in enumerate(rows):
            y = 103+i*(h+33)
            text(im, (20,y), row, 15, True)
            for j, mode in enumerate(("bare", "panel")):
                p = Image.open(directory/f"{mode}-{key}.png").convert("RGB")
                p.thumbnail((width, h), Image.Resampling.LANCZOS)
                im.paste(p, (20+j*(width+14)+(width-p.width)//2, y+21+(h-p.height)//2))
        im.save(HERE/name, optimize=True)

    sheet("neutral-orthos.png", "Bind / shaft panel and opening",
          (("front", "Front"), ("three-quarter", "Front three-quarter"),
           ("shaft", "Left opening / existing sock and rim in place")), 600, 392)
    sheet("neutral-context.png", "Bind / whole-character fit",
          (("gameplay", "41° perspective approximation · not a game capture"),), 575, 445)
    for action in ("Sprint", "Run"):
        sheet(f"stress-{action.lower()}.png", f"{action} / matched native poses",
              [(f"stress{i}", label(mark)+" · outer oblique")
               for i, mark in enumerate(MARKS) if mark[0]==action], 480, 362)


if __name__ == "__main__":
    if sys.argv[1:2] == ["sheets"]:
        sheets(Path(sys.argv[2]))
    else:
        setup()
        args = sys.argv[sys.argv.index("--")+1:]
        if args == ["stage"]:
            stage()
        elif len(args)==2 and args[0]=="render":
            render(Path(args[1]))
        else:
            raise SystemExit("Expected -- stage or -- render DIRECTORY")
