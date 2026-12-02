"""Pack untouched paired renders, and measure camera-side boundaries in context."""
from collections import Counter
import gzip
import importlib.util
import json
from pathlib import Path
import shutil
import sys

import numpy as np
from PIL import Image, ImageDraw

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
A = HERE.parents[1]
WORK = A/"review/rough-cast-outer-hem/worker"
JPEG = A.parents[2]/"concept art/minnow-rod/angler-minnow-cast-disjointed-arm-gameplay.jpg"
JPEG_PIN = "62e1ffaf23edc2cbdba7e69cc75e664c27e340f8bc2ea0659afd913e460a115d"
ROLES = ("control","outer-hem")
LABELS = ("Stock R · retained L", "Outer hem only")
FOCUS, CAST = (36,41,42,43,48), tuple(range(1,62))
SL, ARM = "Sleeve • folded cotton", "Arm • bending loops"
FLOOR, SKY = "Rough | ground registration", "background"
BOX = (303,336,389,413)
HEM_SCALE = 4
BG, STOCK, TEST, OWN = "#18202a", "#ffc88b", "#6affca", "#eee3ff"
HEADER = 32


def helper(name, path):
    spec = importlib.util.spec_from_file_location(name,path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


prior = helper("previous_packer",HERE.parent/"rough-cast-elbow-local/pack.py")
iso = helper("isolation_packer",HERE.parent/"rough-cast-elbow-isolation/pack.py")


def pair(rendered, f, title):
    w,h = rendered[0].size
    out = Image.new("RGB",(2*w,h+HEADER),BG)
    for i,(im,role) in enumerate(zip(rendered,LABELS)):
        assert im.size == (w,h)
        out.paste(im,(i*w,HEADER))
        prior.text(out,(i*w+10,6),f"{role}   |   f{f:02d} · {title}",13 if w<450 else 15)
    return out


def grid(p, box):
    names = [*p["names"],SKY]
    x0,y0 = p["origin"]
    o = np.array(p["owner"],dtype=int)
    x1,y1 = x0+o.shape[1],y0+o.shape[0]
    # Compare only the rays contained by both padded observer windows.
    assert x0<=box[0]<box[2]<=x1 and y0<=box[1]<box[3]<=y1
    return np.array(names,dtype=object)[o[box[1]-y0:box[3]-y0,box[0]-x0:box[2]-x0]]


def edges(m,x0,y0):
    out = {}
    # Unit segments separating neighboring camera pixel centers, in native
    # image coordinates. Every scene mesh still competes for first hit.
    for y,x in zip(*np.where(m[:,:-1]!=m[:,1:])):
        y,x = int(y),int(x)
        out[(x+x0+1,y+y0,x+x0+1,y+y0+1)] = tuple(sorted((m[y,x],m[y,x+1])))
    for y,x in zip(*np.where(m[:-1]!=m[1:])):
        y,x = int(y),int(x)
        out[(x+x0,y+y0+1,x+x0+1,y+y0+1)] = tuple(sorted((m[y,x],m[y+1,x])))
    return out


def contours(p):
    v,w = p["control"],p["candidate"]
    left,top = (max(v["origin"][i],w["origin"][i]) for i in range(2))
    right = min(r["origin"][0]+len(r["owner"][0]) for r in (v,w))
    bottom = min(r["origin"][1]+len(r["owner"]) for r in (v,w))
    box = (left,top,right,bottom)
    a,b = [grid(p[k],box) for k in ("control","candidate")]
    changed = Counter((x,y) for x,y in zip(a.flat,b.flat) if x!=y)
    arm = []
    joined = []
    for z in (a,b):
        all_edges = edges(z,left,top)
        arm.append({seg: k for seg,k in all_edges.items() if sum(x in {SL,ARM} for x in k)==1})
        joined.append({seg for seg,k in all_edges.items() if set(k)=={SL,ARM}})
    d = [Counter(" / ".join(k) for seg,k in aa.items() if bb.get(seg)!=k)
         for aa,bb in (arm,arm[::-1])]
    join_rows = []
    for y in range(top,bottom):
        xs = sorted(x[0] for x in joined[0] if x[0]==x[2] and x[1]==y)
        ys = sorted(x[0] for x in joined[1] if x[0]==x[2] and x[1]==y)
        if xs!=ys:
            join_rows.append([y,xs,ys])
    metrics = dict(comparison_native_ltrb=box,
                   owner_switches={" → ".join(k):n for k,n in changed.items()},
                   limb_union_to_context_boundary_removed_added_native_unit_edges=d,
                   limb_union_to_backdrop_boundary_removed_added=[
                       sum(v for label,v in row.items() if SKY in label or FLOOR in label) for row in d],
                   cloth_to_bare_arm_boundary_removed_added_native_unit_edges=[
                       len(joined[0]-joined[1]),len(joined[1]-joined[0])],
                   changed_cloth_arm_boundary_horizontal_scanlines_y_control_x_candidate_x=join_rows)
    return metrics,arm,joined


def annotate_f42(images,arm,joined):
    # Draw a context outline and the changed native sampled boundary on the
    # same Workbench crop. Never substitute the diagram for untreated plates.
    out = []
    x0,y0,x1,y1 = BOX
    for i,p in enumerate(images):
        im = prior.enlarge(p,BOX,HEM_SCALE)
        d = ImageDraw.Draw(im)
        def draw(seg,col,width):
            a,b,c,e = seg
            if x0<=a<=x1 and y0<=b<=y1 and x0<=c<=x1 and y0<=e<=y1:
                d.line(tuple(k*HEM_SCALE for k in (a-x0,b-y0,c-x0,e-y0)),fill=col,width=width)
        for seg in arm[i]:
            if seg in arm[1-i] and arm[1-i][seg]==arm[i][seg]:
                draw(seg,OWN,1)
        for seg in joined[i]:
            draw(seg,(STOCK,TEST)[i],2 if seg not in joined[1-i] else 1)
        out.append(im)
    p = pair(out,42,"scene contours")
    leg = Image.new("RGB",(p.width,p.height+52),BG)
    leg.paste(p,(0,0))
    prior.text(leg,(10,p.height+5),"Light: limb boundary against surrounding scene (unchanged)",13,OWN)
    prior.text(leg,(10,p.height+25),"Orange / mint: apparent right cloth-to-skin edge (4× nearest, native rays)",13)
    return leg


def main(root,gpath,stage):
    stage.mkdir(exist_ok=False)
    with gzip.open(gpath,"rt") as f:
        g = json.load(f)
    records = {r:json.loads((root/r/"render.json").read_text()) for r in ROLES}
    a,b = records.values()
    for k in ("cameras","frames","settings","rig_rod_motion","gear_visibility"):
        assert a[k] == b[k],k
    assert a["sha256"]==g["inputs_sha256"]["control"] and b["sha256"]==g["inputs_sha256"]["candidate"]
    assert prior.sha(JPEG) == JPEG_PIN
    assert json.loads((A/"review/cast-arm-diagnosis/registration.json").read_text())["best_scene_frame"] == 42
    for r in ROLES:
        v = records[r]
        assert prior.sha(A/v["source"])==v["sha256"]
        for view, frames in v["frames"].items():
            p = root/r/view
            assert sorted(x.name for x in p.glob("*.png")) == [f"{f:04d}.png" for f in frames]
            assert all(prior.load(p/f"{f:04d}.png").size==tuple(v["cameras"][view]["native_px"]) for f in frames)
    stills = {}

    def png(name,im):
        p = stage/name
        im.save(p,optimize=True)
        assert prior.load(p).tobytes()==im.tobytes()
        stills[name] = dict(size_px=im.size,sha256=prior.sha(p))

    def images(view,f):
        return [prior.render(root,r,view,f) for r in ROLES]

    def native(f):
        return pair(images("game",f),f,"gameplay 1×")

    metrics = {}
    for f in FOCUS:
        png(f"game-f{f}.png",native(f))
        png(f"throwing-f{f}.png",pair(images("right",f),f,"throwing side"))
        metrics[f],cs,js = contours(g["projections"][str(float(f))])
        metrics[f]["workbench_rgb_native"] = iso.rgb_delta(*[np.array(im) for im in images("game",f)])
        if f==42:
            ims = images("game",f)
            png("f42-right-elbow-crop.png",pair([prior.enlarge(im,BOX,HEM_SCALE) for im in ims],f,"gameplay elbow 4×"))
            png("f42-contextual-contours.png",annotate_f42(ims,cs,js))
    identical = [f for f in CAST if images("game",f)[0].tobytes()==images("game",f)[1].tobytes()]
    assert set(range(1,40)) | set(range(46,62)) <= set(identical)
    clip = "cast-matched-1x.mp4"
    p = stage/clip
    size = native(42).size
    prior.encode((native(f) for f in CAST),size,p)
    iso.clear_mux_dates(p)
    media = prior.inspect_decode(p,size,native)
    assert media["worst_luma_error_vs_native_rgb"]["rmse"] < 4
    assert all(prior.sha(A/v["source"])==v["sha256"] for v in records.values()) and prior.sha(JPEG)==JPEG_PIN
    dst = "playback.json"
    (stage/dst).write_text(json.dumps(dict(source_pins={r:{k:v[k] for k in ("source","sha256")} for r,v in records.items()},
                                          input_f42_jpeg_sha256=JPEG_PIN, same_render_settings_and_camera=a["settings"],
                                          cameras=a["cameras"], frames=a["frames"], stills=stills,
                                          visible_gear_per_frame=a["gear_visibility"], matched_rig_rod_digest_by_frame=a["rig_rod_motion"],
                                          identical_gameplay_integer_frames=identical, full_scene_native_contour_metrics=metrics,
                                          cast_1x_clip=media), indent=2, ensure_ascii=False)+"\n")
    for n in (*stills,clip,dst):
        shutil.copyfile(stage/n,(WORK if n in stills else HERE)/n)
    print("verified",len(stills),"stills;",media["decoded_frame_count"],"decoded frames at 24 fps")


if __name__ == "__main__":
    main(*map(lambda p:Path(p).resolve(),sys.argv[1:]))
