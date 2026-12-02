"""Read-only 1/256-frame replay of index vs shaft and line, two windows."""
from collections import defaultdict
from pathlib import Path
import sys, math, json
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'digit-check'))
from check_digits import *
from measure_wrap import surface

def run(path):
    bpy.ops.wm.open_mainfile(filepath=str(Path(path).resolve()),load_ui=False)
    s=selected_scene(SCENE); set_frame(s,1); rig=s.objects[RIG]
    data={}; q={}
    for a,b in ((252,255),(287,290)):
        seq=sorted(grid(256,a,b)); rows=defaultdict(dict)
        pairs=[(x,y) for x in INDEX for y in (*BAIL_LINE,BLANK)]
        ns={x for pair in pairs for x in pair}
        pairs=[p for p in pairs if p[1]!=BLANK or p[0]==INDEX[0]]
        for f in seq:
            set_frame(s,f); dg=bpy.context.evaluated_depsgraph_get(); er=rig.evaluated_get(dg)
            q[f]=er.pose.bones['digit1.L'].rotation_quaternion.copy()
            g={n:surface(s.objects[n]) for n in ns}; bv={n:tree(v) for n,v in g.items() if v[1]}
            for x,y in pairs:
                if y not in bv: continue
                h=len(bv[x].overlap(bv[y])); k=x+' × '+y
                if y==BLANK:
                    rows['shaft surface'][f]=h
                    if h:
                        r,_=patch(g[x],bv[y],x,7,V((1,0,0)))
                        if r['inside_depth_BU'] is not None:
                            rows['shaft depth'][f]=r['inside_depth_BU']
                            if r['distal_pad_crossings']: rows['shaft distal depth'][f]=r['inside_depth_BU']
                        if r['end_cap_crossings']: rows['shaft cap crossing'][f]=r['end_cap_crossings']
                elif h: rows[k][f]=h
                elif y in (LINE,BAIL_LINE[1]) and a+.375<=f<=b:
                    rows['gap '+k][f]=min(bv[m].find_nearest(p)[3] for n,m in ((x,y),(y,x)) for p in g[n][0])
        data[f'{a}–{b}']={k:{'count':len(vv),'runs':runs(vv,seq),'min_value_at':min((v,f) for f,v in vv.items()),'max_value_at':max((v,f) for f,v in vv.items())}
                         for k,d in rows.items() if (vv:={f:v for f,v in d.items() if v})}
        print(path,a,b,len(seq),flush=True)
    return data,q

if __name__=='__main__':
    out,*paths=sys.argv[sys.argv.index('--')+1:]; results,qs=[],[]
    for p in paths:
        d,q=run(p);results.append(d);qs.append(q)
    def angle(a,b):
        c=a.rotation_difference(b)
        return math.degrees(2*math.atan2(V((c.x,c.y,c.z)).length,abs(c.w)))
    out_data=dict(zip(('candidate','rounded','audited'),results))
    out_data['candidate_vs_rounded_index_local_delta_deg']={f'{a}–{b}':max((angle(q,qs[1][f]),f) for f,q in qs[0].items() if a<=f<=b) for a,b in [(252,255),(287,290)]}
    Path(out).write_text(json.dumps(out_data,indent=2,ensure_ascii=False)+'\n')
