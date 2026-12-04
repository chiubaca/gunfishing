"""Rebuild, verify the saved Blender review source, and render matched neutral sheets."""
from collections import Counter
from hashlib import sha256
import json
import math
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "sole-03/angler-boot-sole-03.blend"
NEW = HERE / "angler-boot-primary-shape-01.blend"
LOCK = "88398be27120b7e490609ba382a62423a75e8f307fad3847965a779a7acb8511"
RIG = "Angler | skeleton"
UPPER = "Boot upper • panelled last ."
SOLE = "Sole • moulded arch notch ."
SIDES = "RL"
SHAPES = tuple(p+s for p in (UPPER, SOLE) for s in SIDES)
DECOR = tuple(p+s for p in (
    "Boot Cuff .", "Boot blockout • faceted toe cap .", "Boot blockout • instep strap .",
    "Boot blockout • square buckle .", "Boot blockout • heel loop .") for s in SIDES)
FLOOR = .004
TOE = -.58765602
HEEL = .488664

# L outer perimeter, clockwise in the toe-up sheet. R is mirrored in character X.
# Positive X is lateral: ankle taper and the medial/lateral waist are distinct.
PLAN = ((.572,-.620),(.754,-.603),(.857,-.536),(.881,-.398),
        (.862,-.227),(.751,.015),(.739,.236),(.685,.414),
        (.562,.491),(.421,.499),(.278,.439),(.211,.310),
        (.208,.124),(.266,-.071),(.217,-.311),(.308,-.550))
SECTIONS = (-.620,-.616,-.608,-.597,TOE,-.573,-.551,-.515,-.466,-.403,-.339,-.273,-.205,
            -.134,-.065,-.014,.018,.047,.085,.124,.163,.199,.230,.277,.323,.369,
            .411,.442,.467,.481,HEEL,.494,.497,.499)

