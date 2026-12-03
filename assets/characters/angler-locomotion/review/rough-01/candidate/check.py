"""Check the written rough GLB against accepted geometry; optionally produce still sheets."""
from collections import Counter, defaultdict
import copy
import hashlib
import json
import math
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

import bpy as b
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Vector as V
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build import COUNTS, DIR, GLB, PACE, SOURCE, Z_UP
from audit import Export, Shape, SHEET, parts, side

CANDIDATE = DIR/"angler-locomotion-rough.glb"
WALK_PACE = 1.782
STANCE = {"Walk": ((1,18),(17,34)), "Run": ((1,5),(9,13)), "Sprint": ((1,4),(7,10))}
SOURCE_COUNT = {**COUNTS, "Idle": 72}


def read_glb(path):
    raw = path.read_bytes()
    size = struct.unpack_from("<I",raw,12)[0]
    return json.loads(raw[20:20+size]),raw[28+size:]


def variant(control):
    r = copy.copy(control)
    r.doc,r.buf = read_glb(CANDIDATE)
    r.anim={}
    for clip in r.doc["animations"]:
        channels=[]
        for ch in clip["channels"]:
            target,sa=ch["target"],clip["samplers"][ch["sampler"]]
            channels.append((target["node"],target["path"],r.access(sa["input"]).ravel(),r.access(sa["output"]),
                             sa.get("interpolation","LINEAR")))
        r.anim[clip["name"]]=channels
    return r


def cast_entry(control, rough):
    """Pose-only snap proxy at the same facing/origin; actual input is a separate review."""
    fish = copy.copy(control)
    path = DIR.parents[3]/"angler-minnow-fishing/export/runtime-v2/angler-minnow-fishing.glb"
    fish.doc,fish.buf = read_glb(path)

    def global_joints(export, clip, frame=None):
        nodes=copy.deepcopy(export.doc["nodes"])
        tracks=next(q for q in export.doc["animations"] if q["name"]==clip)
        for ch in tracks["channels"]:
            idx,p=ch["target"]["node"],ch["target"]["path"]
            if p not in ("translation","rotation","scale"):
                continue
            sa=tracks["samplers"][ch["sampler"]]
            t=export.access(sa["input"]).ravel()
            values=export.access(sa["output"])
            # Use exact keyed frames here. Gait control phase and four Idle checks are keyed.
            i=int(np.argmin(abs(t-frame)))
            assert abs(t[i]-frame)<1e-6 or sa.get("interpolation","LINEAR")=="STEP"
            nodes[idx][p]=values[i]
        by={}
        parent={c:i for i,n in enumerate(nodes) for c in n.get("children",[])}

        def node(i):
            if i not in by:
                n=nodes[i]
                assert "matrix" not in n
                local=Matrix.LocRotScale(V(n.get("translation",(0,0,0))),export.quaternion(n.get("rotation",(0,0,0,1))),
                                         V(n.get("scale",(1,1,1))))
                by[i]=node(parent[i])@local if i in parent else local
            return by[i]
        return {nodes[j]["name"]:node(j) for j in export.doc["skins"][0]["joints"]}

    target=global_joints(fish,"Cast",0)
    original=global_joints(control,"Walk",17/24)
    bones=("hips","chest","head","foot.L","foot.R","hand.L","hand.R")
    dist=lambda a,b_: (a.translation-b_.translation).length
    result={"held":{n:dist(original[n],target[n]) for n in bones},"idle":{}}
    for t in (0,.75,1.5,2.25,3.):
        idle=global_joints(rough,"Idle",t)
        result["idle"][str(t)]={n:dist(idle[n],target[n]) for n in bones}
    return result


def setup():
    b.ops.wm.open_mainfile(filepath=str(SOURCE))
    s=b.context.scene
    rig=b.data.objects["Angler | skeleton"]
    obj=[o for o in s.objects if o.type=="MESH" and o.parent==rig and o.users_collection[0].name[:2] in ("05","06","07")]
    topo={}
    for o in obj:
        o.data.calc_loop_triangles()
        close=set(Counter(k for p in o.data.polygons for k in p.edge_keys).values())=={2}
        topo[o.name]=([tuple(t.vertices) for t in o.data.loop_triangles],close)
    controls=Export(obj)
    rough=variant(controls)
    return s,rig,obj,topo,controls,rough


