"""Build in-place Angler cycles in Blender 4.5, retaining the original bind rig."""
import bpy as b
import math
from pathlib import Path
from mathutils import Vector as V, Quaternion as Q, Matrix

root = Path(__file__).resolve().parents[1]
out = root/'assets/characters/angler-locomotion'
for folder in ('source','export'):
    (out/folder).mkdir(parents=True,exist_ok=True)
b.ops.wm.open_mainfile(filepath=str(root/'assets/characters/angler-v4/source/angler-v4.blend'))
s = b.context.scene
a = b.data.objects['Angler | skeleton']
b.context.view_layer.objects.active = a
a.select_set(True)
cloth = b.data.objects['Belt • hanging linen towel']
points = [cloth.matrix_world @ v.co for v in cloth.data.vertices]
top = max(v.z for v in points)
hem = min(v.z for v in points)
anchor = sum((v for v in points if v.z > top-.08), V())/sum(v.z > top-.08 for v in points)
b.ops.object.mode_set(mode='EDIT')
eb = a.data.edit_bones.new('belt_cloth')
eb.head, eb.tail = anchor, anchor+V((0,0,-.32))
eb.parent = a.data.edit_bones['hips']
b.ops.object.mode_set(mode='OBJECT')
vg = cloth.vertex_groups.new(name='belt_cloth')
for i,v in enumerate(points):
    w = min(1,max(0,(top-v.z)/(top-hem)*1.65))
    cloth.vertex_groups['hips'].add([i],1-w,'REPLACE')
    vg.add([i],w,'REPLACE')

def rot(axis, angle):
    return Q(axis,math.radians(angle))
X,Y,Z = (1,0,0),(0,1,0),(0,0,1)
pb = a.pose.bones
rest = {p.name:p.bone.matrix_local.to_quaternion() for p in pb}
sole = {}
for side in 'LR':
    o = next(o for o in s.objects if o.name.startswith('Sole') and o.name.endswith(side))
    sole[side] = [o.matrix_world@v.co-pb['foot.'+side].bone.head_local for v in o.data.vertices]

clips = {}
def spline(keys,t):
    """Periodic cubic Hermite; tangents vanish at changes of direction."""
    period=8
    t %= period
    pts=sorted(keys)
    pts=[(x-period,y) for x,y in pts]+pts+[(x+period,y) for x,y in pts]
    j=next(i for i in range(1,len(pts)-2) if pts[i][0]<=t<pts[i+1][0])
    def tangent(i):
        x,y=pts[i]
        l=(y-pts[i-1][1])/(x-pts[i-1][0])
        r=(pts[i+1][1]-y)/(pts[i+1][0]-x)
        return 2*l*r/(l+r) if l*r>0 else 0
    x,y=pts[j]; xx,yy=pts[j+1]; d=xx-x; k=(t-x)/d
    return (1+2*k)*(1-k)**2*y+k*(1-k)**2*d*tangent(j)+k*k*(3-2*k)*yy+k*k*(k-1)*d*tangent(j+1)

