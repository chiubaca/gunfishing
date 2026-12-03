"""Assemble native Chrome + exact-pose lower-side comparisons; check live replay parity."""
from hashlib import sha256
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
LOCK = HERE.parents[1] / "rough-01/gameplay"
NAMES = {"control":"Rough 01 / locked", "A":"A1 / 100% foot insertion",
         "A2":"A2 / 10% foot insertion", "B":"B / recessed hem edge", "stage":"Staged / Rough 01"}


def json_file(p):
    return json.loads(p.read_text())


def live(m, suffix):
    return HERE/f"live-{m}"/f"candidate-{suffix}"


def sha(p):
    return sha256(p.read_bytes()).hexdigest()


def parity():
    base = live("control","samples.jsonl").read_bytes()
    rows = list(map(json.loads, base.splitlines()))
    locked = json_file(LOCK/"candidate-run.json")
    base_run = json_file(live("control","run.json"))
    assert (LOCK/"candidate-samples.jsonl").read_bytes() == base
    assert base_run["inputs"] == locked["inputs"]
    assert base_run["switches"] == locked["switches"]
    captures = sorted(p.name for p in (HERE/"live-control").glob("*.jpg"))
    stage_captures = sorted(p.name for p in (HERE/"live-stage").glob("*.jpg"))
    assert len(captures) == 37 and captures == stage_captures
    assert all((HERE/"live-control"/p).read_bytes() == (HERE/"live-stage"/p).read_bytes() for p in captures)
    for ext in (".blend",".glb"):
        assert (HERE/f"angler-garment-01{ext}").read_bytes() == (
                LOCK.parent/f"candidate/angler-locomotion-rough{ext}").read_bytes()
    modes = {}
    base_hashes = base_run["hashes"]
    for m in NAMES:
        assert live(m,"samples.jsonl").read_bytes() == base
        report = json_file(live(m,"run.json"))
        assert report["inputs"] == base_run["inputs"]
        assert report["switches"] == base_run["switches"]
        assert not [s for s in report["messages"] if not s.startswith("debug: [vite]")]
        a, *rest = report["hashes"]
        assert all(report["hashes"][k] == base_hashes[k] for k in rest)
        expected = LOCK.parent/"candidate/angler-locomotion-rough.glb" if m=="control" else HERE/(
                   "angler-garment-01.glb" if m=="stage" else f"trial-{m}.glb")
        assert report["hashes"][a] == sha(expected), m
        modes[m] = {"url": a,"glb_sha256": report["hashes"][a],"rows_byte_identical":len(rows),
                    "inputs_identical":True, "browser":report["browser"],
                    "same_tick_fishing_switch_taps_identical": True, "messages": report["messages"]}
    rising = [b for a,b in zip(rows, rows[1:]) if b.get("release") and not a.get("release")]
    casts = [{**r["release"],"acted": start, "tick":r["tick"], "elapsed":(r["tick"]-start)/60}
             for start,r in zip((936,1092),rising,strict=True)]
    assert [(r["tick"],r["elapsed"],r["sampledTime"]) for r in casts] == [(1011,1.25,1.25),(1167,1.25,1.25)]
    out = {"samples_sha256":sha(live("control","samples.jsonl")), "modes":modes,
           "stage_control_identical_native_frame_ticks":[int(p[:4]) for p in captures],
           "game_fishing_and_accepted_hashes": {k:base_hashes[k] for k in list(base_hashes)[1:]},
           "releases":casts}
    (HERE/"live-parity.json").write_text(json.dumps(out,indent=2)+"\n")
    return rows


def font(n,b=False):
    return ImageFont.truetype("DejaVuSans-Bold.ttf" if b else "DejaVuSans.ttf",n)


def mark(draw,x,y,color):
    for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
        line=(x+dx*4,y+dy*4,x+dx*9,y+dy*9)
        draw.line(line,fill="#191520",width=4)
        draw.line(line,fill=color,width=2)


def anchors(tick, m, part, limb, maxed):
    cells = maxed[m][str(tick)]
    return [c["witness"] for shell in ("upper","collar")
            if (c:=cells.get(f"{limb}/{part}/{shell}")) and c["witness"] is not None]


