"""Verify the two saved Blender files before staging the clay evidence."""
from collections import Counter
import importlib.util
import json
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import build
from build import BASE, GLB, OUT, LOCK, SOLE, digest, open_blend, envelope

# The protected-scene and animation snapshots are already defined by
# Design 01. Load that read-only module with its own local dependencies.
sys.modules.pop("build")
OLD = HERE.parent / "blockout"
sys.path.insert(0,str(OLD))
spec = importlib.util.spec_from_file_location("design01_check", OLD / "check.py")
old = importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)
from review import EXTRA, pose
sys.modules["build"] = build

SOLES = [SOLE+s for s in "RL"]
SCHEDULE = [(a,1+k/4) for a,n in (("Walk",32),("Run",16),("Sprint",12))
            for k in range(4*n+1)]
FIT = {(a,float(f)):s for a,f,s in EXTRA}
STRESS = dict(FIT)
for action,frame in (("Run",3),("Run",4),("Sprint",4)):
    for side in "RL":
        shift = 0 if side=="R" else (8 if action=="Run" else 6)
        STRESS.update({(action,frame+shift+d):side for d in (-.25,0.,.25)})
WARDROBE = ("Leg • knee flex rings", "Leg • knee flex rings.001",
            "Sock • short cream rib", "Sock • short cream rib.001",
            "Turned cream cuff", "Turned cream cuff.001",
            "Denim • joined seat and inseam")
LABELS = ("nonsole objects", "nonsole meshes including upper and hardware with weights and UVs",
          "armatures", "action definitions and keys", "materials", "packed images",
          "sockets", "scene")
EPS = 2e-6


def points(o):
    return np.array([tuple(o.matrix_world @ v.co) for v in o.data.vertices])


def solid_mesh(o):
    o.data.calc_loop_triangles()
    return points(o), np.array([tuple(t.vertices) for t in o.data.loop_triangles])


def tree(x, t):
    return BVHTree.FromPolygons(x.tolist(),t.tolist(),all_triangles=True)


def topo(o, candidate):
    d = o.data
    d.calc_loop_triangles()
    bm = bmesh.new()
    bm.from_mesh(d)
    freq = Counter(len(e.link_faces) for e in bm.edges)
    assert set(freq)=={2} and all(e.is_contiguous for e in bm.edges),o.name
    assert all(v.is_manifold for v in bm.verts),o.name
    volume = bm.calc_volume(signed=True)
    verts, todo = set(bm.verts), [next(iter(bm.verts))]
    while todo:
        v = todo.pop()
        if v in verts:
            verts.remove(v)
            todo.extend(e.other_vert(v) for e in v.link_edges)
    euler = len(bm.verts)-len(bm.edges)+len(bm.faces)
    min_edge = min(e.calc_length() for e in bm.edges)
    bm.free()
    g = o.vertex_groups[f"foot.{o.name[-1]}"].index
    assert all(len(v.groups) == 1 and v.groups[0].group == g and v.groups[0].weight == 1.
               for v in d.vertices),o.name
    x,t = solid_mesh(o)
    areas = np.array([t.area for t in d.loop_triangles])
    if candidate:
        assert not verts and euler==2 and volume>0,o.name
        assert min(areas)>1e-9 and min_edge>1e-5,(o.name,min(areas),min_edge)
        b = tree(x,t)
        others = [(a,c) for a,c in b.overlap(b) if a<c and not (set(t[a]) & set(t[c]))]
        assert not others,(o.name,"non-adjoining self intersections",others[:8])
    on_floor = (np.abs(x[t,2]-.004)<EPS).all(1)
    centers = x[t].mean(1)
    indices = set(np.flatnonzero(on_floor))
    edges = {}
    for i in indices:
        for j,k in zip(t[i],np.roll(t[i],-1)):
            edges.setdefault(tuple(sorted((j,k))),[]).append(i)
    adj = {i:set() for i in indices}
    for faces in edges.values():
        for i in faces:
            adj[i].update(faces)
    pads = {"forefoot":[],"heel":[]}
    while indices:
        todo,component=[min(indices)],[]
        while todo:
            i=todo.pop()
            if i in indices:
                indices.remove(i)
                component.append(i)
                todo.extend(adj[i])
        v = centers[component].mean(0)
        pads["heel" if v[1]>.08 else "forefoot"].append(round(float(sum(areas[component])),8))
    if candidate:
        assert len(pads["forefoot"])==10 and len(pads["heel"])==6,(o.name,pads)
        assert min(pads["forefoot"]+pads["heel"]) > .002, (o.name,pads)
    return {"vertices":len(x),"triangles":len(t),"edges":sum(freq.values()),
            "euler":euler,"min_triangle_area":float(min(areas)),"min_edge":min_edge,
            "signed_volume":volume,"all_vertices_rigid_foot_weight":True,
            "floor_components_area":pads, "total_floor_area":float(sum(areas[on_floor]))}


