"""Read-only motion endpoints and residual hood witness audit."""
from pathlib import Path
import sys
sys.dont_write_bytecode=True
A=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(A/'source/rough-pull-shoulder-study'))
from check_shoulder import *
from measure_wrap import surface
from mathutils.geometry import intersect_ray_tri
from bpy_extras.object_utils import world_to_camera_view

COT=LIMB[1]; ARMESH=LIMB[0]; GLOVE=LIMB[2]
CAMS=['Rough | full figure oblique','06 • Gameplay scale','V3 • Gameplay','V3 • Front','V3 • Side']
def pk(d):
    return peak(d) if d else None

def witness(t,u):
    hits=[]
    for v,w in ((t,u),(u,t)):
        for j,p in enumerate(v):
            q=v[(j+1)%3]; d=q-p
            if d.length<1e-9: continue
            s=intersect_ray_tri(*w,d,p,True)
            if s is not None and 0.-1e-6 <= (s-p).dot(d)/d.length <= d.length+1e-6: hits.append(s)
    if len(hits)>=2: hits.append(sum(hits,Vector())/len(hits))
    return hits

def collect(path,with_visibility):
    bpy.ops.wm.open_mainfile(filepath=str(Path(path).resolve()),load_ui=False)
    s=bpy.data.scenes[SCENE]; bpy.context.window.scene=s; rig=s.objects[RIG]; set_frame(s,1)
    seq=[i/32 for i in range(245*32,303*32+1)]; motion={}; stats=defaultdict(dict); closed_flags={}; exact={}
    qpath='pose.bones["digit1.L"].rotation_quaternion'
    bag=pull_bag(rig)
    exact['arm_exterior_records']=[curve_record(fc)[:4]+(outside_curve(fc),) for fc in bag.fcurves if fc.data_path in {ROT[n] for n in CHAIN[1:]}]
    exact['index_exterior_records']=[curve_record(fc)[:4]+(outside_curve(fc),) for fc in bag.fcurves if fc.data_path==qpath]
    exact['clavicle_neutral'] = clavicle_window_is_exact(rig) if with_visibility else None
    dat={}
    around=[n for n in s.objects.keys() if n.startswith(('Hood','Face','Cheek','Jaw'))]
    collision=list(itertools.product(LIMB,around))
    visnames=[ob.name for ob in s.objects if ob.type in ('MESH','CURVE') and not ob.name.startswith(('Rough | shadow','Rough | floor'))]
    for f in seq:
        set_frame(s,f); dg=bpy.context.evaluated_depsgraph_get(); r=rig.evaluated_get(dg); bones=r.pose.bones
        chest=bones['chest'].matrix.to_quaternion()
        m={n:{'head':b.head.copy(),'tail':b.tail.copy(),'rot':b.matrix.to_quaternion(),'local':b.rotation_quaternion.copy(),'loc':b.location.copy()} for n in (*CHAIN,'forearm.R','hand.R') for b in (bones[n],)}
        m['axes']=[chest@Vector(x) for x in ((1,0,0),(0,1,0),(0,0,1))]
        m['rw']=math.degrees(bones['forearm.R'].y_axis.angle(bones['hand.R'].y_axis))
        m['lw']=math.degrees(bones['forearm.L'].y_axis.angle(bones['hand.L'].y_axis))
        m['world']=r.matrix_world.copy()
        motion[f]=m
        if not with_visibility or not 250<=f<=294: continue
        g={}; bv={}; visible={}
        def mesh(n):
            if n not in g:
                g[n]=surface(s.objects[n]);
                if g[n][1]: bv[n]=BVHTree.FromPolygons(*g[n],all_triangles=True)
            return g[n]
        for a,b in collision:
            va,ta=mesh(a); vb,tb=mesh(b); ov=bv[a].overlap(bv[b]); k=key(a,b)
            if not ov: continue
            row={'crossing_pairs':len(ov)}; stats[k][f]=row
            if a!=ARMESH: continue
            vc,tc=mesh(COT); ct=bv[COT]
            if COT not in closed_flags: closed_flags[COT]=closed(tc)
            assert closed_flags[COT], 'parity needs closed cotton'
            # Compact intersection witnesses: triangle-edge intersections plus a segment centroid.
            pts=[p for i,j in ov for p in witness([va[z] for z in ta[i]],[vb[z] for z in tb[j]])]
            ext=[p for p in pts if not inside(p,ct)]
            row.update(witnesses=len(pts),cotton_exterior_witnesses=len(ext))
            if not ext: continue
            row['farthest_exterior_witness_from_cotton_BU']=max(ct.find_nearest(p)[3] for p in ext)
            row['framed_unobscured_witnesses']={}
            # Project orthographic witness and check occlusion vs all renderable rig/scene meshes.
            for n in CAMS:
                cam=s.objects[n].evaluated_get(dg); assert cam.data.type=='ORTHO'
                toward=cam.matrix_world.to_quaternion()@Vector((0,0,1))
                count=0
                for p in ext:
                    proj=world_to_camera_view(s,cam,p)
                    if not(0<=proj.x<=1 and 0<=proj.y<=1 and proj.z>0): continue
                    origin=p+toward*(proj.z-cam.data.clip_start)
                    limit=proj.z-cam.data.clip_start-0.00002
                    if limit<=0: continue
                    if n not in visible:
                        # Joining meshes first normally give the nearest occlusion.
                        first=list(dict.fromkeys([COT,a,b,*visnames]))
                        visible[n]=[x for x in first if not s.objects[x].evaluated_get(dg).hide_render]
                    for x in visible[n]:
                        mesh(x)
                        if x in bv and bv[x].ray_cast(origin,-toward,limit)[0] is not None: break
                    else: count+=1
                row['framed_unobscured_witnesses'][n]=count
    return motion,stats,exact,closed_flags

