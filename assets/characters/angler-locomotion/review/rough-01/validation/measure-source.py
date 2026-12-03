"""Read-only source inspection: blender -b <accepted .blend> --python-exit-code 1 --python this.py."""
from pathlib import Path
import json, math
import bpy
s=bpy.context.scene
rig=bpy.data.objects['Angler | skeleton']
objs={k:next(o for o in s.objects if o.name.startswith('Sole') and o.name.endswith(k)) for k in 'LR'}
objs['towel']=bpy.data.objects['Belt • hanging linen towel']

def xyz(v): return [v.x,v.z,-v.y]  # Blender → glTF world axes, same unit scale

def verts(o): return [xyz(o.matrix_world @ v.co) for v in o.data.vertices]
rest={k:verts(o) for k,o in objs.items()}
print('Source fps:',s.render.fps/s.render.fps_base,'unit:',s.unit_settings.system,'scale:',s.unit_settings.scale_length)
print('Source meshes:',[(k,o.name,len(o.data.vertices)) for k,o in objs.items()])
rig.animation_data.use_nla=False
series={}
for clip in ('Walk','Run','Sprint'):
    a=bpy.data.actions[clip]; rig.animation_data.action=a
    lo,hi=map(int,a.frame_range)
    div=32
    print(clip,'range',lo,hi,'samples',(hi-lo)*div+1)
    series[clip]=[]
    for i in range((hi-lo)*div+1):
        s.frame_set(lo+i//div,subframe=(i%div)/div)
        dg=bpy.context.evaluated_depsgraph_get()
        series[clip].append({k:verts(o.evaluated_get(dg)) for k,o in objs.items() if k in 'LR'})
Path(__file__).with_name('source-data.json').write_text(json.dumps(dict(rest=rest,series=series,div=div),separators=(',',':'))+'\n')