# Three perimeter loops of the last above the junction. The front rows progressively
# shorten toward the instep while the back stays over the counter. This produces
# a low rounded-square toe without a separately joined shaft or bulb.
LOWER = (
    ((.572,-.558,.282),(.718,-.550,.279),(.813,-.488,.273),(.841,-.373,.272),
     (.815,-.216,.287),(.720,.013,.325),(.700,.225,.336),(.657,.383,.321),
     (.543,.450,.325),(.421,.458,.329),(.301,.412,.326),(.248,.291,.324),
     (.247,.132,.327),(.282,-.062,.308),(.256,-.298,.281),(.330,-.496,.277)),
    ((.568,-.497,.335),(.690,-.483,.329),(.773,-.426,.320),(.797,-.326,.317),
     (.775,-.196,.337),(.685,.014,.388),(.661,.208,.407),(.619,.352,.404),
     (.528,.415,.421),(.419,.432,.429),(.321,.391,.418),(.271,.282,.404),
     (.262,.133,.405),(.301,-.072,.376),(.299,-.274,.335),(.377,-.443,.327)),
    ((.534,-.342,.376),(.626,-.329,.376),(.703,-.296,.380),(.735,-.230,.386),
     (.718,-.135,.404),(.656,.012,.454),(.627,.171,.466),(.597,.310,.474),
     (.517,.385,.480),(.418,.410,.485),(.326,.369,.483),(.267,.265,.470),
     (.258,.125,.465),(.290,-.015,.447),(.332,-.191,.407),(.407,-.302,.385)),
)
ANGLES = (12,26,38,49,61,77,105,135,163,187,213,239,263,290,325,350)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def content_hash(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def lerp(a, b, t):
    return a+(b-a)*t


def hermite(a, b, c, d, t):
    # Sign-aware central slopes keep extrema at the authored landmarks.
    def slope(x, y):
        return 2*x*y/(x+y) if x*y > 0 else 0.
    s = slope(b-a, c-b)
    u = slope(c-b, d-c)
    return lerp(b, c, t*t*(3-2*t)) + t*(1-t)*(s*(1-t)-u*t)


def densify(anchors, count):
    n = len(anchors)
    return [tuple(hermite(*q, k/count) for q in zip(*(anchors[(i+j)%n] for j in (-1,0,1,2))))
            for i in range(n) for k in range(count)]


def limits(outline, y):
    hits = [lerp(x1,x2,(y-y1)/(y2-y1)) for (x1,y1),(x2,y2) in
            zip(outline,outline[1:]+outline[:1]) if min(y1,y2) <= y < max(y1,y2)]
    assert len(hits) == 2, (y, hits)
    return min(hits),max(hits)


def deck(y):
    return (.151 + .030*max(0,(y+.12)/.618)**1.55 +
            .017*max(0,(-y-.24)/.378)**1.7)


def underside(y):
    arch = .049 * max(0,1-((y-.106)/.153)**2)**2
    return FLOOR + arch + .95*max(0,TOE-y) + .82*max(0,y-HEEL)


def side_point(x, y, z, side):
    return ((-x if side == "R" else x), y, z)


def sole(side):
    path = densify(PLAN,32)
    faces, vertices, smooth = [], [], []
    tips = {0:PLAN[0][0],len(SECTIONS)-1:PLAN[9][0]}
    remap = {}
    for i,y in enumerate(SECTIONS):
        lo,hi = (tips[i],tips[i]) if i in tips else limits(path,y)
        # Matching small chamfers; only the terminal stations tuck in longitudinally.
        push = .007*max(0,(TOE-y)/(TOE-SECTIONS[0])) - .004*max(0,(y-HEEL)/(SECTIONS[-1]-HEEL))
        yy = y+push
        lip = min(.010,(hi-lo)*.14)
        profile = ((lo+lip,yy,underside(yy)),(lo,y,underside(y)+.011),
                   (lo,y,deck(y)-.010),(lo+lip,yy,deck(yy)),
                   (hi-lip,yy,deck(yy)),(hi,y,deck(y)-.010),
                   (hi,y,underside(y)+.011),(hi-lip,yy,underside(yy)))
        for j,p in enumerate(profile):
            remap[i,j] = remap.get((i,7-j),len(vertices)) if i in tips else len(vertices)
            if remap[i,j]==len(vertices):
                vertices.append(side_point(*p,side))
    for i in range(len(SECTIONS)-1):
        for j in range(8):
            k = (j+1)%8
            face = tuple(dict.fromkeys(remap[q] for q in ((i,j),(i,k),(i+1,k),(i+1,j))))
            faces.append(face)
            smooth.append(j not in (3,7))
    return vertices, faces, smooth, [0.]*len(vertices)


def oval(cx, cy, rx, ry, height, tilt=0):
    result = []
    for a in ANGLES:
        a = math.radians(a)
        result.append((cx + rx*math.sin(a), cy - ry*math.cos(a), height+tilt*math.cos(a)))
    return tuple(result)


def mix(first, second, xy, z):
    return tuple(tuple(lerp(a,b,z if i==2 else xy) for i,(a,b) in enumerate(zip(p,q)))
                 for p,q in zip(first,second))


def inset(points, d):
    result = []
    for i,(x,y) in enumerate(points):
        before,after = points[i-1],points[(i+1)%len(points)]
        dx,dy = after[0]-before[0],after[1]-before[1]
        l = math.hypot(dx,dy)
        # Same toe margin, closer-cut through the narrower midfoot and counter.
        taper = 1-.32*min(1,max(0,(y+.20)/.29))
        result.append((x-d*taper*dy/l,y+d*taper*dx/l))
    return result


def quad_cap(vertices, weights, faces, boundary, weight):
    """4-sided Coons patch; uses precisely the existing perimeter edges."""
    n = len(boundary)//4
    grid = {(i,0):boundary[i] for i in range(n+1)}
    grid.update({(n,i):boundary[n+i] for i in range(n+1)})
    grid.update({(i,n):boundary[3*n-i] for i in range(n+1)})
    grid.update({(0,i):boundary[(4*n-i)%(4*n)] for i in range(n+1)})
    for j in range(1,n):
        for i in range(1,n):
            s,t = i/n,j/n
            terms = [vertices[grid[k]] for k in ((i,0),(i,n),(0,j),(n,j),
                                                 (0,0),(n,0),(0,n),(n,n))]
            p = tuple(lerp(a,b,t) + lerp(c,d,s) - lerp(lerp(e,f,s),lerp(g,h,s),t)
                      for a,b,c,d,e,f,g,h in zip(*terms))
            grid[i,j] = len(vertices)
            vertices.append(p)
            weights.append(weight)
    faces.extend(tuple(grid[k] for k in ((i,j),(i+1,j),(i+1,j+1),(i,j+1)))
                 for j in range(n) for i in range(n))


def upper(side):
    ring = densify(PLAN,2)
    # The sewn junction is a slightly buried skirt, not an open butt seam.
    loops = [[(x,y,deck(y)+dz) for x,y in inset(ring,offset)]
             for offset,dz in ((.035,-.024),(.028,.004))]
    ankle = oval(.442,.139,.192,.244,.563,-.008)
    anchors = (*LOWER, mix(LOWER[-1],ankle,.63,.49), ankle,
               oval(.437,.142,.198,.249,.625,-.006),
               oval(.429,.143,.205,.252,.680,-.005),
               oval(.428,.143,.201,.248,.687,-.005),
               oval(.428,.143,.184,.231,.684,-.005),
               oval(.431,.141,.176,.220,.667,-.005),
               oval(.438,.144,.161,.210,.609,-.005))
    loops.extend(densify(a,2) for a in anchors)
    raw = [list(a) for a in loops]
    for i in range(2,7):
        for j in range(len(ring)):
            # Relax just the vamp/ankle transition, not the junction or mouth.
            edge = [raw[r][c] for r,c in ((i-1,j),(i+1,j),(i,j-1),(i,(j+1)%len(ring)))]
            loops[i][j] = tuple(.73*a+.065*(b+c)+.070*(d+e)
                                for a,b,c,d,e in zip(raw[i][j],*edge))
    # Stage-only bind weights: the outsole and lower last follow the foot;
    # the throat/cavity follow the shin, across the three ankle blend bands.
    shin = (0,0,0,0,.08,.35,.75,1,1,1,1,1,1)
    assert len(loops) == len(shin)
    vertices = [side_point(*p,side) for loop in loops for p in loop]
    n = len(ring)
    weights = [w for w in shin for _ in range(n)]
    faces = [(i*n+j,i*n+(j+1)%n,(i+1)*n+(j+1)%n,(i+1)*n+j)
             for i in range(len(loops)-1) for j in range(n)]
    quad_cap(vertices,weights,faces,list(range(n)),0.)
    quad_cap(vertices,weights,faces,list(range((len(loops)-1)*n,len(loops)*n)),1.)
    return vertices,faces,[True]*len(faces),weights


def load(path):
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False)


