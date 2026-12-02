"""Export immutable Minnow runtime author copy; bake sampled evaluated motion.

blender -b --factory-startup -t 6 --python-exit-code 1 --python export.py \
    -- solo /path/private/scratch /path/minnow-rod.glb
blender -b --factory-startup -t 6 --python-exit-code 1 --python export.py \
    -- equipped /path/private/scratch /path/angler-minnow-fishing.glb
"""
import json
from pathlib import Path
import sys
import tempfile

import bpy
from mathutils import Matrix
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build import EQ, EQ_ROD, HANG, RIG, SHA, SOLO, SOLO_ROD, SOURCE, frame, safe_output, select_scene, sha
from glb import GLB

AUTHOR = Path(__file__).resolve().with_name("minnow-runtime-v1.blend")
AUTHOR_SHA = "78e471326ebfdb7b5b845288569799e59331be2e8db2ce6be2d7fceca7d33ae2"
PAINT = "Character • illustrated colour"
PIGMENTS = "Minnow v1 | illustrated pigments"
ATLAS = {PIGMENTS:"Minnow v1 | pigments (sRGB)", PAINT:"Angler • final painted atlas"}
C = Matrix(((1,0,0,0), (0,0,1,0), (0,-1,0,0), (0,0,0,1)))
CI = C.transposed()
CLIPS = {"Cast":(1,61), "Reel":(81,117), "Pull":(245,303)}
GATE = "Runtime | local drop/lure visibility"
TOON = {"space":"gltf-world","axis":[-.49,.73,.52],
        "threshold":.65,"dark":[.61,.63,.67],"light":[1.06,1.045,1.015],
        "atOne":[1.,1.,1.],"combine":"linear-srgb pigment multiply; unlit result"}


def material_inputs(scene):
    # Keep the portable path separate from all authoring Eevee outputs.
    used = {m for o in scene.objects if o.type=="MESH" for m in o.data.materials if m}
    for m in sorted(used,key=lambda x:x.name):
        nt = m.node_tree
        out = nt.get_output_node("ALL")
        bs = next(n for n in nt.nodes if n.type=="BSDF_PRINCIPLED")
        for n in list(nt.nodes):
            if n.type=="OUTPUT_MATERIAL" and n!=out:
                nt.nodes.remove(n)
        nt.links.new(bs.outputs["BSDF"],out.inputs["Surface"])
        if m.name in ATLAS:
            tex = next(n for n in nt.nodes if n.type=="TEX_IMAGE" and n.image.name==ATLAS[m.name])
            nt.links.new(tex.outputs["Color"], bs.inputs["Base Color"])


def static_export(scene, scratch):
    material_inputs(scene)
    # The stock exporter grounds armatures at bind and can reset the custom
    # properties feeding the visibility drivers while building its tree.
    # Emit all eight meshes unconditionally; the writer supplies the STEP
    # channel later. Restore the drivers before evaluating any source poses.
    hidden = []
    if proxy := scene.objects.get(HANG):
        for o in proxy.children:
            for driver in o.animation_data.drivers:
                if driver.data_path in {"hide_viewport","hide_render"}:
                    hidden.append((driver,driver.mute))
                    driver.mute = True
            o.hide_viewport = o.hide_render = False
    # glTF uses additive deltas from a single Basis. Blender's stock writer
    # subtracts Basis irrespective of each key's relative reference. The four
    # left fingers use corrective variants relative to their static curls, so
    # rebase their exported vertices in memory, not the accepted author file.
    def coords(block):
        a=np.empty(len(block.points)*3,np.float32)
        block.points.foreach_get("co",a)
        return a
    rebased=[]
    seen=set()
    for o in scene.objects:
        if o.type!="MESH" or not o.data.shape_keys or o.data in seen:
            continue
        seen.add(o.data)
        blocks=o.data.shape_keys.key_blocks
        basis=blocks[0]
        original={k.name:coords(k) for k in blocks}
        for k in list(blocks)[1:]:
            ref=k.relative_key
            if ref==basis:
                continue
            raw=original[k.name]
            k.points.foreach_set("co", original[basis.name]+(raw-original[ref.name]))
            k.relative_key=basis
            rebased.append((k,ref,raw))
        o.data.update()
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action="DESELECT")
    for o in scene.objects:
        assert o.type in {"EMPTY","MESH","ARMATURE"}
        o.select_set(True)
        assert o.select_get(), o.name
    p = scratch/"static.glb"
    assert not p.exists()
    bpy.ops.export_scene.gltf(filepath=str(p), export_format="GLB", use_selection=True,
                              use_active_scene=True, export_yup=True,
                              export_animations=False, export_apply=False,
                              export_cameras=False, export_lights=False,
                              export_def_bones=False, export_leaf_bone=False,
                              export_rest_position_armature=True,
                              export_morph=True, export_morph_normal=True,
                              export_all_influences=True, export_image_format="AUTO")
    for driver,state in hidden:
        driver.mute = state
    for k,ref,raw in rebased:
        k.points.foreach_set("co",raw)
        k.relative_key=ref
    print("Rebased non-Basis morph deltas for glTF:",len(rebased),flush=True)
    frame(scene,2)
    frame(scene,1)
    return GLB(p)


