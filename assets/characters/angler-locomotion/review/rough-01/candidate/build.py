"""Build isolated motion rough from the accepted source and GLB.

From the repo root: blender -b --factory-startup --python-exit-code 1 --python <this file>
"""
from collections import defaultdict
import copy
import hashlib
import json
import math
from pathlib import Path
import struct
import sys

import bpy as b
from mathutils import Matrix, Quaternion as Q, Vector as V
import numpy as np

sys.dont_write_bytecode = True
DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(DIR.parent / "geometry"))
from audit import Export, Z_UP  # Read-only shared probes/accessor reader

ASSET = DIR.parents[2]
SOURCE = ASSET / "source/angler-locomotion.blend"
GLB = ASSET / "export/angler-locomotion.glb"
COUNTS = {"Walk": 32, "Run": 16, "Sprint": 12}
PACE = {"Run": 4.2, "Sprint": 8.478}
LAST_SUPPORT = {"Run": 5, "Sprint": 4}
SUB = 8
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
IDENT = Q()
BLENDER_FROM_GLTF = Z_UP
GLTF_FROM_BLENDER = Z_UP.inverted()


def rot(axis, deg):
    return Q(axis, math.radians(deg))


def transform(p, q):
    return Matrix.LocRotScale(p, q, None)


def match_sign(q, prev):
    q = q.normalized()
    if prev is not None:
        q.make_compatible(prev)
    return q


class Motion(Export):
    def __init__(self, rig):
        super().__init__([])
        self.bones = {p.name: p for p in rig.pose.bones}
        self.index = {self.nodes[i]["name"]: i for i in self.joints}
        self.rest = {p.name: p.bone.matrix_local.copy() for p in rig.pose.bones}
        self.restq = {n: m.to_quaternion() for n, m in self.rest.items()}
        self.parent_name = {p.name: p.parent.name if p.parent else "" for p in rig.pose.bones}
        order = {n: i for i,n in enumerate(self.bones)}
        assert all(not p or order[p]<order[n] for n,p in self.parent_name.items())
        assert set(self.index) == set(self.bones)
        self.align = {}
        self.unalign = {}
        for i, inv in zip(self.joints, self.inverse):
            n = self.nodes[i]["name"]
            self.align[n] = self.rest[n].inverted() @ BLENDER_FROM_GLTF @ Matrix(inv).inverted()
            self.unalign[n] = self.align[n].inverted()
        self.channels = {c["name"]: {
            (self.nodes[ch["target"]["node"]]["name"], ch["target"]["path"]): (ch, c["samplers"][ch["sampler"]])
            for ch in c["channels"]} for c in self.doc["animations"]}
        self.action_cache = {}

    def runtime_local(self, clip, frame):
        t = (frame - 1) / 24
        cur = [{k: n[k] for k in ("translation", "rotation", "scale") if k in n} for n in self.nodes]
        for node, path, times, keys, mode in self.anim[clip]:
            i = max(0, int(np.searchsorted(times, t, side="right")) - 1)
            v = keys[i]
            if mode == "LINEAR" and i + 1 < len(times):
                mix = float((t-times[i])/(times[i+1]-times[i]))
                if path == "rotation":
                    q = self.quaternion(v).slerp(self.quaternion(keys[i+1]), mix)
                    v = (q.x, q.y, q.z, q.w)
                else:
                    v = (1-mix)*v + mix*keys[i+1]
            cur[node][path] = v
        return [Matrix.LocRotScale(V(n.get("translation", (0, 0, 0))),
                                  self.quaternion(n.get("rotation", (0, 0, 0, 1))),
                                  V(n.get("scale", (1, 1, 1)))) for n in cur]

    def source_world(self, clip, f):
        """Accepted runtime sample, expressed as Blender pose bone matrices."""
        key = (clip, f)
        if key not in self.action_cache:
            local = self.runtime_local(clip, f)
            glob = {}
            for n in self.bones:
                i = self.index[n]
                parent = self.parent_name[n]
                glob[n] = glob[parent] @ local[i] if parent else local[i]
            self.action_cache[key] = {n: BLENDER_FROM_GLTF @ g @ self.unalign[n] for n, g in glob.items()}
        return self.action_cache[key]

    def sample_channels(self, n, world):
        """Convert posed Blender bone and parent to GLB T/R/S and Blender basis."""
        parent = self.parent_name[n]
        g = GLTF_FROM_BLENDER @ world[n] @ self.align[n]
        bas = self.rest[n].inverted() @ world[n]
        if parent:
            g = (GLTF_FROM_BLENDER @ world[parent] @ self.align[parent]).inverted() @ g
            bas = (self.rest[n].inverted() @ self.rest[parent]
                   @ world[parent].inverted() @ world[n])
        return g.decompose(), bas.decompose()

    def link(self, world, n, q):
        """Set the absolute orientation of a source bone, solve head from its parent."""
        parent = self.parent_name[n]
        head = world[parent] @ (self.rest[parent].inverted() @ self.rest[n].translation)
        world[n] = transform(head, q)

    def place_leg(self, world, side, target, foot_q, pole=None):
        thigh, shin, foot = (f"{n}.{side}" for n in ("thigh", "shin", "foot"))
        hip = world["hips"] @ (self.rest["hips"].inverted() @ self.rest[thigh].translation)
        prev_thigh, prev_shin = world[thigh].to_quaternion(), world[shin].to_quaternion()
        if pole is None:
            pole = world[shin].translation - hip
        delta = target - hip
        d = delta.length
        axis = delta/d
        near = (pole-axis*pole.dot(axis)).normalized()
        l, m = (self.bones[k].length for k in (thigh, shin))
        assert abs(l-m) < d < l+m, (side, d, l, m)
        along = (l*l-m*m+d*d)/(2*d)
        knee = hip + axis*along + near*math.sqrt(max(0.,l*l-along*along))
        qt = (prev_thigh @ V(Y)).rotation_difference(knee-hip) @ prev_thigh
        qs = (prev_shin @ V(Y)).rotation_difference(target-knee) @ prev_shin
        world.update({thigh: transform(hip, qt), shin: transform(knee, qs), foot: transform(target, foot_q)})
        return (thigh, shin, foot)


