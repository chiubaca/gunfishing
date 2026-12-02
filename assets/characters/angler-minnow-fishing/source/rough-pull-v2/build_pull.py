"""Copy frozen Reel v3 and replace only Pull arm/left-digit quaternion curves."""
import argparse
import hashlib
import math
from pathlib import Path
import sys

import bpy
from mathutils import Quaternion as Q, Vector as V

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "rough-v1"))
from build_rough import OFFSET, PULL, RIG, SCENE, X, Y, Z, arc, flex_amount, mtx, rot, selected_scene, world

BASE = HERE.parent / "rough-reel-v3/angler-minnow-rough-reel-v3.blend"
BASE_SHA = "263839145673e5062080647aadaa316e62ce2c9e5e50e348bb21eaa04aa99382"
OUTPUT = HERE / "angler-minnow-rough-pull-v2.blend"
ARMS = tuple(tuple(f"{n}.{s}" for n in ("upper_arm", "forearm", "hand")) for s in "RL")
DIGITS = tuple(f"{n}.L" for n in ("digit1", "digit2", "digit3", "digit4", "thumb"))
EDIT = ARMS[0] + ARMS[1] + DIGITS
STATION_OLD = .745


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def set_frame(s, f):
    i = math.floor(f)
    s.frame_set(i, subframe=f-i)


def hermite(f, keys):
    """Smooth, non-overshooting tangents for each component of the beat table."""
    def slope(i):
        if not 0 < i < len(keys)-1:
            return 0.
        a, b, c = keys[i-1:i+2]
        u = (b[1]-a[1])/(b[0]-a[0])
        v = (c[1]-b[1])/(c[0]-b[0])
        return 2*u*v/(u+v) if u*v > 0 else 0.
    return arc([(t,x,slope(i)) for i,(t,x) in enumerate(keys)], f)


def cols(f, *table):
    return tuple(hermite(f, list(zip(table[0], x))) for x in table[1:])


