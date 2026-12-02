"""Read-only stored Cast interpolation boundary and release check."""
import sys
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
from protect import study_curve
from build_rough import OFFSET
from collections import Counter

def get(path):
    s=open_scene(path);r=s.objects[RIG]; strip=r.animation_data.nla_tracks[0].strips['Cast']; fcs=strip.action.layers[0].strips[0].channelbag(strip.action_slot).fcurves
    flags={(f.data_path,f.array_index):(f.extrapolation,f.mute,f.is_valid,len(f.sampled_points),len(f.modifiers)) for f in fcs}
    ll=[f for f in fcs if f.data_path in LROT];
    metadata=Counter((p.interpolation,p.easing) for f in ll for p in f.keyframe_points if 32<p.co.x<52)
    modes={f'{a}/{b}':v for (a,b),v in metadata.items()}
    frames=(30.75,31-1/128,31,32-1/128,32,32+1/128,52-1/128,52,52+1/128)
    release={}
    for f in frames:
        set_frame(s,f); dg=bpy.context.evaluated_depsgraph_get(); er=r.evaluated_get(dg)
        release[f]={'rig_flag':er['Local lure visible'],'drop':not s.objects['Line | static drop.001'].evaluated_get(dg).hide_render,'guide':not s.objects['Line | spool to tip guide.001'].evaluated_get(dg).hide_render}
    return channels(r),flags,modes,release,[s.unit_settings.system,s.unit_settings.scale_length,s.render.fps,s.render.fps_base]

if __name__=='__main__':
    head=pins();a,b,c=(get(p) for p in (BASE,CAND,STUDY));ks=[k for k in b[0] if k[0] in LROT]
    ex=[k for k in ks if a[0][k][:2]==b[0][k][:2] and study_curve(a[0][k])[3]==study_curve(b[0][k])[3]]
    en=[k for k in ks if a[0][k]==b[0][k]]
    num_rna=sum(sum(x!=y for x,y in zip(b[0][k][2],c[0][k][2])) for k in ks)
    assert len(ex)==12 and len(en)==0 and a[1]==b[1] and all(b[1][k]==c[1][k] for k in ks) and all(x[-2:]==(0,0) for x in b[1].values())
    assert a[3]==b[3] and a[4]==b[4]
    write('static-tracks.json',dict(pins_before=head,pins_after=pins(),Cast_channels=len(b[1]),Cast_exterior_key_records_hold=ex,one_sided_key_handles_masked_at_anchors=[32,52],left_non_evaluating_metadata_changed_key_records=num_rna,interior_left_curve_modes=b[2],release=b[3],scene_units_and_fps=b[4]))
