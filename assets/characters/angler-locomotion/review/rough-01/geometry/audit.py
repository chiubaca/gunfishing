"""Read-only baseline audit. Blender 4.5: blender -b --factory-startup --python-exit-code 1 --python <this file> -- [--stills]"""
import csv
from collections import Counter
import codecs
import gzip
import math
from pathlib import Path
import struct
import json
import subprocess
import sys
import tempfile

import bpy as b
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
import numpy as np

OUT = Path(__file__).resolve().parent
ASSET = OUT.parents[2]
RANGES = {"Walk": 32, "Run": 16, "Sprint": 12}
FLOORS = (0, .006)  # movement demo main platform and its inset surface
EPS = .00001
Z_UP = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
# Less chance of counting an edge hit twice than a cardinal ray.
RAY = Vector((.819, .329, .467)).normalized()
GROUPS = {"05": "Arms and gloves", "06": "Shorts and utility belt", "07": "Legs and trail boots"}


def side(o):
    names = [g.name for g in o.vertex_groups]
    return next((n[-1] for n in names if n.endswith((".R", ".L"))), "")


def parts(objects, starts, limb=""):
    return [o.name for o in objects if o.name.startswith(starts) and (not limb or side(o) == limb)]


class Shape:
    def __init__(self, points, triangles, closed):
        self.points = points
        self.bvh = BVHTree.FromPolygons(points, triangles, all_triangles=True)
        self.closed = closed
        self.array = np.array(points)
        self.low = self.array.min(axis=0)
        self.high = self.array.max(axis=0)

    def contains(self, p):
        count = 0
        q = p
        while (hit := self.bvh.ray_cast(q, RAY)[0]) is not None:
            count += 1
            q = hit + RAY * EPS
        return count % 2

    def deepest_vertex_of(self, other):
        """A sampled depth, not a maximum penetration for the continuous surface."""
        best, where = 0., None
        if self.closed:
            mask = np.all((other.array > self.low) & (other.array < self.high), axis=1)
            for vert in (other.points[i] for i in np.flatnonzero(mask)):
                _, _, _, distance = self.bvh.find_nearest(vert)
                if distance > max(best, EPS) and self.contains(vert):
                    best, where = distance, vert
        return best, where


