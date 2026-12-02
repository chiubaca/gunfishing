"""Read frozen GLB; sample each longest decoded clock interval at its midpoint.
Use styled .blend as reference, custom glTF evaluator and BVH contact primitives.
"""
import sys,json
from collections import Counter
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[3]/'source/runtime-v1'))
from verify import *

path,out=map(Path,sys.argv[sys.argv.index('--')+1:]); p=Playback(path)
bpy.ops.wm.open_mainfile(filepath=str(SOURCE),load_ui=False); s=select_scene(EQ)
parts=[p.nodes[i]['name'] for i in p.meshes if 'skin' in p.nodes[i]]
watch=sorted({p.nodes[i]['name'] for i in p.meshes if p.meshes[i][0][1] and 'skin' in p.nodes[i]}|set(PADS+RIGHT))
threshold=.00005; result={}; rig=s.objects[RIG]

def reg(a,b):
    k=KDTree(len(a))
    for i,x in enumerate(a): k.insert(x,i)
    k.balance()
    return np.array([k.find(x)[1] for x in b])

def verts_src(name,dg):
    ev=s.objects[name].evaluated_get(dg); m=ev.data
    data=np.empty((len(m.vertices),3),np.float32)
    m.vertices.foreach_get('co',data.ravel()); mat=np.array(C@ev.matrix_world)
    return data@mat[:3,:3].T+mat[:3,3]

for label,tracks in p.anims.items():
    first,last=CLIPS[label]; ts=max((tr[2].astype(float) for tr in tracks),key=len)
    grid={0.,(last-first)/24,*((ts[1:]+ts[:-1])*.5)}
    if label=='Cast': grid.update((f-first)/24 for f in (29.999,30.99999,31,31.00001,41.381,42.381,48.381))
    if label=='Pull': grid.update((f-first)/24 for f in (285.25,288.65625,289.,299.,300.015625))
    extrema={}; joint={}; count=Counter(); mismatches=[]; changes={}; prev={}; regs={}; slow=Counter(); fail=Counter(); pressure={}; bends={}; seam=[]; bearings=[]
    for t in sorted(grid):
        f=first+t*24; p.set(label,t); frame(s,f); dg=bpy.context.evaluated_depsgraph_get(); r=rig.evaluated_get(dg)
        names=parts if f==first or f==last or count['poses']%73==0 else watch
        count['poses']+=1
        count['all_skinned_poses']+=int(names is parts)
        for n in names:
            a=verts_src(n,dg); b=p.verts(n)[0]
            if n not in regs: regs[n]=(reg(a,b),reg(b,a))
            ai,bi=regs[n]
            d=float(np.sqrt(max(np.max(np.sum((a[ai]-b)**2,axis=1)),np.max(np.sum((a-b[bi])**2,axis=1)))))
            if d>=threshold:
                d=max(cloud(a,b),cloud(b,a)); slow[n]+=1
            if d>=threshold: fail[n]+=1
            peak(extrema,n,d,f)
        for i,pth,*_ in tracks:
            if pth!=0: continue
            n=p.nodes[i]['name']; m=p.world[i]
            ref=np.array(C@r.matrix_world@r.pose.bones[n].matrix if n in r.pose.bones else C@s.objects[n].evaluated_get(dg).matrix_world@C.transposed())
            peak(joint,n+' origin',np.linalg.norm(ref[:3,3]-m[:3,3]),f)
            peak(joint,n+' max rotation component',np.max(abs(ref[:3,:3]-m[:3,:3])),f)
        if label=='Reel':
            crank='Minnow rough | Crank at actual axle'; bearings.append(np.array(p.local[p.ns[crank]][1]))
            if t in (0,1.5): seam.append({n:p.verts(n)[0] for n in [*parts,*[p.nodes[i]['name'] for i in p.meshes if 'skin' not in p.nodes[i]]]})
        bones=['Minnow rough | Flex guide '+str(i) for i in range(1,5)]
        tip=p.matrix(bones[-1])[:3,3]; tip=(np.linalg.inv(p.matrix(EQ_ROD))@np.append(tip,1))[:3]
        for n in [BLANK,FEED,*CLOTH]:
            w=p.local[p.ns[n]][3]
            peak(pressure,n,max(w),f)
        peak(bends,'last guide | radial XZ',np.linalg.norm(tip[[0,2]]),f)
        if label=='Reel': contacts=[(KNOB,[PADS[0],PADS[-1]])]
        elif label=='Pull': contacts=[(KNOB,[PADS[0],PADS[-1]])]+([(BLANK,PADS)] if 255<=f<=287 else [])
        else: contacts=[]
        for target,pads in contacts:
            a=tree(source_mesh(s.objects[target],dg)); b=tree(p.verts(target))
            for n in pads:
                a0=bool(a.overlap(tree(source_mesh(s.objects[n],dg)))); b0=bool(b.overlap(tree(p.verts(n))))
                key=target+' | '+n
                count[key+' tests']+=1; count[key+' runtime intersects']+=b0
                if a0!=b0: mismatches.append([f,key,a0,b0])
                if target==KNOB and label=='Pull':
                    for tag,val in [('source',a0),('runtime',b0)]:
                        k=tag+' '+n
                        if prev.get(k)!=val: changes.setdefault(k,[]).append([f,val]); prev[k]=val
    row=dict(samples=count,vertex_delta=extrema,control_delta=joint,exact_fallback=slow,above_threshold=fail,contacts_mismatch=mismatches,pull_contact_changes=changes,morph_max=pressure,bend=bends)
    if label=='Reel':
        qq=np.array(bearings); dots=np.sum(qq[1:]*qq[:-1],axis=1)/(np.linalg.norm(qq[1:],axis=1)*np.linalg.norm(qq[:-1],axis=1))
        row['crank_total_arc_degrees']=float(np.degrees(2*np.arccos(np.clip(abs(dots),0,1))).sum())
        row['reel_surface_seam_BU']=max(float(np.linalg.norm(seam[1][n]-a,axis=1).max()) for n,a in seam[0].items())
    result[label]=row
    out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n'); print(label,len(grid), 'exceedances',fail,'mismatches',len(mismatches),flush=True)
if any(any(n in watch for n in x['above_threshold']) for x in result.values()): sys.exit(2)