for fast,name,n in [(True,'Sprint',12),(False,'Run',16),(False,'Walk',32)]:
    walk = name == 'Walk'
    ad = a.animation_data_create()
    action = b.data.actions.new(name)
    ad.action = action
    action.use_fake_user = True
    clips[name] = action
    last = {}
    # Each row is a stride event: contact, compression, pass, flight,
    # opposite contact, heel recovery, knee drive, reach.
    reach = ([-.62,-.27,.08,.43,.66,.44,-.18,-.61] if not fast else
             [-.76,-.23,.30,.83,.76,.25,-.52,-.78])
    clear = [0,0,0,.10,.23,.41,.35,.17] if not fast else [0,0,0,.25,.40,.69,.65,.35]
    pitch = [-9,0,28,43,46,54,25,-5] if not fast else [-11,0,33,53,60,70,46,1]
    bounce = [-.18,-.355,-.24,-.10] if not fast else [-.24,-.38,-.22,-.08]
    if walk:
        pitch = [-13,-1,0,4,19,35,9,-10]

    # Compensate for rotation around the instantaneous supporting sole point.
    # In a translating test the boot then rolls over the floor rather than
    # scraping across it. Fade the correction out during swing.
    def roll_offset(side,angle):
        step=(angle-pitch[0])/12
        return sum(min((rot(X,pitch[0]+(j+.5)*step)@v).z for v in sole[side])
                   * math.radians(step) for j in range(12))

    def interp(seq,u):
        k = math.floor(u)
        t = u-k
        return seq[k%len(seq)]*(1-t)+seq[(k+1)%len(seq)]*t

    for i in range(n+1):
        u = 8*(i%n)/n
        ph = u*math.pi/4
        frame = i+1
        orient = {}
        def put(bone,q):
            p = pb[bone]
            par = orient.get(p.parent.name,Q()) if p.parent else Q()
            basis = rest[bone].inverted() @ par.inverted() @ q @ rest[bone]
            if bone in last: basis.make_compatible(last[bone])
            last[bone] = basis.copy()
            p.rotation_mode = 'QUATERNION'
            p.rotation_quaternion = basis
            p.keyframe_insert('rotation_quaternion',frame=frame,group=bone)
            orient[bone] = q

        sway = .048*math.sin(ph+.3)
        if walk: sway=.085*math.sin(ph+.22)
        shift = V((sway,0,interp(bounce,u)))
        if walk:
            shift.z=spline([(0,-.060),(.92,-.167),(1.72,-.098),(2.62,-.012),
                            (3.42,-.040),(4,-.063),(5.21,-.178),(5.94,-.098),
                            (6.75,-.016),(7.46,-.044)],u)
            shift.y=-.021*math.sin(2*ph-.3)
        hips = pb['hips']
        hips.location = rest['hips'].inverted() @ shift
        hips.keyframe_insert('location',frame=frame,group='hips')
        twist = math.cos(ph)*(8 if fast else 5)
        lean = (32 if fast else 12)+2*math.sin(2*ph)
        if walk: lean=4.5+1.8*math.sin(2*ph-.2)
        pelvis = rot(Z,-twist) @ rot(X,lean*(.53 if fast else .36)) @ rot(Y,2.3*math.sin(ph))
        if walk:
            # Load the near hip, let the free side fall, and recover before
            # double support. Shoulders counter this roll rather than following it.
            pelvis=rot(Z,-6.8*math.cos(ph+.13)) @ rot(X,1.5+1.5*math.sin(2*ph+.45)) @ rot(Y,-3.4*math.sin(ph+.12))
        put('hips',pelvis)
        put('spine',rot(X,lean*.8))
        chest = rot(Z,twist) @ rot(X,lean)
        if walk:
            chest=rot(Z,1.1+8.5*math.cos(ph-.28)) @ rot(X,3.5+3.4*math.sin(2*ph-.78)+1.35*math.sin(ph-.4)) @ rot(Y,2.8*math.sin(ph-.32))
        put('chest',chest)
        put('neck',rot(Z,twist*.35) @ rot(X,lean*.70))
        put('head',rot(Z,twist*.15) @ rot(X,lean*.33+1.4*math.sin(2*ph-.8)) @ rot(Y,1.3*math.sin(ph-.4)))
        if walk:
            # Cancel a fraction of the torso rise in the neck so the gaze
            # coasts through the crest instead of bobbing as one rigid assembly.
            neck=pb['neck']
            v=V((0,.008*math.cos(2*ph),-.25*(shift.z+.09)))
            neck.location=rest['neck'].inverted() @ (chest.inverted()@v)
            neck.keyframe_insert('location',frame=frame,group='neck')
            put('head',rot(Z,-1.8+1.65*math.cos(ph-.64)) @ rot(X,1.1+1.25*math.sin(2*ph-.95)) @ rot(Y,.8+.8*math.sin(ph-.7)))
        put('belt_cloth',pelvis @ rot(X,(2 if walk else 8)+(3 if walk else 12 if fast else 7)*math.sin(2*ph-.9)))
        for side,sign in [('L',1),('R',-1)]:
            h = (u+(0 if sign==1 else 4))%8
            def part(k): return k+'.'+side
            thigh,shin,foot = [pb[part(k)].bone for k in ('thigh','shin','foot')]
            hip = hips.bone.head_local+shift+pelvis@(thigh.head_local-hips.bone.head_local)
            fq = rot(X,interp(pitch,h))
            z = -min((fq@v).z for v in sole[side])+interp(clear,h)
            corr=roll_offset(side,interp(pitch,h))*max(0,min(1,3-h))
            if walk:
                corr=roll_offset(side,interp(pitch,h))*max(0,min(1,6-h))
            ankle = V((sign*.43,foot.head_local.y+interp(reach,h)+corr,z))
            if walk:
                angle=spline(list(enumerate(pitch)),h)
                fq=rot(X,angle)
                # Drive the ankle from a rolling sole during support. At release,
                # carry its velocity into a free heel arc instead of changing
                # interpolation rules underneath the weight-bearing boot.
                def support(t):
                    return -.60+.297*t+roll_offset(side,spline(list(enumerate(pitch)),t))
                release=4.32
                if h<=release: yy=support(h)
                else:
                    yy=spline([(0,support(0)),(.25,support(.25)),(4.25,support(4.25)),
                               (release,support(release)),(4.78,.438),(5.22,.35),
                               (5.72,.13),(6.38,-.19),(7.12,-.47),(7.82,-.607)],h)
                clearance=spline([(0,0),(release,0),(5.1,.185),(5.85,.335),(6.38,.355),(6.9,.24),(7.45,.065),(7.8,.012)],h)
                # Offset the two rolling tracks fore/aft by a fraction of a
                # boot length. The longer right contact balances the shorter
                # satchel-side arm; both support tracks retain the same speed.
                ankle=V((sign*(.31+.095*math.sin(max(0,(h-release)/(8-release))*math.pi)**2),foot.head_local.y+yy+sign*.068,
                         -min((fq@v).z for v in sole[side])+clearance))
            delta = ankle-hip
            d = delta.length
            axis = delta.normalized()
            pole = V((sign*(.18 if walk else .12),-1,0))
            perp = (pole-axis*pole.dot(axis)).normalized()
            l,m = thigh.length,shin.length
            along = (l*l-m*m+d*d)/(2*d)
            knee = hip+axis*along+perp*math.sqrt(max(0,l*l-along*along))
            for bone,vec in [(thigh,knee-hip),(shin,ankle-knee)]:
                put(bone.name,(bone.tail_local-bone.head_local).rotation_difference(vec))
            put(foot.name,fq)
            swing = math.cos(h*math.pi/4-.12)
            # Lower the T-pose arm first; swing that plane at the shoulder.
            base = rot(Y,sign*(72 if fast else 74))
            shoulder = (16 if fast else 2)+(56 if fast else 35)*swing
            elbow = (72 if fast else 67)-14*swing
            if walk:
                base=rot(Y,sign*78)
                # Satchel-side arm clears the flap on its return; the free
                # arm travels farther, with a later wrist reversal.
                loaded=side=='R'
                base=rot(Y,sign*(73 if loaded else 78))
                shoulder=(3 if loaded else 1)+(20 if loaded else 25)*math.cos(h*math.pi/4-(.10 if loaded else .35))
                elbow=(24 if loaded else 17)-(7 if loaded else 10)*math.cos(h*math.pi/4-(.49 if loaded else .74))
            put(part('clavicle'),chest @ rot(Z,sign*3*swing))
            if walk:
                shoulder_roll=(2.8 if loaded else 1.8)*math.sin(h*math.pi/4-.45)
                put(part('clavicle'),chest @ rot(Y,sign*((-1.7 if loaded else .4)+shoulder_roll)) @ rot(Z,sign*3*swing))
            up = rot(X,shoulder) @ base
            low = rot(X,shoulder-elbow) @ base
            if walk:
                carry=rot(Z,6*math.cos(ph-.27)) @ rot(Y,-2.5*math.sin(ph-.30))
                up,low=carry@up,carry@low
            put(part('upper_arm'),up)
            put(part('forearm'),low)
            hand=low @ rot(Z,-sign*8)
            if walk:
                release=max(0,math.cos((h-1.1)*math.pi/4))**3
                hand=rot(X,(4 if loaded else 6.5)*math.sin(h*math.pi/4-(.34 if loaded else .68))) @ hand @ rot(Z,sign*10*release)
            put(part('hand'),hand)
            for digit in ['digit1','digit2','digit3','digit4','thumb']:
                curl=(13 if digit=='thumb' else 28) if walk else (28 if digit=='thumb' else 61)
                if walk:
                    order=['thumb','digit1','digit2','digit3','digit4'].index(digit)
                    curl+=2.2*order+6*math.cos(h*math.pi/4-.68-.09*order)-(12+1.2*order)*release
                finger=orient[part('hand')] @ rot(Y,sign*curl)
                if walk: finger=finger @ rot(Z,sign*(order-2.2)*3.8*release)
                put(part(digit),finger)
    action.use_cyclic = True

