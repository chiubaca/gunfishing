"""Read-only saved-source digit audit; command and limitations in README.md."""
import argparse
from array import array
from collections import defaultdict
from itertools import combinations, product
import hashlib
import json
import math
from pathlib import Path
import sys

sys.dont_write_bytecode = True
ASSET = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ASSET / 'source/rough-pull-wrap-study'))
from measure_wrap import (ALL_GATES, BLANK, bpy, CUFF, digest, HAND_MESHES,
                          hash_value, object_contract, OFFSET, PADS, patch,
                          pull_bag, RIG, SCENE, selected_scene, set_frame, shaft_coordinates,
                          signature, SLEEVE, TIP, tree, V, world)
from measure_pull import BEARING, closed, contact_record, curve_record, inside, KNOB, samples
from build_rough import CONTROLS

INDEX = TIP[0], SLEEVE[0]
THUMB = TIP[-1]
LINE = 'Line | spool to tip guide.001'
BAIL_LINE = (LINE, 'Line | static drop.001', 'External bail arch.001', 'Bail hinge +1.001', 'Bail hinge -1.001')
EXTRA = ('Turned cream cuff.001', 'Arm • bending loops.001', 'Sleeve • folded cotton.001')
PREFIX = ('Vest','Welt','Shirt','Undershirt','Hood','Face','Lip','Cheek','Nose','Mouth','Jaw','Eye','Iris','Pupil','Hair','Cap','Scarf','Torso','Chin')
TRANSIT = ((250, 255), (287, 294))

def grid(step, a, z):
    return {i/step for i in range(a*step, z*step+1)}

def within(f, intervals=TRANSIT):
    return any(a <= f <= z for a,z in intervals)

def runs(fs, seq):
    result, active = [], False
    fs = set(fs)
    for f in seq:
        if f in fs:
            if not active: result.append([f, f])
            else: result[-1][1] = f
        active = f in fs
    return result

def canonical(vals):
    return array('f', (v if v else 0. for v in vals)).tobytes()

def matrix(m):
    return canonical(v for r in m for v in r)

def scope(s, o, rig):
    meshes, keys = {}, {}
    for x in sorted(o, key=lambda z:z.name):
        if x.type != 'MESH': continue
        d = x.data
        meshes[x.name] = hash_value(([(u.name,u.active_render,[tuple(v.uv) for v in u.data]) for u in d.uv_layers],
                                    [m.name for m in d.materials], [(p.material_index,p.use_smooth,tuple(p.vertices)) for p in d.polygons],
                                    [(m.name,m.type) for m in x.modifiers]))
        if not d.shape_keys: continue
        keys[x.name] = {k.name: hash_value((k.relative_key.name,k.mute,k.slider_min,k.slider_max,k.vertex_group,[tuple(v.co) for v in k.data]))
                        for k in d.shape_keys.key_blocks}
    bag = pull_bag(rig)
    assert bag.slot.identifier
    actions, meta = {}, {}
    for a in bpy.data.actions:
        actions[a.name] = {(i,j,b.slot.identifier,c.data_path,c.array_index): (*curve_record(c), c.group.name if c.group else None,
                            tuple(m.type for m in c.modifiers), tuple(tuple(p.co) for p in c.sampled_points))
                           for i,l in enumerate(a.layers) for j,st in enumerate(l.strips) for b in st.channelbags for c in b.fcurves}
        meta[a.name] = (tuple(a.frame_range),a.use_frame_range,a.use_cyclic,tuple((l.name,len(l.strips)) for l in a.layers),tuple(sl.identifier for sl in a.slots))
    strips = [(x.name,[(tr.name,tr.mute,tr.is_solo,[(st.name,st.action.name if st.action else None,
              st.action_slot.identifier if st.action_slot else None,
              [getattr(st,k) for k in ('frame_start','frame_end','action_frame_start','action_frame_end','scale','repeat','blend_type','influence',
                                      'extrapolation','mute','use_reverse','use_animated_time','use_animated_influence')])
               for st in tr.strips]) for tr in x.animation_data.nla_tracks],x.animation_data.action.name if x.animation_data.action else None)
              for x in sorted(o,key=lambda z:z.name) if x.animation_data]
    timing = (s.render.fps,s.render.fps_base,s.frame_start,s.frame_end,s.frame_preview_start,s.frame_preview_end,[(m.name,m.frame) for m in s.timeline_markers],strips)
    fixed = {'rest_mesh_weights_socket':hash_value(signature(s,o,rig,o[OFFSET])), 'object_driver_contract':hash_value(object_contract(s)),
             'mesh_uv_slot_poly_modifier_inventory':hash_value(meshes), 'scene_nla_timing':hash_value(timing), 'action_metadata':hash_value(meta)}
    return fixed, keys, actions

