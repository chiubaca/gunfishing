"""Minnow-specific profile and sweep retessellation, not a mesh decimator."""

import math

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree


def angular(n, keep=(), stride=2):
    return sorted(set(keep) | set(range(0, n, stride)))


# These sectors bound the complete sampled intersection footprint, with an
# extra source vertex on either side wherever the neighbouring face is cut.
CORK_PADS = [0, 1, 8, 9, 10, 11, 13, 14, 15, 16, 17, 18, 19]
KNOB_PADS = list(range(12)) + list(range(15, 20))
BLANK_COLOURS = [0, 2, 4, 5, 7, 8]


def loft_recipe(name, count):
    """Source ring indices, source angular sectors, cap retention."""
    rows = range(count)
    ends = (True, True)
    smooth = True
    if name == "Cork profile proxy":
        n = 20
        rings = [angular(n, CORK_PADS if 2 <= j <= 6 else (), stride=4)
                 for j in rows]
        ends = (False, True)  # first ring is entirely inside the butt cap
    elif name == "Single winding knob":
        n = 20
        rings = [angular(n, KNOB_PADS if 2 <= j <= 4 else
                         [8, 9, 10, 11, 15, 16, 17, 18] if j == 5 else (),
                         stride=4) for j in rows]
    elif name == "Blank | bowed taper":
        n = 10
        rows = [0, 3, 4, 5, 6, 7, 8, 9, 10, 11, 16, 21, 26, 31, 36, 41, 46, 50, 54]
        rings = [list(range(n)) if 4 <= j <= 11 else BLANK_COLOURS for j in rows]
        smooth = False
    else:
        if name == "Butt cap":
            n, step, rows, ends = 16, 2, [0, 2, 4], (True, False)
        elif name == "Exposed neck":
            n, step, ends = 16, 4, (False, False)
        elif name == "Rear collar":
            n, step, rows, ends = 16, 3, [0, 1, 2, 3], (False, False)
        elif name == "Ring seat":
            n, step, rows = 16, 3, [0, 1, 3, 5, 6]
        elif name == "Forward ferrule":
            n, step, rows, ends = 16, 3, [0, 1, 2, 4], (False, False)
        elif name == "Reel foot":
            n, step, rows = 16, 4, [1, 7, 13]
        elif name == "Reel housing":
            n, step, rows = 16, 2, [1, 4, 7, 10, 13]
        elif name == "Spool | stepped flange":
            n, step, ends = 24, 2, (False, True)
        elif name == "Spool | front hub":
            n, step, rows, ends = 16, 3, [0, 1, 3], (False, True)
        elif name == "Crank axle":
            n, step, rows, ends = 16, 3, [0, 1, 3], (False, True)
        elif name.startswith("Bail hinge"):
            n, step, rows = 16, 4, [2, 7, 12]
        elif name.startswith("Guide "):
            n, step, rows, ends = 10, 2, [0, 1, 3], (False, False)
        elif name == "Lure | plump fish proxy":
            n, step, rows = 16, 2, [0, 1, 2, 3, 4, 6]
        elif name.startswith("Lure | eye proxy "):
            n, step, rows = 16, 2, [4, 7, 10]
        else:
            raise ValueError(name)
        rings = [angular(n, stride=step) for _ in rows]
    return n, list(rows), rings, ends, smooth


