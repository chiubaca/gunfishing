"""First gate: test the proposed posterior support field in memory on B's GLB poses."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import bpy
from mathutils.bvhtree import BVHTree
import numpy as np

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
B = HERE.parents[1] / "boot-flex-01/candidate"
sys.path.insert(0, str(B))
from check import P, TO_G, tests
from delta import GLB as InheritedGLB, parts
sys.path.insert(0, str(HERE))
from patch import support

BASE = B / "angler-boot-flex-01"
LOCKED = {
    ".blend": "d3094f96f0263c55729fde31f01d6ef7ed2834a914f43144d5e534a99daf3905",
    ".glb": "b1dc92e7c517ab7912ff7b82d030b15e490790a9ea1e1722933dd98d7703bbf1",
}


class GLB(InheritedGLB):
    """Add packed texture coordinates locally; leave the Trial B reader alone."""
    def access(self, index):
        a = self.doc["accessors"][index]
        if a["type"] != "VEC2":
            return super().access(index)
        v = self.doc["bufferViews"][a["bufferView"]]
        assert a["componentType"] == 5126 and v["buffer"] == 0
        assert not a.get("sparse") and not a.get("normalized") and "byteStride" not in v
        offset = a.get("byteOffset", 0)
        assert offset + a["count"]*8 <= v["byteLength"]
        return np.frombuffer(self.buf, dtype="<f4", count=a["count"]*2,
                             offset=v.get("byteOffset", 0)+offset).reshape(-1, 2)


def locked():
    for suffix, sha in LOCKED.items():
        assert hashlib.sha256(BASE.with_suffix(suffix).read_bytes()).hexdigest() == sha
    bpy.ops.wm.open_mainfile(filepath=str(BASE.with_suffix(".blend")), load_ui=False)
    return GLB(BASE.with_suffix(".glb").read_bytes())


def mixer(path, rows):
    node = os.environ.get("NODE", str(Path.home()/".nvm/versions/node/v22.21.1/bin/node"))
    with TemporaryDirectory(prefix="boot-flex-02-", dir=HERE) as tmp:
        sample = Path(tmp)/"samples.jsonl"
        sample.write_text("\n".join(map(json.dumps, rows)))
        raw = subprocess.check_output([node, str(P.DIAG/"replay-pose.mjs"), str(path), str(sample)])
    return np.frombuffer(raw, dtype=np.float64).reshape(-1,31,4,4).transpose(0,1,3,2)


def sprint_samples():
    rows, labels = tests()
    template = rows[labels.index(("Sprint", 4.))]
    # Entire cycle 1/32-frame with exact exported phase/time at f4 R / f10 L.
    n = 12*32
    return [dict(template, tick=i, clipTimes=[0.,0.,i/(32*24)]) for i in range(n)], np.arange(n)/32+1


def proposal(runtime, obj, field):
    s = obj.name[-1]
    obj.data.calc_loop_triangles()
    f = np.array([tuple(t.vertices) for t in obj.data.loop_triangles])
    edges, ff, owner = support(f)
    x = np.array([obj.matrix_world@v.co for v in obj.data.vertices])
    w = np.array([next((g.weight for g in v.groups if obj.vertex_groups[g.group].name=="shin."+s),0.)
                  for v in obj.data.vertices])
    target = w.copy()
    changed = []
    for v, val in field["old"].items():
        i = int(v)
        # Do not write actual no-ops in either mesh.
        if abs(w[i]-val)>1e-6:
            target[i]=np.float32(val)
            changed.append(i)
    new = [field["new"][f"{a}-{b}"] for a,b in edges]
    target = np.r_[target, np.asarray(new, dtype=np.float32)]
    x2 = np.r_[x, x[edges].mean(axis=1).astype(np.float32)]
    j = [runtime.index[k+"."+s] for k in ("foot","shin")]
    return x,w,f,x2,target,ff,owner,edges,j,changed


def skin(m, x, w, j):
    a, b = m[j] @ TO_G
    return (x @ a[:3,:3].T+a[:3,3])*(1-w[:,None]) + (x @ b[:3,:3].T+b[:3,3])*w[:,None]


def crosses(x, f):
    bvh = BVHTree.FromPolygons(x, f, all_triangles=True)
    return sorted({(min(i,j),max(i,j)) for i,j in bvh.overlap(bvh)
                   if not set(f[i]).intersection(f[j])})


def cross_vectors(p, tri):
    t = p[tri]
    return np.cross(t[:,1]-t[:,0], t[:,2]-t[:,0])


class Strain:
    def __init__(self, x, f, local):
        self.f = f
        self.local = local
        self.e = np.unique(np.sort(np.r_[f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]],axis=1),axis=0)
        self.len0 = self.length(x)
        self.n0 = cross_vectors(x,f)
        self.area0 = np.linalg.norm(self.n0,axis=1)
        self.n0 /= self.area0[:,None]

    def length(self, p):
        return np.linalg.norm(p[self.e[:,0]]-p[self.e[:,1]],axis=1)

    def measure(self, p, m, w, j):
        ed = self.length(p)/self.len0
        now = cross_vectors(p,self.f)/self.area0[:,None]
        area = np.linalg.norm(now,axis=1)
        a,b = (m[j]@TO_G)[:,:3,:3]
        s = w[self.f].mean(1)[:,None,None]
        u,_,v = np.linalg.svd(a+s*(b-a))
        # Signed projected area in the co-rotating local material frame.
        signed = np.einsum("ij,ij->i", now, ((u@v)@self.n0[:,:,None])[:,:,0])
        return {"min_edge":float(ed.min()), "min_edge_ids":self.e[ed.argmin()].tolist(),
                "max_edge":float(ed.max()), "max_edge_ids":self.e[ed.argmax()].tolist(),
                "min_area":float(area.min()),"min_area_ids":self.f[area.argmin()].tolist(),
                "min_signed_local_area":float(signed[self.local].min()),
                "min_signed_local_area_ids":self.f[self.local][signed[self.local].argmin()].tolist(),
                "negative_local_faces":int((signed[self.local]<=0).sum()),
                "edge_214_215":float(ed[np.flatnonzero(np.all(self.e==(214,215),axis=1))[0]])}


def sweep(poses, frames, cfg):
    x,w,f,x2,w2,ff,owners,edges,j,changed = cfg
    a_local = np.any(np.isin(f, changed),axis=1)
    b_local = np.any(np.isin(ff, changed + list(range(len(x),len(x2)))),axis=1)
    A,C = Strain(x,f,a_local), Strain(x2,ff,b_local)
    out = []
    for frame,m in zip(frames,poses):
        p,q = skin(m,x,w,j),skin(m,x2,w2,j)
        c0,c1 = crosses(p,f),crosses(q,ff)
        d0,d1 = A.measure(p,m,w,j), C.measure(q,m,w2,j)
        out.append({"frame":float(frame),"B":dict(d0,crossings=c0),"patch":dict(d1,crossings=c1),
                    "new_crossings":[[i,k] for i,k in c1 if tuple(sorted((owners[i],owners[k]))) not in c0],
                    "vertices_212_to_218_foot_frame":[(np.c_[z[212:219],np.ones(7)]@np.linalg.inv(m[j[0]]@TO_G).T)[:,:3].tolist()
                                                     for z in (p,q)]})
    return out


def gate(field, runtime):
    rows, frames = sprint_samples()
    poses = mixer(BASE.with_suffix(".glb"), rows)
    results = {}
    for o in parts():
        if not o.name.startswith("Boot upper"):
            continue
        s = o.name[-1]
        data = sweep(poses,frames,proposal(runtime,o,field))
        at = next(d for d in data if d["frame"]==(4. if s=="R" else 10.))
        results[s] = {"exact":at,
                      "B_crossing_samples":sum(bool(d["B"]["crossings"]) for d in data),
                      "patch_crossing_samples":[(d["frame"],d["patch"]["crossings"]) for d in data if d["patch"]["crossings"]],
                      "minimum":{key:min(data,key=lambda d:d["patch"][key])
                                 for key in ("min_edge","min_area","min_signed_local_area","edge_214_215")}}
    return results


if __name__ == "__main__":
    field = json.loads(Path(sys.argv[-1]).read_text())
    report = gate(field, locked())
    out = Path(sys.argv[-1]).with_name("gate-result.json")
    out.write_text(json.dumps(report,indent=2)+"\n")
    for s,v in report.items():
        print(s, "crossings:",v["patch_crossing_samples"],
              "minima:",[(k,w["frame"],w["patch"][k]) for k,w in v["minimum"].items()])