def names(doc):
    out = {}
    for i,n in enumerate(doc["nodes"]):
        name = n["name"]
        assert name not in out,name
        out[name] = i
    return out


def patch_materials(glb):
    d = glb.doc
    for m in d["materials"]:
        name = m["name"]
        if name in ATLAS:
            pbr = m["pbrMetallicRoughness"]
            tex = d["textures"][pbr["baseColorTexture"]["index"]]
            img = d["images"][tex["source"]]
            im = bpy.data.images[ATLAS[name]]
            assert glb.view(img["bufferView"]) == im.packed_file.data, name
            assert im.colorspace_settings.name == "sRGB"
        if name.startswith("Minnow v1 |"):
            m["extras"] = {"minnowApprovedToonV1":TOON}
        if name == PAINT:
            m.setdefault("extensions",{})["KHR_materials_unlit"] = {}
            m.pop("normalTexture",None)
            m.pop("occlusionTexture",None)
            m.pop("emissiveTexture",None)
            m.pop("emissiveFactor",None)
            ext = d.setdefault("extensionsUsed",[])
            if "KHR_materials_unlit" not in ext:
                ext.append("KHR_materials_unlit")


def components(m):
    t,q,s = m.decompose()
    q.normalize()
    assert max(abs(v-1.) for v in s)<1e-5, list(s)
    return tuple(t), (q.x,q.y,q.z,q.w)


def times(label):
    first,last = CLIPS[label]
    # Higher temporal resolution for the wrist splices and the rapid release/
    # follow-through. Retain exact dyadic scene subframes for evaluation.
    windows = {"Cast":[(first,last,8),(24,38,32),(39,53,32)],
               "Reel":[(first,last,16)],
               "Pull":[(first,last,16),(250,255,128),(255,287,32),(287,294,128),
                       (299,last,128)  # Subframe fingertip re-dock; preserve the stock contact path.
                       ]}[label]
    return sorted({i/step for a,b,step in windows for i in range(a*step,b*step+1)})


def collect(glb, scene):
    d = glb.doc
    ns = names(d)
    parents = {k:i for i,o in enumerate(d["nodes"]) for k in o.get("children",[])}
    rig = scene.objects[RIG]
    bones = {ns[b.name]:b.name for b in rig.pose.bones}
    driven = [rig, *(o for o in scene.objects[EQ_ROD].children_recursive
                     if o.type=="EMPTY" and o.animation_data and len(o.animation_data.drivers))]
    world_obj = {ns[o.name]:o for o in driven}
    assert len(driven) == 8, [o.name for o in driven]
    node_indices = sorted(bones.keys() | world_obj.keys())
    shape_objs = {}
    for i,n in enumerate(d["nodes"]):
        if "mesh" not in n:
            continue
        if targets := d["meshes"][n["mesh"]].get("extras",{}).get("targetNames",[]):
            o = scene.objects[n["name"]]
            assert list(o.data.shape_keys.key_blocks.keys())[1:] == targets,(o.name,targets)
            shape_objs[i] = (o,targets)

    def world(i, ws, e_rig, dg):
        if i in ws:
            return ws[i]
        if i in bones:
            m = e_rig.matrix_world @ e_rig.pose.bones[bones[i]].matrix @ C
        else:
            m = scene.objects[d["nodes"][i]["name"]].evaluated_get(dg).matrix_world
        ws[i] = m
        return m

    baked = {}
    for label in CLIPS:
        ts = times(label)
        tracks = {(i,p):[] for i in node_indices for p in ("translation","rotation")}
        tracks.update({(i,"weights"):[] for i in shape_objs})
        vis = []
        for f in ts:
            frame(scene,f)
            dg = bpy.context.evaluated_depsgraph_get()
            e = rig.evaluated_get(dg)
            ws = {}
            for i in node_indices:
                m = world(i,ws,e,dg)
                if i in parents:
                    m = world(parents[i],ws,e,dg).inverted() @ m
                t,q = components(C @ m @ CI)
                tracks[i,"translation"].append(t)
                qs = tracks[i,"rotation"]
                if qs and sum(a*b for a,b in zip(q,qs[-1]))<0:
                    q = tuple(-x for x in q)
                qs.append(q)
            for i,(o,targets) in shape_objs.items():
                blocks = o.evaluated_get(dg).data.shape_keys.key_blocks
                tracks[i,"weights"].append([blocks[k].value for k in targets])
            vis.append({o.evaluated_get(dg).hide_render for o in scene.objects[HANG].children})
        assert all(v=={label=="Cast" and f>=31 or label!="Cast"} for f,v in zip(ts,vis)), label
        baked[label] = (ts,tracks)
        print(label,len(ts),"evaluated poses", flush=True)
    return baked


