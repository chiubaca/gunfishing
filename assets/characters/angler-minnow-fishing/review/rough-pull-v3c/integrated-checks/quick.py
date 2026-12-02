"""Fast candidate grip and all-file saved Pull edit signature."""
from pathlib import Path
import sys
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'digit-check'))
from check_digits import *
from measure_wrap import surface

out,*paths=sys.argv[sys.argv.index('--')+1:];records=[];result={}
for p in paths:
 bpy.ops.wm.open_mainfile(filepath=str(Path(p).resolve()),load_ui=False);s=selected_scene(SCENE);set_frame(s,1);o=s.objects;rig=o[RIG]
 fx,k,a=scope(s,o,rig);records.append(dict(fixed=fx,keys=k,actions=a,evals={}))
 thumb={key.name:[len(key.data),hashlib.sha256(repr([tuple(v.co) for v in key.data]).encode()).hexdigest()] for key in o[THUMB].data.shape_keys.key_blocks}
 clock={}
 for f in (250,254,255,256,287,294):
  set_frame(s,f);r=rig.evaluated_get(bpy.context.evaluated_depsgraph_get());clock[f]=dict(wrist=list(r.pose.bones['hand.L'].head),rod=[(k,r[k]) for k in CONTROLS if 'oad' in k],open_cup=[(k.name,k.value) for k in o[THUMB].data.shape_keys.key_blocks if 'open' in k.name])
 result[Path(p).name]={'thumb':thumb,'clock':clock}
for name,a,b in (('candidate_to_rounded',records[0],records[1]),('rounded_to_v3b',records[1],records[2])):result[name]=compare(a,b,[])
bpy.ops.wm.open_mainfile(filepath=str(Path(paths[0]).resolve()),load_ui=False);s=selected_scene(SCENE);set_frame(s,1);o=s.objects;rig=o[RIG];rod=o[OFFSET]
loaded=sorted(grid(8,255,287));knob_seq=sorted(grid(32,245,303));depth_all=defaultdict(list);setbacks=defaultdict(list);caps=defaultdict(list);ops=defaultdict(list);knob=defaultdict(dict);grip=[];crank=[]
for f in knob_seq:
 set_frame(s,f);dg=bpy.context.evaluated_depsgraph_get();r=rig.evaluated_get(dg);axial=(r.pose.bones['hand.L'].matrix @ r.pose.bones['hand.L'].bone.matrix_local.inverted()).to_quaternion() @ V((1,0,0));crank.append((r['Crank phase'],r['Knob free spin']))
 names=(TIP[0],THUMB,KNOB) if f not in loaded else (*PADS,BLANK,KNOB)
 g={p:surface(o[p]) for p in names};b={p:tree(z) for p,z in g.items()}
 for p in (TIP[0],THUMB):
  if h:=len(b[p].overlap(b[KNOB])):knob[p][f]=h
 if f>=294 and all(f in knob[p] for p in (TIP[0],THUMB)):
  opp=contact_record((TIP[0],THUMB),KNOB,g,b,lambda x,y:b[x].overlap(b[y]),world(rod),world(o[BEARING]).translation,True).get('opposition_deg')
  if opp is not None: ops['return'].append((opp,f))
 if f not in loaded:continue
 pts=[];count=0
 for p in PADS:
  val,pt=patch(g[p],b[BLANK],p,7,axial);pts.append(pt);d=val['inside_depth_BU'];count+=bool(d and val['distal_pad_crossings']);depth_all[p].append((d or 0,f));
  if val['terminal_setback_BU'] is not None:setbacks[p].append((val['terminal_setback_BU'],f))
  if p in TIP:
   vs,ts=g[p];cap=(vs,[t for t in ts if min(t)>=len(vs)-(12 if p==THUMB else 10)]);n=len(b[BLANK].overlap(tree(cap)));m=sum(inside(x,b[BLANK]) for x in samples(cap,4));
   if n or m:caps[p].append((f,n,m))
 grip.append(count)
 dirs=shaft_coordinates(pts,g[BLANK][0]);mean=sum((v for v,_ in dirs[:4]),V()).normalized()
 for p,(v,_) in zip(PADS[-2:],dirs[-2:]):ops[p].append((math.degrees(mean.angle(v)),f))
result['grip']={'loaded_poses':len(grip),'six_count':grip.count(6),'depth':{p:[min(d),max(d)] for p,d in depth_all.items()},'setbacks':{p:[min(d),max(d)] for p,d in setbacks.items()},'cap_hits':caps,'opposition':{p:[len(d),min(d),max(d)] for p,d in ops.items()},'knob_count':len(knob_seq),'knob_runs':{p:runs(d,knob_seq) for p,d in knob.items()},'max_crank_controls':list(map(lambda c:max(abs(v) for v in c),zip(*crank)))}
Path(out).write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')
