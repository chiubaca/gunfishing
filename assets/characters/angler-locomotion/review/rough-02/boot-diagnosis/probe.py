"""Same-side leg/boot diagnostic, not an exporter. Run with Blender 4.5 and --python-exit-code 1."""
from collections import Counter
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree
import numpy as np

HERE = Path(__file__).resolve().parent
REVIEW = HERE.parents[1]
ASSET = REVIEW.parent
ROUGH = REVIEW/"rough-01"
GAME = ROUGH/"gameplay"
sys.dont_write_bytecode = True
sys.path.insert(0,str(ROUGH/"geometry"))
from audit import Export, Shape, Z_UP, side

SCENE = ASSET/"source/angler-locomotion.blend"
ROUGH_SCENE = ROUGH/"candidate/angler-locomotion-rough.blend"
GLBS = {"baseline": ASSET/"export/angler-locomotion.glb",
        "candidate": ROUGH/"candidate/angler-locomotion-rough.glb"}
HASH = {"baseline":"b67b996f6a18d73d8883829774390d72976a87bda9c596535cc468ce8d0874d4",
        "candidate":"9485979dc7ff4356b282561756d71e045f4bf55fa4a78fa3861788c9980c083b"}
W,H = 1440,900
THRESHOLD = .003
WEIGHTS = ((1/3,1/3,1/3),(.70,.15,.15),(.15,.70,.15),(.15,.15,.70))
REGIONS = ((0,"Idle"),(193,"Walk start"),(213,"Walk"),(313,"Walk to Run"),
           (333,"Run"),(433,"Run to Walk"),(453,"Walk"),(523,"Walk stop"),
           (543,"Idle"),(583,"Run start"),(603,"Run"),(673,"Sprint entry"),
           (693,"Sprint"),(747,"Sprint recovery"),(767,"Run"),(838,"Run stop"),
           (858,"Idle"),(1081,"Walk start"),(1101,"Idle"))
EXAMPLES = (
    (316,"R","sock","upper","t0316-r-sock-upper","t0316 · Walk → Run · R swing sock through its own upper"),
    (608,"R","roll","collar","t0608-r-roll-collar","t0608 · Run f3.90 · R swing trouser roll through boot cuff"),
)


def region(tick):
    return next(n for t,n in reversed(REGIONS) if t<=tick)


def quaternion(v):
    return Quaternion((v[3],v[0],v[1],v[2])).normalized()


class Poses(Export):
    """Use indexed parts from the accepted GLB and actual Three.js replay matrices."""
    def __init__(self, base, variant, path):
        self.__dict__.update(base.__dict__)
        self.index={self.nodes[i]["name"]: k for k,i in enumerate(self.joints)}
        node=os.environ.get("NODE",shutil.which("node") or str(Path.home()/".nvm/versions/node/v22.21.1/bin/node"))
        poses = subprocess.check_output([node,str(HERE/"replay-pose.mjs"),str(path),str(GAME/f"{variant}-samples.jsonl")])
        self.poses=np.frombuffer(poses,dtype=np.float64).reshape(-1,len(self.index),4,4).transpose(0,1,3,2)

    def pose(self,row):
        return self.poses[row["tick"]]

    def deform(self,mat,names):
        return {n: np.einsum("vk,vkij,vj->vi",w,mat[j],p)[:,:3] for n in names for p,j,w in (self.data[n],)}


