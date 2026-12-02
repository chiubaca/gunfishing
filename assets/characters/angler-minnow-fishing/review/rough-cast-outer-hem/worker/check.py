"""Reopened geometry/scope proof; no asset saves. Output includes failures."""
from collections import defaultdict
from itertools import chain
from pathlib import Path
import gzip
import hashlib
import importlib.util
import json
import math
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
A = HERE.parents[2]
sys.path[:0] = [str(A/p) for p in (
    "source/rough-cast-outer-hem", "review/rough-cast-elbow-isolation/checks",
    "review/rough-cast-elbow-local/validation")]
from build import CONTROL, CONTROL_SHA, CANDIDATE, SL, ARM, MASK, KEY, ACTION, PROFILE, sha
from geometry_isolation import camera, raster, scenegeo
from surface_check import (CU, PAL, EPS, H, W, OBLIQUE, TORSO, geometry, segment, section, sign,
                           norm, selfcross, Geo)
from detail_check import side_orientation
from common import open_scene, set_frame, FRAMES, GATE, SOLES, RIG, action_hash, coordinates, LEFT, RIGHT
from build_rough import OFFSET
import protect
from evaluate import camera as make_camera

spec = importlib.util.spec_from_file_location("outer_render", A/"preview/rough-cast-outer-hem/render.py")
render = importlib.util.module_from_spec(spec)
spec.loader.exec_module(render)

SEP = " × "
FOCUS = {36, 41, 42, 42.625, 43, 46.25, 48, 49.84375, 49.875, 51.65625}
ACTIVE = (PROFILE[0][0], PROFILE[-1][0])
ZONE = set(MASK)
GEO_FRAMES = FRAMES(31, 53, 32)
REPLAY = (42.625, 48, 81, 269.5, 39, 45.75, 43, 42.625, 43, 39, 30.9921875, 31, 49.84375, 51.65625, 42)
HOOD = TORSO["hood_R"]
OUTSIDE = "Rough | ground registration"


def write(path, content):
    if path.suffix == ".gz":
        path.write_bytes(gzip.compress(json.dumps(content, ensure_ascii=False, separators=(",", ":")).encode(), mtime=0))
    else:
        path.write_text(json.dumps(content, ensure_ascii=False, indent=2)+"\n")


def weight(ob, dg):
    d = ob.data.shape_keys
    return d.evaluated_get(dg).key_blocks[KEY].value if d else 0.


def key_coordinates(key):
    return np.array([tuple(v.co) for v in key.data])


def static(s):
    protect.SHAPES = {SL: KEY}
    out = protect.static(s)
    out["protected actions including Cast"] = protect.dh(sorted((a.name, action_hash(a)) for a in bpy.data.actions if a.name != ACTION))
    k = s.objects[SL].data.shape_keys
    if not k:
        return out, {}
    basis, off = k.key_blocks
    ad = k.animation_data
    assert k.use_relative and tuple(k.key_blocks.keys()) == ("Basis", KEY)
    assert off.relative_key == basis and not off.mute and not off.vertex_group
    assert ad.action.name == ACTION and ad.action.users == 1 and not ad.action.use_fake_user
    assert not ad.drivers and not ad.nla_tracks
    bag = ad.action.layers[0].strips[0].channelbag(ad.action_slot)
    fc, = bag.fcurves
    assert fc.data_path == off.path_from_id('value') and fc.extrapolation == "CONSTANT" and not fc.modifiers
    assert [tuple(p.co) for p in fc.keyframe_points] == list(PROFILE)
    assert all(p.interpolation == "BEZIER" and p.co.y == p.handle_left.y == p.handle_right.y for p in fc.keyframe_points)
    rest = np.array([tuple(v.co) for v in s.objects[SL].data.vertices])
    assert np.array_equal(rest, key_coordinates(basis))
    d = key_coordinates(off) - rest
    assert set(np.flatnonzero(np.any(d != 0, axis=1))) == ZONE
    return out, {"local_delta_BU": {i: d[i].tolist() for i in MASK}, "key": KEY, "action": ACTION, "profile": PROFILE}


def pack(v):
    return np.asarray(v, dtype="<f4").tobytes()