def attach_gate(d):
    ns = names(d)
    proxy = d["nodes"][ns[HANG]]
    assert len(proxy["children"]) == 8
    i = len(d["nodes"])
    d["nodes"].append({"name":GATE,"children":proxy["children"],"scale":[1,1,1]})
    proxy["children"] = [i]
    return i


def animate(glb, scene):
    d = glb.doc
    baked = collect(glb,scene)
    gate = attach_gate(d)
    defaults = baked["Cast"][1]
    # Set a usable initial Cast-ready pose without touching bind matrices.
    for (i,p),vs in defaults.items():
        d["nodes"][i][p] = list(vs[0])
    d["animations"] = []
    for label,(fs,tracks) in baked.items():
        first,last = CLIPS[label]
        duration = (last-first)/24
        samplers, channels, clocks = [], [], {}

        def track(i,p,ts,vs,interp):
            assert ts[0]==0. and ts[-1]==duration
            ts = tuple(ts)
            if ts not in clocks:
                clocks[ts] = glb.add(ts,"SCALAR",bounds=True)
            output = glb.add(np.asarray(vs).ravel() if p=="weights" else vs,
                             {"weights":"SCALAR","translation":"VEC3",
                              "rotation":"VEC4","scale":"VEC3"}[p])
            channels.append({"sampler":len(samplers),"target":{"node":i,"path":p}})
            samplers.append({"input":clocks[ts],"output":output,"interpolation":interp})

        for (i,p),vs in tracks.items():
            if label=="Reel":
                a,b = np.array(vs[0]),np.array(vs[-1])
                signed = -a if p=="rotation" and a@b<0 else a
                assert np.max(np.abs(signed-b)) < 2e-5, (d["nodes"][i]["name"],p)
                vs[-1] = signed.tolist()
            # Reduce fully constant tracks to two keys; do not omit a track
            # even when it matches base, because arbitrary clip jumps reset it.
            same = np.max(np.abs(np.asarray(vs)-np.asarray(vs[0]))) < 1e-7
            track(i,p,[0.,duration] if same else [(f-first)/24 for f in fs],
                  [vs[0],vs[-1]] if same else vs,"LINEAR")
        track(gate,"scale",[0.,1.25,duration] if label=="Cast" else [0.,duration],
              [(1,1,1),(0,0,0),(0,0,0)] if label=="Cast" else [(0,0,0),(0,0,0)],"STEP")
        d["animations"].append({"name":label,"samplers":samplers,"channels":channels,
                                "extras":{"sourceFrames":[first,last],"sourceFps":24,
                                          "loop":label=="Reel",**({"localLureHandoff":1.25} if label=="Cast" else {})}})


def inventory(glb,root):
    d = glb.doc
    assert not (d.get("cameras") or "KHR_lights_punctual" in d.get("extensionsUsed",[]))
    assert all("uri" not in i for i in [*d["images"],*d["buffers"]])
    ns = names(d)
    def walk(i):
        yield i
        for child in d["nodes"][i].get("children",[]):
            yield from walk(child)
    parts = {}
    for i in walk(ns[root]):
        n = d["nodes"][i]
        if "mesh" not in n:
            continue
        ps = d["meshes"][n["mesh"]]["primitives"]
        assert len(ps)==1 and ps[0].get("mode",4)==4
        p, = ps
        count = d["accessors"][p["indices"]]["count"]
        material = d["materials"][p["material"]]["name"]
        assert count%3==0 and material.startswith("Minnow v1 |")
        assert ("TEXCOORD_0" in p["attributes"]) == (material==PIGMENTS), n["name"]
        parts[n["name"]] = {"node":i,"mesh":n["mesh"],"triangles":count//3,"material":material}
    assert len(parts)==39 and len({p["material"] for p in parts.values()})==4
    total = sum(p["triangles"] for p in parts.values())
    assert 1200 <= total <= 2000
    return {"rod_triangles":total,"parts":parts}


def main(mode, scratch, out):
    assert mode in {"solo","equipped"}
    out = safe_output(out)
    assert sha(SOURCE)==SHA and sha(AUTHOR)==AUTHOR_SHA
    bpy.ops.wm.open_mainfile(filepath=str(AUTHOR),load_ui=False)
    solo = mode=="solo"
    s = select_scene(SOLO if solo else EQ)
    with tempfile.TemporaryDirectory(prefix="gltf-",dir=scratch) as tmp:
        glb = static_export(s,Path(tmp))
        patch_materials(glb)
        if not solo:
            animate(glb,s)
        d = glb.doc
        d["asset"]["extras"] = {"sourceSHA256":SHA,"authorSHA256":AUTHOR_SHA,"up":"+Y"}
        report = inventory(glb,SOLO_ROD if solo else EQ_ROD)
        glb.write(out)
        report.update({"sha256":sha(out),"bytes":out.stat().st_size})
        print("INVENTORY", json.dumps(report,ensure_ascii=False), flush=True)
    assert sha(SOURCE)==SHA and sha(AUTHOR)==AUTHOR_SHA


if __name__=="__main__":
    main(*sys.argv[sys.argv.index("--")+1:])
