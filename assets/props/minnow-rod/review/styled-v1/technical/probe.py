import bpy, hashlib, json, math, sys
from collections import Counter
from pathlib import Path
from mathutils import Vector
from array import array

p=Path('assets/props/minnow-rod/source/styled-v1')
a=Path('assets/characters/angler-minnow-fishing/source')
paths={'pressure':a/'rough-pull-sleeve-pressure/pull-sleeve-pressure-study.blend','rough':a/'rough-cast-elbow-isolation/left-only.blend','styled':p/'minnow-styled-v1.blend'}
sha=lambda b:hashlib.sha256(b).hexdigest()
scene_names=('01 | Minnow standalone','02 | Minnow rough motion')
collections=('Minnow | editable components','Minnow | shared component data, static fit')
roots=('Minnow | palm origin','Minnow | fit-v3 attachment offset')
press_names=('Sleeve • folded cotton.001','Hood • rolled throat 1')
press_frames=(81,245,248.5,249.5,250.5,251.5,251.625,252.5,253,254.125,254.25,262,274.5,285.25,287.25,288.5,288.65625,289.375,291.5,293,293.75,294.375,295.5,303)
seam_frames=(81,82,115,116,117,118,151,152,153,154,187,188,189,190,223,224,225)
EPS=1e-5

def open_file(path): bpy.ops.wm.open_mainfile(filepath=str(path.resolve()),load_ui=False)
def select(s,f):
    bpy.context.window.scene=s
    s.frame_set(int(f),subframe=f%1)
    return bpy.context.evaluated_depsgraph_get()

def nearest_input(n,k):
    s=n.inputs[k]
    return s.links[0].from_node if s.is_linked else None

def pressure(s):
    keys={}; poses={}
    for n in press_names:
        ks=s.objects[n].data.shape_keys
        ad=ks.animation_data
        fc=ad.action.layers[0].strips[0].channelbag(ad.action_slot).fcurves
        assert len(ks.key_blocks)-1==len(fc) and len(fc)>0
        keys[n]={}
        for k in list(ks.key_blocks)[1:]:
            curve=next(f for f in fc if f.data_path==k.path_from_id('value'))
            coords=array('f',[0])*(3*len(k.data)); k.data.foreach_get('co',coords)
            basis=array('f',[0])*(3*len(k.data)); ks.reference_key.data.foreach_get('co',basis)
            keys[n][k.name]={'action':ad.action.name,'shape_sha':sha(coords.tobytes()),
                             'offset_vertices':sum(coords[i:i+3]!=basis[i:i+3] for i in range(0,len(coords),3)),
                             'keyframes':[list(kf.co) for kf in curve.keyframe_points],
                             'dense_1_32_all_f1_to_f303_sha':sha(array('f',(curve.evaluate(i/32) for i in range(32,303*32+1))).tobytes())}
    for f in press_frames:
        dg=select(s,f)
        poses[str(f)]={}
        for n in press_names:
            o=s.objects[n]; e=o.evaluated_get(dg); m=e.to_mesh()
            coords=array('f',[0])*(3*len(m.vertices)); m.vertices.foreach_get('co',coords)
            poses[str(f)][n]={'values':{k.name:k.value for k in list(o.data.shape_keys.key_blocks)[1:]},
                               'world_matrix':list(map(list,e.matrix_world)), 'eval_coords_sha':sha(coords.tobytes())}
            e.to_mesh_clear()
    return {'keys':keys,'poses':poses}

def geometry(e,transform):
    m=e.to_mesh(); points=[transform @ v.co for v in m.vertices]; e.to_mesh_clear(); return points

