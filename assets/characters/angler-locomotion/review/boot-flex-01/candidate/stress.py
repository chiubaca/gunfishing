"""Confirm the B trial's remaining pinch independent of the wall-witness test."""
from collections import Counter
import json
from pathlib import Path
import sys

from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from check import P, HERE, TO_G, at, validated, strains, measure_fixed


def self_cross(x,faces):
    tree=BVHTree.FromPolygons(x,faces,all_triangles=True)
    return sorted({tuple(sorted((i,j))) for i,j in tree.overlap(tree)
                  if not set(faces[i]).intersection(faces[j])})


def run():
    ctrl,flex,boots,topo,manifest,(native,labels)=validated(native=True)
    rest={n:p[:,:3]@TO_G[:3,:3] for n,(p,*_) in ctrl.data.items()}
    summary=Counter()
    instances={}
    selected={}
    samples=[(label,m) for label,m in zip(labels,native.poses)]
    samples.extend((("Live",r["tick"]),ctrl.poses[r["tick"]]) for r in P.ROWS if r["model"]=="locomotion")
    for label,m in samples:
        a,b=at(ctrl,m),at(flex,m)
        for s,boot in boots.items():
            for k in ("upper","collar"):
                n=boot.boot[k]
                f=topo[n][0]
                ac,bc=[self_cross(p[n],f) for p in (a,b)]
                new=sorted(set(bc)-set(ac))
                if new:
                    group=f"{label[0]}/{s}/{k}"
                    summary[group]+=1
                    instances.setdefault(group,[]).append([label,len(ac),len(bc),new])
                if (s,k,label) not in (("R","upper",("Sprint",4.)),("L","upper",("Sprint",10.))):
                    continue
                check=strains(b[n],measure_fixed(rest,n,topo))
                ids=check["min_edge_verts"]
                selected[s]={"pose":label,"mesh":n, "metrics":check,
                    "pinched_edge_rest_and_stressed_u":[float(np.linalg.norm(np.diff(p[n][ids],axis=0)))
                                                      for p in (rest,b)],
                    "pinched_edge_rest":rest[n][ids].tolist(),"pinched_edge_pose":b[n][ids].tolist(),
                    "control_self_cross":ac,"flex_self_cross":bc,
                    "new_pair_source_vertices":[[f[i],f[j]] for i,j in new]}
    (HERE/"pinch.json").write_text(json.dumps({
        "candidate_glb_sha256":manifest["sha"][".glb"],
        "semantics":"Intersecting Blender BVH triangle pairs, excluding any shared source vertex.",
        "new_self_cross_pose_counts":summary, "instances":instances,"selected":selected},indent=2)+"\n")


if __name__=="__main__":
    run()
