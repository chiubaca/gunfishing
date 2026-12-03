"""Stage only the two posterior uppers, verified against locked Trial B."""
from collections import Counter
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import struct
import sys

sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from gate import HERE, LOCKED, GLB, P, TO_G, locked, parts, proposal
from patch import layout
import bpy
import numpy as np

STEM = HERE/"angler-boot-flex-02"
FIELD = HERE/"field.json"
FIELD_SHA = "53e823970e8b039e2df5dbad5871e5f409ff3e635de123f9758c6110ffcfb2a6"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def unit(v):
    return v/np.linalg.norm(v)


def set_weights(o, w, ids):
    s = o.name[-1]
    for i in ids:
        for k, a in (("foot", 1.-w[i]), ("shin", w[i])):
            group = o.vertex_groups[k+"."+s]
            if a > 0:
                group.add([i], float(a), "REPLACE")
            else:
                group.remove([i])


def staged_normals(mesh, directions):
    """Keep tangent-space normals, including in the deformed Blender mesh."""
    target = np.asarray(directions)
    mesh.normals_split_custom_set(directions)

    def decoded():
        mesh.update()
        return np.asarray([n.vector for n in mesh.corner_normals])

    first = decoded()
    # Leave room for the pre-existing Blender/export normal rounding error.
    mask = np.linalg.norm(first-target,axis=1)>=.00004
    if mask.any():
        # Blender's short2 encoder can round away small corrections and
        # azimuths close to the fan reference. Read the actual Blender fan
        # basis via three known codes, then use atan2 for those corners.
        attr = mesh.attributes["custom_normal"]
        assert attr.domain=="CORNER" and attr.data_type=="INT16_2D"
        codes = np.empty((len(target),2),dtype=np.int32)
        attr.data.foreach_get("value",codes.ravel())

        def probe(a,b):
            attr.data.foreach_set("value",np.tile(np.array([a,b],dtype=np.int32),len(target)))
            return decoded()[mask]

        n = probe(0,0)
        n /= np.linalg.norm(n,axis=1,keepdims=True)
        x = probe(16384,0)
        y = probe(16384,8192)
        dot = lambda a,b: np.einsum("ij,ij->i",a,b)
        v = x-dot(x,n)[:,None]*n
        length = np.linalg.norm(v,axis=1)
        assert np.min(length)>1e-3
        u = v/length[:,None]
        q = np.cross(n,u)
        ref_a = np.arctan2(length,dot(x,n))*(32767/16384)
        ref_b = np.arctan2(dot(y,q),dot(y,u))*(32767/8192)
        alpha = np.arctan2(np.linalg.norm(np.cross(n,target[mask]),axis=1),dot(n,target[mask]))
        beta = np.arctan2(dot(target[mask],q),dot(target[mask],u))%(2*np.pi)

        def encode(angle,ref):
            # Positive angles past the reference use Blender's wrapped lane.
            assert np.min(ref)>0
            vals = angle/ref
            wrap = angle>ref
            vals[wrap] = (angle[wrap]-2*np.pi)/(2*np.pi-ref[wrap])
            return np.floor(vals*32767+.5).astype(np.int32)

        codes[mask,0] = encode(alpha,ref_a)
        codes[mask,1] = encode(beta,ref_b)
        attr.data.foreach_set("value",codes.ravel())
    err = float(np.linalg.norm(decoded()-target,axis=1).max())
    assert err<.00015, (mesh.name,err)
    return err,int(mask.sum())


