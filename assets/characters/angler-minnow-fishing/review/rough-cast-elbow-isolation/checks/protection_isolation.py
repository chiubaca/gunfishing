import sys
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from isocommon import *
from protect import evaluate,static,dh,dense,study_curve,num,keys
from measure_pressure import Geo

def shapes(s):
    out={}
    for n in (ARM,SL):
        o=s.objects[n];d=o.data.shape_keys
        if d is None: continue
        bs,k=d.key_blocks
        assert d.use_relative and o.data.users==len(o.users_scene)==1
        rest=np.array([tuple(v.co) for v in o.data.vertices]); basis=np.array([tuple(v.co) for v in bs.data]); coords=np.array([tuple(v.co) for v in k.data]); assert np.array_equal(rest,basis)
        mask=np.flatnonzero((coords!=basis).any(1)).tolist()
        assert mask==list(range(*( (24,60) if n==ARM else (60,96))))
        an=d.animation_data
        assert len(an.drivers)==len(an.nla_tracks)==0
        out[n]=dict(metadata=[bs.name,k.name,k.relative_key.name,k.mute,k.vertex_group,k.slider_min,k.slider_max],vertex_ids=mask,coordinate_hash=dh(coords.tolist()),action_hash=action_hash(an.action),action_name=an.action.name,slot=an.action_slot.identifier)
    return out

def corrected(s,f):
    dg=bpy.context.evaluated_depsgraph_get(); r={}
    for n in (ARM,SL):
        o=s.objects[n]; e=o.evaluated_get(dg); g=Geo(e); rest=g.local
        kval=keys(o,dg)
        if kval:
            val,=kval.values(); assert 0<=val<=1 and (32<f<52 or val==0) and (not 36<=f<=44 or val==1)
        r[n]=(hashlib.sha256(num(e.matrix_world)+rest.tobytes()+g.tris.tobytes()).hexdigest(),tuple(kval.values()) or (0.,))
    return r

def run():
    before=pins(); data={}
    fs={'dense':dense,'inside':FRAMES(32,52,8),'cast_exterior':[f for f in FRAMES(1,61,8) if f<=32 or f>=52], 'handoff':[30.75,30.9921875,31,31.9921875,52.0078125], 'reel':FRAMES(81,225,8),'pull':sorted(set(FRAMES(245,303,8))|set(FRAMES(*GATE,32)))}
    for mode,path in PATHS.items():
        s=open_scene(path); ch=channels(s.objects[RIG]); vals={}; sv={}
        if mode=='study':
            data[mode]=dict(cast=ch,left={f:evaluate(s,f,'left')[1] for f in dense});print(mode,len(dense),flush=True);continue
        st=static(s); sk=shapes(s); assert set(sk)==KEEP[mode]
        for tag,frames in fs.items():
            values={}
            for f in frames:
                h,l,*_=evaluate(s,f,tag if tag in ('dense','inside') else 'full')
                values[f]=(h,l,corrected(s,f) if tag=='dense' else {})
            vals[tag]=values
            print(mode,tag,len(values),flush=True)
        actions=sorted(a.name for a in bpy.data.actions)
        data[mode]=dict(static=st,cast=ch,shape=sk,vals=vals,actions=actions)
    b=data['stock']; c=data['both']; t=data['study']; checks={}
    for mode,r in data.items():
        if mode in ('study','stock'):continue
        sc=r['shape']; assert all(v==c['shape'][n] for n,v in sc.items())
        assert set(c['actions'])-set(r['actions'])=={v['action_name'] for n,v in c['shape'].items() if n not in KEEP[mode]}
        assert not(set(r['actions'])-set(c['actions']))
        assert r['static']==b['static'] and r['cast']==c['cast']
        changed=[k for k in r['cast'] if r['cast'][k]!=b['cast'][k]]
        assert len(changed)==12 and {k[0] for k in changed}==LROT and all(study_curve(r['cast'][k])==study_curve(t['cast'][k]) for k in changed)
        result={}
        for tag,rows in r['vals'].items():
            base=b['vals'][tag]; comb=c['vals'][tag]; result[tag]=dict(count=len(rows),protected_mismatch=[],left_mismatch=[],shape_mismatch=[],hash_protected=dh([v[0] for v in rows.values()]))
            for f,(h,l,co) in rows.items():
                if h!=base[f][0]:result[tag]['protected_mismatch'].append(f)
                if tag=='dense' and l!=t['left'][f]:result[tag]['left_mismatch'].append(f)
                if tag=='inside' and l!=comb[f][1]:result[tag]['left_mismatch'].append(f)
                for n,v in co.items():
                    ref=comb if n in KEEP[mode] else base
                    if v!=ref[f][2][n]:result[tag]['shape_mismatch'].append([f,n,v,ref[f][2][n]])
        checks[mode]=dict(saved_shape=sc,Cast_curves=len(r['cast']),Cast_changes_vs_stock=changed,static=r['static'],evaluated=result)
    save('protection.json',dict(pins_before=before,pins_after=pins(),modes=checks))
    assert not any(v for r in checks.values() for a in r['evaluated'].values() for k,v in a.items() if k.endswith('mismatch')), 'See protection.json'
    print('isolation protections PASS',flush=True)

if __name__=='__main__':run()
