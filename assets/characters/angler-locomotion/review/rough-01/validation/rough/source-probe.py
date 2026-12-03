"""Read-only .blend checks, run separately against protected source and rough source."""
import bpy as b, numpy as np
import json, hashlib, sys
from pathlib import Path
s=b.context.scene
rig=b.data.objects['Angler | skeleton']
label=sys.argv[-1]
assert label in ('control','rough')
D=32
soles={k:next(o for o in s.objects if o.name.startswith('Sole') and o.name.endswith(k)) for k in 'LR'}
def xyz(v):return [v.x,v.z,-v.y]
def verts(o):return [xyz(o.matrix_world@v.co) for v in o.data.vertices]
def hash_obj(obj):return hashlib.sha256(json.dumps(obj,sort_keys=True).encode()).hexdigest()
def matrix(m):return [list(r) for r in m]
def mesh(o):
 m=o.data
 return hash_obj(dict(xyz=[list(v.co) for v in m.vertices],loops=[p.vertex_index for p in m.loops],polys=[(p.loop_start,p.loop_total,p.material_index,p.use_smooth) for p in m.polygons],world=matrix(o.matrix_world),modifiers=[(x.name,x.type,getattr(getattr(x,'object',None),'name',None)) for x in o.modifiers],uv={u.name:[list(x.uv) for x in u.data] for u in m.uv_layers},weights=[[(o.vertex_groups[g.group].name,g.weight) for g in p.groups] for p in m.vertices],slots=[slot.name for slot in o.material_slots],shapes=None if m.shape_keys is None else {k.name:[list(x.co) for x in k.data] for k in m.shape_keys.key_blocks}))
static=dict(meshes={o.name:mesh(o) for o in s.objects if o.type=='MESH'}, bones=hash_obj({p.name:(p.parent.name if p.parent else None,matrix(p.matrix_local),p.use_deform) for p in rig.data.bones}),world=matrix(rig.matrix_world),images={i.name:(hashlib.sha256(i.packed_file.data).hexdigest() if i.packed_file else None) for i in b.data.images},materials={m.name:(list(m.diffuse_color),[(n.name,n.bl_idname,getattr(getattr(n,'image',None),'name',None)) for n in m.node_tree.nodes] if m.use_nodes else None,[(l.from_node.name,l.from_socket.name,l.to_node.name,l.to_socket.name) for l in m.node_tree.links] if m.use_nodes else None) for m in b.data.materials})
def fc_data(f):return (f.extrapolation,[(p.co[:],p.handle_left[:],p.handle_right[:],p.interpolation,p.easing) for p in f.keyframe_points])
base=Path(__file__).parent
rest={k:verts(o) for k,o in soles.items()}
print('Source scene metric/fps:',s.unit_settings.system,s.unit_settings.scale_length,s.render.fps/s.render.fps_base,'meshes/images/materials/bones',len(static['meshes']),len(static['images']),len(static['materials']),len(rig.data.bones))
rig.animation_data.use_nla=False
poses={}; actions={}
for action in ('Idle','Walk','Run','Sprint'):
 a=b.data.actions.get(action)
 if a is None:continue
 rig.animation_data.action=a
 lo,hi=map(int,a.frame_range); assert lo==1
 actions[action]={'frames':[lo,hi],'fcs':{f'{f.data_path}:{f.array_index}':hash_obj(fc_data(f)) for f in a.fcurves},'cyclic':a.use_cyclic}
 p=[]
 for i in range((hi-lo)*D+1):
  s.frame_set(lo+i//D,subframe=(i%D)/D);dg=b.context.evaluated_depsgraph_get()
  p.append([verts(o.evaluated_get(dg)) for o in soles.values()])
 poses[action]=np.array(p)
 print(action,'actions span',a.frame_range[:],'sole samples',len(p),'fcurves',len(actions[action]['fcs']))
np.savez(base/f'source-{label}.npz',**poses)
(base/f'source-{label}.json').write_text(json.dumps(dict(rest=rest,static=static,actions=actions)))