class Export:
    """Rebuild exported skinned positions at exact glTF channel times (Three.js-style SLERP)."""
    def __init__(self, objects):
        raw = (ASSET / "export/angler-locomotion.glb").read_bytes()
        length = struct.unpack_from("<I", raw, 12)[0]
        self.doc = json.loads(raw[20:20+length])
        self.buf = raw[28+length:]
        self.nodes = self.doc["nodes"]
        skin, = self.doc["skins"]
        self.joints = skin["joints"]
        self.inverse = self.access(skin["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1)
        self.parent = {ch: i for i, n in enumerate(self.nodes) for ch in n.get("children", [])}
        self.anim = {}
        for clip in self.doc["animations"]:
            channels = []
            for channel in clip["channels"]:
                sample = clip["samplers"][channel["sampler"]]
                node, path = (channel["target"][k] for k in ("node", "path"))
                mode = sample.get("interpolation", "LINEAR")
                assert mode in ("STEP", "LINEAR")
                channels.append((node, path, self.access(sample["input"]).ravel(),
                                 self.access(sample["output"]), mode))
            self.anim[clip["name"]] = channels
        bind = {}
        for name in GROUPS.values():
            node = next(n for n in self.nodes if n["name"] == name)
            prim, = self.doc["meshes"][node["mesh"]]["primitives"]
            assert node["skin"] == 0 and not {"rotation", "translation", "scale", "matrix"} & node.keys()
            xyz, j, w = (self.access(prim["attributes"][key]) for key in ("POSITION", "JOINTS_0", "WEIGHTS_0"))
            tree = KDTree(len(xyz))
            for i, v in enumerate(xyz):
                tree.insert(Z_UP @ Vector(v), i)
            tree.balance()
            # Weld only for triangle identity; UV/normal splits must carry the same
            # positions and weights. Keep the GLB vertex arrays otherwise untouched.
            identity = {}
            weld = []
            for v, indices, weights in zip(xyz, j, w):
                key = (tuple(v), tuple(sorted((k, a) for k, a in zip(indices, weights) if a > 0)))
                weld.append(identity.setdefault(key, len(identity)))
            tris = {tuple(sorted(weld[idx] for idx in tri))
                    for tri in self.access(prim["indices"]).reshape(-1, 3)}
            bind[name] = (tree, xyz, j, w, weld, tris)
        self.data = {}
        max_dist, max_weights = 0., 0.
        triangle_count = 0
        for o in objects:
            tree, xyz, j, w, weld, tris = bind[GROUPS[o.users_collection[0].name[:2]]]
            rows = []
            for v in o.data.vertices:
                expected = {o.vertex_groups[g.group].name: g.weight for g in v.groups if g.weight > EPS}
                total = sum(expected.values())
                expected = {n: weight/total for n, weight in expected.items()}

                def weight_error(k):
                    got = {self.nodes[self.joints[int(t)]]["name"]: a for t, a in zip(j[k], w[k]) if a > EPS}
                    return sum(abs(expected.get(n, 0.) - got.get(n, 0.)) for n in expected.keys() | got.keys())

                nearby = tree.find_range(o.matrix_world @ v.co, .00002)
                assert nearby, (o.name, v.index)
                _, k, distance = min(nearby, key=lambda hit: (weight_error(hit[1]), hit[2], hit[1]))
                max_dist, max_weights = max(max_dist, distance), max(max_weights, weight_error(k))
                rows.append(k)
            for tri in o.data.loop_triangles:
                assert tuple(sorted(weld[rows[i]] for i in tri.vertices)) in tris, (o.name, tri.index)
                triangle_count += 1
            self.data[o.name] = (np.c_[xyz[rows], np.ones(len(rows))], j[rows], w[rows])
        assert max_dist < .00002 and max_weights < .00002, (max_dist, max_weights)
        print(f"GLB bind mapping: {sum(len(v[0]) for v in self.data.values())} points; "
              f"{triangle_count} triangles verified; max position delta {max_dist:.8g}, "
              f"max L1 weight delta {max_weights:.8g}", flush=True)

    def access(self, index):
        a = self.doc["accessors"][index]
        view = self.doc["bufferViews"][a["bufferView"]]
        dtype = np.dtype({5126: "<f4", 5121: "u1", 5123: "<u2"}[a["componentType"]])
        width = {"SCALAR": 1, "VEC3": 3, "VEC4": 4, "MAT4": 16}[a["type"]]
        assert not a.get("sparse") and not a.get("normalized") and "byteStride" not in view
        return np.frombuffer(self.buf, dtype=dtype, count=a["count"]*width,
                             offset=view.get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(-1, width)

    @staticmethod
    def quaternion(xyzw):
        return Quaternion((xyzw[3], *xyzw[:3]))

    def positions(self, name, f):
        t = (f - 1) / 24
        local = [{k: n[k] for k in ("translation", "rotation", "scale") if k in n} for n in self.nodes]
        for node, path, times, keys, mode in self.anim[name]:
            i = int(np.searchsorted(times, t, side="right")) - 1
            i = max(0, i)
            values = keys[i]
            if mode == "LINEAR" and i + 1 < len(times):
                a = float((t - times[i]) / (times[i + 1] - times[i]))
                if path == "rotation":
                    q = self.quaternion(values).slerp(self.quaternion(keys[i + 1]), a)
                    values = (q.x, q.y, q.z, q.w)
                else:
                    values = (1-a)*values + a*keys[i+1]
            local[node][path] = values
        world = {}

        def joint(i):
            if i not in world:
                n = local[i]
                mat = Matrix.LocRotScale(Vector(n.get("translation", (0, 0, 0))),
                                         self.quaternion(n.get("rotation", (0, 0, 0, 1))),
                                         Vector(n.get("scale", (1, 1, 1))))
                world[i] = joint(self.parent[i]) @ mat if i in self.parent else mat
            return world[i]

        mat = np.array([Z_UP @ joint(j) for j in self.joints]) @ self.inverse
        return {o: [Vector(v) for v in np.einsum("vk,vkij,vj->vi", w, mat[j], p)[:, :3]]
                for o, (p, j, w) in self.data.items()}


def fmt(x):
    return f"{x:.6f}"


def audit(groups, objects, topology, scene, rig, export):
    def shapes(points):
        return {name: Shape(points[name], *topology[name]) for name in points}

    with ((OUT / "clearance.csv").open("w", newline="") as file,
          (OUT / "crossings.csv.gz").open("wb") as raw,
          gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as zipped):
        detail = codecs.getwriter("utf-8")(zipped)
        metrics, events = csv.writer(file), csv.writer(detail)
        metrics.writerow(["geometry", "clip", "frame", "L_sole_min_z", "R_sole_min_z",
                          "L_boot_min_z", "R_boot_min_z", "boot_X_gap_lower_bound",
                          "L_boot_vertices_below_0", "R_boot_vertices_below_0",
                          "L_boot_vertices_below_0.006", "R_boot_vertices_below_0.006",
                          "max_source_export_vertex_delta"])
        events.writerow(["geometry", "clip", "frame", "test", "part_A", "part_B", "crossing_tri_pairs",
                         "A_vertex_inside_B_depth", "B_vertex_inside_A_depth", "deeper_vertex_x",
                         "deeper_vertex_y", "deeper_vertex_z"])

        def measure(origin, clip, f, points, delta=None):
            geo = shapes(points)
            boots = {s: np.concatenate([geo[n].array for n in groups["boot " + s]]) for s in "LR"}
            soles = {s: next(n for n in groups["boot " + s] if n.startswith("Sole")) for s in "LR"}
            metrics.writerow([origin, clip, f, *(fmt(geo[soles[s]].low[2]) for s in "LR"),
                              *(fmt(boots[s][:, 2].min()) for s in "LR"),
                              fmt(boots["L"][:, 0].min() - boots["R"][:, 0].max()),
                              *(int(np.sum(boots[s][:, 2] < floor-EPS)) for floor in FLOORS for s in "LR"),
                              "" if delta is None else fmt(delta)])
            comparisons = [("opposite boots", groups["boot L"], groups["boot R"])]
            for s in "LR":
                comparisons += [(f"{s} hand/arm vs {target}", groups["hand " + s], groups[target])
                                for target in ("sheath R", "case L", "shorts", "thighs", "other belt trim")]
                comparisons += [(f"{s} wrist join/control", groups["distal " + s], groups["wrist " + s]),
                                (f"{s} boot assembly/control", groups["main boot " + s], groups["sole " + s]),
                                (f"{s} shorts cuff/control", groups["cream " + s], groups["denim"]),
                                (f"{s} thigh joins/control", groups["knee " + s], groups["cream " + s] + groups["denim"])]
            for test, p, q in comparisons:
                for na in p:
                    for nb in q:
                        a, b_ = geo[na], geo[nb]
                        if np.any(a.high < b_.low) or np.any(b_.high < a.low):
                            continue
                        hits = len(a.bvh.overlap(b_.bvh))
                        da, pa = b_.deepest_vertex_of(a)
                        db, pb = a.deepest_vertex_of(b_)
                        if hits or da or db:
                            at = pa if da >= db else pb
                            events.writerow([origin, clip, f, test, na, nb, hits,
                                             fmt(da) if b_.closed else "", fmt(db) if a.closed else "",
                                             *(map(fmt, at) if at is not None else ("", "", ""))])

        def source_positions():
            dg = b.context.evaluated_depsgraph_get()
            result = {}
            for o in objects:
                evaluated = o.evaluated_get(dg)
                result[o.name] = [evaluated.matrix_world @ v.co for v in evaluated.data.vertices]
            return result

        rig.data.pose_position = "REST"
        b.context.view_layer.update()
        measure("source", "bind", 0, source_positions())
        rig.data.pose_position = "POSE"
        for name, length in RANGES.items():
            rig.animation_data.action = b.data.actions[name]
            for i in range(length*4+1):
                f = 1 + i/4
                scene.frame_set(int(f), subframe=f-int(f))
                source = source_positions()
                glb = export.positions(name, f)
                delta = max(float(np.max(np.linalg.norm(np.array(source[o]) - np.array(glb[o]), axis=1))) for o in source)
                measure("source", name, f, source)
                measure("GLB", name, f, glb, delta)
            print(f"Measured {name}: {length*4+1} poses each from source and GLB", flush=True)


def stills(scene, rig, export, topology):
    """Use the demo lens/heading on context panels; measure/mark GLB witnesses on the closeups."""
    # Scene-only adjustments. Geometry for every measured part comes from the rendered clip's
    # exported skinning; the unmeasured body parts serve as context using the source action.
    for o in scene.objects:
        if o.type == "MESH":
            o.hide_render = o.parent != rig
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.eevee.taa_render_samples = 16
    scene.render.use_freestyle = False
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = 720, 420, 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "Standard"
    for mat in {m for o in scene.objects if o.type == "MESH" and o.parent == rig for m in o.data.materials}:
        ns = mat.node_tree.nodes
        tex = next(n for n in ns if n.type == "TEX_IMAGE")
        emit = ns.new("ShaderNodeEmission")
        mat.node_tree.links.new(tex.outputs["Color"], emit.inputs["Color"])
        mat.node_tree.links.new(emit.outputs[0], next(n for n in ns if n.type == "OUTPUT_MATERIAL").inputs["Surface"])

    def flat_material(name, rgb):
        m = b.data.materials.new(name)
        m.use_nodes = True
        emit = m.node_tree.nodes.new("ShaderNodeEmission")
        emit.inputs[0].default_value = (*rgb, 1)
        m.node_tree.links.new(emit.outputs[0], m.node_tree.nodes["Material Output"].inputs["Surface"])
        return m

    b.ops.mesh.primitive_plane_add(size=200, location=(0, 0, .006))
    ground = b.context.object
    ground.data.materials.append(flat_material("Audit | inset floor", (.694, .578, .342)))
    # No terrain ornamentation, shadows or lines in closeups to avoid false contact cues.
    scene.world.use_nodes = True
    scene.world.node_tree.nodes.get("Background").inputs["Color"].default_value = (.28, .36, .40, 1)
    cam = scene.camera
    cam.data.sensor_fit = "VERTICAL"
    cam.data.sensor_height = 24

    def game_view(heading):
        if heading == "Reset":
            yaw = -math.pi/2
            offset, target = Vector((.8, 7.64, 11)), Vector((-4.4, .64, 0))
        else:
            yaw = math.atan2(6, 9.7) + {"S+D": math.pi/4, "D": math.pi/2, "S+A": -math.pi/4}[heading]
            offset, target = Vector((6, 6.8, 9.7)), Vector((0, 1.96, 0))
        rotate = Matrix.Rotation(-yaw, 3, "Y")
        return Z_UP @ (rotate @ offset), Z_UP @ (rotate @ target)

    def set_pose(clip, f):
        rig.animation_data.action = b.data.actions[clip]
        scene.frame_set(int(f), subframe=f-int(f))
        points = export.positions(clip, f)
        for n, xyz in points.items():
            o = b.data.objects[n]
            inv = o.matrix_world.inverted()
            for v, p in zip(o.data.vertices, xyz):
                v.co = inv @ p
            o.data.update()
            for mod in o.modifiers:
                mod.show_render = mod.show_viewport = False
        return points

    def mark_for(points, witness):
        if witness == "floor.R":
            p = min(points["Sole • moulded arch notch .R"], key=lambda v: v.z)
            return [(p, "magenta"), (Vector((p.x, p.y, .006)), "cyan")]
        if witness:
            a, b_ = (Shape(points[n], *topology[n]) for n in witness)
            _, p = b_.deepest_vertex_of(a)
            assert p is not None
            return [(p, "magenta"), (b_.bvh.find_nearest(p)[0], "cyan")]
        return []

    def view(tmp, clip, f, label, note, *, heading=None, aim=None, axis=None, scale=None, witness=None):
        points = set_pose(clip, f)
        if heading:
            cam.location, aim = game_view(heading)
            cam.data.type = "PERSP"
            cam.data.lens = .5 * cam.data.sensor_height / math.tan(math.radians(41)/2)
        else:
            assert aim is not None and axis and scale
            aim = Vector(aim)
            cam.location = aim + Vector(axis).normalized()*10
            cam.data.type = "ORTHO"
            cam.data.ortho_scale = scale
        cam.rotation_euler = (aim-cam.location).to_track_quat("-Z", "Y").to_euler()
        b.context.view_layer.update()
        flags = []
        for p, color in mark_for(points, witness):
            q = world_to_camera_view(scene, cam, p)
            flags.append((q.x, 1-q.y, color))
        guide = []
        if witness == "floor.R":
            heel = min(points["Sole • moulded arch notch .R"], key=lambda p: p.z)
            for y in (-.72, .77):
                q = world_to_camera_view(scene, cam, Vector((heel.x, y, .006)))
                guide.append((q.x, 1-q.y))
        scene.render.filepath = str(Path(tmp) / f"{len(panels):03}.png")
        panels.append((scene.render.filepath, label, note, flags, guide))
        b.ops.render.render(write_still=True)

    def sheet(tmp, fname, title, footnote):
        payload = json.dumps([fname, title, footnote, panels], ensure_ascii=False)
        subprocess.run(["python3", "-c", SHEET, str(OUT), payload], check=True)
        panels.clear()

    with tempfile.TemporaryDirectory(prefix="angler-audit-", dir="/tmp/opencode") as tmp:
        panels = []
        # Different existing gameplay headings; the camera stays the same in gameplay.
        a = ("Digit 3 • tip.001", "Denim • joined seat and inseam")
        c = ("Thumb • exposed tip", "Utility sheath • pouch")
        view(tmp, "Walk", 27.5, "Walk f27.50  |  gameplay S+A", "R supports; L swings. L fingertips disappear beside the case.", heading="S+A")
        view(tmp, "Walk", 27.5, "Walk f27.50  |  L-side close-up", "L digit 3 tip inside denim: 0.185 units at the sampled vertex.",
             aim=(.52, -.18, 1.57), axis=(1, -.05, .10), scale=1.60, witness=a)
        view(tmp, "Walk", 23.75, "Walk f23.75  |  gameplay S+D", "R supports; L swings. R thumb/palm pass through the sheath.", heading="S+D")
        view(tmp, "Walk", 23.75, "Walk f23.75  |  R-front close-up", "R thumb inside pouch: 0.091 units at the sampled vertex.",
             aim=(-.59, -.20, 1.63), axis=(-1, -.5, .12), scale=1.52, witness=c)
        sheet(tmp, "hands.jpg", "WALK | visible hand-to-gear and hand-to-shorts intersections",
              "Magenta = sampled inside vertex (shown through mesh); cyan = nearest target surface. GLB poses, platform isolated.")

        view(tmp, "Walk", 13, "Walk f13  |  gameplay D", "L support; R swing. Boot silhouettes overlap, surfaces do not.", heading="D")
        view(tmp, "Walk", 13, "Walk f13  |  front diagnostic", "L/R lateral surface gap at least 0.152; R sole is 0.210 high.",
             aim=(0, 0, .44), axis=(0, -1, .2), scale=1.96)
        view(tmp, "Walk", 17, "Walk f17  |  gameplay D", "R heel arrives; L toes still load. No boot-on-boot intersection.", heading="D")
        view(tmp, "Walk", 17, "Walk f17  |  front diagnostic", "Both soles touch nominal z=0; lateral gap at least 0.098.",
             aim=(0, 0, .43), axis=(0, -1, .2), scale=1.96)
        view(tmp, "Sprint", 7.5, "Sprint f7.50  |  gameplay S+D", "R support after landing; L swing is clear. Heel dips between keys.", heading="S+D")
        view(tmp, "Sprint", 7.5, "Sprint f7.50  |  R side, near floor level", "GLB heel minimum z=-0.0195 (0.0255 below inset at z=0.006).",
             aim=(-.43, 0, .265), axis=(-1, .13, .014), scale=1.56, witness="floor.R")
        sheet(tmp, "boots.jpg", "BOOTS | Walk projection controls and deepest GLB floor dip",
              "Magenta = lowest heel vertex (behind plane); cyan = matching inset surface point. Far-field camera uses 41° vertical FOV.")

        view(tmp, "Walk", 18, "Held Walk f18  |  gameplay Reset", "No dedicated idle. Both boots bear on nominal ground; hands clear.", heading="Reset")
        view(tmp, "Walk", 18, "Held Walk f18  |  front diagnostic", "No hand/outfit hits; same wrist and sole joins as bind control.",
             aim=(0, -.045, 1.24), axis=(0, -1, .05), scale=3.52)
        sheet(tmp, "held-control.jpg", "HELD WALK f18 | baseline standing control",
              "Reset view matches the landscape demo camera/heading (model and inset platform only). Diagnostic view is orthographic.")


SHEET = r"""
import json, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
fname, heading, footnote, panels = json.loads(sys.argv[2])
w, h, top, cap = 720, 420, 67, 66
sheet = Image.new("RGB", (2*w, top+(h+cap)*(len(panels)//2)+50), "#1c2732")
draw = ImageDraw.Draw(sheet)
def font(size, bold=False):
    return ImageFont.truetype("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf", size)
draw.text((19, 16), heading, font=font(25, True), fill="#f7e9c5")
for i, (p, label, note, flags, guide) in enumerate(panels):
    x, y = (i%2)*w, top+(i//2)*(h+cap)
    sheet.paste(Image.open(p).convert("RGB"), (x, y))
    if guide:
        ends = [(x+xx*w,y+yy*h) for xx,yy in guide]
        draw.line(ends, fill="#283944", width=3)
        draw.line(ends, fill="#b3fcff", width=1)
    xy = [(round(x+xx*w),round(y+yy*h)) for xx,yy,_ in flags]
    if len(xy) == 2:
        draw.line(xy, fill="black", width=3)
        draw.line(xy, fill="white", width=1)
    for (xx,yy), (_,_,color) in reversed(list(zip(xy,flags))):
        r = 5
        draw.ellipse((xx-r, yy-r, xx+r, yy+r), fill=color, outline="#231c24", width=1)
    draw.text((x+19, y+h+8), label, font=font(19, True), fill="#f7e9c5")
    draw.text((x+19, y+h+34), note, font=font(16), fill="#dde6e8")
draw.text((19, sheet.height-34), footnote, font=font(17), fill="#dde6e8")
sheet.save(Path(sys.argv[1])/fname, quality=92, subsampling=0)
"""


def main():
    b.ops.wm.open_mainfile(filepath=str(ASSET / "source/angler-locomotion.blend"))
    scene = b.context.scene
    rig = b.data.objects["Angler | skeleton"]
    objects = [o for o in scene.objects if o.type == "MESH" and o.parent == rig
               and o.users_collection[0].name[:2] in GROUPS]
    groups = {}
    for s in "LR":
        groups["distal " + s] = parts(objects, ("Fingerless palm", "Digit", "Thumb"), s)
        groups["wrist " + s] = parts(objects, ("Glove • squared", "Arm • bending"), s)
        groups["hand " + s] = groups["distal " + s] + groups["wrist " + s]
        groups["cream " + s] = parts(objects, "Turned cream cuff", s)
        groups["knee " + s] = parts(objects, "Leg • knee flex", s)
        groups["boot " + s] = parts(objects, ("Boot", "Sole"), s)
        groups["main boot " + s] = parts(objects, ("Boot upper", "Boot Cuff"), s)
        groups["sole " + s] = parts(objects, "Sole", s)
    groups["sheath R"] = parts(objects, "Utility sheath")
    groups["case L"] = parts(objects, "Tackle case")
    groups["denim"] = parts(objects, "Denim")
    groups["shorts"] = groups["denim"] + groups["cream L"] + groups["cream R"]
    groups["thighs"] = groups["knee L"] + groups["knee R"]
    groups["other belt trim"] = parts(objects, ("Utility belt", "Buckle", "Belt •", "Pouch •"))
    objects = [o for o in objects if any(o.name in names for names in groups.values())]
    topology = {}
    for o in objects:
        o.data.calc_loop_triangles()
        closed = set(Counter(k for p in o.data.polygons for k in p.edge_keys).values()) == {2}
        topology[o.name] = ([tuple(t.vertices) for t in o.data.loop_triangles], closed)
    export = Export(objects)
    if "--stills-only" not in sys.argv:
        audit(groups, objects, topology, scene, rig, export)
    if "--stills" in sys.argv or "--stills-only" in sys.argv:
        stills(scene, rig, export, topology)


if __name__ == "__main__":
    main()