def hide_decor():
    for n in DECOR:
        o = bpy.data.objects[n]
        o.hide_render = True
        o.hide_set(True)


def replace(o, parts):
    before = o.data
    groups = [(g.name,g.lock_weight) for g in o.vertex_groups]
    active = o.vertex_groups.active_index
    vertices,faces,smooth,weights = parts
    name = before.name
    m = bpy.data.meshes.new(name)
    # Current object transforms are retained (identity in the locked bind source).
    assert o.matrix_world == Matrix.Identity(4)
    m.from_pydata(vertices,[],faces)
    bm = bmesh.new()
    bm.from_mesh(m)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    assert all(e.is_manifold and e.is_contiguous for e in bm.edges)
    assert bm.calc_volume(signed=True)>0
    bm.to_mesh(m)
    bm.free()
    for p,s in zip(m.polygons,smooth):
        p.use_smooth = s
    for material in before.materials:
        m.materials.append(material)
    assert len(before.uv_layers) == len(before.materials) == 1
    old = before.uv_layers[0]
    uv = m.uv_layers.new(name=old.name)
    sample = old.data[94 if o.name.startswith(UPPER) else 0].uv.copy()
    for i in range(len(uv.uv)):
        uv.uv[i].vector = sample
    uv.active_render = old.active_render
    uv.active_clone = old.active_clone
    o.data = m
    assert not before.users
    bpy.data.meshes.remove(before)
    m.name = name
    for group,locked in groups:
        o.vertex_groups.new(name=group).lock_weight = locked
    for direction,w in (("foot",[1-w for w in weights]),("shin",weights)):
        for value in sorted(set(w)-{0.}):
            o.vertex_groups[f"{direction}.{o.name[-1]}"].add(
                [i for i,x in enumerate(w) if x==value],value,"REPLACE")
    o.vertex_groups.active_index = active
    m.update()