def source(o, cfg, children):
    x,w,f,x2,w2,ff,owners,edges,j,changed = cfg
    d = o.data
    assert o.matrix_world.is_identity and not d.has_custom_normals and not d.shape_keys
    old_count = len(d.vertices)
    original_weights = [tuple((g.group, g.weight) for g in v.groups) for v in d.vertices]
    groups = tuple((g.name,g.lock_weight) for g in o.vertex_groups)
    active_group = o.vertex_groups.active_index
    fitted = set(changed)
    tris = {}
    for t in d.loop_triangles:
        tris.setdefault(t.polygon_index, []).append(t.index)
    polys = []
    normals = np.array([n.vector for n in d.corner_normals])
    uv_layers = {u.name:np.array([z.uv for z in u.data]) for u in d.uv_layers}
    directions = []
    paint = {u:[] for u in uv_layers}
    settings = []
    for p in d.polygons:
        ids = tris[p.index]
        settings0 = (p.use_smooth, p.material_index, p.select, p.hide)
        poly = [tuple(p.vertices)]
        if any(i in children for i in ids):
            poly = [t for i in ids for t in children.get(i,[tuple(f[i])])]
        lookup = dict(zip(p.vertices,p.loop_indices))
        for t in poly:
            polys.append(t)
            settings.append(settings0)
            for v in t:
                ii = [lookup[v]] if v < 285 else [lookup[k] for k in edges[v-285]]
                directions.append(unit(normals[ii].mean(axis=0)))
                for u, data in uv_layers.items():
                    paint[u].append(data[ii].mean(axis=0))
    dd = bpy.data.meshes.new(d.name+" | staged")
    dd.from_pydata(x2.tolist(),[],polys)
    for mat in d.materials:
        dd.materials.append(mat)
    for idx, (p, (smooth, mat, select, hide)) in enumerate(zip(dd.polygons,settings)):
        p.use_smooth,p.material_index,p.select,p.hide = smooth,mat,select,hide
    for name, values in paint.items():
        a = dd.uv_layers.new(name=name)
        a.data.foreach_set("uv",np.asarray(values,dtype=np.float32).ravel())
        a.active_render = d.uv_layers[name].active_render
        a.active_clone = d.uv_layers[name].active_clone
    dd.uv_layers.active_index = d.uv_layers.active_index
    for v0,v1 in zip(d.vertices,dd.vertices):
        v1.select,v1.hide = v0.select,v0.hide
    edge0 = {e.key:e for e in d.edges}
    edge_flags = []
    for e in dd.edges:
        k = e.key
        if k not in edge0 and (k[0]<285<=k[1]) and k[0] in edges[k[1]-285]:
            k = tuple(edges[k[1]-285])
        if k in edge0:
            b = edge0[k]
            e.use_seam,e.use_edge_sharp,e.select,e.hide = b.use_seam,b.use_edge_sharp,b.select,b.hide
        edge_flags.append((e.use_seam,e.use_edge_sharp,e.select,e.hide))
    err, corrected = staged_normals(dd,directions)
    assert edge_flags == [(e.use_seam,e.use_edge_sharp,e.select,e.hide) for e in dd.edges]
    dd.calc_loop_triangles()
    assert Counter(canon(t.vertices) for t in dd.loop_triangles) == Counter(canon(t) for t in ff)
    assert set(Counter(k for p in dd.polygons for k in p.edge_keys).values())=={2}
    name = d.name
    o.data = dd
    assert d.users == 0
    bpy.data.meshes.remove(d)
    dd.name = name
    # Both group definitions and memberships were stored on the old Mesh.
    for name, lock in groups:
        o.vertex_groups.new(name=name).lock_weight = lock
    assert tuple((g.name,g.lock_weight) for g in o.vertex_groups) == groups
    o.vertex_groups.active_index = active_group
    # Restore all untouched memberships, not only the fit.
    for i, weights in enumerate(original_weights):
        if i not in fitted:
            for group, weight in weights:
                o.vertex_groups[group].add([i], weight, "REPLACE")
    set_weights(o,w2,[*changed,*range(old_count,len(x2))])
    assert all(dict(weights) == {g.group:g.weight for g in dd.vertices[i].groups}
               for i, weights in enumerate(original_weights) if i not in fitted)
    return {"count":len(dd.polygons), "normal_encoding_max_delta":err,
            "fan_encoding_corners_corrected":corrected,
            "old_unaffected_weight_rows_restored_exactly":old_count-len(fitted)}


def canon(t):
    s = tuple(t)
    i = s.index(min(s))
    return s[i:] + s[:i]


