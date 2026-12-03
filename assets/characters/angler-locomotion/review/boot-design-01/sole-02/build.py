"""Cut both neutral-review outsoles; rebuild only their mesh datablocks."""
from hashlib import sha256
from pathlib import Path
import sys

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import barycentric_transform, delaunay_2d_cdt

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "blockout/angler-boot-design-01.blend"
GLB = HERE.parents[2] / "export/boot-flex-02/angler-boot-flex-02.glb"
OUT = HERE / "angler-boot-sole-02.blend"
LOCK = ("a469c3e6e3be3d60cf04f899bc93035641c660c39604da546b956be9cc19b0af",
        "94d57a73c5e597dee32ab22df976cfecfbc8fc2e743a51e2f412dae5e13a2447")
SOLE = "Sole • moulded arch notch ."

# Anatomical +X from instep to outside, +Y toward heel. Polygons are the
# ground-level pad outlines before clipping to the inherited bevel/envelope.
# The edge pads deliberately run past the outline: the connected negative
# space between them flows through the perimeter, not into blind kerfs.
PADS = (
    # Three wrap-around toe blocks, two wide outlets at the tip.
    ((.05,-.71),(.465,-.71),(.461,-.604),(.423,-.520),(.368,-.488),(.353,-.412),(.311,-.392),(.05,-.396)),
    ((.520,-.71),(.635,-.71),(.648,-.583),(.690,-.526),(.680,-.487),(.631,-.462),(.598,-.482),(.531,-.501),(.469,-.500),(.482,-.541)),
    ((.698,-.71),(1.04,-.71),(1.04,-.444),(.765,-.444),(.725,-.466),(.746,-.516),(.710,-.573)),
    # Three broad, staggered central doglegs, pitched toward the toe.
    ((.404,-.438),(.497,-.437),(.609,-.402),(.677,-.432),(.715,-.381),(.657,-.322),(.628,-.313),(.506,-.354),(.402,-.338),(.381,-.365)),
    ((.379,-.283),(.487,-.300),(.624,-.252),(.689,-.293),(.716,-.263),(.702,-.222),(.650,-.170),(.620,-.162),(.493,-.212),(.391,-.200),(.365,-.225)),
    ((.376,-.146),(.477,-.155),(.613,-.105),(.663,-.136),(.679,-.093),(.649,-.040),(.605,-.016),(.479,-.065),(.388,-.050),(.363,-.080)),
    # Forefoot outrigger pairs; inboard mouths stagger against outboard ones.
    ((.05,-.335),(.309,-.335),(.339,-.310),(.323,-.229),(.299,-.216),(.05,-.231)),
    ((.05,-.170),(.293,-.177),(.327,-.149),(.319,-.052),(.282,.004),(.05,.002)),
    ((.786,-.390),(1.04,-.390),(1.04,-.255),(.761,-.263),(.750,-.293),(.754,-.360)),
    ((.769,-.197),(1.04,-.209),(1.04,.000),(.752,.000),(.721,-.044),(.739,-.161)),
    # Heel: opposing claw in the centre, edge blocks and a divided heel brake.
    ((.411,.211),(.494,.170),(.526,.168),(.606,.211),(.660,.210),(.666,.259),(.629,.300),(.605,.304),(.510,.251),(.429,.287),(.394,.257)),
    ((.427,.350),(.510,.314),(.535,.317),(.598,.355),(.592,.398),(.559,.422),(.484,.410),(.433,.404)),
    ((.05,.160),(.282,.160),(.348,.196),(.352,.285),(.312,.312),(.05,.296)),
    ((.768,.154),(1.04,.157),(1.04,.307),(.765,.306),(.706,.268),(.709,.198)),
    ((.05,.354),(.297,.354),(.368,.332),(.394,.371),(.387,.425),(.456,.451),(.457,.60),(.05,.60)),
    ((.742,.357),(1.04,.355),(1.04,.60),(.536,.60),(.536,.462),(.634,.426),(.672,.352),(.706,.336)),
)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def open_blend(path):
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False)


def orient(mesh):
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


def make_mesh(name, verts, faces):
    d = bpy.data.meshes.new(name)
    d.from_pydata(verts, [], faces)
    orient(d)
    return d


