"""Minnow rod, neutral static blockout only. Rebuild from the repository root:

blender -b --factory-startup -t 6 --python-exit-code 1 \
  --python assets/props/minnow-rod/source/build_blockout.py

Uses Blender 4.5 and system python3/Pillow (with DejaVu Sans) for the review plates.
No accepted source is saved or changed. The generated .blend has two scenes:
the independent rod and a disposable fit copy of Angler V4.
"""

import json
import math
from pathlib import Path
import subprocess
import tempfile

import bpy
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree


SOURCE = Path(__file__).absolute().parent
ASSET = SOURCE.parent
REVIEW = ASSET / "review" / "blockout-v1"
ANGLER = ASSET.parents[1] / "characters/angler-v4/source/angler-v4.blend"
X, Y, Z = (Vector(v) for v in ((1, 0, 0), (0, 1, 0), (0, 0, 1)))
V = Vector
I = Matrix.Identity(4)
BUTT, TIP = -.225, 3.325
CORK_START, CORK_END = -.203, .229
SPOOL_Z = .473
KNOB = V((.351, .245, .505))
GUIDE_Z = (1.077, 1.92, 2.69, 3.312)
GUIDE_RADII = (.042, .032, .023, .015)
GUIDE_WIRE = (.0085, .007, .006, .005)
SHAFT = (
    (.509, .000, .029), (.78, -.013, .025), (1.11, -.048, .021),
    (1.50, -.090, .0175), (1.92, -.136, .014), (2.36, -.173, .011),
    (2.68, -.181, .009), (2.93, -.170, .0075), (3.13, -.155, .006),
    (TIP, -.143, .0048),
)


def safe_path(path):
    """Never send a writer through a symlink, even at a parent directory."""
    for p in (path, *path.parents):
        if p.is_symlink():
            raise RuntimeError(f"Not writing via symlink: {p}")
    return path


def collection(name, scene):
    col = bpy.data.collections.new(name)
    scene.collection.children.link(col)
    return col


def link(name, data, col, parent=None, gray=.3):
    o = bpy.data.objects.new(name, data)
    col.objects.link(o)
    o.parent = parent
    o.color = (gray, gray, gray, 1)
    return o


def mesh(name, vertices, faces, col, parent, gray, smooth=False):
    m = bpy.data.meshes.new(name)
    m.from_pydata(vertices, [], faces)
    m.update()
    m.materials.append(bpy.data.materials["Minnow | neutral clay"])
    for p in m.polygons:
        p.use_smooth = smooth
    return link(name, m, col, parent, gray)


def loft(name, stations, col, parent, gray, n=16, smooth=True):
    """Closed editable loft. Station axes u × v point toward the next section."""
    verts = []
    for c, u, v, a, b in stations:
        for i in range(n):
            t = math.tau * i / n
            verts.append(c + math.cos(t) * a * u + math.sin(t) * b * v)
    faces = [tuple(reversed(range(n)))]
    for j in range(len(stations) - 1):
        for i in range(n):
            a = j * n + i
            b = j * n + (i+1) % n
            faces.append((a, b, b+n, a+n))
    faces.append(tuple(range(len(verts)-n, len(verts))))
    o = mesh(name, verts, faces, col, parent, gray, smooth)
    o.data.polygons[0].use_smooth = o.data.polygons[-1].use_smooth = False
    return o


def lathe(name, profile, col, parent, gray, base=(0, 0, 0), axis=Z, n=16):
    axis = axis.normalized()
    trial = X if abs(axis.x) < .85 else Y
    u = (trial - axis * trial.dot(axis)).normalized()
    v = axis.cross(u)
    return loft(name, [(V(base) + t*axis, u, v, r, r) for t, r in profile],
                col, parent, gray, n)


def bulb(name, center, sizes, col, parent, gray):
    sx, sy, sz = sizes
    stations = [(V(center) + Z * (sz * math.sin(a)), X, Y,
                 sx * math.cos(a), sy * math.cos(a))
                for a in [i*math.pi/16 for i in range(-7, 8)]]
    return loft(name, stations, col, parent, gray, n=16)


def wire(name, points, radius, col, parent, gray, cyclic=False):
    c = bpy.data.curves.new(name, "CURVE")
    c.dimensions = "3D"
    c.bevel_depth = radius
    c.bevel_resolution = 2
    c.use_fill_caps = not cyclic
    s = c.splines.new("POLY")
    s.points.add(len(points) - 1)
    for p, v in zip(s.points, points):
        p.co = (*v, 1)
    s.use_cyclic_u = cyclic
    c.materials.append(bpy.data.materials["Minnow | neutral clay"])
    return link(name, c, col, parent, gray)


