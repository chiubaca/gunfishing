"""Package native-sized Pull f270 panels and summarize the browser regression."""
import json
from pathlib import Path
import sys

from PIL import Image, ImageDraw, ImageFont

capture, output = map(Path, sys.argv[1:])
data = json.loads((capture / "browser-results.json").read_text())
assert not data["failures"] and not data["console"]
rows = data["frames"]
assert {r["frame"] for r in rows if r["group"] == "forward" and r["view"] == "transfer"} == set(range(245, 304))
assert {r["frame"] for r in rows if r["group"] == "forward" and r["view"] == "gameplay"} == set(range(245, 304))
f270 = next(r for r in rows if r["group"] == "forward" and r["view"] == "transfer" and r["frame"] == 270)
assert f270["beforeDiff"]["zeroAlphaMismatch"] > 10000, "Failed to reproduce the default missing surface"
font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 16)
labels = (
    ("before", "Pull f270 | default cached skinned bounds"),
    ("after", "Pull f270 | current skinned bounds (fix)"),
    ("reference", "Pull f270 | no skinned culling (diagnostic)"),
)
sheet = Image.new("RGB", (2112, 570), "#e9e6dc")
draw = ImageDraw.Draw(sheet)
for i, (variant, title) in enumerate(labels):
    with Image.open(capture / f"forward-270-{variant}.png") as image:
        im = image.convert("RGBA")
        assert im.size == (704, 540)
        sheet.paste(im, (704*i, 30), im)
        draw.text((704*i+8, 6), title, font=font, fill="#222222")
sheet.save(output / "pull-f270-before-after.png")

def totals(rows):
    fixed = [r["after"] for r in rows]
    ref = [r["reference"] for r in rows]
    return {
        "frames": len(rows),
        "diffMax": {key: max(r["afterDiff"][key] for r in rows) for key in rows[0]["afterDiff"]},
        "fixedCallsMinMax": [min(r["calls"] for r in fixed), max(r["calls"] for r in fixed)],
        "referenceCallsMinMax": [min(r["calls"] for r in ref), max(r["calls"] for r in ref)],
        "fixedCallsTotal": sum(r["calls"] for r in fixed),
        "referenceCallsTotal": sum(r["calls"] for r in ref),
    }

summary = {"all": totals(rows),
           "forwardDorsal": totals([r for r in rows if r["group"]=="forward" and r["view"]=="transfer"]),
           "forwardGameplay": totals([r for r in rows if r["group"]=="forward" and r["view"]=="gameplay"]),
           "movingRoot": totals([r for r in rows if r["group"]=="moving-root"]),
           "baselineDorsal": [
               {k:r[k] for k in ("frame","beforeDiff","afterDiff","before","after","reference")} for r in rows
               if r["beforeDiff"] is not None and r["group"]=="forward"
           ]}
(output / "summary.json").write_text(json.dumps(summary, indent=2)+"\n")