def envelope(d):
    # Original 32-station rings retained by the pinned Design 01 file.
    # Only the buried, obsolete narrow cuts are removed by remaking this
    # substrate. The two missing Z readings in the lower rings are the old
    # arch; its entire span is removed again by the wider arch.
    ranges = ((0,40,.205), (40,80,.195), (80,120,.179),
              (120,152,.021), (152,184,.004))
    coords = []
    for i,(start,end,z) in enumerate(ranges):
        ring = [v.co.copy() for v in d.vertices[start:end] if i >= 3 or abs(v.co.z-z) < 1e-6]
        assert len(ring) == 32
        for v in ring:
            v.z = z
        coords.extend(ring)
    faces = [tuple(range(32)), tuple(range(128,160))]
    faces += [(a+i,a+j,b+j,b+i) for a,b in zip(range(0,128,32),range(32,160,32))
              for i in range(32) for j in ((i+1)%32,)]
    mesh = make_mesh("Uncut inherited sole envelope", coords, faces)
    for p in mesh.polygons:
        p.use_smooth = p.index >= 2
    return mesh


def signed_area(poly):
    return sum(a.cross(b) for a,b in zip(poly,poly[1:]+poly[:1])) / 2


def contains(pt, poly):
    x,y = pt
    return sum((a.y>y) != (b.y>y) and x < (b.x-a.x)*(y-a.y)/(b.y-a.y)+a.x
               for a,b in zip(poly, poly[1:]+poly[:1])) % 2 == 1


def outset(poly, amount):
    out = []
    for i,v in enumerate(poly):
        a, b = (v-poly[i-1]).normalized(), (poly[(i+1)%len(poly)]-v).normalized()
        u, w = Vector((a.y,-a.x)), Vector((b.y,-b.x))
        out.append(v + (u+w)*(amount/(1+u.dot(w))))
    return out


ARCH = ((.021,.075),(.050,.113),(.108,.110),(.140,.075))


def roof(y):
    for (ya,za),(yb,zb) in zip(ARCH,ARCH[1:]):
        if ya <= y <= yb:
            return za+(zb-za)*(y-ya)/(yb-ya)
    return .075


def groove_cutter(sign):
    y_levels = [-.78, *(y for y,z in ARCH), .69]
    outer = [Vector((1.13,y)) for y in y_levels] + [Vector((-.02,y)) for y in reversed(y_levels)]
    pads = [list(map(Vector,p)) for p in PADS]
    pads = [list(reversed(p)) if signed_area(p) < 0 else p for p in pads]
    loops = [outer,*pads]
    lengths = [len(p) for p in loops]
    starts = [sum(lengths[:i]) for i in range(len(loops))]
    n = sum(lengths)
    edges = [(a+i,a+(i+1)%m) for a,m in zip(starts,lengths) for i in range(m)]
    # Explicit edges through the whole cutter mark the three arch facets.
    chords = [(i,len(outer)-1-i) for i in range(1,len(y_levels)-1)]
    verts,faces = [],[]
    for layer, (offset, height) in enumerate(((0.,lambda y:-.038),
                                             (.008,lambda y:.014),
                                             (.012,roof))):
        rings = [outer,*[outset(p,offset) for p in pads]]
        xy = [v for p in rings for v in p]
        verts.extend((sign*v.x,v.y,height(v.y)) for v in xy)
        if layer != 1:
            a = layer*n
            xy_out, _, tris, ids, _, _ = delaunay_2d_cdt(
                xy, edges + (chords if layer==2 else []), [], 0, 1e-7)
            # Any intersection or near-identical vertices in the pad/chord
            # plan would make a sliver or touch inside the mould. Reject it.
            assert len(xy_out) == n and all(len(v)==1 for v in ids), (
                "crossing cutter boundaries", layer, len(xy_out), n)
            for tri in tris:
                center = sum((xy_out[i] for i in tri), Vector((0.,0.)))/3
                if not any(contains(center,p) for p in rings[1:]):
                    faces.append(tuple(a+ids[i][0] for i in tri))
    faces.extend((a+i,a+j,b+j,b+i) for a,b in ((0,n),(n,2*n)) for i,j in edges)
    return make_mesh("Connected directional groove tool", verts, faces)


STEP = ((-.416,.233),(-.358,.184),(-.228,.178),(.240,.213),(.364,.236))


def step_cutter():
    # Toe and heel stay proud. Only skim the top line at the shoulder/waist;
    # the remaining sole still buries the unchanged lower edge of the cap.
    section = [*STEP,(.364,.31),(-.416,.31)]
    n = len(section)
    return make_mesh("Toe cup step tool", [(x,y,z) for x in (-1.1,1.1) for y,z in section],
                     [tuple(range(n)),tuple(range(n,2*n))]
                     + [(i,j,j+n,i+n) for i in range(n) for j in ((i+1)%n,)])