def sampled_frame(s, f, limited=False):
    set_frame(s, f)
    dg = bpy.context.evaluated_depsgraph_get()
    h = hashlib.sha256()
    rig = s.objects[RIG].evaluated_get(dg)
    h.update(pack([b.matrix for b in rig.pose.bones]))
    for name in sorted(rig.keys()):
        if isinstance(rig[name], (int,float)):
            h.update(name.encode()+pack([rig[name]]))
    rod = {o.name for o in s.objects[OFFSET].children_recursive} | {
        OFFSET, "Rod | grip socket", "Line | static drop.001"}
    include = LEFT | RIGHT | rod | set(SOLES)
    sl = s.objects[SL]
    value = weight(sl,dg)
    assert 0 <= value <= 1 and (value == 0 or ACTIVE[0] < f < ACTIVE[1])
    if sl.data.shape_keys and PROFILE[1][0] <= f <= PROFILE[2][0]:
        assert value == 1
    coords_hash = ""
    for o in sorted(s.objects,key=lambda p:p.name):
        if limited and o.name not in include:
            continue
        e = o.evaluated_get(dg)
        h.update(o.name.encode()+pack(e.matrix_world)+bytes((e.hide_render,e.hide_viewport)))
        if e.type == "CAMERA":
            h.update(pack([e.data.ortho_scale,e.data.lens,e.data.shift_x,e.data.shift_y,e.data.clip_start,e.data.clip_end]))
        elif e.type in ("MESH","CURVE"):
            v = coordinates(e)
            if o == sl:
                coords_hash = hashlib.sha256(v.tobytes()).hexdigest()
                if value or (not sl.data.shape_keys and ACTIVE[0] < f < ACTIVE[1]):
                    v = np.delete(v, sorted(ZONE),axis=0)
            h.update(v.tobytes())
    return h.hexdigest(), value, coords_hash


def validate_scope(cand):
    sets = dict(Cast_1_8=[(f,False) for f in FRAMES(1,61,8)],
                Cast_f31_f53_full_1_32=[(f,False) for f in GEO_FRAMES],
                Cast_limb_gear_feet_1_128=[(f,True) for f in FRAMES(32,52,128)],
                Release=[(f,False) for f in (30.75,30.9921875,31,31.0078125)],
                Reel=[(f,False) for f in FRAMES(81,225,8)],
                Pull=[(f,False) for f in sorted(set(FRAMES(245,303,8)+FRAMES(*GATE,32)))],
                Reverse_and_direct_jumps=[(f,False) for f in REPLAY])
    buffers, replay = {}, {}
    metas = []
    for path in (CONTROL,cand):
        s = open_scene(path)
        metas.append(static(s))
        buffers[path] = {}
        replay[path] = []
        for k, seq in sets.items():
            print(path.name, k, len(seq), flush=True)
            cache = buffers[path]
            for f, limited in seq:
                if k == "Reverse_and_direct_jumps":
                    c = sampled_frame(s,f,limited)
                    replay[path].append(c)
                elif (f,limited) not in cache:
                    cache[f,limited] = sampled_frame(s,f,limited)
    tests = {}
    for k, seq in sets.items():
        x,y = ((replay[path] if k == "Reverse_and_direct_jumps" else
                [buffers[path][f,limited] for f,limited in seq]) for path in (CONTROL,cand))
        tests[k] = dict(samples=len(seq),
                        mismatch=[f for (f,_),a,b in zip(seq,x,y) if a[0]!=b[0] or (not b[1] and a[2]!=b[2])],
                        exact_compared_digest=protect.dh([v[0] for v in x]))
    statdiff = [k for k,v in metas[0][0].items() if v != metas[1][0][k]]
    shape_repeat = [f for idx,f in enumerate(REPLAY) if REPLAY.index(f)!=idx
                    and replay[cand][idx][1:] != replay[cand][REPLAY.index(f)][1:]]
    ordered_vs_jump = {role:[f for idx,f in enumerate(REPLAY) if (f,False) in buffers[p]
                             and replay[p][idx][0] != buffers[p][f,False][0]]
                       for role,p in (("control",CONTROL),("candidate",cand))}
    return dict(passed=not statdiff and not shape_repeat and not any(t["mismatch"] for t in tests.values()),
                static_differences=statdiff, static_control=metas[0][0], local_shape=metas[1][1], tests=tests,
                candidate_repeat_shape_mismatch=shape_repeat, self_vs_ordered_protected_replay=ordered_vs_jump)


