"""Compose a small stable reviewer set; replay images are from the unchanged game."""
from hashlib import sha256
import json
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

H = Path(__file__).resolve().parent
GAME = H.parents[1]/"rough-01/gameplay"
RAW = H/"detail-frames"
REPLAY = [H/"live-control",H/"live-flex"]
MODES = ("control","flex")
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def font(size, bold=False):
    return ImageFont.truetype(BOLD if bold else FONT,size)


def start(w,h,title,sub):
    im = Image.new("RGB",(w,h),"#1a282f")
    d=ImageDraw.Draw(im)
    d.text((10,5),title,font=font(20,True),fill="#fff0cd")
    d.text((10,31),sub,font=font(13),fill="#d5e2e7")
    return im,d


def label(d,pos,caption):
    d.text(pos,caption,font=font(13,True),fill="#fff0cd")


def details(ticks, title, filename, data):
    im,d=start(728,50+len(ticks)*428,title,
               "Left: Rough 01 (rigid)    Right: Boot Flex 01 B    Top: 1× Riverside crop    Bottom: same posed GLB from lower side")
    for i,t in enumerate(ticks):
        y=50+i*428
        limb="L" if t==628 else "R"
        cell=data["selected"][str(t)]["boot"][limb]
        label(d,(5,y),f"t{t:04} · {t/60:.3f} s · {limb} · signed pitch {cell['ankle_pitch_deg']:+.1f}°")
        crop=bounds(t)
        for x,mode,path in zip((2,366),MODES,REPLAY):
            raw=Image.open(path/f"{t:04}.jpg")
            im.paste(raw.crop(crop),(x,y+20))
            im.paste(Image.open(RAW/f"t{t:04}-side-{mode}.png"),(x,y+160))
    im.save(H/filename,quality=91,subsampling=0,optimize=True)


def bounds(t, big=False):
    x,y = {
        0:(695,550),314:(895,552),315:(896,553),316:(897,554),
        317:(899,554),318:(900,554),319:(902,553),320:(905,553),
        519:(747,555),606:(1161,551),607:(1161,550),608:(1161,549),
        609:(1162,548),610:(1163,548),628:(1051,568),
    }[t]
    if big:
        y-=145
        return x-180,y-216,x+180,y+216
    return x-180,y-64,x+180,y+72


def full_body():
    ticks=(316,519,608,628)
    im,d=start(728,50+len(ticks)*456,"Riverside in context — matched full body",
        "Rough 01 (left) vs Boot Flex 01 B (right). Same 1440×900 replay and untouched follow camera; crops at 1:1.")
    for i,t in enumerate(ticks):
        y=50+i*456
        label(d,(5,y),f"t{t:04}    {t/60:.3f} s")
        for x,pth in zip((2,366),REPLAY):
            im.paste(Image.open(pth/f"{t:04}.jpg").crop(bounds(t,True)),(x,y+20))
    im.save(H/"gameplay-full-body.jpg",quality=91,subsampling=0,optimize=True)


