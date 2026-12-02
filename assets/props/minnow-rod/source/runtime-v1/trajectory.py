"""Measure actual blank tip and hanging assembly vertices before the Cast drop."""
from collections import defaultdict
import json
from pathlib import Path
import sys

import bpy
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from export import C, EQ, GATE, HANG, SHA, SOURCE, frame, safe_output, select_scene, sha
from verify import BLANK, FEED, Playback, hausdorff, peak, source_mesh


def run(path, out):
    assert sha(SOURCE)==SHA
    p=Playback(path)
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE),load_ui=False)
    sc=select_scene(EQ)
    nodes = [HANG,*(f"Minnow rough | Flex guide {n}" for n in range(1,5))]
    solids = ["Lure | single hook.001", "Line | static drop.001", "Lure | nose eye.001"]
    data = defaultdict(dict)
    offsets = [frame/8 for frame in range(8,248)]
    offsets.extend([29.999,30.999,31.,31.001,34.,42.,61.])
    for f in sorted(set(offsets)):
        frame(sc,f)
        dg=bpy.context.evaluated_depsgraph_get()
        p.set("Cast",(f-1)/24)
        ref = sc.objects[HANG].evaluated_get(dg)
        invisible = all(o.evaluated_get(dg).hide_render for o in sc.objects[HANG].children)
        assert invisible == (f>=31) == (p.local[p.ns[GATE]][2][0]==0)
        for n in nodes:
            m = np.array(C@sc.objects[n].evaluated_get(dg).matrix_world)
            peak(data["control_origin_BU"],n,np.linalg.norm(m[:3,3]-p.matrix(n)[:3,3]),f)
        if f<31:
            for n in solids:
                peak(data["cast_surface_BU"],n,hausdorff(source_mesh(sc.objects[n],dg),p.verts(n)),f)
                # Source section vertices and all GLB surface vertices.
                a=source_mesh(sc.objects[n],dg)[0].mean(axis=0)
                b=np.unique(p.verts(n)[0],axis=0).mean(axis=0)
                peak(data["vertex_centroid_delta_BU"],n,np.linalg.norm(a-b),f)
        if f%1==0 or f in {29.999,30.999,31.001}:
            for n in (BLANK,FEED):
                peak(data["cast_surface_BU"],n,hausdorff(source_mesh(sc.objects[n],dg),p.verts(n)),f)
    report=dict(data)
    report["sample_count"]=len(set(offsets))
    report["glb_sha256"]=sha(Path(path))
    safe_output(out).write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")


if __name__=="__main__":
    run(*sys.argv[sys.argv.index("--")+1:])
