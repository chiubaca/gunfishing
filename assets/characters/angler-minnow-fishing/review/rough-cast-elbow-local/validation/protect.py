"""Read-only exact saved/evaluated comparisons. No export, no in-memory scene edits."""
import sys
from pathlib import Path
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import *
from audit import keydata
from build_rough import OFFSET

def dh(data): return hashlib.sha256(repr(data).encode()).hexdigest()
def num(x): return np.asarray(x,dtype=np.float32).tobytes()
def keys(o,dg):
    d=o.data.shape_keys
    return {k.name:k.value for k in list(d.evaluated_get(dg).key_blocks)[1:]} if d else {}

def static(s):
    h=protected_scope(s)
    for k in ('original actions including Pull','all_non_Pull_actions','rest mesh/UV/slots/weights/other shape keys'): h.pop(k,None)
    h['protected actions']=dh(sorted((a.name,action_hash(a)) for a in bpy.data.actions if a.name not in {'Cast',*(f'Cast | {x}' for x in SHAPES.values())}))
    h['rest mesh UV topology weights slots and protected shape data']=dh([
        (o.name,[tuple(v.co) for v in o.data.vertices], [tuple(e.vertices) for e in o.data.edges],
         [(tuple(p.vertices),p.material_index,p.use_smooth) for p in o.data.polygons],
         [(g.name,g.lock_weight) for g in o.vertex_groups], [[(g.group,g.weight) for g in v.groups] for v in o.data.vertices],
         [(u.name,u.active_render,[tuple(x.uv) for x in u.data]) for u in o.data.uv_layers],
         [m.name if m else None for m in o.data.materials],
         [(m.type,m.name,getattr(getattr(m,'object',None),'name',None)) for m in o.modifiers],
         [(k.name,k.relative_key.name,k.mute,k.vertex_group, [tuple(x.co) for x in k.data])
          for k in o.data.shape_keys.key_blocks] if o.data.shape_keys and o.name not in SHAPES else [])
        for o in sorted(bpy.data.objects,key=lambda o:o.name) if o.type=='MESH'])
    h['bind']=dh([(o.name,[(b.name,b.parent.name if b.parent else None,tuple(tuple(row) for row in b.matrix_local),tuple(b.head_local),tuple(b.tail_local),b.use_deform) for b in o.data.bones]) for o in sorted(bpy.data.objects,key=lambda o:o.name) if o.type=='ARMATURE'])
    h['images']=dh(sorted((i.name,i.filepath,i.source,tuple(i.size),i.colorspace_settings.name,[(p.filepath,hashlib.sha256(p.packed_file.data).hexdigest()) for p in i.packed_files]) for i in bpy.data.images))
    h['clock']=dh([(c.name,c.frame_start,c.frame_end,c.render.fps,c.render.fps_base,[(m.name,m.frame) for m in c.timeline_markers],c.unit_settings.system,c.unit_settings.scale_length) for c in sorted(bpy.data.scenes,key=lambda c:c.name)])
    return h

def local_keys(s):
    out={}
    for n,label in SHAPES.items():
        o=s.objects[n]; d=o.data.shape_keys; bs,k=d.key_blocks
        assert d.use_relative and o.data.users==1 and len(o.users_scene)==1
        assert bs.name=='Basis' and k.name==label and k.relative_key==bs and not k.mute and not k.vertex_group
        assert len(d.animation_data.drivers)==len(d.animation_data.nla_tracks)==0
        rest=np.array([tuple(x.co) for x in o.data.vertices]); basis=np.array([tuple(x.co) for x in bs.data]); assert np.array_equal(rest,basis)
        delta=np.array([tuple(x.co) for x in k.data])-rest
        ids=np.flatnonzero(np.any(delta!=0,axis=1)).tolist()
        a,b=(2,5) if n==ARM else (5,8)
        assert ids==list(range(12*a,12*b)), ids
        an=d.animation_data; ac=an.action; bag=ac.layers[0].strips[0].channelbag(an.action_slot)
        f,=bag.fcurves; assert f.data_path==k.path_from_id('value') and not f.modifiers and not f.mute and f.extrapolation=='CONSTANT'
        p=f.keyframe_points
        assert [tuple(i.co) for i in p]==[(32,0),(36,1),(44,1),(52,0)]
        assert all(i.interpolation=='BEZIER' and i.co.y==i.handle_left.y==i.handle_right.y for i in p)
        assert all(a.co.x<a.handle_right.x<b.handle_left.x<b.co.x for a,b in zip(p,p[1:]))
        out[n]={'indices':ids,'max_local_BU':float(np.linalg.norm(delta,axis=1).max()),'keys':[keydata(x) for x in p]}
    return out

