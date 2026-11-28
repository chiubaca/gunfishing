"""Build Tideglass, using the accepted V4 armature datablock, not its old mesh.

blender -b -t 6 --python-exit-code 1 --python assets/props/tideglass-rod/source/build_tideglass_rod.py
Pass -- --no-review to rebuild/validate without rendering.
"""

from math import cos, pi, radians, sin
from pathlib import Path
from random import Random
import json
import struct
import sys

import bpy
from mathutils import Matrix, Quaternion, Vector


ROOT = Path(__file__).resolve().parents[1]
ANGLER = ROOT.parents[1] / "characters/angler-v4/source/angler-v4.blend"
SOURCE = ROOT / "source/tideglass-rod.blend"
EXPORT = ROOT / "export/tideglass-rod.glb"
REVIEW = ROOT / "review"
BONES = ["grip", "flex.1", "flex.2", "flex.3", "flex.4", "crank"]
SOCKET, RIG, MESH = "Rod | grip socket", "Rod | casting rig", "Rod and reel | skinned"
X, Y, Z = (Vector(v) for v in ((1, 0, 0), (0, 1, 0), (0, 0, 1)))
FRONT = -Y
REEL = Vector((.141, 0, .19))  # V4 crank head remains the actual axle centre.
TONE = {
    "Graphite": "23394A", "Blue graphite": "304C60", "Deep ink": "162934",
    "Cork": "CA8D54", "End grain": "A76643", "Cork fleck": "A97148",
    "Cork glint": "E7AD70", "Umber": "765144",
    "Brass": "C9904F", "Bright brass": "F2C681", "Old brass": "906341",
    "Deep glass": "1D5B60", "Tideglass": "358B85", "Seafoam": "73C6AF",
    "Porcelain": "BAE5CE", "Dial ink": "235459",
}


def srgb(code):
    def linear(v):
        return v / 12.92 if v < .04045 else ((v + .055) / 1.055) ** 2.4
    return tuple(linear(int(code[i:i + 2], 16) / 255) for i in (0, 2, 4))


def material(name, hexcode, glow=.14, flat=False):
    rgb = (*srgb(hexcode), 1)
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = rgb
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if flat:
        em = nodes.new("ShaderNodeEmission")
        em.inputs["Color"].default_value = rgb
        mat.node_tree.links.new(em.outputs[0], nodes.get("Material Output").inputs["Surface"])
        return mat
    bsdf.inputs["Base Color"].default_value = rgb
    bsdf.inputs["Emission Color"].default_value = rgb
    bsdf.inputs["Emission Strength"].default_value = glow
    bsdf.inputs["Metallic"].default_value = .21 if "brass" in name.lower() else 0
    bsdf.inputs["Roughness"].default_value = .52 if "brass" in name.lower() else .68
    bsdf.inputs["Specular IOR Level"].default_value = .26
    return mat


def interp(profile, z):
    if z <= profile[0][0]:
        return profile[0][1]
    for a, b in zip(profile, profile[1:]):
        if z <= b[0]:
            t = (z - a[0]) / (b[0] - a[0])
            return (1 - t) * a[1] + t * b[1]
    return profile[-1][1]


def smoothstep(t):
    t = max(0., min(1., t))
    return t * t * (3. - 2. * t)


def rigid(name):
    return {name: 1.}


def flex(z):
    for i, (hinge, ramp) in enumerate(zip((.45, 1.15, 1.85, 2.55), (.13, .19, .19, .17))):
        if z <= hinge + ramp:
            t = smoothstep((z - hinge + ramp) / (2 * ramp))
            return {n: w for n, w in zip(BONES[i:i + 2], (1 - t, t)) if w > 0}
    return rigid("flex.4")


def mix_weights(w0, w1, t):
    return {key: (1 - t) * w0.get(key, 0) + t * w1.get(key, 0)
            for key in BONES if w0.get(key, 0) * (1 - t) + w1.get(key, 0) * t > 0}


