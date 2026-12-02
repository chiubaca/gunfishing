"""Left support-wrap component for the Minnow Pull. Import apply_wrap(scene).

Standalone CLI: blender -b --factory-startup --python-exit-code 1
    --python apply_wrap.py -- [--input COPY.blend] --output NEW.blend
"""
import argparse
import math
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Quaternion as Q, Vector as V

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "rough-pull-v2"))
from build_pull import DIGITS, OFFSET, PULL, RIG, SCENE, digest, hermite, set_frame
from build_rough import X, Y, Z, mtx, selected_scene, surface, world

BASE = HERE.parent / "rough-pull-v2/angler-minnow-rough-pull-v2.blend"
BASE_SHA = "d55d9be6af156578e89f46f3527092951bdd7ba8ae64bd2cdd097d33e2b1a75d"
OUTPUT = HERE / "angler-minnow-pull-wrap-study-v1.blend"
ARM = ("upper_arm.L", "forearm.L", "hand.L")
LEFT = (*ARM, *DIGITS)
PALM = "Fingerless palm.001"
BLANK = "Blank | bowed taper.001"
TIP = tuple(f"Digit {i} • tip.001" for i in range(4)) + ("Thumb • exposed tip.001",)
SLEEVE = tuple(f"Digit {i} • glove sleeve.001" for i in range(4))
KEY = "Minnow Pull | left support wrap"
OPEN_KEY = "Minnow Pull | left open cup"
GATES = tuple(KEY + " " + n for n in ("index", "middle", "ring", "pinky", "thumb"))
CUP_GATES = tuple(OPEN_KEY + " " + g.rsplit(" ",1)[-1] for g in GATES)
ALL_GATES = (*GATES,*CUP_GATES)
FIRST, LAST = 250, 294
LOADED = (255, 287)
SHAPE_ORD = (0, 1, 3, 2, 4, 5, 6)
# Anchor in the evaluated blank's loft, not the unflexed rod origin.
RING, RING_FRACTION = 6, .14
# Shaft line in the straight hand's rest-aligned coordinates. Anatomical
# +X = fingertips, +Y = pinky, +Z = dorsal; shaft tip faces the thumb side.
SEAT = V((.239, 0, -.099))
SHAFT = V((.110, -1, 0)).normalized()
ROLL = 46.0
FLEX = (48, 56, 52, 46, 18)
OPEN = (14, 8, 11, 15, 9)
SPREAD = (-5, -1, 2, 6, -12)
# Bend/release wave: middle and ring seat first, index and thumb oppose last.
# The thumb opens first. Schedules inside the source Pull's unchanged beats.
CLOSE = ((253.20, 254.72), (253.00, 254.52), (253.08, 254.58),
         (253.17, 254.65), (253.45, 255.00))
RELEASE = ((287.13, 288.83), (287.25, 288.94), (287.34, 289.02),
           (287.47, 289.13), (287, 288.62))


def center(vs):
    return sum(vs, V()) / len(vs)


def zero_slope(frame, a, b):
    v = min(1., max(0., (frame-a)/(b-a)))
    return v*v*(3-2*v)


def amounts(f, i):
    curl = zero_slope(f, *CLOSE[i]) * (1-zero_slope(f, *RELEASE[i]))
    carry = zero_slope(f, 250+i*.075, 252.1+i*.055) * (1-zero_slope(f, 291.05, 294))
    return curl, carry


def pull_bag(rig):
    strip, = (st for tr in rig.animation_data.nla_tracks for st in tr.strips if st.name == "Pull")
    assert (strip.frame_start, strip.frame_end, strip.action_frame_start, strip.action_frame_end,
            strip.repeat, strip.scale, strip.blend_type, strip.extrapolation) == (
                *PULL, 1, PULL[1]-PULL[0]+1, 1, 1, "REPLACE", "NOTHING")
    assert not (strip.use_reverse or strip.use_animated_time or strip.mute)
    return strip.action.layers[0].strips[0].channelbag(strip.action_slot)


def local_frame(flex, spread, rest):
    anat = Q(Z, math.radians(spread)) @ Q(Y, math.radians(flex))
    q = rest.to_quaternion()
    return q.inverted() @ anat @ q