def build():
    for side in SIDES:
        replace(bpy.data.objects[UPPER+side],upper(side))
        replace(bpy.data.objects[SOLE+side],sole(side))
    hide_decor()


def snapshot():
    # Existing locked checks cover actions/keys, armatures/rest matrices, sockets,
    # nonboot geometry/weights/UVs, transforms, materials and packed texture hashes.
    frozen = old.snap(SHAPES+DECOR)
    geo = {n: old.mesh(bpy.data.objects[n]) for n in SHAPES}
    wrapper = {n:old.obj(bpy.data.objects[n]) for n in SHAPES}
    decor = {n:(old.mesh(bpy.data.objects[n]),old.obj(bpy.data.objects[n]))
             for n in DECOR}
    return frozen, geo, wrapper, decor


def bind():
    bpy.data.objects[RIG].data.pose_position = "REST"
    bpy.context.view_layer.update()


def evaluated(name, dg):
    o = bpy.data.objects[name].evaluated_get(dg)
    o.data.calc_loop_triangles()
    v = np.array([tuple(o.matrix_world @ p.co) for p in o.data.vertices])
    t = np.array([tuple(p.vertices) for p in o.data.loop_triangles])
    return v,t


def bounds(v):
    lo,hi = v.min(0),v.max(0)
    return dict(min=lo.tolist(),max=hi.tolist(),size=(hi-lo).tolist())


def footprint(v,t):
    """Projected union area from horizontal cuts through triangles."""
    # Use the sole's right and left outlines' union via polygon intervals at Y.
    # Areas are numeric estimates on the same fine grid for both versions.
    tri = v[t,:2]
    lo, hi = tri[:,:,1].min(1),tri[:,:,1].max(1)
    ymin,ymax = lo.min(),hi.max()
    dy = (ymax-ymin)/2048
    area = 0.
    for y in ymin + dy*(np.arange(2048)+.5):
        p = tri[(lo<y)&(y<hi)]
        q = p[:,[1,2,0],:]
        keep = ((p[:,:,1]<y)&(q[:,:,1]>y)) | ((p[:,:,1]>y)&(q[:,:,1]<y))
        a,b = p[keep],q[keep]
        x = a[:,0]+(b[:,0]-a[:,0])*(y-a[:,1])/(b[:,1]-a[:,1])
        intervals = sorted(map(sorted,x.reshape(-1,2)))
        end = -math.inf
        for l,r in intervals:
            area += max(0.,r-max(l,end))*dy
            end = max(end,r)
    return area


def ground(v,t,sign):
    lo = v[:,2].min()
    planar = abs(v[:,2]-lo)<2e-6
    floor_t = t[planar[t].all(1)]
    xy = v[floor_t,:2]
    area = abs((xy[:,1,0]-xy[:,0,0])*(xy[:,2,1]-xy[:,0,1]) -
               (xy[:,1,1]-xy[:,0,1])*(xy[:,2,0]-xy[:,0,0]))/2
    pts = v[planar]
    return dict(minimum_Z_BU=float(lo),vertices_at_min=len(pts),
                coplanar_area_BU2=float(area.sum()),
                contact_Y_extents=[float(pts[:,1].min()),float(pts[:,1].max())],
                contact_lateral_X_spread_BU=float(np.ptp(pts[:,0]*sign)),
                contact_world_XYZ_BU=[pts.min(0).tolist(),pts.max(0).tolist()])


