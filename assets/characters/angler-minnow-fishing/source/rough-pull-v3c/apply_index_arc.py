"""Two small digit1.L clearances, inactive in the held wrap.
Read a shoulder component or rounded-thumb base; write only a NEW file."""
from pathlib import Path
import sys,math,bpy
from mathutils import Vector,Quaternion
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'rough-pull-wrap-study'))
from apply_wrap import pull_bag,selected_scene,SCENE,RIG
def apply(source,target):
    assert source.is_file() and not target.exists()
    bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False)
    s=selected_scene(SCENE); bag=pull_bag(s.objects[RIG]);path='pose.bones["digit1.L"].rotation_quaternion'
    fc=[bag.fcurves.find(path,index=i) for i in range(4)]
    for lo,hi,center,radius,axis,deg in [(253.,254.25,253.58,.42,(-1,0,1),2.25),(288.25,289.,288.66,.26,(0,-1,0),1.5)]:
        def q_at(f):
            v=max(0.,1-abs((f-center)/radius));rot=math.radians(deg*v*v*(3-2*v))
            return Quaternion([c.evaluate(f-244) for c in fc])@Quaternion(Vector(axis).normalized(),rot)
        rows=[]
        for j in range(1,round((hi-lo)*32)):
            f=lo+j/32; h=1/2048; a=q_at(f-h);b=q_at(f+h)
            rows.append((f-244,q_at(f),[(v-u)/(2*h) for u,v in zip(a,b)]))
        for i,c in enumerate(fc):
            outside={pt.co.x:(tuple(pt.co),tuple(pt.handle_left),tuple(pt.handle_right)) for pt in c.keyframe_points if not lo-244<pt.co.x<hi-244}
            for t,q,ds in rows:
                k=c.keyframe_points.insert(t,q[i],options={'FAST'})
                k.interpolation='BEZIER';k.handle_left_type=k.handle_right_type='FREE'
                k.handle_left=(t-1/96,q[i]-ds[i]/96);k.handle_right=(t+1/96,q[i]+ds[i]/96)
            c.update()
            for pt in c.keyframe_points:
                t=pt.co.x
                if t in outside:
                    old,l,r=outside[t];pt.handle_left=l;pt.handle_right=r
                    # Shorten only the inward handle of splice anchors while
                    # preserving tangent slope. Outer segments remain identical.
                    if t==lo-244:pt.handle_right=(t+1/96,old[1]+(r[1]-old[1])/(r[0]-t)/96)
                    if t==hi-244:pt.handle_left=(t-1/96,old[1]-(old[1]-l[1])/(t-l[0])/96)
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)
if __name__=='__main__':
    src,dst=sys.argv[sys.argv.index('--')+1:]
    apply(Path(src).resolve(),Path(dst).resolve())
