"""Sole 03: direct mould mesh from a sectioned footprint; no Booleans."""
import importlib.util
from pathlib import Path
import sys

import bpy
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
CONTROL = HERE.parent / "sole-02"
BASE = CONTROL / "angler-boot-sole-02.blend"
OUT = HERE / "angler-boot-sole-03.blend"
LOCK = "70f2dec8a87d8f5c25ee4e1b76329c412f373fde7a75d4f6eeff887c9d7d7409"
spec = importlib.util.spec_from_file_location("sole02_build", CONTROL / "build.py")
s02 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s02)
SOLE, digest, open_blend = s02.SOLE, s02.digest, s02.open_blend

# Anatomical X: positive outwards on both feet. Y: toe (-) to heel (+).
# Topline is the cap deck, not the lower boundary of the chamfer. Keep
# 0.205 at ends where the intakes call for a lift beyond the locked height.
TOP = ((-.65,.205),(-.431,.205),(-.372,.172),(-.120,.170),
       (.225,.194),(.390,.205),(.54,.205))


def lerp(a, b, t):
    return a + t * (b - a)


def profile(y):
    return next(lerp(a, b, (y-i)/(j-i)) for (i,a),(j,b) in zip(TOP,TOP[1:]) if i <= y <= j)


def ring(o):
    # Sole 02 kept this exact, uncut maximum-planform ring (32 stations).
    sign = 1 if o.name[-1] == "L" else -1
    coords = [Vector((v.co.x*sign,v.co.y)) for v in o.data.vertices[46:78]]
    assert len(coords)==32 and all(abs(v.co.z-.179)<1e-6 for v in o.data.vertices[46:78])
    return coords


def offset_ring(plan, scale):
    # Inherited former (build_angler_v3.py): shrink width at each section's
    # local centre, and length at 32% of that rate around Y = -0.049.
    return [Vector((lerp((a.x+plan[31-i].x)/2,a.x,scale),lerp(-.049,a.y,1-(1-scale)*.32)))
            for i,a in enumerate(plan)]


def ribbon(path, widths):
    return [(x,y-w/2) for (x,y),w in zip(path,widths)] + [(x,y+w/2) for (x,y),w in zip(path,widths)][::-1]


# Three broad jogged transverse grooves, four short terminal cuts including
# the two wraparound toe mouths, and a through arch ramp rising into the heel.
# Widths are at the edge along Y, not a tessellation-based subdivision.
CUTS = (
    ("toe outer", .063, ((.770,-.475),(.780,-.489),(.935,-.513),(.935,-.475))),
    ("toe inner", .063, ((.112,-.521),(.330,-.510),(.345,-.484),(.116,-.473))),
    ("forefoot front", .063, ribbon(((.10,-.272),(.365,-.270),(.55,-.326),(.705,-.279),(.96,-.276)),
                                    (.049,.045,.058,.045,.049))),
    ("forefoot rear", .055, ribbon(((.10,-.115),(.365,-.113),(.54,-.161),(.688,-.115),(.96,-.116)),
                                   (.037,.042,.050,.041,.038))),
    ("arch", None, ((.10,.002),(.96,.021),(.96,.165),(.10,.144))),
    ("heel brake", .056, ribbon(((.10,.263),(.370,.262),(.497,.320),(.657,.286),(.94,.301)),
                                (.040,.048,.060,.048,.042))),
    ("inner heel tail", .052, ((.12,.356),(.344,.348),(.359,.375),(.12,.379))),
    ("rear tip", .057, ((.482,.440),(.548,.426),(.556,.55),(.476,.55))),
)