class Boot:
    def __init__(self,objects,limb,topo):
        self.side=limb
        self.body = {part: next(o.name for o in objects if o.name.startswith(prefix) and side(o)==limb)
                     for part,prefix in (("skin","Leg •"),("sock","Sock •"),("roll","Turned cream cuff"))}
        self.boot = {k:next(o.name for o in objects if o.name.startswith(prefix) and side(o)==limb)
                     for k,prefix in (("collar","Boot Cuff"),("upper","Boot upper"),("sole","Sole"))}
        self.trim=[o.name for o in objects if side(o)==limb and o.name.startswith(("Boot •","Boot collar"))]
        self.core={}
        self.tris={}
        for k,n in self.boot.items():
            o=bpy.data.objects[n]
            xyz=[o.matrix_world@v.co for v in o.data.vertices]
            self.tris[k]=xyz,topo[n][0],[t.polygon_index for t in o.data.loop_triangles]
            self.core[k]=Shape(xyz,*topo[n])
        self.sign=1 if limb=="L" else -1
        # The cuff is capped; classify hits on side wall only, excluding its top/bottom caps.
        self.wall={t for t,p in enumerate(self.tris["collar"][2]) if len(bpy.data.objects[self.boot["collar"]].data.polygons[p].vertices)==4}
        self.sampler={k:np.array(topo[n][0]) for k,n in self.body.items()}

    def candidates(self,points,mat):
        """Find visible-able tissue beyond the side of the boot, not cap/normal insertion."""
        inverse=np.linalg.inv(mat)
        result=[]
        for part,tris in self.sampler.items():
            obj=self.body[part]
            v=points[obj]
            local=(np.c_[v,np.ones(len(v))]@inverse.T)[:,:3]
            local_tri=local[tris]
            mask=(np.min(local_tri[:,:,2],axis=1)<.739)&(np.max(local_tri[:,:,2],axis=1)>.18)
            selected=local_tri[mask]
            area = np.linalg.norm(np.cross(selected[:,1]-selected[:,0],selected[:,2]-selected[:,0]),axis=1)/2
            ids=np.flatnonzero(mask)
            for weights in WEIGHTS:
                pnts=np.einsum("niw,i->nw",selected,weights)
                for index in np.flatnonzero((pnts[:,2]<.733)&(pnts[:,2]>.25)):
                    p=Vector(pnts[index])
                    witness=self.side_exit(p)
                    if witness is None:
                        continue
                    k,disp,depth,hit=witness
                    ip = np.asarray(weights) @ v[tris[ids[index]]]
                    result.append({"part":part,"part_name":obj,"boot":k,"side":self.side,"depth_below_cap":depth,
                                   "outside_by":disp,"boot_xyz":list(p),"pos":ip.tolist(),
                                   "area_share":float(area[index])/len(WEIGHTS),
                                   "wall_hit":list(hit), "tri":int(ids[index])})
        return result

    def side_exit(self,p):
        if self.core["collar"].contains(p) or self.core["upper"].contains(p) or self.core["sole"].contains(p):
            return None
        collar=self.core["collar"].bvh
        z=float(p.z)
        if .441<z<.729:
            center=Vector((self.sign*.43,.13,z))
            vec=p-center
            if vec.length < THRESHOLD:
                return None
            hit,_,idx,dist=collar.ray_cast(center,vec)
            if hit is not None and idx in self.wall and vec.length-dist>THRESHOLD:
                # Compare at the angular sector where the tissue exits the wall,
                # not an average height or minimum height on the tilted rim.
                xy=hit+(center-hit)*.0001
                top=collar.ray_cast(Vector((xy.x,xy.y,1)),Vector((0,0,-1)))[0]
                if top is not None and top.z-z>THRESHOLD:
                    return "collar",vec.length-dist,top.z-z,hit
        if .25<z<.64:
            center=Vector((self.sign*.435,.145,z))
            if self.core["upper"].contains(center):
                vec=p-center
                if vec.length>THRESHOLD:
                    hit,n,_,dist=self.core["upper"].bvh.ray_cast(center,vec)
                    if hit is not None and vec.length-dist>THRESHOLD:
                        return "upper",vec.length-dist,None,hit
        return None


def camera(row):
    yaw=float(row["yaw"])
    transform=Matrix.Translation(Vector(row["root"])) @ Matrix.Rotation(yaw,4,"Y")
    cam=Matrix.LocRotScale(Vector(row["camera"]["xyz"]),quaternion(row["camera"]["q"]),None)
    model_from_world=Z_UP @ transform.inverted()
    return model_from_world@cam, transform, cam


def project(p,inv):
    pp=inv@Vector(p)
    if pp.z>=0:
        return None
    return W*.5+pp.x/-pp.z*H*.5, H*.5-pp.y/-pp.z*H*.5


