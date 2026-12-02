"""Assemble native-size source | portable | renderer-side toon reference strips."""
from pathlib import Path
import argparse
from PIL import Image, ImageDraw

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("output", type=Path)
parser.add_argument("inputs", nargs=3, type=Path)
parser.add_argument("--fixture", action="store_true")
args = parser.parse_args()
panels = [Image.open(p).convert("RGBA") for p in args.inputs]
w, h = panels[0].size
if not all(panel.size == (w, h) for panel in panels):
    parser.error("source and both captures must have identical native dimensions")
canvas = Image.new("RGB", (3*w, h+24), "#e9e6dc")
draw = ImageDraw.Draw(canvas)
labels = ("Pinned Blender", "Portable glTF", "Renderer-side toon (two bands)")
if args.fixture:
    labels = ("Synthetic control", "Synthetic portable", "Synthetic two-band")
for i, (panel, label) in enumerate(zip(panels, labels)):
    canvas.paste(panel, (i*w, 24), panel)
    draw.text((i*w+8, 5), label, fill="#222222")
canvas.save(args.output)