def scan(path, seq):
    print('OPEN',path,flush=True)
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False)
    s=selected_scene(SCENE); o=s.objects; rig=o[RIG]; rod=o[OFFSET]
    set_frame(s,1)
    fixed,keys,actions=scope(s,o,rig)
    gear=sorted(x.name for x in rod.children_recursive if x.type in ('MESH','CURVE') and x.name!=BLANK)
    context=sorted(x.name for x in o if x.type=='MESH' and x.name not in HAND_MESHES and
                   (x.name.startswith(PREFIX) or any(g.name in {'head','jaw','chest'} for g in x.vertex_groups)))
    assert set(BAIL_LINE)<=set(gear) and len(PADS)==6
    pairs=tuple(combinations(HAND_MESHES,2))+tuple(product(HAND_MESHES,[*gear,*context,*EXTRA]))
    names={n for pair in pairs for n in pair}|{BLANK}
    gap_pairs=[*product(INDEX,BAIL_LINE), *product(INDEX,TIP[1:]), *product((THUMB,),(*TIP[:4],*SLEEVE))]
    objects=sorted(o,key=lambda x:x.name)
    frames,evals,knob_rows={}, {}, {}
    solid_cache={}
    for f in sorted(set(seq)|grid(32,245,303)):
        set_frame(s,f)
        dep=bpy.context.evaluated_depsgraph_get(); er=rig.evaluated_get(dep); b=er.pose.bones
        primary=f in seq
        geo={}; fields={}
        for x in (objects if primary else (o[TIP[0]],o[THUMB],o[KNOB])):
            n=x.name; ev=x.evaluated_get(dep); mtx=ev.matrix_world
            if primary:
                fields['M:'+n]=hashlib.sha256(matrix(mtx)).digest()
                fields['V:'+n]=bytes((ev.hide_render,ev.hide_viewport))
            if ev.type not in ('MESH','CURVE'): continue
            m=ev.to_mesh()
            if m is None: continue
            m.calc_loop_triangles(); ts=[tuple(t.vertices) for t in m.loop_triangles]
            if primary:
                co=array('f',[0])*(3*len(m.vertices));m.vertices.foreach_get('co',co)
                # Canonicalize IEEE signed zero only; retain all other float32 bits.
                bits=array('I'); bits.frombytes(co.tobytes())
                raw=co.tobytes() if 0x80000000 not in bits else array('I',(0 if u==0x80000000 else u for u in bits)).tobytes()
                fields['X:'+n]=hashlib.sha256(raw).digest()
                fields['T:'+n]=hashlib.sha256(array('I',(v for t in ts for v in t)).tobytes()).digest()
            if n in names: geo[n]=([mtx @ v.co for v in m.vertices],ts)
            ev.to_mesh_clear()
        bv={}
        def bt(n):
            if n not in bv: bv[n]=tree(geo[n])
            return bv[n]
        def ov(x,y):
            return len(bt(x).overlap(bt(y)))
        knob_count={p:ov(p,KNOB) for p in (TIP[0],THUMB)}
        op=None
        if all(knob_count.values()):
            op=contact_record((TIP[0],THUMB),KNOB,geo,{n:bt(n) for n in (*knob_count,KNOB)},
                              lambda x,y:bt(x).overlap(bt(y)),world(rod),world(o[BEARING]).translation,True).get('opposition_deg')
        knob_rows[f]=(knob_count,op,er['Crank phase'],er['Knob free spin'])
        if not primary: continue
        for bone in b: fields['B:'+bone.name]=hashlib.sha256(matrix(bone.matrix)).digest()
        for k in (*CONTROLS,*ALL_GATES): fields['C:'+k]=canonical([er[k]])
        for n in (*TIP,*SLEEVE):
            for k in o[n].data.shape_keys.key_blocks:
                fields['K:'+n+':'+k.name]=canonical([k.value])
        evals[f]=fields
        bounds={n:tuple(tuple(fn(v[j] for v in vs) for j in range(3)) for fn in (min,max))
                for n,(vs,ts) in geo.items() if ts}
        def hit(x,y):
            if x not in bounds or y not in bounds: return 0
            a,b=bounds[x];c,d=bounds[y]
            if any(a[j]>d[j] or c[j]>b[j] for j in range(3)): return 0
            k=ov(x,y)
            if k: return k
            for u,v in ((x,y),(y,x)):
                ts=geo[u][1]; cachekey=(u,len(geo[u][0]),len(ts))
                if cachekey not in solid_cache: solid_cache[cachekey]=closed(ts)
                lo,hi=bounds[u]
                if solid_cache[cachekey] and any(inside(p,bt(u)) for p in geo[v][0] if all(lo[j]<=p[j]<=hi[j] for j in range(3))):
                    return -1
            return 0
        hits={(x,y):k for x,y in pairs if (k:=hit(x,y))}
        gaps={}
        if within(f):
            for x,y in gap_pairs:
                if (x,y) in gaps or x not in bounds or y not in bounds: continue
                if hit(x,y): gaps[x,y]=0.
                else: gaps[x,y]=min(bt(u).find_nearest(p)[3] for u,v in ((x,y),(y,x)) for p in geo[v][0])
        axial=(b['hand.L'].matrix @ b['hand.L'].bone.matrix_local.inverted()).to_quaternion() @ V((1,0,0))
        c={}; pts=[]; caps={}; shaft=tree(geo[BLANK]); bv[BLANK]=shaft
        assert closed(geo[BLANK][1]) if f==min(seq) else True
        for n in (*PADS,*SLEEVE,CUFF,*EXTRA):
            k=hit(n,BLANK); q=None
            if k:
                r,q=patch(geo[n],shaft,n,7 if n in PADS else 4,axial)
                r['hit']=k; c[n]=r
            if n in PADS: pts.append(q)
            if n in TIP and (255<=f<=287 or (n==TIP[0] and 252<=f<=255)):
                vs,ts=geo[n]; cap=(vs,[t for t in ts if min(t)>=len(vs)-(12 if n==THUMB else 10)])
                assert cap[1]
                caps[n]=(len(shaft.overlap(tree(cap))),sum(inside(p,shaft) for p in samples(cap,4)))
        dirs=shaft_coordinates(pts,geo[BLANK][0]); opposition={}
        if all(v is not None for v,_ in dirs[:4]):
            mean=sum((v for v,_ in dirs[:4]),V()).normalized()
            opposition={n:math.degrees(mean.angle(v)) for n,(v,_) in zip(PADS[-2:],dirs[-2:]) if v is not None}
        frames[f]={'hits':hits,'gaps':gaps,'c':c,'caps':caps,'opposition':opposition,
                   'wrist':math.degrees(b['forearm.L'].y_axis.angle(b['hand.L'].y_axis))}
        if f in (250,255,270,287,294): print('sampled through',f,flush=True)
    print('DONE',path,flush=True)
    return dict(fixed=fixed,keys=keys,actions=actions,frames=frames,evals=evals,knob=knob_rows,context=context,gear=gear)

