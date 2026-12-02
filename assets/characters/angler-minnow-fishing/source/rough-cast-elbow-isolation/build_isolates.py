"""Causal comparison: toggle only presence of the two private Cast shapes; no resampling."""
from pathlib import Path
import hashlib,bpy,sys
path=Path(__file__).resolve().parent
src=path.parent/'rough-cast-elbow-local/cast-elbow-local.blend'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(src)=='8e2a7844c56bea2c6652283d7dfa7016c888b090846b2cc88baa632d16017032'
opts={'left-only':(False,False),'skin-only':(True,False),'sleeve-only':(False,True)}
targets=[path/(k+'.blend') for k in opts]
assert not any(p.exists() for p in targets)
for (mode,keep),dst in zip(opts.items(),targets):
    bpy.ops.wm.open_mainfile(filepath=str(src),load_ui=False)
    s=bpy.data.scenes['02 | Minnow rough motion']
    s.frame_set(1)
    for name, retain in zip(('Arm • bending loops','Sleeve • folded cotton'),keep):
        ob=s.objects[name];keys=ob.data.shape_keys
        assert list(ob.users_scene)==[s] and len(keys.key_blocks)==2 and keys.key_blocks[1].value==0.0
        if retain: continue
        action=keys.animation_data.action
        assert action.name.startswith('Cast | ') and not action.use_fake_user
        keys.animation_data_clear()
        assert action.users==0
        bpy.data.actions.remove(action)
        ob.shape_key_clear()
        assert ob.data.shape_keys is None
    bpy.ops.wm.save_as_mainfile(filepath=str(dst),compress=True,relative_remap=False)
    print(mode,sha(dst),flush=True)