class Model:
    """One deformable runtime mesh; disconnected components stay editable by linked selection."""

    def __init__(self):
        self.v, self.f, self.mi, self.smooth, self.weights = [], [], [], [], []
        self.parts = {}

    def vertex(self, co, weights):
        self.v.append(Vector(co))
        self.weights.append(weights)
        return len(self.v) - 1

    def face(self, indices, tone, smooth=False):
        self.f.append(indices)
        self.mi.append(list(TONE).index(tone))
        self.smooth.append(smooth)

    def loft(self, name, rows, n=32, cap=True, smooth=True, closed=False):
        """Rows provide center, section frame, radii, outgoing colour and skin weights."""
        start = len(self.v)
        loops = []
        for center, u, v, ru, rv, tone, w in rows:
            loops.append([self.vertex(center + ru * cos(i * 2*pi/n) * u
                                      + rv * sin(i * 2*pi/n) * v, w) for i in range(n)])
        for j in range(len(loops) - int(not closed)):
            a, b = loops[j], loops[(j + 1) % len(loops)]
            for i in range(n):
                k = (i + 1) % n
                self.face([a[i], a[k], b[k], b[i]], rows[j][5], smooth)
        if cap:
            self.face(loops[0][::-1], rows[0][5])
            self.face(loops[-1], rows[-1][5])
        self.parts.setdefault(name, []).extend(range(start, len(self.v)))

    def panel(self, name, plane, points, tone, w, reverse=False):
        ids = [self.vertex(plane(*pt), w) for pt in points]
        self.face(ids[::-1] if reverse else ids, tone)
        self.parts.setdefault(name, []).extend(ids)

    def tube(self, name, points, radii, tones, weights, n=12):
        rows = []
        for i, p in enumerate(points):
            axis = (points[min(i + 1, len(points) - 1)] - points[max(i - 1, 0)]).normalized()
            u = (Y - axis * Y.dot(axis)).normalized() if abs(Y.dot(axis)) < .95 else X
            v = axis.cross(u)
            rows.append((p, u, v, radii[i], radii[i], tones[i], weights[i]))
        self.loft(name, rows, n=n)

    def make(self, rig, collection):
        mesh = bpy.data.meshes.new("Tideglass components")
        mesh.from_pydata(self.v, [], self.f)
        mesh.update()
        assert not mesh.validate(verbose=True), "invalid generated surfaces"
        ob = bpy.data.objects.new(MESH, mesh)
        collection.objects.link(ob)
        for name, color in TONE.items():
            mesh.materials.append(material("Tideglass • " + name, color))
        for p, mi, s in zip(mesh.polygons, self.mi, self.smooth):
            p.material_index, p.use_smooth = mi, s
        vg = {n: ob.vertex_groups.new(name=n) for n in BONES}
        for i, weights in enumerate(self.weights):
            for key, w in weights.items():
                vg[key].add([i], w, "REPLACE")
        ob.parent = rig
        ob.modifiers.new("Flex and reel", "ARMATURE").object = rig
        return ob


def blank_spine(z):
    return Vector((-.23 * (z / 3.25) ** 2, 0, z))


def blank_u(z):
    return Vector((1, 0, .46 * z / 3.25 ** 2)).normalized()


BLANK = [(.398, .034), (.48, .033), (.80, .0285), (1.15, .0236),
         (1.60, .0186), (2.08, .0133), (2.55, .0093), (2.95, .0069), (3.25, .0052)]
CORK = [(-.267, .049), (-.258, .057), (-.231, .060), (-.177, .0565),
        (-.112, .053), (-.032, .0525), (.052, .054), (.104, .059),
        (.127, .057), (.141, .051)]


def zlathe(model, key, profile, position=lambda z: Z * z, frame=lambda z: X,
           skin=lambda z: rigid("grip"), n=28):
    model.loft(key, [(position(z), frame(z), Y, r, r, color, skin(z))
                     for z, r, color in profile], n=n)


def grip(model):
    zlathe(model, "cork", [(z, r, "Cork") for z, r in CORK])
    rng = Random(51)
    # A few stylised cork chips, no fleck texture or baked lighting.
    for j in range(54):
        z = -.248 + ((j + .6) / 54) * .372
        a = j * 2.399963 + rng.uniform(-.25, .25)
        h = rng.uniform(.0018, .0050)
        w = rng.uniform(.036, .096)
        lean = rng.uniform(-.5, .5)

        def on_cork(theta, height):
            # Offset the patch by the tessellated surface radius, not an inflated wrap.
            step = 2 * pi / 28
            d = (theta + step/2) % step - step/2
            rad = interp(CORK, height) * cos(step/2) / cos(d) + .00019
            return (rad * cos(theta), rad * sin(theta), height)

        model.panel("cork", on_cork,
                    [(a-w, z), (a-w*.32, z-h), (a+w*.87, z-h*.55),
                     (a+w, z+h*.17), (a+w*lean, z+h)],
                    ("Cork fleck", "Cork glint", "End grain", "Cork fleck")[j % 4], rigid("grip"))
    zlathe(model, "butt cap", [
        (-.290, .038, "Deep ink"), (-.287, .052, "Deep glass"), (-.280, .060, "Tideglass"),
        (-.271, .061, "Deep glass"), (-.263, .061, "Old brass"), (-.259, .060, "Bright brass"),
        (-.252, .059, "Brass"), (-.247, .057, "End grain"),
    ])
    zlathe(model, "reel seat", [
        (.109, .057, "End grain"), (.118, .060, "Brass"), (.123, .061, "Bright brass"),
        (.136, .061, "Old brass"), (.142, .053, "Deep ink"), (.155, .050, "Deep glass"),
        (.260, .045, "Tideglass"), (.277, .048, "Old brass"), (.282, .052, "Brass"),
        (.287, .053, "Deep ink"), (.291, .053, "Graphite"), (.301, .052, "Brass"),
        (.307, .053, "Bright brass"), (.314, .050, "End grain"),
    ])
    zlathe(model, "foregrip", [
        (.308, .047, "End grain"), (.322, .050, "Cork"), (.343, .0488, "Cork"),
        (.373, .042, "Cork"), (.390, .037, "End grain"), (.398, .0365, "Umber"),
    ], position=blank_spine, frame=blank_u)
    zlathe(model, "nose ferrule", [
        (.392, .037, "Old brass"), (.400, .040, "Brass"), (.406, .040, "Bright brass"),
        (.412, .039, "Deep ink"), (.421, .038, "Deep glass"), (.438, .036, "Old brass"),
        (.445, .035, "Brass"), (.452, .034, "Blue graphite"),
    ], position=blank_spine, frame=blank_u, skin=lambda z: flex(z))