def visible(row,points,topo,examples):
    if not examples:
        return []
    pp=[]
    tris=[]
    ids=[]
    for name,vs in points.items():
        offset=len(pp)
        pp.extend(vs)
        tris.extend(tuple(v+offset for v in t) for t in topo[name][0])
        ids.extend([name]*len(topo[name][0]))
    geom=BVHTree.FromPolygons(pp,tris,all_triangles=True)
    c,_,_=camera(row)
    c_inv=c.inverted()
    gain=1/math.tan(math.radians(row["camera"]["fov"])/2)
    c_inv=Matrix.Diagonal((gain,gain,1,1))@c_inv
    origin=c.translation
    keep=[]
    local_boot={}
    for r in examples:
        v=Vector(r["pos"])
        direction=v-origin
        h,n,i,d = geom.ray_cast(origin,direction)
        if h is None or ids[i]!=r["part_name"] or abs(d-direction.length)>.00015:
            continue
        px=project(v,c_inv)
        if px is None or not (0<=px[0]<W and 0<=px[1]<H):
            continue
        # Projected pixel area proxy for ranking (quadrature, not mask readback).
        cos=max(0.,-n.dot(direction.normalized()))
        scale=(H*.5*gain)/-(c.inverted()@v).z
        if cos<=0:
            continue
        n = ("Boot Cuff " if r["boot"]=="collar" else "Boot upper • panelled last ")+"."+r["side"]
        if n not in local_boot:
            local_boot[n]=BVHTree.FromPolygons(points[n],topo[n][0],all_triangles=True)
        _,_,_,d_boot=local_boot[n].ray_cast(origin,direction)
        behind = None if d_boot is None else d_boot-d
        r.update(pixels=r["area_share"]*cos*scale**2,px=list(px),boot_behind=behind)
        keep.append(r)
    return keep


def setup():
    for v,p in GLBS.items():
        assert hashlib.sha256(p.read_bytes()).hexdigest()==HASH[v]
    def load(path):
        bpy.ops.wm.open_mainfile(filepath=str(path))
        scene=bpy.context.scene
        a=bpy.data.objects["Angler | skeleton"]
        obs=[o for o in scene.objects if o.parent==a and o.type=="MESH" and o.users_collection[0].name[:2] in ("06","07")]
        return scene,obs
    def construction(obs):
        return {o.name:([tuple(v.co) for v in o.data.vertices],[tuple(p.vertices) for p in o.data.polygons],
                       [g.name for g in o.vertex_groups],
                       [tuple((g.group,g.weight) for g in v.groups) for v in o.data.vertices]) for o in obs}
    assert hashlib.sha256(SCENE.read_bytes()).hexdigest()=="6404d911520c75e918bf673fb210b412ee2cf46d9618d045d67979e87c90c1fd"
    assert hashlib.sha256(ROUGH_SCENE.read_bytes()).hexdigest()=="d8b68782c43014a8b7ff5b6e6676303b5613b5b450fdc87fa49c43cda4cf4421"
    source_parts=construction(load(SCENE)[1])
    scene,objs=load(ROUGH_SCENE)
    assert construction(objs)==source_parts
    topo={}
    for o in objs:
        o.data.calc_loop_triangles()
        topo[o.name]=([tuple(t.vertices) for t in o.data.loop_triangles],
                     set(Counter(k for p in o.data.polygons for k in p.edge_keys).values())=={2})
    runtime = Export(objs)
    sampler={label:Poses(runtime,label,p) for label,p in GLBS.items()}
    anatomy={s:Boot(objs,s,topo) for s in "LR"}
    return scene,sampler,anatomy,topo


def sample(v, a, topo, row, only=None):
    mat=v.pose(row)
    pts=v.deform(mat,topo)
    witnesses=[]
    minz,probe_z={},{}
    shin_foot_deg={}
    for s,b in a.items():
        idx=v.index["foot."+s]
        shin=v.index["shin."+s]
        boot_to_model=mat[idx]@np.array(Z_UP.inverted())
        minz[s]=float(np.min(pts[b.boot["sole"]][:,2]))
        probe_z[s]=min(float(np.min(pts[n][mask,2])) for n in (*b.boot.values(),*b.trim)
                       if np.any(mask:=v.data[n][0][:,1]<=.18))
        delta=Matrix(mat[shin]).to_quaternion().rotation_difference(Matrix(mat[idx]).to_quaternion()).angle
        shin_foot_deg[s]=math.degrees(min(delta,math.tau-delta))
        if only is not None and s!=only:
            continue
        witnesses.extend(b.candidates(pts,boot_to_model))
    vis=visible(row,pts,topo,witnesses)
    return vis,witnesses,minz,shin_foot_deg,pts,probe_z


