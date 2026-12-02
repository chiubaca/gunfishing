"""Compose neutral static review plates. Called by build_fit.py with raw renders."""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
OUT = HERE.parent.parent / "review/fit-v4"
ROOT = HERE.parents[4]
CONCEPT = ROOT / "concept art/minnow-rod/minnow-rod-grip-front-side-top.jpg"
BACKGROUND = (218, 221, 215)
CARD = (234, 235, 230)
INK = (27, 33, 32)
SECOND = (75, 83, 81)
GAP = 18

NAMES = {
    "reference-angle": "Reference direction · saved V3 camera",
    "both-hands": "Complementary angle · both hands and the actual knob",
    "front": "Front · actor-facing orthographic",
    "side": "Side · actor's left",
    "top": "Top · plan",
    "right-overhand": "Right · overhand",
    "right-underwrap": "Right · underside",
    "right-return": "Right · reverse to expose the distal return",
    "left-pads": "Left · pad side",
    "left-dorsal": "Left · dorsal",
    "equipped-gameplay": "Gameplay · saved V3 heading",
    "crank-distance": "Crank side · same gameplay scale",
}


def font(size, bold=False):
    fname = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    return ImageFont.truetype(fname,size)


def load(path):
    fg = Image.open(path).convert("RGBA")
    return Image.alpha_composite(Image.new("RGBA",fg.size,CARD+(255,)), fg).convert("RGB")


def card(im, label, width=None):
    if width and width != im.width:
        im = im.resize((width,round(im.height*width/im.width)),Image.Resampling.LANCZOS)
    p = Image.new("RGB",(im.width,im.height+35),CARD)
    p.paste(im)
    draw = ImageDraw.Draw(p)
    draw.line((12,im.height+1,im.width-12,im.height+1),fill=(174,179,173))
    draw.text((12,im.height+8),label,font=font(16,True),fill=INK)
    return p


def sheet(title, explainer, rows):
    widths = [sum(p.width for p in r)+GAP*(len(r)-1) for r in rows]
    heights = [max(p.height for p in r) for r in rows]
    p = Image.new("RGB",(max(widths)+2*GAP,sum(heights)+88+GAP*len(rows)),BACKGROUND)
    d = ImageDraw.Draw(p)
    d.text((GAP,10),title,font=font(34,True),fill=INK)
    d.text((GAP,54),explainer,font=font(17),fill=SECOND)
    y = 88
    for r,h in zip(rows,heights):
        x = GAP
        for panel in r:
            p.paste(panel,(x,y))
            x += panel.width+GAP
        y += h+GAP
    return p


def main(raw):
    meta = json.loads((raw/"cameras.json").read_text())
    views = meta["views"]
    reg = meta["registration"]
    imgs = {(v,k):load(raw/f"{v}-{k}.png") for k in NAMES for v in ("v3","v4")}
    for key,label in NAMES.items():
        card(imgs["v4",key],label).save(OUT/f"{key}.png")

    ref = Image.open(CONCEPT).convert("RGB").crop(reg["reference_crop_xyxy_px"])
    ref_panel = Image.new("RGB",tuple(reg["panel_size_px"]),CARD)
    ref_panel.paste(ref)
    factor = reg["common_model_display_px_per_BU"]/views["reference-angle"]["px_per_BU"]
    def matched(v):
        im = imgs[v,"reference-angle"]
        src_x,src_y = reg["model_raw_cork_origin_px"]
        dst_x,dst_y = reg["reference_axis_anchor_px"]
        return im.transform(ref_panel.size,Image.Transform.AFFINE,
                            (1/factor,0,src_x-dst_x/factor,0,1/factor,src_y-dst_y/factor),
                            Image.Resampling.BICUBIC,fillcolor=CARD)
    sheet("MINNOW / REFERENCE COMPARISON",
          "Unretouched reference crop. Models share the V3 camera, crop and scale; "
          "apparent cork diameter aligns the artwork approximately, not anatomically.",
          [[card(ref_panel,"Approved concept · main grip crop"),
            card(matched("v3"),"V3 · matched combined direction"),
            card(matched("v4"),"V4 · same camera and scale")]]).save(OUT/"reference-comparison.png")

    def pair(key,w=670):
        return [card(imgs[v,key],f"{v.upper()}  /  {NAMES[key]}",w) for v in ("v3","v4")]

    sheet("MINNOW / MATCHED HAND STUDIES",
          "Identical camera and crop within each pair. Isolation hides only the other arm and body.",
          [pair(key) for key in ("right-underwrap","right-return","right-overhand","left-pads","left-dorsal")]
          ).save(OUT/"matched-isolations.png")
    sheet("MINNOW / MATCHED ORTHOGRAPHICS",
          "Unchanged actor-relative V3 cameras. No hand, reel or rod movement between views.",
          [[card(imgs[v,key],f"{v.upper()}  /  {NAMES[key]}",460)
            for key in ("front","side","top")] for v in ("v3","v4")]
          ).save(OUT/"matched-orthos.png")
    sheet("MINNOW / BOTH HANDS AT ONE STATIC CRANK SETTING",
          "Close front quarter clears the visible pinch; the two full-figure cameras share gameplay pixels per BU.",
          [pair(key) for key in ("both-hands","equipped-gameplay","crank-distance")]
          ).save(OUT/"contact-sheet-fit.png")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