def native():
    p=RAW/"poses-native.json"
    n=json.loads((p if p.exists() else RAW/"poses.json").read_text())
    stress=json.loads((H/"pinch.json").read_text())["selected"]
    m=(200,147)
    im,d=start(4*(m[0]+2)+2,50+4*(24+2*(m[1]+2)),"Native ROM extremes — both sides",
        "Front, rear, outer side, 3Q. Rough 01 above; Flex B below. Red reticle: projected heel edge that pinches in Sprint.")
    for i,(s,way) in enumerate((s,way) for s in "LR" for way in ("forward","back")):
        y=50+i*(24+2*(m[1]+2))
        names=[f"rom-{s}-{way}-{v}" for v in ("front","rear","side","3q")]
        r=n[names[0]]
        label(d,(5,y),f"{s} / {way} · {r['clip_pose']} · pitch {r['signed_and_total_angle_deg'][0]:+.1f}°")
        for j,name in enumerate(names):
            for k,mode in enumerate(MODES):
                pic=Image.open(RAW/f"{name}-{mode}.png").resize(m,Image.Resampling.LANCZOS)
                x0,y0=2+j*(m[0]+2), y+22+k*(m[1]+2)
                im.paste(pic,(x0,y0))
                if way=="back" and mode=="flex" and name.endswith("-side"):
                    q=stress[s]["pinched_edge_pose"]
                    pose=n[name]
                    rel=[(u+v)/2-c for u,v,c in zip(*q,pose["camera_aim"])]
                    a,b,c=pose["camera_axis"]
                    scale=math.hypot(a,b)
                    right=(-b/scale,a/scale,0.)
                    up=(-a*c/scale,-b*c/scale,scale)
                    x=x0+m[0]/2+sum(u*v for u,v in zip(rel,right))*m[0]/1.85
                    yy=y0+m[1]/2-sum(u*v for u,v in zip(rel,up))*m[0]/1.85
                    for dx,dy in ((-1,0),(1,0),(0,-1),(0,1)):
                        d.line((x+3*dx,yy+3*dy,x+10*dx,yy+10*dy),fill="#ff675b",width=2)
    im.save(H/"native-rom.jpg",quality=92,subsampling=0,optimize=True)
    im,d=start(728,50+5*290,"Walk → Run, matched normalized gait phase",
        "R outer front 3Q. Rough 01 left, Boot Flex B right. Each row samples the same normalized phase and noted Run weight.")
    for i,w in enumerate((0,25,50,75,100)):
        y=50+i*290
        name=f"blend-{w:03}-3q"
        r=n[name]
        label(d,(5,y),f"{w}% Run · phase {r['clip_pose'][2]:.4f} · pitch {r['signed_and_total_angle_deg'][0]:+.1f}°")
        for x,mode in zip((2,366),MODES):
            im.paste(Image.open(RAW/f"{name}-{mode}.png"),(x,y+20))
    im.save(H/"walk-run-blend.jpg",quality=92,subsampling=0,optimize=True)


def parity():
    arch=GAME
    files=[x/"candidate-samples.jsonl" for x in (arch,*REPLAY)]
    a,b,c=(p.read_bytes() for p in files)
    assert a==b==c,"Riverside sample rows differ"
    rows=list(map(json.loads,a.splitlines()))
    assert len(rows)==1212
    runs=[json.loads((p/"candidate-run.json").read_text()) for p in (arch,*REPLAY)]
    for r in runs[1:]:
        assert r["switches"]==runs[0]["switches"] and r["inputs"]==runs[0]["inputs"]
        assert not any("debug: [vite]" not in s for s in r["messages"])
    release={}
    for t,start in ((1011,936),(1167,1092)):
        r=rows[t]["release"]
        assert (t-start)/60==r["clipTime"]==r["sampledTime"]==1.25
        release[t]=r
    cast={}
    for tick in (938,1011,1094,1167):
        a,b=[(p/f"{tick:04}.jpg").read_bytes() for p in REPLAY]
        assert a==b, tick
        cast[tick]=sha256(a).hexdigest()
    out={"sample_rows_equal":len(rows), "sample_rows_sha256":sha256(c).hexdigest(),
         "candidate_glb_sha256":sha256((H/"angler-boot-flex-01.glb").read_bytes()).hexdigest(),
         "same_root_yaw_camera_gait_contact_and_fishing_rows":True,
         "same_inputs_and_switches":True,"release":release,"cast_pixels_jpeg_sha256":cast,
         "browser":runs[-1]["browser"],"messages":runs[-1]["messages"]}
    (H/"replay-parity.json").write_text(json.dumps(out,indent=2)+"\n")


if __name__=="__main__":
    parity()
    data=json.loads((H/"flex-measurements.json").read_text())
    details(range(314,321),"Walk → Run · R swing","walk-run-witnesses.jpg",data)
    details((519,606,607,608,609,610,628),"Walk opening · Run recovery · opposite swing","run-and-opening-witnesses.jpg",data)
    full_body()
    native()
