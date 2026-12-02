import sys
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from geometry_isolation import *
pair=(ARM,TORSO['hood_R']); pairname=SEP.join(pair)

def measure_mode(mode):
    s=open_scene(PATHS[mode]); s.camera=s.objects[OBLIQUE];s.render.resolution_x=W;s.render.resolution_y=H;s.render.resolution_percentage=100
    rows={}
    for i,f in enumerate(DENSE):
        set_frame(s,f);cam,g=scenegeo(s);a,b=pair
        cc=cross(g,a,b,g[a].overlap(g[b])); spans=defaultdict(float)
        if cc:
            for *_xy,l,t,u in boundaries(cam,g,camera(s,cam,g),{pair:cc})[pairname]:
                spans[t,u]+=l
        rows[f]=[[t,u,v] for (t,u),v in spans.items()]
        if i%128==0 or i==len(DENSE)-1:print(mode,f,flush=True)
    return rows

if __name__=='__main__':
    p=pins(); save('dense-skin-hood-flanks.json.gz',dict(pins_before=p,left_only=measure_mode('left-only'),skin_only=measure_mode('skin-only'),pins_after=pins(),samples=705,resolution=[W,H],center_epsilon_BU=EPS,flank_offset_px=.10,max_step_px=.075))
