"""Pose-only edits on the locked rough-01 pair; no general exporter."""
from collections import defaultdict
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
HERE = Path(__file__).resolve().parent
REVIEW = HERE.parents[1]
V1 = REVIEW/"rough-01/candidate"
sys.path.insert(0,str(V1))
sys.path.insert(0,str(HERE.parent/"boot-diagnosis"))
import build as prior
import probe

IN_BLEND = V1/"angler-locomotion-rough.blend"
IN_GLB = V1/"angler-locomotion-rough.glb"
OUT_NAME = "angler-locomotion-rough-02"
X,Y,Z=prior.X,prior.Y,prior.Z
rot=prior.rot
Z_UP=prior.Z_UP

# No tested delta passed all preserved gates. Keep the locked pair byte-for-byte;
# `--trial` still allows the isolated alternatives to be reproduced and reviewed.
IDLE = None
SWING = None


def glb_data(path):
    raw=path.read_bytes()
    length=struct.unpack_from("<I",raw,12)[0]
    return json.loads(raw[20:20+length]),raw[28+length:]


class Locked(prior.Motion):
    def __init__(self, rig):
        super().__init__(rig)
        self.doc,self.buf=glb_data(IN_GLB)
        self.channels={}
        self.anim={}
        for clip in self.doc["animations"]:
            by={}
            runtime=[]
            for ch in clip["channels"]:
                i,p=ch["target"]["node"],ch["target"]["path"]
                n=self.nodes[i]["name"]
                s=clip["samplers"][ch["sampler"]]
                by[n,p]=(ch,s)
                runtime.append((i,p,self.access(s["input"]).ravel(),self.access(s["output"]),s.get("interpolation","LINEAR")))
            self.anim[clip["name"]]=runtime
            self.channels[clip["name"]]=by


def open_locked():
    assert hashlib.sha256(IN_GLB.read_bytes()).hexdigest()==probe.HASH["candidate"]
    assert hashlib.sha256(IN_BLEND.read_bytes()).hexdigest()=="d8b68782c43014a8b7ff5b6e6676303b5613b5b450fdc87fa49c43cda4cf4421"
    b.ops.wm.open_mainfile(filepath=str(IN_BLEND))
    return Locked(b.data.objects["Angler | skeleton"])


def idle(m, world, params, soles):
    upper, fore, dx, dy, foot_yaw, *trim = params
    inward=trim[0] if trim else 0.
    p=dict(world)
    # Forward forearm and slight elbow lead. Keep the sleeve in its original
    # relaxed hanging plane; bias the wrist to follow only most of the flexion.
    for n,ang,spread in (("upper_arm.L",upper,1.5),("forearm.L",fore,2.0-inward),("hand.L",fore-5,4.0-inward*.4)):
        m.link(p,n,rot(Y,-spread) @ rot(X,-ang) @ world[n].to_quaternion())
    for s,offx,offy in (("L",0.,0.),("R",dx,dy)):
        if not (offx or offy or foot_yaw and s=="R"):
            continue
        n="foot."+s
        q=rot(Z,foot_yaw) @ world[n].to_quaternion()
        a=world[n].translation+V((offx,offy,0))
        a.z=-min((q@v).z for v in soles[s])
        m.place_leg(p,s,a,q)
    return p


def swing_gain(f, second=False):
    # Right recovery is f~2–4 while the opposite foot is in the loaded window;
    # mirror the phase for the left. The correction is zero by departure/contact.
    start, ramp = (2.,.625) if second else (1.375,1.)
    if f<=start or f>=5.25:
        return 0.
    rise=min(1.,(f-start)/ramp)
    fall=min(1.,(5.25-f)/1.05)
    u=min(rise,fall)
    return u*u*(3-2*u)


def swing(m, world, clip, frame, side, params):
    ang_walk, ang_run, down,*extra = params
    back=extra[0] if extra else 0.
    off=(16 if clip=="Walk" else 8) if side=="L" else 0
    f=frame-off
    f=1+(f-1)%(32 if clip=="Walk" else 16)
    if clip=="Walk":
        weight=swing_gain(f,bool(extra))
        angle=ang_walk
    else:
        weight=swing_gain(f,bool(extra))
        angle=ang_run
    if not (weight and angle):
        return world,()
    p=dict(world)
    n="foot."+side
    sh="shin."+side
    # Partially uncurl the recovery ankle toward its shin. Taking the correction
    # axis from the actual shin delta avoids increasing its off-axis inversion.
    q=world[n].to_quaternion()
    shin_delta=world[sh].to_quaternion() @ m.restq[sh].inverted()
    aligned=shin_delta @ m.restq[n]
    a=q.rotation_difference(aligned).angle
    frac=min(1.,math.radians(angle*weight)/max(.001,min(a,math.tau-a)))
    q=q.slerp(aligned,frac)
    if down or back:
        names=m.place_leg(p,side,world[n].translation+V((0,back*weight,-down*weight)),q)
    else:
        m.link(p,n,q)
        names=(n,)
    return p,names


