"""Independent, denser inbound triangle-only confirmation and historical-frame replay."""
import sys
from pathlib import Path
sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_digits import (BAIL_LINE, INDEX, LINE, SCENE, SLEEVE, TIP, bpy, grid,
                          runs, selected_scene, set_frame, tree)
from measure_wrap import surface

seq=sorted(grid(256,252,255))
old=[253.53125,253.5625,253.59375,253.625,253.65625]
pairs=[(x,y) for x in INDEX for y in (*BAIL_LINE,*TIP[1:])]
pairs.extend([(x,y) for x in INDEX for y in SLEEVE[1:]])
for p in sys.argv[sys.argv.index('--')+1:]:
    bpy.ops.wm.open_mainfile(filepath=str(Path(p).resolve()),load_ui=False)
    scene=selected_scene(SCENE)
    h={pair:{} for pair in pairs}; named=sorted({n for pair in pairs for n in pair})
    for f in seq:
        set_frame(scene,f)
        ts={n:tree(g) for n in named if (g:=surface(scene.objects[n]))[1]}
        for x,y in pairs:
            if x in ts and y in ts and (c:=len(ts[x].overlap(ts[y]))): h[x,y][f]=c
    print('FILE',p,'poses',len(seq),flush=True)
    print('former five f/count',[(f,h[TIP[0],LINE].get(f,0)) for f in old],flush=True)
    for k,d in h.items():
        if d: print('HIT',k,'count',len(d),'runs',runs(d,seq),'peak pairs/frame',max((v,f) for f,v in d.items()),flush=True)
    print('total pairs with any crossing',sum(bool(x) for x in h.values()),'of',len(pairs),flush=True)
