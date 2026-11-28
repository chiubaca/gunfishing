"""Render one full cycle per action and measure evaluated boot clearances."""
from pathlib import Path
import bpy as b
import sys
from mathutils import Vector

p = Path(__file__).resolve().parents[1]/'assets/characters/angler-locomotion/source'
b.ops.wm.open_mainfile(filepath=str(p/'angler-locomotion.blend'))
s = b.context.scene
a = b.data.objects['Angler | skeleton']
s.render.resolution_x,s.render.resolution_y,s.render.resolution_percentage = 352,352,100
s.eevee.taa_render_samples = 4
s.render.use_freestyle = False
s.render.image_settings.file_format = 'PNG'
tmp = Path('/tmp/opencode/angler-loops')
tmp.mkdir(exist_ok=True)
for name,n in [('Walk',32),('Run',16),('Sprint',12)]:
    if '--walk-only' in sys.argv and name!='Walk': continue
    if name=='Walk':
        # A level side camera and shadow-catching floor make both foot tracks
        # legible without changing the underlying animation.
        cam=s.camera
        old_cam=cam.matrix_world.copy()
        cam.location=(-10,-1.05,2.87)
        cam.rotation_euler=(Vector((0,-.09,2.14))-cam.location).to_track_quat('-Z','Y').to_euler()
        b.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.006))
        floor=b.context.object
        mat=b.data.materials.new('Walk preview floor')
        mat.use_nodes=True
        nodes=mat.node_tree.nodes
        bs=next(nd for nd in nodes if nd.type=='BSDF_PRINCIPLED')
        bs.inputs['Base Color'].default_value=(.14,.18,.23,1)
        bs.inputs['Roughness'].default_value=.92
        # Quiet half-stride marks on the tracking floor. Their travel matches
        # the gameplay speed, so the eye can judge each heel plant in world space.
        geo=nodes.new('ShaderNodeNewGeometry')
        sep=nodes.new('ShaderNodeSeparateXYZ')
        shift=nodes.new('ShaderNodeMath');shift.operation='SUBTRACT'
        scale=nodes.new('ShaderNodeMath');scale.operation='DIVIDE';scale.inputs[1].default_value=.297*4
        wave=nodes.new('ShaderNodeMath');wave.operation='PINGPONG';wave.inputs[1].default_value=.5
        line=nodes.new('ShaderNodeMapRange');line.inputs['From Min'].default_value=.004;line.inputs['From Max'].default_value=.018
        mix=nodes.new('ShaderNodeMixRGB');mix.inputs[1].default_value=(.195,.238,.29,1);mix.inputs[2].default_value=(.14,.18,.23,1)
        for src,i,dst,j in [(geo,'Position',sep,0),(sep,'Y',shift,0),(shift,0,scale,0),(scale,0,wave,0),(wave,0,line,0),(line,0,mix,0),(mix,0,bs,'Base Color')]:
            mat.node_tree.links.new(src.outputs[i],dst.inputs[j])
        floor.data.materials.append(mat)
        s.eevee.taa_render_samples=16
    a.animation_data.action = b.data.actions[name]
    levels = []
    for f in range(1,n+1):
        s.frame_set(f)
        if name=='Walk': shift.inputs[1].default_value=(f-1)*.297/4
        dg = b.context.evaluated_depsgraph_get()
        o = next(o for o in s.objects if o.name.startswith('Sole') and o.name.endswith('.L')).evaluated_get(dg)
        levels.append(round(min((o.matrix_world@v.co).z for v in o.data.vertices),3))
        s.render.filepath = str(tmp/f'{name}-{f:02}.png')
        b.ops.render.render(write_still=True)
        if name=='Walk':
            side_pose=cam.matrix_world.copy()
            cam.location=(-9.35,-4.95,3.24)
            cam.rotation_euler=(Vector((0,-.08,2.14))-cam.location).to_track_quat('-Z','Y').to_euler()
            s.render.filepath=str(tmp/f'QuarterWalk-{f:02}.png')
            b.ops.render.render(write_still=True)
            cam.matrix_world=side_pose
    print(name,'left sole height:',levels)
    if name=='Walk':
        b.data.objects.remove(floor,do_unlink=True)
        cam.matrix_world=old_cam
