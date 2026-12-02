"""Coordinator transition layer over Pull v2. Only existing left arm/digit
key values and tangents strictly inside the two free-hand windows change."""
from pathlib import Path
import argparse,sys, math, os
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"rough-pull-v2"))
from build_pull import *
from build_rough import surface
from mathutils import Quaternion
SOURCE=HERE.parent/'rough-pull-v2/angler-minnow-rough-pull-v2.blend'
SHA='d55d9be6af156578e89f46f3527092951bdd7ba8ae64bd2cdd097d33e2b1a75d'

def build(out):
    assert not out.exists() and digest(SOURCE)==SHA
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE),load_ui=False)
    s=selected_scene(SCENE); start=s.frame_current; p=Solve(s); b=p.b;names=ARMS[1]+DIGITS
    set_frame(s,245)
    ib=b["digit1.L"]
    verts,_=surface(s.objects["Digit 0 • tip.001"])
    kcenter=world(s.objects["Minnow rough | Knob bearing"]).translation
    near=min(verts,key=lambda v:(v-kcenter).length)
    axis=(near-ib.head).cross(near-kcenter).normalized()
    index_open_axis=ib.matrix.to_quaternion().inverted()@axis
    def pose(f):
        set_frame(s,f)
        raw={n:b[n].matrix_basis.to_quaternion().copy() for n in names}
        rod=world(p.rod); L=[b[n].matrix.copy() for n in (*ARMS[1],b[ARMS[1][0]].parent.name)]
        hand=L[2].copy(); blend=0
        pivot=world(s.objects["Minnow rough | Knob bearing"]).translation
        if f<250:
            roll=hermite(f,[(245,-30),(247,-29),(247.85,-38),(248.55,-38),(250,0)])
            follow=hermite(f,[(245,1),(248.55,1),(250,0)])
        else:
            blend=hermite(f,[(294,0),(296,0),(297,.15),(298,.6),(299.5,1),(303,1)])
            away=hermite(f,[(294,.20),(297,.13),(298.5,.072),(300,.035),(302,.002),(303,0)])
            dest=rod @ p.ready
            hand=mtx(hand.to_quaternion().slerp(dest.to_quaternion(),blend),hand.translation.lerp(dest.translation + rod.to_3x3()@V((0,away,0)),blend))
            roll=hermite(f,[(294,0),(296,-3),(298,-24),(300,-30),(303,-30)])
            follow=hermite(f,[(294,0),(296,.1),(298,1),(303,1)])
        # Re-seat the grip by rotating it around the stationary knob bearing,
        # not by translating it through the hardware. The arm follows the
        # wrist in the elbow plane giving the smallest natural wrist bend.
        spin=rot(rod.to_quaternion()@Y,roll)
        hand=mtx(spin@hand.to_quaternion(), pivot+spin@(hand.translation-pivot))
        # During the free return only, leave clearance for the approaching
        # index and let the wrist unwind toward the forearm before seating.
        clearance=hermite(f,[(294,0),(296.75,0),(297.75,.035),(298.5,.020),(299.75,0),(303,0)]) if f>294 else 0.
        soften=hermite(f,[(294,0),(297,0),(298.4,.18),(299.5,.18),(300.3,0),(303,0)]) if f>294 else 0.
        hand.translation+=rod.to_quaternion()@Y*clearance
        ans,d,_=p.left_pose(L,hand,1.,follow,-(hand.to_quaternion()@Y),soften)
        if ans is None:raise ValueError(('unreachable',f,d))
        parent=L[3]
        for n,m in zip(ARMS[1],ans):
            raw[n]=((parent@p.local[n]).inverted()@m).to_quaternion()
            parent=m
        for n in DIGITS:raw[n]=raw[n].slerp(p.qready[n],blend)
        if f>294:
            opening=hermite(f,[(294,0),(296,0),(297.8,14),(299.8,14),(301,6),(302.6,0),(303,0)])
            raw["digit1.L"]=raw["digit1.L"]@rot(index_open_axis,opening)
        return raw
    strip=next(st for tr in p.rig.animation_data.nla_tracks for st in tr.strips if st.name=="Pull")
    curves=strip.action.layers[0].strips[0].channelbag(strip.action_slot).fcurves
    frames=[245+i/2 for i in range(117) if 245<=245+i/2<250 or 294<245+i/2<=303]
    delta=.015
    vals={f:[pose(max(245,min(303,f+dt))) for dt in (-delta,0,delta)] for f in frames}
    for n in names:
        fc=[curves.find('pose.bones["%s"].rotation_quaternion'%n,index=i) for i in range(4)]
        for f,vs in vals.items():
            idx=int(2*(f-245));ks=[c.keyframe_points[idx] for c in fc]
            ref=Quaternion(tuple(k.co.y for k in ks));qa,q,qb=[v[n].copy() for v in vs]
            for val in (qa,q,qb):val.make_compatible(ref)
            for i,k in enumerate(ks):
                slope=(qb[i]-qa[i])/(2*delta); t=k.co.x
                k.co.y=q[i]; k.handle_left=(t-1/6,q[i]-slope/6); k.handle_right=(t+1/6,q[i]+slope/6)
        for c in fc:c.update()
    s.frame_set(start); bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(out),compress=True)
    assert digest(SOURCE)==SHA
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--output',required=True,type=Path)
    build(a.parse_args(sys.argv[sys.argv.index('--')+1:]).output.resolve())