def all_pairs(g):
    # Every visible physical counterpart to R sleeve or skin. This includes
    # wrist, rod, blank and exposed fingers; opposite surfaces still occlude rays.
    return [(ARM,SL), *((a,b) for a in (ARM,SL) for b in sorted(g) if b not in (ARM,SL))]


def intersections(g,pairs):
    out = {}
    for a,b in pairs:
        x,y = g[a],g[b]
        for i,j in x.overlap(y):
            if hit := segment(x,y,i,j):
                ti,tj = tuple(sorted(map(int,x.tris[i]))), tuple(sorted(map(int,y.tris[j])))
                out[a,b,ti,tj] = sorted(tuple(v) for v in hit)
    return out


class Rays:
    """Nearest triangle across the scene, not a sleeve-only matte."""
    def __init__(self,g,cam,c):
        vertices,indices,labels = [],[],[]
        offset = 0
        for n,p in g.items():
            vertices.extend(p.world().tolist())
            indices.extend((p.tris+offset).tolist())
            labels.extend([n]*len(p.tris))
            offset += len(p.world())
        self.tree = BVHTree.FromPolygons(vertices,indices,all_triangles=True)
        self.labels = labels
        self.inv,self.lo,self.hi,self.sz = (c[k] for k in ('inv','lo','hi','psize'))
        self.toward,horizontal,vertical = (c['q']@Vector(v) for v in ((0,0,1),(1,0,0),(0,1,0)))
        self.h,self.v = horizontal,vertical
        self.clip,self.limit = cam.data.clip_start,cam.data.clip_end-cam.data.clip_start

    def nearest(self,p):
        loc = self.inv@p
        z = -loc.z-self.clip
        _,_,i,d = self.tree.ray_cast(p+self.toward*z,-self.toward,self.limit)
        return loc,z,(self.labels[i] if i is not None else None),(d if d is not None else math.inf)

    def exposed(self,p,v,a,b):
        loc,z,n,d = self.nearest(p)
        if n not in (a,b) or d < z-EPS or not (self.lo[0] <= loc.x <= self.hi[0] and self.lo[1] <= loc.y <= self.hi[1]):
            return False
        return {self.nearest(p-v)[2], self.nearest(p+v)[2]} == {a,b}


def raydiff(g, candidate, cam, c, contacts, after):
    control, test = Rays(g,cam,c), Rays(candidate,cam,c)
    changes = defaultdict(lambda:[0.,0.,0.,0.])
    events = []
    for (a,b,ta,tb) in sorted(contacts.keys() | after.keys()):
        key = (a,b,ta,tb)
        # For exact world contact segments both files are sampled at the same points.
        if key in contacts and key in after and contacts[key] == after[key]:
            samples = [(contacts[key],True,True)]
        else:
            samples = [(contacts[key],True,False)] if key in contacts else []
            if key in after:
                samples.append((after[key],False,True))
        for ends, left, right in samples:
            x,y = map(Vector,ends)
            dx,dy = (control.inv.to_3x3() @ (y-x))[:2]
            length = math.hypot(dx,dy) / control.sz
            if length < .0001:
                continue
            d = .10*(control.h*(-dy) + control.v*dx)/length
            count = math.ceil(length/.075); step = length/count
            for i in range(count):
                p=x.lerp(y,(i+.5)/count)
                aa = left and control.exposed(p,d,a,b)
                bb = right and test.exposed(p,d,a,b)
                if aa or bb:
                    row = changes[SEP.join((a,b))]
                    row[0] += step*aa; row[1] += step*bb
                    row[2] += step*(aa and not bb); row[3] += step*(bb and not aa)
                if bb and not aa:
                    loc = control.inv @ p
                    events.append([a,b,ta,tb,(loc.x-control.lo[0])/control.sz,(control.hi[1]-loc.y)/control.sz,step])
    return dict(changes),events


