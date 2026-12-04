"""Independently check locked colour-only edit; neither exporter is executed."""
import bpy
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
import math
from pathlib import Path
import struct

HERE = Path(__file__).resolve().parent
RUNTIME, DESIGN = HERE.parent, HERE.parents[1]
PREV = DESIGN / 'fastening-playback-01'
FILES = {
    'coloured': (RUNTIME/'exports/coloured.glb', 'd2df2c21becfc1d5201cfb9d75df2817d933e301202f8842e9fd0db3c8a42d46'),
    'fitted': (PREV/'exports/fitted.glb', '9f423eabc348bcf8ee67c657c87edfb5920296bc03fda901e8409f88de79926c'),
    'approved': (DESIGN/'colour-preview-01/angler-boot-colour-preview-01.blend', '4a9c7930c81204f4e2f324bce8fb5a17e600ec821ef01b557ee3b90e8eb72b4d'),
    'manifest': (RUNTIME/'exports/manifest.json', '525d1bb020c42c591650c95d10bdfdfe9c890cb361b5efbe76826a1d61bbdd26'),
    'previous_result': (PREV/'checks/result.json', 'd03147ea08cc89dc877a6fae33cea3c2772f913e4e5c99716493bdc48fbe4e9c'),
    'previous_witnesses': (PREV/'exports/run-witnesses.json', 'dbc6bee30ea049af7330e9d06aa932f01d833f3e92932166f2e78941c648ca8a'),
}
PREFIX = 'Boot colour preview 01 • '
# Approved unshaded sRGB swatches; source ramps/diffuse and emitted factors checked separately.
PALETTE = {
    1: ('Leather upper','805237',463,926), 6: ('Navy instep','3C4B65',49,98),
    4: ('Dark leather strap','5F3B2A',292,584), 3: ('Ochre toe cap','DDA055',219,336),
    2: ('Rubber sole','BD854B',451,680), 5: ('Brass buckle','D9A65E',48,96),
}
PARTS = {1:'Boot upper • panelled last .', 2:'Sole • moulded arch notch .',
         3:'Boot cap • forefoot reinforcement .', 4:'Boot fit 01 • instep strap .',
         5:'Boot fit 01 • square buckle .'}
HIDDEN = {prefix+side for side in 'RL' for prefix in (
    'Boot Cuff .', 'Boot collar • structured padding .', 'Boot blockout • faceted toe cap .',
    'Boot blockout • instep strap .', 'Boot blockout • square buckle .', 'Boot blockout • heel loop .')}


def hashes():
    out = {label:sha256(path.read_bytes()).hexdigest() for label,(path,_) in FILES.items()}
    assert out == {label:expected for label,(_,expected) in FILES.items()}, out
    return out


class GLB:
    def __init__(self, path):
        raw = path.read_bytes()
        tag, version, length, nj, kind = struct.unpack_from('<4sIII4s', raw)
        assert (tag, version, length, kind) == (b'glTF', 2, len(raw), b'JSON')
        nb, kind = struct.unpack_from('<I4s', raw, 20+nj)
        assert (nb,kind) == (length-28-nj,b'BIN\0')
        self.doc = json.loads(raw[20:20+nj]); self.data = raw[28+nj:]
        assert self.doc['buffers'] == [{'byteLength':nb}]

    def view(self, i):
        v = self.doc['bufferViews'][i]; start = v.get('byteOffset',0)
        assert v['buffer']==0 and 0<=start<=start+v['byteLength']<=len(self.data)
        return self.data[start:start+v['byteLength']]

    def rows(self, i):
        a = self.doc['accessors'][i]; v = self.doc['bufferViews'][a['bufferView']]
        assert not a.get('normalized') and 'sparse' not in a
        fmt = '<' + {'SCALAR':1,'VEC3':3,'VEC4':4}[a['type']] * {5121:'B',5123:'H',5125:'I',5126:'f'}[a['componentType']]
        n = struct.calcsize(fmt); stride = v.get('byteStride', n); off = a.get('byteOffset',0)
        data = self.view(a['bufferView']); assert stride>=n and off>=0 and off+stride*(a['count']-1)+n<=len(data)
        return [struct.unpack_from(fmt,data,off+stride*j) for j in range(a['count'])]

    def triangles(self,p):
        assert p.get('mode',4)==4
        idx = [i for i, in self.rows(p['indices'])]
        assert len(idx)%3==0 and min(idx)>=0 and max(idx)<self.doc['accessors'][p['attributes']['POSITION']]['count']
        return list(zip(idx[::3],idx[1::3],idx[2::3],strict=True))


