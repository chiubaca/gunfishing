"""Restore the approved open thumb surface. Rotate, rather than re-loft,
the complete digit about the center of its root ring for index clearance.
The held curl, arm solve, shape-driver timing and sole contacts are untouched."""
import bpy,sys,math
from pathlib import Path
from mathutils import Quaternion as Q, Vector as V
P=Path.cwd()/'assets/characters/angler-minnow-fishing/source'
sys.dont_write_bytecode=True
sys.path.insert(0,str(P/'rough-pull-wrap-study'))
from apply_wrap import selected_scene,SCENE,TIP,OPEN_KEY,KEY,digest,RIG
A=P/'rough-pull-v3/angler-minnow-rough-pull-v3a.blend';B=P/'rough-pull-v3b/angler-minnow-rough-pull-v3b.blend'
def build(angle,out):
    assert not out.exists() and digest(B)=='205c0a8fc8c58c5acbf12444f1848feab749aaf071a273b108c45cbbcd3bb1ad'
    assert digest(A)=='724b70640a21275171c34dcc7a9db4cd6ac2c82baa838ba6d7a39774bff7a472'
    bpy.ops.wm.open_mainfile(filepath=str(A),load_ui=False);s=selected_scene(SCENE); ob=s.objects[TIP[-1]]
    toarm=s.objects[RIG].matrix_world.inverted()@ob.matrix_world
    orig=[toarm@v.co for v in ob.data.shape_keys.key_blocks[OPEN_KEY].data]
    bpy.ops.wm.open_mainfile(filepath=str(B),load_ui=False);s=selected_scene(SCENE); ob=s.objects[TIP[-1]]
    m=(s.objects[RIG].matrix_world.inverted()@ob.matrix_world).inverted();pivot=sum(orig[:12],V())/12
    # A single rigid rotation on the stock open shape. No section gets a
    # different tangent, reversed winding or reduced cross section.
    q=Q(V((0,0,1)),math.radians(angle))
    for p,v in zip(ob.data.shape_keys.key_blocks[OPEN_KEY].data,orig):p.co=m@(pivot+q@(v-pivot))
    ob.data.update();s.frame_set(s.frame_current)
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(out),compress=True)
if __name__=='__main__':
    build(float(sys.argv[-2]),Path(sys.argv[-1]).resolve())
