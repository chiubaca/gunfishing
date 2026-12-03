"""Offline invariants and dense Idle checks on the written rough-02 pair."""
import hashlib
import json
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector as V

sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import delta
from delta import prior, probe, Z_UP, HERE
import check as oldcheck
from compare import rows


def arms_and_sole(candidate):
    oldcheck.CANDIDATE=delta.IN_GLB
    _,_,objects,topo,accepted,locked=oldcheck.setup()
    oldcheck.CANDIDATE=candidate
    new=oldcheck.variant(accepted)
    a,z=locked.doc,new.doc
    assert z["accessors"][:len(a["accessors"])]==a["accessors"]
    assert z["bufferViews"][:len(a["bufferViews"])]==a["bufferViews"]
    assert new.buf.startswith(locked.buf)
    for k in a.keys()-{"accessors","bufferViews","animations","buffers"}:
        assert a[k]==z[k], k
    takes={}
    for n,old in locked.anim.items():
        take=new.anim[n]
        assert len(old)==len(take)==93
        deltas=[]
        end=0.
        for (oi,op,ot,ov,os),(ni,np_,nt,nv,ns) in zip(old,take):
            assert (oi,op)==(ni,np_) and abs(nt[-1]-ot[-1])<1e-7
            err=np.max(abs(nv[0]-nv[-1]))
            if np_=="rotation":
                err=min(err,np.max(abs(nv[0]+nv[-1])))
            end=max(end,float(err))
            if os!=ns or not np.array_equal(ot,nt) or not np.array_equal(ov,nv):
                deltas.append((new.nodes[ni]["name"],np_))
        assert end<1e-5
        takes[n]={"endpoint":end,"tracks":deltas}
    # Retained locomotion clips must remain literally the same sampler records and bits.
    if delta.SWING is None:
        for n in ("Walk","Run","Sprint"):
            assert not takes[n]["tracks"], n
    else:
        assert not takes["Walk"]["tracks"] and not takes["Sprint"]["tracks"]

    new.anim={k:v for k,v in new.anim.items() if k in ["Idle"] or takes[k]["tracks"]}
    sole=oldcheck.sole_stats(new,objects)
    hand=oldcheck.collisions(new,objects,topo)
    result={"sha256":hashlib.sha256(candidate.read_bytes()).hexdigest(),"clips":takes,"sole":sole,"hand":hand}
    bdir=HERE/f"{delta.OUT_NAME}.blend"
    if candidate.stem==delta.OUT_NAME:
        bpy.ops.wm.open_mainfile(filepath=str(bdir))
        r=bpy.data.objects["Angler | skeleton"]
        r.animation_data.action=bpy.data.actions["Idle"]
        s=bpy.context.scene
        points={}
        max_shift={}
        max_abs_z={}
        max_parity=0.
        arm_parity=0.
        for i in range(72*8+1):
            f=1+i/8
            s.frame_set(int(f),subframe=f%1)
            dg=bpy.context.evaluated_depsgraph_get()
            if i%24==0:
                pose=new.positions("Idle",f)
                for name in ("Arm • bending loops.001","Glove • squared gauntlet.001","Fingerless palm.001"):
                    ob=bpy.data.objects[name].evaluated_get(dg)
                    xyz=np.array([ob.matrix_world@v.co for v in ob.data.vertices])
                    arm_parity=max(arm_parity,float(np.max(np.linalg.norm(xyz-np.array(pose[name]),axis=1))))
            for limb in "LR":
                ob=next(o for o in s.objects if o.name.startswith("Sole") and o.name.endswith("."+limb))
                ev=ob.evaluated_get(dg)
                xyz=np.array([ev.matrix_world@v.co for v in ev.data.vertices])
                floor=float(abs(xyz[:,2].min()))
                points.setdefault(limb,xyz)
                max_shift[limb]=max(max_shift.get(limb,0),float(np.linalg.norm(xyz-points[limb],axis=1).max()))
                max_abs_z[limb]=max(max_abs_z.get(limb,0),floor)
                if i%24==0:
                    max_parity=max(max_parity,float(np.max(np.linalg.norm(xyz-np.array(pose[ob.name]),axis=1))))
        assert max(max_shift.values())<2e-5 and max(max_abs_z.values())<2e-5 and max_parity<2e-5 and arm_parity<2e-5
        result["source_idle"]={"max_shift":max_shift,"max_abs_z":max_abs_z,"sole_key_parity":max_parity,
                               "left_arm_key_parity":arm_parity}
    return result