def sleeve_and_pad(i, root, opened):
    """Three glove + four skin rings from root, knuckle and return bend.

    Relative to shaft center at the corresponding digit station. The first
    ring stays exactly stock; the visible tips head back toward the palm.
    """
    a = SEAT.x + root.y*SHAFT.x/SHAFT.y
    e = SEAT.z
    if opened:
        # Open the distal curl without growing a straight ray from the
        # palm. The thumb-side digits reach slightly further than the pinky.
        step = (0,.009,-.009,-.036)[i]
        return [root, *(V((x+step,root.y+dy,z)) for x,dy,z in (
            (.306,0,-.014),(.363,.001,-.044),(.337,.001,-.028),
            (.389,.004,-.056),(.413,.008,-.072),(.424,.012,-.082)))]
    # The shorter ulnar digits have a visibly lower knuckle shelf. Restore
    # the opposing fingertip across the shaft instead of extending the ray.
    values = (
        ((.079,.092),(.080,.001),(.081,.028),(.054,-.040),(.016,-.071),(-.012,-.074)),
        ((.089,.079),(.083,-.002),(.087,.027),(.054,-.039),(.009,-.071),(-.017,-.070)),
        ((.081,.081),(.081,-.001),(.083,.026),(.054,-.039),(.012,-.070),(-.012,-.071)),
        ((.066,.090),(.070,.008),(.073,.028),(.057,-.041),(.019,-.065),(-.005,-.068)),
    )[i]
    return [root, *(V((a+x,root.y,e+z)) for x,z in values)]


def thumb_profile(root, opened):
    # Initial ring is the thenar join. Distal curve folds onto the proximal
    # face of the blank, adjacent to (not on top of) the index row.
    if opened:
        return [root,V((.166,-.157,-.047)),V((.182,-.195,-.038)),
                V((.189,-.216,-.026)),V((.194,-.231,-.019))]
    return [root, V((.158,-.162,-.058)), V((.187,-.189,-.082)),
            V((.214,-.186,-.094)), V((.229,-.181,-.128))]


def write_shape(obj, rig, wrist, skin, key_name, gate, centers, tangents, size, profile, first_stock):
    """Inverse-skin each cross section into a reversible pre-armature key."""
    keys = obj.data.shape_keys.key_blocks
    assert obj.data.users == 1 and key_name not in keys
    basis, relative = keys[0], keys.get("Minnow fit v4 | static curl") or keys[0]
    key = obj.shape_key_add(name=key_name, from_mix=False)
    key.relative_key = relative
    to_arm = rig.matrix_world.inverted() @ obj.matrix_world
    to_mesh = to_arm.inverted()
    assert len(basis.data) == len(centers)*size
    for j, (p, vec, (breadth, depth)) in enumerate(zip(centers, tangents, profile)):
        ids = range(j*size, (j+1)*size)
        if j == 0 and first_stock:
            for i in ids:
                v = relative.data[i].co
                if obj.name==SLEEVE[3] and key_name==KEY:
                    # The thin shaft seats near the little finger's root.
                    # Ease its palmar flange inward, without moving the join.
                    p = to_arm@v
                    p.z += max(0.,(wrist.z-.02)-p.z)*.30
                    v = to_mesh@p
                key.data[i].co = v
            continue
        source = [to_arm @ basis.data[i].co for i in ids]
        c = center(source)
        x = vec.normalized()
        side = (Y-x*x.dot(Y)).normalized()
        turn = Matrix((x,side,x.cross(side))).transposed()
        for i, v in zip(ids, source):
            skin_mat = Matrix(((0,0,0,0),)*4)
            for g in obj.data.vertices[i].groups:
                skin_mat += skin[obj.vertex_groups[g.group].name]*g.weight
            delta = v-c
            delta.y *= breadth
            delta.z *= depth
            key.data[i].co = to_mesh @ skin_mat.inverted() @ (wrist+p+turn@delta)
    fc = key.driver_add("value")
    fc.driver.type = "AVERAGE"
    v = fc.driver.variables.new()
    v.name, v.type = "weight", "SINGLE_PROP"
    v.targets[0].id, v.targets[0].data_path = rig, f'["{gate}"]'