def rounded(points, count=7):
    ps = [V(p) for p in points]
    out = []
    for i in range(len(ps)-1):
        a, b, c, d = ps[max(i-1, 0)], ps[i], ps[i+1], ps[min(i+2, len(ps)-1)]
        for j in range(count):
            t = j/count
            out.append(.5*((2*b) + (c-a)*t + (2*a-5*b+4*c-d)*t*t
                            + (3*b-a-3*c+d)*t*t*t))
    return out + [ps[-1]]


def prism(name, outline, width, col, parent, gray):
    # Outline is (X, Z); thickness is along Y. Make normals consistent.
    verts = [(x, y, z) for y in (-width/2, width/2) for x, z in outline]
    n = len(outline)
    if sum(x*z2 - x2*z for (x, z), (x2, z2) in
           zip(outline, outline[1:]+outline[:1])) < 0:
        verts = list(reversed(verts[:n])) + list(reversed(verts[n:]))
    faces = [tuple(range(n)), tuple(reversed(range(n, n*2)))]
    faces += [(i+n, (i+1) % n+n, (i+1) % n, i) for i in range(n)]
    o = mesh(name, verts, faces, col, parent, gray)
    bev = o.modifiers.new("Soft proxy edges", "BEVEL")
    bev.width, bev.segments = .006, 2
    return o