class Solve:
    def __init__(self, s):
        self.s = s
        self.rig, self.rod = (s.objects[n] for n in (RIG, OFFSET))
        rig = self.rig
        self.b = rig.pose.bones
        self.rest = {n: self.b[n].bone.matrix_local.copy() for n in EDIT}
        self.local = {n: self.b[n].parent.bone.matrix_local.inverted() @ self.rest[n] for n in EDIT}
        self.length = [self.b[n].length for n in ARMS[1][:2]]
        set_frame(s, 245)
        ri = world(self.rod).inverted()
        self.right = {n: ri @ self.b[n].matrix for n in ARMS[0][1:]}
        self.ready = ri @ self.b["hand.L"].matrix
        self.qready = {n: self.b[n].matrix_basis.to_quaternion() for n in DIGITS}
        set_frame(s, 262)
        self.grab = world(self.rod).inverted() @ self.b["hand.L"].matrix
        self.grab.translation -= self.flex(float(rig["Blank load"]), STATION_OLD)
        self.qgrab = {n: self.b[n].matrix_basis.to_quaternion() for n in DIGITS}

    @staticmethod
    def flex(load, station):
        x, z = flex_amount(station)
        return V((load*x, 0, -abs(load)*z))

    def support(self, load, station, roll, dx=0, dy=0):
        # Rotate around the shaft, not the wrist. Carry the hand with the
        # driven centreline at the contact station. The old pinch is an input,
        # not a new shape key; only rotational animation is authored.
        q = rot(Z, roll)
        return mtx(q @ self.grab.to_quaternion(),
                   q @ self.grab.translation + V((dx,dy,station-STATION_OLD))
                   + self.flex(load, station))

    def inputs(self, f):
        set_frame(self.s, f)
        return (world(self.rod), float(self.rig["Blank load"]),
                [[self.b[n].matrix.copy() for n in (*arm, self.b[arm[0]].parent.name)]
                 for arm in ARMS])

    def right_pose(self, old, R, az, elev, spin, elbow):
        axis = old.to_quaternion() @ Z
        az = math.atan2(axis.y,axis.x) + math.radians(az)
        el = math.asin(axis.z) + math.radians(elev)
        stick = V((math.cos(el)*math.cos(az), math.cos(el)*math.sin(az), math.sin(el)))
        q = rot(stick, spin) @ axis.rotation_difference(stick) @ old.to_quaternion()
        u = (elbow - R[0].translation).normalized()
        elbow = R[0].translation + u*self.b[ARMS[0][0]].length
        qu = (R[0].to_quaternion() @ Y).rotation_difference(u) @ R[0].to_quaternion()
        rod = mtx(q, elbow-q@self.right["forearm.R"].translation)
        return rod, [mtx(qu, R[0].translation), *(rod @ self.right[n] for n in ARMS[0][1:])]

    def left_pose(self, L, hand, blend, pole_mix, guide, free_turn):
        sh, wr = L[0].translation, hand.translation
        aim = (wr-sh).normalized()
        d = (wr-sh).length
        a,c = self.length
        x = (a*a+d*d-c*c)/(2*d)
        if x*x >= a*a:
            return None, d, 180.
        bend = lambda p: (p - aim*p.dot(aim)).normalized()
        old = bend(L[1].translation-sh)
        hq = hand.to_quaternion()
        h = hq @ Y
        # Guide the elbow around the wrist-target line independent of the
        # hand's roll; using the latter caused a swivel near the crank.
        target = bend(guide)
        angle = math.atan2(aim.dot(old.cross(target)), old.dot(target))
        p = Q(aim, pole_mix*angle) @ old
        el = sh+x*aim+(a*a-x*x)**.5*p
        u, v = (el-sh).normalized(), (wr-el).normalized()
        # On the free part of the reach, unwind toward the forearm. This
        # eases in after the pad release and is zero for both real contacts.
        swing = h.rotation_difference(v)
        hq = Q().slerp(swing,free_turn) @ hq
        qu = L[0].to_quaternion()
        qu = (qu @ Y).rotation_difference(u) @ qu
        qold = L[1].to_quaternion()
        carry = hq @ L[2].to_quaternion().inverted() @ qold
        qf = qold.slerp(carry, blend)
        qf = (qf @ Y).rotation_difference(v) @ qf
        return (mtx(qu,sh), mtx(qf,el), mtx(hq,wr)), d, math.degrees((hq@Y).angle(v))

    def local_values(self, old, r, l, blend):
        out = {}
        for names, matrices, inherited in zip(ARMS, (r,l), (a[3] for a in old)):
            for n, new in zip(names, matrices):
                basis = (inherited @ self.local[n]).inverted() @ new
                assert basis.translation.length < .00006, (n, basis.translation)
                out[n] = basis.to_quaternion()
                inherited = new
        out.update({n:self.qready[n].slerp(self.qgrab[n],blend) for n in DIGITS})
        return out

    def pose(self, f):
        old, load, inputs = self.inputs(f)
        R, L = inputs
        if f <= 245 or f >= 303:
            return {n:self.b[n].matrix_basis.to_quaternion() for n in EDIT}
        az, el, spin, ey, ep, mix = cols(f,
            (245, 248, 252, 255, 258, 262, 269, 275, 282, 287, 293, 298, 301,303),
            (0,    8,  31,  35,  33,  25,  19,  18,  19,  20,  16,   6,   1,  0),
            (0,    0,   0,   0,  -1,  -6,  -7,  -8,  -7,  -6,  -4,  -2,   0,  0),
            (0,    3,   9,  10,   6,  -2,  -1,  -9,  -5,   1,   1,   0,   0,  0),
            (-106,-108,-122,-134,-129,-134,-140,-142,-136,-134,-128,-101,-106,-106),
            (-12, -17, -23, -27, -40, -52, -57, -55, -53, -49, -36, -16, -18,-12),
            (0,    .7,   1,   1,   1,   1,   1,   1,   1,   1,   1,   .92, .28,0))
        ey,ep = map(math.radians,(ey,ep))
        target = V((math.cos(ep)*math.cos(ey), math.cos(ep)*math.sin(ey), math.sin(ep)))
        elbow = R[1].translation.lerp(R[0].translation+target*self.b[ARMS[0][0]].length,mix)
        rod,right = self.right_pose(old,R,az,el,spin,elbow)
        grip = self.support(load,.835,13,-.008,.0004)
        flight, turn, curl, ey, pole = cols(f,
            (245,247,248,249.5,251, 252, 253, 254, 255,287,288, 290,293,296,298,299,300,301,303),
            (0,   0,  .02,.17, .43, .67, .88, .98, 1,  1,  .97, .83,.54,.19,.01,0,  0,  0,  0),
            (0,   0,  0,  .15, .45, .75, .95, 1,   1,  1,  1,   .91,.54,.17,0,  0,  0,  0,  0),
            (0,   0,  .08,.28, .53, .74, .9,  1,   1,  1,  1,   .9, .56,.25,.04,0,  0,  0,  0),
            (0,   0,  .225,.31,.29, .21, .13, .038,0,  0,  .04, .12,.24,.308,.17,.10,.045,0, 0),
            (0,   .4, .77, 1,  1,   1,   1,   1,   1,  1,  1,   1,  1,  1,  .85,.65,.39,.18,0))
        free_turn, ex, ez = cols(f,
            (245,247.3,247.62,248,249,250.5,252,253.5,255,287,288.75,291,293,296,297.75,298.75,300,303),
            (0,  0,    .13,   .44,.64,.68,  .47,.12,  0,  0,  0,     .24,.51,.62,.54,   .25,   0,  0),
            (0,  0,    .01,   .01,.05,.09,  .07,.025, 0,  0,  .01,   .05,.09,.11,.10,   .06,   .01,0),
            (0,  0,    0,     0,  0,  0,    0,  0,    0,  0,  0,     0,  0,  0,  .035,.070,  .048,  .012,0))
        gx, gy, gz = cols(f,
            (245,248,251,253,255,258,262,269,275,287,291,294,298,303),
            (.05,.13,.32,.32,.24,.20,.09,.103,.10,.15,.20,.27,.04,.05),
            (-.3,-.37,-.28,-.30,-.35,-.35,-.38,-.38,-.37,-.34,-.34,-.29,-.36,-.3),
            (-.32,-.24,-.16,-.08,.02,.16,.215,.216,.22,.21,.04,-.11,-.30,-.32))
        local = mtx(self.ready.to_quaternion().slerp(grip.to_quaternion(),turn),
                    self.ready.translation.lerp(grip.translation,flight)+V((ex,ey,ez)))
        pole *= hermite(f,[(245,1),(247,.47),(248,.80),(249.5,1),(303,1)])
        left,d,w = self.left_pose(L,rod@local,turn,pole,V((gx,gy,gz)),free_turn)
        if left is None:
            raise ValueError(f"Unreachable left wrist f{f}: {d:.5f} BU")
        return self.local_values(inputs,right,left,curl)


