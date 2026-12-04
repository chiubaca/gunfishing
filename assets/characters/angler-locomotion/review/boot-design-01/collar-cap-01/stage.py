"""Stage neutral collar and cap on the locked Primary Shape 01 Blender source."""
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "primary-shape-01/angler-boot-primary-shape-01.blend"
NEW = HERE / "angler-boot-collar-cap-01.blend"
LOCK = "f6106f229b2b62884759ced7338d6f63ab4771358f3f5625ab3bf29648263719"
COLLAR = "Boot collar • structured padding ."
CAP = "Boot cap • forefoot reinforcement ."
SIDES = "RL"
ADDED = tuple(p+s for s in SIDES for p in (COLLAR, CAP))
GARMENTS = ("Sock • short cream rib", "Leg • knee flex rings", "Turned cream cuff",
            "Denim • joined seat and inseam")
SOURCE_ACCESSORIES = ("Back net | complete","Rod and reel | skinned")
MARKS = (("Run", 3, "R"), ("Run", 4, "R"), ("Run", 11, "L"), ("Run", 12, "L"),
         ("Sprint", 4, "R"), ("Sprint", 4.25, "R"), ("Sprint", 10, "L"), ("Sprint", 10.25, "L"))


def collar(host, side):
    """Cross-section swept around the approved shaft rim, not a solid plug."""
    rim = [v.co.copy() for v in host.data.vertices[8*32:9*32]]
    c = Vector((.429 if side == "L" else -.429, .143, .680))
    # (radial offset, Z offset) from mouth exterior, clockwise in section.
    # The lower return is inside the shaft wall. The open bore does not
    # taper inside the existing inner facing; the top land rolls into it.
    profile = ((-.024,-.054), (.017,-.052), (.026,-.039), (.028,.009),
               (.024,.020), (.016,.024), (.002,.024), (-.009,.017),
               (-.013,.004), (-.017,-.037))
    verts = []
    for dr, dz in profile:
        for p in rim:
            radial = Vector((p.x-c.x,p.y-c.y,0)).normalized()
            verts.append(tuple(p+radial*dr+Vector((0,0,dz))))
    n, m = len(rim), len(profile)
    faces = [(j*n+i,j*n+(i+1)%n,((j+1)%m)*n+(i+1)%n,((j+1)%m)*n+i)
             for j in range(m) for i in range(n)]
    return verts, faces, [1.]*len(verts), [j for j in range(m) for _ in rim]


def cut(poly, level, keep_below):
    """Clip a source triangle in Y minus the seam slope; interpolate host data."""
    out = []
    for p,q in zip(poly,poly[1:]+poly[:1]):
        a,b = p[3]-level,q[3]-level
        inside = a<=0 if keep_below else a>=0
        if inside:
            out.append(p)
        if a*b<0:
            t = a/(a-b)
            out.append((p[0].lerp(q[0],t),p[1].lerp(q[1],t),p[2]+t*(q[2]-p[2]),level))
    return out