def make_rod(scene):
    col = collection("Minnow | editable components", scene)
    socket = link("Minnow | palm origin", None, col)
    socket.empty_display_size = .09
    col["Axes"] = "Origin at right palm; +Z to tip, +X underslung, +Y crank / left hand."
    def zlathe(name, profile, gray, **kw):
        return lathe(name, profile, col, socket, gray, **kw)
    cap = zlathe("Butt cap", [(BUTT,.050), (-.221,.058), (-.215,.063), (-.196,.063),
                              (-.190,.058)], .145)
    cork = zlathe("Cork profile proxy", [(CORK_START,.055), (-.181,.061), (-.144,.059),
                   (-.080,.055), (0,.054), (.073,.056), (.165,.062),
                   (.211,.058), (CORK_END,.047)], .47, n=20)
    zlathe("Exposed neck", [(.220,.034), (.404,.031)], .21)
    zlathe("Rear collar", [(.238,.038), (.243,.045), (.261,.045), (.266,.037)], .34)
    zlathe("Ring seat", [(.319,.034), (.325,.045), (.341,.047), (.403,.046),
                         (.416,.048), (.437,.048), (.444,.035)], .32)
    zlathe("Forward ferrule", [(.440,.033), (.452,.037), (.487,.036), (.495,.030),
                              (.525,.029)], .38)
    shaft = rounded([(x, r, z) for z, x, r in SHAFT], 6)
    blank = loft("Blank | bowed taper", [(V((x, 0, z)), X, Y, r, r)
                 for x, r, z in shaft], col, socket, .26, n=10, smooth=False)

    bulb("Reel foot", (.040,0,.381), (.021,.042,.080), col, socket, .24)
    wire("Reel stem", rounded([(.043,0,.372), (.105,0,.365), (.165,0,.335),
                (.230,0,.335)]), .034, col, socket, .26)
    bulb("Reel housing", (.255,0,.333), (.112,.085,.125), col, socket, .27)
    zlathe("Spool | stepped flange", [(.376,.084), (.390,.111), (.415,.112),
                   (.427,.084), (.519,.082), (.529,.107), (.551,.115),
                   (.577,.112), (.591,.091)], .45, base=(.267,0,0), n=24)
    zlathe("Spool | front hub", [(.581,.056), (.598,.057), (.611,.035),
                   (.614,.026)], .28, base=(.267,0,0))
    bail_points = []
    for i in range(33):
        t = math.pi*i/32
        bail_points.append((.268-.141*math.sin(t), .137*math.cos(t),
                            .432+.218*math.sin(t)))
    wire("External bail arch", bail_points, .010, col, socket, .36)
    for sign in (-1, 1):
        bulb(f"Bail hinge {sign:+d}", (.267,.093*sign,.433),
             (.037,.050,.033), col, socket, .27)
    zlathe("Crank axle", [(.062,.043), (.090,.050), (.105,.041),
                       (.129,.033)], .30, base=(.270,0,.319), axis=Y)
    wire("Crank lever", rounded([(.270,.120,.319), (.279,.151,.324),
                (.334,.173,.420), (.351,.182,.505), (.351,.214,.505)]),
                .019, col, socket, .21)
    knob = zlathe("Single winding knob", [(.194,.031), (.201,.044), (.224,.052),
                  (.264,.052), (.287,.045), (.297,.033)], .48,
                  base=(KNOB.x,0,KNOB.z), axis=Y, n=20)

    guide_centers = []
    for i, (z, r, wire_radius) in enumerate(zip(GUIDE_Z, GUIDE_RADII, GUIDE_WIRE), 1):
        a, b = next((a, b) for a, b in zip(shaft, shaft[1:]) if a.z <= z <= b.z)
        x, shaft_r, _ = a.lerp(b, (z-a.z)/(b.z-a.z))
        x_center = x + shaft_r + r + (.040-.009*(i-1))
        guide = [(x_center + r*math.cos(t), r*.86*math.sin(t), z)
                 for t in (math.tau*j/28 for j in range(28))]
        wrap_z = min(z-.026, TIP-.042)
        lathe(f"Guide {i} | saddle", [(-.020, shaft_r+.002),
                     (-.013, shaft_r+.005), (.011, shaft_r+.005),
                     (.016, shaft_r+.002)], col, socket, .39, (x,0,wrap_z), n=10)
        wire(f"Guide {i} | foot", [(x+shaft_r*.76,0,wrap_z),
             (x_center-r,0,z)], wire_radius*1.05, col, socket, .30)
        wire(f"Guide {i} | open ring", guide, wire_radius, col, socket, .31, cyclic=True)
        guide_centers.append(V((x_center, 0, z)))
    # Piecewise straight through the actual center of each guide; no sag simulation.
    wire("Line | spool to tip guide", [(.247,-.078,.547), *guide_centers],
         .0038, col, socket, .115)
    hang = link("Hanging set | tip departure", None, col, socket)
    hang.location = guide_centers[-1]
    hang.empty_display_size = .036
    hang["Standalone gravity"] = "+X (profile up is -X); fit scene reorients to world -Z."
    wire("Line | static drop", [(0,0,0), (.302,0,0)], .0038, col, hang, .115)
    wire("Lure | nose eye", [(.306+.014*math.cos(t), 0, .010*math.sin(t))
         for t in (math.tau*j/20 for j in range(20))], .0038, col, hang, .21, cyclic=True)
    loft("Lure | plump fish proxy", [(V((x, 0, z)), Y, Z, ry, rz)
         for x,z,ry,rz in ((.315,0,.018,.024), (.334,.002,.040,.053),
         (.369,.009,.052,.071), (.408,.021,.044,.063), (.439,.036,.028,.042),
         (.473,.053,.013,.018), (.491,.061,.010,.013))], col, hang, .44)
    prism("Lure | forked tail", [(.466,.051), (.502,.028), (.537,.023),
          (.522,.064), (.542,.107), (.502,.104), (.473,.076)], .027, col, hang, .38)
    prism("Lure | dorsal fin", [(.354,.061), (.376,.107), (.417,.103), (.437,.066)],
          .022, col, hang, .40)
    for sign in (-1, 1):
        bulb(f"Lure | eye proxy {sign:+d}", (.353,sign*.043,-.015),
             (.012,.008,.011), col, hang, .27)
    wire("Lure | single hook", rounded([(.395,0,-.039), (.408,0,-.070),
         (.432,0,-.106), (.470,0,-.100), (.482,0,-.077), (.469,0,-.057),
         (.457,0,-.059)]), .0063, col, hang, .23)
    return col, socket, hang, cap, cork, blank, knob, guide_centers


def frame(x, z):
    z = V(z).normalized()
    x = (V(x) - z*V(x).dot(z)).normalized()
    return Matrix((x, z.cross(x), z)).transposed()


def bind(b):
    return b.bone.matrix_local.to_quaternion()


def orient(b, q):
    inherited = b.parent.matrix.to_quaternion() @ bind(b.parent).inverted()
    b.rotation_mode = "QUATERNION"
    b.rotation_quaternion = bind(b).inverted() @ inherited.inverted() @ q
    bpy.context.view_layer.update()