def window(f, start, end, feather, period):
    """Periodic smooth pass: weight is one inside the window, zero past its margin."""
    d = min(max(start-f-x, f+x-end, 0) for x in (-period, 0, period))
    u = max(0., 1-d/feather)
    return u*u*(3-2*u)


# Two amplitudes each: upper-arm flare, forearm flare; third term follows the wrist.
# Offsets are absolute angular changes from existing swings, not independent bone translations.
ARM_WINDOWS = {
    "Walk": {"L": ((6, 14, 3), (24, 33.5, 3)), "R": ((7, 15, 3), (20, 30.5, 3))},
    "Run": {"L": ((13.5, 20.5, 2.5),), "R": ((5.5, 12.5, 2.5),)},
    "Sprint": {"L": ((10.25, 15.75, 2.25), (8.75, 9.75, 1.5)),
               "R": ((4.25, 9.75, 2.25), (2.75, 3.75, 1.5))},
}
ARMS = {"Walk": (4., 14., 10., 0.), "Run": (4., 17., 8., 3.), "Sprint": (4.5, 16., 8., 4.)}


def arm_pose(m, clip, f, original, side):
    out = dict(original)
    count = COUNTS[clip]
    sign = 1 if side == "L" else -1
    up, fore, hand = (f"{n}.{side}" for n in ("upper_arm", "forearm", "hand"))
    k = max(window(f, start, end, feather, count) for start, end, feather in ARM_WINDOWS[clip][side])
    u, e, w, advance = ARMS[clip]
    stride = (f-1)/count*math.tau + (math.pi if side == "R" else 0)
    pitch = advance*math.cos(stride-.12)
    more_up, more_fore, more_wrist, more_pitch = 0., 0., 0., 0.
    if clip == "Walk" and side == "L":
        # Lead the case lip with the forearm, rather than pushing the whole shoulder
        # out. Two localized paths for the forward and returning passes.
        front = window(f,9.25,12.75,2.75,count)
        back = window(f,25.,27.75,2.,count)
        more_up = 4.5*front + 3.*back
        more_fore = 8.*front + 7.*back
        more_pitch = -8.*front - 6.*back
    elif clip == "Run" and side == "R":
        roll = window(f,7.5,8.5,1.75,count)
        more_fore = .5*roll
        more_wrist = 3.5*roll
    elif clip == "Sprint":
        shift = 0 if side == "R" else 6
        more_up = 6.5*window(f,3.+shift,3.5+shift,1.45,count)
    # Forward arm drive comes from shoulder/elbow; a small lift leads the forearm on the front half.
    for name, flare, lean, outflare, outpitch in (
            (up,u,pitch,more_up,0.),
            (fore,e,pitch*1.15,more_fore,more_pitch),
            (hand,e+w,pitch*1.15,more_wrist,more_pitch)):
        q = (rot(Y,-sign*outflare) @ rot(X,outpitch)
             @ rot(Y,-sign*flare*k) @ rot(X,lean) @ original[name].to_quaternion())
        m.link(out, name, q)
    return out, (up, fore, hand)