def collect_scenes(styled):
    report={}
    for i,(sn,cn,rn) in enumerate(zip(scene_names,collections,roots)):
        s=bpy.data.scenes[sn]; dg=select(s,1); parts=[o for o in s.collection.children[cn].objects if o.type in {'MESH','CURVE'}]
        byname=lambda p:next(o for o in parts if o.name.startswith(p))
        root=s.objects[rn].evaluated_get(dg); inv=root.matrix_world.inverted(); scale=list(root.matrix_world.to_scale())
        assert all(abs(x-1)<EPS for x in scale) and root.matrix_world.to_3x3().determinant()>0
        def local(prefix):
            e=byname(prefix).evaluated_get(dg); return geometry(e,inv @ e.matrix_world)
        b=min(v.z for v in local('Butt cap')); t=max(v.z for v in local('Blank | bowed')); assert abs(t-b-3.55)<.001
        cork=local('Cork profile proxy'); cork_extent=max(v.z for v in cork)-min(v.z for v in cork)
        housing=byname('Reel housing').evaluated_get(dg); knob=byname('Single winding knob').evaluated_get(dg)
        # Mesh positions for sign, not density-weighted COM; authored local origins can both be zero.
        mean=lambda pp:list(sum(pp,Vector((0,0,0)))/len(pp))
        housing_mean=mean(local('Reel housing')); knob_mean=mean(local('Single winding knob'))
        assert housing_mean[0]>0 and knob_mean[1]>0
        lineage=[]; node=root.original
        while node:
            lineage.append([node.name,node.parent_type,node.parent_bone]); node=node.parent
        if i: assert lineage[1]==['Rod | grip socket','BONE','hand.R']
        mats=Counter(); counts={}; uv_layers=Counter(); details={}
        for o in parts:
            n=o.name.removesuffix('.001'); slot,=o.material_slots; mat=slot.material
            assert slot.link=='DATA' and (o.type!='MESH' or {poly.material_index for poly in o.data.polygons}=={0})
            if styled:
                tag={'MESH':'illustrated pigments','CURVE':'guide graphite'}[o.type]
                if n.startswith('Line |'): tag='opaque filament'
                if o.type=='CURVE' and n.startswith(('External bail arch','Lure |')): tag='warm hardware'
                assert mat.name=='Minnow v1 | '+tag,(n,mat.name,tag)
                if o.type=='MESH':
                    uv=o.data.uv_layers['Minnow pigments']; coords=[x for v in uv.data for x in v.uv]
                    assert coords and min(coords)>=0 and max(coords)<=1
                    uv_layers[str(([u.name for u in o.data.uv_layers],uv.active_render))]+=1
            else: assert mat.name=='Minnow | neutral clay'
            mats[mat.name]+=1
            e=o.evaluated_get(dg); m=e.to_mesh(); m.calc_loop_triangles()
            counts[n]={'type':o.type,'triangles':len(m.loop_triangles),'users':o.data.users}; e.to_mesh_clear()
            if styled and mat.name not in details:
                nt=mat.node_tree; generic=nt.get_output_node('ALL'); eevee=nt.get_output_node('EEVEE')
                pbr=nearest_input(generic,'Surface'); em=nearest_input(eevee,'Surface'); tint=nearest_input(em,'Color')
                ramp=nearest_input(tint,2); dot=nearest_input(ramp,0)
                geom=nearest_input(dot,0)
                assert (generic.target,pbr.type,eevee.target,em.type,tint.blend_type,ramp.color_ramp.interpolation,len(ramp.color_ramp.elements),dot.operation,geom.type)==('ALL','BSDF_PRINCIPLED','EEVEE','EMISSION','MULTIPLY','CONSTANT',3,'DOT_PRODUCT','NEW_GEOMETRY')
                assert tint.inputs[0].default_value==1 and pbr.inputs['Alpha'].default_value==1 and not pbr.inputs['Alpha'].is_linked
                base=nearest_input(pbr,'Base Color'); paint=nearest_input(tint,1)
                assert base==paint
                if base:
                    uv=nearest_input(base,'Vector'); assert uv.uv_map=='Minnow pigments'
                    pigment={'image':base.image.name,'uv_node':uv.uv_map,'sampling':base.interpolation}
                else:
                    pigment=list(pbr.inputs['Base Color'].default_value); assert pigment==list(tint.inputs[1].default_value)
                details[mat.name]={'outputs':[generic.name,eevee.name],'active':[generic.is_active_output,eevee.is_active_output],
                                   'pigment':pigment,'roughness':pbr.inputs['Roughness'].default_value,
                                   'metallic':pbr.inputs['Metallic'].default_value,'ramp':[list((x.position,*x.color)) for x in ramp.color_ramp.elements],
                                   'key_dir':list(dot.inputs[1].default_value)}
        report[sn]={'engine':s.render.engine,'materials':mats,'nodes':details,'uv_layouts':uv_layers,'parts':counts,
                    'axial_BU':t-b,'cork_length_BU':cork_extent,'origin_world':list(root.matrix_world.translation),'root_scale':scale,
                    'housing_mean_in_rod_space':housing_mean,'knob_mean_in_rod_space':knob_mean,'lineage':lineage,
                    'timeline':{m.name:m.frame for m in s.timeline_markers},'fps':s.render.fps/s.render.fps_base,
                    'scene_units':(s.unit_settings.system,s.unit_settings.scale_length)}
        if i:
            hang=[o for o in parts if o.name.startswith(('Line | static drop','Lure |'))]; feed=byname('Line | spool to tip')
            visible={}; samples=(1,30,30.5,30.75,30.999,31,31.001,31.25,31.5,61,81,225,245,303)
            for f in samples:
                dg=select(s,f)
                visible[str(f)]={o.name:[bool(e.hide_render),bool(e.hide_viewport),bool(e.hide_get())] for o in [feed,*hang] for e in [o.evaluated_get(dg)]}
                assert not any(visible[str(f)][feed.name]); assert all(visible[str(f)][o.name][:2]==[f>=31]*2 for o in hang),(f,visible[str(f)])
            report['visibility']=visible
            report['local_hang_part_count']=len(hang)
            # All inherited renderable geometry in world space at seam and adjacent poses.
            targets=[o for o in s.objects if o.type in {'MESH','CURVE'}]
            geo={}
            for f in seam_frames:
                dg=select(s,f)
                geo[f]={o.name:geometry(e,e.matrix_world) for o in targets for e in [o.evaluated_get(dg)]}
            def step(f,g):
                norms={n:max(((v-w).length for v,w in zip(vs,geo[g][n],strict=True)),default=0) for n,vs in geo[f].items()}
                obj=max(norms,key=norms.get)
                return {'max_BU':norms[obj],'object':obj,'knob_max_BU':norms[knob.name]}
            eq=[]
            for f,g in ((81,117),(81,153),(81,189),(81,225),(116,224)):
                result=step(f,g); assert result['max_BU']<EPS,(f,g,result); eq.append([f,g,result])
            adjacent=[[f,g,step(f,g)] for f,g in ((115,116),(116,117),(117,118),(152,153),(188,189),(223,224),(224,225),(224,81),(81,82))]
            report['reel_seam']={'objects':len(targets),'phase_equal_limit_BU':EPS,'phase_equal':eq,'adjacent':adjacent}
    return report

