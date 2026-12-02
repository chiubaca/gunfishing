"""Build a motion-only candidate from the frozen Minnow fit-v4 scene.

From repo root: blender -b --factory-startup -t 6 --python-exit-code 1 \
    --python assets/characters/angler-minnow-fishing/source/rough-v1/build_rough.py
"""
import hashlib
import json
import math
from pathlib import Path

import bpy
from mathutils import Matrix, Quaternion as Q, Vector as V

HERE = Path(__file__).resolve().parent
ASSET = HERE.parents[1]
FIT = ASSET.parents[1] / "props/minnow-rod/source/fit-v4/minnow-fit-v4.blend"
OUTPUT = HERE / "angler-minnow-rough-v1.blend"
REVIEW = ASSET / "review/rough-v1"
PREVIEW = ASSET / "preview/rough-v1"
SCENE = "02 | Minnow rough motion"
RIG = "Angler | skeleton"
OFFSET = "Minnow | fit-v3 attachment offset"
CAST, REEL, PULL = (1, 61), (81, 225), (245, 303)
FPS, RELEASE, TURN = 24, 31, 36
X, Y, Z = (V(axis) for axis in ((1, 0, 0), (0, 1, 0), (0, 0, 1)))
AXLE = V((.270, 0, .319))
KNOB = V((.351, .245, .505))
FOOT_STANCE = {"R": V((-.038,.172,0)), "L": V((.047,-.235,0))}
CONTROLS = ("Crank phase", "Knob free spin", "Blank load", "Local lure visible",
            "Lure qW", "Lure qX", "Lure qY", "Lure qZ")
OBLIQUE = "Rough | full figure oblique"
CAST_CAM = "Rough | throwing side"
PULL_CAM = "Rough | brace side"
PAD_CAM = "Rough | fixed pad-side relative to reel"


def rot(axis, degrees):
    return Q(axis, math.radians(degrees))


def mtx(q, t):
    m = q.to_matrix().to_4x4()
    m.translation = t
    return m


def mix(a, b, u):
    return a * (1 - u) + b * u


def smooth(u):
    u = max(0, min(1, u))
    return u*u*(3 - 2*u)


def beat(keys, f):
    """Cubic timing between authored beats, with zero tangent at holds."""
    for (a, u), (b, v) in zip(keys, keys[1:]):
        if f <= b:
            return mix(u, v, smooth((f-a)/(b-a)))
    return keys[-1][1]


def arc(keys, f):
    """Time-parametric Hermite for continuous travelling poses.

    Key tuples: (frame, value, incoming/outgoing tangent as units/frame).
    Separate axis curves keep the overshoot on purpose and the contact beats exact.
    """
    for (a, p, u), (b, q, v) in zip(keys, keys[1:]):
        if f <= b:
            d = b-a
            t = max(0, (f-a)/d)
            return ((2*t**3-3*t*t+1)*p + (t**3-2*t*t+t)*d*u
                    + (-2*t**3+3*t*t)*q + (t**3-t*t)*d*v)
    return keys[-1][1]


def surface(obj, space=None):
    deps = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(deps)
    mat = ev.matrix_world if space is None else space @ ev.matrix_world
    m = ev.to_mesh()
    m.calc_loop_triangles()
    data = [mat @ v.co for v in m.vertices], [tuple(t.vertices) for t in m.loop_triangles]
    ev.to_mesh_clear()
    return data


def world(obj):
    return obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world.copy()


def selected_scene(name):
    scene = bpy.data.scenes[name]
    bpy.context.window.scene = scene
    scene.frame_set(scene.frame_start)
    bpy.context.view_layer.update()
    return scene