def bind_fit(side,dg,uv,ut):
    # These are sampled static surface crossings, not a dynamic contact test.
    upper_eval = bpy.data.objects[UPPER+side].evaluated_get(dg)
    upper_tree = BVHTree.FromPolygons(uv.tolist(),ut.tolist(),all_triangles=True)
    suffix = ".001" if side=="L" else ""
    hits = {}
    for part in ("Sock • short cream rib","Leg • knee flex rings","Turned cream cuff"):
        v,t = evaluated(part+suffix,dg)
        tree = BVHTree.FromPolygons(v.tolist(),t.tolist(),all_triangles=True)
        pairs = upper_tree.overlap(tree)
        # 320–383 is the inner facing that turns down from the throat.
        hidden = sum(320 <= upper_eval.data.loop_triangles[i].polygon_index < 384
                     for i,_ in pairs)
        hits[part] = dict(all_triangle_pairs=len(pairs),inside_facing_pairs=hidden,
                          other_upper_surface_pairs=len(pairs)-hidden)
        assert len(pairs)==hidden, (side,part,hits[part])
    return hits


def topology(n,v,t):
    o = bpy.data.objects[n]
    d = o.data
    bm = bmesh.new()
    bm.from_mesh(d)
    edges = list(bm.edges)
    watertight = all(e.is_manifold and e.is_contiguous for e in edges)
    volume = bm.calc_volume(signed=True)
    remaining = set(bm.verts)
    components = 0
    while remaining:
        stack = [remaining.pop()]
        components += 1
        while stack:
            for e in stack.pop().link_edges:
                for u in e.verts:
                    if u in remaining:
                        remaining.remove(u)
                        stack.append(u)
    bm.free()
    tree = BVHTree.FromPolygons(v.tolist(),t.tolist(),all_triangles=True)
    sets = [set(a) for a in t]
    crosses = sum(i<j and not sets[i]&sets[j] for i,j in tree.overlap(tree))
    area = np.linalg.norm(np.cross(v[t[:,1]]-v[t[:,0]],v[t[:,2]]-v[t[:,0]]),axis=1)/2
    weights = Counter(tuple((o.vertex_groups[g.group].name,g.weight) for g in p.groups)
                      for p in d.vertices)
    return dict(vertices=len(v),faces_by_corner_count=dict(Counter(len(p.vertices) for p in d.polygons)),
                triangles=len(t),components=components,watertight_contiguous=watertight,
                signed_volume_BU3=volume,self_crossing_non_neighbor_pairs=crosses,
                minimum_triangle_area_BU2=float(area.min()),
                maximum_weight_sum_error=max(abs(1-sum(w for _,w in k)) for k in weights),
                weight_pattern_count=len(weights),
                fully_weighted_vertex_counts={k[0][0]:w for k,w in weights.items() if len(k)==1},
                weight_patterns=[dict(weights=dict(k),vertices=w) for k,w in sorted(weights.items())]
                if len(weights)<=8 else None)


def seam_measure(uv,sv,st,sign):
    tree = BVHTree.FromPolygons(sv.tolist(),st.tolist(),all_triangles=True)
    gaps = []
    for p in uv[:32]:
        q,_,_,_ = tree.ray_cast((p[0],p[1],1),(0,0,-1))
        assert q is not None, p
        gaps.append(q.z-p[2])
    probes = {}
    for name,y in (("forefoot",-.321),("waist",.037),("heel",.348)):
        def scan(p):
            return limits([(float(sign*x),float(yy)) for x,yy in p[:,:2]],y)
        u0,u1 = scan(uv[32:64])
        # Exact rendered widest belt, piecewise linear between mesh sections.
        i = next(i for i in range(1,len(SECTIONS)-2) if SECTIONS[i]<=y<SECTIONS[i+1])
        lam = (y-SECTIONS[i])/(SECTIONS[i+1]-SECTIONS[i])
        s0,s1 = [sign*lerp(sv[8*i-4+j,0],sv[8*(i+1)-4+j,0],lam) for j in (1,6)]
        width = u1-u0
        probes[name] = dict(Y=y,upper_junction_width=width,sole_belt_width=s1-s0,
                            medial_BU=u0-s0,lateral_BU=s1-u1,
                            medial_percent=100*(u0-s0)/width,lateral_percent=100*(s1-u1)/width)
    return dict(overhang_sections=probes,buried_skirt_depth_BU=[min(gaps),max(gaps)])


