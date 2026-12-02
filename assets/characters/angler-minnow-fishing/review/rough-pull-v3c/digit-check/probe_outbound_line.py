"""Quantify the outbound line graze missed by the 1/64 grid."""
import sys
from pathlib import Path
sys.dont_write_bytecode=True
idx=sys.argv.index('--');sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_digits import *
from measure_wrap import surface
for fn in sys.argv[idx+1:]:
 bpy.ops.wm.open_mainfile(filepath=fn,load_ui=False);s=selected_scene(SCENE)
 for a,z in [(288.375,289)]:
  h={p:{} for p in INDEX};gaps={p:[] for p in INDEX}; seq=[i/256 for i in range(round(a*256),round(z*256)+1)]
  for f in seq:
   set_frame(s,f); gl=surface(s.objects[LINE]);tl=tree(gl)
   for p in INDEX:
    gp=surface(s.objects[p]);tp=tree(gp)
    if k:=len(tl.overlap(tp)):h[p][f]=k
    else:
     d1=min(tl.find_nearest(v)[3] for v in gp[0]);d2=min(tp.find_nearest(v)[3] for v in gl[0]);gaps[p].append((min(d1,d2),f))
  print(Path(fn).name,a,z,len(seq),[(p,len(h[p]),sorted(h[p].items()),min(gaps[p],default=None)) for p in INDEX],flush=True)