def sole_relative(m, side):
    foot = m.rest["foot."+side]
    ob = next(o for o in b.context.scene.objects if o.name.startswith("Sole") and o.name.endswith("."+side))
    return [foot.inverted() @ (ob.matrix_world @ v.co) for v in ob.data.vertices]


def support_poses(m, clip, side, sole):
    """Preserve accepted landing/leave keys and stance roll; correct sampled pose in the bracket only."""
    offset = 0 if side == "L" else COUNTS[clip]//2
    n = "foot."+side
    frames = {}
    for i in range(1+offset, LAST_SUPPORT[clip]+offset):
        a, b_ = (m.source_world(clip, f)[n] for f in (i,i+1))
        q0, q1 = a.to_quaternion(), b_.to_quaternion()
        qs = [q0.slerp(q1, j/SUB) for j in range(SUB+1)]
        positions = [np.array([q @ v for v in sole]) for q in qs]
        lows = [p[:,2].min() for p in positions]
        # Track one indexed contact point per adjacent pair; do not change the keyed ankle path.
        ys = [a.translation.y]
        for p, q in zip(positions, positions[1:]):
            k = np.argmin(p[:,2] + q[:,2])
            ys.append(ys[-1] + PACE[clip]/(24*SUB) + p[k,1]-q[k,1])
        resid = b_.translation.y - ys[-1]
        for j in range(1, SUB):
            mix = j/SUB
            f = i+mix
            world = dict(m.source_world(clip,f))
            target = V(((1-mix)*a.translation.x + mix*b_.translation.x,
                        ys[j]+resid*mix, -float(lows[j])))
            names = m.place_leg(world, side, target, qs[j])
            frames[f] = (world, names)
    return frames


def idle_pose(m, f, soles):
    t = (f-1)/72 * math.tau
    breath = (1-math.cos(t))*.5
    world = dict(m.rest)
    world["hips"] = transform(m.rest["hips"].translation+V((-.016,-.025,-.088)), rot(X,1.5) @ m.restq["hips"])
    for n, pitch, yaw in (("spine",-1.+1.5*breath,.8), ("chest",-.65+2.3*breath,-1.4),
                          ("neck",.65+.7*breath,1.5), ("head",-.5+.4*math.sin(t),2.6),
                          ("belt_cloth",2.5+.9*math.sin(t-.7),0)):
        m.link(world, n, rot(Z,yaw) @ rot(X,pitch) @ m.restq[n])
    for side, sign in (("L",1),("R",-1)):
        n = "foot."+side
        fq = rot(Z,sign*4) @ m.restq[n]
        target = V((sign*.352,m.rest[n].translation.y+(.014 if side=="L" else -.044),
                    -min((fq @ v).z for v in soles[side])))
        m.place_leg(world, side, target, fq, V((sign*.15,-1,0)))
        for part, pitch, angle in (("clavicle",0.,0.), ("upper_arm",3.8 if side=="R" else 1.8,74.5),
                                   ("forearm",-9.0 if side=="R" else -11.5,65.5),
                                   ("hand",-7.5 if side=="R" else -11.,60.5)):
            n = part+"."+side
            extra = -.9*breath if part=="clavicle" else .45*breath
            delta = rot(X,pitch+.6*breath) @ rot(Y,sign*(angle+extra))
            # Back of hand rests beside, not on top of, the case/sheath.
            # Retain the asymmetric belt fit without shifting the torso or soles.
            if side=="R":
                flare,shift = {"upper_arm":(4.5,0.),"forearm":(5.,8.),"hand":(5.,8.)}.get(part,(0.,0.))
            else:
                flare,shift = {"forearm":(5.,14.),"hand":(1.,14.)}.get(part,(0.,0.))
            delta = rot(Y,-sign*flare) @ rot(X,shift) @ delta
            m.link(world,n,delta @ m.restq[n])
        hand_delta = world["hand."+side].to_quaternion() @ m.restq["hand."+side].inverted()
        for i, part in enumerate(("thumb","digit1","digit2","digit3","digit4")):
            n = part+"."+side
            curl = 13 if i==0 else (19+3*i)
            m.link(world,n,hand_delta @ rot(Y,sign*curl) @ m.restq[n])
    return world