def measure(candidate):
    bind()
    dg = bpy.context.evaluated_depsgraph_get()
    out = {}
    for side,sign in (("R",-1),("L",1)):
        uv,ut = evaluated(UPPER+side,dg)
        sv,st = evaluated(SOLE+side,dg)
        merged = np.concatenate((uv,sv))
        item = dict(primary_bounds=bounds(merged),sole_bounds=bounds(sv),
                    sole_plan_footprint_BU2=footprint(sv,st),
                    bind_contact=ground(sv,st,sign),topology={})
        for n,v,t in ((UPPER+side,uv,ut),(SOLE+side,sv,st)):
            desc = topology(n,v,t)
            item["topology"][n] = desc
            if candidate:
                assert desc["components"]==1 and desc["watertight_contiguous"]
                assert desc["signed_volume_BU3"]>0 and desc["minimum_triangle_area_BU2"]>1e-8
                assert desc["self_crossing_non_neighbor_pairs"]==0, (n,desc)
                assert desc["maximum_weight_sum_error"]<1e-6
        if candidate:
            item["junction"] = seam_measure(uv,sv,st,sign)
            assert item["junction"]["buried_skirt_depth_BU"][0] > .015
            item["toe_spring_tip_rise_BU"] = underside(SECTIONS[0]+.007)-FLOOR
            item["peak_underside_arch_rise_BU"] = max(underside(y)-FLOOR for y in SECTIONS)
            item["bind_upper_garment_crossings"] = bind_fit(side,dg,uv,ut)
        item["visible_triangles"] = len(ut)+len(st)
        decor = [evaluated(n,dg) for n in DECOR if n.endswith(side)]
        item["retained_hidden_trim_triangles"] = sum(len(t) for _,t in decor)
        if not candidate:
            item["full_decorated_control_bounds"] = bounds(np.concatenate([merged]+[v for v,_ in decor]))
        out[side] = item
    # Single inherited loaded stance contact witness; not an animation pass.
    bpy.data.objects[RIG].data.pose_position = "POSE"
    review.pose("Walk",18)
    dg = bpy.context.evaluated_depsgraph_get()
    for side,sign in (("R",-1),("L",1)):
        v,t = evaluated(SOLE+side,dg)
        out[side]["Walk_f18_loaded_contact"] = ground(v,t,sign)
    return out


def stage():
    assert digest(BASE)==LOCK
    load(BASE)
    frozen,control,wrapped,decor = snapshot()
    control_m = measure(False)
    load(BASE)  # Do not save the temporary Walk/contact inspection state.
    build()
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(NEW),compress=True)
    load(NEW)
    got,meshes,w1,d1 = snapshot()
    assert frozen==got, "Existing frozen data differs after save"
    assert wrapped==w1
    for n in SHAPES:
        a,b = control[n],meshes[n]
        assert a[:2]==b[:2] and a[3:5]==b[3:5]
        assert [r[:3] for r in a[2]]==[r[:3] for r in b[2]]
    for n,(mesh,wrapper) in d1.items():
        assert mesh==decor[n][0]
        expected = list(decor[n][1])
        expected[7:9] = [True,True]
        assert wrapper==tuple(expected), n
    cand_m = measure(True)
    for side in SIDES:
        for pose in ("bind_contact","Walk_f18_loaded_contact"):
            a,b = (m[side][pose]["minimum_Z_BU"] for m in (control_m,cand_m))
            assert abs(a-b)<2e-6, (side,pose,a,b)
    load(BASE)
    build()
    assert meshes==snapshot()[1], "Deterministic rebuild differs from saved meshes"
    data = dict(control_sha256=LOCK,candidate_sha256=digest(NEW),script_sha256=digest(Path(__file__)),
                candidate_mesh_snapshot_sha256=content_hash(meshes),blender=bpy.app.version_string,
                saved_verified=True,rebuild_matches_saved=True,control=control_m,candidate=cand_m,
                render_cameras=VIEWS,contact_pose="Walk f18 at 24 fps, single loaded witness",
                matching_saved_snapshots=["nonboot meshes and objects","armatures/rest and NLA/action state",
                                           "action channels and keys","sockets","materials and packed atlas",
                                           "scene settings/current frame","changed-object wrappers",
                                           "hidden boot decorations (except hide flags)"])
    (HERE/"measurements.json").write_text(json.dumps(data,indent=2)+"\n")
    print(data["candidate_sha256"])