class Pose:
    """Offline two-link solving, writing only named angles and hip translation.

    The original 30-bone rest rig, modifier links, weights and hand shape keys
    are never edited. Target tables below generate editable quaternion curves.
    """
    def __init__(self, rig, rod, lure):
        self.bones = rig.pose.bones
        self.fit = {b.name: b.matrix.copy() for b in self.bones}
        self.B = {b.name: b.matrix_basis.copy() for b in self.bones}
        self.rest = {b.name: b.bone.matrix_local.copy() for b in self.bones}
        self.parent = {b.name: b.parent.name if b.parent else None for b in self.bones}
        self.local = {n: self.rest[p].inverted() @ self.rest[n] if p else self.rest[n]
                      for n, p in self.parent.items()}
        self.attach = self.fit["hand.R"].inverted() @ world(rod)
        self.rod0 = world(rod)
        self.lure0 = lure.matrix_basis.to_quaternion()
        self.max_clamp = {}
        self.max_right_correction = {}
        sole = surface(bpy.data.objects["Sole • moulded arch notch .R"])[0]
        bottom = min(v.z for v in sole)
        # World toe line on the outsole contact patch, not the larger
        # projection of the raised toe cap at the static fit.
        self.cast_toe = min((v for v in sole if v.z < bottom+.0002),key=lambda v:v.y)+FOOT_STANCE["R"]

    def inherited(self, n):
        p = self.parent[n]
        return (self.M[p] @ self.local[n]) if p else self.local[n]

    def fk(self, n, basis=None):
        if basis is not None:
            self.basis[n] = basis
        self.M[n] = self.inherited(n) @ self.basis[n]
        return self.M[n]

    def global_transform(self, n, q, p=None):
        parent = self.inherited(n)
        return self.fk(n, parent.inverted() @ mtx(q, parent.translation if p is None else p))

    def chain(self, names, target, pole, anchor, twist=0):
        u, f, h = names
        shoulder = self.inherited(u).translation
        along = (target.translation - shoulder)
        aim = along.normalized()
        a, b = self.bones[u].length, self.bones[f].length
        d = min(a+b-.003, max(abs(a-b)+.003, along.length))
        clipped = abs(along.length-d)
        old = self.max_clamp.get((self.clip, h), (0, self.time))
        if clipped > old[0]:
            self.max_clamp[(self.clip,h)] = clipped, self.time
        bend = (pole - aim * pole.dot(aim)).normalized()
        x = (a*a + d*d - b*b) / (2*d)
        elbow = shoulder + aim*x + bend*math.sqrt(a*a-x*x)
        wrist = shoulder + d*aim
        q1 = (anchor @ self.fit[u].to_quaternion()).normalized()
        q2 = (anchor @ self.fit[f].to_quaternion()).normalized()
        v1, v2 = (elbow-shoulder).normalized(), (wrist-elbow).normalized()
        self.global_transform(u, (q1 @ Y).rotation_difference(v1) @ q1)
        q2 = (q2 @ Y).rotation_difference(v2) @ q2
        self.global_transform(f, rot(v2, twist) @ q2)
        return self.global_transform(h, target.to_quaternion())

    def arm(self, side, target, pole, anchor, roll=0):
        return self.chain(tuple(f"{n}.{side}" for n in ("upper_arm","forearm","hand")),
                          target, pole, anchor, roll)

    def supported_right(self, wrist, hand_q, anchor, left_delta=None):
        """Keep the fitted right cuff relationship through grip-driven poses.

        The desired wrist drives the shoulder-to-elbow direction, not a
        translation of either bone. Preserve the forearm's fitted transform
        relative to the hand so the cuff doesn't scrape the cork.
        """
        u,f,h = ("upper_arm.R","forearm.R","hand.R")
        qf = hand_q @ self.fit[h].to_quaternion().inverted() @ self.fit[f].to_quaternion()
        df = (qf @ Y) * self.bones[f].length
        s = self.inherited(u).translation
        aim = (wrist-df-s).normalized()
        if left_delta is not None:
            # The right elbow lives on a sphere; the left shoulder reach cuts
            # a cap from it. Redirect toward that cap without breaking either
            # grip or lengthening the arms.
            a = self.bones[u].length
            left_reach = sum(self.bones[n+".L"].length for n in ("upper_arm","forearm"))-.055
            shift = self.inherited("upper_arm.L").translation-s-df-left_delta
            center = shift.normalized()
            coscap = (a*a+shift.length_squared-left_reach**2)/(2*a*shift.length)
            cap = math.acos(max(-.9999,min(.9999,coscap)))
            angle = center.angle(aim)
            transition = math.radians(7)
            if angle > cap-transition and angle > 1e-5:
                ucap = min(1.,(angle-cap+transition)/(2*transition))
                bound = cap-transition+2*transition*(ucap-ucap**2/2)
                aim = center.slerp(aim,max(0.,bound)/angle)
        qu = anchor @ self.fit[u].to_quaternion()
        self.global_transform(u,(qu@Y).rotation_difference(aim)@qu)
        self.global_transform(f,qf)
        self.global_transform(h,hand_q)
        actual = self.M[h].translation
        offset = (actual-wrist).length
        old = self.max_right_correction.get(self.clip,(0,self.time))
        if offset > old[0]:
            self.max_right_correction[self.clip] = offset,self.time

    def base_pole(self, u, f, h):
        a, b, c = (self.fit[n].translation for n in (u,f,h))
        d = (c-a).normalized()
        return (b-a)-d*(b-a).dot(d)

    def ready_reel_left(self, rod, phase, roll):
        q = Q(Y, roll)
        p = AXLE + Q(Y, phase) @ (KNOB-AXLE)
        return rod @ mtx(q,p-q@KNOB) @ self.rod0.inverted() @ self.fit["hand.L"]

    def pose(self, clip, t):
        self.clip, self.time = clip, t
        self.basis = self.B.copy()
        self.M = {}
        phase = roll = flex = 0.
        proxy = 0.
        hip = V((0, -.021, -.102))
        hip_x = hip_z = rib_x = rib_z = head_x = head_z = heel = 0.
        if clip == "Reel":
            a = math.tau*(t-1)/TURN
            phase = a + .10*math.sin(a)
            roll = math.radians(30*math.sin(a)-8*math.sin(2*a))
            hip += V((.019*math.sin(a), -.029*math.sin(a), -.016*(1-math.cos(a))))
            rib_x, rib_z = 2.4*math.sin(a), 2.9*math.sin(a)
            head_x, head_z = -1.5*math.sin(a), -1.8*math.sin(a)
            flex = .085*(1-math.cos(a)) + .026*math.sin(a)
        elif clip == "Cast":
            hip += beat([(1,V((0,0,0))), (8,V((-.045,-.010,-.09))),
                         (23,V((-.135,.155,-.033))), (25,V((-.10,.112,-.035))),
                         (34,V((.135,-.255,-.105))), (41,V((.122,-.230,-.135))),
                         (53,V((.015,-.028,-.035))), (61,V((0,0,0)))], t)
            hip_x = arc([(1,0,0),(9,7,0),(23,-8,0),(31,9,2.6),(36,17,0),(46,8,-1),(61,0,0)],t)
            hip_z = arc([(1,0,0),(11,-9,0),(23,-26,0),(31,-3,4.2),(36,14,0),(61,0,0)],t)
            rib_x = arc([(1,0,0),(10,3,0),(23,-12,0),(31,15,2.8),(36,20,0),(61,0,0)],t)
            rib_z = arc([(1,0,0),(12,-10,0),(23,-21,0),(31,4,3.7),(36,17,0),(61,0,0)],t)
            head_x, head_z = -rib_x*.54, -rib_z*.70-hip_z*.33
            heel = beat([(1,0),(24,0),(28,5),(36,18),(41,13),(56,0)],t)
            proxy = float(t < RELEASE)
            flex = arc([(1,0,0),(10,0,0),(23,.46,0),(28,-.52,-.17),(31,-.15,.23),
                        (34,.79,0),(40,-.24,0),(46,.14,0),(55,0,0),(61,0,0)],t)
        else:
            hip += beat([(1,V((0,0,0))), (9,V((.035,-.085,-.065))),
                         (18,V((-.116,.230,-.225))), (24,V((-.10,.219,-.198))),
                         (36,V((-.086,.205,-.206))), (48,V((-.02,.08,-.085))),
                         (59,V((0,0,0)))],t)
            hip_x = beat([(1,0),(9,7),(18,-17),(25,-12),(36,-13),(59,0)],t)
            hip_z = beat([(1,0),(10,4),(19,-12),(37,-10),(59,0)],t)
            rib_x = arc([(1,0,0),(9,6,0),(17,-14,-1),(20,-14,0),(30,-8,0),(37,-9,0),(59,0,0)],t)
            rib_z = beat([(1,0),(10,5),(19,-12),(37,-9),(59,0)],t)
            head_x, head_z = -.44*rib_x, -.65*rib_z
            flex = arc([(1,0,0),(8,.35,.04),(11,.48,.12),(17,1.36,0),(22,1.08,0),
                        (30,1.19,0),(36,1.08,-.01),(43,.48,-.065),(52,.08,-.016),(59,0,0)],t)

        self.fk("root")
        self.global_transform("hips",rot(Z,hip_z) @ rot(X,hip_x) @ self.fit["hips"].to_quaternion(),
                              self.fit["hips"].translation+hip)
        for n, fraction in (("spine",.56),("chest",.44)):
            base = self.inherited(n) @ self.B[n]
            self.global_transform(n,rot(Z,rib_z*fraction) @ rot(X,rib_x*fraction) @ base.to_quaternion())
        self.fk("neck")
        self.global_transform("head", rot(Z,head_z) @ rot(X,head_x) @
                              (self.inherited("head") @ self.B["head"]).to_quaternion())
        for s in "RL":
            self.fk("clavicle."+s)
            # Keep sole in world space. A right toe anchor permits a cast heel rise;
            # Reel and Pull have no foot movement once the stance is established.
            base = self.fit["foot."+s]
            foot = base.translation + FOOT_STANCE[s]
            if s == "R":
                offset = foot - self.cast_toe
                foot += rot(X,heel) @ offset - offset
            q = rot(X,heel if s == "R" else 0) @ base.to_quaternion()
            self.chain(tuple(f"{n}.{s}" for n in ("thigh","shin","foot")), mtx(q,foot),
                       V((-.16 if s == "R" else .18, -.95, .03)), Q())

        chest = self.M["chest"] @ self.fit["chest"].inverted()
        anchor = chest.to_quaternion()
        rp = (chest @ self.fit["hand.R"]).translation
        rb = (chest @ self.rod0).to_quaternion()
        support = None
        if clip == "Reel":
            # Maintain the fitted right forearm/gauntlet relationship exactly.
            for n in ("upper_arm.R","forearm.R","hand.R"):
                self.fk(n)
        else:
            if clip == "Cast":
                # Offset is in the chest frame so the early wind-up travels with
                # the shoulders; tip aim is world-relative for a clear overhead arc.
                rp += anchor @ arc([(1,V((0,0,0)),V((0,0,0))),
                    (9,V((-.035,.025,-.09)),V((0,0,0))),
                    (23,V((-.34,.42,.61)),V((0,0,0))),
                    (27,V((-.15,.25,.58)),V((.04,-.084,-.025))),
                    (32,V((.037,-.076,.30)),V((.021,-.035,-.063))),
                    (36,V((.068,-.108,.055)),V((0,0,-.035))),
                    (44,V((.052,-.047,-.13)),V((0,0,0))),
                    (61,V((0,0,0)),V((0,0,0)))],t)
                yaw = arc([(1,0,0),(9,5,0),(23,113,0),(26,87,-14),(31,-17,-10),
                           (37,-38,0),(46,-32,1.8),(61,0,0)],t)
                pitch = arc([(1,0,0),(9,-11,0),(23,29,0),(26,47,0),(31,8,-11),
                             (37,-34,0),(44,-24,1.4),(61,0,0)],t)
                twist = beat([(1,0),(10,-5),(23,-22),(27,-26),(36,17),(46,5),(61,0)],t)
                # Azimuth and elevation stay independent so the rod really travels over top,
                # rather than yawing around the head in a level arc.
                follow = beat([(1,0),(9,1),(49,1),(61,0)],t)
                axis = rb @ Z
                base_az = mix(math.atan2(axis.y,axis.x),math.radians(-39),follow)
                base_el = mix(math.asin(axis.z),math.radians(36),follow)
                az, el = base_az+math.radians(yaw),base_el+math.radians(pitch)
                aim = V((math.cos(az)*math.cos(el),math.sin(az)*math.cos(el),math.sin(el)))
                rb = rot(aim,twist) @ axis.rotation_difference(aim) @ rb
            else:
                rp += anchor @ beat([(1,V((0,0,0))),(9,V((.19,.04,-.15))),
                      (18,V((.31,.17,.16))),(26,V((.28,.18,.15))),
                      (36,V((.27,.17,.14))),(51,V((.087,.036,.031))),
                      (59,V((0,0,0)))],t)
                el = arc([(1,35,0),(10,14,0),(18,56,2.0),(21,58,0),(36,49,0),(59,35,0)],t)
                az = beat([(1,-35),(8,-51),(19,-62),(39,-54),(59,-35)],t)
                follow = beat([(1,0),(7,1),(48,1),(59,0)],t)
                axis = rb @ Z
                el = mix(math.asin(axis.z),math.radians(el),follow)
                az = mix(math.atan2(axis.y,axis.x),math.radians(az),follow)
                aim = V((math.cos(az)*math.cos(el),math.sin(az)*math.cos(el),math.sin(el)))
                rb = rot(aim,-22*follow) @ axis.rotation_difference(aim) @ rb
                blend = beat([(1,0),(3,0),(11,1),(43,1),(59,0)],t)
                # Pad geometry was screened in V4 rod space; place the
                # contact ahead of the bail on the flexed proximal blank.
                q = rot(Z,-4) @ rot(X,16) @ rot(Z,175) @ rot(X,-45) @ Y.rotation_difference(-Z)
                target = V((.012,-.009,.745))
                dx,dz = flex_amount(target.z)
                target += V((flex*dx,0,-abs(flex)*dz))
                support = mtx(q,target-q@KNOB) @ self.rod0.inverted() @ self.fit["hand.L"]
            handq = rb @ self.attach.to_quaternion().inverted()
            left_delta = None
            if support is not None:
                pin = self.rod0.inverted() @ self.fit["hand.L"]
                local_arc = V((0,.070*math.sin(math.pi*blend),0))
                rel = self.attach @ mtx(Q(),pin.translation.lerp(support.translation,blend)+local_arc)
                left_delta = handq @ rel.translation
            self.supported_right(rp,handq,anchor,left_delta)

        rod = self.M["hand.R"] @ self.attach
        left = self.ready_reel_left(rod,phase,roll)
        lpole = self.base_pole("upper_arm.L","forearm.L","hand.L")
        if clip == "Reel":
            aim = (left.translation-self.inherited("upper_arm.L").translation).normalized()
            turn = -41*(.5-.5*math.cos(phase))-11*math.sin(phase)
            self.arm("L",left,rot(aim,turn)@(anchor@lpole),anchor,8*math.sin(phase))
        else:
            # Free arm on the cast, a separate under-foregrip support on
            # Pull. Blend away from the winding pinch rather than dragging it.
            if clip == "Cast":
                blend = beat([(1,0),(4,0),(12,1),(45,1),(53,.4),(61,0)],t)
                lp = chest @ arc([(1,V((.37,-.57,2.45)),V((0,0,0))),
                      (12,V((.53,-.49,2.25)),V((0,0,0))),
                      (17,V((.48,-.64,2.34)),V((0,0,0))),
                      (24,V((.68,-.51,2.45)),V((0,0,0))),
                      (33,V((.67,-.42,2.27)),V((0,.01,-.023))),
                      (38,V((.55,-.35,2.18)),V((-.018,0,0))),
                      (52,V((.34,-.49,2.41)),V((0,0,0)))],t)
                lq = anchor @ rot(Y,-35) @ rot(X,24) @ self.fit["hand.L"].to_quaternion()
            else:
                support = rod @ support
                lp,lq = support.translation,support.to_quaternion()
            # Lift through crank-side space on departure and re-entry rather
            # than cross-fading the pinching glove through the winding knob.
            escape = .26 if clip=="Cast" else .070
            arc_clearance = rod.to_quaternion() @ V((0,escape*math.sin(math.pi*blend),0))
            left = mtx(left.to_quaternion().slerp(lq,blend),left.translation.lerp(lp,blend)+arc_clearance)
            release_twist = 0 if clip=="Cast" else -3*blend
            self.arm("L",left,anchor@(lpole+V((.10,0,-.07))*blend),anchor,release_twist)
            for n in ("digit1","digit2","digit3","digit4","thumb"):
                b = self.B[n+".L"]
                # Relax the pinch/free digits on the cast; on Pull keep a
                # cupped hand with a slightly more open index and thumb.
                if clip == "Cast":
                    free = b.to_quaternion().slerp(Q(), .47 if n=="thumb" else .36)
                else:
                    free = b.to_quaternion().slerp(Q(), .025 if n=="thumb" else .025 if n=="digit1" else .12)
                self.basis[n+".L"] = mtx(b.to_quaternion().slerp(free,blend),b.translation)
        now_down = rod.to_quaternion().inverted() @ -Z
        if clip == "Cast":
            now_down = rot(X,beat([(1,0),(11,-12),(23,34),(30,-47)],t)) @ now_down
        lq = (self.lure0 @ X).rotation_difference(now_down) @ self.lure0
        return (phase,roll-phase,flex,proxy,*lq)