def cap(host, side):
    """Forefoot surface clipped along a shallow sloped seam, then shelled."""
    d = host.data
    d.calc_loop_triangles()
    shin = host.vertex_groups[f"shin.{side}"].index
    data = []
    for v in d.vertices:
        p = v.co.copy()
        w = next((g.weight for g in v.groups if g.group==shin),0.)
        # Top end of the seam sits a little further forward than the heelward
        # end at the sole. The zero band is the physical edge of the overlay.
        key = p.y + .22*(p.z-.162) + .423
        data.append((p,v.normal.copy(),w,key))
    parts, vertices, indices, faces = [], [], {}, []
    bevel = .012
    for tri in d.loop_triangles:
        # Only the contiguous exterior forefoot, including the buried skirt;
        # interior/downward-facing shaft faces must not enter the overlay.
        if tri.polygon_index >= 4*32:
            continue
        poly = [data[i] for i in tri.vertices]
        bands = (cut(poly,-bevel,True),cut(cut(poly,-bevel,False),0.,True))
        for pp in bands:
            if len(pp)<3:
                continue
            ix = []
            for item in pp:
                k = tuple(round(x,7) for x in item[0])
                if k not in indices:
                    indices[k] = len(vertices)
                    vertices.append(item)
                ix.append(indices[k])
            assert len(set(ix))==len(ix)
            faces.append(tuple(ix))
    nv = len(vertices)
    boundary = {}
    for poly in faces:
        for i,j in zip(poly,poly[1:]+poly[:1]):
            k = tuple(sorted((i,j)))
            boundary[k] = None if k in boundary else (i,j)
    for p,n,w,key in vertices:
        bevel_t = max(0.,min(1.,-key/bevel))
        # The crown gains 0.024 BU but the walls stay close to the sole
        # ledge; the seam drops to a small lip, never to zero thickness.
        thick = .008+bevel_t*(.006+.010*max(0.,n.z))
        parts.append(tuple(p+n*thick))
    parts.extend(tuple(p-n*.008) for p,n,_,_ in vertices)
    faces += [tuple(x+nv for x in reversed(f)) for f in faces[:]]
    faces += [(j,i,i+nv,j+nv) for e in boundary.values() if e for i,j in (e,)]
    w = [x[2] for x in vertices]
    # Mark the shell's lowest rim witnesses separately from its exposed face.
    return parts, faces, w+w, [2 if p.z<.145 else 0 for p,_,_,_ in vertices]+[1]*nv


def create(name, host, recipe, side):
    vertices,faces,weights,tags = recipe(host,side)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices,[],faces)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    assert bm.calc_volume(signed=True)>0
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = True
    mesh.materials.append(host.data.materials[0])
    uv = mesh.uv_layers.new(name=host.data.uv_layers[0].name)
    for x in uv.uv:
        x.vector = host.data.uv_layers[0].uv[0].vector
    # Probe tags are attributes of the new meshes only.
    attr = mesh.attributes.new("fit_role","INT","POINT")
    for item,j in zip(attr.data,tags):
        item.value = j
    ob = bpy.data.objects.new(name,mesh)
    assert len(host.users_collection)==1 and len(host.modifiers)==1
    host.users_collection[0].objects.link(ob)
    ob.parent = host.parent
    ob.parent_type = host.parent_type
    ob.matrix_parent_inverse = host.matrix_parent_inverse
    ob.matrix_basis = host.matrix_basis
    orig = host.modifiers[0]
    assert orig.type=="ARMATURE" and orig.use_vertex_groups and not orig.use_bone_envelopes
    arm = ob.modifiers.new(orig.name,"ARMATURE")
    arm.object = orig.object
    arm.use_deform_preserve_volume = orig.use_deform_preserve_volume
    for bone,weight in (("foot",[1-w for w in weights]),("shin",weights)):
        if any(weight):
            vg = ob.vertex_groups.new(name=f"{bone}.{side}")
            for i,w in enumerate(weight):
                if w>0:
                    vg.add([i],w,"REPLACE")


def build():
    for side in SIDES:
        host = bpy.data.objects[pri.UPPER+side]
        create(COLLAR+side,host,collar,side)
        create(CAP+side,host,cap,side)
    bpy.context.view_layer.update()


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def frozen():
    return old.snap(ADDED)


def new_meshes():
    return {n:(old.obj(bpy.data.objects[n]),old.mesh(bpy.data.objects[n]),
               tuple(i.value for i in bpy.data.objects[n].data.attributes["fit_role"].data))
            for n in ADDED}


def data(n,dg):
    v,t = pri.evaluated(n,dg)
    eo = bpy.data.objects[n].evaluated_get(dg)
    return v,t,BVHTree.FromPolygons(v.tolist(),t.tolist(),all_triangles=True),eo


def count(a,b):
    return len(a[2].overlap(b[2]))


def signed_samples(points, surface):
    """Nearest oriented triangle signs; use only on close attachment probes."""
    results = []
    for p in points:
        q,n,_,_ = surface[2].find_nearest(p)
        results.append((Vector(p)-q).dot(n))
    return np.array(results)


def extrema(values):
    return [float(values.min()),float(values.max())]


def self_crossings(d):
    _,t,tree,_ = d
    sets = [set(f) for f in t]
    return sum(i<j and not sets[i]&sets[j] for i,j in tree.overlap(tree))