def linear(hex6):
    s = [c/255 for c in bytes.fromhex(hex6)]
    return [c/12.92 if c<=.04045 else ((c+.055)/1.055)**2.4 for c in s]+[1.]


def geometry(old,new,manifest):
    a,b = old.doc,new.doc
    assert a.keys()==b.keys()
    assert {k for k in a if a[k]!=b[k]}=={'materials','meshes','accessors','bufferViews','buffers'}
    assert len(old.data)==3861916 and len(new.data)==3874204 and new.data.startswith(old.data)
    for k in ('accessors','bufferViews'):
        assert b[k][:len(a[k])]==a[k] and len(b[k])==len(a[k])+2, k
    assert len(a['materials'])==6 and len(b['materials'])==7 and a['materials'][0]==b['materials'][0]
    max_error = 0.
    for idx,(label,hex6,_,_) in PALETTE.items():
        source = deepcopy(a['materials'][1 if idx==6 else idx]); material = b['materials'][idx]
        assert material['name']==PREFIX+label and material['extensions']=={'KHR_materials_unlit':{}}
        assert material['doubleSided'] and material.get('alphaMode','OPAQUE')=='OPAQUE'
        factors = material['pbrMetallicRoughness']['baseColorFactor']
        assert len(factors)==4 and factors[3]==1
        err = max(abs(x-y) for x,y in zip(factors,linear(hex6),strict=True)); max_error=max(max_error,err)
        assert err<=1e-7 and manifest['palette'][('upper','sole','cap','strap','buckle','instep')[idx-1]]['linear_RGBA']==factors
        source['name']=material['name']; source['pbrMetallicRoughness']['baseColorFactor']=factors
        assert material==source
    assert len(a['meshes'])==len(b['meshes'])==12
    assert [i for i,(x,y) in enumerate(zip(a['meshes'],b['meshes'],strict=True)) if x!=y]==[5]
    orig = a['meshes'][5]['primitives'][1]; edited = deepcopy(b['meshes'][5]); navy = edited['primitives'].pop()
    leather = edited['primitives'][1]; assert (leather['material'],navy['material'])==(1,6)
    assert navy == dict(leather,material=6,indices=navy['indices']) and 'targets' not in orig
    split_ids = [leather['indices'],navy['indices']]
    assert split_ids == list(range(len(a['accessors']),len(b['accessors'])))
    cursor = len(old.data)
    for idx,n in zip(split_ids,(1852,196),strict=True):
        acc = b['accessors'][idx]; vi = len(a['bufferViews'])+idx-split_ids[0]
        assert acc == {'bufferView':vi,'componentType':5123,'count':3*n,'type':'SCALAR'}
        assert b['bufferViews'][vi]=={'buffer':0,'byteLength':6*n,'byteOffset':cursor,'target':34963}
        cursor+=6*n
    assert cursor==len(new.data)
    leather['indices']=orig['indices']; assert edited==a['meshes'][5]
    parent = old.triangles(orig); left = new.triangles(b['meshes'][5]['primitives'][1]); right = new.triangles(navy)
    assert Counter(parent)==Counter(left)+Counter(right) and len(set(parent))==len(parent)==2048
    # Exact ordered index triplets, original row order retained inside each partition.
    for partition in (left,right):
        keep=set(partition); assert partition==[t for t in parent if t in keep]
    assert manifest['split']==dict(mesh=5,original=1,appended=4) and manifest['buffer_payload']==dict(exact_prefix_bytes=len(old.data),appended_index_bytes=cursor-len(old.data))
    return max_error