class RuntimePatch:
    def __init__(self, runtime, obj):
        self.g = runtime
        self.prim = p = runtime.group(obj)
        self.ids = p["attributes"]
        assert list(self.ids.values()) == [35,36,37,38,39] and p["indices"]==40 and "targets" not in p
        self.data = {k:runtime.access(i).copy() for k,i in self.ids.items()}
        self.rows = {k:[] for k in self.ids}
        self.index0 = runtime.access(40).reshape(-1,3).copy()
        self.replaced = {}
        self.touched = set()

    def stage(self,o,cfg,children):
        x,w,f,x2,w2,ff,owners,edges,j,changed = cfg
        g=self.g
        slots,_=g.match(o)
        inv={r:v for v,ids in enumerate(slots) for r in ids}
        byface={canon(tuple(inv[int(k)] for k in row)):(i,row)
                for i,row in enumerate(self.index0) if all(k in inv for k in row)}
        assert len(byface)==len(f) and set(byface)==set(map(canon,f))
        def weights(a):
            if a==0.:
                return [j[0],0,0,0], [1.,0.,0.,0.]
            if a==1.:
                return [j[1],0,0,0], [1.,0.,0.,0.]
            return [*j,0,0], [1.-a,a,0.,0.]
        for v in changed:
            ids = slots[v]
            self.touched.update(ids)
            a,b = weights(w2[v])
            self.data["JOINTS_0"][ids]=a
            self.data["WEIGHTS_0"][ids]=b
        mids={}
        for i, tt in children.items():
            idx,row=byface[canon(f[i])]
            lookup={inv[k]:int(k) for k in row}
            replacement=[]
            for t in tt:
                triplet=[]
                for v in t:
                    if v<285:
                        triplet.append(lookup[v])
                        continue
                    key=tuple(sorted(lookup[a] for a in edges[v-285]))
                    if key not in mids:
                        a,b = weights(w2[v])
                        vals = {"POSITION":x2[v]@TO_G[:3,:3].T,
                                "NORMAL":unit(self.data["NORMAL"][list(key)].mean(axis=0)),
                                "TEXCOORD_0":self.data["TEXCOORD_0"][list(key)].mean(axis=0),
                                "JOINTS_0":a,"WEIGHTS_0":b}
                        mids[key] = len(self.data["POSITION"])+len(self.rows["POSITION"])
                        for k,val in vals.items():
                            self.rows[k].append(val)
                    triplet.append(mids[key])
                replacement.append(tuple(triplet))
            self.replaced[idx]=replacement
        return len(mids)

    def glb(self):
        d=deepcopy(self.g.doc)
        raw=bytearray(self.g.buf)
        idx=np.array([t for i,old in enumerate(self.index0)
                      for t in self.replaced.get(i,[old])],dtype=self.index0.dtype)
        arrays={self.ids[k]:np.r_[p,np.asarray(self.rows[k],dtype=p.dtype)]
                for k,p in self.data.items()}
        n=len(arrays[35])
        assert np.isfinite(arrays[35]).all() and idx.max()<n<65536 and idx.min()==0
        assert all(len(a)==n and np.isfinite(a).all() for a in arrays.values())
        assert np.linalg.norm(arrays[36],axis=1).min()>.9999 and np.linalg.norm(arrays[36],axis=1).max()<1.0001
        assert arrays[38].max()<len(self.g.index) and np.min(arrays[39])>=0
        assert np.max(np.abs(arrays[39].sum(axis=1)-1.))<2e-7
        assert np.array_equal(arrays[35].min(axis=0),self.data["POSITION"].min(axis=0))
        assert np.array_equal(arrays[35].max(axis=0),self.data["POSITION"].max(axis=0))
        for key in ("POSITION","NORMAL","TEXCOORD_0","JOINTS_0","WEIGHTS_0"):
            p = arrays[self.ids[key]][:len(self.data[key])]
            diff=set(np.flatnonzero(np.any(p!=self.g.access(self.ids[key]),axis=1)))
            assert diff <= (self.touched if key in ("JOINTS_0","WEIGHTS_0") else set())
        h = arrays[35][idx]
        assert np.linalg.norm(np.cross(h[:,1]-h[:,0],h[:,2]-h[:,0]),axis=1).min()>0
        arrays[40]=idx.reshape(-1,1)
        for i,a in sorted(arrays.items()):
            view=d["bufferViews"][d["accessors"][i]["bufferView"]]
            raw.extend(b"\0"*((-len(raw))%4))
            av=a.tobytes()
            d["accessors"][i].update(count=len(a),bufferView=len(d["bufferViews"]))
            d["bufferViews"].append(dict(view,byteOffset=len(raw),byteLength=len(av)))
            raw.extend(av)
        d["buffers"][0]["byteLength"]=len(raw)
        header=json.dumps(d,separators=(",",":"),ensure_ascii=False).encode("utf-8")
        header+=b" "*((-len(header))%4)
        raw.extend(b"\0"*((-len(raw))%4))
        bytes_=struct.pack("<4sIII4s",b"glTF",2,28+len(header)+len(raw),len(header),b"JSON")
        bytes_+=header+struct.pack("<I4s",len(raw),b"BIN\0")+bytes(raw)
        verified=GLB(bytes_)
        assert verified.buf[:len(self.g.buf)]==self.g.buf
        assert all(np.array_equal(verified.access(i),a) for i,a in arrays.items())
        assert all(a==b for k,(a,b) in enumerate(zip(self.g.doc["accessors"],verified.doc["accessors"]))
                   if k not in arrays)
        assert all(v==verified.doc[k] for k,v in self.g.doc.items()
                   if k not in ("accessors","bufferViews","buffers"))
        return bytes_, {"accessors_repointed":sorted(arrays),"index_min_max":[int(idx.min()),int(idx.max())],
                        "counts_B_to_02":{i:[self.g.doc["accessors"][i]["count"],len(v)] for i,v in arrays.items()},
                        "all_original_BIN_bytes_and_outside_accessors_exact":True,
                        "normalized_finite_normals_valid_weights_indices_nonzero_triangles":True,
                        "bbox_B_and_02":{k:d["accessors"][35][k] for k in ("min","max")}}