def reel(model):
    stat = rigid("grip")
    wind = rigid("crank")

    def stack(key, profile, center=REEL, weights=stat, n=36):
        model.loft(key, [(center + s * FRONT, X, Z, rx, rz, color, weights)
                         for s, rx, rz, color in profile], n=n)

    def circular(key, profile, center=REEL, weights=stat, n=36):
        stack(key, [(s, r, r, tone) for s, r, tone in profile], center, weights, n)

    # Two faired cast webs leave a visible recessed spool between the face plates.
    saddle = [(.027, 0, .17), (.057, 0, .174), (.079, 0, .195), (.10, 0, .203)]
    model.tube("reel saddle", [Vector(p) for p in saddle], [.027, .030, .031, .035],
               ["Deep ink", "Deep glass", "Tideglass", "Deep glass"], [stat]*4, n=16)
    circular("spool barrel", [
        (-.075, .101, "Deep ink"), (-.056, .105, "Tideglass"), (-.047, .100, "Seafoam"),
        (-.042, .089, "Deep glass"), (-.036, .077, "Tideglass"),
        (-.031, .075, "Deep glass"), (.032, .075, "Tideglass"),
        (.037, .080, "Seafoam"), (.042, .093, "Deep glass"), (.051, .104, "Tideglass"),
        (.062, .106, "Deep ink"), (.073, .104, "Deep ink"),
    ])
    for s in (-.021, .021):
        circular("spool inlay", [(s-.002, .0753, "Deep glass"), (s, .0767, "Deep glass"),
                                  (s+.002, .0753, "Deep glass")])

    # An offset elliptical casing keeps the oversize reel silhouette clear of the palm.
    eccentric = REEL + .022 * X
    for side in (-1, 1):
        panel = [
            (.056, .098, .110, "Deep glass"), (.065, .109, .120, "Tideglass"),
            (.074, .115, .124, "Tideglass"), (.081, .115, .124, "Seafoam"),
            (.093, .106, .116, "Deep glass"), (.099, .093, .103, "Deep ink"),
            (.100, .088, .098, "Deep ink"),
        ]
        if side < 0:
            panel = list(reversed([(-s, rx, rz, color) for s, rx, rz, color in panel]))
        stack("sea-glass case", panel, eccentric)
        bezel = [
            (.095, .084, "Old brass"), (.101, .090, "Brass"), (.107, .091, "Bright brass"),
            (.111, .084, "Old brass"), (.1118, .077, "Dial ink"), (.112, .073, "Dial ink"),
        ]
        dial = [(.111, .073, "Dial ink"), (.113, .070, "Dial ink")]
        for key, prof in (("brass bezel", bezel), ("dial bed", dial)):
            if side < 0:
                prof = list(reversed([(-s, rad, col) for s, rad, col in prof]))
            circular(key, prof)
        for j in range(12):
            a = 2*pi*j/12
            leng, spread = (.014, .049) if j % 3 == 0 else (.007, .036)

            def on_face(rad, theta):
                return REEL + side * .1134 * FRONT + rad * cos(theta) * X + rad * sin(theta) * Z

            model.panel("brass tide marks", on_face,
                        [(.067-leng, a-spread), (.067, a-spread), (.067, a+spread),
                         (.067-leng, a+spread)],
                        "Bright brass" if j % 3 == 0 else "Brass", stat, reverse=side < 0)
        for xx in (-.068, .103):
            for zz in (-.050, .050):
                s = .098 if xx < 0 else .096
                prof = [(s, .0061, "Old brass"), (s + .005, .0061, "Brass"),
                        (s + .006, .0044, "Bright brass")]
                if side < 0:
                    prof = list(reversed([(-ss, r, col) for ss, r, col in prof]))
                circular("case pins", prof, REEL + X*xx + Z*zz, n=12)

    # The tide dial's enamel emblem is inlaid geometry: rising sun and two cut wave ribbons.
    def enamel(x, z):
        return REEL + .1136 * Y + X*x + Z*z

    sun = [(.015 + .015*cos(i*2*pi/28), .020 + .015*sin(i*2*pi/28)) for i in range(28)]
    model.panel("tide dial emblem", enamel, sun, "Bright brass", stat, reverse=True)
    for z, width, color in ((-.005, .041, "Bright brass"), (-.024, .034, "Seafoam")):
        crest = [(x := width*(-1 + 2*i/18), z + .006*sin((x/width + .12)*pi))
                 for i in range(19)]
        model.panel("tide dial emblem", enamel,
                    [(x, zz - .0033*(1 - .75*abs(x/width))) for x, zz in crest] +
                    [(x, zz + .0033*(1 - .75*abs(x/width))) for x, zz in reversed(crest)],
                    color, stat, reverse=True)
    # Front is a smaller repeating wave motif; crank assembly sits proud of the face.
    for zz in (-.033, -.044):
        def enamel_front(x, z):
            return REEL + .1136 * FRONT + X*x + Z*z

        crest = [(x := -.010 + .026*(-1+2*i/14), zz+.003*sin(i*pi/7)) for i in range(15)]
        model.panel("front enamel", enamel_front,
                    [(x, z-.0017) for x, z in crest] +
                    [(x, z+.0017) for x, z in reversed(crest)], "Seafoam", stat)
    circular("stationary crank bearing", [(.111, .033, "Old brass"),
                                          (.115, .034, "Bright brass"),
                                          (.118, .029, "Deep ink")])
    circular("winding handle", [(.118, .021, "Deep ink"), (.127, .022, "Graphite"),
                                (.137, .0195, "Brass"), (.140, .015, "Bright brass")], weights=wind)
    arm_path = [REEL + Vector(p) for p in [(-.021, -.134, -.010), (-.005, -.137, -.003),
                                           (.026, -.135, .008), (.062, -.146, .026),
                                           (.096, -.151, .031), (.102, -.153, .031)]]
    model.tube("winding handle", arm_path, [.007, .016, .013, .013, .014, .007],
               ["Old brass", "Old brass", "Brass", "Bright brass", "Old brass", "Deep glass"], [wind]*6)
    knob = REEL + .095 * X + .031 * Z
    circular("winding handle", [(.148, .010, "Old brass"), (.155, .015, "Brass"),
                                (.161, .019, "Deep glass"), (.169, .021, "Tideglass"),
                                (.184, .019, "Deep glass"), (.200, .022, "Tideglass"),
                                (.209, .021, "Seafoam"), (.213, .016, "Deep glass"),
                                (.214, .008, "Porcelain")], knob, weights=wind, n=28)