def write(s, solve):
    st = next(st for tr in solve.rig.animation_data.nla_tracks for st in tr.strips if st.name=="Pull")
    assert (st.frame_start,st.frame_end,st.repeat,st.scale)==(*PULL,1,1)
    bag = st.action.layers[0].strips[0].channelbag(st.action_slot)
    times = [PULL[0]+i/2 for i in range(2*(PULL[1]-PULL[0])+1)]
    h = .02
    mid,lo,hi = [[solve.pose(min(PULL[1],max(PULL[0],f+dt))) for f in times] for dt in (0,-h,h)]
    for n in EDIT:
        path = f'pose.bones["{n}"].rotation_quaternion'
        values, derivatives = [], []
        for a,m,b in zip(lo,mid,hi):
            q = m[n].copy()
            if values and q.dot(values[-1])<0:
                q.negate()
            aa,bb = a[n].copy(), b[n].copy()
            for z in (aa,bb):
                if q.dot(z)<0:
                    z.negate()
            values.append(q)
            derivatives.append([(y-x)/(2*h) for x,y in zip(aa,bb)])
        for j in range(4):
            fc = bag.fcurves.find(path,index=j)
            assert fc is not None and not fc.modifiers
            fc.keyframe_points.clear()
            fc.keyframe_points.add(len(times))
            for i,(k,f,q,d) in enumerate(zip(fc.keyframe_points,times,values,derivatives)):
                t = f-PULL[0]+1
                slope = d[j] if 0 < i < len(times)-1 else 0.
                k.co = (t,q[j])
                k.interpolation = "BEZIER"
                k.handle_left_type = k.handle_right_type = "FREE"
                k.handle_left = (t-1/6,q[j]-slope/6)
                k.handle_right = (t+1/6,q[j]+slope/6)
            fc.update()


def main(output):
    assert not output.exists(), "Choose a new file; never overwrite a checkpoint."
    assert digest(BASE)==BASE_SHA
    bpy.ops.wm.open_mainfile(filepath=str(BASE),load_ui=False)
    s = selected_scene(SCENE)
    start = s.frame_current
    write(s,Solve(s))
    s.frame_set(start)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(output),compress=True)
    assert digest(BASE)==BASE_SHA
    print(f"Saved {output} · {digest(output)}",flush=True)


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,default=OUTPUT)
    main(p.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []).output.resolve())