def split_plan(plan, cuts, levels=()):
    """Constrained parting lines in a chart; keep only cells inside the sole."""
    coords,edges = list(plan),[]
    for loop in (plan,*cuts):
        n = len(loop)
        start = len(coords)
        if loop is plan:
            start = 0
        else:
            coords.extend(Vector(v) for v in loop)
        edges.extend((start+i,start+(i+1)%n) for i in range(n))
    for y in levels:
        a = len(coords)
        coords.extend((Vector((.1,y)),Vector((1.,y))))
        edges.append((a,a+1))
    xy,_,faces,_,_,_ = delaunay_2d_cdt(coords,edges,[],0,1e-7)
    faces = [tuple(f) for f in faces if s02.contains(sum((xy[i] for i in f),Vector((0.,0.)))/3,plan)]
    return xy,faces


def station(pt, plan):
    """Position on maximum-width ring as (segment index, interpolation)."""
    for j,a in enumerate(plan):
        e = plan[(j+1)%len(plan)]-a
        t = (pt-a).dot(e)/e.length_squared
        if -1e-6 <= t <= 1+1e-6 and (pt-a-e*t).length<=1e-7:
            if t >= 1-1e-6:
                return float((j+1)%len(plan))
            return j+max(0.,t)
    raise ValueError(f"not on perimeter: {pt[:]}")


def sample(r, t):
    j = int(t)
    return r[j].lerp(r[(j+1)%len(r)],t-j)


def chart(o):
    plan = ring(o)
    n = len(plan)
    top, welt, ground = [offset_ring(plan,sc) for sc in (.955,.998,.975)]
    dividers = [y for y,_ in TOP[1:-1]]
    xy, bottom_faces = split_plan(plan, [p for _,_,p in CUTS], dividers)
    bins, edges = [],{}
    for f in bottom_faces:
        pt = sum((xy[i] for i in f),Vector((0.,0.)))/3
        overlap = [i for i,(_,_,p) in enumerate(CUTS) if s02.contains(pt,list(map(Vector,p)))]
        assert len(overlap)<=1, (pt[:],overlap)
        tag = next(iter(overlap),-1)
        k=len(bins)
        bins.append(tag)
        for a,b in zip(f,f[1:]+f[:1]):
            edges.setdefault(tuple(sorted((a,b))),[]).append(k)
    border = {i:station(xy[i],plan) for edge,own in edges.items() if len(own)==1 for i in edge}
    by_perim = sorted(border,key=border.get)
    assert all((tuple(sorted((a,b))) in edges and len(edges[tuple(sorted((a,b)))])==1)
               for a,b in zip(by_perim,by_perim[1:]+by_perim[:1]))
    vertices, faces, ids = [],[],{}
    sign = 1 if o.name[-1] == "L" else -1

    def vertex(i, label):
        key = i,label
        if key not in ids:
            u = xy[i]
            if i in border:
                t = border[i]
                q = sample(plan,t)
                height = profile(q.y)
            if label=="crown":
                p,z = sample(top,t),height
            elif label=="belt":
                p,z = q,height-.026
            elif label=="welt":
                p,z = sample(welt,t),.021
            elif label==-1:
                p,z = (sample(ground,t) if i in border else u),.004
            else:
                name, z, _ = CUTS[label]
                if name=="arch":
                    # roof slopes heelward rather than meeting a symmetric
                    # top chamfer; reduced crossfall unifies both entrances
                    z = .081+.29*(u.y-.010)-.009*(u.x-.54)
                p = (sample(welt,t).lerp(q,(z-.021)/(height-.026-.021))
                     if i in border else u)
            ids[key]=len(vertices)
            vertices.append((sign*p.x,p.y,z))
        return ids[key]

    # Fan each ruled crown slab (between Y break lines). This consumes
    # every sampled perimeter edge including collinear station splits;
    # a second planar CDT would misread some of those as skinny faces.
    for (a,_),(b,_) in zip(TOP,TOP[1:]):
        loop=[vertex(i,"crown") for i in by_perim if a-1e-6<=xy[i].y<=b+1e-6]
        p=sum((Vector(vertices[i]) for i in loop),Vector())/len(loop)
        h=len(vertices)
        vertices.append(tuple(p))
        faces.extend((i,j,h) for i,j in zip(loop,loop[1:]+loop[:1]))
    for f,tag in zip(bottom_faces,bins):
        faces.append(tuple(vertex(i,tag) for i in f))
    # Step walls between floor and each recessed channel.
    for (a,b),own in edges.items():
        if len(own)==2 and (p:=bins[own[0]]) != (q:=bins[own[1]]):
            assert min(p,q)==-1  # no channel-to-channel junctions
            faces.append((vertex(a,p),vertex(b,p),vertex(b,q),vertex(a,q)))
    # The boundary at a slot has different stacks at its ends. Zip the two
    # stacks into triangles, sharing the mouth's upper corner with the
    # adjacent land wall rather than attempting to weld after construction.
    for a,b in zip(by_perim,by_perim[1:]+by_perim[:1]):
        p,q="crown","belt"
        faces.append((vertex(a,p),vertex(b,p),vertex(b,q),vertex(a,q)))
        tag=bins[edges[tuple(sorted((a,b)))][0]]
        if tag==-1:
            faces.append((vertex(a,-1),vertex(b,-1),vertex(b,"welt"),vertex(a,"welt")))
        stacks=[]
        for i in (a,b):
            st=[vertex(i,tag if tag!=-1 else "welt")]
            if tag==-1:
                wet={bins[k] for e,own in edges.items() if len(own)==1 and i in e
                     for k in own if bins[k]!=-1}
                st.extend(vertex(i,p) for p in sorted(wet))
            st.append(vertex(i,"belt"))
            stacks.append(st)
        aa,bb=stacks
        faces.extend((x,y,bb[0]) for x,y in zip(aa,aa[1:]))
        faces.extend((x,y,aa[-1]) for x,y in zip(bb,bb[1:]))
        # Insert the lower cut-wall edge where the two side stacks meet:
        # the corresponding groove step face needs the welt vertex too.
    # At each outlet ground-to-roof wall, split the edge at the outside
    # welt; this shares both boundary edges with the two neighbouring faces.
    inverse={v:k for k,v in ids.items()}
    for k,f in enumerate(faces):
        row=[]
        for a,b in zip(f,f[1:]+f[:1]):
            row.append(a)
            if a not in inverse or b not in inverse:
                continue
            i,p=inverse[a]
            j,q=inverse[b]
            if i==j and i in border and isinstance(p,int) and isinstance(q,int) and min(p,q)==-1:
                row.append(vertex(i,"welt"))
        faces[k]=tuple(row)
    return vertices,faces


