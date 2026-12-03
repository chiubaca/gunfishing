"""Construct the two neutral-review boots from the pinned source; never export GLB."""
from collections import Counter
from hashlib import sha256
from math import pi, sin
from pathlib import Path
import sys

import bmesh
import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
ASSET = HERE.parents[2]
CTRL = ASSET / "source/boot-flex-02/angler-boot-flex-02.blend"
CTRL_GLB = ASSET / "export/boot-flex-02/angler-boot-flex-02.glb"
NEW = HERE / "angler-boot-design-01.blend"
LOCK = ("af7c9a4ed35d557237494e37bb67b33093421c575853cdf31c46d87a63186c43",
        "94d57a73c5e597dee32ab22df976cfecfbc8fc2e743a51e2f412dae5e13a2447")
UPPER = "Boot upper • panelled last ."
SOLE = "Sole • moulded arch notch ."
CUFF = "Boot Cuff ."
OLD_TRIM = ("Boot • saddle rivet", "Boot • saddle rivet.001",
            "Boot • saddle rivet.002", "Boot • saddle rivet.003",
            "Boot collar • centre split", "Boot collar • centre split.001",
            "Boot collar • keeper", "Boot collar • keeper.001")
ROLES = ("faceted toe cap", "instep strap", "square buckle", "heel loop")


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def names(side, original):
    base = [prefix + side for prefix in (UPPER, SOLE, CUFF)]
    if original:
        which = (0, 1, 4, 6) if side == "R" else (2, 3, 5, 7)
        return base + [OLD_TRIM[i] for i in which]
    return base + [f"Boot blockout • {role} .{side}" for role in ROLES]


def shin(o, i):
    key = o.vertex_groups[f"shin.{o.name[-1]}"].index
    return next((g.weight for g in o.data.vertices[i].groups if g.group == key), 0.)


def new_geometry(source, role, coords, faces, shin_w):
    side = source.name[-1]
    name = f"Boot blockout • {role} .{side}"
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(coords, [], faces)
    # Review meshes carry one placeholder atlas sample; no atlas edits or colour authoring.
    mesh.materials.append(source.data.materials[0])
    u = mesh.uv_layers.new(name=source.data.uv_layers[0].name)
    sample = source.data.uv_layers[0].data[94].uv.copy()
    for k in u.data:
        k.uv = sample
    o = bpy.data.objects.new(name, mesh)
    source.users_collection[0].objects.link(o)
    o.parent = source.parent
    o.matrix_parent_inverse = source.matrix_parent_inverse
    o.matrix_basis = source.matrix_basis
    recalc(mesh)
    a, b = [o.vertex_groups.new(name=f"{bone}.{side}") for bone in ("foot", "shin")]
    for i, w in enumerate(shin_w):
        if w < 1:
            a.add([i], 1-w, "REPLACE")
        if w > 0:
            b.add([i], w, "REPLACE")
    o.vertex_groups.active_index = 0
    rig = o.modifiers.new("Deform", "ARMATURE")
    rig.object = source.modifiers["Deform"].object
    rig.use_deform_preserve_volume = source.modifiers["Deform"].use_deform_preserve_volume
    return o


def recalc(mesh):
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


def toe_last(o):
    # Existing fully foot-led forefoot rings only; all vamp/ankle and heel points stay exact.
    # Values: half width, crown lift, amount of broad plane shaping, shoulder sweep.
    rows = ((.188, .084, 1., .030), (.249, .080, .84, .043),
            (.286, .053, .65, .020), (.302, .027, .46, .004),
            (.316, .011, .25, .0), (.300, 0., 0., .0))
    for r, (width, lift, amount, sweep) in enumerate(rows[:5]):
        row = list(o.data.vertices[r*19:r*19+19])
        cx = (row[0].co.x + row[-1].co.x) / 2
        for j, v in enumerate(row):
            assert shin(o,v.index) == 0.
            x, y, z = v.co
            profile = sin(pi*j/18)
            q = (j-9)/9
            # Continuous change back into the original last at row 5.
            v.co = (x + (cx + (1 if o.name[-1] == "L" else -1) * width*q - x) * amount,
                    y + sweep * abs(q)**3,
                    .15 + (z-.15) * (1 + .22*amount*abs(q)) + lift*profile**.68)
    o.data.update()


def sample(o, r, j):
    """Sample actual triangulated upper fan cell; use matching barycentric weights."""
    i, k = int(r), int(j)
    a, b = r-i, j-k
    ids = (19*i+k, 19*(i+1)+k, 19*(i+1)+k+1, 19*i+k+1)
    poly = o.data.polygons[18*i+k]
    assert set(ids) == set(poly.vertices)
    assert len(poly.vertices) == 4
    # Main relief is close to the underlying surface. Interpolate consistently in
    # the evaluated cell's triangles, not the high-level ring or nearest bone.
    square = {idx: s for idx, s in zip(ids, ((0, 0), (1, 0), (1, 1), (0, 1)))}
    for t in [t for t in o.data.loop_triangles if t.polygon_index == poly.index]:
        (x1, y1), (x2, y2), (x3, y3) = [square[i] for i in t.vertices]
        d = (y2-y3)*(x1-x3)+(x3-x2)*(y1-y3)
        u = ((y2-y3)*(a-x3) + (x3-x2)*(b-y3))/d
        v = ((y3-y1)*(a-x3) + (x1-x3)*(b-y3))/d
        mix = (u, v, 1-u-v)
        if min(mix) >= -1e-7:
            verts = [o.data.vertices[i] for i in t.vertices]
            p = sum((v.co*w for v,w in zip(verts,mix)), Vector())
            n = sum((v.normal*w for v,w in zip(verts,mix)), Vector()).normalized()
            return p, n, min(1., max(0., sum(shin(o,i)*w for i,w in zip(t.vertices,mix))))
    raise ValueError((r,j))