def scan(sampler, anatomy, topo):
    results={}
    for variant,v in sampler.items():
        by={}
        errs=[]
        for line in (GAME/f"{variant}-samples.jsonl").read_text().splitlines():
            row=json.loads(line)
            if row["model"]!="locomotion":
                continue
            t=row["tick"]
            vis,exterior,z,angle,pts,probe_z=sample(v,anatomy,topo,row)
            pin = strict_witnesses(vis,anatomy,pts,topo)
            errs.extend((abs(probe_z[s]-row["feet"][s]["low"][1]),t,s) for s in "LR")
            for s in "LR":
                groups={}
                for tag in ("skin","sock","roll"):
                    visible_p=[p for p in vis if p["side"]==s and p["part"]==tag]
                    out=[p for p in exterior if p["side"]==s and p["part"]==tag]
                    area=sum(p["pixels"] for p in visible_p)
                    if out:
                        extent=max((o["outside_by"] for o in out),default=0.)
                        top=max(visible_p,key=lambda o: (o["boot_behind"] is not None and o["boot_behind"]>0,o["pixels"]),default=None)
                        groups[tag]={"px_area_proxy":area,"extent":extent,"visible_samples":len(visible_p),
                                     "first_surface":top,
                                     "exterior_wall_witness":choose_witness(
                                         [x for x in pin if x["side"]==s and x["part"]==tag])}
                if groups:
                    by[f"{t}:{s}"]={"region":region(t),"pose":{k:row[k] for k in ("movingWeight","weights","clipTimes","rest")},
                                    "shin_foot_deg":angle[s],"sole_min_z":z[s],"parts":groups}
        err=max(errs)
        assert err[0]<.00003, ("Pose reconstruction sole error",variant,err)
        results[variant]={"max_sole_min_delta":err,"poses":by}
        print(variant,"max sole min delta",err,"pose/foot entries",len(by),flush=True)
    return results


def wall_crossings(b, part, shell, pts, topo):
    p=Shape(pts[b.body[part]],*topo[b.body[part]])
    q=Shape(pts[b.boot[shell]],*topo[b.boot[shell]])
    pair=p.bvh.overlap(q.bvh)
    return [(i,j) for i,j in pair if shell!="collar" or j in b.wall]


def bind_control(anatomy,topo):
    pts={n:np.array([o.matrix_world@v.co for v in o.data.vertices])
         for n in topo for o in [bpy.data.objects[n]]}
    out={}
    for s,b in anatomy.items():
        out[s]={}
        for part,n in b.body.items():
            p=Shape(pts[n],*topo[n])
            for shell in ("collar","upper"):
                q=Shape(pts[b.boot[shell]],*topo[b.boot[shell]])
                out[s][part+"/"+shell]={"any_triangle_crossings":len(p.bvh.overlap(q.bvh)),
                                         "outer_wall_crossings":len(wall_crossings(b,part,shell,pts,topo))}
        assert not b.candidates(pts,np.eye(4)),("Unexpected exposed tissue in bind",s)
    return out


def choose_witness(rows, names=None):
    """Prefer depth-proven over silhouette-only samples and retain game screen position."""
    return max((p for p in rows if names is None or p["part"] in names),
               key=lambda p: (p["boot_behind"] is not None and p["boot_behind"]>0,p["pixels"]),default=None)


def strict_witnesses(vis,anatomy,pts,topo):
    """Require the marked tissue triangle itself to cross the boot and be seen outside it.

    The broad radial scan is a ranking aid. A foreground knee well away from the boot can
    be below the tilted rim in boot space and project over the boot, but is not a witness.
    """
    hits={}
    strict=[]
    for w in vis:
        s, part, shell=(w[n] for n in ("side","part","boot"))
        key=s,part,shell
        behind=w["boot_behind"]
        if w["outside_by"]>.13 or behind is None or behind<=.001 or behind>.18:
            continue
        if key not in hits:
            hits[key]={i for i,_ in wall_crossings(anatomy[s],part,shell,pts,topo)}
        if w["tri"] in hits[key]:
            strict.append(w)
    return strict