def render(rows, table, desc, keys, output, marks=True):
    game_w, panel_h, side_w = 294, 252, 480
    width = game_w + side_w + 14
    height = 56 + (panel_h+52)*len(table) + 42
    image = Image.new("RGB",(width,height),"#192731")
    pen = ImageDraw.Draw(image)
    pen.text((12,10),desc,font=font(19,True),fill="#fff2d6")
    pen.text((12,35),"Riverside gameplay · native 1:1",font=font(14),fill="#d9ebed")
    pen.text((game_w+12,35),"Lower-side detail · same exported pose",font=font(14),fill="#d9ebed")
    detail = json_file(HERE/"side-stills.json")
    for i,(tick,m,label) in enumerate(table):
        anchor = detail[str(tick)]
        limb, part = anchor["side"], anchor["target"]
        row = rows[tick]
        default = (sum(row["feet"][s]["px"][0] for s in "LR")/2, max(row["feet"][s]["px"][1] for s in "LR")-92)
        wp = anchor["modes"]["control"]
        cx,cy = default if wp is None else (wp["gameplay_reticle"][0],wp["gameplay_reticle"][1]-57)
        x0,y0 = round(cx-game_w/2),round(cy-panel_h/2)
        y = 56 + i*(panel_h+52)
        frame = Image.open(HERE/f"live-{m}"/f"{tick:04}.jpg").convert("RGB")
        image.paste(frame.crop((x0,y0,x0+game_w,y0+panel_h)),(0,y+24))
        side_mode = "control" if m=="stage" else m
        side = Image.open(HERE/"side-stills"/f"{side_mode}-{tick:04}.png").convert("RGB")
        assert side.size == (side_w,344)
        # Scale the 480x344 detail to fit this row (browser gameplay crop stays unscaled).
        sw = round(side_w*panel_h/344)
        image.paste(side.resize((sw,panel_h),Image.Resampling.LANCZOS), (game_w+14+(side_w-sw)//2,y+24))
        pen.text((12,y),f"t{tick:04} · {limb} · {NAMES[m]}",font=font(15,True),fill="#fff2d6")
        pen.text((12,y+panel_h+28),label,font=font(13),fill="#d9ebed")
        if marks:
            actual = "control" if m=="stage" else m
            for p,c in ((part,"#58ffff"),("skin","#ffb76a")):
                witnesses = anchors(tick,actual,p,limb,keys)
                if actual=="A2" and tick in (316,318) and p=="sock":
                    witnesses = [w for w in witnesses if w["boot"]=="collar"]
                if witnesses:
                    w = max(witnesses,key=lambda z:z["pixels"])
                    x,z = w["px"]
                    if x0+10 <= x < x0+game_w-10 and y0+10 <= z < y0+panel_h-10:
                        mark(pen,x-x0,y+24+z-y0,c)
    caption = "Reticles (game only): cyan = cloth outside its own boot wall; orange = bare skin." if marks else (
              "Clean insertion through the capped top is intentional. Left-side detail flips to the outer view for t0628.")
    pen.text((12,height-27),caption,font=font(13),fill="#d9ebed")
    image.save(HERE/output,quality=95,subsampling=0)


def main():
    rows = parity()
    selected = json_file(HERE/"metrics-control-A-A2-B-stage.json")["selected"]
    render(rows, [(316,"control","Sock breaks through the outer ankle upper."),
                  (316,"A","Ankle sock clears, but the fixed shin now shows through the cuff."),
                  (316,"A2","Less poke on the ankle upper; new visible sock patch on cuff.")],
           "A · Lower-sock weight / marked swing", selected, "A-t0316.jpg")
    render(rows, [(314,"control","Entering Walk → Run blend."),(314,"A2","Partial taper, before the marked tick."),
                  (318,"control","Sock/upper crossing after the marked tick."),
                  (318,"A2","Ankle crossing reduced a little; added cuff poke."),
                  (606,"control","Approaching the deep Run recovery."),
                  (606,"A","Newly exposed skin still crosses the upper on approach.")],
           "A · Neighboring transitions", selected, "A-neighbors.jpg")
    render(rows, [(608,"control","The marked face is on the outside turned band, not the inner edge."),
                  (608,"B","Inside-edge trial leaves the marked cuff patch at the same place."),
                  (610,"control","Departing deep Run recovery."),(610,"B","Same pose after the marked tick.")],
           "B · Inner hem clearance / deep Run", selected, "B-t0608.jpg")
    render(rows, [(628,"control","Opposite swing · same tick with a lower L-side camera."),
                  (628,"A2","L-side sock/upper crossings reduced, but not eliminated."),
                  (628,"B","Opposite turned hem and exterior band."),
                  (870,"control","Settled Idle on the L side."),(870,"A2","Upper two sock rings stay on shin."),
                  (870,"B","Localized lower edge, static silhouette retained.")],
           "Garment controls · left swing and settled Idle", selected, "bilateral-idle.jpg", marks=False)
    render(rows, [(316,"stage","No garment change retained. The known sock poke remains."),
                  (608,"stage","No garment change retained. The known rolled-hem poke remains.")],
           "Locked stage · Rough 01 retained byte for byte", selected, "locked-stage.jpg")


if __name__ == "__main__":
    main()