VIEWS = {
    # Target, camera offset, pixels, horizontal ortho span; None means 41-degree vertical FOV.
    "front": ((0,-.070,.50),(0,-7,0),(660,440),2.27),
    "side": ((.525,-.056,.357),(7,0,0),(660,440),1.52),
    "top": ((.525,-.056,.3),(0,0,7),(660,590),1.45),
    "three-quarter": ((0,-.070,.49),(-4.2,-7,2.65),(660,465),2.28),
    "gameplay": ((0,0,1.96),(-5.7,-9.9,4.84),(810,630),None),
}


def render(directory):
    data = json.loads((HERE/"measurements.json").read_text())
    assert digest(BASE)==LOCK and digest(NEW)==data["candidate_sha256"]
    assert digest(Path(__file__))==data["script_sha256"]
    for label,path in (("control",BASE),("candidate",NEW)):
        for view,(target,direction,(w,h),span) in VIEWS.items():
            load(path)
            hide_decor()
            bind()
            s,cam = review.setup()
            if view in ("side","top"):
                for o in s.objects:
                    if o.type=="MESH" and o.name not in (UPPER+"L",SOLE+"L"):
                        o.hide_render = True
            if view != "top":
                review.render(s,cam,directory/f"{label}-{view}.png",target,direction,w,h,span)
                continue
            # True -Z, toes up (camera local Y = world -Y).
            cam.location = Vector(target)+Vector(direction)
            cam.rotation_euler = (0,0,math.pi)
            cam.data.type = "ORTHO"
            cam.data.ortho_scale = span
            s.render.resolution_x,s.render.resolution_y = w,h
            s.render.filepath = str(directory/f"{label}-{view}.png")
            bpy.ops.render.render(write_still=True)


def sheets(directory):
    from PIL import Image, ImageDraw, ImageFont

    def font(size,bold=False):
        return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans"+
                                  ("-Bold" if bold else "")+".ttf",size)

    def sheet(name,title,rows,width):
        h = sum(pix+34 for _,_,pix in rows)+128
        result = Image.new("RGB",(2*width+54,h),"#1e282b")
        d = ImageDraw.Draw(result)
        def text(x,y,label,size,bold=False):
            d.text((x,y),label,font=font(size,bold),fill="#f1f3ec" if bold else "#c3d0d1")
        text(20,12,title,25,True)
        text(20,48,"Bind pose · matched Blender clay · cuff, cap, fastening and heel loop hidden in both",15)
        text(20,80,"SOLE 03   /   STRIPPED CONTROL",15,True)
        text(width+34,80,"PRIMARY SHAPE 01   /   CANDIDATE",15,True)
        y = 106
        for view,label,pix in rows:
            text(20,y,label,15,True)
            for i,mode in enumerate(("control","candidate")):
                im = Image.open(directory/f"{mode}-{view}.png").convert("RGB")
                im.thumbnail((width,pix),Image.Resampling.LANCZOS)
                result.paste(im,(20+i*(width+14)+(width-im.width)//2,y+22))
            y += pix+34
        result.save(HERE/name,optimize=True)

    sheet("neutral-orthos.png","Angler boots / primary shape — orthographic",
          (("front","Front  /  both boots with leg context",333),
           ("side","Side  /  isolated left boot, toe left",333),
           ("top","Top  /  isolated left boot, toe up",448),
           ("three-quarter","Front three-quarter  /  both boots with leg context",352)),500)
    sheet("neutral-gameplay.png","Angler boots / primary shape — gameplay distance",
          (("gameplay","Full body, bind  /  41° game-distance approximation, front-facing angle",445),),572)


if __name__ == "__main__":
    if len(sys.argv)>1 and sys.argv[1]=="sheets":
        sheets(Path(sys.argv[2]))
    else:
        import bmesh
        import bpy
        from mathutils import Matrix, Vector
        from mathutils.bvhtree import BVHTree
        import numpy as np
        sys.dont_write_bytecode = True
        sys.path.insert(0,str(HERE.parent/"blockout"))
        import check as old
        import review
        args = sys.argv[sys.argv.index("--")+1:]
        if args[0]=="stage":
            stage()
        elif args[0]=="render":
            render(Path(args[1]))
        else:
            raise ValueError(args)