def driver(owner, path, index, rig, names, expression):
    fc = owner.driver_add(path) if index is None else owner.driver_add(path,index)
    d = fc.driver
    d.type = "SCRIPTED"
    for alias, name in names.items():
        v = d.variables.new()
        v.name, v.type = alias, "SINGLE_PROP"
        v.targets[0].id, v.targets[0].data_path = rig, f'["{name}"]'
    d.expression = expression


def new_empty(col, name, parent, loc):
    o = bpy.data.objects.new(name,None)
    col.objects.link(o)
    o.parent, o.location, o.empty_display_size = parent, loc, .075
    return o


def shifted_parent(obj, parent, loc):
    obj.parent = parent
    obj.matrix_parent_inverse = Matrix.Translation(-loc)


def flex_amount(z):
    t = max(0, (z-.61)/(3.312-.61))
    # Sag into the load and slightly shorten the axial projection.
    return .69*t**2.28, .097*t**3.1


def rod_controls(rig, rod, col):
    o = bpy.data.objects
    lever = o["Crank lever.001"]
    knob = o["Single winding knob.001"]
    a = new_empty(col,"Minnow rough | Crank at actual axle",rod,AXLE)
    # Local position under axle, independent bearing roll.
    k = new_empty(col,"Minnow rough | Knob bearing",a,KNOB-AXLE)
    shifted_parent(lever,a,AXLE)
    shifted_parent(knob,k,KNOB)
    driver(a,"rotation_euler",1,rig,{"p":CONTROLS[0]},"p")
    driver(k,"rotation_euler",1,rig,{"p":CONTROLS[1]},"p")

    blank = o["Blank | bowed taper.001"]
    blank.data = blank.data.copy()
    blank.shape_key_add(name="Basis",from_mix=False)
    for sign, name in ((1,"Load"),(-1,"Recoil")):
        key = blank.shape_key_add(name="Rough flex | "+name,from_mix=False)
        key.slider_max = 2
        for point, vertex in zip(key.data,blank.data.vertices):
            p = vertex.co.copy()
            x,z = flex_amount(p.z)
            point.co = p+V((sign*x,0,-z))
        driver(key,"value",None,rig,{"b":CONTROLS[2]},"max(0,b)" if sign>0 else "max(0,-b)")
    # Each guide unit moves together, keeping ring and foot shape. Line
    # splines get the same center displacement at each ring station.
    line = o["Line | spool to tip guide.001"]
    line.data = line.data.copy()
    pnts = line.data.splines[0].points
    for i in range(1,5):
        p = pnts[i].co.xyz
        x,z = flex_amount(p.z)
        g = new_empty(col,f"Minnow rough | Flex guide {i}",rod,p)
        for item in ("saddle","foot","open ring"):
            shifted_parent(o[f"Guide {i} | {item}.001"],g,p)
        b = {"b":CONTROLS[2]}
        driver(g,"location",0,rig,b,f"{p.x!r}+b*{x!r}")
        driver(g,"location",2,rig,b,f"{p.z!r}-abs(b)*{z!r}")
        # Tilt ring around its opening, so the driven line always traverses
        # its exact transformed center. A slight offset at the foot is measured.
        slope = (flex_amount(p.z+.001)[0]-flex_amount(p.z-.001)[0])/.002
        driver(g,"rotation_euler",1,rig,b,f"atan(b*{slope!r})")
        for axis, exp in ((0,f"{p.x!r}+b*{x!r}"),(2,f"{p.z!r}-abs(b)*{z!r}")):
            driver(line.data,f"splines[0].points[{i}].co",axis,rig,b,exp)
    lure = o["Hanging set | tip departure.001"]
    # Tip departure's original local origin equals the last guide center.
    # Preserve the local orientation channels as the editable proxy control.
    p = lure.location.copy()
    x,z = flex_amount(p.z)
    driver(lure,"location",0,rig,b,f"{p.x!r}+b*{x!r}")
    driver(lure,"location",2,rig,b,f"{p.z!r}-abs(b)*{z!r}")
    lure.rotation_mode = "QUATERNION"
    for i,n in enumerate(CONTROLS[4:]):
        driver(lure,"rotation_quaternion",i,rig,{"q":n},"q")
    for item in lure.children:
        for name in ("hide_render","hide_viewport"):
            driver(item,name,None,rig,{"v":CONTROLS[3]},"v < 0.5")