def build_loft(o, style):
    name = o.name.removesuffix(".001")
    src = o.data
    # loft topology: F - 2 = n * (rows - 1), V = n * rows
    n0 = len(src.vertices) - (len(src.polygons) - 2)
    n, rows, rings, ends, smooth = loft_recipe(name, len(src.vertices)//n0)
    assert n == n0 and rows[-1] < len(src.vertices)//n
    ids = [r*n+a for r, ring in zip(rows, rings) for a in ring]
    vi = {v:i for i,v in enumerate(ids)}
    faces, src_faces = [], []

    def face(vs, src_face):
        faces.append(vs)
        src_faces.append(src.polygons[src_face])

    if ends[0]:
        face([(rows[0], a) for a in reversed(rings[0])], 0)
    for j, (low, high) in enumerate(zip(rows, rows[1:])):
        lower, upper = [*rings[j], n], [*rings[j+1], n]
        i = k = 0
        while i+1 < len(lower) or k+1 < len(upper):
            a, b = lower[i], upper[k]
            c = lower[i+1] if i+1 < len(lower) else math.inf
            d = upper[k+1] if k+1 < len(upper) else math.inf
            if c == d:
                rim = [(low,a),(low,c),(high,d),(high,b)]
            elif c < d:
                rim = [(low,a),(low,c),(high,b)]
            else:
                rim = [(low,a),(high,d),(high,b)]
            # A single existing swatch per face, at the centre of the old
            # profile band. Exact paint seams are reserved on the blank.
            r = (high + low - 1)//2
            if name == "Butt cap" and low == 0:
                r = 0
            if name == "Guide" or name.startswith("Guide "):
                r = low
            face(rim, 1+r*n+min(a,b))
            i += c <= d
            k += d <= c
    if ends[1]:
        face([(rows[-1], a) for a in rings[-1]], len(src.polygons)-1)

    mesh = bpy.data.meshes.new(src.name+" | runtime profile")
    vs = [src.vertices[i].co for i in ids]
    mesh.from_pydata(vs, [], [[vi[r*n+a%n] for r,a in f] for f in faces])
    mesh.materials.append(src.materials[0])
    bind = {}
    for layer in src.uv_layers:
        uv = mesh.uv_layers.new(name=layer.name, do_init=False)
        uv.active_render = layer.active_render
        for p, sp, coords in zip(mesh.polygons, src_faces, faces):
            source_uv = [layer.data[i].uv.copy() for i in sp.loop_indices]
            source_lut = {src.loops[i].vertex_index:layer.data[i].uv.copy() for i in sp.loop_indices}
            for k,(li,(r,a)) in enumerate(zip(p.loop_indices, coords)):
                xyz = src.vertices[r*n+a%n].co
                val = source_uv[k%len(source_uv)]
                cap = sp.index in (0,len(src.polygons)-1)
                mapped = None
                if layer.name == style.UV:
                    if not cap and name == "Cork profile proxy":
                        mapped = ("cork", 2, -.203, .229)
                    elif not cap and name == "Single winding knob":
                        mapped = ("knob-cork", 1, .194, .297)
                    elif not cap and name == "Lure | plump fish proxy":
                        mapped = ("fish-body", 0, .491, .315)
                    elif not cap and name == "Spool | stepped flange":
                        band = (sp.index-1)//n
                        if band == 3:
                            mapped = ("winding", 2, .427, .519)
                        elif band == 6:
                            mapped = ("flange", 2, .551, .577)
                    if mapped:
                        swatch, axis, lo, hi = mapped
                        val = style.tile(swatch, a/n, 1-(xyz[axis]-lo)/(hi-lo))
                    elif name == "Butt cap" and sp.index == 0:
                        val = style.tile("emblem", .5+xyz.x/.102, .5-xyz.y/.102)
                    elif name.startswith("Lure | eye proxy"):
                        sign = int(name.rsplit(" ",1)[1])
                        val = style.tile("eye", .5+(xyz.x-.353)/(-.025*sign), .5-(xyz.z+.015)/.0236)
                    elif r*n+a%n in source_lut:
                        val = source_lut[r*n+a%n]
                uv.data[li].uv = val
    for p, sp in zip(mesh.polygons, src_faces):
        p.use_smooth = smooth and sp.use_smooth
    keys = src.shape_keys
    if keys:
        assert name == "Blank | bowed taper"
        for k in keys.key_blocks:
            bind[k.name] = ([k.data[i].co.copy() for i in ids], k.slider_max)
    mesh.update()
    return mesh, bind


def build_fin(o):
    # Exact outline and painted front/back islands; omit the subpixel bevel.
    mesh = o.data.copy()
    return mesh


def build_eye(o, style):
    # Sample the outward face of the eye as a domed lens, without tessellating
    # the hidden back of the original spheroid. The artwork keeps its original
    # projection, including pupil and dot on the viewer-facing side.
    src = o.data
    bvh = BVHTree.FromPolygons([v.co for v in src.vertices],
                               [tuple(p.vertices) for p in src.polygons])
    sign = int(o.name.removesuffix(".001").rsplit(" ",1)[1])
    vs = []
    for j in range(8):
        t = math.tau*j/8
        x, z = .353+.0118*math.cos(t), -.015+.0107*math.sin(t)
        hit, *_ = bvh.ray_cast(Vector((x,.08*sign,z)), Vector((0,-sign,0)))
        vs.append(hit if hit is not None else Vector((x,.043*sign,z)))
    hit, *_ = bvh.ray_cast(Vector((.353,.08*sign,-.015)), Vector((0,-sign,0)))
    vs.append(hit)
    faces = [(8,j,(j+1)%8) if sign < 0 else (8,(j+1)%8,j) for j in range(8)]
    mesh = bpy.data.meshes.new(src.name+" | runtime lens")
    mesh.from_pydata(vs, [], faces)
    mesh.materials.append(src.materials[0])
    uv = mesh.uv_layers.new(name=style.UV)
    for p in mesh.polygons:
        p.use_smooth = True
        for i in p.loop_indices:
            xyz = vs[mesh.loops[i].vertex_index]
            uv.data[i].uv = style.tile("eye", .5+(xyz.x-.353)/(-.025*sign), .5-(xyz.z+.015)/.0236)
    return mesh


# The 8 original bevel-column indices 1/3/5/7 are the profile extrema.
# Preserve four on major loops; the triangular tubes serve subpixel widths.
SWEEP = {
    "Reel stem": ([0, 6, 11, 16, 21], (1,4,7)),
    "External bail arch": (list(range(0,33,4)), (1,3,5,7)),
    "Crank lever": ([0, 6, 11, 16, 21, 28], (1,3,5,7)),
    "Lure | nose eye": ([0, 3, 5, 8, 10, 13, 15, 18], (1,4,7)),
    "Lure | single hook": ([0, 7, 12, 17, 21, 26, 30, 35, 42], (1,4,7)),
    "Line | spool to tip guide": (list(range(5)), (1,3,5,7)),
    "Line | static drop": ([0,1], (1,3,5,7)),
}


def feed_recipe(o):
    name = o.name.removesuffix(".001")
    if name.endswith("| foot"):
        return [0,1], (1,4,7)
    if name.endswith("| open ring"):
        k = int(name[6])
        rows = {1:[0,2,5,7,9,12,14,16,19,21,23,26],
                2:[0,3,6,8,11,14,17,20,22,25],
                3:[0,4,7,11,14,18,21,25], 4:[0,4,7,11,14,18,21,25]}
        return rows[k], (1,4,7)
    return SWEEP[name]


def tube_coordinates(o, dg):
    rows, columns = feed_recipe(o)
    ev = o.evaluated_get(dg)
    s, = ev.data.splines
    assert s.type == "POLY" and ev.data.bevel_resolution == 2
    cyclic = s.use_cyclic_u
    source = ev.to_mesh()
    start = 0 if cyclic else 16  # detached cap loop copies precede the body
    assert len(source.vertices) == start+8*len(s.points)
    for i in (0, len(s.points)//2, len(s.points)-1):
        ring = [source.vertices[start+8*i+j].co for j in range(8)]
        assert (sum(ring, ring[0]*0)/8-s.points[i].co.xyz).length < 2e-6, o.name
    vs = [source.vertices[start+8*r+c].co.copy() for r in rows for c in columns]
    ev.to_mesh_clear()
    return vs, len(rows), len(columns), cyclic


def build_tube(o, dg):
    vs, rows, sides, cyclic = tube_coordinates(o, dg)
    # Tube rings follow the opposite ordering to the lathe. Keep caps closed.
    fs = [(r*sides+j, ((r+1)%rows)*sides+j, ((r+1)%rows)*sides+(j+1)%sides,
           r*sides+(j+1)%sides) for r in range(rows if cyclic else rows-1) for j in range(sides)]
    if not cyclic:
        fs += [tuple(range(sides)), tuple(reversed(range((rows-1)*sides,rows*sides)))]
    mesh = bpy.data.meshes.new(o.data.name+" | runtime sweep")
    mesh.from_pydata(vs, [], fs)
    mesh.materials.append(o.data.materials[0])
    for p in mesh.polygons:
        p.use_smooth = p.index < (rows if cyclic else rows-1)*sides
    # The exporter culls back faces; assert reliable outward winding in place.
    center = sum(vs[:sides], vs[0]*0)/sides
    if (mesh.polygons[0].center-center).dot(mesh.polygons[0].normal) < 0:
        mesh.flip_normals()
    return mesh