def winding_key(vertices, tri):
    x,y,z=(vertices[i] for i in tri)
    return min((x,y,z),(y,z,x),(z,x,y))


def actual_face_assignments(g):
    d=g.doc
    names={n['name'] for n in d['nodes']+d['meshes']}; assert not HIDDEN&names
    assert len(d['nodes'])==44
    nodes=[n for n in d['nodes'] if 'mesh' in n]; assert len(nodes)==12 and {n['mesh'] for n in nodes}==set(range(12))
    bounds=[[],[],[]]; emitted=Counter(); ntri=Counter(); prim_count=0; max_weight_error=0.
    for node in nodes:
        assert node['skin']==0
        for p in d['meshes'][node['mesh']]['primitives']:
            prim_count+=1; m=p['material']; tt=g.triangles(p); ntri[m]+=len(tt)
            xyz = g.rows(p['attributes']['POSITION'])
            w = g.rows(p['attributes']['WEIGHTS_0']); j = g.rows(p['attributes']['JOINTS_0'])
            assert all(min(weights)>=0 and max(bones)<31 for weights,bones in zip(w,j,strict=True))
            max_weight_error = max(max_weight_error,max(abs(sum(row)-1) for row in w))
            # glTF Y-up/+Z forward -> Blender Z-up/-Y; scale is exactly 1.
            local=[(x,-z,y) for x,y,z in xyz]
            for t in tt:
                for i in t:
                    for axis,c in enumerate(xyz[i]): bounds[axis].append(c)
                if m: emitted[winding_key(local,t),m]+=1
    assert max_weight_error<2e-7
    assert (prim_count,sum(ntri.values()),ntri[0],len(emitted))==(16,20575,15135,5440)
    assert all(ntri[i]==2*val[3] for i,val in PALETTE.items())
    assert bpy.ops.wm.open_mainfile(filepath=str(FILES['approved'][0]),load_ui=False)=={'FINISHED'}
    scene=bpy.context.scene; assert (scene.render.fps,scene.render.fps_base)==(24,1)
    for name in HIDDEN:
        o=scene.objects[name]; assert not o.visible_get() and o.hide_get() and o.hide_render, name
    palette_ids={PREFIX+val[0]:i for i,val in PALETTE.items()}
    source=Counter(); counts={}; max_source_error=0.
    for side in 'RL':
        for expected,part in PARTS.items():
            o=scene.objects[part+side]; mesh=o.data; mesh.calc_loop_triangles()
            assert o.visible_get() and not o.hide_render and o.matrix_world.is_identity, o.name
            role=[]
            for face in mesh.polygons:
                mat=o.material_slots[face.material_index].material; m=palette_ids[mat.name]
                assert m==expected or (expected,m)==(1,6)
                ramp,=[n for n in mat.node_tree.nodes if n.type=='VALTORGB']
                assert tuple(ramp.color_ramp.elements[1].color)==tuple(mat.diffuse_color)
                err=max(abs(x-y) for x,y in zip(mat.diffuse_color,linear(PALETTE[m][1]),strict=True)); max_source_error=max(max_source_error,err)
                assert err<=1e-7
                role.append(m)
            verts=[tuple(v.co) for v in mesh.vertices]; tris=Counter()
            for t in mesh.loop_triangles:
                m=role[t.polygon_index]; source[winding_key(verts,t.vertices),m]+=1; tris[m]+=1
            ids={expected,6} if expected==1 else {expected}
            assert Counter(role)=={i:PALETTE[i][2] for i in ids} and tris=={i:PALETTE[i][3] for i in ids}
            counts[o.name]={PALETTE[i][0]:{'faces':v,'triangles':tris[i]} for i,v in sorted(Counter(role).items())}
    assert emitted==source and len({k for k,_ in source})==len(source)==5440
    return {'boot_source_objects':counts, 'boot_triangles_matched':len(source),'triangles_by_glTF_material':dict(ntri),
            'skinned_primitives':prim_count,'mesh_nodes':len(nodes),'raw_weight_sum_max_error':max_weight_error,
            'source_linear_RGBA_max_delta':max_source_error,'glTF_raw_position_bounds_XYZ':[[min(v),max(v)] for v in bounds],
            'atlas_protected_nonboot_triangles':ntri[0], 'hidden_source_trim_omitted':len(HIDDEN)}