def write_action(rig, solver, name, end):
    action = bpy.data.actions.new(name)
    action.use_fake_user = True
    slot = action.slots.new("OBJECT",rig.name)
    layer = action.layers.new("Rough poses")
    cs = layer.strips.new(type="KEYFRAME").channelbag(slot,ensure=True)
    moving = ("hips","spine","chest","head") + tuple(n+"."+s for s in "RL" for n in
               ("thigh","shin","foot","upper_arm","forearm","hand"))
    moving += tuple(n+".L" for n in ("digit1","digit2","digit3","digit4","thumb"))

    def collect(t):
        props = solver.pose(name,t)
        values = {f'["{n}"]': (x,) for n,x in zip(CONTROLS,props)}
        values['pose.bones["hips"].location'] = tuple(solver.basis["hips"].translation)
        for n in moving:
            values[f'pose.bones["{n}"].rotation_quaternion'] = tuple(solver.basis[n].to_quaternion())
        return values

    periodic = name=="Reel"
    times = [1.+i for i in range(end)]
    poses = [collect(t) for t in times]
    dt = 1e-2
    sides = ([collect(t-dt) for t in times],[collect(t+dt) for t in times]) if periodic else None
    for path in poses[0]:
        if 'rotation_quaternion' in path:
            for a,b in zip(poses,poses[1:]):
                if sum(p*q for p,q in zip(a[path],b[path])) < 0:
                    b[path] = tuple(-x for x in b[path])
        for j in range(len(poses[0][path])):
            vals = [d[path][j] for d in poses]
            # Unchanging channels intentionally keyed: NLA switch/restores
            # the stored static pose rather than inheriting a previous clip.
            fc = cs.fcurves.new(path,index=j)
            fc.keyframe_points.add(end)
            for i,(t,y) in enumerate(zip(times,vals)):
                k = fc.keyframe_points[i]
                k.co = (t,y)
                if path == '["Local lure visible"]':
                    k.interpolation = "CONSTANT"
                    continue
                if periodic:
                    a,b = (p[i][path] for p in sides)
                    if 'rotation_quaternion' in path:
                        center = poses[i][path]
                        a,b = (tuple(-x for x in p) if sum(x*k for x,k in zip(p,center))<0 else p for p in (a,b))
                    slope = (b[j]-a[j])/(2*dt)
                else:
                    slope = (vals[i+1]-vals[i-1])/2 if 0<i<end-1 else 0
                k.interpolation = "BEZIER"
                k.handle_left_type = k.handle_right_type = "FREE"
                k.handle_left,k.handle_right = (t-1/3,y-slope/3),(t+1/3,y+slope/3)
            fc.update()
    return action, slot


