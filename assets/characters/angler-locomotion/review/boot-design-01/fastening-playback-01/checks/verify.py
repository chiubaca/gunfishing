"""Read-only GLB/native diagnostic. Blender is used for pinned native evaluation,
triangle BVH and a separate import smoke, not for decoding exported animation."""
from collections import Counter
from functools import cached_property
from hashlib import sha256
from pathlib import Path
import json
import math
import struct

import bpy
from mathutils.bvhtree import BVHTree
import numpy as np

HERE = Path(__file__).resolve().parent
DESIGN = HERE.parents[1]
EXPORTS = HERE.parent / 'exports'
PIN = {
    'bare': (EXPORTS / 'bare.glb', 'b3d2c1a9b58366862d07f600ae13b1612ac330a14656546c616d21ebdedd0dfd'),
    'fitted': (EXPORTS / 'fitted.glb', '9f423eabc348bcf8ee67c657c87edfb5920296bc03fda901e8409f88de79926c'),
    'shipped': (DESIGN.parents[1] / 'export/boot-flex-02/angler-boot-flex-02.glb', '94d57a73c5e597dee32ab22df976cfecfbc8fc2e743a51e2f412dae5e13a2447'),
    'native_bare': (DESIGN / 'five-pad-tread-01/angler-boot-five-pad-tread-01.blend', 'd1da64b8f0bb0f93417d45975c98352fa366e431ddc2e6ce15bc631ccb543687'),
    'native_fitted': (DESIGN / 'fastening-fit-01/angler-boot-fastening-fit-01.blend', 'fb0d9f9ba4b51d6e3d4b106b3191f91a23aa4d818bbcc8b173a6e2ffe807f649'),
}
ROLES = dict(upper='Boot upper • panelled last .', cap='Boot cap • forefoot reinforcement .',
             sole='Sole • moulded arch notch .', strap='Boot fit 01 • instep strap .',
             buckle='Boot fit 01 • square buckle .')
MATS = dict(upper=('Playback • upper', 0x75), cap=('Playback • tapered cap', 0x85),
            sole=('Playback • sole and pads', 0x47), strap=('Playback • leather witness', 0x4f),
            buckle=('Playback • hoop witness', 0xc5), cuff=('Character • illustrated colour', None))
TRIS = dict(upper=1024, cap=336, sole=680, strap=584, buckle=96, cuff=156)
HARD = {ROLES[k]+s for k in ('strap', 'buckle') for s in 'RL'}
HIDDEN = {p+s for p in ('Boot Cuff .', 'Boot collar • structured padding .',
                      *(f'Boot blockout • {k} .' for k in ('faceted toe cap', 'instep strap',
                                                         'square buckle', 'heel loop'))) for s in 'RL'}
MARKS = [(side, start+i/4) for side, start in [('R', 2.75), ('L', 10.75)] for i in range(7)]
CLIPS = dict(Idle=72, Walk=32, Run=16, Sprint=12)
RIG = 'Angler | skeleton'
W_LIMIT = 2e-7
KEY_LIMIT = 1e-5
WITNESS_LIMIT = 1e-5


def digest(x):
    return sha256(x).hexdigest()


def zup(x):
    return x[..., [0, 2, 1]] * [1, -1, 1]


def mat4(trs):
    x, y, z, w = trs.get('rotation', (0, 0, 0, 1))
    r = np.array([[1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)],
                  [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)],
                  [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)]])
    a = np.eye(4)
    a[:3, :3] = r * trs.get('scale', (1, 1, 1))
    a[:3, 3] = trs.get('translation', (0, 0, 0))
    return a


def interpolate(t, times, data, mode, kind):
    i = np.searchsorted(times, t, side='right')-1
    if i < 0:
        return data[0]
    if i >= len(times)-1 or mode == 'STEP':
        return data[i]
    assert mode == 'LINEAR'
    a, b = data[i:i+2]
    f = (t-times[i]) / (times[i+1]-times[i])
    if kind != 'rotation':
        return a + f*(b-a)
    c = a @ b
    if c < 0:
        b, c = -b, -c
    if c >= 1:
        return a
    if 1-c*c <= np.finfo(float).eps:
        q = a + f*(b-a)
        return q/np.linalg.norm(q)
    angle = math.acos(c)
    return (math.sin((1-f)*angle)*a+math.sin(f*angle)*b)/math.sin(angle)


