"""Measure both supporting boots in simulated world travel, and check exported clips."""
from pathlib import Path
import struct,json
import bpy as b
import numpy as np
from mathutils import Vector

folder=Path(__file__).resolve().parents[1]/'assets/characters/angler-locomotion'
b.ops.wm.open_mainfile(filepath=str(folder/'source/angler-locomotion.blend'))
s=b.context.scene
a=b.data.objects['Angler | skeleton']
a.animation_data.action=b.data.actions['Walk']
for side,offset in [('L',0),('R',16)]:
    errors=[]
    for i in range(18):
        s.frame_set(1+(i+offset)%32)
        obj=next(o for o in s.objects if o.name.startswith('Sole') and o.name.endswith(side))
        ev=obj.evaluated_get(b.context.evaluated_depsgraph_get())
        verts=[ev.matrix_world@v.co+Vector((0,-i*.297/4,0)) for v in ev.data.vertices]
        assert abs(min(pt.z for pt in verts))<.003,(side,i)
        if i:
            j=min(range(len(verts)),key=lambda k:prev[k].z+verts[k].z)
            errors.append(abs(verts[j].y-prev[j].y))
        prev=verts
    print('Boot',side,'max longitudinal contact drift:',round(max(errors),4))
    assert max(errors)<.01

raw=(folder/'export/angler-locomotion.glb').read_bytes()
size=struct.unpack_from('<I',raw,12)[0]
g=json.loads(raw[20:20+size])
buf=raw[28+size:]
def values(index):
    a=g['accessors'][index]
    v=g['bufferViews'][a['bufferView']]
    width={'SCALAR':1,'VEC3':3,'VEC4':4}[a['type']]
    return np.frombuffer(buf,'<f4',count=a['count']*width,
                         offset=v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,width)
assert {c['name'] for c in g['animations']}=={'Walk','Run','Sprint'}
for clip in g['animations']:
    for sampler in clip['samplers']:
        data=values(sampler['output'])
        assert np.allclose(data[0],data[-1],atol=1e-5),clip['name']
    print(clip['name'],'loop verified')
