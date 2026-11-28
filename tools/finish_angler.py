"""Bake reference paint through visibility-tested UV study passes, deliver v4."""
from pathlib import Path
import sys,subprocess,math, shutil,json
import bpy as b, numpy as np
from mathutils import Vector,Matrix
root=Path(__file__).resolve().parents[1];src=root/'assets/characters/archive/angler-v3/source/angler-v3.blend';out=root/'assets/characters/angler-v4'
for folder in ('source','export','textures','review'):(out/folder).mkdir(parents=True,exist_ok=True)
tmp=Path('/tmp/opencode/angler-uv-study');tmp.mkdir(parents=True,exist_ok=True)
b.ops.wm.open_mainfile(filepath=str(src))
s=b.context.scene;cam=s.camera
shots=[('front',(0,-10,2.22),0),('portrait',(-10.4,-8.1,2.86),-12),('cheek-quarter',(6,-10,3.04),0),('side',(10,0,2.22),0),('side-study',(10,-.35,2.40),12),('back',(0,10,2.22),0),('rear-quarter',(9,5.6,2.80),0),('loadout',(3.1,-11,3.3),0)]
def frame(pos,yaw,load=False):
 pb=b.data.objects['Angler | skeleton'].pose.bones['head'];rest=pb.bone.matrix_local
 rotate=Matrix.Rotation(math.radians(yaw),4,'Z')
 turn=Matrix.Translation(rest.translation)@rotate@Matrix.Translation(-rest.translation)
 if yaw==-12:
  # The drawn three-quarter pose drops its far eye relative to its near eye.
  # Tilt about the atlanto-occipital joint, keeping the neutral asset untouched.
  hinge=Vector((0,.06,3.25))
  turn=turn@Matrix.Translation(hinge)@Matrix.Rotation(math.radians(7.0),4,'Y')@Matrix.Rotation(math.radians(-2),4,'X')@Matrix.Translation(-hinge)
 pb.matrix_basis=rest.inverted()@turn@rest
 cam.location=pos;cam.rotation_euler=(Vector((.30 if load else 0,0,2.22))-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.ortho_scale=5.72 if load else 5.11
mat=b.data.materials['Character • illustrated colour'];nt=mat.node_tree
atlas=next(n.image for n in nt.nodes if n.type=='TEX_IMAGE');(tmp/'base.png').write_bytes(atlas.packed_file.data)
# Identify each UV island by the part it belongs to. This keeps a rolled sleeve,
# finger, pouch closure or eye from painting onto a neighbouring surface.
aw,ah=atlas.size;sem=np.zeros((ah,aw),np.uint8);names=['unused']
for o in b.data.objects:
 if o.type!='MESH' or not o.data.materials or o.data.materials[0]!=mat:continue
 n=o.name.lower();side='+' if sum(v.co.x for v in o.data.vertices)>0 else '-'
 def matches(*terms):return any(t in n for t in terms)
 if matches('expression','nose','face •'):tag='face'
 elif matches('ear '):tag='ear'+side
 elif matches('crown •','rear visor','snapback'):tag='cap' if 'crown' in n else ('brim' if 'visor' in n else 'strap')
 elif o.users_collection[0].name.startswith('02') or matches('forelock emerging'):tag='hair'
 elif matches('embroid','• brass fry','patch eye','lagoon fish','lagoon fry'):tag='decal'
 elif matches('tackle case','utility sheath','pouch •'):tag='pouch'+side
 elif matches('shorts seat'):tag='seat'
 elif matches('flared short'):tag='shorts'+side
 elif matches('turned cream cuff'):tag='roll'+side
 elif matches('knee flex'):tag='knee'+side
 elif matches('sock •'):tag='sock'+side
 elif matches('sole '):tag='sole'+side
 elif matches('boot cuff','boot collar'):tag='bootcuff'+side
 elif matches('boot upper','boot •'):tag='shoe'+side
 elif matches('sleeve • folded'):tag='sleeve'+side
 elif matches('arm •'):tag='arm'+side
 elif matches('fingerless','digit ','thumb','glove •'):tag='hand'+side
 elif matches('hood • draped'):tag='hoodback'
 elif matches('hood • folded'):tag='collar'+side
 elif matches('vest • ','welt •'):tag='vest'+side
 elif matches('hanging linen'):tag='cloth'
 elif matches('belt','buckle'):tag='belt'
 else:tag='other'
 if tag not in names:names.append(tag)
 cat=names.index(tag);uv=o.data.uv_layers.active.data
 for f in o.data.polygons:
  us=[uv[i].uv for i in f.loop_indices];xx=[v.x*aw for v in us];yy=[(1-v.y)*ah for v in us]
  sem[max(0,int(min(yy))-1):min(ah,math.ceil(max(yy))+2),max(0,int(min(xx))-1):min(aw,math.ceil(max(xx))+2)]=cat
np.save(tmp/'semantics.npy',sem);(tmp/'names.json').write_text(json.dumps(names))
(tmp/'regions.json').write_text(b.data.texts['Artist paint regions.json'].as_string())
if '--reuse' not in sys.argv:
 geo=nt.nodes.new('ShaderNodeNewGeometry');uv=nt.nodes.new('ShaderNodeUVMap');uv.uv_map='Paint atlas';sp=nt.nodes.new('ShaderNodeSeparateXYZ');c=nt.nodes.new('ShaderNodeCombineXYZ');dp=nt.nodes.new('ShaderNodeVectorMath');dp.operation='DOT_PRODUCT';ab=nt.nodes.new('ShaderNodeMath');ab.operation='ABSOLUTE'
 em=nt.nodes.new('ShaderNodeEmission');end=next(n for n in nt.nodes if n.type=='OUTPUT_MATERIAL')
 for a,i,d,j in [(uv,0,sp,0),(sp,0,c,0),(sp,1,c,1),(geo,'Normal',dp,0),(geo,'Incoming',dp,1),(dp,'Value',ab,0),(ab,0,c,2),(c,0,em,0),(em,0,end,0)]:nt.links.new(a.outputs[i],d.inputs[j])
 s.render.resolution_percentage=180;s.eevee.taa_render_samples=1;s.render.use_freestyle=False;s.render.film_transparent=True;s.view_settings.view_transform='Raw';s.render.image_settings.file_format='OPEN_EXR';s.render.image_settings.color_depth='32';s.render.image_settings.color_mode='RGBA'
 for name,pos,yaw in shots:
  if name not in ('front','portrait','side-study','rear-quarter','back'):continue
  frame(pos,yaw);s.render.filepath=str(tmp/(name+'.exr'));b.ops.render.render(write_still=True);im=b.data.images.load(s.render.filepath);w,h=im.size
  a=np.empty(w*h*4,np.float32);im.pixels.foreach_get(a);np.save(tmp/(name+'.npy'),a.reshape(h,w,4)[::-1]);b.data.images.remove(im);Path(s.render.filepath).unlink()
subprocess.run(['/usr/bin/python3',str(root/'tools/angler_register_paint.py'),str(tmp),str(tmp/'finish.png')],check=True)
b.ops.wm.open_mainfile(filepath=str(src))
s=b.context.scene;cam=s.camera;mat=b.data.materials['Character • illustrated colour'];nt=mat.node_tree;tex=next(n for n in nt.nodes if n.type=='TEX_IMAGE')
old=tex.image;im=b.data.images.load(str(tmp/'finish.png'));im.name='Angler • final painted atlas';im.pack();tex.image=im
if old.users==0:b.data.images.remove(old)
# Save a neutral bind pose in both deliverables. Only the presentation studies
# turn the head; no changes in silhouette are baked into the orthographic images.
frame((-7.5,-10,3.18),0);s.render.filepath='//../review/portrait.png';b.context.preferences.filepaths.save_version=0
b.ops.wm.save_as_mainfile(filepath=str(out/'source/angler-v4.blend'),compress=True)
(out/'textures/angler-v4-atlas.png').write_bytes(im.packed_file.data)
eq=b.data.collections['08 • Detachable equipment'];eq.hide_render=False;eq.hide_viewport=False
for m in b.data.materials:
 if not m.use_nodes:continue
 ns=m.node_tree.nodes;bs=next((n for n in ns if n.type=='BSDF_PRINCIPLED'),None);e=next((n for n in ns if n.type=='OUTPUT_MATERIAL'),None)
 if bs and e:m.node_tree.links.new(bs.outputs[0],e.inputs['Surface'])
# Batch game meshes by removable wardrobe part; keep the fully editable
# modelling pieces in the native file. The mouth retains its morph targets.
batch={}
for o in list(b.data.objects):
 if o.type!='MESH' or not o.data.materials or o.data.materials[0]!=mat:continue
 g=o.users_collection[0].name[:2];n=o.name.lower()
 side='.L' if sum(v.co.x for v in o.data.vertices)>0 else '.R'
 if o.data.shape_keys:continue
 if g=='01':key='Eyes' if n.startswith('eye') else 'Head'
 elif g=='02':key='Hair'
 elif g=='03':key='Cap'
 elif g=='04':key='Shirt' if n.startswith(('undershirt','shirt')) else 'Hooded vest'
 elif g=='05':key='Shirt' if n.startswith('sleeve') else ('Skin'+side if n.startswith('arm') or 'tip' in n else 'Glove'+side)
 elif g=='06':
  key=('Hip pouch'+side if n.startswith(('tackle','utility sheath','pouch')) else 'Belt cloth' if 'hanging linen' in n else 'Shorts' if n.startswith(('denim','turned cream')) else 'Utility belt')
 elif g=='07':key=('Leg'+side if n.startswith('leg') else 'Sock'+side if n.startswith('sock') else 'Boot'+side)
 else:continue
 batch.setdefault(key,[]).append(o)
for name,parts in batch.items():
 b.ops.object.select_all(action='DESELECT')
 for o in parts:o.select_set(True)
 b.context.view_layer.objects.active=parts[0]
 if len(parts)>1:b.ops.object.join()
 parts[0].name=name
b.ops.object.select_all(action='DESELECT')
for col in b.data.collections:
 if col.name[:2] in [f'0{i}' for i in range(9)]:
  for o in col.objects:o.select_set(True)
b.ops.export_scene.gltf(filepath=str(out/'export/angler-v4.glb'),use_selection=True,export_animations=False)
b.ops.wm.open_mainfile(filepath=str(out/'source/angler-v4.blend'));s=b.context.scene;cam=s.camera
for name,pos,yaw in shots:
 frame(pos,yaw,name=='loadout')
 b.data.collections['08 • Detachable equipment'].hide_render=name!='loadout'
 s.render.filepath=str(out/'review'/(name+'.png'));b.ops.render.render(write_still=True)
subprocess.run(['/usr/bin/python3',str(root/'tools/angler_turnaround.py'),'angler-v4'],check=True)