def add_frames(m, dest, names, frame, world, all_paths=False):
    for n in names:
        g, src = m.sample_channels(n, world)
        if all_paths:
            dest[n,"translation"][frame] = (tuple(g[0]), tuple(src[0]))
            dest[n,"scale"][frame] = (tuple(g[2]), tuple(src[2]))
        dest[n,"rotation"][frame] = (g[1],src[1])


def build_motion(m):
    out = {}
    soles = {s:sole_relative(m,s) for s in "LR"}
    for clip, count in COUNTS.items():
        changed = defaultdict(dict)
        for side in "LR":
            for f in range(1,count+2):
                original = m.source_world(clip, f if f <= count else 1)
                world,names = arm_pose(m,clip,f if f <= count else 1,original,side)
                add_frames(m,changed,names,f,world)
            if clip in LAST_SUPPORT:
                for f,(world,names) in support_poses(m,clip,side,soles[side]).items():
                    add_frames(m,changed,names,f,world)
                for n in (f"{p}.{side}" for p in ("thigh","shin","foot")):
                    # Reuse the exact accepted GLB rotations at existing keys.
                    # `None` flags that the source FCurve points must also stay at their original values.
                    _, samp = m.channels[clip][n,"rotation"]
                    keys = m.access(samp["output"])
                    assert len(keys)==count+1, (clip,n)
                    for f, v in enumerate(keys,1):
                        changed[n,"rotation"][f] = (m.quaternion(v),None)
        out[clip] = changed
    idle = defaultdict(dict)
    for f in range(1,74,3):
        add_frames(m,idle,m.bones,f,idle_pose(m,f if f<73 else 1,soles), all_paths=True)
    out["Idle"]=idle
    return out


class GLBWriter:
    def __init__(self,m):
        self.doc=copy.deepcopy(m.doc)
        self.buf=bytearray(m.buf)

    def accessor(self, values, kind, times=False):
        a=np.asarray(values,dtype="<f4")
        assert len(self.buf)%4==0
        vi=len(self.doc["bufferViews"])
        self.doc["bufferViews"].append({"buffer":0,"byteOffset":len(self.buf),"byteLength":a.nbytes})
        self.buf.extend(a.tobytes())
        ai=len(self.doc["accessors"])
        spec={"bufferView":vi,"componentType":5126,"count":len(a),"type":kind}
        if times:
            spec.update({"min":[float(a[0])],"max":[float(a[-1])]})
        self.doc["accessors"].append(spec)
        return ai

    def finish(self):
        self.doc["buffers"][0]["byteLength"]=len(self.buf)
        js=json.dumps(self.doc,separators=(",",":"),ensure_ascii=False).encode()
        js+=b" "*((-len(js))%4)
        return (struct.pack("<4sIIII",b"glTF",2,28+len(js)+len(self.buf),len(js),0x4E4F534A)+js
                +struct.pack("<II",len(self.buf),0x004E4942)+self.buf)


