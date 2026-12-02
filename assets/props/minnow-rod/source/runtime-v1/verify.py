"""Metrics from final GLB accessors, independent of Blender's glTF importer.

Also compares evaluated source surfaces and GLB surfaces using bijective
position registration for unchanged Angler meshes and BVHs for the rod.
"""
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from export import (AUTHOR, AUTHOR_SHA, ATLAS, C, CLIPS, EQ, EQ_ROD, GATE, HANG,
                    PIGMENTS, RIG, SHA, SOLO_ROD, SOURCE, frame, inventory,
                    names, safe_output, select_scene, sha)
from glb import GLB

ZTOY = np.array(C)[:3,:3]
PADS = ["Digit %d • tip.001"%i for i in range(4)]+["Thumb • exposed tip.001"]
RIGHT = [n.removesuffix(".001") for n in PADS]
KNOB = "Single winding knob.001"
CORK = "Cork profile proxy.001"
BLANK = "Blank | bowed taper.001"
FEED = "Line | spool to tip guide.001"
BEARING = "Minnow rough | Knob bearing"
CLOTH = ["Hood • rolled throat 1", "Sleeve • folded cotton.001"]
GEAR = ["Crank lever.001","External bail arch.001","Spool | stepped flange.001",FEED]
SOLO_PARTS = ["Butt cap","Cork profile proxy","Blank | bowed taper","External bail arch",
              "Line | spool to tip guide","Guide 1 | open ring","Lure | single hook",
              "Lure | forked tail","Lure | dorsal fin","Lure | eye proxy -1",
              "Lure | plump fish proxy","Spool | stepped flange","Single winding knob"]


