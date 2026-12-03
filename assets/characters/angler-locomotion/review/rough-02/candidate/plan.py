"""In-memory Idle parameter fit; independent browser replay decides the acceptance."""
import itertools
import json
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Vector as V
import numpy as np

sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from delta import open_locked, idle, Z_UP, prior, probe, HERE
from compare import rows,near_step


def main():
    m=open_locked()
    data=rows("candidate")
    soles={s:prior.sole_relative(m,s) for s in "LR"}
    held=m.source_world("Idle",1)
    landing=data[936]
    target=json.loads((probe.GAME/"candidate-run.json").read_text())["switches"][0]["afterInput"]
    eye,model,_=probe.camera(landing)
    gain=1/np.tan(np.radians(landing["camera"]["fov"])/2)
    ci=Matrix.Diagonal((gain,gain,1,1))@eye.inverted()
    target_local=Z_UP @ (model.inverted()@V(target["bones"]["handL"]["world"]))
    goal=probe.project(target_local,ci)
    print("Cast target and held:",target_local,held["hand.L"].translation,goal,flush=True)
    for u in (0,8,12,16,20,24,28):
        for e in (28,35,42,49,56):
            px=[]
            for f in range(1,74,3):
                pose=idle(m,m.source_world("Idle",f),(u,e,0.,0.,0.),soles)
                p=probe.project(pose["hand.L"].translation,ci)
                px.append(float(np.linalg.norm(np.asarray(p)-goal)))
            if min(px)<72.:
                print("cast",u,e,round(min(px),2),round(max(px),2),flush=True)
            elif (u,e) in ((8,35),(12,42),(16,49),(20,49)):
                print("cast modest",u,e,round(min(px),2),round(max(px),2),flush=True)
    rig=("root","hips","thigh.R","shin.R","foot.R")
    freeze={}
    for tick in (582,583,837,838):
        r=data[tick]
        ri=[m.runtime_local("Idle",1+r["rest"]["time"]*24)[m.index[n]].decompose() for n in rig]
        ru=[m.runtime_local("Run",1+r["clipTimes"][1]*24)[m.index[n]].decompose() for n in rig]
        from probe import camera
        _,mo,_=camera(r)
        y_to_w=Z_UP @ mo
        freeze[tick]=(ri,ru,r["movingWeight"],np.array(y_to_w))
    obj=next(o for o in bpy.context.scene.objects if o.name.startswith("Sole") and o.name.endswith(".R"))
    rsole=np.array([[*(Z_UP.inverted()@(obj.matrix_world@v.co)),1.] for v in obj.data.vertices])
    inv=m.inverse[m.joints.index(m.index["foot.R"])]

    def mixed_foot(w,tick):
        local,run,factor,mo=freeze[tick]
        base=Matrix.Identity(4)
        for i,n in enumerate(rig):
            tl,ql,sl=local[i]
            if n in ("thigh.R","shin.R","foot.R"):
                ql=m.sample_channels(n,w)[0][1]
            t,q,s=run[i]
            base=base @ Matrix.LocRotScale(tl.lerp(t,factor),ql.slerp(q,factor),sl.lerp(s,factor))
        return (rsole@inv.T@np.array(base).T@mo.T)[:,:3]
    joint=json.loads((probe.GAME/"candidate-run.json").read_text())["switches"][0]["afterInput"]["bones"]
    cast_foot=Z_UP @ (model.inverted()@V(joint["footR"]["world"]))
    print("R Cast and Idle foot",cast_foot,held["foot.R"].translation,flush=True)
    result=[]
    for x,y,a in itertools.product(np.linspace(-.11,.09,21),np.linspace(-.24,.08,33),np.linspace(-10,9,20)):
        w=idle(m,held,(0.,0.,x,y,a),soles)
        pp=[mixed_foot(w,t) for t in freeze]
        aa,bb=(near_step(*pp[i:i+2]) for i in (0,2))
        if aa is None or bb is None:
            continue
        b=[float(p[:,2].min()) for p in pp]
        result.append(dict(x=x,y=float(y),yaw=a,start=aa,stop=bb,low=b,cast=(cast_foot-w["foot.R"].translation).length,
                           cost=(aa/.63505-1)**2+(bb/.19478)**2+max(0.,abs(a)-5)*.002))
    pf=[r for r in result if r["start"]<.6351 and r["cast"]<=.25]
    for subset in (pf,[r for r in pf if r["y"]>=-.19 and abs(r["yaw"])<=7],
                   [r for r in result if r["start"]<.665 and r["cast"]<=.25 and r["y"]>=-.19]):
        print(*sorted(subset,key=lambda r:r["stop"])[:8],sep="\n")


if __name__=="__main__":
    main()