GUIDES = [
    # Z, rise above the blank, outer diameter/2, diameter of the real bore/2.
    (.657, .144, .0530, .0390), (1.015, .109, .043, .031), (1.447, .080, .035, .025),
    (1.901, .062, .028, .020), (2.347, .049, .023, .016),
    (2.769, .038, .018, .012), (3.222, .029, .015, .010),
]
BLANK_SIDES = 16


def shaft(model):
    zs = sorted(set([.398 + (3.25 - .398)*i/68 for i in range(69)] + [z for z, _ in BLANK] +
                    [z for z, _, _, _ in GUIDES]))
    zlathe(model, "tapered blank", [(z, interp(BLANK, z), "Graphite") for z in zs],
           position=blank_spine, frame=blank_u, skin=flex, n=BLANK_SIDES)
    for z, length in ((.533, .032), (.575, .012), (1.257, .052), (2.127, .044), (3.225, .035)):
        rr = interp(BLANK, z)
        zlathe(model, "shaft ferrules", [
            (z, rr*.99, "Deep ink"), (z+.004, rr+.0032, "Old brass"),
            (z+.009, rr+.003, "Bright brass"), (z+.014, rr+.0028, "Deep glass"),
            (z+length-.006, rr+.0026, "Deep glass"), (z+length, rr*.98, "Old brass"),
        ] if length > .02 else [
            (z, rr, "Deep ink"), (z+.003, rr+.0025, "Seafoam"),
            (z+.008, rr+.0025, "Tideglass"), (z+.012, rr, "Graphite"),
        ], position=blank_spine, frame=blank_u, skin=flex, n=BLANK_SIDES)

    for i, (z, rise, outer, inner) in enumerate(GUIDES):
        key = f"guide {i + 1}"
        # Bore axis bisects the incoming/outgoing line path on the +X side.
        center = blank_spine(z) + rise * X
        neighbor = lambda j: blank_spine(GUIDES[j][0]) + GUIDES[j][1] * X
        p0 = REEL + X * .058 if i == 0 else neighbor(i - 1)
        p1 = center + (center - p0) if i == len(GUIDES) - 1 else neighbor(i + 1)
        tangent = ((center - p0).normalized() + (p1 - center).normalized()).normalized()
        u = Y.cross(tangent).normalized()
        thick = max(.0021, outer * .13)
        w = flex(z)
        section = [
            (-thick*.76, inner, "Deep ink"), (-thick*.99, inner + (outer-inner)*.42, "Old brass"),
            (-thick*.68, outer*.95, "Brass"), (-thick*.32, outer, "Bright brass"),
            (thick*.37, outer, "Brass"), (thick*.72, outer*.95, "Bright brass"),
            (thick, inner + (outer-inner)*.45, "Old brass"),
            (thick*.74, inner, "Deep ink"),
        ]
        # A toroidal grommet built around empty space. Last row closes to the first.
        rows = [(center + depth*tangent, u, Y, rad, rad, tone, w)
                for depth, rad, tone in section]
        model.loft(key, rows, n=28 if i <= 2 else 22, cap=False, closed=True)
        ring_point = center - u * (outer - thick*.41)
        for sign in (-1, 1) if i != len(GUIDES) - 1 else (-1,):
            spread = max(.021, outer * 1.22)
            toe = z + sign * spread
            radius = interp(BLANK, toe)
            base = blank_spine(toe) + blank_u(toe) * (radius - .001)
            k = base.lerp(ring_point, .46) + Z * sign * spread*.17
            s = ring_point - u * thick*.88 + Z * sign * thick*.23
            width = max(.003, min(.010, outer*.22))
            wb = flex(toe)
            model.tube(key + " feet", [base, base.lerp(k, .22), k, s, ring_point],
                       [width*.69, width, width*.82, width*.56, width*.53],
                       ["Deep glass", "Old brass", "Brass", "Bright brass", "Brass"],
                       [wb, mix_weights(wb, w, .22), mix_weights(wb, w, .55), w, w], n=10)
            zlathe(model, key + " wraps", [
                (toe-.012, radius-.001, "Deep glass"),
                (toe-.008, radius+.0024, "Deep glass"),
                (toe+.004, radius+.0024, "Tideglass"),
                (toe+.007, radius+.0021, "Brass"),
                (toe+.010, radius-.001, "Graphite"),
            ], position=blank_spine, frame=blank_u, skin=flex, n=BLANK_SIDES)
        model.parts[key + " probe"] = (center, inner, tangent, u, w)


