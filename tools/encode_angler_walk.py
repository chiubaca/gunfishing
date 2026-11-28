"""Encode the two rendered camera angles together, four complete cycles at 24 fps."""
from pathlib import Path
import bpy as b

p=Path('/tmp/opencode/angler-loops')
out=Path(__file__).resolve().parents[1]/'assets/characters/angler-locomotion/preview'
out.mkdir(parents=True,exist_ok=True)
s=b.context.scene
seq=s.sequence_editor_create()
for col,(name,x) in enumerate([('QuarterWalk',-176),('Walk',176)],1):
    frames=sorted(p.glob(name+'-*.png'))
    assert len(frames)==32
    for j in range(4):
        strip=seq.strips.new_image(f'{name}-{j}',str(frames[0]),col,1+32*j)
        for frame in frames[1:]: strip.elements.append(frame.name)
        strip.transform.offset_x=x
        strip.blend_type='ALPHA_OVER'
s.frame_end=128
s.render.resolution_x,s.render.resolution_y,s.render.resolution_percentage=704,352,100
s.render.fps=24
s.view_settings.view_transform='Standard'
s.render.image_settings.file_format='FFMPEG'
s.render.ffmpeg.format='MPEG4'
s.render.ffmpeg.codec='H264'
s.render.filepath=str(out/'casual-walk.mp4')
b.ops.render.render(animation=True)