s.render.fps = 24
s.frame_start,s.frame_end = 1,32
ad.action = clips['Walk']
s.frame_set(1)
cam = s.camera
cam.location = (-10,-1.9,2.9)
cam.rotation_euler = (V((0,-.16,2.02))-cam.location).to_track_quat('-Z','Y').to_euler()
cam.data.ortho_scale = 5.15
b.context.preferences.filepaths.save_version = 0
b.ops.wm.save_as_mainfile(filepath=str(out/'source/angler-locomotion.blend'),compress=True)

# Only the moving character goes into the runtime asset.
batches = {}
for o in list(s.objects):
    if o.type!='MESH' or o.parent!=a or o.data.shape_keys: continue
    group = o.users_collection[0].name
    if group[:2] in ('01','02','03','04','05','06','07'):
        batches.setdefault(group,[]).append(o)
for group,parts in batches.items():
    b.ops.object.select_all(action='DESELECT')
    for o in parts: o.select_set(True)
    b.context.view_layer.objects.active = parts[0]
    b.ops.object.join()
    parts[0].name = group[5:]
b.ops.object.select_all(action='DESELECT')
for o in s.objects:
    if o==a or (o.type=='MESH' and o.parent==a and not o.users_collection[0].name.startswith('08')):
        o.select_set(True)
for mat in b.data.materials:
    if not mat.use_nodes: continue
    ns = mat.node_tree.nodes
    bs = next((n for n in ns if n.type=='BSDF_PRINCIPLED'),None)
    end = next((n for n in ns if n.type=='OUTPUT_MATERIAL'),None)
    if bs and end: mat.node_tree.links.new(bs.outputs[0],end.inputs['Surface'])
b.ops.export_scene.gltf(filepath=str(out/'export/angler-locomotion.glb'),use_selection=True,
                         export_animation_mode='ACTIONS',export_frame_range=False,
                         export_anim_single_armature=True,export_anim_slide_to_zero=True)