def main():
    ctrl=locked()
    rig=P.rig_snapshot()
    all_before=P.mesh_snapshot()
    field_raw=FIELD.read_bytes()
    assert sha(field_raw)==FIELD_SHA
    field=json.loads(field_raw)
    rt=None
    changes={}
    for o in parts():
        if not o.name.startswith("Boot upper"):
            continue
        cfg=proposal(ctrl,o,field)
        x,w,f,x2,w2,ff,owner,edge,j,changed=cfg
        _,children=layout(f)
        rt=rt or RuntimePatch(ctrl,o)
        new_rows=rt.stage(o,cfg,children)
        s=source(o,cfg,children)
        changes[o.name]=dict(s, old_vertices_changed=changed,
            shin_B_and_new=[[float(w[i]),float(w2[i])] for i in changed],
            new_verts_midpoint_parents=edge.tolist(), new_split_rows=new_rows,
            removed_triangles=len(children), added_triangles=sum(map(len,children.values())),
            triangles_B_to_02=[len(f),len(ff)], bbox_B_and_02=[x.min(0).tolist(),x.max(0).tolist()])
        assert np.array_equal(x.min(0),x2.min(0)) and np.array_equal(x.max(0),x2.max(0))
    raw,log=rt.glb()
    new=GLB(raw)
    assert P.rig_snapshot()==rig
    after=P.mesh_snapshot()
    for o in parts():
        p=after[o.name]
        if o.name not in changes:
            assert p==all_before[o.name]
            continue
        a=all_before[o.name]
        assert p["positions"][:285]==a["positions"] and p["materials"]==a["materials"]
        assert {i for i,(u,v) in enumerate(zip(p["weights"],a["weights"])) if u!=v} == set(
            changes[o.name]["old_vertices_changed"])
        slots,tris=new.match(o)
        assert Counter(canon(t) for t in tris)==Counter(canon(t.vertices) for t in o.data.loop_triangles)
        # Compare every exported corner to source, by triangle identity and winding.
        inv={r:i for i,rs in enumerate(slots) for r in rs}
        idx=new.access(40).reshape(-1,3)
        corners={canon([inv[r] for r in rr]):{inv[r]:r for r in rr} for rr in idx if all(r in inv for r in rr)}
        uv=new.access(37)
        norm=new.access(36)
        u_err,n_err=0.,0.
        for t in o.data.loop_triangles:
            for j,k in zip(t.vertices,t.loops):
                r=corners[canon(t.vertices)][j]
                u,v=o.data.uv_layers[0].data[k].uv
                u_err=max(u_err,float(np.linalg.norm(np.array([u,1-v])-uv[r])))
                n_err=max(n_err,float(np.linalg.norm(np.array(o.data.corner_normals[k].vector)@TO_G[:3,:3].T-norm[r])))
        assert u_err<2e-7 and n_err<.00015,(u_err,n_err)
        changes[o.name].update(source_GLTF_max_UV_error=u_err,source_GLTF_max_normal_error=n_err)
    assert all(p==all_before[n] for n,p in after.items() if n not in changes)
    print("Staging assertions passed: both uppers, original unaffected weights, corner UV/normal parity, rig and outside GLB data.",flush=True)
    if "--verify-rebuild" in sys.argv:
        assert STEM.with_suffix(".glb").read_bytes()==raw
        print("Bit-identical GLB rebuild",sha(raw))
        return
    assert not any(STEM.with_suffix(s).exists() for s in (".blend",".glb",".json"))
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(STEM.with_suffix(".blend")),compress=True)
    STEM.with_suffix(".glb").write_bytes(raw)
    STEM.with_suffix(".json").write_text(json.dumps({"B_locked":LOCKED,"field_sha256":sha(field_raw),
        "sha":{s:sha(STEM.with_suffix(s).read_bytes()) for s in LOCKED},"changes":changes,"runtime":log},indent=2)+"\n")
    print("Staged", STEM.with_suffix(".json").name, sha(raw), flush=True)


if __name__=="__main__":
    main()
