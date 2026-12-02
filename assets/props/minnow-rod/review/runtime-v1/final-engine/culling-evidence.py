"""Compare default renderer output to diagnostic skinned-bound treatments."""
import json
from pathlib import Path
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFont

probe, capture, native, review = map(Path, sys.argv[1:])
rows = json.loads((probe / "probe.json").read_text())["culling"]
by_key = {row["key"]: row for row in rows}


def rgba(path):
    with Image.open(path) as im:
        return im.convert("RGBA")


results = {}
for key in by_key:
    if not key.endswith("-base"):
        continue
    group = key.removesuffix("-base")
    a = rgba(probe / (key + ".png"))
    results[group] = {}
    for mode in ("noSkinCull", "noCull", "updatedSkinBounds"):
        p = group + "-" + mode
        b = rgba(probe / (p + ".png"))
        diff = ImageChops.difference(a, b)
        box = diff.getbbox(alpha_only=False)
        different = sum(any(pixel) for pixel in diff.crop(box).get_flattened_data()) if box else 0
        meta = by_key[p]
        results[group][mode] = {"different_rgba_pixels": different, "bounds": box,
                                "draw_calls": meta["drawCalls"], "triangles": meta["renderedTriangles"]}
    results[group]["base"] = {"draw_calls": by_key[key]["drawCalls"], "triangles": by_key[key]["renderedTriangles"]}

key = "cull-transfer-270"
im = rgba(capture / "pull-270-toon.png")
assert ImageChops.difference(im, rgba(probe/(key+"-base.png"))).getbbox(alpha_only=False) is None
w, h = im.size
out = Image.new("RGB", (4*w,h+28), "#e9e6dc")
draw = ImageDraw.Draw(out)
font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 15)
for i, (p, title) in enumerate((
    (native / "pull-270.png", "Pull f270 | Native Blender"),
    (probe/(key+"-base.png"), "GLB two-band | default culling"),
    (probe/(key+"-noSkinCull.png"), "Diagnostic | skinned mesh culling off"),
    (probe/(key+"-updatedSkinBounds.png"), "Diagnostic | updated skin bounds"),
)):
    panel = rgba(p)
    assert panel.size == (w,h)
    out.paste(panel, (i*w,28), panel)
    draw.text((i*w+8,4), title, font=font, fill="#222222")
out.save(review / "pull-270-culling.png")
(review / "culling.json").write_text(json.dumps(results, indent=2)+"\n")