def mesh_checks(g,ref,rest):
    v,t = g.world(),g.tris
    u = ref.world()
    moved = np.flatnonzero(np.any(u != v,axis=1)).tolist()
    n = t[np.isin(t,list(ZONE)).any(1)]
    cap = n[n.min(1)>=84]
    dt0,dt1 = (np.cross((p[n[:,1]]-p[n[:,0]]),(p[n[:,2]]-p[n[:,0]])) for p in (u,v))
    area = norm(dt1)
    ratio = area / norm(dt0)
    dot = np.einsum("ij,ij->i",dt0,dt1) / (norm(dt0)*area)
    walls = n[n.min(1)//12 != n.max(1)//12]
    sd = lambda p: side_orientation(p,walls)*np.sign(side_orientation(rest,walls))
    stretch = {}
    ratio_limbs = np.arange(len(v)).reshape(8,12)
    for kind, aa,bb in (("longitudinal",ratio_limbs[:-1],ratio_limbs[1:]),
                         ("circumferential",ratio_limbs,np.roll(ratio_limbs,-1,axis=1))):
        support = np.isin(aa,list(ZONE)) | np.isin(bb,list(ZONE))
        aa,bb = aa[support],bb[support]
        bind = norm(rest[aa]-rest[bb])
        stretch[kind] = [[float(x.min()),float(x.max())] for x in (norm(u[aa]-u[bb])/bind,norm(v[aa]-v[bb])/bind)]
    return dict(moved=moved, f_world_delta_BU={i:(v-u)[i].tolist() for i in moved},
                max_BU=float(norm(v-u).max()), cap_changed=[sorted(map(int,x)) for x in cap],
                native_triangles_exact=bool(np.array_equal(t,ref.tris)), area_ratio=float(ratio.min()),
                min_double_area=float(area.min()), dot=float(dot.min()),
                min_radial=[float(sd(u).min()),float(sd(v).min())],
                new_inward=int(np.count_nonzero((sd(v)<-.05)&(sd(u)>=-.05))),
                new_self_crossings=sorted(set(selfcross(g))-set(selfcross(ref))),
                strain=stretch)


def validate_geo(cand, compare_frames):
    prior_path = A/"review/rough-cast-elbow-isolation/checks/geometry-left-only.json.gz"
    with gzip.open(prior_path,"rt") as fp:
        prior = json.load(fp)
    assert prior["pins_after"][str(CONTROL.relative_to(A))] == CONTROL_SHA
    s = open_scene(cand)
    s.camera = s.objects[OBLIQUE]
    s.render.resolution_x,s.render.resolution_y,s.render.resolution_percentage = W,H,100
    throwing = make_camera(s,"Review | fixed right",*render.throwing_camera_settings(s))
    rows, defects = {}, defaultdict(list)
    projs = {}
    rest = np.array([tuple(v.co) for v in s.objects[SL].data.vertices])
    for idx,f in enumerate(compare_frames):
        set_frame(s,f)
        dg = bpy.context.evaluated_depsgraph_get()
        w = weight(s.objects[SL],dg)
        old = prior["frames"][str(float(f))]
        ref = geometry(np.array(old["world"][SL],dtype=np.float32),np.array(old["native_tris"][SL]))
        now = Geo(s.objects[SL].evaluated_get(dg))
        if not w and f not in FOCUS:
            # Exact evaluated sleeve geometry plus the separate same-pose full
            # scope digest implies identical contact and occlusion at weight 0.
            if not np.array_equal(ref.world(),now.world()) or not np.array_equal(ref.tris,now.tris):
                defects["off_gate_mesh"].append(f)
            rows[f] = dict(weight=w,matched_by_exact_geometry=True)
            continue
        cam, g = scenegeo(s)
        assert np.array_equal(g[ARM].world(),np.array(old["world"][ARM],np.float32))
        current = g.copy()
        g[SL] = ref
        ps = all_pairs(g)
        before, after = intersections(g,ps), intersections(current,ps)
        refids = {(a,b,tuple(ta),tuple(tb)) for p, recs in old["contact"].items()
                  for a,b in (p.split(SEP),) for ta,tb,_ in recs}
        if refids != set(before):
            defects["reopened_control_support_vs_prior"].append(f)
        changes = sorted(k for k in before.keys() | after.keys() if before.get(k) != after.get(k))
        if changes:
            defects["changed_true_contact_geometry"].append(f)
        contact_verts = set(chain.from_iterable((ta if a==SL else tb) for a,b,ta,tb in before if SL in (a,b)))
        if contact_verts & ZONE and w:
            defects["mask_on_contact_support"].append(f)
        sleeve = mesh_checks(current[SL],ref,rest)
        if (not set(sleeve["moved"]) <= ZONE or not sleeve["native_triangles_exact"] or sleeve["dot"] <= 0
                or sleeve["min_double_area"] < 1e-9 or sleeve["new_inward"] or sleeve["new_self_crossings"]):
            defects["sleeve_scope_or_integrity"].append(f)
        a,cu,pa = (g[n] for n in (ARM,CU,PAL))
        checks = []
        for sl in (ref,current[SL]):
            joins = [(sl,a,sl.world()[-12:].mean(0)),(cu,a,cu.world()[:12].mean(0)),(cu,pa,cu.world()[-12:].mean(0))]
            checks.append(dict(hem=section(a,sl), joins=[[float(sign(y,p)[0]),len(x.overlap(y))] for x,y,p in joins]))
        if any(not x["hem"] or x["hem"][0] <= 0 or x["hem"][1] or any(m>=0 or n<=0 for m,n in x["joins"]) for x in checks):
            defects["containment_or_join"].append(f)
        c = camera(s,cam,current)
        raypairs, added = raydiff(g,current,cam,c,before,after)
        if added:
            defects["additional_glancing_boundary_visibility"].append(f)
        # Independent angular check at the decision poses. Only the gameplay
        # heading is used for the whole-window exposure comparison.
        extra = {}
        if f in FOCUS:
            s.render.resolution_x,s.render.resolution_y = 650,560
            c_right = camera(s,throwing,current)
            frame = np.array(throwing.data.view_frame(scene=s))
            c_right["psize"] = (frame[:,0].max()-frame[:,0].min())/650
            other_pairs, other_added = raydiff(g,current,throwing,c_right,before,after)
            s.render.resolution_x,s.render.resolution_y = W,H
            if other_added:
                defects["additional_throwing_side_boundary_visibility"].append(f)
            extra = {"throwing_side_flank_arc_px_control_candidate_removed_added":other_pairs,
                     "throwing_side_added_ray_samples":other_added}
        # Strict outer-ness: selected radii point away from all adjacent torso
        # landmarks through the exact active envelope.
        u = ref.world().reshape(8,12,3).mean(1)
        landmarks = [g[n].world().mean(0) for n in (HOOD,TORSO["vest_R"],"Shirt • collar binding")]
        exterior = {i: [float(np.dot((ref.world()[i]-u[i//12])/norm(ref.world()[i]-u[i//12]),
                                   (u[i//12]-p)/norm(u[i//12]-p))) for p in landmarks] for i in MASK}
        if w and min(chain.from_iterable(exterior.values())) <= 0:
            defects["not_exterior"].append(f)
        rows[f] = dict(weight=w, mesh=sleeve, exterior_radial_dots_hood_rightVest_collar=exterior,
                       contact_support_vertex_ids=sorted(contact_verts), contacts=len(before),
                       changed_contact_support=changes, containment=checks,
                       visible_flank_arc_px_control_candidate_removed_added=raypairs, added_ray_samples=added, **extra)
        if f in FOCUS:
            projs[f] = dict(control=raster(g,camera(s,cam,g)), candidate=raster(current,c))
        if idx%32==0 or f in FOCUS:
            print("geometry f",f,"defects so far", {k:len(v) for k,v in defects.items()},flush=True)
    return dict(passed=not defects, defects=dict(defects), samples=rows, projections=projs,
                prior_sha=sha(prior_path), resolution=[W,H], flank_step_max_px=.075,
                flank_offset_px=.10, center_epsilon_BU=EPS, active=ACTIVE)


if __name__ == "__main__":
    mode,dst,pin,*args = sys.argv[sys.argv.index("--")+1:]
    cand = Path(args[0]).resolve() if args else CANDIDATE
    assert sha(cand) == pin and sha(CONTROL) == CONTROL_SHA
    out = validate_scope(cand) if mode=="scope" else validate_geo(cand, sorted(FOCUS) if mode=="spot" else GEO_FRAMES)
    out["inputs_sha256"] = dict(control=CONTROL_SHA, candidate=pin)
    out["blender"] = bpy.app.version_string
    assert sha(cand) == pin and sha(CONTROL) == CONTROL_SHA
    write(Path(dst),out)
    print(mode, "pass:",out["passed"],flush=True)
    if not out["passed"]:
        raise SystemExit(2)
