"""Native-frame sheets and unchanged Riverside gait/fishing parity."""
from hashlib import sha256
import gzip
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
REVIEW = HERE.parents[1]
LOCK = REVIEW / "rough-01/gameplay"
MODES = {"control": "Rough 01 (locked)", "ankle": "Ankle 01"}


def read(p):
    return json.loads(p.read_text())


def sha(p):
    return sha256(p.read_bytes()).hexdigest()


def live(m, suffix):
    return HERE / f"live-{m}" / f"candidate-{suffix}"


def parity():
    samples = (LOCK/"candidate-samples.jsonl").read_bytes()
    rows = [json.loads(r) for r in samples.splitlines()]
    lock = read(LOCK/"candidate-run.json")
    captures = {}
    by_mode = {}
    for m in MODES:
        report = read(live(m, "run.json"))
        assert samples == live(m, "samples.jsonl").read_bytes(), (m,"live rows")
        assert report["inputs"] == lock["inputs"] and report["switches"] == lock["switches"]
        assert not [s for s in report["messages"] if not s.startswith("debug: [vite]")]
        a, *rest = report["hashes"]
        assert all(report["hashes"][k] == lock["hashes"][k] for k in rest)
        target = HERE/"angler-ankle-01.glb" if m=="ankle" else LOCK.parent/"candidate/angler-locomotion-rough.glb"
        assert report["hashes"][a] == sha(target)
        captures[m] = {int(p.stem):sha(p) for p in live(m,"run.json").parent.glob("*.jpg")}
        by_mode[m] = dict(glb_sha256=sha(target), browser=report["browser"], messages=report["messages"])
    assert captures["control"].keys() == captures["ankle"].keys()
    release = [{**b["release"], "tick": b["tick"], "elapsed": (b["tick"]-s)/60}
               for s,b in zip((936,1092), (b for a,b in zip(rows,rows[1:]) if b.get("release") and not a.get("release")),
                              strict=True)]
    assert [(r["tick"],r["elapsed"],r["sampledTime"]) for r in release] == [(1011,1.25,1.25),(1167,1.25,1.25)]
    output = dict(rows_byte_identical=len(rows), sample_sha256=sha(LOCK/"candidate-samples.jsonl"),
                  inputs_and_same_tick_handoff_dicts_identical=True, unchanged_game_and_fishing_digests=True,
                  native_frame_ticks=sorted(captures["control"]),
                  byte_identical_native_stills=[t for t,h in sorted(captures["control"].items()) if captures["ankle"][t]==h],
                  releases=release, modes=by_mode)
    if (movie := live("ankle","run.json").parent/"candidate.webm").exists():
        output["candidate_movie_sha256"] = sha(movie)
    (HERE/"live-parity.json").write_text(json.dumps(output,indent=2)+"\n")
    return rows


def font(size, bold=False):
    return ImageFont.truetype("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf",size)


def mark(pen,x,y,color):
    for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
        line=(x+dx*4,y+dy*4,x+dx*9,y+dy*9)
        pen.line(line,fill="#191520",width=4)
        pen.line(line,fill=color,width=2)