def shell(source, role, grid, offsets):
    """A closed shell with a buried inside face and shaped, bevelled free edge."""
    nr, nc = len(grid), len(grid[0])
    v, w = [], []
    for inner in (False, True):
        for a, row in enumerate(grid):
            for b, (p, n, weight) in enumerate(row):
                v.append(p + n * offsets(a, b, inner))
                w.append(weight)
    f = []
    m = nr*nc
    for a in range(nr-1):
        for b in range(nc-1):
            i = a*nc+b
            face = (i,i+1,i+1+nc,i+nc)
            f.extend((face, tuple(m+j for j in reversed(face))))
    rim = (list(range(nc)) + [i*nc+nc-1 for i in range(1,nr)]
           + list(range(m-2,m-nc-1,-1)) + [i*nc for i in range(nr-2,0,-1)])
    f += [(a,b,b+m,a+m) for a,b in zip(rim,rim[1:]+rim[:1])]
    return new_geometry(source, role, v, f, w)


def toe_cap(o):
    # Crown remains broad, with hard front chamfer and a transverse cap break.
    r = (0, 1., 2., 3., 4., 4.48, 4.61)
    j = (0, 2., 4., 6., 9., 12., 14., 16., 18.)
    def cell(r0,j0):
        j0 = min(j0,17.99999)
        pp,n,w = sample(o,r0,j0)
        if r0 <= 1.:
            n = n.lerp(Vector((0,-1,.37)).normalized(), (1-r0)*.8).normalized()
        return pp,n,w
    def foot(j0):
        p, _, w = cell(0,j0)
        return Vector((p.x,p.y+.012,.159)), Vector((0,-1,0)), w
    # Close the front into the sole so the cap doesn't read as an arched trim piece.
    oo = shell(o, "faceted toe cap", [[foot(b) for b in j]]+[[cell(a,b) for b in j] for a in r],
               lambda a,b,inside: -.025 if inside else
               (.012 if a in (0,len(r)) else (.011 if a == 1 else .027)))
    for p in oo.data.polygons:
        p.use_smooth = True
    nc = len(j)
    for e in oo.data.edges:
        a,b = e.key
        e.use_edge_sharp = (a < nc <= b < 2*nc or (a%nc == b%nc and a%nc in (2,6)
                           and nc <= a < b < 5*nc))
    return oo


def buckle(o, r, j):
    p, n, w = sample(o,r,j)
    u = (sample(o,r,j+.3)[0] - sample(o,r,j-.3)[0]).normalized()
    u = (u - n * u.dot(n)).normalized()
    v = n.cross(u)
    # One rigid ring, all corners at the same fixed skin blend.
    loop = ((-1,-.66),(-.77,-1),(.77,-1),(1,-.66),(1,.66),(.77,1),(-.77,1),(-1,.66))
    vtx = []
    for rw,rh,lift in ((.094,.072,.013),(.089,.067,.040),
                       (.065,.046,.040),(.062,.042,.018)):
        for x,y in loop:
            vtx.append(p + n*lift + u*(rw*x+.21*rh*y) + v*(rh*y))
    f = [(a*8+k,a*8+(k+1)%8,((a+1)%4)*8+(k+1)%8,((a+1)%4)*8+k)
         for a in range(4) for k in range(8)]
    return new_geometry(o,"square buckle",vtx,f,[w]*len(vtx))


def strap(o):
    stations = ((2.5,7.57),(3.25,7.13),(4,6.64),(4.75,6.18),(5.5,5.83),
                (6.25,5.56),(7,5.46),(7.75,5.41),(8.5,5.35),(9.25,5.33),
                (10,5.4),(10.75,5.48),(11.5,5.6),(12.25,5.73),(13,5.9),
                (13.75,6.09),(14.5,6.40),(15.25,6.76),(16,7.1))
    grid = [[sample(o,r+k,j) for j,r in stations] for k in (-.59,-.45,0,.45,.59)]
    strip = shell(o, "instep strap", grid,
                  lambda a,b,inside: -.016 if inside else
                  (.003 if b in (0,len(stations)-1) else .006 if a in (0,4) else .020))
    for p in strip.data.polygons:
        p.use_smooth = True
    buckle(o,5.60,11.62)