def swing(b, direction):
    q = b.matrix.to_quaternion()
    orient(b, (q @ Y).rotation_difference(V(direction).normalized()) @ q)


def rot(axis, degrees):
    return Quaternion(axis, math.radians(degrees))


def surface(o, transform=I):
    ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    m = ev.to_mesh()
    m.calc_loop_triangles()
    to_space = transform @ ev.matrix_world
    verts = [to_space @ v.co for v in m.vertices]
    tris = [tuple(t.vertices) for t in m.loop_triangles]
    ev.to_mesh_clear()
    return verts, tris


def side_of(o):
    return "R" if sum(v.co.x for v in o.data.vertices) < 0 else "L"


def fit_copy(scene, rig, socket, col, root, hang, hero):
    p = rig.pose.bones
    orient(p["spine"], rot(Z, -5) @ rot(Y, -3) @ bind(p["spine"]))
    orient(p["chest"], rot(Z, -9) @ rot(Y, -4) @ bind(p["chest"]))
    orient(p["head"], rot(Z, -19) @ rot(X, 3) @ bind(p["head"]))
    swing(p["upper_arm.R"], (-.50, -.66, -.55))
    swing(p["forearm.R"], (.52, -.848, .095))
    pole = V((-.46, -.81, .37)).normalized()
    wrist_basis = (frame(p["forearm.R"].tail-p["forearm.R"].head, pole)
                   @ frame(-X, -Y).transposed())
    hand_r = wrist_basis.to_quaternion()
    orient(p["hand.R"], hand_r @ bind(p["hand.R"]))
    for j, degrees in enumerate((78, 84, 82, 78), 1):
        b = p[f"digit{j}.R"]
        orient(b, hand_r @ rot(-Y, degrees) @ bind(b))
    b = p["thumb.R"]
    thumb_bend = (b.bone.tail_local-b.bone.head_local).rotation_difference(V((-.19,.055,-.04)))
    orient(b, hand_r @ thumb_bend @ bind(b))

    # V4 ships the original socket unparented. Use its actual Empty on hand.R
    # in this copy, following the equipped convention, with Minnow's own roll.
    # Palm center is the same V4 bind-space datum used by Tideglass's fit.
    center = p["hand.R"].matrix @ p["hand.R"].bone.matrix_local.inverted() @ V((-1.439,-.031,2.495))
    desired = frame(-Z, pole).to_4x4()
    desired.translation = center
    socket.parent = rig
    socket.parent_type, socket.parent_bone = "BONE", "hand.R"
    socket.matrix_parent_inverse = I
    bpy.context.view_layer.update()
    socket.matrix_world = desired
    bpy.context.view_layer.update()

    proxies = {}
    fit_col = collection("Minnow | shared component data, static fit", scene)
    for original in col.objects:
        if original != root:
            copy = original.copy()
            fit_col.objects.link(copy)
            proxies[original] = copy
    for original, copy in proxies.items():
        copy.parent = socket if original.parent == root else proxies[original.parent]
    hang_fit = proxies[hang]
    local_down = socket.matrix_world.to_3x3().inverted() @ -Z
    hang_fit.rotation_mode = "QUATERNION"
    hang_fit.rotation_quaternion = X.rotation_difference(local_down)

    # Loose, outboard approach at this one crank angle, with the index pad
    # hovering. Solve only a static two-segment arm pose, no keys/constraints.
    knob_world = socket.matrix_world @ KNOB
    outboard = (socket.matrix_world.to_3x3() @ Y).normalized()
    reach_dir = V((-.52, -.78, -.34)).normalized()
    hand_l = X.rotation_difference(reach_dir)
    orient(p["hand.L"], hand_l @ bind(p["hand.L"]))
    for j, degrees in enumerate((12, 21, 31, 38), 1):
        b = p[f"digit{j}.L"]
        orient(b, hand_l @ rot(-Y, degrees) @ bind(b))
    thumb_l = p["thumb.L"]
    orient(thumb_l, hand_l @ bind(thumb_l))
    pad = next(o for o in hero if o.name.startswith("Digit 0 • tip") and side_of(o) == "L")
    pts, _ = surface(pad)
    pad_offset = sum(pts, V((0,0,0)))/len(pts) - p["hand.L"].head
    goal = knob_world + .151*outboard + .059*Z - pad_offset
    upper, lower = p["upper_arm.L"], p["forearm.L"]
    shoulder = upper.head.copy()
    approach = (goal-shoulder).normalized()
    a, b = upper.length, lower.length
    d = min((goal-shoulder).length, a+b-.017)
    hinge = V((.62, .14, -1))
    hinge = (hinge-approach*hinge.dot(approach)).normalized()
    leg = (a*a + d*d - b*b) / (2*d)
    elbow = shoulder + approach*leg + hinge*math.sqrt(max(0, a*a-leg*leg))
    swing(upper, elbow-shoulder)
    swing(lower, shoulder+d*approach-elbow)
    orient(p["hand.L"], hand_l @ bind(p["hand.L"]))
    bpy.context.view_layer.update()
    return proxies, pad, hang_fit