class Wrap:
    def __init__(self, s, rig, rod):
        self.s, self.rig, self.rod = s, rig, rod
        self.bones = b = rig.pose.bones
        self.rest = {n:b[n].bone.matrix_local.copy() for n in LEFT}
        self.local = {n:b[n].parent.bone.matrix_local.inverted()@self.rest[n] for n in ARM}
        self.curl = {n:local_frame(FLEX[i], 0, self.rest[n]) for i,n in enumerate(DIGITS)}
        self.open = {n:local_frame(OPEN[i], SPREAD[i], self.rest[n]) for i,n in enumerate(DIGITS)}
        self.lengths = [b[n].bone.length for n in ARM[:2]]

    def sculpt(self, opened=False):
        s, rig = self.s, self.rig
        skin = {ARM[2]: Matrix.Identity(4)}
        wrist = self.rest[ARM[2]].translation
        for n,q in (self.open if opened else self.curl).items():
            skin[n] = self.rest[n] @ q.to_matrix().to_4x4() @ self.rest[n].inverted()
        key = OPEN_KEY if opened else KEY
        for i, gate in enumerate(CUP_GATES if opened else GATES):
            ob = s.objects[SLEEVE[i] if i < 4 else TIP[-1]]
            size = 10 if i < 4 else 12
            to_arm = rig.matrix_world.inverted() @ ob.matrix_world
            root = center([to_arm@v.co-wrist for v in ob.data.vertices[:size]])
            if i < 4:
                c = sleeve_and_pad(i, root, opened)
                t = {}
                for j, k in enumerate(SHAPE_ORD):
                    t[k] = c[SHAPE_ORD[min(j+1,6)]]-c[SHAPE_ORD[max(j-1,0)]]
                for n, ids, prof in (
                        (SLEEVE[i], range(3), ((1,1),(.96,.79),(.93,.72))),
                        (TIP[i], range(3,7), ((.95,.78),(.96,(1.11,1.03,1.01,1.03)[i]),
                                            (.98,1.16),(1,1.12)))):
                    write_shape(s.objects[n], rig, wrist, skin, key, gate, [c[k] for k in ids],
                                [t[k] for k in ids], size, prof, n==SLEEVE[i])
            else:
                c = thumb_profile(root, opened)
                t = [c[min(j+1,4)]-c[max(j-1,0)] for j in range(5)]
                write_shape(ob, rig, wrist, skin, key, gate, c, t, size,
                            ((1,1),(.83,.85),(.78,.67),(.75,.64),(.72,.66)), True)

    def hold(self, f):
        rig, rod = self.rig, self.rod
        rw = world(rod)
        vv = surface(self.s.objects[BLANK],rw.inverted())[0]
        a,b = (center(vv[10*i:10*(i+1)]) for i in (RING,RING+1))
        tangent = (b-a).normalized()
        # Parameterize the wrist about the shaft. Follow both shift and local
        # slope on the actual evaluated, continuously flexing centerline.
        toward = Q(tangent, math.radians(ROLL)) @ -Y
        toward = (toward-tangent*tangent.dot(toward)).normalized()
        across = Matrix((toward,-tangent,toward.cross(-tangent))).transposed().to_quaternion()
        anatomy = across @ SHAFT.rotation_difference(-Y)
        wrist = a.lerp(b,RING_FRACTION)-anatomy@SEAT
        ar = rig.matrix_world.inverted() @ rw
        return mtx(ar.to_quaternion()@anatomy@self.rest[ARM[2]].to_quaternion(), ar@wrist)

    def solve_arm(self, f):
        b = self.bones
        old_u, old_e, old_h = [b[n].matrix.copy() for n in ARM]
        sh = old_u.translation
        hold = self.hold(f)
        mix = hermite(f, ((250,0), (251,.10), (252,.48), (253,.81), (254,.985),
                          (255,1), (287,1), (288,.985), (289,.80), (291,.40),
                          (292.5,.10), (294,0)))
        # Leave room for the open fan, then set the palm into the blank.
        # On release, back the open digits away from the blank and reel.
        side = hermite(f, ((250,0),(251,.044),(252,.130),(252.65,.140),(253.2,.126),
                           (253.75,.059),(254.5,.003),(255,0),(287,0),(288,.015),
                           (288.5,.048),(289.25,.146),(290,.143),(291,.133),
                           (291.6,.085),(292.5,.034),(294,0)))
        front = hermite(f, ((250,0),(252,0),(253,.005),(253.75,.012),(254.75,0),
                            (287,0),(287.8,-.003),(288.45,.016),
                            (289,.039),(290,.025),(291,0),(294,0)))
        advance = hermite(f, ((250,0),(252,0),(252.5,.013),(253,0),(254,-.011),(255,0),
                              (287,0),(288,-.005),(289,.010),(291,.018),(292.5,0),(294,0)))
        outward = (self.rig.matrix_world.inverted()@world(self.rod)).to_quaternion()@V((front,side,advance))
        wrist = old_h.translation.lerp(hold.translation, mix)+outward
        qh = old_h.to_quaternion().slerp(hold.to_quaternion(), mix)
        a,c = self.lengths
        aim = (wrist-sh).normalized()
        d = (wrist-sh).length
        k = (a*a+d*d-c*c)/(2*d)
        if not k*k < a*a:
            raise ValueError(f"Unreachable wrap wrist f{f:.3f}: {d:.6f} BU / {a+c:.6f}")
        bend = lambda p: (p-aim*p.dot(aim)).normalized()
        pole = bend(old_e.translation-sh)
        hv = qh@Y
        toward = bend(-hv)
        angle = math.atan2(aim.dot(pole.cross(toward)), pole.dot(toward))
        elbow = sh+k*aim+(a*a-k*k)**.5*(Q(aim, angle*.72*mix)@pole)
        u,v = (elbow-sh).normalized(), (wrist-elbow).normalized()
        qu,qe = old_u.to_quaternion(), old_e.to_quaternion()
        qu = (qu@Y).rotation_difference(u)@qu
        qe = (qe@Y).rotation_difference(v)@qe
        # Transport hand roll on the forearm with a pure longitudinal twist.
        carry = qh @ old_h.to_quaternion().inverted() @ old_e.to_quaternion()
        carry = (carry@Y).rotation_difference(v)@carry
        qe = qe.slerp(carry,.83*mix)
        parent = b[ARM[0]].parent.matrix.copy()
        ret = {}
        for n,new in zip(ARM,(mtx(qu,sh),mtx(qe,elbow),mtx(qh,wrist))):
            basis = (parent@self.local[n]).inverted()@new
            assert basis.translation.length < .00006, (f, n, basis.translation)
            ret[n] = basis.to_quaternion()
            parent = new
        return ret

    def pose(self, f):
        set_frame(self.s,f)
        poses = self.solve_arm(f)
        for i,n in enumerate(DIGITS):
            curl, carry = amounts(f,i)
            q = self.bones[n].matrix_basis.to_quaternion()
            poses[n] = q.slerp(self.open[n],carry).slerp(self.curl[n],curl)
        return poses