class Playback:
    """glTF standard STEP/LINEAR, quaternion slerp, TRS hierarchy, morph then LBS."""
    def __init__(self,path):
        self.g = GLB(path)
        self.d = d = self.g.doc
        self.ns = names(d)
        self.nodes = d["nodes"]
        self.bind = []
        self.meshes = {}
        self.anims = {}
        self.skins = [(s["joints"],self.g.array(s["inverseBindMatrices"]).reshape(-1,4,4).transpose(0,2,1))
                      for s in d.get("skins",[])]
        self.parents = {c:i for i,o in enumerate(self.nodes) for c in o.get("children",[])}
        self.roots = d["scenes"][d.get("scene",0)]["nodes"]
        for idx,o in enumerate(self.nodes):
            assert "matrix" not in o
            self.bind.append([o.get("translation",(0,0,0)),o.get("rotation",(0,0,0,1)),
                              o.get("scale",(1,1,1)),o.get("weights",())])
            if "mesh" not in o:
                continue
            m = d["meshes"][o["mesh"]]
            if "weights" not in o:
                self.bind[-1][3] = m.get("weights",())
            self.meshes[idx] = []
            for p in m["primitives"]:
                a = {name:self.g.array(i) for name,i in p["attributes"].items()}
                shapes = [self.g.array(x["POSITION"]) for x in p.get("targets",[])]
                faces = self.g.array(p["indices"]).reshape(-1,3).astype(int)
                self.meshes[idx].append((a,shapes,faces))
        for clip in d.get("animations",[]):
            tv = []
            dest = set()
            for ch in clip["channels"]:
                s = clip["samplers"][ch["sampler"]]
                path = ch["target"]["path"]
                i = ch["target"]["node"]
                assert (i,path) not in dest
                dest.add((i,path))
                t = self.g.array(s["input"]).ravel()
                assert t[0]==0 and np.all(np.diff(t)>0)
                v = self.g.array(s["output"]).reshape(len(t),-1)
                tv.append((i,("translation","rotation","scale","weights").index(path),
                           t,v,s.get("interpolation","LINEAR")))
            self.anims[clip["name"]] = tv

    def set(self,label=None,t=None):
        self.local = [a.copy() for a in self.bind]
        for i,p,ts,v,kind in self.anims.get(label,[]):
            k = int(np.searchsorted(ts,np.float64(t),side="right"))-1
            if k<0:
                val = v[0]
            elif k>=len(ts)-1 or kind=="STEP":
                val = v[k]
            else:
                assert kind=="LINEAR"
                x = (t-float(ts[k]))/(float(ts[k+1])-float(ts[k]))
                if p==1:
                    quat = lambda a: Quaternion((a[3],a[0],a[1],a[2])).normalized()
                    q = quat(v[k]).slerp(quat(v[k+1]),x)
                    val = (q.x,q.y,q.z,q.w)
                else:
                    val = v[k]*(1-x)+v[k+1]*x
            self.local[i][p] = val
        self.world = [None]*len(self.nodes)
        def visit(i, p):
            t,q,s,_ = self.local[i]
            self.world[i] = p@np.asarray(Matrix.LocRotScale(t,Quaternion((q[3],q[0],q[1],q[2])),s))
            for c in self.nodes[i].get("children",[]):
                visit(c,self.world[i])
        for i in self.roots:
            visit(i,np.eye(4))
        self.sw = {}

    def matrix(self,name):
        return self.world[self.ns[name]]

    def verts(self,name):
        i = self.ns[name]
        o = self.nodes[i]
        vs, fs, count = [],[],0
        for a,shapes,faces in self.meshes[i]:
            v = a["POSITION"]
            if shapes:
                v = v + np.einsum("i,ivk->vk",self.local[i][3],shapes)
            h = np.column_stack((v,np.ones(len(v))))
            if "skin" in o:
                si = o["skin"]
                if si not in self.sw:
                    joints, inv = self.skins[si]
                    self.sw[si] = np.array([self.world[j] for j in joints])@inv
                w = self.sw[si]
                v = np.zeros_like(v)
                for g in range(4):
                    if f"JOINTS_{g}" not in a:
                        break
                    j, p = a[f"JOINTS_{g}"], a[f"WEIGHTS_{g}"]
                    v += np.einsum("vjkl,vl,vj->vk",w[j,:,:][:,:,:3,:],h,p)
            else:
                v = h@self.world[i][:3,:].T
            vs.append(v)
            fs.append(faces+count)
            count+=len(v)
        return np.concatenate(vs),np.concatenate(fs)


def source_mesh(o,dg):
    ev = o.evaluated_get(dg)
    m = ev.to_mesh()
    m.calc_loop_triangles()
    vs = np.empty((len(m.vertices),3),np.float32)
    faces = np.empty((len(m.loop_triangles),3),np.int32)
    m.vertices.foreach_get("co",vs.ravel())
    m.loop_triangles.foreach_get("vertices",faces.ravel())
    mt = np.array(C @ ev.matrix_world)
    ev.to_mesh_clear()
    return vs@mt[:3,:3].T+mt[:3,3],faces


def tree(data):
    return BVHTree.FromPolygons(*data,all_triangles=True)


def near(data,t):
    v,f = data
    xyz = v[f]
    sample = np.concatenate([v,xyz.mean(axis=1),((xyz+xyz[:,[1,2,0],:])*.5).reshape(-1,3)])
    return max(t.find_nearest(x)[3] for x in sample)


def hausdorff(a,b):
    return max(near(a,tree(b)),near(b,tree(a)))


def cloud(a,b):
    tree = KDTree(len(a))
    for i,x in enumerate(a):
        tree.insert(x,i)
    tree.balance()
    return max(tree.find(x)[2] for x in b)


def contact_axis(data, hits, local, rod, source_rings=None):
    """Approximate pad direction using centroids of the actual crossing faces."""
    v, f = data
    p = v[f[sorted(set(b for _, b in hits))]].mean(axis=(0,1))
    o = local[:3,:3]@p+local[:3,3]
    if rod==KNOB:
        ray = o[:2]  # crank bearing axis is local glTF -Z
    else:
        centers = source_rings
        x = np.interp(o[1],centers[:,1],centers[:,0])
        z = np.interp(o[1],centers[:,1],centers[:,2])
        ray = np.array([o[0]-x,o[2]-z])
    return ray/max(np.linalg.norm(ray),1e-9)