def subtract(o, tool):
    cutter = bpy.data.objects.new(tool.name, tool)
    o.users_collection[0].objects.link(cutter)
    m = o.modifiers.new("Sole review temporary", "BOOLEAN")
    m.object, m.operation, m.solver = cutter, "DIFFERENCE", "EXACT"
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    d = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    o.modifiers.remove(m)
    bpy.data.objects.remove(cutter, do_unlink=True)
    bpy.data.meshes.remove(tool)
    previous = o.data
    o.data = d
    bpy.data.meshes.remove(previous)


def simplify(d):
    bm = bmesh.new()
    bm.from_mesh(d)
    # Boolean intersections can introduce redundant edges between coplanar
    # roof triangles and produce near-collinear perimeter vertices.
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=.0002)
    bmesh.ops.dissolve_limit(bm, angle_limit=.001, verts=list(bm.verts),
                             edges=list(bm.edges), delimit={"NORMAL"})
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(d)
    bm.free()
    d.update()


def old_uv_mapper(old):
    old.calc_loop_triangles()
    xyz = [v.co.copy() for v in old.vertices]
    triangles = list(old.loop_triangles)
    tree = BVHTree.FromPolygons(xyz, [tuple(t.vertices) for t in triangles], all_triangles=True)
    uvs = [tuple(Vector((*old.uv_layers[0].data[i].uv, 0.)) for i in t.loops) for t in triangles]
    swatch = next(sum(uv,Vector()) / 3 for t,uv in zip(triangles,uvs) if
                  t.normal.z > .99 and t.area > .02)
    corners = [(tuple(xyz[i] for i in t.vertices), t.area) for t in triangles]

    def transfer(pt, center, normal):
        # On surviving surfaces, inherit the original atlas rather than
        # creating new painted detail. Probe just inside the polygon to
        # pick the correct face at hard corners and UV seams.
        source, sn, idx, dist = tree.find_nearest(pt.lerp(center,.002), 2e-5)
        if idx is not None and sn.dot(normal) > .995:
            shape, area = corners[idx]
            if area > 1e-10:
                return barycentric_transform(pt, *shape, *uvs[idx]).xy
        return swatch.xy
    return transfer


def outsole(o):
    old = o.data
    rig = o.modifiers["Deform"]
    visibility = rig.show_viewport
    name, mats = old.name, tuple(old.materials)
    groups = [(g.name,g.lock_weight) for g in o.vertex_groups]
    uv_layers = [(u.name,u.active_render,u.active_clone,old.uv_layers.active_index)
                 for u in old.uv_layers]
    assert len(uv_layers) == 1
    transfer = old_uv_mapper(old)
    rig.show_viewport = False
    o.data = envelope(old)
    bpy.data.meshes.remove(old)
    subtract(o, groove_cutter(1 if o.name[-1] == "L" else -1))
    subtract(o, step_cutter())
    d = o.data
    simplify(d)
    d.name = name
    for face in d.polygons:
        # Large concave outsole polygons end in hard recess walls. Do not
        # average their normals into the bevel, which reads as a buckle in
        # a sidewall that is still planar.
        face.use_smooth = False
    for m in mats:
        d.materials.append(m)
    for nm, render, clone, index in uv_layers:
        u = d.uv_layers.new(name=nm)
        u.active_render, u.active_clone = render, clone
        for p in d.polygons:
            for i in p.loop_indices:
                u.data[i].uv = transfer(d.vertices[d.loops[i].vertex_index].co, p.center, p.normal)
        d.uv_layers.active_index = index
    o.vertex_groups.clear()
    for nm,lock in groups:
        o.vertex_groups.new(name=nm).lock_weight = lock
    group = o.vertex_groups[f"foot.{o.name[-1]}"]
    group.add(list(range(len(d.vertices))), 1., "REPLACE")
    rig.show_viewport = visibility
    d.update()


def main():
    assert tuple(map(digest, (BASE,GLB))) == LOCK
    open_blend(BASE)
    for side in "RL":
        outsole(bpy.data.objects[SOLE+side])
    if "--verify-only" not in sys.argv:
        bpy.context.preferences.filepaths.save_version = 0
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT), compress=True)


if __name__ == "__main__":
    main()