def outsole(o):
    old=o.data
    name=old.name
    groups=[(g.name,g.lock_weight) for g in o.vertex_groups]
    transfer=s02.old_uv_mapper(old)
    d=s02.make_mesh(name,*chart(o))
    for m in old.materials:
        d.materials.append(m)
    for layer in old.uv_layers:
        u=d.uv_layers.new(name=layer.name)
        u.active_render,u.active_clone=layer.active_render,layer.active_clone
        for p in d.polygons:
            for i in p.loop_indices:
                u.data[i].uv=transfer(d.vertices[d.loops[i].vertex_index].co,p.center,p.normal)
    d.uv_layers.active_index=old.uv_layers.active_index
    o.data=d
    bpy.data.meshes.remove(old)
    d.name=name
    o.vertex_groups.clear()
    for nm,locked in groups:
        o.vertex_groups.new(name=nm).lock_weight=locked
    o.vertex_groups[f"foot.{o.name[-1]}"].add(list(range(len(d.vertices))),1.,"REPLACE")


def main():
    assert digest(BASE)==LOCK
    open_blend(BASE)
    for side in "RL":
        outsole(bpy.data.objects[SOLE+side])
    if "--verify-only" not in sys.argv:
        bpy.context.preferences.filepaths.save_version=0
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT),compress=True)


if __name__=="__main__":
    main()