def protected(g):
    d=g.doc; skin,=d['skins']; joints=set(skin['joints']); assert len(joints)==31
    clips={}
    for clip in d['animations']:
        pairs={(c['target']['node'],c['target']['path']) for c in clip['channels']}
        assert len(clip['channels'])==93 and pairs=={(j,k) for j in joints for k in ('translation','rotation','scale')}
        s=[clip['samplers'][c['sampler']] for c in clip['channels']]
        clips[clip['name']]={'channels':len(s),'interpolation':dict(Counter(x.get('interpolation','LINEAR') for x in s)),
                             'seconds':max(g.rows(x['input'])[-1][0] for x in s)}
    assert set(clips)=={'Idle','Walk','Run','Sprint'}
    morphs=[(m['extras']['targetNames'],m['weights']) for m in d['meshes'] if any('targets' in p for p in m['primitives'])]
    assert morphs==[(['Reel effort','Victory grin'],[0,0])]
    image,=d['images']; png=g.view(image['bufferView'])
    assert png[:8]==b'\x89PNG\r\n\x1a\n' and struct.unpack_from('>II',png,16)==(4096,4096)
    digest=sha256(png).hexdigest(); assert digest=='558860e3ac2e8f165333771c803a709e45015e303e44a1008c48cf6b7e578031'
    return {'original_accessors':len(d['accessors'])-2,'original_bufferViews':len(d['bufferViews'])-2,
            'skin_joint_count':len(joints),'clips':clips,'morphs_and_defaults':morphs,'atlas_png_sha256':digest,'atlas_png_bytes':len(png)}


def prior_witnesses(manifest):
    p=json.loads(FILES['previous_result'][0].read_text())
    assert p['hashes']['fitted']==FILES['fitted'][1] and p['witness_sha256']==FILES['previous_witnesses'][1]
    assert p['independentStress']==p['exportBindingMarkedSamplesAndVisibility']==p['verifiedMarkedStressBehavior']=='pass'
    marked = p['marked']['fitted']; ext = manifest['run']['samples']
    expected = [(s,start+i*.25) for s,start in [('R',2.75),('L',10.75)] for i in range(7)]
    assert [(w['side'],w['frame']) for w in marked]==[(w['side'],w['frame']) for w in ext]==expected
    all_run = p['full_exported_run_quarter_frames']; assert len(all_run)==130
    assert {(r['side'],r['frame']) for r in all_run}=={(s,1+i*.25) for s in 'RL' for i in range(65)}
    assert all(w['export_pairs'][k]==[0,0] for w in all_run for k in ('cap vs cuff','sole vs cuff'))
    checks={}; consistency_error=0.; lm_count=0
    for a,b in zip(marked,ext,strict=True):
        assert b['time_s']==a['Run_seconds']==(a['frame']-1)/24
        for k,n in b['surface_BVH'].items():
            assert a['export_pairs'][k][0]==n['exported_pairs'] and a['native_pairs'][k][0]==n['native_pairs'], (a['side'],a['frame'],k)
        assert a['export_seating']['BVH_and_strict_pairs']==[0,0]
        assert not (a['export_seating']['inside_vertices_strap_in_buckle'] or a['export_seating']['inside_vertices_buckle_in_strap'])
        for role,rows in a['parts'].items():
            assert rows['triangles']==b['parts'][role]['triangles']
            for key in b['parts'][role].get('landmarks',{}):
                lm=rows['landmarks'][key]
                xyz=b['parts'][role]['landmarks'][key]['exported_XYZ_BU']
                consistency_error=max(consistency_error,math.dist(xyz,lm['export'])); lm_count+=1
        if a['frame'] in (4,12):
            checks[f"f{a['frame']:g}{a['side']}"]={k:a[k] for k in ('Run_seconds','Run_cycle_fraction','export_pairs','export_seating')}
            checks[f"f{a['frame']:g}{a['side']}"]['deformation_ratios']={k:{r:a['parts'][k][r] for r in ('edge_ratio','area_ratio')} for k in ('strap','buckle')}
    assert lm_count==40 and consistency_error<p['limits']['witness_delta_BU']
    assert [list(checks[k]['export_pairs'][pair][1] for pair in ('upper vs cuff','strap vs cuff','buckle vs cuff')) for k in ('f4R','f12L')]==[[62,54,46],[62,54,54]]
    return {'method':'Reuse prior fitted strict/BVH witnesses after exact index, attribute, scene, skin and animation parity. No new measurement of geometry/contact.',
            'stressed_quarter_frames':expected,'full_Run_export_frames':[1,17,.25],'full_Run_samples_per_side':65,
            'manifest_cross_reference_landmarks':lm_count,'manifest_cross_reference_max_export_position_error_BU':consistency_error,
            'prior_limits':p['limits'],'prior_native_parity':p['native_parity'],'marks':checks,
            'bind_strap_buckle_strict_pairs_per_side':[p['bind_export'][s]['pairs']['strap vs buckle'][1] for s in 'RL'],
            'full_Run_strap_buckle_crossing_samples_by_side':{s:sum(r['export_pairs']['strap vs buckle'][1]>0 for r in all_run if r['side']==s) for s in 'RL'}}