def angle(a,b):
    return math.degrees(math.acos(np.clip(a@b,-1.,1.)))


def peak(dst,name,value,f):
    v=float(value)
    if name not in dst or v>dst[name][0]:
        dst[name]=[v,f]


def images(p):
    return {i.get("name",str(idx)):hashlib.sha256(p.g.view(i["bufferView"])).hexdigest()
            for idx,i in enumerate(p.d["images"])}


def footprint(p):
    rows = {}
    for i,d in zip(range(len(p.nodes)),p.nodes):
        name = d["name"]
        if "mesh" not in d:
            continue
        if name.removesuffix(".001") not in SOLO_PARTS:
            continue
        (attrs,shapes,faces), = p.meshes[i]
        if uv := attrs.get("TEXCOORD_0",np.zeros((0,2))).tolist():
            a=np.asarray(uv)
            ar=np.abs(np.linalg.det(a[faces][:,1:,:]-a[faces][:,:1,:]))/2
            rows[name]={"UV01_bounds":[list(a.min(axis=0)),list(a.max(axis=0))],
                        "nondegenerate_UV_triangles":int(np.count_nonzero(ar>1e-12)),
                        "exported_vertices":len(a)}
            assert a.min()>=0 and a.max()<=1 and rows[name]["nondegenerate_UV_triangles"]
    return rows