def sheet(rows, results, title, samples, filename, coverage=False):
    sideinfo = read(HERE/"side-stills.json")
    # Per pose: top row native 1:1 crops; lower row exact pose from a lower side camera.
    col, gameh, sideh, cell = 410, 200, 250, 504
    img = Image.new("RGB",(col*2+12,54+cell*len(samples)+27),"#192731")
    d = ImageDraw.Draw(img)
    d.text((12,9),title,font=font(20,True),fill="#fff2d6")
    d.text((12,35),"Native Riverside (1:1) above · matching exported pose from lower side below",font=font(14),fill="#d9ebed")
    for row,(t, caption) in enumerate(samples):
        info=sideinfo[str(t)]
        s=info["side"]
        bpx=info["modes"]["control"]
        ref=bpx["gameplay_reticle"] if bpx else rows[t]["feet"][s]["px"]
        x0=round(ref[0]-col/2)
        y0=round(ref[1]-112)
        top=61+row*cell
        for j,(m,label) in enumerate(MODES.items()):
            x=3+j*(col+6)
            d.text((x+6,top),f"t{t:04} · {s} · {label}",font=font(15,True),fill="#fff2d6")
            game=Image.open(HERE/f"live-{m}"/f"{t:04}.jpg").convert("RGB")
            img.paste(game.crop((x0,y0,x0+col,y0+gameh)),(x,top+22))
            detail=Image.open(HERE/"side-stills"/f"{m}-{t:04}.png").convert("RGB")
            detail.thumbnail((col,sideh),Image.Resampling.LANCZOS)
            img.paste(detail,(x+(col-detail.width)//2,top+226))
            if coverage:
                c=results["coverage"][str(t)][s]
                gaps=c["sock_removed_to_enclosed_empty_lower_rays"]
                px=gaps[0] if gaps else next((c["example_pixel"][k] for k in
                                              ("sock>skin/other","sock>no_lower_geometry/other")
                                              if k in c["example_pixel"]),None)
                marks=[(px,"#ffe377")] if px else []
            else:
                relevant=results["geometry"][m][str(t)]
                marks = [(w["px"], color) for part,color in (("sock","#52ffff"),("skin","#ffb76a"),("roll","#f7acff"))
                         if (t==608)==(part=="roll") for region in ("upper","collar")
                         if (w:=relevant.get(f"{s}/{part}/{region}",{}).get("witness"))]
            for (xx,yy),color in marks:
                if x0+10<=xx<x0+col-10 and y0+10<=yy<y0+gameh-10:
                    mark(d,x+xx-x0,top+22+yy-y0,color)
        d.text((14,top+478),caption,font=font(13),fill="#d9ebed")
    legend = ("Yellow reticle = pixel-center coverage change, not a boot-wall witness." if coverage else
              "Reticles: cyan = sock, orange = skin, pink = independently crossing shorts roll.")
    d.text((12,img.height-21),legend,font=font(13),fill="#d9ebed")
    img.save(HERE/filename,quality=95,subsampling=0)


def gap_detail(poses, output):
    # Same crop in each exact native pair, enlarged by integer nearest-neighbor only.
    img = Image.new("RGB",(544,241*len(poses)+26),"#192731")
    pen = ImageDraw.Draw(img)
    for i,(tick,(px,py)) in enumerate(poses):
        box = (px-36,py-31,px+52,py+40)
        y = 241*i
        for j,(m,label) in enumerate(MODES.items()):
            x = 3+j*271
            im = Image.open(HERE/f"live-{m}"/f"{tick:04}.jpg").convert("RGB").crop(box)
            img.paste(im.resize((im.width*3,im.height*3),Image.Resampling.NEAREST),(x,y+26))
            pen.text((x+4,y+6),f"t{tick:04} · {label.split(' (')[0]} · native 3×",font=font(14,True),fill="#fff2d6")
    pen.text((9,img.height-20),"Open screen space between projected forms; the old sock patch covered it.",font=font(13),fill="#d9ebed")
    img.save(HERE/output)


if __name__ == "__main__":
    rows=parity()
    results=read(HERE/"results-full.json")
    sheet(rows,results,"Marked Walk → Run / R ankle",
          [(314,"Neighbor entering the blend."),(316,"Control upper poke; check cuff and exposed skin on the same rays."),
           (318,"Two ticks after t0316."),(320,"Neighbor leaving the blend.")],"walk-run-witnesses.jpg")
    sheet(rows,results,"Run recovery / R ankle and separate roll crossing",
          [(604,"Neighbor approaching the rejected A1 skin witness."),
           (606,"Rejected A1 exposed skin here; the coupled version moves that source triangle."),
           (608,"Separate shorts roll: its geometry is locked, not repaired."),
           (610,"Neighbor approaching lift out of deep flexion.")],"run-witnesses.jpg")
    sheet(rows,results,"Opposite swing and collar coverage",
          [(626,"Approaching the homologous L swing."),(628,"L outer-side view; the near leg can occlude this ankle in Riverside."),
           (630,"Leaving the homologous swing.")],"opposite-swing.jpg")
    sheet(rows,results,"Settled Idle / sock band and collar seam",
          [(0,"R ankle at initial Idle."),(870,"Opposite ankle in settled post-Run Idle.")],"idle-coverage.jpg")
    sheet(rows,results,"Coverage stress samples / exact gameplay rays",
          [(465,"L leg: changed outline pixels around the former sock edge."),
           (675,"R leg: changed outline at Sprint entry."),
           (733,"L: one changed lower-body ray, behind the glove in the native frame.")],
          "coverage-witnesses.jpg",coverage=True)
    gap_detail([(316,(881,557))],"gap-t0316.png")
    with gzip.open(HERE/"survey.json.gz") as f:
        coverage=json.load(f)["coverage"]
    gap_detail([(i,coverage[str(i)][s]["sock_removed_to_enclosed_empty_lower_rays"][0])
                for i,s in ((440,"R"),(519,"R"),(483,"L"))],"gap-survey.png")