def add_nla(rig, solver, scene):
    anim = rig.animation_data_create()
    track = anim.nla_tracks.new()
    track.name = "Rough review | three independent takes"
    for name,(first,last),repeats in (("Cast",CAST,1),("Reel",REEL,4),("Pull",PULL,1)):
        end = TURN+1 if name=="Reel" else last-first+1
        ac, slot = write_action(rig,solver,name,end)
        strip = track.strips.new(name,first,ac)
        strip.action_slot = slot
        strip.frame_start,strip.frame_end = first, first + end - 1
        strip.repeat = repeats
        strip.extrapolation = "NOTHING"
        ac.use_frame_range = True
        ac.frame_start,ac.frame_end = 1,end
        print(f"{name} action 1..{end} NLA {strip.frame_start}..{strip.frame_end}",flush=True)
    scene.timeline_markers.clear()
    for frame,label in ((1,"CAST / ready"),(23,"Cast apex"),(RELEASE,"RELEASE · gameplay owns flight"),
                        (CAST[1],"Ready / line out"),(REEL[0],"REEL / cycle 1"),
                        *((REEL[0]+i*TURN,f"Reel seam {i}") for i in range(1,4)),
                        (REEL[1],"Reel end duplicate"),(PULL[0],"PULL / ready"),
                        (PULL[0]+17,"Hook set / load"),(PULL[1],"Ready / recovered")):
        scene.timeline_markers.new(label,frame=frame)
    print("REACH CLAMP (clip, extremity): BU, action frame:",solver.max_clamp,flush=True)