def immutable(c,r):
    a, z=c.doc,r.doc
    assert set(a)==set(z)
    for key in a:
        if key in ("animations","buffers","accessors","bufferViews"):
            continue
        assert a[key]==z[key], key
    for key in ("accessors","bufferViews"):
        assert a[key]==z[key][:len(a[key])], key
    assert r.buf[:len(c.buf)]==c.buf
    assert list(r.anim)==[*c.anim,"Idle"]
    leg=("thigh.", "shin.", "foot.")
    arm=("upper_arm.", "forearm.", "hand.")
    diffs = {}
    for clip, tracks in r.anim.items():
        nmax=0
        endpoints=0.
        old={(n,p):(t,vals,interp) for n,p,t,vals,interp in c.anim.get(clip,[])}
        output=[]
        assert len(tracks)==93 and len({(n,p) for n,p,*_ in tracks})==93
        for n,p,t,vals,interp in tracks:
            assert abs(float(t[-1])-SOURCE_COUNT[clip]/24)<1e-6 and t[0]==0, (clip,n,p,t)
            assert np.all(np.diff(t)>0)
            delta = min(np.max(abs(vals[0]-vals[-1])),np.max(abs(vals[0]+vals[-1]))) if p=="rotation" else np.max(abs(vals[0]-vals[-1]))
            endpoints=max(endpoints,float(delta))
            nmax=max(nmax,len(t))
            if clip=="Idle":
                continue
            ot,ov,oi=old[n,p]
            if interp==oi and np.array_equal(t,ot) and np.array_equal(vals,ov):
                continue
            name=r.nodes[n]["name"]
            assert p=="rotation" and (name.startswith(arm) or (clip!="Walk" and name.startswith(leg))), (clip,name,p)
            if name.startswith(leg):
                idx=np.searchsorted(t,ot)
                assert np.array_equal(t[idx],ot)
                assert np.max(np.minimum(np.max(abs(vals[idx]-ov),axis=1),np.max(abs(vals[idx]+ov),axis=1)))<1e-8
            output.append(name)
        assert endpoints<1e-5,(clip,endpoints)
        diffs[clip]=dict(changed_tracks=output, endpoint=endpoints, max_key_count=nmax)
    return diffs


def shapes(points,topo,keys):
    return {n:Shape(points[n],*topo[n]) for n in keys}


def penetration(a,b_):
    if np.any(a.high<b_.low) or np.any(b_.high<a.low):
        return 0,0.
    hits=len(a.bvh.overlap(b_.bvh))
    return hits,max(b_.deepest_vertex_of(a)[0],a.deepest_vertex_of(b_)[0])


def collision_groups(obj):
    target = {
        "R sheath": parts(obj,"Utility sheath"),
        "L case": parts(obj,"Tackle case"),
        "denim": parts(obj,"Denim"),
        "roll": parts(obj,"Turned cream cuff"),
        "thigh": parts(obj,"Leg • knee flex"),
        "belt trim": parts(obj,("Utility belt","Buckle","Belt •","Pouch •")),
    }
    hands = {s:parts(obj,("Fingerless palm","Digit","Thumb","Glove • squared","Arm • bending"),s) for s in "LR"}
    return hands,target


def collisions(r,obj,topo):
    hands,target=collision_groups(obj)
    keep={n for part in (hands,target) for group in part.values() for n in group}
    res={}
    for clip in r.anim:
        index=defaultdict(lambda:{"poses":0,"depth":0.,"at":None,"parts":None})
        for i in range(SOURCE_COUNT[clip]*4+1):
            frame=1+i*.25
            g = shapes(r.positions(clip,frame), topo, keep)
            for s in "LR":
                for name,group in target.items():
                    added=False
                    for na in hands[s]:
                        for nb in group:
                            hits, d=penetration(g[na],g[nb])
                            if hits or d:
                                row=index[f"{s} to {name}"]
                                if not added:
                                    row["poses"]+=1
                                    added=True
                                if d>row["depth"] or row["at"] is None:
                                    row.update(depth=d,at=frame,parts=[na,nb])
        res[clip]=dict(index)
        print("Meshed hand check",clip,res[clip],flush=True)
    return res