def bound_and_cut_probes(o, old_mesh=None):
    """Measure occupied bounds, deep bed and outlets, and remaining lip over the toe skirt."""
    side = o.name[-1]
    sign = 1 if side=="L" else -1
    x,t = solid_mesh(o)
    b = tree(x,t)
    samples = {"toe_center_pad":(.567,-.555),"toe_mouth_inner":(.470,-.573),
               "forefoot_central_pad":(.511,-.392),"forefoot_central_channel":(.520,-.322),
               "arch_inside_edge":(.263,.070),"arch_core":(.54,.070),
               "arch_outside_edge":(.808,.070),"heel_central_pad":(.520,.207),
               "heel_center_outlet":(.492,.465),"rear_outer_pad":(.659,.465)}
    depths = {}
    for key,(sx,sy) in samples.items():
        hit, *_ = b.ray_cast(Vector((sign*sx,sy,-.05)), Vector((0,0,1)))
        assert hit is not None,key
        depths[key] = hit.z
    topline = {}
    for k,sx,sy in (("toe",.58,-.51),("forefoot_shoulder",.83,-.265),("heel",.50,.38)):
        hit, *_ = b.ray_cast(Vector((sign*sx,sy,.27)), Vector((0,0,-1)))
        assert hit is not None
        topline[k] = hit.z
    if old_mesh:
        e = envelope(old_mesh)
        e.calc_loop_triangles()
        z = np.array([tuple(v.co) for v in e.vertices])
        bt = tree(z,np.array([tuple(t.vertices) for t in e.loop_triangles]))
        # Test vertex, edge midpoint and triangle-centroid samples against
        # the inherited convex-in-section former (rather than the old slots).
        probes = np.concatenate((x,x[t].mean(1),(x[t]+x[np.roll(t,1,axis=1)]).reshape(-1,3)/2))
        max_oob = 0.
        ray = Vector((.371,.521,.769)).normalized()
        for q in probes:
            hit,n,_,dist = bt.find_nearest(q)
            _,crossing_n, *_ = bt.ray_cast(q,ray)
            if crossing_n is None or crossing_n.dot(ray)<0:
                max_oob = max(max_oob,dist)
        bpy.data.meshes.remove(e)
        # The inherited bevel quads are not exactly planar. CDT and Boolean
        # re-diagonalization there can differ below 0.0001 Blender units.
        # The outer bounds are checked separately to 2e-6.
        assert max_oob<.0001,(side,max_oob)
        for k,z in depths.items():
            if "pad" in k:
                assert abs(z-.004)<EPS,(k,z)
            else:
                assert z>=.0749,(k,z)
    else:
        max_oob = None
    cap = bpy.data.objects[f"Boot blockout • faceted toe cap .{side}"]
    # The cap's first 9 vertices are the external lower toe skirt. Check
    # their support height with a vertical ray (not upper deformation).
    lap = []
    for p in points(cap)[:9]:
        hit, *_ = b.ray_cast(Vector((p[0],p[1],.26)), Vector((0,0,-1)))
        lap.append(None if hit is None else float(hit.z-p[2]))
    return {"bounds":old.box(x),"bottom_surface_z":depths,"top_surface_z":topline,
            "toe_skirt_lap":lap,"max_sample_outside_inherited_envelope":max_oob}


def collar_intersections(sole, cloth):
    """Use triangle counts as diagnostics only; compare normalized cloth occupancy."""
    x,t = sole
    b = tree(x,t)
    result = {}
    for n,(y,u) in cloth.items():
        cloth_bvh = tree(y,u)
        pairs = b.overlap(cloth_bvh)
        # All garment triangle IDs intersecting the sole surface.
        active = sorted(set(j for _,j in pairs))
        # Density is independent of outsole tessellation. Sample the cloth
        # in the sole's bbox, including faces wholly inside the rubber.
        corners = y[u]
        nearby = (corners.max(1)>=x.min(0)).all(1) & (corners.min(1)<=x.max(0)).all(1)
        inside, max_depth = set(),0.
        for j in np.flatnonzero(nearby):
            a,c,d = corners[j]
            for ii in range(13):
                for jj in range(13-ii):
                    p = Vector((ii*a+jj*c+(12-ii-jj)*d)/12)
                    hit,normal,_,dist = b.find_nearest(p)
                    # A generic, non-axis-aligned ray avoids coincident
                    # horizontal/groove edges when classifying true interior.
                    ray = Vector((.371,.521,.769)).normalized()
                    _,n_hit, *_ = b.ray_cast(p,ray)
                    if n_hit is not None and n_hit.dot(ray)>0 and dist>2e-5:
                        inside.add((int(j),ii,jj))
                        max_depth=max(max_depth,dist)
        if active or inside:
            result[n] = {"pairs":len(pairs),"triangles":active,"inside":inside,"depth":max_depth}
    return result


def samples():
    out,fit = {},{}
    for a,f in SCHEDULE:
        pose(a,f)
        dg = bpy.context.evaluated_depsgraph_get()
        sols = [bpy.data.objects[n].evaluated_get(dg) for n in SOLES]
        out[a,f] = {o.name[-1]:old.box(points(o)) for o in sols}
        if (a,f) in STRESS:
            cloth = {n:solid_mesh(bpy.data.objects[n].evaluated_get(dg)) for n in WARDROBE}
            fit[a,f] = {o.name[-1]:collar_intersections(solid_mesh(o),cloth) for o in sols}
    return out,fit