def asset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = "Tideglass • standalone rod"
    coll = bpy.data.collections.new("01 • Tideglass equipment")
    scene.collection.children.link(coll)
    # The original V4 rod armature object has identity relative to its socket.
    # Append the datablock itself to preserve exact rest matrices, roll and parenting.
    with bpy.data.libraries.load(str(ANGLER), link=False) as (_, dst):
        dst.armatures = ["Rod • flex chain"]
    arm, = dst.armatures
    assert list(arm.bones.keys()) == BONES
    socket = bpy.data.objects.new(SOCKET, None)
    socket.empty_display_type = "PLAIN_AXES"
    socket.empty_display_size = .086
    coll.objects.link(socket)
    rig = bpy.data.objects.new(RIG, arm)
    coll.objects.link(rig)
    rig.parent = socket
    rig.show_in_front = True
    rig.display_type = "WIRE"
    model = Model()
    grip(model)
    reel(model)
    shaft(model)
    ob = model.make(rig, coll)
    return socket, rig, ob, model


def pose(rig, angles=(0, 0, 0, 0), turn=0):
    for i, a in enumerate(angles, 1):
        pb = rig.pose.bones[f"flex.{i}"]
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = Quaternion((0, 0, 1), radians(a))
    crank = rig.pose.bones["crank"]
    crank.rotation_mode = "QUATERNION"
    crank.rotation_quaternion = Quaternion((0, 1, 0), radians(turn))
    bpy.context.view_layer.update()


BEND = (11, 17, 21, 26)


def evaluated(ob):
    bpy.context.view_layer.update()
    result = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return [result.matrix_world @ v.co for v in result.data.vertices]


def bound(points):
    return [[f(p[i] for p in points) for i in range(3)] for f in (min, max)]