def small_knee_sweep(v, row, b, topo, witness):
    """In-memory pole-only sensitivity — no ankle, foot orientation or sole edits."""
    bone = bpy.data.objects["Angler | skeleton"].data.bones
    s=b.side
    thigh,shin,foot=[n+"."+s for n in ("thigh","shin","foot")]
    xyz = v.pose(row)
    to_gltf=np.array(Z_UP.inverted())
    def head(n):
        return Vector((xyz[v.index[n]]@to_gltf@np.array([*bone[n].head_local,1.]))[:3])
    h,k,a=[head(n) for n in (thigh,shin,foot)]
    direction=(a-h).normalized()
    names=set(topo)
    results=[]
    for deg in (0,-12,12):
        theta=math.radians(deg)
        kk=h+Quaternion(direction,theta)@(k-h)
        modified=xyz.copy()
        for n,p0,p1,b0,b1 in ((thigh,h,h,k-h,kk-h),(shin,k,kk,a-k,a-kk)):
            q=b0.rotation_difference(b1)
            t=Matrix.Translation(p1)@q.to_matrix().to_4x4()@Matrix.Translation(-p0)
            modified[v.index[n]]=np.array(t)@xyz[v.index[n]]
        deform = v.deform(modified,names)
        original = v.deform(xyz,[b.boot["sole"]])[b.boot["sole"]]
        assert np.array_equal(deform[b.boot["sole"]],original)
        raw = b.candidates(deform,modified[v.index[foot]]@to_gltf)
        rd=visible(row,deform,topo,raw)
        test=lambda p: p["part"]==witness["part"] and p["boot"]==witness["boot"]
        confirmed=strict_witnesses(rd,{b.side:b},deform,topo)
        results.append({"pole_deg":deg,"knee_shift":(k-kk).length,"sole_max_shift":0,
                        "confirmed_patch_proxy":sum(p["pixels"] for p in confirmed if test(p)),
                        "visible_patch_proxy":sum(p["pixels"] for p in rd if test(p)),
                        "max_wall_excess":max((p["outside_by"] for p in raw if test(p)),default=0.),
                        "walls_crossed":len(wall_crossings(b,witness["part"],witness["boot"],deform,topo))})
    return results


def evidence(scene,sampler,anatomy,topo):
    video = os.environ.get("FFMPEG",shutil.which("ffmpeg") or "/usr/lib/jellyfin-ffmpeg/ffmpeg")
    rows={label:{r["tick"]:r for r in map(json.loads,(GAME/f"{label}-samples.jsonl").read_text().splitlines())}
          for label in sampler}
    for o in scene.objects:
        if o.type=="MESH":
            o.hide_render=o.name not in topo
    mat=bpy.data.materials["Character • illustrated colour"]
    ns,ls=mat.node_tree.nodes,mat.node_tree.links
    e=ns.new("ShaderNodeEmission")
    ls.new(next(n for n in ns if n.type=="TEX_IMAGE").outputs["Color"],e.inputs["Color"])
    ls.new(e.outputs[0],next(n for n in ns if n.type=="OUTPUT_MATERIAL").inputs["Surface"])
    scene.render.engine="BLENDER_EEVEE_NEXT"
    scene.eevee.taa_render_samples=16
    scene.render.use_freestyle=False
    scene.render.resolution_x,scene.render.resolution_y,scene.render.resolution_percentage=540,380,100
    scene.view_settings.view_transform="Standard"
    scene.render.image_settings.file_format="PNG"
    scene.world.use_nodes=True
    scene.world.node_tree.nodes.get("Background").inputs["Color"].default_value=(.20,.29,.36,1)
    cam=scene.camera
    cam.data.type="ORTHO"
    cam.data.ortho_scale=1.48

    output={"bind_control":bind_control(anatomy,topo)}
    with tempfile.TemporaryDirectory(prefix="boot-diagnosis-",dir="/tmp/opencode") as tmp:
        for tick,limb,tissue,shell,name,title in EXAMPLES:
            all={}
            b=anatomy[limb]
            for label,v in sampler.items():
                r=rows[label][tick]
                vis,exterior,z,angle,pts,_=sample(v,anatomy,topo,r,limb)
                strict=strict_witnesses(vis,anatomy,pts,topo)
                witness=choose_witness([p for p in strict if p["part"]==tissue and p["boot"]==shell])
                all[label]=(r,pts,witness,z,angle,exterior)
            rough = all["candidate"][2]
            assert rough is not None,(tick,limb)
            aim=Vector(rough["pos"])+Vector((0,0,.02))
            axis=Vector(camera(rows["candidate"][tick])[0].translation-aim)
            axis.z=0
            axis=axis.normalized()
            axis.z=.24
            # Hold identical lower diagnostic camera for both replay representations.
            cam.location=aim+axis*9
            cam.rotation_euler=(aim-cam.location).to_track_quat("-Z","Y").to_euler()
            manifest=[]
            tex=[]
            for label,(row,pts,w,z,angle,raw) in all.items():
                p=Path(tmp)
                grab=p/f"{name}-{label}-game.png"
                assert tick%2==0, "Odd ticks have no filmed frame"
                subprocess.run([video,"-hide_banner","-loglevel","error","-y","-threads","2","-i",str(GAME/f"{label}.webm"),
                                "-vf",f"select=eq(n\\,{tick//2})","-frames:v","1","-threads","1",str(grab)],check=True)
                for part,verts in pts.items():
                    o=bpy.data.objects[part]
                    inv=o.matrix_world.inverted()
                    for v,xyz in zip(o.data.vertices,verts):
                        v.co=inv@Vector(xyz)
                    o.data.update()
                    for mod in o.modifiers:
                        mod.show_render=mod.show_viewport=False
                bpy.context.view_layer.update()
                out=p/f"{name}-{label}-detail.png"
                scene.render.filepath=str(out)
                bpy.ops.render.render(write_still=True)
                diag=None
                wall=[] if w is None else wall_crossings(b,w["part"],w["boot"],pts,topo)
                if w is not None:
                    p0=world_to_camera_view(scene,cam,Vector(w["pos"]))
                    diag=(p0.x*540,(1-p0.y)*380)
                manifest.append({"variant":label,"game":str(grab),"detail":str(out),"crop":rough["px"],
                                 "px":None if w is None else w["px"],"diag":diag})
                tex.append((label,{"pose":{k:row[k] for k in ("tick","keys","clipTimes","movingWeight","weights","rest")},
                                  "side":limb,"sole_z":z,"shin_relative_foot_deg":angle[limb],"witness":w,
                                  "wall_crossing_count_for_witness_part":len(wall),
                                  "witness_triangle_hits_wall":None if w is None else any(i==w["tri"] for i,j in wall),
                                  "exterior_probe_samples":len(raw)}))
            output[name]={"comparison":dict(tex),"knee_sensitivity":small_knee_sweep(
                sampler["candidate"],rows["candidate"][tick],b,topo,rough)}
            output[name]["max_ab_vertex_delta"]={
                n:float(np.linalg.norm(all["candidate"][1][n]-all["baseline"][1][n],axis=1).max())
                for n in (b.body[tissue],b.boot[shell])}
            payload=json.dumps([str(HERE/(name+".jpg")),title,manifest])
            subprocess.run(["python3","-c",SHEET,payload],check=True)
    (HERE/"evidence.json").write_text(json.dumps(output,indent=2)+"\n")


