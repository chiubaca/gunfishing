"""Spot-check exact symmetric evaluated-mesh point errors and independently recheck revised return."""
import sys,json
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[3]/'source/runtime-v1'))
from verify import *
solo,path,out=map(Path,sys.argv[sys.argv.index('--')+1:]); p=Playback(path); q=Playback(solo);q.set()
bpy.ops.wm.open_mainfile(filepath=str(SOURCE),load_ui=False); s=select_scene(EQ)
focus=(245,247.5,247.53125,247.5625,247.96875,248,261.078125,285.25,288.65625,297.59375,299,300.015625,303)
watch=(*PADS,*CLOTH,'Arm • bending loops.001','Fingerless palm.001','Glove • squared gauntlet.001')
res={'anchors':{},'return_peak':{},'return_poses':0,'return_mismatches':0,'hashes':[sha(solo),sha(path)],'solo_axis':{}}
for n in ('Cork profile proxy','Spool | stepped flange','Single winding knob','Blank | bowed taper'):
 v=q.verts(n)[0]; res['solo_axis'][n]=dict(bounds=[v.min(axis=0).tolist(),v.max(axis=0).tolist()],box_center=((v.min(axis=0)+v.max(axis=0))/2).tolist())
for f in sorted(set(focus)|{(i+0.5)/128 for i in range(299*128,303*128)}):
 frame(s,f); dg=bpy.context.evaluated_depsgraph_get(); p.set('Pull',(f-245)/24)
 ws=watch if f in focus else (PADS[0],PADS[-1],*CLOTH)
 a={n:source_mesh(s.objects[n],dg) for n in (KNOB,*ws)}; b={n:p.verts(n) for n in (KNOB,*ws)}
 ds={n:max(cloud(a[n][0],b[n][0]),cloud(b[n][0],a[n][0])) for n in ws}
 if f in focus: res['anchors'][f]=ds
 if f>=299:
  res['return_poses']+=1
  for n in (PADS[0],PADS[-1],*CLOTH): peak(res['return_peak'],n,ds[n],f)
  for n in (PADS[0],PADS[-1]): res['return_mismatches']+=bool(tree(a[KNOB]).overlap(tree(a[n])))!=bool(tree(b[KNOB]).overlap(tree(b[n])))
 if f==245:
  for n in ('Rod | grip socket',EQ_ROD):
   m=np.array(C@s.objects[n].evaluated_get(dg).matrix_world@C.transposed()); res.setdefault('equipped_attachment_at_f245',{})[n]=dict(runtime=p.matrix(n).tolist(),source_max_component_error=float(np.max(abs(m-p.matrix(n)))))
out.write_text(json.dumps(res,ensure_ascii=False,indent=2)+'\n')
assert max(v[0] for v in res['return_peak'].values())<.00005 and not res['return_mismatches']