def static_checks(socket, part, knob, cap, cork, blank, hang_fit, pad, hero, guides):
    matrix = socket.matrix_world
    inv = matrix.inverted()
    assert socket.parent_bone == "hand.R" and socket.parent_type == "BONE"
    assert (matrix.to_scale() - V((1,1,1))).length < 1e-5
    assert not bpy.data.actions
    length = max(v.co.z for v in blank.data.vertices) - min(v.co.z for v in cap.data.vertices)
    cork_length = max(v.co.z for v in cork.data.vertices) - min(v.co.z for v in cork.data.vertices)
    assert abs(length-3.55) < .001 and .11 <= cork_length/length <= .14
    v, t = surface(part[cork], inv)
    grip_tree = BVHTree.FromPolygons(v, t, all_triangles=True)
    contact, hero_trees = {}, {}
    for o in hero:
        if o.hide_render:
            continue
        side = side_of(o)
        v, t = surface(o, inv)
        grip_contact = side == "R" and o.name.startswith(("Digit ", "Fingerless palm", "Thumb •"))
        hero_trees[o] = BVHTree.FromPolygons(v, t, all_triangles=True), grip_contact
        if not grip_contact:
            continue
        gap = []
        for ia, ib, ic in t:
            for i in range(5):
                for j in range(5-i):
                    p = (i*v[ia] + j*v[ib] + (4-i-j)*v[ic])/4
                    radial = V((p.x,p.y,0))
                    if radial.length < 1e-6 or not (CORK_START < p.z < CORK_END):
                        continue
                    _, _, _, r = grip_tree.ray_cast(Z*p.z, radial.normalized(), .10)
                    if r is not None:
                        gap.append(radial.length-r)
        if gap:
            contact[o.name] = {"min_radial_gap_BU": round(min(gap), 4),
                               "sample_pct_deeper_than_0.012_BU":
                               round(100*sum(g < -.012 for g in gap)/len(gap), 2)}
    knob_v, knob_t = surface(part[knob])
    knob_tree = BVHTree.FromPolygons(knob_v, knob_t, all_triangles=True)
    pv, _ = surface(pad)
    pgap = min(knob_tree.find_nearest(v)[3] for v in pv)
    collisions = {}
    for original, copy in part.items():
        if copy.type not in {"MESH", "CURVE"}:
            continue
        v, t = surface(copy, inv)
        tree = BVHTree.FromPolygons(v, t, all_triangles=True)
        hits = [o.name for o, (ht, allowed) in hero_trees.items()
                if not (original == cork and allowed) and tree.overlap(ht)]
        if hits:
            collisions[original.name] = hits
    down = (hang_fit.matrix_world.to_3x3() @ X).normalized()
    droop = SHAFT[-1][1] - min(v.x for v in rounded([(x,r,z) for z,x,r in SHAFT], 6))
    data = {
        "rod_butt_to_tip_axial_BU": length,
        "rod_butt_to_tip_center_chord_BU": (V((SHAFT[-1][1],0,TIP))-Z*BUTT).length,
        "cork_length_BU": cork_length, "cork_percent_of_rod": cork_length/length*100,
        "palm_space_axes": "+Z tipward, +X underslung, +Y free-hand/crank side",
        "spool_center_from_butt_BU": SPOOL_Z-BUTT,
        "spool_center_from_butt_percent": 100*(SPOOL_Z-BUTT)/length,
        "knob_center_relative_to_palm_BU": list(KNOB),
        "knob_center_from_palm_BU": KNOB.length,
        "knob_lateral_alignment_dot_actor_left": (matrix.to_3x3()@Y).dot(X),
        "left_index_proxy_nearest_gap_to_knob_BU": pgap,
        "right_grip_radial_clearance_samples": contact,
        "unintended_rod_angler_surface_overlaps": collisions,
        "guide_z_from_palm_BU": GUIDE_Z,
        "guide_aperture_semimajor_BU": [r-w for r,w in zip(GUIDE_RADII, GUIDE_WIRE)],
        "guide_center_xyz_BU": [list(g) for g in guides],
        "tip_droop_from_blank_apex_BU": droop,
        "equipped_drop_direction_world": list(down),
        "equipped_drop_length_BU": .302,
        "fit_scope": "Single static pose. No crank-cycle, contact continuity or motion validation."
    }
    print("MINNOW STATIC:", json.dumps(data), flush=True)
    assert not collisions, collisions
    assert .025 < pgap < .145 and data["knob_lateral_alignment_dot_actor_left"] > .65
    assert (down+Z).length < 1e-5
    assert all(r > .0038 for r in data["guide_aperture_semimajor_BU"])
    assert min(d["min_radial_gap_BU"] for d in contact.values()) < .012
    assert max(d["sample_pct_deeper_than_0.012_BU"] for d in contact.values()) < 5
    return data