def cast_sweep(path):
    m=delta.open_locked()
    target=json.loads((probe.GAME/"candidate-run.json").read_text())["switches"][0]["afterInput"]
    eye, root,_=probe.camera(rows("candidate")[936])
    gain=1/np.tan(np.radians(41)/2)
    proj=Matrix.Diagonal((gain,gain,1,1))@eye.inverted()
    swap=("handL","handR","footL","footR")
    dst={n:probe.project(Z_UP @ (root.inverted()@V(target["bones"][n]["world"])),proj) for n in swap}
    doc,buf=delta.glb_data(path)
    m.doc,m.buf=doc,buf
    m.anim["Idle"]=[]
    idle=next(a for a in doc["animations"] if a["name"]=="Idle")
    for ch in idle["channels"]:
        n,p=(ch["target"][k] for k in ("node","path"))
        s=idle["samplers"][ch["sampler"]]
        m.anim["Idle"].append((n,p,m.access(s["input"]).ravel(),m.access(s["output"]),s.get("interpolation","LINEAR")))
    stats=[]
    for j in range(181):
        t=j/60
        g=m.source_world("Idle",1+t*24)
        at={}
        for n in swap:
            q=probe.project(g[n[:-1]+"."+n[-1]].translation,proj)
            at[n]=float(np.linalg.norm(np.asarray(q)-dst[n]))
        stats.append(at)
    return {n:{"min":min(r[n] for r in stats),"max":max(r[n] for r in stats),"at_t936_phase":stats[36][n]} for n in swap}


def blend_arm(path):
    """Left Idle-driven arm clearance in the logged starts and stops."""
    oldcheck.CANDIDATE=delta.IN_GLB
    _,_,objects,topo,accepted,_=oldcheck.setup()
    variants=[probe.Poses(accepted,"candidate",p) for p in (delta.IN_GLB,path)]
    hands,targets=oldcheck.collision_groups(objects)
    group=hands["L"]
    names=group+sum(targets.values(),[])
    ids=set(names)
    count=0
    detail={}
    for r in rows("candidate"):
        if r["model"]!="locomotion" or not .0001<r["movingWeight"]<.9999:
            continue
        count+=1
        hits=[]
        for v in variants:
            t=oldcheck.shapes(v.deform(v.pose(r),ids),topo,ids)
            pair={name:max(((*oldcheck.penetration(t[a],t[b]),a,b) for a in group for b in parts),key=lambda v:(v[1],v[0]))
                  for name,parts in targets.items()}
            hits.append({n:{"crossing_pairs":ct,"inside_depth":d,"parts":[a,b]}
                         for n,(ct,d,a,b) in pair.items() if ct or d})
        if any(hits):
            detail[r["tick"]]=hits
    return {"tested_input_ticks":count,"contacts_Rough01_vs_Rough02":detail}


if __name__=="__main__":
    filename=sys.argv[sys.argv.index("--")+1] if "--" in sys.argv else delta.OUT_NAME+".glb"
    file=HERE/filename
    result=arms_and_sole(file)
    result["projected_cast_pose_proxy"]={"rough01":cast_sweep(delta.IN_GLB),"candidate":cast_sweep(file)}
    if file.stem==delta.OUT_NAME or file.stem.startswith("trial-idle") or file.stem=="trial-armB":
        result["input_blend_arm"]=blend_arm(file)
    (HERE/(file.stem+"-validation.json")).write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result,indent=2))