def heel_loop(o):
    side = -1 if o.name[-1] == "R" else 1
    # Short closed-back pull loop lives on the padded cuff (not on the counter).
    path = ((.426,.575,.83),(.448,.602,.89),(.472,.638,.94),(.480,.669,.97),
            (.467,.692,1.),(.447,.691,1.),(.436,.674,1.),(.432,.647,.98))
    out, w = [], []
    for i,(y,z,sw) in enumerate(path):
        a,b = path[max(0,i-1)],path[min(len(path)-1,i+1)]
        d = Vector((-(b[1]-a[1]), b[0]-a[0])).normalized() * .009
        for x,off in ((-.052,-1),(.052,-1),(.052,1),(-.052,1)):
            out.append((side*(.442+x),y+d.x*off,z+d.y*off))
            w.append(sw)
    f = [(4*i+j,4*i+(j+1)%4,4*(i+1)+(j+1)%4,4*(i+1)+j)
         for i in range(len(path)-1) for j in range(4)]
    f.extend(((0,1,2,3),tuple(range(len(out)-4,len(out)))))
    new_geometry(o,"heel loop",out,f,w)


def outsole(o):
    # Raise the outsole's top line independently of the floor; leave existing
    # underside witnesses at their original Z. Cut chunky negative-space bites.
    assert {x for x in Counter(e for p in o.data.polygons for e in p.edge_keys).values()} == {2}
    for p in o.data.vertices:
        if p.index < 96:
            # Keep the cap plane itself planar. Smooth corners by geometry,
            # not by creating a nonplanar top n-gon over the upper insertion.
            p.co.z += .026
    o.data.update()
    rig = o.modifiers["Deform"]
    prev = rig.show_viewport
    rig.show_viewport = False
    ctrl_d = o.data
    obname = ctrl_d.name
    side = -1 if o.name[-1] == "R" else 1
    cutters = []
    # x coordinates in anatomical sign space; slots run inward from edges,
    # not across the stance bearing surface. Preserve the authored arch.
    cutters.extend((x,-.583,.028,.067,.047) for x in (.423,.558,.695))
    cutters.extend((x,.492,.028,.056,.043) for x in (.370,.554,.680))
    cutters.extend(((.881,-.34,.065,.037,.056),(.856,-.15,.061,.030,.047),
                    (.820,.230,.059,.036,.057),(.235,-.33,.049,.032,.049),
                    (.210,-.145,.044,.029,.043),(.190,.245,.051,.038,.056)))
    bm = bmesh.new()
    for x,y,wx,wy,z in cutters:
        vertices = bmesh.ops.create_cube(bm, size=2)["verts"]
        for v in vertices:
            a,b,c = v.co
            v.co = (side*x + a*wx/2*(1 if c<0 else .70),
                    y + b*wy/2*(1 if c<0 else .70),
                    -.065 if c<0 else z)
    d = bpy.data.meshes.new("construction temporary")
    bm.to_mesh(d)
    bm.free()
    cutter = bpy.data.objects.new("construction temporary", d)
    o.users_collection[0].objects.link(cutter)
    mod = o.modifiers.new("construction temporary","BOOLEAN")
    mod.object, mod.operation, mod.solver = cutter, "DIFFERENCE", "EXACT"
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    out = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    o.modifiers.remove(mod)
    rig.show_viewport = prev
    bpy.data.objects.remove(cutter, do_unlink=True)
    bpy.data.meshes.remove(d)
    o.data = out
    assert out.uv_layers[0].name == ctrl_d.uv_layers[0].name
    assert tuple(out.materials) == tuple(ctrl_d.materials)
    bpy.data.meshes.remove(ctrl_d)
    out.name = obname
    group = o.vertex_groups.get(f"foot.{o.name[-1]}")
    if group is None:
        group = o.vertex_groups.new(name=f"foot.{o.name[-1]}")
    group.add(list(range(len(out.vertices))),1.,"REPLACE")
    assert set(Counter(e for p in out.polygons for e in p.edge_keys).values()) == {2}
    # Boolean sidewall junctions can average their normals against the bed and
    # make long fictitious triangles. Preserve rounded side-bevels; hard-cut
    # the ground-facing bed and roof at the bevel seams.
    for p in out.polygons:
        if abs(p.normal.z) > .985 or max(out.vertices[i].co.z for i in p.vertices) < .075:
            p.use_smooth = False


def main():
    assert tuple(map(digest, (CTRL,CTRL_GLB))) == LOCK
    bpy.ops.wm.open_mainfile(filepath=str(CTRL), load_ui=False)
    for name in OLD_TRIM:
        obj = bpy.data.objects[name]
        data = obj.data
        bpy.data.objects.remove(obj, do_unlink=True)
        if not data.users:
            bpy.data.meshes.remove(data)
    for side in "RL":
        o = bpy.data.objects[UPPER+side]
        toe_last(o)
        o.data.calc_loop_triangles()
        toe_cap(o)
        strap(o)
        heel_loop(o)
        outsole(bpy.data.objects[SOLE+side])
    if "--verify-only" not in sys.argv:
        bpy.context.preferences.filepaths.save_version = 0
        bpy.ops.wm.save_as_mainfile(filepath=str(NEW), compress=True)


if __name__ == "__main__":
    main()
