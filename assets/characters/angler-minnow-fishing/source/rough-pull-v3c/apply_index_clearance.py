"""Give the left index a brief 4° tuck around the line on the inbound reach.
Apply to a NEW copy of the approved-clock shoulder component; neither a
driver nor a shape is added. Only four quarter-frame key values change per
channel (and their handles); the angular offset vanishes before seating.
"""
import math, sys
from pathlib import Path
import bpy
from mathutils import Quaternion as Q,Vector as V
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'rough-pull-wrap-study'))
from apply_wrap import SCENE,RIG,pull_bag,selected_scene
def bump(f):
    u=max(0.,min((f-253.125)/.38,(254.09375-f)/.39,1.))
    return u*u*(3-2*u)
def apply(source,dst):
    assert not dst.exists() and source!=dst
    bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False)
    scene=selected_scene(SCENE);bag=pull_bag(scene.objects[RIG]);path='pose.bones["digit1.L"].rotation_quaternion'
    curves=[bag.fcurves.find(path,index=i) for i in range(4)]
    def desired(t):
        q=Q([fc.evaluate(t) for fc in curves]); return q@Q(V((1,0,0)),math.radians(-4*bump(t+244)))
    rows={}
    for f in (253.25,253.5,253.75,254):
        t=f-244;h=1/512
        q=desired(t);l=desired(t-h);r=desired(t+h);rows[t]=(q,[(v-u)/(2*h) for u,v in zip(l,r)])
    for j,fc in enumerate(curves):
        for k in fc.keyframe_points:
            if k.co.x not in rows:continue
            t=k.co.x;q,ds=rows[t];lt=k.handle_left.x;rt=k.handle_right.x
            assert k.handle_left_type=='FREE' and k.handle_right_type=='FREE'
            k.co.y=q[j]; k.handle_left=(lt,q[j]+ds[j]*(lt-t));k.handle_right=(rt,q[j]+ds[j]*(rt-t))
        fc.update()
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(dst),compress=True)
if __name__=='__main__':
    src,out=sys.argv[sys.argv.index('--')+1:]
    apply(Path(src).resolve(),Path(out).resolve())
