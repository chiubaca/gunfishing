"""Selected native pixel-centre coverage and enclosed-opening observations."""
from collections import Counter, deque
import json
from pathlib import Path
import sys

from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from check import HERE, P, TICKS, TO_G, validated


def part_rays(p,topo,origin,rays):
    xyz,tris,ids=[],[],[]
    names=list(p)
    for j,(n,vs) in enumerate(p.items()):
        start=len(xyz)
        xyz.extend(vs)
        tris.extend(tuple(i+start for i in tri) for tri in topo[n][0])
        ids.extend([j]*len(topo[n][0]))
    b=BVHTree.FromPolygons(xyz,tris,all_triangles=True)
    labels,points=[],[]
    for v in rays:
        q,_,tid,_=b.ray_cast(origin,Vector(v))
        labels.append("" if tid is None else names[ids[tid]])
        points.append((0.,0.,0.) if q is None else tuple(q))
    return np.asarray(labels),np.asarray(points)


def lost_to_holes(a,b,sock,xy):
    w,h=xy[2]-xy[0],xy[3]-xy[1]
    empty=(b=="").reshape(h,w)
    seen=set()
    for y,x in zip(*np.nonzero(empty)):
        if y in (0,h-1) or x in (0,w-1):
            seen.add((y,x))
    q=deque(seen)
    while q:
        y,x=q.popleft()
        for v in ((y+1,x),(y-1,x),(y,x+1),(y,x-1)):
            i,j=v
            if 0<=i<h and 0<=j<w and empty[v] and v not in seen:
                seen.add(v)
                q.append(v)
    return [[xy[0]+int(i%w),xy[1]+int(i//w)] for i in np.flatnonzero((a==sock)&(b==""))
            if divmod(i,w) not in seen]


def run():
    ctrl,flex,boots,topo,manifest,_=validated()
    value={}
    for t in (0,*TICKS,870):
        p=ctrl.points(t)
        q=flex.points(t)
        vals=value[t]={}
        for s,b in boots.items():
            origin,xy,rays=P.patch_rays(P.ROWS[t],p,b)
            (an,ap),(bn,bp)=[part_rays(v,topo,origin,rays) for v in (p,q)]
            sock, roll, skin = (b.body[k] for k in ("sock","roll","skin"))
            names={sock:"sock",roll:"roll",skin:"skin","":"empty",**{n:k for k,n in b.boot.items()}}
            transition=Counter((names.get(a,"other"),names.get(c,"other"))
                for a,c in zip(an,bn) if a!=c and ({a,c}&{sock,roll,skin}))
            matrix=ctrl.poses[t,ctrl.index["shin."+s]]@TO_G
            inv=np.linalg.inv(matrix)
            ab=np.c_[ap,np.ones(len(ap))]@inv.T
            bb=np.c_[bp,np.ones(len(bp))]@inv.T
            vals[s]={"crop":xy, "counts_control_flex":{
                **{label:[int(np.count_nonzero(a==n)) for a in (an,bn)] for n,label in names.items()
                   if n in (sock,roll,skin)},
                "sock_upper_band_bind_z_at_least_074":[int(np.count_nonzero((a==sock)&(z[:,2]>=.74)))
                                                         for a,z in ((an,ab),(bn,bb))]},
                "ownership_changes_px":{f"{a}>{b}":v for (a,b),v in transition.items()},
                "lost_sock_rays_to_enclosed_empty":lost_to_holes(an,bn,sock,xy)}
    (HERE/"coverage.json").write_text(json.dumps({"candidate_glb_sha256":manifest["sha"][".glb"],"ticks":value},
                                                 indent=2)+"\n")


if __name__=="__main__":
    run()