out={}
for label,path in paths.items():
    open_file(path)
    s=bpy.data.scenes[scene_names[1]]
    out[label]={'pressure':pressure(s),'sha':sha(path.read_bytes())}
    if label!='pressure': out[label]['scenes']=collect_scenes(label=='styled')
    if label=='styled':
        image=bpy.data.images['Minnow v1 | pigments (sRGB)']
        assert image.packed_file and sha(image.packed_file.data)==sha((p/'minnow-pigments.png').read_bytes())
        assert list(image.size)==[1024,832] and image.colorspace_settings.name=='sRGB'
        pixels=array('f',[0])*len(image.pixels); image.pixels.foreach_get(pixels); assert set(pixels[3::4])=={1.0}
        out['atlas']={'size':list(image.size),'sha':sha(image.packed_file.data),'color_space':image.colorspace_settings.name,
                      'alpha_values':list(set(pixels[3::4])),'packed_count':len(image.packed_files),'filepath':image.filepath,
                      'external_relative_path_exists':Path(bpy.path.abspath(image.filepath)).exists()}
assert out['pressure']['pressure']['keys']==out['rough']['pressure']['keys']==out['styled']['pressure']['keys']
assert out['rough']['pressure']['poses']==out['styled']['pressure']['poses']
for f in map(str,press_frames):
    for n in press_names:
        assert out['pressure']['pressure']['poses'][f][n]['values']==out['styled']['pressure']['poses'][f][n]['values']
for k in ('reel_seam','visibility'):
    assert out['rough']['scenes'][k]==out['styled']['scenes'][k]
Path(sys.argv[-1]).write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')
print('PASS focused probe: material outputs, opacity, slots, scale, release, Reel world-space seams, Pull pressure',flush=True)
