"""Put the tested outer hand paths on a separately tested whole-grip study.
Preserves the wrap clip interior exactly, including one-sided boundary tangents.
Only operates on new files; frozen inputs are never modified.
"""
import argparse
import hashlib
import sys
from pathlib import Path

import bpy

HERE=Path(__file__).resolve().parent
TRANS=HERE/"pull-transitions-only.blend"
SHA="017a9c53a6fd32677986034ecfe79d2a9ffbd792a9c0f85cf8081522ae41911d"
LEFT={'pose.bones["'+name+'.L"].rotation_quaternion'
      for name in ('upper_arm','forearm','hand','thumb','digit1','digit2','digit3','digit4')}
# Pull scene f245 corresponds to action f1.
A,B=6.,50.  # scene 250 and 294; do not replace these two approved boundary poses

def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def bag(action,slot):
    assert len(action.layers)==1 and len(action.layers[0].strips)==1
    return action.layers[0].strips[0].channelbag(slot)
def snapshot(fc):
    return {float(k.co.x):(tuple(k.co),tuple(k.handle_left),tuple(k.handle_right),k.interpolation,
                              k.handle_left_type,k.handle_right_type,k.type) for k in fc.keyframe_points}

def merge(study,out):
    assert digest(TRANS)==SHA and not out.exists() and out.parent.is_dir()
    original=digest(study)
    bpy.ops.wm.open_mainfile(filepath=str(study),load_ui=False)
    rig=bpy.data.objects['Angler | skeleton']
    st=next(s for t in rig.animation_data.nla_tracks for s in t.strips if s.name=='Pull')
    assert st.frame_start==245 and st.action_frame_start==1 and st.scale==1 and st.repeat==1
    ac=st.action;dst=bag(ac,st.action_slot)
    with bpy.data.libraries.load(str(TRANS),link=False) as (src,copy):
        assert 'Pull' in src.actions
        copy.actions=['Pull']
    ref=copy.actions[0]
    src=bag(ref,next(s for s in ref.slots if s.identifier==st.action_slot.identifier))
    for path in sorted(LEFT):
        for idx in range(4):
            f=dst.fcurves.find(path,index=idx);g=src.fcurves.find(path,index=idx)
            assert f is not None and g is not None and not f.modifiers and not g.modifiers
            w,t=snapshot(f),snapshot(g)
            assert all(i in w and i in t for i in (A,B))
            # Align quaternion sign as a whole; reject if layer boundary is not
            # the exact same pose. Do not guess corrective offsets at a join.
            def sign(i):
                a=[dst.fcurves.find(path,index=j).evaluate(i) for j in range(4)]
                b=[src.fcurves.find(path,index=j).evaluate(i) for j in range(4)]
                return 1 if sum(p*q for p,q in zip(a,b))>=0 else -1
            signs=(sign(A),sign(B))
            def cv(v,k):return (v[0],v[1]*k)
            keys={i:r for i,r in w.items() if A<=i<=B}
            for i,(co,l,r,*meta) in t.items():
                if A<i<B: continue
                k=signs[0 if i<=A else 1]
                if i in (A,B):
                    assert abs(w[i][0][1]-k*co[1])<.00003,(path,idx,i)
                    # Keep incoming wrap and outgoing transition tangents on
                    # opposite sides of each anchor.
                    wc,wl,wr,*wm=w[i];keys[i]=(wc,cv(l,k) if i==A else wl,wr if i==A else cv(r,k),*wm)
                else:keys[i]=(cv(co,k),cv(l,k),cv(r,k),*meta)
            f.keyframe_points.clear();f.keyframe_points.add(len(keys))
            for pt,i in zip(f.keyframe_points,sorted(keys)):
                co,l,r,interp,hl,hr,typ=keys[i]
                pt.co=co;pt.interpolation=interp;pt.type=typ
                pt.handle_left_type=hl;pt.handle_right_type=hr;pt.handle_left=l;pt.handle_right=r
            f.update()
    bpy.data.actions.remove(ref)
    s=bpy.context.scene;s.frame_set(s.frame_current)
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(out),compress=True)
    assert digest(study)==original and digest(TRANS)==SHA
    print('merged',out,digest(out),'from',original, SHA)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--study',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    args=p.parse_args(sys.argv[sys.argv.index('--')+1:])
    merge(args.study.resolve(),args.output.resolve())
