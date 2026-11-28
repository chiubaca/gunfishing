"""Read-only GLB round-trip and articulation checks, run with Blender -b -P."""
from pathlib import Path
import bpy
from mathutils import Vector,Quaternion
root=Path(__file__).resolve().parents[1]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(root/'assets/characters/angler-v4/export/angler-v4.glb'))
rig=next(o for o in bpy.data.objects if o.type=='ARMATURE' and 'upper_arm.L' in o.data.bones)
rod=next(o for o in bpy.data.objects if o.type=='ARMATURE' and 'flex.4' in o.data.bones)
objects=[o for o in bpy.data.objects if o.type=='MESH' and any(m.type=='ARMATURE' and m.object==rig for m in o.modifiers)]
def positions(o):
 bpy.context.view_layer.update()
 d=o.evaluated_get(bpy.context.evaluated_depsgraph_get())
 return [d.matrix_world@v.co for v in d.data.vertices]
def target(prefix,positive=None):
 group=[o for o in objects if o.name.startswith(prefix)]
 if positive is not None:group=[o for o in group if (positions(o)[0].x>0)==positive]
 return group[0]
for o in objects:assert all(v.groups for v in o.data.vertices),o.name
assert {k.name for o in objects if o.data.shape_keys for k in o.data.shape_keys.key_blocks}>={'Reel effort','Victory grin'}
assert any(i.packed_file for i in bpy.data.images)
for bone,prefix,side in [('upper_arm.L','Glove.L',True),('thigh.R','Boot.R',False),('head','Eyes',None)]:
 ob=target(prefix,side);before=positions(ob);p=rig.pose.bones[bone]
 axis=p.bone.matrix_local.to_3x3().inverted()@Vector((0,0,1) if bone=='head' else (0,1,0))
 p.rotation_mode='QUATERNION';p.rotation_quaternion=Quaternion(axis.normalized(),.56)
 after=positions(ob);delta=max((a-b).length for a,b in zip(after,before))
 assert delta>.095,(bone,delta)
 p.rotation_quaternion.identity();p.rotation_quaternion=Quaternion((1,0,0,0))
 print('ARTICULATION',bone,round(delta,3))
print('VERIFIED',len(objects),'weighted meshes;',len(rig.data.bones),'hero and',len(rod.data.bones),'rod bones')
painted=[o for o in objects if any(m and 'illustrated colour' in m.name for m in o.data.materials)]
tris=sum(sum(len(f.vertices)-2 for f in o.data.polygons) for o in painted)
print('CHARACTER TRIANGLES',tris)