def contact_anchors(r,obj,topo):
    hands,target=collision_groups(obj)
    picks = (("Walk",27.5,"L"),("Walk",11.25,"L"),("Walk",10.25,"R"),("Walk",23.75,"R"),
             ("Run",7.75,"R"),("Sprint",5.25,"R"),("Sprint",3.25,"R"))
    summary={}
    for take,f,s in picks:
        part_names=hands[s]+sum(target.values(),[])
        q=shapes(r.positions(take,f),topo,set(part_names))
        hit={}
        for group,names in target.items():
            checks=[penetration(q[n],q[g]) for n in hands[s] for g in names]
            count=sum(n for n,d in checks)
            peak=max(d for n,d in checks)
            if peak or count:
                hit[group] = dict(crossing_pairs=count,depth=peak)
        summary[f"{take} f{f:g} {s}"]=hit
    return summary


def sole_stats(r,obj):
    soles={side(o):o.name for o in obj if o.name.startswith("Sole")}
    rr=copy.copy(r)
    rr.data={n:r.data[n] for n in soles.values()}
    result={}
    for clip in rr.anim:
        count=SOURCE_COUNT[clip]
        step=16 if clip=="Idle" else 32
        cycle={s:[] for s in soles}
        for z in range(count*step+1):
            f=1+z/step
            point=rr.positions(clip,f)
            for s,n in soles.items():
                cycle[s].append(np.array(point[n]))
        result[clip]={}
        for s,a in cycle.items():
            low=np.asarray(a)[:,:,2].min(axis=1)
            if clip=="Idle":
                motion=np.linalg.norm(np.array(a)-a[0],axis=2).max()
                assert motion<2e-5 and np.max(abs(low))<2e-5,(s,motion,low.min(),low.max())
                result[clip][s]={"min":float(low.min()),"max":float(low.max()),"point_motion":float(motion)}
                continue
            start,end=STANCE[clip][s=="R"]
            seq=np.array([a[i if i<=count*step else i%(count*step)] for i in range((start-1)*step,(end-1)*step+1)])
            lows=seq[:,:,2].min(axis=1)
            peak=[(1+z/step, float(low[z])) for z in range(len(low)) if z%(step//4)==0 and
                  (z/step+1 in (1.5, 2.25, 2.5, 4, 5, 7.5, 8.25, 9.5, 10, 13, 17.5))]
            val={"min":float(lows.min()),"min_at":start+int(np.argmin(lows))/step,
                 "max":float(lows.max()),"max_at":start+int(np.argmax(lows))/step,
                 "anchor_z":peak,"band_count":int(np.sum(np.abs(lows)<=.003)),
                 "stance":[start,end],"total_count":len(lows)}
            for skip,label in ((step,"key"),(1,"fine")):
                p=seq[:-skip:skip]
                q=seq[skip::skip]
                idx=np.argmin(p[:,:,2]+q[:,:,2],axis=1)
                pace=PACE.get(clip,WALK_PACE)
                slip=q[np.arange(len(idx)),idx,1]-p[np.arange(len(idx)),idx,1]-pace*skip/(24*step)
                val[label+"_max"]=float(max(abs(slip)))
                val[label+"_sum"]=float(sum(abs(slip)))
            result[clip][s]=val
    return result


def source_contact():
    """Candidate source measurements at stance keys and between keys, plus planted Idle."""
    b.ops.wm.open_mainfile(filepath=str(DIR/"angler-locomotion-rough.blend"))
    s=b.context.scene
    rig=b.data.objects["Angler | skeleton"]
    soles={side(o):o for o in s.objects if o.name.startswith("Sole")}
    vals={}
    for clip,n in SOURCE_COUNT.items():
        rig.animation_data.action=b.data.actions[clip]
        book=defaultdict(list)
        for i in range(n*8+1):
            f=1+i/8
            s.frame_set(int(f),subframe=f%1)
            dg=b.context.evaluated_depsgraph_get()
            for limb,o in soles.items():
                ob=o.evaluated_get(dg)
                book[limb].append(np.array([ob.matrix_world @ v.co for v in ob.data.vertices]))
        vals[clip]={}
        for limb,a in book.items():
            data=np.array(a)
            z=data[:,:,2].min(axis=1)
            if clip=="Idle":
                d=float(np.linalg.norm(data-data[0],axis=2).max())
                assert d<2e-5 and np.max(abs(z))<2e-5
                vals[clip][limb]=[d,float(z.min()),float(z.max())]
            else:
                lo,hi=STANCE[clip][limb=="R"]
                ran=(z[(lo-1)*8:(hi-1)*8+1] if hi<=n+1 else np.r_[z[(lo-1)*8:],z[1:(hi-n-1)*8+1]])
                vals[clip][limb]=[float(ran.min()),float(ran.max())]
    return vals


def render_comparison(scene, rig, objs, topo, control, rough):
    color_path = str(DIR/"angler-locomotion-rough.blend")
    # For hands/feet, render the baked GLB vertices with the source UVs and identical atlas.
    # Remaining body context comes from the corresponding pose of the accepted/rough source.
    specs = (
        ("walk-hand-ab.jpg", "WALK | accepted / rough — evaluated hand clearance", (
            ("Walk",27.5,(.56,-.24,1.57),(1,-.10,.13),1.64,"L hand, cuff and knee | R support, L swing"),
            ("Walk",11.25,(.64,.03,1.67),(1,-.40,.13),1.64,"L palm/gauntlet and case | L support, R swing"),
            ("Walk",10.25,(-.64,-.34,1.61),(-1,-.25,.13),1.64,"R fingers, denim/cuff and sheath | L support, R swing"),
            ("Walk",23.75,(-.63,-.21,1.60),(-1,-.50,.13),1.64,"R thumb and sheath | R support, L swing"),
        )),
        ("fast-hand-ab.jpg", "RUN / SPRINT | accepted / rough — fast arm recovery", (
            ("Run",7.75,(-.59,-.28,1.53),(-1,-.29,.16),1.76,"Run R fingertips against denim, airborne into R landing"),
            ("Sprint",5.25,(-.66,-.25,1.58),(-1,-.36,.19),1.80,"Sprint R fingertips and sheath, airborne into R landing"),
        )),
        ("foot-ab.jpg", "LOADED BOOT | accepted / rough — between-key floor contact", (
            ("Run",1.5,(.45,-.41,.26),(1,-.10,0),1.66,"L|loading heel, R swing"),
            ("Sprint",7.5,(-.43,-.41,.265),(-1,.13,0),1.66,"R|loading heel, L swing"),
            ("Sprint",8.25,(-.43,-.25,.26),(-1,.13,0),1.66,"R|in-bracket support, L swing"),
        )),
        ("idle-ab.jpg", "STANDING | held Walk f18 / authored quiet Idle", (
            ("Idle",1,(0,-.03,2.22),(-1,-1.60,.49),8.35,"start of Idle | two stationary soles"),
            ("Idle",37,(0,-.03,2.22),(1,-1.5,.41),8.35,"breathing crest | two stationary soles"),
        )),
    )
    def flat(name,rgb):
        m=b.data.materials.new(name)
        m.use_nodes=True
        ns=m.node_tree.nodes
        shader=ns.new("ShaderNodeEmission")
        shader.inputs[0].default_value=(*rgb,1)
        m.node_tree.links.new(shader.outputs[0],ns.get("Material Output").inputs["Surface"])
        return m

    def stage(path):
        b.ops.wm.open_mainfile(filepath=path)
        s=b.context.scene
        a=b.data.objects["Angler | skeleton"]
        for o in s.objects:
            if o.type=="MESH":
                o.hide_render=o.parent!=a
        ns=b.data.materials["Character • illustrated colour"].node_tree.nodes
        links=b.data.materials["Character • illustrated colour"].node_tree.links
        emit=ns.new("ShaderNodeEmission")
        links.new(next(n for n in ns if n.type=="TEX_IMAGE").outputs["Color"],emit.inputs["Color"])
        links.new(emit.outputs[0],next(n for n in ns if n.type=="OUTPUT_MATERIAL").inputs["Surface"])
        b.ops.mesh.primitive_plane_add(size=200,location=(0,0,.006))
        b.context.object.data.materials.append(flat("Diagnostic floor",(.62,.52,.345)))
        s.world.use_nodes=True
        s.world.node_tree.nodes.get("Background").inputs["Color"].default_value=(.28,.36,.4,1)
        s.render.engine="BLENDER_EEVEE_NEXT"
        s.eevee.taa_render_samples=16
        s.render.use_freestyle=False
        s.render.resolution_x,s.render.resolution_y,s.render.resolution_percentage=720,420,100
        s.render.image_settings.file_format="PNG"
        s.view_settings.view_transform="Standard"
        return s,a,s.camera

    with tempfile.TemporaryDirectory(dir="/tmp/opencode",prefix="angler-rough-ab-") as tmp:
        panels = {}
        for label, runtime, path in (("A  |  accepted", control, str(SOURCE)),("B  |  rough",rough,color_path)):
            s,a,cam=stage(path)
            for file, title, pairs in specs:
                for i,(clip,f,target,axis,scale,note) in enumerate(pairs):
                    showing = ("Idle",f) if clip=="Idle" and runtime is rough else (("Walk",18) if clip=="Idle" else (clip,f))
                    current,fr=showing
                    a.animation_data.action=b.data.actions[current]
                    s.frame_set(int(fr),subframe=fr%1)
                    points=runtime.positions(current,fr)
                    for n,pp in points.items():
                        obj=b.data.objects[n]
                        inverse=obj.matrix_world.inverted()
                        for v,p in zip(obj.data.vertices,pp):
                            v.co=inverse@p
                        obj.data.update()
                        for mod in obj.modifiers:
                            mod.show_viewport=mod.show_render=False
                    aim=V(target)
                    cam.location=aim+V(axis).normalized()*10
                    cam.rotation_euler=(aim-cam.location).to_track_quat("-Z","Y").to_euler()
                    cam.data.type="ORTHO"
                    cam.data.ortho_scale=scale
                    b.context.view_layer.update()
                    flags,guide=[],[]
                    if file=="foot-ab.jpg":
                        side, when=note.split("|")
                        sole=points[f"Sole • moulded arch notch .{side}"]
                        low=min(sole,key=lambda p:p.z)
                        for p,color in ((low,"magenta"),(V((low.x,low.y,.006)),"cyan")):
                            q=world_to_camera_view(s,cam,p)
                            flags.append((q.x,1-q.y,color))
                        for y in (target[1]-.78,target[1]+.78):
                            q=world_to_camera_view(s,cam,V((low.x,y,.006)))
                            guide.append((q.x,1-q.y))
                        caption=f"{side} {when}  |  sole min z {low.z:+.5f}"
                    else:
                        caption=note if clip!="Idle" or runtime is rough else "Two contact points in a held stride, not flat resting soles"
                    s.render.filepath=str(Path(tmp)/f"{file}-{label[0]}-{i}.png")
                    b.ops.render.render(write_still=True)
                    panels[file,i,label[0]]=(s.render.filepath,f"{label}  |  {current} f{fr:g}",caption,flags,guide)
        for file,title,pairs in specs:
            footnote=(
                "Magenta = lowest sampled sole vertex. Cyan = inset platform at z=0.006; target for gait contact is nominal z=0."
                if file=="foot-ab.jpg" else
                "Same camera, pose time and rigged surfaces from each GLB. Isolated platform; no gameplay blends or motion judgement."
                if file!="idle-ab.jpg" else
                "Baseline remains held at Walk f18. Idle panels use the same camera within each row. Playback review is still pending."
            )
            sequence=[panels[file,i,col] for i in range(len(pairs)) for col in "AB"]
            payload=json.dumps([file,title,footnote,sequence],ensure_ascii=False)
            subprocess.run(["python3","-c",SHEET,str(DIR),payload],check=True)


def main():
    s,r,objs,topo,c,k=setup()
    out={"sha256":hashlib.sha256(CANDIDATE.read_bytes()).hexdigest()}
    if "--stills-only" not in sys.argv:
        out["tracks"]=immutable(c,k)
        out["control_sole"]=sole_stats(c,objs)
        out["rough_sole"]=sole_stats(k,objs)
        assert out["control_sole"]["Walk"]==out["rough_sole"]["Walk"], "Walk sole changes"
        for take in ("Run","Sprint"):
            for limb in "LR":
                before,after=(out[key][take][limb] for key in ("control_sole","rough_sole"))
                assert after["min"]>before["min"] and after["band_count"]>before["band_count"], (take,limb,before,after)
                # Integer keys are tested bitwise in immutable(). A nominal f/24
                # seek lies roundoff away from its packed float key and can give
                # sub-microunit point deltas when the neighbouring slope changes.
                assert abs(after["key_max"]-before["key_max"])<2e-6 and after["fine_sum"]<before["fine_sum"], (take,limb,before,after)
        out["control_hand"]=collisions(c,objs,topo)
        out["rough_hand"]=collisions(k,objs,topo)
        out["hand_anchors"]={label:contact_anchors(g,objs,topo) for label,g in (("control",c),("rough",k))}
        out["cast_pose_proxy"]=cast_entry(c,k)
        out["rough_source_contact"]=source_contact()
        (DIR/"measurements.json").write_text(json.dumps(out,indent=2,sort_keys=True)+"\n")
    if "--stills" in sys.argv or "--stills-only" in sys.argv:
        render_comparison(*setup())


if __name__=="__main__":
    main()