def clay_studio(scene):
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.use_freestyle = False
    s = scene.display.shading
    s.light, s.studio_light = "STUDIO", "paint.sl"
    s.color_type = "OBJECT"
    s.show_cavity, s.cavity_type = True, "BOTH"
    s.cavity_ridge_factor, s.cavity_valley_factor = .55, .75
    s.curvature_ridge_factor, s.curvature_valley_factor = .32, .46
    s.show_shadows = True
    s.show_object_outline = False
    scene.view_settings.view_transform = "Standard"
    scene.render.film_transparent = True
    scene.display.render_aa = "32"
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.resolution_percentage = 100
    scene.unit_settings.system = "NONE"
    col = collection("Review | cameras", scene)
    return col


def view(name, col, scene, size, target, direction, horizontal, up=Z, near=.01):
    q = frame(V(up).cross(V(direction)), direction)
    cam = link(name, bpy.data.cameras.new(name), col)
    cam.rotation_euler = q.to_euler()
    cam.location = V(target) + V(direction).normalized()*10
    cam.data.type, cam.data.ortho_scale = "ORTHO", horizontal
    cam.data.clip_start = near
    # Camera ortho_scale measures the larger image dimension.
    for k, v in zip(("width", "height"), size):
        cam[k] = v
    scene.camera = cam
    return cam


def whole_view(name, col, scene, size, points, direction, up, pad):
    # Fit projected geometry, not a guessed model center, so soles, cap,
    # rod tip and lure all retain a safe margin at their actual scale.
    q = frame(V(up).cross(V(direction)), direction)
    coords = [q.transposed() @ p for p in points]
    lo = V(tuple(min(v[i] for v in coords) for i in range(3)))
    hi = V(tuple(max(v[i] for v in coords) for i in range(3)))
    center = q @ ((hi+lo)/2)
    span = max(hi.x-lo.x, (hi.y-lo.y)*size[0]/size[1]) * pad
    return view(name, col, scene, size, center, direction, span, up)


def render(scene, cam, temp, name):
    scene.camera = cam
    scene.render.resolution_x, scene.render.resolution_y = cam["width"], cam["height"]
    scene.render.filepath = str(temp / (name + ".png"))
    bpy.ops.render.render(write_still=True, scene=scene.name)


def select_view(scene, cam):
    scene.camera = cam
    scene.render.resolution_x, scene.render.resolution_y = cam["width"], cam["height"]
    scene.render.filepath = "//"