def audit(solo,eq,output):
    assert sha(SOURCE)==SHA and sha(AUTHOR)==AUTHOR_SHA
    p, q = Playback(solo), Playback(eq)
    sr, er = inventory(p.g,SOLO_ROD), inventory(q.g,EQ_ROD)
    for report,path,player in ((sr,solo,p),(er,eq,q)):
        report.update({"sha256":sha(Path(path)),"images":images(player),"sample_UVs":footprint(player)})
        report["materials"] = player.d["materials"]
    assert not p.anims and list(q.anims)==list(CLIPS)
    assert set(p.ns)=={SOLO_ROD,"Hanging set | tip departure",*sr["parts"]}
    assert {r["triangles"] for r in sr["parts"].values()}=={r["triangles"] for r in er["parts"].values()}
    assert q.nodes[q.parents[q.ns["Rod | grip socket"]]]["name"]=="hand.R"
    assert q.nodes[q.parents[q.ns[EQ_ROD]]]["name"]=="Rod | grip socket"
    assert len(q.nodes[q.ns[GATE]]["children"])==8
    anim = {}
    trackset=None
    for label,tracks in q.anims.items():
        first,last=CLIPS[label]
        lengths=Counter()
        tracks_key = {(i,pth) for i,pth,*_ in tracks}
        assert trackset is None or tracks_key==trackset
        trackset=tracks_key
        for i,pth,t,v,kind in tracks:
            assert abs(float(t[-1])-(last-first)/24)<2e-7
            lengths[len(t)]+=1
            if pth==1:
                assert np.max(abs(np.linalg.norm(v,axis=1)-1))<2e-6
            if pth==2:
                assert kind=="STEP" and i==q.ns[GATE]
        pressure = {}
        for n in CLOTH:
            track,=[x for x in tracks if x[0]==q.ns[n] and x[1]==3]
            vv=track[3]
            assert bool(np.max(vv)>0)==(label=="Pull")
            pressure[n]=vv.max(axis=0).tolist()
        anim[label]={"channels":len(tracks),"channel_scalar_counts":dict(sorted(lengths.items())),
                     "duration":float(tracks[0][2][-1]),"source_frames":[first,last],
                     "pressure_max":pressure,"weight_nodes":{
                         q.nodes[i]["name"]:q.d["meshes"][q.nodes[i]["mesh"]]["extras"]["targetNames"]
                         for i,pth,*_ in tracks if pth==3}}
    jump=[]
    for label, t, vis in [("Pull",1.677,0),("Cast",1.24999999,1),("Cast",1.25,0),
                          ("Reel",1.11,0),("Cast",.7483,1),("Pull",2.329,0),
                          ("Cast",1.621,0),("Reel",.317,0),("Cast",0,1)]:
        q.set(label,t)
        gate = q.local[q.ns[GATE]][2]
        assert np.array_equal(gate,[vis]*3)
        assert np.linalg.norm(q.matrix(FEED)[:3,0])>.999
        jump.append([label,t,vis])
    q.set("Reel",0); a=np.asarray(q.world)
    q.set("Reel",1.5); b=np.asarray(q.world)
    assert np.max(abs(a-b))<2e-6
    seam=float(np.max(abs(a-b)))
    p.set()
    extent= [p.verts(n)[0] for n in ("Butt cap","Blank | bowed taper")]
    axis=float(extent[1][:,1].max()-extent[0][:,1].min())
    assert abs(axis-3.55)<.00001 and np.array_equal(p.matrix(SOLO_ROD),np.eye(4))
    sr["axis_span_Y"] = axis
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE),load_ui=False)
    solo_s=select_scene("01 | Minnow standalone")
    dg=bpy.context.evaluated_depsgraph_get()
    sr["sampled_surface_delta_BU"]={n:hausdorff(source_mesh(solo_s.objects[n],dg),p.verts(n))
                                   for n in SOLO_PARTS}

    scene=select_scene(EQ)
    extrema, sign_stats, alignment, opposition, clearance = {}, {}, {}, {}, {}
    watched = {KNOB,CORK,BLANK,FEED,*PADS,*RIGHT,*CLOTH}
    counts=Counter()
    for label,(first,last) in CLIPS.items():
        fs = {i/4 for i in range(first*4,last*4+1)}
        for a,b in ({"Cast":[(29,31),(41,43),(47,49)],"Reel":[(81,117)],
                     "Pull":[(252,255),(286,290),(300,303)]}[label]):
            # Offset by half of a 1/32 frame (not just the baked keys).
            fs.update(i/32+1/64 for i in range(a*32,b*32))
        for f in sorted(fs):
            counts[label]+=1
            q.set(label,(f-first)/24)
            frame(scene,f); dg=bpy.context.evaluated_depsgraph_get()
            for name in [EQ_ROD,BEARING,*(f"Minnow rough | Flex guide {i}" for i in range(1,5))]:
                x=np.array(C@scene.objects[name].evaluated_get(dg).matrix_world@C.transposed())
                peak(extrema,label+" | "+name+" origin",np.linalg.norm(x[:3,3]-q.matrix(name)[:3,3]),f)
            src={n:source_mesh(scene.objects[n],dg) for n in watched}
            rtm={n:q.verts(n) for n in watched}
            for n in (*PADS,*RIGHT,*CLOTH):
                peak(extrema,label+" | "+n+" vertices",cloud(src[n][0],rtm[n][0]),f)
            strees={n:tree(src[n]) for n in watched}
            rt_trees={n:tree(rtm[n]) for n in watched}
            for n,pads,active in ((CORK,RIGHT,True),(KNOB,PADS[::4],label=="Reel" or label=="Pull" and f>=299),
                                  (BLANK,PADS,label=="Pull" and 255<=f<=287)):
                if not active:
                    continue
                bt0,bt1=strees[n],rt_trees[n]
                rays = [[],[]]
                ref=BEARING if n==KNOB else EQ_ROD
                qref=np.linalg.inv(q.matrix(ref))
                eref=np.linalg.inv(np.array(C@scene.objects[ref].evaluated_get(dg).matrix_world@C.transposed()))
                if n==BLANK:
                    v=src[BLANK][0]
                    centers=(v@eref[:3,:3].T+eref[:3,3]).reshape(55,10,3).mean(axis=1)
                for pad in pads:
                    st=sign_stats.setdefault(label+" | "+n+" × "+pad,Counter())
                    h0=bt0.overlap(strees[pad])
                    h1=bt1.overlap(rt_trees[pad])
                    st.update({"samples":1,"source":int(bool(h0)),"runtime":int(bool(h1)),
                               "lost":int(bool(h0) and not h1),"added":int(bool(h1) and not h0)})
                    if h0 and not h1:
                        peak(extrema,label+" | last lost contact "+n+" × "+pad,f,f)
                    if n!=CORK:
                        for arr,data,h,r in ((rays[0],src[pad],h0,eref),(rays[1],rtm[pad],h1,qref)):
                            if h:
                                arr.append(contact_axis(data,h,r,n,centers if n==BLANK else None))
                if n!=CORK and all(len(a)==len(pads) for a in rays):
                    for side,arr in zip(("source","runtime"),rays):
                        stack=np.mean(arr[:-1],axis=0)
                        dot=angle(stack/np.linalg.norm(stack),arr[-1])
                        row=opposition.setdefault(label+" | "+n+" | "+side,{"min":[180.,None],"max":[0.,None],"samples":0})
                        row["samples"]+=1
                        if dot<row["min"][0]: row["min"]=[dot,f]
                        if dot>row["max"][0]: row["max"]=[dot,f]
            if label=="Pull" and (250<=f<=255 or 286<=f<=294):
                for gear in GEAR:
                    stree=tree(source_mesh(scene.objects[gear],dg))
                    rtree=tree(q.verts(gear))
                    for pad in PADS:
                        z=clearance.setdefault(pad+" × "+gear,Counter())
                        h0=bool(stree.overlap(strees[pad])); h1=bool(rtree.overlap(rt_trees[pad]))
                        z.update({"samples":1,"source":int(h0),"runtime":int(h1),
                                  "lost":int(h0 and not h1),"added":int(h1 and not h0)})
            if f%1==0:
                for n in (KNOB,CORK,BLANK,FEED):
                    peak(extrema,label+" | "+n+" surface",hausdorff(src[n],rtm[n]),f)
            # Guide origin should remain at feed center: each section has 4
            # sampled extrema from the original tube, center recovered by mean.
            v=rtm[FEED][0]
            for i in range(1,5):
                origin = q.matrix(f"Minnow rough | Flex guide {i}")[:3,3]
                order = np.argsort(np.linalg.norm(v-origin,axis=1))
                a = []
                for k in order:
                    if not any(np.linalg.norm(v[k]-p)<1e-6 for p in a):
                        a.append(v[k])
                    if len(a)==4:
                        break
                peak(alignment,str(i),np.linalg.norm(np.mean(a,axis=0)-origin),f)
        print(label, counts[label], "audited source-to-runtime poses",flush=True)
    er.update({"tracks":anim,"switch_steps":jump,"reel_wrap_matrix_max":seam,"samples":counts,
               "extrema_BU_and_source_frame":extrema,"contact_overlap_counts":sign_stats,
               "pad_opposition_deg_contact_centroid_proxy":opposition,
               "pull_transit_gear_pad_crossings":clearance,
               "guide_feed_center_max_BU_and_source_frame":alignment})
    safe_output(output).write_text(json.dumps({"solo":sr,"equipped":er},ensure_ascii=False,indent=2)+"\n")
    assert all(not x["lost"] for k,x in sign_stats.items()
               if (k.startswith("Reel") and KNOB in k) or (k.startswith("Pull") and BLANK in k)
               or CORK in k), "Lost authored grip (see metrics)"
    assert max(v[0] for k,v in extrema.items() if k.endswith(" vertices"))<.00005, "Deformation drift (see metrics)"


if __name__=="__main__":
    audit(*sys.argv[sys.argv.index("--")+1:])