def evaluate(s,f,mode):
    set_frame(s,f); dg=bpy.context.evaluated_depsgraph_get(); rig=s.objects[RIG].evaluated_get(dg)
    h=hashlib.sha256(); left=hashlib.sha256(); fabric={}
    dense=mode=='dense'; onlyleft=mode=='left'; interior=dense or mode=='inside' or onlyleft
    for b in rig.pose.bones:
        is_l=b.name.endswith('.L') and b.name.startswith(('upper_arm','forearm','hand','digit','thumb'))
        (left if is_l and interior else h).update(b.name.encode()+num(b.matrix))
    for n in sorted(rig.keys()):
        if isinstance(rig[n],(float,int)): h.update(n.encode()+num([rig[n]]))
    meshes_l={}; shapes={}; visible={}; feet={}; shape_geo={}
    equip={o.name for o in s.objects[OFFSET].children_recursive}|{OFFSET,'Rod | grip socket','Line | static drop.001'}
    for o in sorted(s.objects,key=lambda o:o.name):
        n=o.name
        if onlyleft and n not in LEFT: continue
        if dense and not(n in LEFT|RIGHT|equip|set(SOLES)): continue
        e=o.evaluated_get(dg); head=n.encode()+num(e.matrix_world)+bytes([e.hide_render,e.hide_viewport])
        if n in equip and f in {30.75,30.9921875,31,32,52}: visible[n]=not e.hide_render
        a=coordinates(e) if e.type in ('MESH','CURVE') else np.empty((0,3),np.float32)
        if e.type=='CAMERA': head+=num([e.data.ortho_scale,e.data.lens,e.data.shift_x,e.data.shift_y,e.data.clip_start,e.data.clip_end])
        if n in ACTIONS or n in SHAPES:
            if f in replay_set: shape_geo[n]=hashlib.sha256(head+a.tobytes()).hexdigest()
            k=keys(o,dg)
            if n in ACTIONS:
                fabric[n]=k
                h.update(repr(k).encode())
            else:
                shapes[n]=list(k.values())[0] if k else 0
        if interior and n in LEFT:
            left.update(head+a.tobytes())
            if onlyleft: meshes_l[n]=(head,a)
        elif interior and n in SHAPES:
            start,stop=(24,60) if n==ARM else (60,96)
            h.update(head+a[:start].tobytes()+a[stop:].tobytes())
        else: h.update(head+a.tobytes())
        if n in SOLES:
            mat=np.array(e.matrix_world,dtype=np.float64); feet[n]=a@mat[:3,:3].T+mat[:3,3]
    return (h.hexdigest(),left.hexdigest(),fabric,shapes,visible,feet,shape_geo)

def collect(path):
    s=open_scene(path); info=static(s) if path!=STUDY else None
    ch=channels(s.objects[RIG]); sk=local_keys(s) if path==CAND else None
    if path==STUDY:
        rows={f:evaluate(s,f,'left')[1] for f in dense}; return (ch,rows)
    sets={
      'cast_exterior':[(f,'full') for f in FRAMES(1,61,8) if f<=32 or f>=52],
      'cast_window_whole_protected':[(f,'inside' if 32<f<52 else 'full') for f in FRAMES(32,52,8)],
      'cast_dense':[(f,'dense') for f in dense],
      'reel':[(f,'full') for f in FRAMES(81,225,8)],
      'pull':[(f,'full') for f in sorted(set(FRAMES(245,303,8))|set(FRAMES(*GATE,32)))],
      'jumps':[(f,'inside' if 32<f<52 else 'full') for f in replay_frames]}
    dst={}; feet_stats={}; release={}
    for tag,fs in sets.items():
        print(path.name,tag,len(fs),flush=True)
        rows=dst[tag]=[]
        for f,mode in fs:
            h,l,fa,sh,vi,feet,sg=evaluate(s,f,mode)
            rows.append((f,h,l,fa,sh,vi,sg))
            if tag.startswith('cast'):
                for n,p in feet.items():
                    z=float(p[:,2].min())
                    if n not in feet_stats:
                        m=np.flatnonzero(p[:,2]<z+.0002); i=m[np.argmin(p[m,1])]; feet_stats[n]=[z,i,p[i],0.]
                    q=feet_stats[n];q[0]=min(z,q[0]);q[3]=max(float(np.linalg.norm(p[q[1]]-q[2])),q[3])
            if vi:
                release[f]={n:v for n,v in vi.items() if n.startswith(('Line','Lure'))}
    return info,ch,sk,dst,{n:[r[0]-.002,r[3]] for n,r in feet_stats.items()},release

