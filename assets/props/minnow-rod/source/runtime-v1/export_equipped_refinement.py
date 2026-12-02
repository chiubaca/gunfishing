"""Separate equipped-only runtime revision; never writes the pinned v1 candidate."""
from pathlib import Path
import sys
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import export
old_patch=export.patch_materials
def unlit(g):
    old_patch(g)
    d=g.doc
    for m in d['materials']:
        e=m.get('extensions',{})
        if 'KHR_materials_unlit' in e:
            e.pop('KHR_materials_specular',None)
    if not any('KHR_materials_specular' in m.get('extensions',{}) for m in d['materials']):
        for k in ('extensionsUsed','extensionsRequired'):
            if 'KHR_materials_specular' in d.get(k,[]): d[k].remove('KHR_materials_specular')
def clock(label):
    first,last=export.CLIPS[label]
    if label=='Reel': return old_times(label)
    div=64 if label=='Cast' else 128
    fs={i/div for i in range(first*div,last*div+1)}
    if label=='Pull':fs.update(i/256 for i in range(245*256,251*256+1))
    # Sharp change in curvature right after f288.5 while releasing the support
    # grip. This local clock adds no pose edits and keeps all old sample times.
    if label=='Pull':fs.update(i/1024 for i in range(int(288.375*1024),int(288.625*1024)+1))
    return sorted(fs)
old_times=export.times
export.times=clock;export.patch_materials=unlit
export.main('equipped',*sys.argv[sys.argv.index('--')+1:])
