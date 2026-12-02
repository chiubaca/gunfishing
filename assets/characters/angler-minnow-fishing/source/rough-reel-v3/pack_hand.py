"""Pack matched images, decoded playback and optional independent-check excerpts."""
import argparse
from pathlib import Path
import json
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFont

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ASSET = HERE.parents[1]
ROOT = ASSET.parents[2]
REVIEW = ASSET/"review/rough-reel-v3"
PREVIEW = ASSET/"preview/rough-reel-v3"
SOURCE = HERE/"angler-minnow-rough-reel-v3.blend"
ART = ROOT/"concept art/minnow-rod/minnow-rod-reeling-hand-cycle-close-ups.jpg"
sys.path.insert(0,str(HERE.parent/"rough-reel-v2"))
import pack_reel

PHASES = (111,83.25,90,92)
TAGS = ("Top", "Descending side", "Problem downstroke", "Bottom")


def sheet(dest, heading, rows, w, h):
    stride = w+7
    pitch = h+27
    out = Image.new("RGB",(stride*max(map(len,rows))+7,50+pitch*len(rows)), "#18202a")
    d = ImageDraw.Draw(out)
    d.text((12,10),heading,font=ImageFont.truetype("DejaVuSans.ttf",21),fill="#f1f4f8")
    font = ImageFont.truetype("DejaVuSans.ttf",14)
    for j,row in enumerate(rows):
        for i,(tile,caption) in enumerate(row):
            tile = tile.copy()
            tile.thumbnail((w,h),Image.Resampling.LANCZOS)
            x,y = 7+i*stride,43+j*pitch
            out.paste(tile,(x+(w-tile.width)//2,y+(h-tile.height)//2))
            d.text((x+3,y+h+3),caption,font=font,fill="#f1f4f8")
    out.save(REVIEW/f"{dest}.png")


def stills(folder):
    def load(label,view,f):
        return Image.open(folder/"stills"/f"{label}-{view}-{f:g}.png").convert("RGB")
    art = Image.open(ART).convert("RGB")
    boxes = ((760,565,1009,750),(1017,565,1266,750),(1015,62,1267,223),(1274,565,1527,750))
    sheet("reference-and-matched-crank", "Reel hand | original art and exact same v2/v3 crank-side camera",
          [[(art.crop(b).resize((400,round(400*(b[3]-b[1])/(b[2]-b[0]))),Image.Resampling.LANCZOS),
             f"Art · {tag}") for b,tag in zip(boxes,TAGS)]]+
          [[(load(label,"crank",f),f"{label.upper()} · {tag} · f{f:g}") for f,tag in zip(PHASES,TAGS)]
           for label in ("v2","v3")],410,334)
    sheet("dorsal-and-contact", "Reel hand | stationary supplemental angles, no flip or hand tracking",
          [[(load(label,v,f),f"{label.upper()} · {v.title()} · f{f:g}") for f in PHASES]
           for v in ("dorsal","contact") for label in ("v2","v3")],410,334)
    support = [load(label,"right-contact",90) for label in ("v2","v3")]
    assert ImageChops.difference(*support).getbbox() is None, "Isolated support views differ in RGB pixels"
    sheet("matched-context-and-support", "Reel | stance and right grip (last row isolates right glove and cork)",
          [[(load(label,"context",f),f"{label.upper()} · context f{f:g}") for label in ("v2","v3")]
           for f in (90,111)] +
          [[(im,f"{label.upper()} · right contact side · f90")
            for label,im in zip(("v2","v3"),support)]],480,390)


def video(folder):
    pack_reel.PREVIEW, pack_reel.SOURCE = PREVIEW, SOURCE
    pack_reel.VIDEOS = {k:f"reel-{k}-four-cycles.mp4" for k in ("crank","context")}
    pack_reel.encode(folder)


def independent(src, checker):
    z = json.loads(src.read_text())
    assert z["sha256_before_and_after"] == pack_reel.digest(SOURCE)
    samples = z.pop("frames")
    z["left_contacts_by_reel_sample"] = [
        {k:r[k] for k in ("scene_frame","cycle","nominal_action_frame","left")} for r in samples["reel"]
    ]
    z["original_report_sha256"] = pack_reel.digest(src)
    z["checker_files_sha256"] = {n:pack_reel.digest(checker/n) for n in ("check-minnow","diagnostic.py")}
    (REVIEW/"independent-check.json").write_text(json.dumps(z,indent=2)+"\n")


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",type=Path)
    p.add_argument("jobs",nargs="*")
    p.add_argument("--independent",type=Path)
    p.add_argument("--checker",type=Path,default=Path("/tmp/opencode/minnow-diag.ALgMx7xR"))
    a = p.parse_args()
    for job in a.jobs:
        {"stills":stills,"video":video}[job](a.folder.resolve())
    if a.independent:
        independent(a.independent,a.checker)