def check_source(socket, rig, ob, model):
    bpy.context.view_layer.update()
    for obj in (socket, rig, ob):
        assert obj.matrix_world == Matrix.Identity(4), obj.name
    norm = max(abs(sum(g.weight for g in v.groups) - 1) for v in ob.data.vertices)
    assert norm < 1e-6 and min(len(v.groups) for v in ob.data.vertices) > 0
    rest = evaluated(ob)
    lo, hi = bound(rest)
    assert abs(hi[2] - lo[2] - 3.54) < .012 and lo[1] > -.22 and hi[0] < .32
    pose(rig, BEND)
    bent = evaluated(ob)
    tip = max(range(len(rest)), key=lambda i: rest[i].z)
    assert (bent[tip] - rest[tip]).length > .9
    stationary = {i for i, w in enumerate(model.weights) if w == rigid("grip")}
    assert max((bent[i] - rest[i]).length for i in stationary) < 1e-6
    guide_checks = []
    for j in range(len(GUIDES)):
        key = f"guide {j + 1}"
        indices = model.parts[key]
        center, inner, tangent, u, weights = model.parts[key + " probe"]
        # Compare corresponding diameters to test that raised rings don't distort in the blend.
        a, b = indices[0], indices[(28 if j <= 2 else 22)//2]
        bore = (bent[b] - bent[a]).length
        assert abs(bore - 2 * inner) < .002, (key, bore)
        # Test clearance for an actual strand down the bore, against the re-evaluated whole mesh.
        go = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
        mid = (bent[a] + bent[b]) / 2
        stress_dir = sum((rig.pose.bones[n].matrix.to_3x3()
                         @ rig.data.bones[n].matrix_local.to_3x3().inverted()
                         @ tangent * w for n, w in weights.items()), Vector()).normalized()
        assert not go.ray_cast(mid - stress_dir*.009, stress_dir, distance=.030)[0], key
        # First vertex of each foot remains within the swept blank radius when flexed.
        feet = model.parts[key + " feet"]
        max_foot_offset = 0
        for k in range(0, len(feet), 50):
            center_bent = sum((bent[ii] for ii in feet[k:k+10]), Vector()) / 10
            center_rest = sum((rest[ii] for ii in feet[k:k+10]), Vector()) / 10
            z = center_rest.z
            n = min(range(len(model.parts["tapered blank"])//BLANK_SIDES),
                    key=lambda q: abs(rest[model.parts["tapered blank"][q*BLANK_SIDES]].z - z))
            # The evaluated cross-section uses neighbouring sampled rows to estimate its axis.
            axis_ids = model.parts["tapered blank"]
            ctr = lambda q: sum((bent[ii] for ii in
                                 axis_ids[q*BLANK_SIDES:(q+1)*BLANK_SIDES]), Vector()) / BLANK_SIDES
            c = ctr(n)
            t = (ctr(min(n+1, len(axis_ids)//BLANK_SIDES-1)) - ctr(max(n-1, 0))).normalized()
            offset = (center_bent-c - t*(center_bent-c).dot(t)).length
            max_foot_offset = max(max_foot_offset, offset)
            assert offset < interp(BLANK, z) + .003, (key, offset)
        guide_checks.append((round(bore, 4), round(max_foot_offset, 4)))
    pose(rig, turn=90)
    wound = evaluated(ob)
    winding = set(model.parts["winding handle"])
    assert all(model.weights[i] == rigid("crank") for i in winding)
    assert max((wound[i] - rest[i]).length for i in winding) > .11
    assert max((wound[i] - rest[i]).length for i in range(len(rest)) if i not in winding) < 1e-6
    # Full winding sweep: rotating points all stay beyond the nonbearing outer face.
    assert all(rest[i].y <= -.117 for i in winding)
    pose(rig)
    print("SOURCE VALIDATION", json.dumps({
        "bounds_min_max_xyz": bound(rest), "max_weight_sum_error": norm,
        "vertices": len(rest), "triangles": sum(len(p.vertices)-2 for p in ob.data.polygons),
        "flex_tip_displacement": (bent[tip] - rest[tip]).length,
        "bent_guide_bore_diameter_and_max_foot_radial_offset": guide_checks,
        "crank_90deg_max_displacement": max((wound[i] - rest[i]).length for i in winding),
    }))


def export_glb(asset_objects):
    bpy.ops.object.select_all(action="DESELECT")
    for ob in asset_objects:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = asset_objects[-1]
    EXPORT.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=str(EXPORT), export_format="GLB", use_selection=True,
                             export_animations=False, export_def_bones=True, export_yup=True)


def check_export(rig, ob):
    blob = EXPORT.read_bytes()
    assert blob[:4] == b"glTF" and blob[16:20] == b"JSON"
    n, = struct.unpack_from("<I", blob, 12)
    gltf = json.loads(blob[20:20+n])
    assert len(gltf["skins"]) == len(gltf["meshes"]) == 1
    nodes = gltf["nodes"]
    assert {n["name"] for n in nodes} == {SOCKET, RIG, MESH, *BONES}, nodes
    s = next(n for n in nodes if n["name"] == SOCKET)
    assert not ({"translation", "rotation", "scale", "matrix"} & s.keys()), s
    assert {nodes[i]["name"] for i in gltf["skins"][0]["joints"]} == set(BONES)
    assert not any(k in gltf for k in ("animations", "cameras", "extensionsRequired", "images"))
    # Blender round-trip in a throwaway scene verifies both skin data and pose interpretation.
    ref_points = evaluated(ob)
    pose(rig, BEND, 90)
    ref_posed = evaluated(ob)
    pose(rig)
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(EXPORT), bone_heuristic="BLENDER")
    imports = set(bpy.data.objects) - before
    try:
        # Ignore the importer's generated non-exportable custom bone shape.
        skinned, = [o for o in imports if o.type == "MESH" and
                    any(m.type == "ARMATURE" for m in o.modifiers)]
        assert all(o == skinned or o.type != "MESH" or
                   all(c.name == "glTF_not_exported" for c in o.users_collection) for o in imports)
        arm, = [o for o in imports if o.type == "ARMATURE"]
        imported_socket, = [o for o in imports if o.type == "EMPTY"]
        assert arm.parent == imported_socket and skinned.parent == arm
        assert imported_socket.matrix_world == Matrix.Identity(4)
        assert set(arm.data.bones.keys()) == set(BONES)
        assert all((bn.parent and bn.parent.name) ==
                   (rig.data.bones[bn.name].parent and rig.data.bones[bn.name].parent.name)
                   for bn in arm.data.bones)
        assert all(v.groups for v in skinned.data.vertices)
        norm = max(abs(sum(g.weight for g in v.groups) - 1) for v in skinned.data.vertices)
        assert norm < 2e-5
        from mathutils.kdtree import KDTree
        def match_error(ref, got):
            kd = KDTree(len(ref))
            for i, co in enumerate(ref):
                kd.insert(co, i)
            kd.balance()
            return max(kd.find(co)[2] for co in got)
        rest_error = match_error(ref_points, evaluated(skinned))
        assert rest_error < 2e-5
        # The importer may reorient bone axes; express the authored pose in each new basis.
        pose(rig, BEND, 90)
        for key in BONES:
            orig = rig.data.bones[key].matrix_local.to_3x3()
            reoriented = arm.data.bones[key].matrix_local.to_3x3()
            transport = reoriented.inverted() @ orig
            arm.pose.bones[key].rotation_mode = "QUATERNION"
            arm.pose.bones[key].rotation_quaternion = (
                transport @ rig.pose.bones[key].rotation_quaternion.to_matrix() @ transport.inverted()
            ).to_quaternion()
        pose_error = match_error(ref_posed, evaluated(skinned))
        assert pose_error < 2e-5, pose_error
        print("GLB VALIDATION", json.dumps({
            "nodes": len(nodes), "skins": 1, "joints": len(BONES),
            "primitives": len(gltf["meshes"][0]["primitives"]),
            "reimport_vertices": len(skinned.data.vertices),
            "max_weight_sum_error": norm, "rest_roundtrip_max_distance": rest_error,
            "posed_roundtrip_max_distance": pose_error,
        }))
    finally:
        pose(rig)
        for o in imports:
            bpy.data.objects.remove(o, do_unlink=True)
        bpy.data.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)


class Studio:
    """Camera-space presentation cards live in the source only, never selected for export."""

    def __init__(self):
        self.scene = bpy.context.scene
        self.collection = bpy.data.collections.new("02 • Review studio (not exported)")
        self.scene.collection.children.link(self.collection)
        cam = bpy.data.cameras.new("Review orthographic")
        cam.type = "ORTHO"
        self.camera = self.link(bpy.data.objects.new("Review camera", cam))
        self.scene.camera = self.camera
        self.page = []
        self.inks = {key: material("Studio • " + key, hexcode, flat=True) for key, hexcode in {
            "paper": "F2EADC", "ink": "173D43", "caption": "4B6F71", "rule": "BCC8BC",
            "stamp": "AC7945", "motif": "DDE0D2", "band": "E4E4D6",
        }.items()}
        self.fonts = {}
        for name, file in (("label", "DejaVuSans.ttf"), ("title", "DejaVuSans-Bold.ttf")):
            path = Path("/usr/share/fonts/truetype/dejavu") / file
            self.fonts[name] = bpy.data.fonts.load(str(path)) if path.exists() else bpy.data.fonts[0]
            if path.exists():
                self.fonts[name].pack()
        self.scene.render.engine = "CYCLES"
        self.scene.cycles.samples = 24
        self.scene.cycles.use_denoising = True
        self.scene.render.image_settings.file_format = "PNG"
        self.scene.render.image_settings.color_mode = "RGB"
        self.scene.view_settings.view_transform = "Standard"
        self.scene.world = bpy.data.worlds.new("Soft coastal ambient")
        self.scene.world.use_nodes = True
        self.scene.world.node_tree.nodes["Background"].inputs[0].default_value = (.51, .64, .67, 1)
        self.scene.world.node_tree.nodes["Background"].inputs[1].default_value = .23
        self.lamps = []
        for name, energy, size, color in [
            ("Warm key", 480, 3.0, (1., .88, .71)),
            ("Cool fill", 145, 3.3, (.75, .88, 1.)),
            ("Soft edge", 280, 2.4, (.86, .99, 1.)),
        ]:
            data = bpy.data.lights.new(name, "AREA")
            data.energy, data.shape, data.size, data.color = energy, "DISK", size, color
            self.lamps.append(self.link(bpy.data.objects.new(name, data)))

    def link(self, ob):
        self.collection.objects.link(ob)
        return ob

    def shoot(self, target, direction, width, dims, roll=0, light_target=None):
        self.scene.render.resolution_x, self.scene.render.resolution_y = dims
        self.scene.render.resolution_percentage = 100
        self.width = width
        self.height = width * dims[1] / dims[0]
        self.camera.data.ortho_scale = width
        self.camera.location = Vector(target) + Vector(direction).normalized() * 8.
        self.camera.rotation_euler = (
            (-Vector(direction)).to_track_quat("-Z", "Y") @ Quaternion(Z, radians(roll))
        ).to_euler()
        center = Vector(light_target if light_target is not None else target)
        # Move the same lighting rig to each side so the matched cards stay comparable.
        camera_frame = (-Vector(direction)).to_track_quat("-Z", "Y")
        for lamp, offset in zip(self.lamps, ((-2.2, 2.7, 2.85), (2.5, .52, 2.1), (1.6, 2.2, -2.2))):
            lamp.location = center + camera_frame @ Vector(offset)
            lamp.rotation_euler = (center - lamp.location).to_track_quat("-Z", "Y").to_euler()
        orients = self.camera.rotation_euler.to_quaternion()
        for scr in bpy.data.screens:
            for area in scr.areas:
                if area.type == "VIEW_3D":
                    area.spaces.active.region_3d.view_rotation = orients
                    area.spaces.active.region_3d.view_location = target
                    area.spaces.active.region_3d.view_distance = width
                    area.spaces.active.region_3d.view_perspective = "ORTHO"
                    area.spaces.active.shading.type = "MATERIAL"

    def clear(self):
        for o in self.page:
            data = o.data
            bpy.data.objects.remove(o, do_unlink=True)
            (bpy.data.curves if isinstance(data, bpy.types.Curve) else bpy.data.meshes).remove(data)
        self.page.clear()

    def graphic(self, ob, ink):
        self.link(ob)
        self.page.append(ob)
        ob.parent = self.camera
        ob.visible_shadow = False
        ob.visible_diffuse = False
        ob.visible_glossy = False
        ob.visible_transmission = False
        ob.data.materials.append(self.inks[ink])
        ob.hide_set(True)

    def text(self, text, x, y, size, ink="ink", bold=False, right=False):
        curve = bpy.data.curves.new(text, "FONT")
        curve.body = text
        curve.font = self.fonts["title" if bold else "label"]
        curve.size = self.width * size
        curve.align_x = "RIGHT" if right else "LEFT"
        ob = bpy.data.objects.new(text, curve)
        self.graphic(ob, ink)
        ob.location = ((x - .5) * self.width, (.5 - y) * self.height, -1.2)

    def lines(self, name, paths, ink="rule", stroke=.0011, depth=-12.):
        verts, faces = [], []
        for path in paths:
            xy = [Vector(((x - .5)*self.width, (.5 - y)*self.height)) for x, y in path]
            for a, b in zip(xy, xy[1:]):
                t = (b-a).normalized()
                d = Vector((-t.y, t.x)) * self.width * stroke*.5
                ids = len(verts)
                verts.extend((*v, depth) for v in (a-d, b-d, b+d, a+d))
                faces.append([ids+j for j in range(4)])
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(verts, [], faces)
        self.graphic(bpy.data.objects.new(name, mesh), ink)

    def fill(self, name, x0, y0, x1, y1, ink, depth):
        v = [((x - .5) * self.width, (.5 - y) * self.height, depth)
             for x, y in ((x0, y1), (x1, y1), (x1, y0), (x0, y0))]
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(v, [], [[0, 1, 2, 3]])
        self.graphic(bpy.data.objects.new(name, mesh), ink)

    def layout(self, panel, unit_label):
        self.fill("Paper", -.01, -.01, 1.01, 1.01, "paper", -15.)
        self.lines("Card rules", [[(.041, .083), (.959, .083)], [(.041, .921), (.959, .921)]],
                   depth=-2.)
        self.text("GUNFISHING    /    FIELD EQUIPMENT", .041, .065, .012, "caption", True)
        self.text(panel, .959, .065, .012, "caption", True, right=True)
        self.text("TIDEGLASS SERIES     •     LIGHT TACKLE", .041, .951, .011, "caption")
        self.text(unit_label, .959, .951, .011, "caption", right=True)

    def circles(self, x, y, radii):
        paths = [[(x+r*cos(a*pi/96), y+r*self.width/self.height*sin(a*pi/96))
                  for a in range(193)] for r in radii]
        self.lines("Tide-chart arcs", paths, "motif", .0018)

    def render(self, suffix):
        REVIEW.mkdir(parents=True, exist_ok=True)
        self.scene.render.filepath = str(REVIEW / f"rod-{suffix}.png")
        bpy.ops.render.render(write_still=True)

    def hero(self):
        self.shoot((-.10, 0, 1.49), (.47, -1, .52), 3.90, (1600, 1040), roll=56)
        self.layout("01    /    PROFILE", "3.55 U    /    BUTT TO TIP")
        self.circles(.74, .30, (.102, .146, .190))
        self.text("Tideglass", .060, .240, .075, bold=True)
        self.text("Coastal casting rod", .063, .293, .025, "caption")
        self.lines("Title key", [[(.063, .320), (.221, .320)]], "stamp", .002, -1.4)
        self.text("CORK  /  GRAPHITE  /  SEA GLASS", .063, .360, .012, "caption", bold=True)
        self.text("Progressive flex blank", .949, .825, .015, "ink", bold=True, right=True)
        self.text("Seven open line guides", .949, .856, .013, "caption", right=True)

    def close_up(self, back=False):
        self.clear()
        self.shoot((.12, 0, .17), ((-.37, 1, .45) if back else (.42, -1, .33)),
                   .69, (1220, 950), roll=(7 if back else -8), light_target=(.11, 0, .17))
        self.layout("03    /    REVERSE" if back else "02    /    CRANK SIDE",
                    "BOTH REEL VIEWS SHOWN AT MATCHED SCALE")
        self.circles(.56, .47, (.215, .243))
        if back:
            self.text("Tide dial", .060, .181, .046, bold=True)
            self.text("Sun and wave inlay", .062, .222, .016, "caption")
        else:
            self.text("Winding side", .954, .178, .042, bold=True, right=True)
            self.text("Single raised crank knob", .952, .217, .016, "caption", right=True)
        self.render("reel-back" if back else "reel-front")

    def flex(self, socket, rig, body):
        self.clear()
        # Two co-planar copies, same orthographic scale, no perspective distortion.
        clone = rig.copy()
        clone.data = rig.data.copy()
        self.link(clone)
        clone.parent = None
        ob = body.copy()
        self.link(ob)
        ob.parent = clone
        ob.modifiers[0].object = clone
        socket.location.x = -1.67
        clone.location.x = 1.82
        pose(clone, BEND)
        self.shoot((-.24, 0, 1.48), (.12, -1, .075), 5.15, (1460, 1260))
        self.layout("04    /    DEFORMATION", "MATCHED SCALE     /     STRESS STUDY")
        self.text("Rest", .255, .861, .036, bold=True)
        self.text("Deep-flex stress pose", .562, .861, .036, bold=True)
        self.text("Neutral flex chain", .255, .889, .013, "caption")
        self.text("11°  /  17°  /  21°  /  26°", .562, .889, .013, "caption")
        self.lines("Comparison guide grid", [[(.095, y), (.906, y)] for y in (.246, .408, .570, .733)],
                   "motif", .001)
        self.render("flex-comparison")
        socket.location.x = 0.
        bpy.data.objects.remove(ob, do_unlink=True)
        bpy.data.objects.remove(clone, do_unlink=True)


def main():
    socket, rig, ob, model = asset()
    check_source(socket, rig, ob, model)
    export_glb((socket, rig, ob))
    check_export(rig, ob)
    print("STANDALONE READY:", EXPORT, flush=True)
    studio = Studio()
    studio.hero()
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(SOURCE), compress=True)
    if "--no-review" not in sys.argv:
        studio.render("hero")
        studio.close_up()
        studio.close_up(back=True)
        studio.flex(socket, rig, ob)


if __name__ == "__main__":
    main()