def put_curve(fc, rows, replace=False):
    """Splice only open-interval keys. Edge keys and both handles stay intact."""
    exterior = {}
    if replace:
        exterior = outside_curve(fc)
        old = [k.co.x for k in fc.keyframe_points if FIRST-PULL[0]+1<k.co.x<LAST-PULL[0]+1]
        for t in reversed(old):
            at_t = next(k for k in fc.keyframe_points if k.co.x==t)
            fc.keyframe_points.remove(at_t, fast=True)
    for i,(f,v,d) in enumerate(rows):
        t = f-PULL[0]+1
        k = fc.keyframe_points.insert(t,v,options={"FAST"})
        left = (f-rows[i-1][0])/3 if i else .25/3
        right = (rows[i+1][0]-f)/3 if i+1<len(rows) else .25/3
        k.interpolation = "BEZIER"
        k.handle_left_type = k.handle_right_type = "FREE"
        k.handle_left, k.handle_right = (t-left,v-d*left), (t+right,v+d*right)
    fc.update()
    if exterior:
        # Blender can shorten neighbouring FREE handles during insertion,
        # even with FAST. Restore the exact saved handles after its update.
        for k in fc.keyframe_points:
            if k.co.x in exterior:
                _,_,_,_,_,_,lh,rh = exterior[k.co.x]
                k.handle_left,k.handle_right = lh,rh
        assert outside_curve(fc)==exterior, f"Exterior FCurve changed: {fc.data_path}[{fc.array_index}]"


def outside_curve(fc):
    return {k.co.x:(tuple(k.co),k.interpolation,k.easing,k.type,k.handle_left_type,k.handle_right_type,
                    tuple(k.handle_left),tuple(k.handle_right))
            for k in fc.keyframe_points if not FIRST<k.co.x+PULL[0]-1<LAST}