SHEET = r"""
from PIL import Image,ImageDraw,ImageFont
import json,sys
out,title,rows=json.loads(sys.argv[1])
sheet=Image.new('RGB',(902,56+2*423+44),'#1a2731')
d=ImageDraw.Draw(sheet)
font=lambda n,b=False: ImageFont.truetype('DejaVuSans-Bold.ttf' if b else 'DejaVuSans.ttf',n)
d.text((14,14),title,font=font(21,True),fill='#fae9bf')
def mark(x,y,color):
    # Cross-hair leaves the actual patch pixels observable.
    for i,j in ((-1,0),(1,0),(0,-1),(0,1)):
        d.line((x+i*5,y+j*5,x+i*11,y+j*11),fill='#281a31',width=4)
        d.line((x+i*5,y+j*5,x+i*11,y+j*11),fill=color,width=2)
for i,r in enumerate(rows):
    y=56+423*i
    title='Baseline' if r['variant']=='baseline' else 'Rough 01'
    d.text((13,y),f"{title}  |  Gameplay crop at 1:1",font=font(16,True),fill='#f3e4c4')
    d.text((371,y),"Same tick  |  Lower side detail",font=font(16,True),fill='#f3e4c4')
    x0=round(r['crop'][0])-180; y0=round(r['crop'][1])-295
    sheet.paste(Image.open(r['game']).convert('RGB').crop((x0,y0,x0+356,y0+380)),(0,y+27))
    sheet.paste(Image.open(r['detail']).convert('RGB'),(362,y+27))
    if r['px'] is not None:
        x,z=r['px']; mark(x-x0,z-y0+y+27,'#52ffff')
        x,z=r['diag']; mark(x+362,z+y+27,'#52ffff')
d.text((15,sheet.height-33),"Cyan reticle = visible cloth beyond the same boot wall (not insertion through the top).",
       font=font(15),fill='#deecee')
sheet.save(out,quality=94,subsampling=0)
"""


def main():
    scene,sampler,anatomy,topo=setup()
    if "--stills-only" not in sys.argv:
        result=scan(sampler,anatomy,topo)
        # Full scan is deterministic but only the small summary and exact evidence ticks need be retained.
        (HERE/"scan.json.gz").write_bytes(gzip.compress(json.dumps(result,separators=(",",":")).encode(),mtime=0))
    if "--stills" in sys.argv or "--stills-only" in sys.argv:
        evidence(scene,sampler,anatomy,topo)


if __name__=="__main__":
    main()