def fits_report(old_fit,new_fit):
    result={}
    neighbors = lambda h: {"triangle_pairs":h.get("pairs",0),
                           "cloth_triangles_on_boundary":len(h.get("triangles",[])),
                           "sampled_cloth_points_inside":len(h.get("inside",set())),
                           "max_sampled_inside_distance":h.get("depth",0.)}
    for a,f in old_fit:
        row = result[f"{a} f{f:g}"] = {"side":STRESS[a,f],"requested_pose":(a,f) in FIT}
        for side in "RL":
            a0,a1 = old_fit[a,f][side],new_fit[a,f][side]
            row[side] = {}
            for n in sorted(a0.keys() | a1.keys()):
                h0,h1 = a0.get(n,{}),a1.get(n,{})
                newly_inside = h1.get("inside",set())-h0.get("inside",set())
                checks = dict(design_01=neighbors(h0),sole_02=neighbors(h1),
                              newly_inside_sample_points=len(newly_inside))
                assert h0 and not newly_inside and h1.get("depth",0.)<=h0["depth"]+EPS, (a,f,side,n,checks)
                row[side][n] = checks
    return result


def main():
    assert tuple(map(digest,(BASE,GLB))) == LOCK
    report = {"sha256":{p.name:digest(p) for p in (BASE,GLB,OUT)}}
    open_blend(BASE)
    snapshot = old.snap(SOLES)
    obj0 = {n:old.obj(bpy.data.objects[n]) for n in SOLES}
    orig = {}
    report["design_01"], backing = {},{}
    for n in SOLES:
        o = bpy.data.objects[n]
        orig[n] = old.mesh(o)
        report["design_01"][n[-1]]={"mesh":topo(o,False),"probes":bound_and_cut_probes(o)}
        backing[n] = ([tuple(v.co) for v in o.data.vertices],[tuple(p.vertices) for p in o.data.polygons])
    base, fit0 = samples()
    open_blend(OUT)
    for a,b,label in zip(snapshot,old.snap(SOLES),LABELS):
        assert a==b,label
    report["exact_saved_file_snapshots"] = LABELS
    report["sole_02"],saved = {},{}
    for n in SOLES:
        o = bpy.data.objects[n]
        saved[n] = old.mesh(o)
        tags = lambda snap: (snap[:2],snap[3:5],[(layer[:3]) for layer in snap[2]])
        assert obj0[n] == old.obj(o) and tags(orig[n]) == tags(saved[n]), n
        holder = build.make_mesh("probe temporary", *backing[n])
        s = n[-1]
        g = topo(o,True)
        p = bound_and_cut_probes(o,holder)
        bpy.data.meshes.remove(holder)
        before = report["design_01"][s]
        assert np.allclose(p["bounds"]["min"],before["probes"]["bounds"]["min"],rtol=0,atol=EPS)
        assert np.allclose(p["bounds"]["max"],before["probes"]["bounds"]["max"],rtol=0,atol=EPS)
        step = before["probes"]["top_surface_z"]["forefoot_shoulder"]-p["top_surface_z"]["forefoot_shoulder"]
        assert .02 <= step <= .03,(n,step)
        for original,new in zip(before["probes"]["toe_skirt_lap"],p["toe_skirt_lap"]):
            assert (original is None) == (new is None)
            if original is not None:
                assert abs(original-new)<EPS,(original,new)
        tris = len(o.data.loop_triangles)
        other = 0
        for name in old.names(s,False):
            if name!=n:
                d=bpy.data.objects[name].data
                d.calc_loop_triangles()
                other += len(d.loop_triangles)
        before["full_boot_triangles"] = other+before["mesh"]["triangles"]
        report["sole_02"][s]={"mesh":g,"probes":p,"full_boot_triangles":other+tris}
    new,fit1 = samples()
    report["clearance"] = fits_report(fit0,fit1)
    report["sole_min_Z"] = {"poses":len(SCHEDULE),"step_frame":.25,
                           "clips":"Walk 1–33, Run 1–17, Sprint 1–13, 24 fps",
                           "Walk_f18_sole_bounds":{"design_01":base["Walk",18],"sole_02":new["Walk",18]}}
    for s in "RL":
        max_move, key = max((abs(base[k][s]["min"][2]-new[k][s]["min"][2]),k) for k in SCHEDULE)
        assert max_move < EPS,(s,max_move,key)
        report["sole_min_Z"][s]={"max_abs_delta":max_move,"pose":key}
    build.main()  # --verify-only: fresh in-memory construction, never resave
    assert all(saved[n] == old.mesh(bpy.data.objects[n]) for n in SOLES)
    report["rebuild_matches_saved_outsole_meshes"] = True
    (HERE/"measurements.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report,indent=2))


if __name__ == "__main__":
    assert "--verify-only" in sys.argv
    main()