class GLB:
    def __init__(self, raw):
        magic, ver, n, jsize, tag = struct.unpack_from('<4sIII4s', raw)
        assert (magic, ver, n, tag) == (b'glTF', 2, len(raw), b'JSON')
        bsize, tag = struct.unpack_from('<I4s', raw, 20+jsize)
        assert (bsize, tag) == (len(raw)-28-jsize, b'BIN\0')
        self.d = json.loads(raw[20:20+jsize])
        self.bin = raw[28+jsize:]
        self.nodes = self.d['nodes']
        self.joint_ids = self.d['skins'][0]['joints']
        self.names = [n['name'] for n in self.nodes]
        assert len(set(self.names)) == len(self.names)
        self.meshnodes = [i for i,n in enumerate(self.nodes) if 'mesh' in n]
        self.ibm = self.arr(self.d['skins'][0]['inverseBindMatrices']).reshape(-1,4,4).transpose(0,2,1)
        self.anim = {}
        for a in self.d['animations']:
            targets = {}
            for c in a['channels']:
                n, k = c['target']['node'], c['target']['path']
                s = a['samplers'][c['sampler']]
                time, data = self.arr(s['input']).ravel().astype(float), self.arr(s['output']).astype(float)
                mode = s.get('interpolation','LINEAR')
                assert n in self.joint_ids and k in ('translation','rotation','scale') and (n,k) not in targets
                assert (len(time), data.shape[1]) == (len(data), 4 if k == 'rotation' else 3)
                assert time[0] == 0 and np.all(np.diff(time)>0) and mode in ('STEP','LINEAR')
                targets[n,k] = time,data,mode
            assert len(targets) == 3*len(self.joint_ids) and a['name'] not in self.anim
            self.anim[a['name']] = targets

    def view(self, i):
        v = self.d['bufferViews'][i]
        start = v.get('byteOffset',0)
        assert v['buffer'] == 0 and start+v['byteLength'] <= len(self.bin)
        return memoryview(self.bin)[start:start+v['byteLength']]

    def arr(self, i):
        a = self.d['accessors'][i]
        v = self.d['bufferViews'][a['bufferView']]
        dtype = np.dtype({5121:'u1', 5123:'<u2', 5125:'<u4',5126:'<f4'}[a['componentType']])
        width = {'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}[a['type']]
        assert not a.get('normalized') and 'sparse' not in a
        arr = np.ndarray((a['count'],width), dtype, self.view(a['bufferView']), a.get('byteOffset',0),
                         (v.get('byteStride', width*dtype.itemsize), dtype.itemsize))
        assert np.isfinite(arr).all()
        return arr

    def matrices(self, clip=None, time=0):
        trs = [dict(n) for n in self.nodes]
        if clip:
            for (n,k), (ts,a,mode) in self.anim[clip].items():
                trs[n][k] = interpolate(time,ts,a,mode,k)
        world = {}
        def walk(n, p):
            assert n not in world and 'matrix' not in trs[n]
            world[n] = p @ mat4(trs[n])
            for c in trs[n].get('children',[]):
                walk(c, world[n])
        for n in self.d['scenes'][self.d['scene']]['nodes']:
            walk(n,np.eye(4))
        assert set(world) == set(range(len(self.nodes)))
        assert all(np.array_equal(world[n],np.eye(4)) for n in self.meshnodes)
        return np.array([world[n] for n in self.joint_ids]) @ self.ibm

    @cached_property
    def primitives(self):
        result = {}
        for node in self.meshnodes:
            n = self.nodes[node]
            assert n['skin'] == 0
            for i, p in enumerate(self.d['meshes'][n['mesh']]['primitives']):
                assert p.get('mode',4)==4 and not p.get('extensions')
                assert set(p['attributes']) == {'POSITION','NORMAL','TEXCOORD_0','JOINTS_0','WEIGHTS_0'}
                a = {k:self.arr(v) for k,v in p['attributes'].items()}
                tri = self.arr(p['indices']).reshape(-1,3)
                assert len({len(v) for v in a.values()})==1 and tri.max()<len(a['POSITION'])
                assert a['JOINTS_0'].max()<len(self.joint_ids) and a['WEIGHTS_0'].min()>=0
                assert np.max(abs(a['WEIGHTS_0'].astype(float).sum(1)-1))<W_LIMIT
                for target in p.get('targets',[]):
                    for j in target.values():
                        assert len(self.arr(j))==len(a['POSITION'])
                result[self.names[node],self.d['materials'][p['material']]['name']] = (node,i,tri,a)
        return result


def skin(a, matrices, rows=slice(None)):
    x = a['POSITION'][rows].astype(float)
    w = a['WEIGHTS_0'][rows].astype(float)
    j = a['JOINTS_0'][rows]
    m = matrices[j]
    p = np.einsum('nvij,nj->nvi',m[:,:,:3,:3],x)+m[:,:,:3,3]
    return zup(np.einsum('nv,nvi->ni',w/w.sum(1,keepdims=True),p))


def layout(g, label):
    d=g.d
    assert len(d['scenes'])==len(d['skins'])==1 and len(set(g.joint_ids))==31
    assert not d.get('cameras') and not d.get('extensions') and not HIDDEN.intersection(g.names)
    assert len(g.meshnodes)==(12 if label=='fitted' else 8)
    assert set(g.names)&HARD==(HARD if label=='fitted' else set())
    assert len(g.primitives)==(15 if label=='fitted' else 11)
    assert len(d['materials'])==(6 if label=='fitted' else 4)
    for m in d['materials'][1:]:
        gray=next(gray for name,gray in MATS.values() if m['name']==name)
        lin=((gray/255+.055)/1.055)**2.4
        assert m['doubleSided'] and m.get('alphaMode','OPAQUE')=='OPAQUE'
        assert m['extensions']=={'KHR_materials_unlit':{}}
        assert set(m['pbrMetallicRoughness']) == {'baseColorFactor','metallicFactor','roughnessFactor'}
        assert np.max(abs(np.asarray(m['pbrMetallicRoughness']['baseColorFactor'])-np.array([lin]*3+[1])))<1e-7
    return {'mesh_nodes':len(g.meshnodes),'skinned_primitives':len(g.primitives),
            'triangles':sum(len(tri) for _,_,tri,_ in g.primitives.values()),
            'raw_weight_sum_max_error':max(float(np.max(abs(a['WEIGHTS_0'].astype(float).sum(1)-1)))
                                           for _,_,_,a in g.primitives.values())}


def equal_array(g,i,h,j):
    a,b=g.arr(i),h.arr(j)
    assert a.dtype==b.dtype and a.shape==b.shape and a.tobytes()==b.tobytes()


def protect(b,f,s):
    assert len(b.bin)==3803212 and f.bin.startswith(b.bin)
    for k in ('accessors','bufferViews','materials','meshes','nodes'):
        a,c=b.d[k],f.d[k][:len(b.d[k])]
        if k=='nodes':
            i=b.names.index(RIG)
            root=dict(c[i]); add=root['children'][len(a[i]['children']):]; root['children']=root['children'][:-len(add)]
            assert {f.names[j] for j in add}==HARD
            c[i]=root
        assert a==c,k
    for k in ('skins','animations','textures','samplers','images','scenes','scene'):
        assert b.d[k]==f.d[k],k
    assert b.nodes==s.nodes
    assert b.joint_ids==s.joint_ids
    assert {k:v for k,v in b.d['skins'][0].items() if k!='inverseBindMatrices'} == {k:v for k,v in s.d['skins'][0].items() if k!='inverseBindMatrices'}
    equal_array(b,b.d['skins'][0]['inverseBindMatrices'],s,s.d['skins'][0]['inverseBindMatrices'])
    assert len(b.d['images'])==len(s.d['images'])==1
    img,=b.d['images']; shipped_img,=s.d['images']
    assert img['mimeType']==shipped_img['mimeType']=='image/png' and img['name']==shipped_img['name']=='finish'
    png=b.view(img['bufferView']); assert png==s.view(shipped_img['bufferView'])
    assert bytes(png[:8])==b'\x89PNG\r\n\x1a\n'
    assert b.d['textures']==s.d['textures'] and b.d['samplers']==s.d['samplers']
    assert b.d['materials'][0]==s.d['materials'][0]
    assert set(b.anim)==set(f.anim)==set(s.anim)==set(CLIPS)
    clips={}
    for c,frames in CLIPS.items():
        channels=b.anim[c]
        assert channels.keys()==s.anim[c].keys()
        for k, (t,a,m) in channels.items():
            u,d,n=s.anim[c][k]
            assert m==n and np.array_equal(t,u) and np.array_equal(a,d)
        mx=max(float(ts[-1]) for ts,_,_ in channels.values())
        assert mx==np.float32(frames/24)
        for i in range(4*frames+1):
            t=i/96
            mat=b.matrices(c,t)
            assert np.array_equal(mat,f.matrices(c,t)) and np.array_equal(mat,s.matrices(c,t))
        clips[c]={'channels':len(channels),'seconds':mx,'interpolation':dict(Counter(m for _,_,m in channels.values())),
                  'matched_joint_matrix_samples':4*frames+1}
    count=0
    for n in b.meshnodes:
        if b.names[n]=='Legs and trail boots':
            continue
        x,y=(g.d['meshes'][g.nodes[n]['mesh']] for g in (b,s))
        assert {k:v for k,v in x.items() if k!='primitives'}=={k:v for k,v in y.items() if k!='primitives'}
        assert len(x['primitives'])==len(y['primitives'])
        for p,q in zip(x['primitives'],y['primitives']):
            assert p.get('mode',4)==q.get('mode',4)==4 and p['material']==q['material']==0
            equal_array(b,p['indices'],s,q['indices']); count+=1
            assert p['attributes'].keys()==q['attributes'].keys()
            for k in p['attributes']:
                equal_array(b,p['attributes'][k],s,q['attributes'][k]); count+=1
            assert len(p.get('targets',[]))==len(q.get('targets',[]))
            for pt,qt in zip(p.get('targets',[]),q.get('targets',[])):
                assert pt.keys()==qt.keys()
                for k in pt:
                    equal_array(b,pt[k],s,qt[k]); count+=1
    expr=b.d['meshes'][b.nodes[b.names.index('Expression • relaxed smile')]['mesh']]
    assert len(expr['weights'])==len(expr['primitives'][0]['targets'])==2
    return {'shared_Bin_prefix_bytes':len(b.bin),'joint_count':len(b.joint_ids),'clips':clips,
            'shipped_nonleg_accessor_payloads_matched':count, 'morph_names':expr['extras']['targetNames'],
            'morph_defaults':expr['weights'], 'atlas':{'dimensions':struct.unpack_from('>II',png,16),
            'sha256':digest(png),'bytes':len(png)}}


def part_name(role, side):
    return ('Turned cream cuff'+('.001' if side=='L' else '')) if role=='cuff' else ROLES[role]+side


def xyz(o):
    return np.asarray([tuple(o.matrix_world @ v.co) for v in o.data.vertices])


def cycles(vertices, triangles):
    for tri in triangles:
        a,b,c=(tuple(vertices[i]) for i in tri)
        yield min((a,b,c),(b,c,a),(c,a,b))


def native_setup(label,g):
    bpy.ops.wm.open_mainfile(filepath=str(PIN['native_'+label][0]),load_ui=False)
    rig=bpy.data.objects[RIG]; scene=bpy.context.scene
    assert (scene.render.fps,scene.render.fps_base)==(24,1)
    assert {a.name:tuple(a.frame_range) for a in bpy.data.actions}=={k:(1,1+f) for k,f in CLIPS.items()}
    visible={o.name:o for o in scene.objects if o.type=='MESH' and o.parent==rig and o.visible_get() and not o.hide_render}
    assert len(visible)==(124 if label=='fitted' else 120)
    assert all(scene.objects[n].hide_get() and scene.objects[n].hide_render for n in HIDDEN)
    assert set(visible)&HARD==(HARD if label=='fitted' else set())
    full_native=Counter()
    parts={}
    for name,o in visible.items():
        x=xyz(o)
        o.data.calc_loop_triangles()
        tri=np.asarray([tuple(t.vertices) for t in o.data.loop_triangles])
        full_native.update(cycles(x,tri))
        for side in 'RL':
            for role in TRIS:
                if name!=part_name(role,side):
                    continue
                group=name if name in HARD else ('Shorts and utility belt' if role=='cuff' else 'Legs and trail boots')
                node,i,gt,a=g.primitives[group,MATS[role][0]]
                z=zup(a['POSITION'])
                lookup={}
                for j,p in enumerate(z):
                    lookup.setdefault(tuple(p),[]).append(j)
                names=[g.names[n] for n in g.joint_ids]
                def weights(row):
                    return {names[i]:float(w) for i,w in zip(a['JOINTS_0'][row],a['WEIGHTS_0'][row]) if w>0}
                rows=[]
                delta=0
                for v,p in zip(o.data.vertices,x):
                    ws={o.vertex_groups[j.group].name:j.weight for j in v.groups if j.weight>0}
                    total=sum(ws.values())
                    ws={k:w/total for k,w in ws.items()}
                    options=lookup[tuple(p)]
                    found=[]
                    for row in options:
                        actual=weights(row)
                        if actual.keys()==ws.keys():
                            err=max(abs(actual[k]-w) for k,w in ws.items())
                            if err<W_LIMIT:
                                found.append(row); delta=max(delta,err)
                    assert found,(label,name,v.index)
                    rows.append(found)
                by_tri={}
                for idx,k in enumerate(cycles(z,gt)):
                    by_tri.setdefault(k,[]).append(idx)
                ti=[]
                for t,k in zip(tri,cycles(x,tri)):
                    options=by_tri[k]
                    matches=[i for i in options if any(all(r in rows[v] for r,v in zip(rot,t))
                                                         for rot in (gt[i],np.roll(gt[i],1),np.roll(gt[i],2)))]
                    assert matches,(label,name,t)
                    take=matches[0]; options.remove(take); ti.append(take)
                assert len(ti)==len(set(ti))==TRIS[role]
                # Keep actual GLB triangles and all their seam rows, not a retessellated surface.
                selected=gt[ti]; ids,reind=np.unique(selected,return_inverse=True)
                src_rows=np.array([r[0] for r in rows]); localtri=reind.reshape(-1,3)
                assert np.array_equal(z[ids][localtri],x[tri]) or list(cycles(z[ids],localtri))==list(cycles(x,tri))
                if role=='buckle':
                    nonzero=a['WEIGHTS_0'][ids]>0
                    assert np.all(nonzero.sum(1)==1) and set(names[j] for j in a['JOINTS_0'][ids][nonzero])=={'foot.'+side}
                parts[side,role]={'name':name,'node':node,'primitive':i,'a':a,'src_rows':src_rows,
                                  'x':x,'tri':tri,'ids':ids,'localtri':localtri,'ti':ti,'weight_delta':delta}
    full_glb=Counter()
    for _,_,tri,a in g.primitives.values():
        full_glb.update(cycles(zup(a['POSITION']),tri))
    # Compare the clinically relevant entire leg and shorts batches to the complete visible
    # source multiset as part of the global inventory, including hidden-names merged into batches.
    assert full_native==full_glb, (label,sum((full_native-full_glb).values()),sum((full_glb-full_native).values()))
    assert len(parts)==(12 if label=='fitted' else 8)
    rig.data.pose_position='POSE'
    rig.animation_data.use_nla=False
    rig.animation_data.action=bpy.data.actions['Run']
    rig.animation_data.action_slot=rig.animation_data.action.slots[0]
    return scene,visible,parts


def bvh(p):
    x,t=p
    return BVHTree.FromPolygons(x.tolist(),t.tolist(),all_triangles=True,epsilon=0)


def strict_segments(edges, tris, eps=1e-8):
    # Möller-Trumbore, using segments; exclude edge endpoints/boundary-only touches.
    v0,v1,v2=tris.transpose(1,0,2)
    e1,e2=v1-v0,v2-v0
    out=np.zeros(len(tris),bool)
    for i in range(3):
        p, d=edges[:,i],edges[:,(i+1)%3]-edges[:,i]
        h=np.cross(d,e2); det=np.einsum('ij,ij->i',e1,h)
        ok=np.abs(det)>1e-13
        inv=np.divide(1,det,out=np.zeros_like(det),where=ok)
        u=np.einsum('ij,ij->i',p-v0,h)*inv
        q=np.cross(p-v0,e1)
        v=np.einsum('ij,ij->i',d,q)*inv
        t=np.einsum('ij,ij->i',e2,q)*inv
        out |= ok & (u>eps)&(v>eps)&(u+v<1-eps)&(t>eps)&(t<1-eps)
    return out


def overlaps(a,b,hits):
    if not hits:
        return [0,0]
    ia,ib=np.asarray(hits).T
    x,y=a[0][a[1][ia]],b[0][b[1][ib]]
    return [len(hits),int(np.sum(strict_segments(x,y)|strict_segments(y,x)))]


def inside(x,p):
    # Oriented solid angle: works on closed, oriented triangulated hardware.
    a,b,c=(p[0][p[1]][None,:]-x[:,None,None]).transpose(2,0,1,3)
    la,lb,lc=(np.linalg.norm(v,axis=2) for v in (a,b,c))
    dot=lambda x,y:np.sum(x*y,axis=2)
    num=dot(a,np.cross(b,c)); den=la*lb*lc+dot(a,b)*lc+dot(b,c)*la+dot(c,a)*lb
    return abs(np.sum(np.arctan2(num,den),axis=1))>math.pi


def seating(objects,bv,pairs):
    s,b=(objects[k] for k in ('strap','buckle'))
    xs,xb=np.unique(s[0],axis=0),np.unique(b[0],axis=0)
    sa,bu=bv['strap'],bv['buckle']
    sd=min(bu.find_nearest(v)[3] for v in xs)
    bd=min(sa.find_nearest(v)[3] for v in xb)
    return {'BVH_and_strict_pairs':pairs,'inside_vertices_strap_in_buckle':int(sum(inside(xs,b))),
            'inside_vertices_buckle_in_strap':int(sum(inside(xb,s))),
            'min_vertex_to_opposite_surface_BU':min(sd,bd)}


def measure(objects):
    bv={role:bvh(p) for role,p in objects.items()}
    tests=[(k,'cuff') for k in objects if k!='cuff']
    if 'strap' in objects:
        tests.append(('strap','buckle'))
    pairs={f'{a} vs {b}':overlaps(objects[a],objects[b],bv[a].overlap(bv[b])) for a,b in tests}
    return pairs,seating(objects,bv,pairs['strap vs buckle']) if 'strap' in objects else None


def deform(rest,posed):
    def metrics(q):
        x=q[0][q[1]]
        e=np.roll(x,-1,axis=1)-x
        return np.linalg.norm(e,axis=2), np.linalg.norm(np.cross(e[:,0],e[:,1]),axis=1)
    a,b=metrics(rest); c,d=metrics(posed)
    assert a.min()>0 and b.min()>0
    return {'edge_ratio':[float((c/a).min()),float((c/a).max())],
            'area_ratio':[float((d/b).min()),float((d/b).max())]}


def unposed(part):
    return zup(part['a']['POSITION'][part['ids']]),part['localtri']


def exported(part,mat):
    return skin(part['a'],mat,part['ids']),part['localtri']


def samples(label,g,w):
    scene,visible,parts=native_setup(label,g)
    protected={}; rows=[]; pose_data={}; max_witness=0.0; max_native_witness=0.0
    for (side,frame),wr in zip(MARKS,w[label],strict=True):
        assert (side,frame)==(wr['side'],wr['frame'])
        phase=(frame-1)/24
        scene.frame_set(int(frame),subframe=frame%1)
        dg=bpy.context.evaluated_depsgraph_get()
        mat=g.matrices('Run',phase)
        native={}; gltf={}; metrics={}
        for (s,role),p in parts.items():
            if s!=side:
                continue
            h=wr['parts'][role]; assert (h['node'],h['primitive'],h['source_object'])==(p['node'],p['primitive'],p['name'])
            posed=xyz(visible[p['name']].evaluated_get(dg)); native[role]=(posed,p['tri'])
            gltf[role]=exported(p,mat)
            evo=skin(p['a'],mat,p['src_rows'])
            delta=float(np.linalg.norm(evo-posed,axis=1).max())
            if frame%1==0:
                assert delta<KEY_LIMIT,(label,frame,role,delta)
            lm={}
            for k,r in h['landmarks'].items():
                j,i=r['export_vertex_row'],r['source_vertex']
                p0=zup(p['a']['POSITION'][j]); p1=skin(p['a'],mat,[j])[0]
                assert np.array_equal(p0,p['x'][i]) and np.array_equal(p0,r['bind_XYZ_BU'])
                ew=float(np.linalg.norm(p1-r['exported_XYZ_BU'])); en=float(np.linalg.norm(posed[i]-r['native_XYZ_BU']))
                max_witness=max(max_witness,ew); max_native_witness=max(max_native_witness,en)
                assert max(ew,en)<WITNESS_LIMIT
                lm[k]={'native':posed[i].tolist(),'export':p1.tolist(),'delta_BU':float(np.linalg.norm(p1-posed[i]))}
            row={'source_object':p['name'],'node':p['node'],'primitive':p['primitive'],'triangles':len(p['ti']),
                 'max_native_export_delta_BU':delta, 'export_min_z_BU':float(gltf[role][0][:,2].min()),
                 'landmarks':lm}
            if role in ('strap','buckle'):
                row.update(deform(unposed(p),gltf[role]))
            else:
                pose_data[side,frame,role]=gltf[role][0].tobytes()
            metrics[role]=row
        ep,es=measure(gltf); np_,ns=measure(native)
        for pair,ev in ep.items():
            assert ev[0]==wr['surface_BVH'][pair]['exported_pairs'],(label,side,frame,pair,ev)
            assert np_[pair][0]==wr['surface_BVH'][pair]['native_pairs'],(label,side,frame,pair,np_[pair])
        if label=='fitted':
            assert ep['buckle vs cuff'][1]>0
            assert (ep['strap vs cuff'][1]>0)==(frame in (4,12))
            assert es['BVH_and_strict_pairs']==[0,0] and not(es['inside_vertices_strap_in_buckle'] or es['inside_vertices_buckle_in_strap'])
        assert ep['cap vs cuff']==ep['sole vs cuff']==[0,0]
        # Protected native pose check on all source-visible meshes, and all rig bones.
        hh=sha256()
        for n in sorted(set(visible)-HARD):
            hh.update(xyz(visible[n].evaluated_get(dg)).tobytes())
        for bone in bpy.data.objects[RIG].evaluated_get(dg).pose.bones:
            hh.update(np.asarray(bone.matrix).tobytes())
        protected[side,frame]=hh.hexdigest()
        rows.append({'side':side,'frame':frame,'Run_seconds':phase,'Run_cycle_fraction':(frame-1)/16,
                     'parts':metrics,'export_pairs':ep,'native_pairs':np_,'export_seating':es,'native_seating':ns})
    return parts, rows, protected, pose_data, max_witness, max_native_witness


def bind_and_cycle(b,f,bp,fp):
    bind={}; full=[]
    for s in 'RL':
        p={role:unposed(fp[s,role]) for role in TRIS}
        hits,seat=measure(p)
        assert hits['strap vs buckle'][1]>0 and hits['strap vs cuff']==hits['buckle vs cuff']==[0,0]
        bind[s]={'pairs':hits,'seating':seat}
    for i in range(65):
        t=i/96
        a,bm=b.matrices('Run',t),f.matrices('Run',t)
        for s in 'RL':
            p={role:exported(fp[s,role],bm) for role in TRIS}
            for role in ('upper','cap','sole','cuff'):
                k=exported(bp[s,role],a)
                assert np.array_equal(k[0],p[role][0]) and np.array_equal(k[1],p[role][1])
            intersections,seat=measure(p)
            full.append({'side':s,'frame':1+i/4,'export_pairs':intersections,'export_seating':seat})
    return bind,full


def import_smoke(label,g):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    assert bpy.ops.import_scene.gltf(filepath=str(PIN[label][0]), import_pack_images=True)=={'FINISHED'}
    images=[im for im in bpy.data.images if im.name.startswith('finish')]
    im,=images
    # Force pixel decode, not just a referenced image block.
    rgba=tuple(im.pixels[:4]); assert len(rgba)==4 and all(math.isfinite(x) for x in rgba)
    assert im.packed_file
    # Blender imports a hidden, unskinned Icosphere bone-display helper.
    all_meshes=[o for o in bpy.context.scene.objects if o.type=='MESH']
    meshes=[o for o in all_meshes if o.visible_get()]
    hidden=[o for o in all_meshes if o not in meshes]
    assert all(o.name=='Icosphere' and not o.modifiers for o in hidden)
    assert {o.name for o in meshes} == {g.names[i] for i in g.meshnodes}
    assert len(meshes)==(12 if label=='fitted' else 8)
    assert all(o.visible_get() and not o.hide_render and any(m.type=='ARMATURE' for m in o.modifiers) for o in meshes)
    actions=sorted(a.name for a in bpy.data.actions)
    assert all(any(a.startswith(k) for a in actions) for k in CLIPS)
    return {'operator':'FINISHED','visible_skinned_mesh_objects':len(meshes),'actions':actions,
            'hidden_importer_helpers':[o.name for o in hidden], 'image_px':list(im.size),'image_decoded_first_rgba':rgba}


def run(r):
    raw={}
    for k,(p,expected) in PIN.items():
        raw[k]=p.read_bytes(); h=digest(raw[k]); print(k,h,flush=True)
        assert h==expected,(k,h,expected)
        r['input_hashes'][k]=h
    w=json.loads((EXPORTS/'run-witnesses.json').read_text())
    r['witness_sha256']=digest((EXPORTS/'run-witnesses.json').read_bytes())
    assert w['fps']==24 and all(w['sha256'][k]==r['hashes'][k] for k in r['hashes'])
    b,f,s=[GLB(raw[k]) for k in ('bare','fitted','shipped')]
    r['inventory']={label:layout(g,label) for label,g in [('bare',b),('fitted',f)]}
    r['protected']=protect(b,f,s)
    print('GLB inventory, action payloads and joint matrices matched',flush=True)
    bp,br,bn,bx,bw,bnw=samples('bare',b,w)
    fp,fr,fn,fx,fw,fnw=samples('fitted',f,w)
    assert bn==fn and bx==fx
    r['protected']['native_visible_geometry_and_bone_poses_equal']=len(bn)
    r['protected']['direct_GLB_upper_cap_sole_cuff_equal_samples_per_boot']=65
    r['part_source_weight_max_error']={k:{side+' '+role:p['weight_delta'] for (side,role),p in v.items()}
                                       for k,v in [('bare',bp),('fitted',fp)]}
    r['marked']={'bare':br,'fitted':fr}
    r['native_parity']={'sampled_whole_keys_max_BU':max(p['max_native_export_delta_BU'] for v in (br,fr) for x in v if x['frame']%1==0 for p in x['parts'].values()),
                        'sampled_subframes_max_BU':max(p['max_native_export_delta_BU'] for v in (br,fr) for x in v if x['frame']%1!=0 for p in x['parts'].values()),
                        'export_witness_max_error_BU':max(bw,fw),'native_witness_max_error_BU':max(bnw,fnw),
                        'whole_keys':'pass','fractional_native_parity':'failed / not a diagnostic-capture gate'}
    r['bind_export'],r['full_exported_run_quarter_frames']=bind_and_cycle(b,f,bp,fp)
    r['caveat']='Diagnostic pass only: the fit fails near the marked keys, and the earlier native strap/cuff crossings do not all survive export. No visibility from a camera, continuous-motion certification, or runtime performance claim.'
    for label,g in [('bare',b),('fitted',f)]:
        r['inventory'][label]['import']=import_smoke(label,g)
    # Reconfirm that no inputs changed during the check.
    assert all(digest(p.read_bytes())==h for p,h in PIN.values())
    r.update(binding='pass',visibility='pass',verifiedMarkedStressBehavior='pass',
             independentStress='pass',exportBindingMarkedSamplesAndVisibility='pass')
    print('PASS diagnostic capture gate, not fit acceptance',flush=True)


if __name__=='__main__':
    import traceback
    result={'hashes':{k:h for k,(_,h) in PIN.items() if k in ('bare','fitted')},'input_hashes':{},
            'checkFile':'result.json','independentStress':'blocked','exportBindingMarkedSamplesAndVisibility':'blocked',
            'binding':'blocked','visibility':'blocked','verifiedMarkedStressBehavior':'blocked',
            'scope':'Diagnostic capture only. The known fit failure must remain independently observable in the export.',
            'limits':{'key_native_delta_BU':KEY_LIMIT,'source_normalized_weight_delta_and_raw_sum_error':W_LIMIT,
                      'witness_delta_BU':WITNESS_LIMIT,'BVH_epsilon_BU':0,'strict_segment_barycentric_and_segment_epsilon':1e-8,
                      'strict_segment_determinant_cutoff':1e-13,'inside_summed_atan2_abs_threshold_rad':math.pi,
                      'native_fps':24,'sample_step_frame':0.25}}
    try:
        run(result)
    except Exception:
        result['failure']=traceback.format_exc()
        raise
    finally:
        (HERE/'result.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
