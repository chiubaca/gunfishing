"""Independent off-grid quarter/three-quarter probes around prior misses; no source writes."""
import json, sys, hashlib
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[3]/'source/runtime-v1'))
from verify import *
solo,v1,v2,out=map(Path,sys.argv[sys.argv.index('--')+1:]); p=Playback(v2); old=Playback(v1); prop=Playback(solo); prop.set()
assert sha(SOURCE)==SHA and sha(AUTHOR)==AUTHOR_SHA
bpy.ops.wm.open_mainfile(filepath=str(SOURCE),load_ui=False); s=select_scene(EQ)
res={'hashes':{str(x):sha(x) for x in (solo,v1,v2,SOURCE,AUTHOR)},'windows':{},'switches':[]}
rod=prop.verts('Blank | bowed taper')[0]; span=rod[:,1].max()-prop.verts('Butt cap')[0][:,1].min()
bbox=lambda n: np.mean([prop.verts(n)[0].min(axis=0),prop.verts(n)[0].max(axis=0)],axis=0)
res['axes']=dict(span=float(span),cork_span=float(np.ptp(prop.verts('Cork profile proxy')[0][:,1])),spool_X=float(bbox('Spool | stepped flange')[0]),knob_Z=float(bbox('Single winding knob')[2]),palm_identity=bool(np.array_equal(prop.matrix('Minnow | palm origin'),np.eye(4))))
assert abs(span-3.55)<1e-5 and res['axes']['spool_X']>0 and res['axes']['knob_Z']<0 and res['axes']['palm_identity']
line=[]
for n in (EQ_ROD,'Rod | grip socket','hand.R'):
 i=p.ns[n]; line.append(p.nodes[p.parents[i]]['name'])
assert line[:2]==['Rod | grip socket','hand.R']; assert len(p.nodes[p.ns[GATE]]['children'])==8
res['equipped_parents']=line
for clip,t,want in [('Pull',40.25/24,0),('Cast',1.25-1e-8,1),('Cast',1.25,0),('Reel',.621,0),('Pull',16.078125/24,0),('Cast',1.25+1e-8,0),('Reel',1.5,0),('Cast',0,1)]:
 p.set(clip,t); w=[p.local[p.ns[n]][3].tolist() for n in CLOTH]; g=p.local[p.ns[GATE]][2].tolist(); det=float(np.linalg.det(p.matrix(FEED)[:3,:3])); b=p.local[p.ns[BLANK]][3].tolist()
 assert g==[want]*3 and abs(det-1)<1e-4 and (clip=='Pull')==any(k>0 for group in w for k in group)
 res['switches'].append(dict(clip=clip,time=t,scale=g,feed_det=det,pressure=w,blank=b))
windows=[('cast_old','Cast',[(7.91,8.09),(22.87,23.01),(33.66,33.73)],[7.9375,8.0625,22.9375]),('cast_cue','Cast',[(30.95,31.05)],[30.99999,31,31.00001]),('pull_old','Pull',[(247.46,247.60),(247.93,248.01),(297.55,297.64)],[247.53125,247.96875,297.59375]),('pull_peel','Pull',[(288.46,288.55),(288.72,288.79)],[288.5039067,288.75390577316284]),('pull_return','Pull',[(299.45,299.6),(300.0,300.08),(300.91,301.01),(302.28,302.39),(302.94,303)],[299,299.53515625,300.015625,303])]
for tag,c,ranges,anchors in windows:
 f0,f1=CLIPS[c]; ts=max((a[2].astype(float) for a in p.anims[c]),key=len); fs=f0+ts*24
 times=set(anchors); off=set()
 for lo,hi in ranges:
  for a,b in zip(fs[:-1],fs[1:]):
   for ratio in (.23,.77):
    f=float(a+(b-a)*ratio)
    if lo<=f<=hi: times.add(f); off.add(f)
 # Sample distant intervals in the return too, with positive and negative key offsets.
 if tag=='pull_return': times.update(299+(i+.137)/16 for i in range(64))
 w=sorted(set(PADS+RIGHT+CLOTH+['Digit %d • glove sleeve.001'%i for i in range(4)]+['Arm • bending loops.001','Fingerless palm.001','Glove • squared gauntlet.001']))
 row=dict(poses=len(times),interval_off_grid_probes=len(off),vertex_BU={},guide_and_hanging_origin_BU={},former_anchors={},knob_changes={},mismatches=[],exceedances=[]); prev={}
 for f in sorted(times):
  t=(f-f0)/24; frame(s,f); dg=bpy.context.evaluated_depsgraph_get(); p.set(c,t)
  target=CORK if c=='Cast' else KNOB
  a={n:source_mesh(s.objects[n],dg) for n in [*w,target]}; b={n:p.verts(n) for n in [*w,target]}
  values={n:max(cloud(a[n][0],b[n][0]),cloud(b[n][0],a[n][0])) for n in w}
  for n,v in values.items():
   peak(row['vertex_BU'],n,v,f)
   if v>=.00005: row['exceedances'].append([f,n,v])
  for n in (HANG,EQ_ROD,*(f'Minnow rough | Flex guide {i}' for i in range(1,5))):
   m=np.array(C@s.objects[n].evaluated_get(dg).matrix_world@C.transposed()); peak(row['guide_and_hanging_origin_BU'],n,np.linalg.norm(m[:3,3]-p.matrix(n)[:3,3]),f)
  if f in anchors:
   old.set(c,t); row['former_anchors'][f]={'v2':values,'v1_selected':{n:max(cloud(a[n][0],old.verts(n)[0]),cloud(old.verts(n)[0],a[n][0])) for n in (PADS[0],PADS[2],RIGHT[0],*CLOTH)},'gate':p.local[p.ns[GATE]][2].tolist()}
  at,bt=tree(a[target]),tree(b[target]);
  for n in RIGHT if c=='Cast' else (PADS[0],PADS[-1]):
   aa=bool(at.overlap(tree(a[n]))); bb=bool(bt.overlap(tree(b[n])))
   if aa!=bb or (c=='Cast' and not bb): row['mismatches'].append([f,n,aa,bb])
   if c=='Pull':
    for label,value in [('source',aa),('v2',bb)]:
     key=label+' '+n
     if prev.get(key)!=value: row['knob_changes'].setdefault(key,[]).append([f,value]); prev[key]=value
 res['windows'][tag]=row
 print(tag,row['poses'],len(row['exceedances']),len(row['mismatches']),max((v[0],n,v[1]) for n,v in row['vertex_BU'].items()),flush=True)
out.write_text(json.dumps(res,ensure_ascii=False,indent=2)+'\n')
if any(w['exceedances'] or w['mismatches'] for w in res['windows'].values()): sys.exit(2)