def differences(a,b):
    return sorted(k for k in a.keys()|b.keys() if a.get(k)!=b.get(k))

def compare(x,y,seq):
    ed=defaultdict(list)
    for f in seq:
        for k in differences(x['evals'][f],y['evals'][f]): ed[k].append(f)
    changed={}
    for n in differences(x['actions'],y['actions']):
        ax=x['actions'].get(n,{}); ay=y['actions'].get(n,{})
        records=[]
        for k in differences(ax,ay):
            v=ax.get(k); w=ay.get(k)
            if v and w:
                vx={r[0][0]:r for r in v[4]}; wx={r[0][0]:r for r in w[4]}
                times=differences(vx,wx)
                records.append({'curve':k,'key_times_action':times,'added_or_missing_times':sorted(vx.keys()^wx.keys()),
                     'only_values_and_handle_y':v[:4]==w[:4] and v[5:]==w[5:] and vx.keys()==wx.keys() and all(
                       tuple(p[0] for p in vx[t][:3])==tuple(p[0] for p in wx[t][:3]) and vx[t][3:]==wx[t][3:] for t in times)})
            else: records.append({'curve':k,'added_or_missing_curve':True})
        changed[n]=records
    return dict(fixed_differences=differences(x['fixed'],y['fixed']),
                shape_differences={n:differences(x['keys'].get(n,{}),y['keys'].get(n,{})) for n in differences(x['keys'],y['keys'])},
                changed_action_curves=changed, eval_field_count=sorted({len(r) for r in x['evals'].values()}),
                evaluated_differences={k:{'samples':len(v),'runs':runs(v,seq)} for k,v in sorted(ed.items())})

