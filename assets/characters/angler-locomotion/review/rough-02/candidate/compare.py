"""Read-only pose check for either trial/final runtime against the recorded schedule."""
from collections import defaultdict
import hashlib
import json
import math
import os
from pathlib import Path
import sys

import numpy as np
from mathutils import Matrix, Vector as V

sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import delta
import probe as p

GAME=p.GAME
HERE=delta.HERE
HANDS=("Walk","Run","Sprint","Idle")
ANCHORS=(315,316,317,318,607,608,609,610,627,628,629,648)


def rows(variant):
    return list(map(json.loads,(GAME/f"{variant}-samples.jsonl").read_text().splitlines()))


def near_index(before,after):
    if before is None or after is None:
        return None
    h = np.abs(before[:,2])+np.abs(after[:,2])
    mask=np.maximum(abs(before[:,2]),abs(after[:,2]))<=.03
    if not mask.any():
        return None
    return int(np.argmin(np.where(mask,h,np.inf)))


def near_step(before,after):
    i=near_index(before,after)
    return None if i is None else float(np.linalg.norm(after[i,:2]-before[i,:2]))


def world_sole(v,boot,row,s):
    n=boot[s].boot["sole"]
    points=v.deform(v.pose(row),[n])[n]
    a=row["yaw"]
    ct,st=math.cos(a),math.sin(a)
    pp=points@np.array(((ct,st,0),(-st,ct,0),(0,0,1)))
    return pp+np.asarray((row["root"][0],-row["root"][2],row["root"][1]))


def pair(a,g,tri,side):
    out={}
    for body in ("skin","sock","roll"):
        for shell in ("upper","collar"):
            out[body+"/"+shell]=len(p.wall_crossings(a[side],body,shell,g,tri))
    return out


def scanning(path, mode):
    _,variants,boots,tri=p.setup()
    old=variants["candidate"]
    new=p.Poses(old,"candidate",path)
    trace=rows("candidate")
    reftrace=rows("baseline")
    ans={"hash":hashlib.sha256(path.read_bytes()).hexdigest(),"swing":{},"support":{},
         "new_near_floor_swing":[],"patch_increases":[]}
    per=defaultdict(lambda:[0.,0.,0,0])
    for label,v,rr in (("accepted",variants["baseline"],reftrace),("rough01",old,trace),("trial",new,trace)):
        record={}
        for tick in (583,838):
            vals={}
            for s in "LR":
                a,b=(world_sole(v,boots,rr[i],s) for i in (tick-1,tick))
                locked_a,locked_b=(world_sole(old,boots,trace[i],s) for i in (tick-1,tick))
                j=near_index(locked_a,locked_b)
                vals[s]={"step":near_step(a,b),"index":near_index(a,b),"end_low":float(b[:,2].min()),
                         "same_rough01_index_step":None if j is None else float(np.linalg.norm(b[j,:2]-a[j,:2])),
                         "same_rough01_index_endpoints_y":None if j is None else [float(a[j,2]),float(b[j,2])]}
            record[str(tick)]=vals
        ans[label]={"recorded_pose_proxy":record}
    for t,r in enumerate(trace):
        if r["model"]!="locomotion" or (mode=="idle" and not (t<192 or t in (315,316,317,607,608,609))):
            continue
        a,b=(p.sample(v,boots,tri,r) for v in (old,new))
        for s in "LR":
            name=boots[s].boot["sole"]
            disp=float(np.max(np.linalg.norm(b[4][name]-a[4][name],axis=1)))
            # Keep track of same-tick contact changes, not new definitions that
            # exclude marginally lifted feet.
            if abs(a[2][s])<=.03 and r["movingWeight"]>=.999:
                support=ans["support"].setdefault(p.region(t),{"max_sole_point_delta":0,"at":None,"low_before":None,"low_after":None})
                if disp>support["max_sole_point_delta"]:
                    support.update(max_sole_point_delta=disp,at=[t,s],low_before=a[2][s],low_after=b[2][s])
            if disp<.00001 and t not in ANCHORS:
                continue
            strict=[]
            for entry in (a,b):
                v=p.strict_witnesses([u for u in entry[0] if u["side"]==s],boots,entry[4],tri)
                strict.append(v)
            before,after=(sum(q["pixels"] for q in v) for v in strict)
            if a[2][s]>.03 and b[2][s]<=.03 and r["movingWeight"]>=.999:
                ans["new_near_floor_swing"].append([t,s,p.region(t),a[2][s],b[2][s]])
            if after>before+.25:
                ans["patch_increases"].append([t,s,p.region(t),before,after])
            acc=per[p.region(t)]
            acc[0]+=before
            acc[1]+=after
            acc[2]+=before>0
            acc[3]+=after>0
            if t in ANCHORS or after>before+15:
                ans["swing"][f"{t}:{s}"]={"strict_area":[before,after],"sole_z":[a[2][s],b[2][s]],
                  "sole_change":disp,"crossings":[pair(boots,entry[4],tri,s) for entry in (a,b)],
                  "witnesses":[[p.choose_witness(vv)] if vv else [] for vv in strict]}
    ans["changed_tick_aggregates"]=dict(per)
    (HERE/(path.stem+"-check.json")).write_text(json.dumps(ans,indent=2)+"\n")
    print(json.dumps({k:v for k,v in ans.items() if k!="swing"},indent=2))
    for key in ("316:R","608:R"):
        v=ans["swing"][key]
        print(key, v["strict_area"], v["crossings"],v["sole_z"])


if __name__=="__main__":
    args=sys.argv[sys.argv.index("--")+1:]
    scanning(HERE/args[0],args[1] if len(args)>1 else "all")
