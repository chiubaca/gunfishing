"""Pack neutral review PNGs and verified, matched real-time H.264 playback."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

from PIL import Image, ImageDraw, ImageFont

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
REVIEW = HERE.parents[1]/"review/rough-pull-wrap-study"
PREVIEW = HERE.parents[1]/"preview/rough-pull-wrap-study"
sys.path.insert(0,str(HERE.parent/"rough-pull-v2"))
from pack_pull import encode

VERS = ("old","new")
LABEL = {"old":"Frozen v2", "new":"Wrap study"}
BASE_SHA = "d55d9be6af156578e89f46f3527092951bdd7ba8ae64bd2cdd097d33e2b1a75d"
FIRST, LAST = 245,303


def font(size):
    return ImageFont.truetype("DejaVuSans.ttf",size)


def frame(root,v,view,f):
    name = f"{f:05.1f}.png" if f%1 else f"{int(f)-FIRST:04d}.png"
    with Image.open(root/v/view/name) as im:
        return im.convert("RGB")


def phase(f):
    if f<=250:
        return "pinch / departure"
    if f<253.3:
        return "open reach"
    if f<255:
        return "wrap closes"
    if f<=287:
        return "loaded"
    if f<291:
        return "release"
    if f<LAST:
        return "return"
    return "recovered"


def sheet(root,out,title,view,frames,cols,size):
    w,h=size
    centers={v:json.loads((root/v/"crop-centers.json").read_text()) for v in VERS}
    assert centers["old"]==centers["new"]
    hrow=2*(h+26)+14
    im=Image.new("RGB",(106+(w+7)*cols,48+hrow*((len(frames)+cols-1)//cols)),"#18202a")
    d=ImageDraw.Draw(im)
    d.text((12,10),title,font=font(21),fill="white")
    for i,f in enumerate(frames):
        x,y=106+(i%cols)*(w+7),48+i//cols*hrow
        for j,v in enumerate(VERS):
            top=y+j*(h+26)
            if i%cols==0:
                d.text((10,top+18),LABEL[v],font=font(15),fill="white")
            tile=frame(root,v,view,f)
            if view=="gameplay-detail":
                a,b=centers[v][str(f)]
                tile=tile.crop((a-180,b-137,a+180,b+137))
            im.paste(tile.resize(size,Image.Resampling.LANCZOS),(x,top))
            d.text((x+5,top+h+4),f"f{f:g}  |  {phase(f)}",font=font(15),fill="white")
    im.save(REVIEW/out,optimize=True)


def clips(root):
    out={}
    for view,h in (("gameplay",572),("dorsal",540)):
        seq=root/("match-"+view)
        seq.mkdir(exist_ok=True)
        for f in range(FIRST,LAST+1):
            im=Image.new("RGB",(1408,h+38),"#18202a")
            d=ImageDraw.Draw(im)
            for j,v in enumerate(VERS):
                x=j*704
                im.paste(frame(root,v,view,f),(x,38))
                d.text((x+12,8),f"{LABEL[v]}   |   f{f}   |   {phase(f)}",font=font(18),fill="white")
            im.save(seq/f"{f-FIRST:04d}.png")
        name=f"pull-wrap-matched-{view}.mp4"
        out[name]=encode(seq,PREVIEW/name)
    return out


def main(root,candidate):
    sheet(root,"matched-dorsal-phases.png","Rod-space dorsal | matched grip phases",
          "dorsal",(245,252,253.5,254.5,255,262,287,288.5,289,291,294,303),6,(273,210))
    sheet(root,"matched-underside.png","Rod-space underside | acquisition, flex peak, support, release",
          "underside",(252,254,255,262,275,287,289,291),4,(302,232))
    sheet(root,"matched-gameplay-details.png","Frozen gameplay camera | matched equipment-centered image crops",
          "gameplay-detail",(245,250,252,253,254,255,262,275,287,289,291,294),6,(269,205))
    (PREVIEW/"playback.json").write_text(json.dumps({
        "candidate_sha256":hashlib.sha256(candidate.read_bytes()).hexdigest(),
        "frozen_comparison_sha256":BASE_SHA,"encoding":"H.264/MP4 yuv420p, 24 fps, no audio",
        "clips":clips(root),
    },indent=2)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("frames",type=Path)
    p.add_argument("candidate",type=Path)
    a=p.parse_args()
    main(a.frames.resolve(),a.candidate.resolve())