def summary(data,seq):
    rows=data['frames']; held=[f for f in seq if 255<=f<=287]
    def value(f,p,k): return rows[f]['c'].get(p,{}).get(k)
    def depth(f,p): return value(f,p,'inside_depth_BU') or 0.
    def span(vals): return [min(vals),max(vals)] if vals else None
    def pack(dd,ss=seq):
        return {' × '.join(k):{'count':len(v),'runs':runs(v,ss),'peak_pairs_at':max((q,f) for f,q in v.items()),
                              'containment_samples':sum(q<0 for q in v.values())} for k,v in sorted(dd.items())}
    collisions=defaultdict(dict); gaps=defaultdict(list)
    for f in seq:
        for k,v in rows[f]['hits'].items(): collisions[k][f]=v
        for k,v in rows[f]['gaps'].items(): gaps[k].append((v,f))
    knob=data['knob']; ks=sorted(knob); ret=[(v[1],f) for f,v in knob.items() if f>=294 and v[1] is not None]
    contact={p:{f for f in seq if value(f,p,'distal_pad_crossings') and depth(f,p)>0} for p in PADS}
    simultaneous=set.intersection(*contact.values())
    return dict(collision_samples=pack(collisions), gap_min_BU_at={' × '.join(k):min(v) for k,v in sorted(gaps.items())},
                all_six_count=len(simultaneous.intersection(held)), all_six_runs=runs(simultaneous,seq),
                contact_runs={p:runs(v,seq) for p,v in contact.items()},
                held_depth={p:span([(depth(f,p),f) for f in held]) for p in PADS},
                held_setback={p:span([(value(f,p,'terminal_setback_BU'),f) for f in held if value(f,p,'terminal_setback_BU') is not None]) for p in TIP[:4]},
                held_opposition={p:span([(rows[f]['opposition'][p],f) for f in held if p in rows[f]['opposition']]) for p in PADS[-2:]},
                cap_hits={p:[(f,*rows[f]['caps'][p]) for f in seq if p in rows[f]['caps'] and any(rows[f]['caps'][p])] for p in TIP},
                unexpected_shaft_hits={p:[(f,rows[f]['c'][p]['hit'],depth(f,p)) for f in seq if p in rows[f]['c']] for p in (*SLEEVE,CUFF,*EXTRA)},
                peak_index_inbound_depth=max((depth(f,TIP[0]),f) for f in seq if 252<=f<=255),
                peak_transit_depth=max((depth(f,p),f,p) for f in seq if f not in held for p in (*PADS,*SLEEVE)),
                peak_wrist=max((r['wrist'],f) for f,r in rows.items()),
                knob_runs={p:runs((f for f,v in knob.items() if v[0][p]),ks) for p in (TIP[0],THUMB)}, knob_samples=len(ks),
                knob_return_opposition=span(ret), knob_return_count=len(ret), max_abs_crank_and_free_spin=[max(abs(v[i]) for v in knob.values()) for i in (2,3)])

def introduced(x,y,seq):
    h=defaultdict(list); increased=defaultdict(list); shaft=defaultdict(list)
    for f in seq:
        xr=x['frames'][f]; yr=y['frames'][f]
        for k,v in xr['hits'].items():
            if k not in yr['hits']: h[' × '.join(k)].append((f,v))
            elif v>yr['hits'][k]: increased[' × '.join(k)].append((f,v,yr['hits'][k]))
        for p,r in xr['c'].items():
            d=r['inside_depth_BU'] or 0.; old=yr['c'].get(p,{}).get('inside_depth_BU') or 0.
            if d>old+1e-6: shaft[p].append((f,d,old))
    return {'new_hit_samples':dict(h),'increased_pair_count_samples':dict(increased),'shaft_depth_increase_over_1e-6':dict(shaft)}

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for k in ('candidate','rounded','audited','results'): ap.add_argument('--'+k,type=Path,required=True)
    ap.add_argument('--transit-rate',type=int,default=64,choices=(64,128,256))
    args=ap.parse_args(sys.argv[sys.argv.index('--')+1:]); assert not args.results.exists()
    files={k:getattr(args,k).resolve() for k in ('candidate','rounded','audited')}
    sha={k:digest(p) for k,p in files.items()}
    seq=sorted(grid(8,245,303)|set.union(*(grid(args.transit_rate,a,z) for a,z in TRANSIT)))
    data={k:scan(p,seq) for k,p in files.items()}; x,y,z=(data[k] for k in files)
    for k,p in files.items(): assert digest(p)==sha[k]
    assert x['gear']==y['gear']==z['gear'] and x['context']==y['context']==z['context']
    result=dict(sha256=sha,scene_samples=len(seq),transit_rate=args.transit_rate,
                transit_counts=[sum(a<=f<=b for f in seq) for a,b in TRANSIT],
                surrounding_252_to_255_count=sum(252<=f<=255 for f in seq), loaded_count=sum(255<=f<=287 for f in seq),
                context=x['context'],gear=x['gear'], compared={k:compare(u,v,seq) for k,u,v in (
                   ('candidate_vs_rounded',x,y),('rounded_vs_audited',y,z))},
                new_vs_rounded=introduced(x,y,seq), new_vs_audited=introduced(x,z,seq),
                metrics={k:summary(d,seq) for k,d in data.items()})
    args.results.write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')
    print('MEASUREMENT COMPLETE',len(seq),'poses per file;',args.results,flush=True)

if __name__=='__main__': main()