def load_smoke(g):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    assert bpy.ops.import_scene.gltf(filepath=str(FILES['coloured'][0]),import_pack_images=True)=={'FINISHED'}
    image,=[im for im in bpy.data.images if im.name=='finish']; rgba=tuple(image.pixels[:4])
    assert len(rgba)==4 and all(math.isfinite(x) for x in rgba) and image.packed_file and list(image.size)==[4096,4096]
    scene=bpy.context.scene; all_mesh=[o for o in scene.objects if o.type=='MESH']
    vis=[o for o in all_mesh if o.visible_get()]; hidden=[o for o in all_mesh if not o.visible_get()]
    assert {n['name'] for n in g.doc['nodes'] if 'mesh' in n}=={o.name for o in vis} and len(vis)==12
    assert all(not o.hide_render and any(m.type=='ARMATURE' for m in o.modifiers) for o in vis)
    assert all(o.name=='Icosphere' and not o.modifiers for o in hidden)
    actions=sorted(a.name for a in bpy.data.actions); assert actions==['Idle','Run','Sprint','Walk']
    return {'operator':'FINISHED','visible_skinned_meshes':len(vis),'hidden_importer_helpers':[o.name for o in hidden],
            'actions':actions,'atlas_px':list(image.size),'atlas_first_decoded_RGBA':rgba}


def main():
    sig=hashes(); m=json.loads(FILES['manifest'][0].read_text()); assert m['output']['sha256']==sig['coloured']
    a,b=[GLB(FILES[k][0]) for k in ('fitted','coloured')]
    delta=geometry(a,b,m); print('PASS locked bytes and only boot material/index edit',flush=True)
    inventory=actual_face_assignments(b); print('PASS 5440 exact oriented triangle/material matches to approved blend',flush=True)
    preserved=protected(b); stress=prior_witnesses(m); print('PASS witness transfer, known cuff crossings and seat loss unchanged',flush=True)
    imported=load_smoke(b); assert hashes()==sig
    result={'colourOnlyReplay':'pass','scope':'Diagnostic colour-only replay eligible; no fit approval, runtime appearance or production signoff.',
            'blender':bpy.app.version_string,'hashes':sig, 'bin_shared_bytes':len(a.data),'bin_new_index_bytes':len(b.data)-len(a.data),
            'glTF_palette_linear_RGBA_max_delta':delta,'linear_RGBA_limit':1e-7,'raw_weight_sum_limit':2e-7,
            'inventory':inventory,'protected':preserved,'reused_prior_stress':stress,'load':imported}
    (HERE/'result.json').write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')
    print('PASS colour-only diagnostic replay gate; not fit or production acceptance',flush=True)


main()