def section(n,d,upper,sole):
    v,t,_,ob = d
    tags = np.array([i.value for i in ob.data.attributes["fit_role"].data])
    # Exterior shell vertices plus triangle centroids; omit hidden return.
    if n.startswith(COLLAR):
        bands = {}
        for i in sorted(set(tags.tolist())):
            ring = v[tags==i]
            bands[str(i)] = dict(size_BU=pri.bounds(ring)["size"],
                                 upper_signed_distance_BU=extrema(signed_samples(ring,upper)))
        return bands
    outer = t[(tags[t]!=1).all(1)]
    samples = np.concatenate((v[tags!=1],v[outer].mean(1)))
    # Only the exposed panel matters for upper breakthrough. Test against
    # the exact evaluated sole deck, separately from the buried skirt.
    covered = signed_samples(samples,sole)<0
    delta = signed_samples(samples[~covered],upper)
    inner = signed_samples(v[tags==1],upper)
    return dict(exposed_samples=len(delta),
                buried_shell_samples=int(covered.sum()),
                bottom_shell_rim_to_sole_BU=extrema(signed_samples(v[tags==2],sole)),
                exposed_shell_to_upper_BU=extrema(delta),
                backing_to_upper_BU=extrema(inner))


def sample(candidate):
    row, frozen_eval = {}, {}
    sample_list = [(None,0,"RL"),*MARKS]
    for action,frame,near in sample_list:
        if action is None:
            pri.bind()
        else:
            bpy.data.objects[pri.RIG].data.pose_position = "POSE"
            review.pose(action,frame)
        dg = bpy.context.evaluated_depsgraph_get()
        poses = bpy.data.objects[pri.RIG].evaluated_get(dg)
        frozen_eval[action,frame] = [tuple(map(tuple,b.matrix)) for b in poses.pose.bones]
        boots = {n:data(n,dg) for n in (pri.SHAPES+ADDED if candidate else pri.SHAPES)}
        garments = {n:data(n,dg) for side in SIDES for n in garment_names(side)}
        visible = {o.name:data(o.name,dg) for o in bpy.context.scene.objects
                   if o.type=="MESH" and not o.hide_render
                   and o.name not in boots and o.name not in garments}
        row["Bind" if action is None else f"{action} f{frame:g} ({near})"] = item = {}
        for side, other in (("R","L"),("L","R")):
            un,sn = pri.UPPER+side,pri.SOLE+side
            u,s = boots[un],boots[sn]
            frozen_eval[action,frame].extend(q[0].tobytes().hex() for q in (u,s))
            rec = item[side] = dict(upper_garment_contacts={n:count(u,g) for n,g in garments.items()},
                                   sole_garment_contacts={n:count(s,g) for n,g in garments.items()},
                                   upper_self_crossing_non_neighbor_pairs=self_crossings(u),
                                   bare_boot_other_visible_contacts={n:dict(upper=a,sole=b)
                                       for n,x in visible.items() if (a:=count(u,x))+(b:=count(s,x))},
                                   sole_min_Z_BU=float(s[0][:,2].min()))
            if not candidate:
                continue
            rec["additions"] = {}
            for prefix in (COLLAR,CAP):
                n = prefix+side
                d = boots[n]
                hits = {gn:d[2].overlap(g[2]) for gn,g in garments.items()}
                baseline_tris = {gn:{j for _,j in u[2].overlap(g[2]) + s[2].overlap(g[2])}
                                 for gn,g in garments.items()}
                desc = rec["additions"][n] = dict(
                           contacts_with_garments={gn:len(pairs) for gn,pairs in hits.items()},
                           contacts_on_garments={gn:dict(
                               triangle_pairs=len(pairs),
                               garment_triangles_crossed=len({j for _,j in pairs}),
                               garment_triangles_also_crossed_by_bare_boot=len(
                                   {j for _,j in pairs} & baseline_tris[gn]))
                               for gn,pairs in hits.items() if pairs},
                           upper_sole_contacts={k:count(d,x) for k,x in ((un,u),(sn,s))},
                           opposite_boot_contacts={k:count(d,x) for k,x in boots.items()
                                                   if k.endswith(other)},
                           other_visible_contacts={k:c for k,x in visible.items() if (c:=count(d,x))},
                           same_boot_other_addition=count(d,boots[(CAP if prefix==COLLAR else COLLAR)+side]))
                v,t,_,_ = d
                desc["self_crossing_non_neighbor_pairs"] = self_crossings(d)
                if action is None:
                    desc["bind_bounds"] = pri.bounds(v)
                    desc["bind_topology"] = pri.topology(n,v,t)
                    desc["bind_seating"] = section(n,d,u,s)
                    if n.startswith(COLLAR):
                        tags = np.array([i.value for i in d[3].data.attributes["fit_role"].data])
                        ring = v[tags==7]
                        sock,leg = (garments[gn][2] for gn in garment_names(side)[:2])
                        wall = np.linalg.norm((v[tags==4]-ring)[:,:2],axis=1)
                        desc["bind_opening"] = dict(inner_lip_width_length_BU=np.ptp(ring,axis=0)[:2].tolist(),
                            lip_wall_radial_width_BU=[float(wall.min()),float(wall.max())],
                            minimum_ring_vertex_clearances_BU={
                                "sock":min(sock.find_nearest(p)[3] for p in ring),
                                "leg":min(leg.find_nearest(p)[3] for p in ring)})
                    else:
                        desc["max_bound_shin_weight"] = max(
                            (g.weight for v in d[3].data.vertices for g in v.groups
                             if d[3].vertex_groups[g.group].name==f"shin.{side}"),default=0.)
                elif n.startswith(CAP):
                    desc["posed_seating"] = section(n,d,u,s)
    return row, frozen_eval