def write_tracks(m, rig, out):
    writer=GLBWriter(m)
    for clip, tracks in out.items():
        take=next((c for c in writer.doc["animations"] if c["name"]==clip),None)
        act=b.data.actions.get(clip)
        new = take is None
        rig.animation_data.action=act
        if new:
            act=b.data.actions.new(clip)
            rig.animation_data.action=act
            act.use_fake_user=act.use_cyclic=True
            take={"name":clip,"channels":[],"samplers":[]}
            writer.doc["animations"].append(take)
        if clip in LAST_SUPPORT:
            # Blender's original hip interpolation differs from the accepted export in stance.
            # Match the runtime parent path inside the loaded brackets only.
            for fc in act.fcurves:
                if fc.data_path in (m.bones["hips"].path_from_id("location"),
                                    m.bones["hips"].path_from_id("rotation_quaternion")):
                    for pt in fc.keyframe_points:
                        if any(1+offset<=pt.co.x<LAST_SUPPORT[clip]+offset
                               for offset in (0,COUNTS[clip]//2)):
                            pt.interpolation="LINEAR"
        time_ids={}
        for (n,path), entries in tracks.items():
            rotation = path == "rotation"
            source_path = {"translation":"location","rotation":"rotation_quaternion","scale":"scale"}[path]
            longpath = m.bones[n].path_from_id(source_path)
            frames = tuple(sorted(entries))
            runtime, src = [], {}
            if new:
                m.bones[n].keyframe_insert(source_path,frame=1,group=n)
            fcurves = {fc.array_index:fc for fc in act.fcurves if fc.data_path==longpath}
            assert len(fcurves)==(4 if rotation else 3)
            prev, prev_src = None, None
            for f in frames:
                g,s=entries[f]
                original_source_key = s is None
                if original_source_key:
                    s=tuple(fcurves[j].evaluate(f) for j in range(4))
                if rotation:
                    # Do not re-normalize original values pasted into an existing runtime key.
                    if prev is not None and g.dot(prev)<0:
                        g=-g
                    prev=g
                    if not original_source_key:
                        s=match_sign(Q(s),prev_src)
                    prev_src=Q(s)
                    runtime.append((g.x,g.y,g.z,g.w))
                else:
                    runtime.append(g)
                src[f]=tuple(s)
            if new:
                target={"node":m.index[n],"path":path}
                ch={"sampler":len(take["samplers"]),"target":target}
                take["channels"].append(ch)
                take["samplers"].append({})
            else:
                source_ch,_=m.channels[clip][n,path]
                ch=next(c for c in take["channels"] if c["target"]==source_ch["target"])
                # Preserve any other channels which share the original sampler.
                if sum(c["sampler"]==ch["sampler"] for c in take["channels"])>1:
                    ch["sampler"]=len(take["samplers"])
                    take["samplers"].append({})
            sam=take["samplers"][ch["sampler"]]
            constant = new and float(np.ptp(runtime,axis=0).max()) < 1e-6
            if constant:
                timeframes = (frames[0],frames[-1])
                runtime = [runtime[0],runtime[0]]
            else:
                timeframes=frames
            old_times= m.access(sam["input"]).ravel() if "input" in sam else ()
            if len(old_times)==len(timeframes) and np.allclose(old_times,[(f-1)/24 for f in timeframes],atol=1e-7,rtol=0):
                tid=sam["input"]
            else:
                if timeframes not in time_ids:
                    time_ids[timeframes]=writer.accessor([(f-1)/24 for f in timeframes],"SCALAR",times=True)
                tid=time_ids[timeframes]
            oid=writer.accessor(runtime,"VEC4" if rotation else "VEC3")
            sam.update(input=tid,output=oid,interpolation="STEP" if constant else "LINEAR")
            for j,fc in fcurves.items():
                leg = not new and clip in LAST_SUPPORT and n.startswith(("thigh.","shin.","foot."))
                handles = {pt.co.x: (pt.handle_left.copy(),pt.handle_right.copy(),pt.interpolation)
                           for pt in fc.keyframe_points} if leg else {}
                offset = COUNTS[clip]//2 if leg and n.endswith(".R") else 0
                fc.keyframe_points.clear()
                fc.keyframe_points.add(len(frames))
                fc.keyframe_points.foreach_set("co",[x for f in frames for x in (f,src[f][j])])
                for pt in fc.keyframe_points:
                    f=pt.co.x
                    if f in handles:
                        l,r,mode=handles[f]
                        pt.handle_left_type=pt.handle_right_type="FREE"
                        pt.handle_left,pt.handle_right=l,r
                        pt.interpolation="LINEAR" if 1+offset<=f<LAST_SUPPORT[clip]+offset else mode
                    else:
                        pt.interpolation="LINEAR"
                fc.update()
    return writer.finish()


def main():
    for path,expected in ((SOURCE,"6404d911520c75e918bf673fb210b412ee2cf46d9618d045d67979e87c90c1fd"),
                          (GLB,"b67b996f6a18d73d8883829774390d72976a87bda9c596535cc468ce8d0874d4")):
        assert hashlib.sha256(path.read_bytes()).hexdigest()==expected, path
    b.ops.wm.open_mainfile(filepath=str(SOURCE))
    scene=b.context.scene
    rig=b.data.objects["Angler | skeleton"]
    m=Motion(rig)
    test = m.source_world("Walk",1)
    scene.frame_set(1)
    err = max(abs(x-y) for p in rig.pose.bones for a,z in zip(p.matrix,test[p.name]) for x,y in zip(a,z))
    assert err<.00002, ("Accepted export/source frame 1 bone mapping",err)
    output = write_tracks(m,rig,build_motion(m))
    path = DIR/"angler-locomotion-rough.glb"
    path.write_bytes(output)
    rig.animation_data.action=b.data.actions["Idle"]
    scene.frame_start,scene.frame_end=1,72
    scene.frame_set(1)
    b.context.preferences.filepaths.save_version=0
    b.ops.wm.save_as_mainfile(filepath=str(DIR/"angler-locomotion-rough.blend"),compress=True)
    print("Rough GLB SHA-256",hashlib.sha256(output).hexdigest(),flush=True)


if __name__=="__main__":
    main()