def make_edits(m, idle_cfg=None, swing_cfg=None):
    edits={}
    soles={s:prior.sole_relative(m,s) for s in "LR"}
    if idle_cfg is not None:
        d=defaultdict(dict)
        names=["upper_arm.L","forearm.L","hand.L"] + (["thigh.R","shin.R","foot.R"] if any(idle_cfg[2:5]) else [])
        for f in range(1,74,3):
            w=m.source_world("Idle",1 if f==73 else f)
            prior.add_frames(m,d,names,f,idle(m,w,idle_cfg,soles))
        edits["Idle"]=d
    if swing_cfg is not None:
        for clip,N,amount in (("Walk",32,swing_cfg[0]),("Run",16,swing_cfg[1])):
            if not amount:
                continue
            d=defaultdict(dict)
            # Generate correction at 1/8 frame resolution, but never resample an
            # unchanged interval. Endpoint and support values are the original bits.
            for s in "LR":
                count=N//2
                off=count if s=="L" else 0
                names=("thigh."+s,"shin."+s,"foot."+s) if any(swing_cfg[2:]) else ("foot."+s,)
                for n in names:
                    _,sample=m.channels[clip][n,"rotation"]
                    times=m.access(sample["input"]).ravel()
                    for t,val in zip(times,m.access(sample["output"])):
                        f=1+round(float(t)*24*8)/8
                        d[n,"rotation"][f]=(m.quaternion(val),None)
                    for j in range(8 if len(swing_cfg)>3 else 3,34): # f2 or f1.375 … f5.125
                        f=1+j/8+off
                        wd=m.source_world(clip,f)
                        world,active=swing(m,wd,clip,f,s,swing_cfg)
                        if not active and f in d[n,"rotation"]:
                            continue
                        prior.add_frames(m,d,[n],f,world)
                    # Exact right edge lies on a quaternion segment; splitting it
                    # with the unmodified sample does not alter the segment beyond it.
                    edge=5.25+off
                    prior.add_frames(m,d,[n],edge,m.source_world(clip,edge))
            edits[clip]=d
    return edits


def emit(m,edits,update_source=False):
    writer=prior.GLBWriter(m)
    for clip,tracks in edits.items():
        act=b.data.actions[clip]
        out=next(c for c in writer.doc["animations"] if c["name"]==clip)
        for (n,p),values in tracks.items():
            assert p=="rotation"
            cid,spec=m.channels[clip][n,p]
            ch=next(c for c in out["channels"] if c["target"]==cid["target"])
            if sum(c["sampler"]==ch["sampler"] for c in out["channels"])>1:
                ch["sampler"]=len(out["samplers"]); out["samplers"].append({})
            sam=out["samplers"][ch["sampler"]]
            time0=m.access(spec["input"]).ravel()
            untouched={1+round(float(t)*24*8)/8:float(t) for t in time0}
            frames=sorted(values)
            vals=[]
            prev=None
            for f in frames:
                q=values[f][0]
                if prev and q.dot(prev)<0:
                    q=-q
                prev=q
                vals.append((q.x,q.y,q.z,q.w))
            ts=[untouched.get(f,(f-1)/24) for f in frames]
            sam.update(input=writer.accessor(ts,"SCALAR",times=True),
                       output=writer.accessor(vals,"VEC4"),interpolation="LINEAR")
            if not update_source:
                continue
            path=m.bones[n].path_from_id("rotation_quaternion")
            for fc in tuple(c for c in act.fcurves if c.data_path==path):
                idx=fc.array_index
                if clip=="Idle":
                    # Original Idle has the same 25 source-frame keys.
                    assert set(frames)=={pt.co.x for pt in fc.keyframe_points}
                    for pt in fc.keyframe_points:
                        pt.co.y=values[pt.co.x][1][idx]
                else:
                    original={pt.co.x:pt for pt in fc.keyframe_points}
                    for f in frames:
                        q=values[f][1]
                        if q is None:
                            continue
                        pt=original.get(f)
                        if pt is None:
                            pt=fc.keyframe_points.insert(f,q[idx],options={"FAST"})
                        else:
                            pt.co.y=q[idx]
                        pt.interpolation="LINEAR"
                fc.update()
    return writer.finish()


def main():
    m=open_locked()
    args=sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
    is_trial=bool(args and args[0]=="--trial")
    if is_trial:
        name,task,*v=args[1:]
        cfg=tuple(map(float,v))
        assert name.isalnum() and task in ("idle","swing")
        edits=make_edits(m,cfg if task=="idle" else None,cfg if task=="swing" else None)
        p=HERE/f"trial-{name}.glb"
    else:
        edits=make_edits(m,IDLE,SWING)
        p=HERE/f"{OUT_NAME}.glb"
    data=emit(m,edits,not is_trial) if edits else IN_GLB.read_bytes()
    p.write_bytes(data)
    print(p.name,hashlib.sha256(data).hexdigest(),"channels",[(k,len(v)) for k,v in edits.items()])
    if not is_trial:
        out=HERE/f"{OUT_NAME}.blend"
        if not edits:
            out.write_bytes(IN_BLEND.read_bytes())
        else:
            b.context.preferences.filepaths.save_version=0
            b.ops.wm.save_as_mainfile(filepath=str(out),compress=True)


if __name__=="__main__":
    main()
