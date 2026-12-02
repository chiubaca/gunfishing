"""Independent temporal grid: new bake midpoints; include exact old failure as an anchor."""
import json,sys
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[3]/'source/runtime-v1'))
from verify import *
path,out=map(Path,sys.argv[sys.argv.index('--')+1:])
q=Playback(path);bpy.ops.wm.open_mainfile(filepath=str(SOURCE),load_ui=False)
s=select_scene(EQ);deltas={}; transitions={'source':{},'runtime':{}};prev={}; mismatches=[]
grid=sorted({299.,300.015625,303.,*((i+.5)/128 for i in range(299*128,303*128))})
for f in grid:
    q.set('Pull',(f-245)/24);frame(s,f);dg=bpy.context.evaluated_depsgraph_get()
    watch=[PADS[0],PADS[-1],*CLOTH]
    a={n:source_mesh(s.objects[n],dg) for n in [KNOB,*watch]}; b={n:q.verts(n) for n in [KNOB,*watch]}
    for n in watch:
        peak(deltas,n,max(cloud(a[n][0],b[n][0]),cloud(b[n][0],a[n][0])),f)
    for n in (PADS[0],PADS[-1]):
        hit=[]
        for tag,rows in [('source',a),('runtime',b)]:
            v=bool(tree(rows[n]).overlap(tree(rows[KNOB])));hit.append(v)
            if prev.get((tag,n))!=v:
                transitions[tag].setdefault(n,[]).append((f,v));prev[tag,n]=v
        if hit[0]!=hit[1]:mismatches.append((n,f,hit))
res={'sha256':sha(path),'source':sha(SOURCE),'sample_count':len(grid),'symmetric_peak_BU_and_frame':deltas,'sampled_knob_transitions':transitions,'mismatch':mismatches}
safe_output(out).write_text(json.dumps(res,indent=2))
assert max(v[0] for v in deltas.values())<.00005 and not mismatches,res
print('PASS',res)