def calc(r,c):
    metrics=defaultdict(list); Fs=list(c)
    for f in Fs:
        m,n=r[f],c[f]; x,y,z=m['axes'];
        for b in CHAIN:
            m0=m['world']; m1=n['world']
            dh=(m1@n[b]['head'])-(m0@m[b]['head']); dt=(m1@n[b]['tail'])-(m0@m[b]['tail'])
            for k,val in (('delta head BU',dh.length),('delta tail BU',dt.length),('delta head outboard BU', (n[b]['head']-m[b]['head']).dot(x)),('delta tail outboard BU',(n[b]['tail']-m[b]['tail']).dot(x)),('delta world rotation deg',angular(n[b]['rot'],m[b]['rot'])),('delta local rotation deg',angular(n[b]['local'],m[b]['local']))): metrics[b+' '+k].append((f,val))
        for p in ('lw','rw'):
            metrics[p+' bend deg'].append((f,n[p]));
            if 255<=f<=287: metrics[p+' loaded bend deg'].append((f,n[p]))
        # A single-grid-step positional delta on both sides of exact splice anchors.
    steps={}
    for f in [250,294]:
        steps[str(f)]={b:[[(c[g]['world']@c[g][b]['head'] - c[h]['world']@c[h][b]['head']).length for B in (b,)] [0] for g,h in ((f,f-1/32),(f+1/32,f))] for b in CHAIN}
    out={k:pk(v) for k,v in metrics.items()}
    for b in CHAIN:
        for end in ['head','tail']:
            pts=[(f,(c[f]['world']@c[f][b][end])) for f in Fs if 250<=f<=294]; p0=pts[0][1]
            out[b+' '+end+' path f250–294']={'distance_along_samples_BU':sum((q-p).length for (_,p),(_,q) in zip(pts,pts[1:])), 'farthest_from_f250_BU':pk([(f,(p-p0).length) for f,p in pts]),'net_BU':(pts[-1][1]-p0).length}
    return out,steps

if __name__=='__main__':
    out,can,base=sys.argv[sys.argv.index('--')+1:]; r,_,e0,_=collect(base,False); c,rows,e1,flags=collect(can,True)
    peaks,steps=calc(r,c)
    for k in ('arm_exterior_records','index_exterior_records'): e1[k]= (e1[k]==e0[k])
    Path(out).write_text(json.dumps(dict(primary_cameras=CAMS,vis_mesh_closed=flags,exterior_checks=e1,motion=peaks,splice_adjacent_head_steps_BU=steps,residual=rows),ensure_ascii=False,indent=2)+'\n')