def camera(col,name,center,direction,width,parent=None):
    c = bpy.data.cameras.new(name)
    o = bpy.data.objects.new(name,c)
    col.objects.link(o)
    o.parent = parent
    d = V(direction).normalized()
    o.location = V(center)+9*d
    o.rotation_euler = d.to_track_quat("Z","Y").to_euler()
    c.type, c.ortho_scale, c.clip_start, c.clip_end = "ORTHO",width,.03,100
    return o


def setup_review(scene,rod,col):
    ob = camera(col,OBLIQUE,(.13,-.68,3.34),(-.65,-1,.16),9.15)
    # Rod-relative (not knob-relative): the knob still traces its actual
    # orbit on screen, and camera avoids the body-side looking down the cuff.
    camera(col,PAD_CAM,(.24,.16,.38),(.38,-.52,.76),1.55,rod)
    floor = bpy.data.meshes.new("Rough | ground plane")
    floor.from_pydata([(-200,-200,.002),(200,-200,.002),(200,200,.002),(-200,200,.002)],
                     [],[(0,1,2,3)])
    g = bpy.data.objects.new("Rough | ground registration",floor)
    g.color = (.32,.34,.365,1)
    col.objects.link(g)
    scene.camera = ob
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x,scene.render.resolution_y = 768,624
    scene.render.resolution_percentage = 100
    scene.render.fps,scene.render.fps_base = FPS,1
    scene.display.shading.show_specular_highlight = False
    scene.display.shading.color_type = "SINGLE"
    scene.display.shading.single_color = (.68,.68,.68)
    scene.display.shading.show_shadows = True
    scene.display.shading.shadow_intensity = .39
    scene.display.render_aa = "8"
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.filepath = "//"
    scene.frame_start,scene.frame_end = CAST[0],PULL[1]
    scene.use_preview_range = True
    scene.frame_preview_start,scene.frame_preview_end = REEL[0], REEL[1]-1


