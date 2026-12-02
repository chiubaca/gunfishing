"""Keep both accepted clips and the stock right arm motion. Change Cast left FK and local elbow shapes only."""
from pathlib import Path
import sys, hashlib
import bpy
import numpy as np
sys.dont_write_bytecode = True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'rough-v1'))
sys.path.insert(0,str(HERE.parent/'rough-pull-hood-compression'))
from build_rough import SCENE,RIG,selected_scene
from apply_hood import profile
BASE=HERE.parent/'rough-pull-sleeve-pressure/pull-sleeve-pressure-study.blend'
STUDY=HERE.parent/'rough-cast-arms-v2/angler-minnow-rough-cast-arms-v2.blend'
PINS=('815f2e4c7fa07bca14bb5fea0f34ac54a20d50eb8988559ffd9558fcd0f0b11e','4cfc88f6637f5fa76328b3714e577250c819483348f1c1f66fcbe7c03d889a85')
assert all(hashlib.sha256(p.read_bytes()).hexdigest()==h for p,h in zip((BASE,STUDY),PINS))
out=Path(sys.argv[sys.argv.index('--')+1]).resolve(); assert not out.exists()
bpy.ops.wm.open_mainfile(filepath=str(BASE),load_ui=False)
s=selected_scene(SCENE)
st=s.objects[RIG].animation_data.nla_tracks[0].strips['Cast']
dst=st.action.layers[0].strips[0].channelbag(st.action_slot).fcurves
with bpy.data.libraries.load(str(STUDY),link=False) as (a,b):
    b.actions=['Cast']
ref=b.actions[0]
bag,=ref.layers[0].strips[0].channelbags
for n in ('upper_arm.L','forearm.L','hand.L'):
    path=s.objects[RIG].pose.bones[n].path_from_id('rotation_quaternion')
    for j in range(4):
        src=bag.fcurves.find(path,index=j); tar=dst.find(path,index=j)
        assert src and tar and not src.modifiers and not tar.modifiers
        tar.keyframe_points.clear();tar.keyframe_points.add(len(src.keyframe_points))
        for k,l in zip(tar.keyframe_points,src.keyframe_points):
            k.co=l.co; k.interpolation=l.interpolation
            k.handle_left_type=l.handle_left_type;k.handle_right_type=l.handle_right_type
            k.handle_left=l.handle_left;k.handle_right=l.handle_right
        tar.update()
bpy.data.actions.remove(ref)
s.frame_set(42); dg=bpy.context.evaluated_depsgraph_get()
def world(ob):
    bpy.context.view_layer.update()
    e=ob.evaluated_get(dg);return np.array([list(e.matrix_world@v.co) for v in e.data.vertices]).reshape(-1,12,3)
arm=s.objects['Arm • bending loops']; sleeve=s.objects['Sleeve • folded cotton']
a=world(arm); sl=world(sleeve); assert a.shape==(7,12,3) and sl.shape==(8,12,3)
center=lambda r:r.mean(axis=1)
def norm(v):return v/np.linalg.norm(v,axis=-1,keepdims=True)
ac=center(a);sc=center(sl);new=a.copy();cloth=sl.copy()
# Reshape the interior rings as a rounded passage between unchanged upper arm
# and cuff. Adjacent matching angular samples retain the loft's construction.
for r,w in ((2,.28),(3,.83),(4,.24)):
    d0=np.linalg.norm(ac[r]-ac[r-1]);d1=np.linalg.norm(ac[r+1]-ac[r])
    t=d0/(d0+d1)
    ca=(1-t)*ac[r-1]+t*ac[r+1]
    v0=a[r-1]-ac[r-1];v1=a[r+1]-ac[r+1]
    radius=(1-t)*np.linalg.norm(v0,axis=1,keepdims=True)+t*np.linalg.norm(v1,axis=1,keepdims=True)
    target=ca+norm((1-t)*v0+t*v1)*radius
    new[r]+=w*(target-a[r])
# The folded hem should lead into the corrected skin rather than end abruptly.
# Ease the last three rings toward the forearm, and taper, keeping shoulder,
# sleeve cap at the shoulder, and the gauntlet distinct and completely stock.
vector=norm(ac[4]-ac[2])
for r,travel,shrink,tilt in ((5,.004,.012,.06),(6,.017,.07,.22),(7,.031,.104,.32)):
    old_axis=norm(sc[7]-sc[4]);tar=norm((1-tilt)*old_axis+tilt*vector)
    from mathutils import Vector
    q=Vector(old_axis).rotation_difference(Vector(tar))
    rad=np.array([list(q@Vector(v)) for v in sl[r]-sc[r]])
    cloth[r]=sc[r]+travel*vector+(1-shrink)*rad
def apply(ob,orig,target,label):
    assert not ob.data.shape_keys and ob.data.users==1 and len(ob.users_scene)==1
    assert [m.type for m in ob.modifiers]==['ARMATURE']
    basis=ob.shape_key_add(name='Basis',from_mix=False);key=ob.shape_key_add(name=label,from_mix=False)
    rest=np.array([list(v.co) for v in basis.data])
    # Actual per-vertex world differential through current skinning (inc. transform).
    key.value=1
    def put(coords):
        key.data.foreach_set('co',np.array(coords,dtype=np.float32).ravel());ob.data.shape_keys.update_tag()
    columns=[]
    for axis in np.eye(3):
        put(rest+.02*axis);columns.append((world(ob)-orig).reshape(-1,3)/.02)
    jac=np.stack(columns,axis=-1); dw=(target-orig).reshape(-1,3)
    delta=np.linalg.solve(jac,dw[...,None])[...,0];assert np.abs(delta).max()<.09
    put(rest+delta)
    assert np.linalg.norm(world(ob)-target,axis=2).max()<.00001
    profile(key,((32,0),(36,1),(44,1),(52,0)))
    ob.data.shape_keys.animation_data.action.name='Cast | '+label
    print(label, 'affected',np.count_nonzero(np.linalg.norm(delta,axis=1)>1e-8),'max posed delta',np.linalg.norm(dw,axis=1).max())
apply(arm,a,new,'Right elbow — round follow-through')
apply(sleeve,sl,cloth,'Right sleeve hem — follow elbow')
s.frame_set(1);bpy.ops.wm.save_as_mainfile(filepath=str(out),compress=True,relative_remap=False)
print('SHA256',hashlib.sha256(out.read_bytes()).hexdigest())
