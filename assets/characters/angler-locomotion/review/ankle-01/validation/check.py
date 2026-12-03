"""Read-only independent byte allowlist, Blender source mapping, and marked pose checks."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np

HERE = Path(__file__).resolve().parent
REF = HERE.parents[1]
PAIR = (REF/'rough-01/candidate/angler-locomotion-rough', HERE.parent/'candidate/angler-ankle-01')
HASH = (('d8b68782c43014a8b7ff5b6e6676303b5613b5b450fdc87fa49c43cda4cf4421',
         '9485979dc7ff4356b282561756d71e045f4bf55fa4a78fa3861788c9980c083b'),
        ('79fe5a06bc9a85d9ce098e70f01a342c04a124fc5dccba925ef4edd3c2eaf27e',
         'b05f62be6e6bc3774f65ff02f7ad712065f75c7e0e7a0c7e98258a5d11ac0b23'))
EPS = 2e-6


class GLB:
    def __init__(self, path):
        self.raw = path.read_bytes()
        magic, version, length, size, chunk = struct.unpack_from('<4sIII4s', self.raw)
        assert (magic, version, length, chunk) == (b'glTF', 2, len(self.raw), b'JSON')
        self.base = size+28
        assert struct.unpack_from('<I4s', self.raw, size+20) == (len(self.raw)-self.base, b'BIN\x00')
        self.doc = json.loads(self.raw[20:20+size])
        self.joints = [self.doc['nodes'][i]['name'] for i in self.doc['skins'][0]['joints']]
        self.mesh = {n['name']: self.doc['meshes'][n['mesh']]['primitives'][0] for n in self.doc['nodes'] if 'mesh' in n}

    def arr(self, i):
        a = self.doc['accessors'][i]
        v = self.doc['bufferViews'][a['bufferView']]
        dtype = np.dtype({5121:'u1',5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']])
        width = {'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}[a['type']]
        row = width*dtype.itemsize
        assert not a.get('sparse') and v.get('byteStride',row) == row
        off = a.get('byteOffset',0)
        assert off+row*a['count'] <= v['byteLength']
        start = self.base+v.get('byteOffset',0)+off
        return np.ndarray((a['count'],width), dtype, buffer=self.raw, offset=start), start, row

    def vert(self, p, attr):
        return self.arr(p['attributes'][attr])[0]


def matrix(m):
    return tuple(map(tuple,m))


def simple(o, fields):
    return tuple(getattr(o,n) for n in fields.split())


def source(path):
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False)
    scene = bpy.context.scene
    sources, meta = {}, {}
    for o in scene.objects:
        meta[o.name]=(o.type, o.data.name if o.data else None, o.parent.name if o.parent else None, o.parent_bone,
                      matrix(o.matrix_basis), matrix(o.matrix_parent_inverse), matrix(o.matrix_world), o.rotation_mode,
                      tuple(c.name for c in o.users_collection), tuple((m.name,m.type) for m in o.modifiers))
        if o.type != 'MESH': continue
        d = o.data
        d.calc_loop_triangles()
        sources[o.name] = dict(
            group=o.users_collection[0].name.partition(' • ')[2], transform=matrix(o.matrix_world),
            p=np.array([tuple(v.co) for v in d.vertices]),
            w=[{o.vertex_groups[g.group].name:g.weight for g in v.groups} for v in d.vertices],
            polys=[(tuple(f.vertices),f.material_index,f.use_smooth) for f in d.polygons],
            tris=[tuple(t.vertices) for t in d.loop_triangles],
            edges=[(tuple(e.vertices),e.use_edge_sharp,e.use_seam) for e in d.edges],
            uv=[(u.name,tuple(tuple(x.uv) for x in u.data)) for u in d.uv_layers],
            materials=[(m.link,m.material.name if m.material else None) for m in o.material_slots],
            shape=[(k.name,k.relative_key.name,k.value,tuple(tuple(x.co) for x in k.data))
                   for k in d.shape_keys.key_blocks] if d.shape_keys else [],
            mods=[(m.object.name if m.object else None,m.use_vertex_groups,m.use_deform_preserve_volume)
                  for m in o.modifiers if m.type=='ARMATURE'])
    a = bpy.data.objects['Angler | skeleton']
    bones = [(b.name, b.parent.name if b.parent else None, matrix(b.matrix_local), tuple(b.tail_local),
              b.use_deform, b.inherit_scale, b.use_connect) for b in a.data.bones]
    pose = [(b.name,matrix(b.matrix_basis),[(c.name,c.type,c.mute,c.influence) for c in b.constraints]) for b in a.pose.bones]
    strips = [(tr.name,tr.mute,tr.is_solo,[(s.name,s.action.name,s.action_slot.identifier if s.action_slot else None,
               simple(s,'frame_start frame_end action_frame_start action_frame_end blend_type extrapolation influence scale repeat mute'))
               for s in tr.strips]) for tr in a.animation_data.nla_tracks]
    actions = {ac.name:[(sl.identifier,[(f.data_path,f.array_index,f.extrapolation,
               [(tuple(k.co),tuple(k.handle_left),tuple(k.handle_right),simple(k,'handle_left_type handle_right_type interpolation easing amplitude back period'))
                for k in f.keyframe_points]) for layer in ac.layers for strip in layer.strips
               if (bag:=strip.channelbag(sl,ensure=False)) for f in bag.fcurves]) for sl in ac.slots] for ac in bpy.data.actions}
    images = [(im.name,tuple(im.size),im.colorspace_settings.name,sha256(im.packed_file.data).hexdigest())
              for im in bpy.data.images if im.packed_file]
    mats = {m.name:(m.use_nodes,tuple(m.diffuse_color),[(n.name,n.bl_idname,
                  getattr(n,'image',None).name if getattr(n,'image',None) else None,
                  [(s.identifier, repr(s.default_value) if isinstance(s.default_value,(float,int,bool,str)) else tuple(s.default_value))
                   for s in n.inputs if hasattr(s,'default_value') and s.default_value is not None]) for n in m.node_tree.nodes],
                  [(l.from_node.name,l.from_socket.identifier,l.to_node.name,l.to_socket.identifier) for l in m.node_tree.links])
            for m in bpy.data.materials if m.node_tree}
    return sources,(meta,bones,pose,strips,actions,sorted(images),mats,simple(scene.unit_settings,'system scale_length'))


def compare_source(a,b):
    assert a.keys() == b.keys()
    allowed={}
    for n,s in a.items():
        t=b[n]
        assert all(s[k]==t[k] for k in s if k not in {'p','w'}),n
        p=np.flatnonzero(np.any(s['p']!=t['p'],axis=1)).tolist()
        w=[i for i,(x,y) in enumerate(zip(s['w'],t['w'],strict=True)) if x!=y]
        if not n.startswith(('Sock •','Leg •')):
            assert not (p or w),n
            continue
        sock=n.startswith('Sock •')
        ids=list(range(32 if sock else 96,48 if sock else 112))
        assert p==([] if sock else ids) and w==ids,n
        side='L' if n.endswith('.001') else 'R'
        assert all(s['w'][i]=={'shin.'+side:1.0} and t['w'][i]=={'foot.'+side:1.0} for i in ids)
        if not sock:
            x=s['p'][ids]; c=(x.min(0)+x.max(0))/2
            assert np.max(np.abs(t['p'][ids]-(c+(x-c)*[.84,.86,1]-[0,0,.028])))<1e-7
        edges=Counter(tuple(sorted((f[i-1],v))) for f,_,_ in t['polys'] for i,v in enumerate(f))
        assert set(edges.values())=={2},(n,Counter(edges.values()))
        allowed[n]=(p,w)
        print('source',n,'positions',len(p),'weights',len(w),'boundary/nonmanifold edges 0')
    assert len(allowed)==4
    return allowed


def orient(t):
    return min(t[i:]+t[:i] for i in range(3))


def mapping(g, src):
    """Infer changed-ring and protected leg/roll ownership from actual geometry + joint weights."""
    result={}
    for group in ('Legs and trail boots','Shorts and utility belt'):
        p=g.mesh[group]; xyz,j,w=(g.vert(p,k) for k in ('POSITION','JOINTS_0','WEIGHTS_0'))
        idx=g.arr(p['indices'])[0].reshape(-1,3)
        objects={n:s for n,s in src.items() if s['group']==group and
                 (group=='Legs and trail boots' or n.startswith('Turned cream cuff'))}
        owner={}
        for n,s in objects.items():
            assert np.array_equal(s['transform'],np.eye(4)),n
            rows=[]
            for i,(x,y,z) in enumerate(s['p']):
                candidates=np.flatnonzero(np.max(np.abs(xyz-[x,z,-y]),axis=1)<EPS)
                want={k:v for k,v in s['w'][i].items() if v>0}
                rr=[]
                for k in candidates:
                    got={g.joints[a]:float(b) for a,b in zip(j[k],w[k]) if b>0}
                    if got.keys()==want.keys() and all(abs(got[a]-b)<EPS for a,b in want.items()): rr.append(int(k))
                assert rr,(n,i)
                for k in rr:
                    assert k not in owner,(n,i,k,owner.get(k))
                    owner[k]=(n,i)
                rows.append(rr)
            result[n]=rows
        for n,s in objects.items():
            found=Counter(orient(tuple(owner[k][1] for k in t)) for t in idx if all(owner.get(k,(None,))[0]==n for k in t))
            assert found==Counter(map(orient,s['tris'])),n
        if group=='Legs and trail boots':
            assert len(owner)==len(xyz) and len(set(idx.flat))==len(xyz)
        print('map',group,'owned rows',len(owner),'of',len(xyz),'source objects',len(objects))
    return result