def apply_wrap(scene):
    """Apply once to the active motion scene of v2 or a compatible copy.

    Only Pull's 32 left arm/digit quaternion curves inside (250,294) and
    the new Pull-gated digit shapes are touched. Outer-window edits must
    have supplied their own protected boundary keys and FREE tangents.
    Does not open, save, rename, or render anything.
    """
    assert bpy.context.scene == scene and scene.name == SCENE
    rig, rod = (scene.objects[n] for n in (RIG,OFFSET))
    bag = pull_bag(rig)
    assert rig.animation_data.action is None and not any(g in rig for g in ALL_GATES)
    assert not any(k in scene.objects[n].data.shape_keys.key_blocks for n in (*TIP,*SLEEVE) for k in (KEY,OPEN_KEY))
    curves = {}
    for n in LEFT:
        path = f'pose.bones["{n}"].rotation_quaternion'
        fs = [bag.fcurves.find(path,index=j) for j in range(4)]
        for fc in fs:
            assert fc and not fc.modifiers and not fc.mute
            for boundary in (FIRST,LAST):
                k, = (k for k in fc.keyframe_points if k.co.x==boundary-PULL[0]+1)
                assert k.interpolation == "BEZIER" and (k.handle_left_type,k.handle_right_type)==("FREE","FREE")
            # Exterior keys may have been authored independently. No AUTO
            # tangent recalculation on a key adjacent to the splice.
            for k in fc.keyframe_points:
                if k.co.x in (FIRST-PULL[0]+.5,LAST-PULL[0]+1.5):
                    assert not {k.handle_left_type,k.handle_right_type}&{"AUTO","AUTO_CLAMPED"}
        curves[n] = fs
    old_frame = scene.frame_current_final
    solve = Wrap(scene,rig,rod)
    times = [FIRST+i*.25 for i in range(1,4*(LAST-FIRST))]
    h = .015625
    # Evaluate all frozen inputs before modifying even one component.
    mid,lo,hi = [[solve.pose(f+d) for f in times] for d in (0,-h,h)]
    for n,fs in curves.items():
        rows = [[] for _ in fs]
        for f,m,a,b in zip(times,mid,lo,hi):
            ref = Q(tuple(fc.evaluate(f-PULL[0]+1) for fc in fs))
            q = m[n].copy()
            if q.dot(ref)<0:
                q.negate()
            aa,bb = a[n].copy(),b[n].copy()
            for p in (aa,bb):
                if p.dot(q)<0:
                    p.negate()
            for j in range(4):
                rows[j].append((f,q[j],(bb[j]-aa[j])/(2*h)))
        for fc,r in zip(fs,rows):
            put_curve(fc,r,replace=True)
    for i,g in enumerate(GATES):
        rig[g] = 0.
        rig.id_properties_ui(g).update(min=0,max=1,default=0)
        fc = bag.fcurves.new(f'["{g}"]')
        put_curve(fc, [(PULL[0],0,0),(FIRST,0,0),(CLOSE[i][0],0,0),
                       (CLOSE[i][1],1,0),(RELEASE[i][0],1,0),(RELEASE[i][1],0,0),
                       (LAST,0,0),(PULL[1],0,0)])
    for i,g in enumerate(CUP_GATES):
        rig[g] = 0.
        rig.id_properties_ui(g).update(min=0,max=1,default=0)
        fc = bag.fcurves.new(f'["{g}"]')

        def weight(f):
            curl, carry = amounts(f,i)
            return carry*(1-curl)

        put_curve(fc, [(PULL[0],0,0),(FIRST,0,0)]
                  +[(f,weight(f),(weight(f+h)-weight(f-h))/(2*h)) for f in times]
                  +[(LAST,0,0),(PULL[1],0,0)])
    solve.sculpt()
    solve.sculpt(opened=True)
    rig.update_tag()
    set_frame(scene,old_frame)
    return {"quaternion_curves": 4*len(LEFT), "corrected_meshes": (*TIP,*SLEEVE), "scene_window": (FIRST,LAST)}


def main(source, output):
    assert not output.exists(), "Choose a new output; never overwrite a checkpoint."
    assert digest(BASE)==BASE_SHA
    bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False)
    s = selected_scene(SCENE)
    print(apply_wrap(s),flush=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(output),compress=True)
    assert digest(BASE)==BASE_SHA
    print(output,digest(output),flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input",type=Path,default=BASE)
    p.add_argument("--output",type=Path,default=OUTPUT)
    a = p.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    main(a.input.resolve(),a.output.resolve())