def garment_names(side):
    return tuple(n+(".001" if side=="L" and i<3 else "") for i,n in enumerate(GARMENTS))


def stage(output, strict, result):
    assert digest(BASE)==LOCK
    old.load(BASE)
    lock = frozen()
    control, control_eval = sample(False)
    old.load(BASE)  # Never save diagnostic poses, views or visibility.
    build()
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(output),compress=True)
    old.load(output)
    assert frozen()==lock,"Protected source state changed"
    saved = new_meshes()
    measured, cand_eval = sample(True)
    assert control_eval==cand_eval,"Approval poses or sole/upper vertices changed"
    old.load(BASE)
    build()
    assert new_meshes()==saved,"Non-deterministic new meshes"
    tri = {s:{n:measured["Bind"][s]["additions"][n]["bind_topology"]["triangles"]
             for n in ADDED if n.endswith(s)} for s in SIDES}
    totals = {}
    for s in SIDES:
        base = 0
        for prefix in (pri.UPPER,pri.SOLE):
            mesh = bpy.data.objects[prefix+s].data
            mesh.calc_loop_triangles()
            base += len(mesh.loop_triangles)
        added = sum(tri[s].values())
        totals[s] = dict(base_visible=base,added=added,candidate_visible=base+added)
    payload = dict(control_sha256=LOCK,candidate_sha256=digest(output),
                   script_sha256=digest(Path(__file__)),blender=bpy.app.version_string,
                   saved_verified=True,rebuild_matches_saved=True,
                   addition_mesh_snapshot_sha256=pri.content_hash(saved),
                   protected_snapshots=["all original scene objects and mesh data (including both uppers, soles and hidden trim)",
                                        "armatures/rest and NLA/action state","action channels and keys",
                                        "materials and packed atlas","sockets","checked scene settings/current frame"],
                   protected_evaluated="pose bone matrices and all upper/sole world vertices equal; bind + eight native poses",
                   excluded_source_accessories=list(SOURCE_ACCESSORIES),
                   sampling_notes=("BVH triangle pairs and nearest signed point witnesses, not collision volumes, "
                                   "visible areas or playback. Source rod/net contact is recorded but excluded "
                                   "from locomotion fit (same visibility as the matched clay review)."),
                   pose_samples_at_24_fps=["Bind"]+[f"{a} f{f:g} ({s})" for a,f,s in MARKS],
                   triangle_counts_per_boot=totals,added_triangles_by_part=tri,
                   control=control,candidate=measured)
    if strict:
        validate(payload)
    result.write_text(json.dumps(payload,indent=2)+"\n")
    print(payload["candidate_sha256"])