def main():
    before = hashlib.sha256(FIT.read_bytes()).hexdigest()
    bpy.ops.wm.open_mainfile(filepath=str(FIT),load_ui=False)
    scene = selected_scene("02 | Angler static fit")
    scene.name = SCENE
    rig,rod,lure = (bpy.data.objects[n] for n in
                   (RIG, OFFSET, "Hanging set | tip departure.001"))
    assert len(bpy.data.actions)==0 and rig.animation_data is None
    solver = Pose(rig,rod,lure)
    col = bpy.data.collections.new("Minnow rough | mechanics and motion review")
    scene.collection.children.link(col)
    for n in CONTROLS:
        rig[n] = 0.
    rig["Lure qW"] = 1.
    for name,desc in zip(CONTROLS,("Radians relative to the V4 23.53° crank fit",
        "Relative bearing twist: counterturn isolates pinch from the lever",
        "Positive load / negative counterflex. 1.0 adds 0.69 BU at tip",
        "Local minnow/drop only. Hidden at release and throughout Reel/Pull",
        *("Tip departure proxy quaternion",)*4)):
        rig.id_properties_ui(name).update(description=desc)
    rod_controls(rig,rod,col)
    add_nla(rig,solver,scene)
    setup_review(scene,rod,col)
    scene.frame_set(REEL[0]+7)
    bpy.context.view_layer.objects.active = rig
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                area.spaces.active.region_3d.view_perspective = "CAMERA"
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT),compress=True)
    assert hashlib.sha256(FIT.read_bytes()).hexdigest()==before
    REVIEW.mkdir(parents=True,exist_ok=True)
    (REVIEW/"source-check.json").write_text(json.dumps({
        "builder_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "candidate_sha256": hashlib.sha256(OUTPUT.read_bytes()).hexdigest(),
        "fit_v4_read_only_sha256_before_and_after":before,
        "generated_from_zero_actions":True,
        "max_IK_reach_reduction_BU":{f"{c} / {h}":{"BU":v,"action_frame":f}
                                     for (c,h),(v,f) in solver.max_clamp.items()},
        "max_right_wrist_target_adjustment_BU":{c:{"BU":v,"action_frame":f}
                                               for c,(v,f) in solver.max_right_correction.items()},
    },indent=2)+"\n")


if __name__=="__main__":
    main()