def main():
    safe_path(SOURCE)
    safe_path(REVIEW).mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(ANGLER), load_ui=False)
    fit = bpy.context.scene
    fit.name = "02 | Angler static fit"
    fit.frame_set(1)
    bpy.context.preferences.filepaths.save_version = 0
    assert not bpy.data.actions
    for o in list(fit.collection.objects):
        if o.type in {"CAMERA", "LIGHT"}:
            bpy.data.objects.remove(o, do_unlink=True)
    fit.animation_data_clear()
    eq = bpy.data.collections["08 • Detachable equipment"]
    eq.hide_viewport = eq.hide_render = False
    rig = bpy.data.objects["Angler | skeleton"]
    hook = bpy.data.objects["Rod | grip socket"]
    for name in ("Rod and reel | skinned", "Rod | casting rig"):
        bpy.data.objects.remove(bpy.data.objects[name], do_unlink=True)
    # Keep the copied net's normal hidden state without changing its attachment.
    net_col = collection("Review | retained original net (hidden)", fit)
    net_col.hide_viewport = net_col.hide_render = True
    for name in ("Back net | complete", "Net | grip socket"):
        o = bpy.data.objects[name]
        net_col.objects.link(o)
        eq.objects.unlink(o)
    hero = [o for o in rig.children if o.type == "MESH"]
    for o in hero:
        gray = .40 if o.users_collection[0].name[:2] in {"01","05"} else .33
        if o.name.lower().startswith(("eye ", "eyebrow", "pupil", "lash")):
            gray = .19
        if any(s in o.name for s in ("glove", "Glove", "palm")):
            gray = .30
        o.color = (gray, gray, gray, 1)

    rod = bpy.data.scenes.new("01 | Minnow standalone")
    bpy.data.materials.new("Minnow | neutral clay").diffuse_color = (.38,.38,.38,1)
    col, root, hang, cap, cork, blank, knob, guides = make_rod(rod)
    parts, pad, hfit = fit_copy(fit, rig, hook, col, root, hang, hero)
    values = static_checks(hook, parts, knob, cap, cork, blank, hfit, pad, hero, guides)
    fc, rc = clay_studio(fit), clay_studio(rod)
    center_z = (TIP+BUTT)/2
    ortho_w = 3.91
    # Evaluated fit geometry also contains all rod parts in a rotated frame.
    # Transform it back and undo the separate gravity alignment for rod framing.
    fit_set = [o for o in parts.values() if o.type in {"MESH","CURVE"}]
    inv = hook.matrix_world.inverted()
    undo_drop = hang.matrix_local @ hfit.matrix_local.inverted()
    rod_points, fit_points = [], []
    for o in fit_set:
        pts, _ = surface(o)
        fit_points.extend(pts)
        transform = undo_drop @ inv if o.parent == hfit else inv
        rod_points.extend(transform @ p for p in pts)
    for o in hero:
        if not o.hide_render:
            fit_points.extend(surface(o)[0])
    s = [
        ("side", view("01 • Side", rc, rod, (1344,440), (.125,0,center_z),
                      -Y, ortho_w, -X)),
        ("top", view("02 • Top", rc, rod, (1344,440), (0,.054,center_z),
                     -X, ortho_w, Y)),
        ("front-reel", view("03 • Front reel", rc, rod, (656,656), (.213,.082,.68),
                            Z, .81, -X, 9.98)),
        ("hero-3q", whole_view("04 • Hero 3/4", rc, rod, (1344,780), rod_points,
                              (-.30,1,-.32), (-1,0,.44), 1.15)),
        ("free-hand-reel", view("05 • Left-hand reel detail", rc, rod, (880,760),
                                (.125,.067,.31), (-.34,1,.28), 1.36, (-1,0,.35))),
    ]
    matrix = hook.matrix_world
    g = [
        ("equipped-gameplay", whole_view("06 • Gameplay scale", fc, fit, (1160,870),
                                        fit_points, (.82,-1,.48), Z, 1.23)),
        ("equipped-grip", view("07 • Palm and knob", fc, fit, (1024,860),
                              matrix@V((.10,.11,.22)),
                              matrix.to_3x3()@V((.30,.90,.60)), 1.53)),
    ]
    with tempfile.TemporaryDirectory(prefix="minnow-render-", dir="/tmp/opencode") as tmp:
        temp = Path(tmp)
        for scene, cameras in ((rod, s), (fit, g)):
            for filename, cam in cameras:
                render(scene, cam, temp, filename)
        subprocess.run(["python3", "-B", str(SOURCE/"make_review_plates.py"), str(temp)],
                       check=True)
    select_view(rod, dict(s)["hero-3q"])
    select_view(fit, dict(g)["equipped-gameplay"])
    bpy.context.window.scene = rod
    bpy.context.view_layer.objects.active = blank
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                space = area.spaces.active
                space.overlay.show_overlays = False
                space.shading.color_type = "OBJECT"
                space.region_3d.view_perspective = "CAMERA"
    bpy.data.orphans_purge(do_recursive=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(safe_path(SOURCE/"minnow-blockout-v1.blend")),
                                compress=True)
    safe_path(REVIEW/"measurements.json").write_text(json.dumps(values, indent=2)+"\n")


if __name__ == "__main__":
    main()