dense=FRAMES(32,52,128)
replay_frames=(*JUMPS,42,52,31,36,32,44,52.0078125,51.9921875,31.9921875,32.0078125,30.9921875,31,42,32,52,42)
replay_set=set(replay_frames)

def study_curve(curve):
    def key(k): return k[:7] if k[5] in {"LINEAR","CONSTANT","BEZIER"} else k
    return (*curve[:2],*[list(map(key, keys)) for keys in curve[2:]])
if __name__=='__main__':
    head=pins()
    a,b,c=collect(BASE),collect(CAND),collect(STUDY)
    checks={}; differences=[k for k in a[0].keys()|b[0].keys() if a[0].get(k)!=b[0].get(k)]
    ca,cb,cc=a[1],b[1],c[0]
    changed=[k for k in sorted(ca.keys()|cb.keys()) if ca.get(k)!=cb.get(k)]
    exact_left=[k for k in cb if k[0] in LROT and study_curve(cb[k])==study_curve(cc[k])]
    for tag, rows in a[3].items():
        br=b[3][tag]; mismatch=[]; fa=[]; vg=[]; badshape=[]; badpull=[]; jumps=[]
        if tag=='jumps':
            ordered={}
            for t in ('cast_dense','cast_exterior','cast_window_whole_protected','reel','pull'):
                for r in b[3][t]:
                    if r[0] in replay_set: ordered[r[0]]=r[3],r[4],r[6]
        for x,y in zip(rows,br,strict=True):
            f,h,l,fabric,shapes,vis,sg=y
            if x[1]!=h:mismatch.append(f)
            if x[3]!=fabric:fa.append(f)
            if x[5]!=vis:vg.append(f)
            if any(not 0<=v<=1 or (not 32<f<52 and v!=0) or (36<=f<=44 and v!=1) for v in shapes.values()):badshape.append(f)
            if not GATE[0]<f<GATE[1] and any(v for d in fabric.values() for v in d.values()):badpull.append(f)
            if tag=='jumps' and f in ordered and (any(fabric.get(n)!=v for n,v in ordered[f][0].items()) or shapes!=ordered[f][1] or any(sg.get(n)!=v for n,v in ordered[f][2].items())):jumps.append(f)
        checks[tag]=dict(samples=len(rows),protected_mismatch=mismatch,pull_key_mismatch=fa,visibility_mismatch=vg,bad_cast_gate=badshape,bad_pull_gate=badpull,jump_vs_ordered_keys_mismatch=jumps,hash_base=dh([r[1] for r in rows]),hash_candidate=dh([r[1] for r in br]))
    diff_left=[f for f,_,l,*_ in b[3]['cast_dense'] if l!=c[1][f]]
    repeat={}
    unstable=[]
    for f,_,_,fa,sh,_,sg in b[3]['jumps']:
        if f in repeat and repeat[f]!=(fa,sh,sg): unstable.append(f)
        repeat[f]=(fa,sh,sg)
    report=dict(pins=head,static_digest=b[0],static_differences=differences,Cast_curve_count=len(cb),changed_channels=changed,exact_left_study_curves=exact_left,left_study_non_evaluating_metadata_different_curves=[k for k in exact_left if cb[k]!=cc[k]],left_mesh_and_FK_dense_samples=len(dense),left_study_mismatches=diff_left,local_keys=b[2],evaluated=checks,repeated_jump_gate_mismatches=unstable,feet_gap_and_drift=b[4],visibility=b[5],pins_after=pins())
    write('protection.json',report)
    ok=not (differences or diff_left or unstable or len(changed)!=12 or set(k[0] for k in changed)!=LROT or len(exact_left)!=12 or any(v for t in checks.values() for k,v in t.items() if isinstance(v,list)))
    print('protection pass:',ok,flush=True)
    if not ok: raise ValueError('Protection mismatch; see protection.json')