def validate(payload):
    for row in payload["candidate"]["Bind"].values():
        for n,d in row["additions"].items():
            assert not any(d["contacts_with_garments"].values()), (n,d["contacts_with_garments"])
            assert not (set(d["other_visible_contacts"])-set(SOURCE_ACCESSORIES)), (n,d["other_visible_contacts"])
            assert not any(d["opposite_boot_contacts"].values()) and not d["same_boot_other_addition"], n
            topology = d["bind_topology"]
            assert topology["components"]==1 and topology["watertight_contiguous"], (n,topology)
            assert topology["self_crossing_non_neighbor_pairs"]==0 and topology["signed_volume_BU3"]>0, n
            assert topology["maximum_weight_sum_error"]<1e-6, n
            assert topology["minimum_triangle_area_BU2"]>1e-10, n
            if n.startswith(CAP):
                f = d["bind_seating"]
                assert f["exposed_shell_to_upper_BU"][0]>0.001 and f["backing_to_upper_BU"][1]<0., (n,f)
                assert f["bottom_shell_rim_to_sole_BU"][1]<0., (n,f)
                assert all(d["upper_sole_contacts"].values()), n
            else:
                u,s = d["upper_sole_contacts"].values()
                assert u and not s, n
                for ring in ("0","8","9"):
                    assert d["bind_seating"][ring]["upper_signed_distance_BU"][1]<0., (n,ring)
    # Native screen is a diagnostic, not a requirement that the collar fixes
    # protected garments. The cap has no inherited garment seat to preserve.
    for pose,items in payload["candidate"].items():
        if pose=="Bind":
            continue
        for row in items.values():
            for n,d in row["additions"].items():
                assert not d["self_crossing_non_neighbor_pairs"], (pose,n)
                assert not any(d["opposite_boot_contacts"].values()) and not d["same_boot_other_addition"], (pose,n)
                if n.startswith(CAP):
                    assert not any(d["contacts_with_garments"].values()), (pose,n)
                    assert not (set(d["other_visible_contacts"])-set(SOURCE_ACCESSORIES)), (pose,n)
                    assert all(d["upper_sole_contacts"].values()), (pose,n)
                    f = d["posed_seating"]
                    assert f["exposed_shell_to_upper_BU"][0]>.001 and f["backing_to_upper_BU"][1]<0., (pose,n,f)
                    assert f["bottom_shell_rim_to_sole_BU"][1]<0., (pose,n,f)


DETAILS = {
    "opening": ((.429,.115,.655),(3.1,-1.8,7.1),(600,430),.81),
    "rim": ((.429,.135,.736),(3.1,-2.9,5.4),(600,430),.87),
    "seam": ((.545,-.456,.207),(5,-4,3.3),(600,430),.84),
}


def render(directory, candidate):
    assert digest(BASE)==LOCK
    if candidate==NEW:
        recorded = json.loads((HERE/"measurements.json").read_text())
        assert digest(candidate)==recorded["candidate_sha256"] and digest(Path(__file__))==recorded["script_sha256"]
    directory.mkdir(parents=True,exist_ok=True)
    for label,path in (("control",BASE),("candidate",candidate)):
        for view,(target,direction,(w,h),span) in (pri.VIEWS | DETAILS).items():
            old.load(path)
            pri.hide_decor()
            pri.bind()
            s,cam = review.setup()
            if view in ("side","top","opening","rim","seam"):
                visible = {pri.UPPER+"L",pri.SOLE+"L",COLLAR+"L",CAP+"L"}
                if view=="rim":
                    visible.update(garment_names("L")[:2])
                for o in s.objects:
                    if o.type=="MESH" and o.name not in visible:
                        o.hide_render = True
            if view!="top":
                review.render(s,cam,directory/f"{label}-{view}.png",target,direction,w,h,span)
                continue
            review.render(s,cam,directory/f"{label}-{view}.png",target,(0,.00001,7),w,h,span)
        old.load(path)
        pri.hide_decor()
        s,cam = review.setup()
        bpy.data.objects[pri.RIG].data.pose_position = "POSE"
        for action,frame,side in MARKS:
            review.pose(action,frame)
            dg = bpy.context.evaluated_depsgraph_get()
            v,_ = pri.evaluated(pri.UPPER+side,dg)
            centre = (v.min(0)+v.max(0))/2
            sign = 1 if side=="L" else -1
            direction = (7*sign,-2 if action=="Run" else 3,.9)
            review.render(s,cam,directory/f"{label}-{action}{frame:g}.png",centre,direction,500,440,1.56)


def sheets(directory):
    from PIL import Image, ImageDraw, ImageFont
    def font(size,bold=False):
        return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans"
                                  +("-Bold" if bold else "")+".ttf",size)

    def sheet(name,title,sub,rows,width):
        im = Image.new("RGB",(2*width+54,sum(h+32 for _,_,h in rows)+117),"#1e282b")
        d = ImageDraw.Draw(im)
        def text(x,y,label,size,bold=False):
            d.text((x,y),label,font=font(size,bold),fill="#f1f3ec" if bold else "#c3d0d1")
        text(20,12,title,25,True)
        text(20,48,sub,15)
        text(20,80,"PRIMARY SHAPE 01  /  APPROVED BARE",15,True)
        text(width+34,80,"COLLAR + CAP 01  /  NEUTRAL CANDIDATE",15,True)
        y=106
        for view,label,pix in rows:
            text(20,y,label,15,True)
            for i,mode in enumerate(("control","candidate")):
                src = Image.open(directory/f"{mode}-{view}.png").convert("RGB")
                src.thumbnail((width,pix),Image.Resampling.LANCZOS)
                im.paste(src,(20+i*(width+14)+(width-src.width)//2,y+21))
            y+=pix+32
        im.save(HERE/name,optimize=True)

    sheet("neutral-orthos.png","Angler boots / neutral pass 3",
          "Bind pose · matched Blender clay · original trim hidden",
          (("front","Front  /  both boots with leg context",333),
           ("side","Outer side  /  left boot isolated, toe left",333),
           ("top","Top  /  left boot isolated, toe up",448),
           ("three-quarter","Front three-quarter  /  both boots with leg context",352)),500)
    sheet("neutral-gameplay.png","Angler boots / gameplay-distance fit",
          "Bind pose · full character · 41° camera approximation, not game capture",
          (("gameplay","Matched front oblique",445),),572)
    sheet("neutral-details.png","Angler boots / rim, wall and reinforcement",
          "Bind pose · left boot · isolated views hide garments for inspection only",
          (("rim","Padded rim / sock and leg retained",354),
           ("opening","Open throat / sock and leg hidden",354),
           ("seam","Toe overlay bevel and sole seat / garments hidden",354)),500)
    for action in ("Run","Sprint"):
        sheet(f"bent-{action.lower()}.png",f"Angler boots / {action} bent-pose screen",
              "Native clip poses · original garment contacts remain · static comparison, not motion signoff",
              [(f"{a}{f:g}",f"{a} f{f:g} / {side} boot — matched outer oblique",350)
               for a,f,side in MARKS if a==action],430)


if __name__=="__main__":
    if len(sys.argv)>1 and sys.argv[1]=="sheets":
        sheets(Path(sys.argv[2]))
        raise SystemExit
    import bpy
    import bmesh
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    import numpy as np
    sys.dont_write_bytecode = True
    sys.path[:0] = [str(HERE.parent/"primary-shape-01"),str(HERE.parent/"blockout")]
    import stage as pri
    import check as old
    import review
    pri.bpy,pri.bmesh,pri.np,pri.BVHTree = bpy,bmesh,np,BVHTree
    pri.Vector,pri.review = Vector,review
    args = sys.argv[sys.argv.index("--")+1:]
    if args[0]=="stage":
        stage(NEW,True,HERE/"measurements.json")
    elif args[0]=="trial":
        stage(Path(args[1])/"trial.blend",False,Path(args[1])/"trial.json")
    elif args[0]=="render":
        render(Path(args[1]),Path(args[2]) if len(args)>2 else NEW)
    else:
        raise ValueError(args)
