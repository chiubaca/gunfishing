"""Assemble labeled evidence from the decode and the unhidden Blender renders."""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageColor, ImageDraw, ImageFont

from register import ARM, JPG, OUT

BG = "#161f29"
FG = "#f0f3f6"
R_COLOR = "#ffb067"
L_COLOR = "#60ddff"
CROP = (299, 336, 438, 435)  # match overlay crop on native 704×572 decode
WINDOW = (274, 318, 475, 437)
LANCZOS = Image.Resampling.LANCZOS


def font(size):
    return ImageFont.truetype("DejaVuSans.ttf", size)


def caption(img, xy, value, size=17, color=FG):
    ImageDraw.Draw(img).text(xy, value, fill=color, font=font(size))


def load(path):
    return Image.open(path).convert("RGB")


def grid(title, subtitle, tiles, cols, size, path):
    w, h = size
    gap, header, label = 8, 73, 31
    rows = (len(tiles)+cols-1)//cols
    img = Image.new("RGB", (gap+(w+gap)*cols, header+(h+label+gap)*rows+gap), BG)
    caption(img, (gap+3, 7), title, 24)
    caption(img, (gap+3, 42), subtitle, 15)
    for i, (tile, name) in enumerate(tiles):
        x, y = gap+(i % cols)*(w+gap), header+(i//cols)*(h+label+gap)
        # Contain instead of stretching. Full gameplay tile keeps exact pixels.
        if tile.size != size:
            tile = tile.copy()
            tw, th = tile.size
            scale = min(w/tw, h/th)
            tile = tile.resize((round(tw*scale), round(th*scale)), LANCZOS)
        img.paste(tile, (x+(w-tile.width)//2, y+(h-tile.height)//2))
        caption(img, (x+4, y+h+3), name)
    img.save(OUT / path, optimize=True)


def annotate(tile, series, crop=None, size=None):
    crop = crop or (0, 0, *tile.size)
    tile = tile.crop(crop)
    size = size or tile.size
    tile = tile.resize(size, LANCZOS)
    d = ImageDraw.Draw(tile)
    for side, color in (("R", R_COLOR), ("L", L_COLOR)):
        pts = [((x-crop[0])*size[0]/(crop[2]-crop[0]), (y-crop[1])*size[1]/(crop[3]-crop[1]))
               for x, y, _ in series[side]]
        d.line(pts, fill="#15212c", width=6)
        d.line(pts, fill=color, width=3)
        for i, (x, y) in enumerate(pts):
            r = 4
            d.ellipse((x-r, y-r, x+r, y+r), fill=color, outline="#15212c", width=1)
            dx, dy = (-10,-18) if side == "R" else (6, -13)
            if i == 0:
                # In the crowded front projection, avoid writing both shoulder
                # labels over the same neckline and actual elbow line.
                dx, dy = (-29, -16) if side == "R" else (7, -26)
            d.text((x+dx, y+dy), side + "SEWH"[i], fill=color, font=font(12),
                   stroke_width=2, stroke_fill="#15212c")
    return tile


def main(scratch):
    reg = json.loads((OUT / "registration.json").read_text())
    f = reg["best_scene_frame"]
    decoded = lambda g: load(scratch / f"decoded-{g-1:02d}.png")
    orig = decoded(f)
    render = load(scratch / f"gameplay-{f:02d}.png")
    view = lambda k, g=f: load(scratch / f"{k}-{g:02d}.png")
    joints = json.loads((scratch / "view-joints.json").read_text())
    screen = load(JPG).crop(tuple(reg["screenshot_content_box"]))
    align = load(scratch / "aligned.png")
    grid(
        f"Cast f{f}  |  Exact gameplay match",
        f"Frame index {f-1} at {(f-1)/24:.3f} s, 24 fps  ·  JPEG bars removed; playback untouched",
        [(screen, "User JPEG content, scaled to decoded size"),
         (orig, f"Published MP4 — f{f} unchanged, original 704×572")],
        2, orig.size, f"matched-f{f}.png",
    )
    roi = tuple(ARM)
    grid(f"Cast f{f}  |  Enlarged gameplay arm crop",
         "Same registered rectangle  ·  unlabeled pixels; no visibility or pose changes",
         [(screen.crop(roi), "User JPEG"), (align.crop(roi), "Registered decode")],
         2, (640, 480), f"matched-f{f}-arm-crop.png")
    anyframes = [1, 31, 32, 34, 36, 38, 40, 41, 42, 43, 44, 45, 46, 48, 52, 61]
    grid("Cast  |  Gameplay sequence around the screenshot",
         "One fixed crop on the decoded gameplay camera  ·  no diagnostic colors",
         [(decoded(g).crop(WINDOW), f"f{g:02d}" + (" · exact match" if g == f else " · ready" if g == 1 else "")) for g in anyframes],
         4, (362, 214), "gameplay-window.png")
    grid(f"Cast f{f}  |  Alternate neutral views",
         "Same evaluated pose; R outer, opposite L side, front  ·  no mesh hidden or recolored for diagnosis",
         [(view(k), label) for k, label in (
             ("right", "R outer • rod arm"), ("left", "L outer • free arm"),
             ("front", "Chest front • both arms"))],
         3, (481, 414), f"matched-f{f}-other-views.png",
    )
    near = [1, 38, 41, f, 43, 48]
    grid("Cast  |  Compare both arms before and after the screenshot",
         "Fixed alternate cameras; all source objects retain animated visibility  ·  first row R outer, second L outer",
         [(view(k, g), f"{k[0].upper()} side · f{g:02d}" + (" matched" if g == f else " ready" if g == 1 else ""))
          for k in ("right", "left") for g in near],
         6, (262, 226), "side-neighbors.png",
    )
    js = joints[str(f)]
    grid(f"Cast f{f}  |  Joint identification only",
         "Orange R = rod arm · cyan L = free arm · S shoulder, E elbow, W wrist, H hand-bone tail · hidden joints still plotted",
         [(annotate(orig, js["gameplay"], CROP, (436, 311)), "MP4 crop • diagnostic overlay"),
          (annotate(view("right"), js["right"], size=(436, 375)), "R outer • diagnostic overlay"),
          (annotate(view("left"), js["left"], size=(436, 375)), "L outer • diagnostic overlay")],
         3, (436, 375), f"matched-f{f}-joints.png",
    )
    mask = np.load(scratch / "matched-owner.npy")
    ids = json.loads((OUT / "silhouette.json").read_text())
    x0, y0, x1, y1 = ids["pixel_box"]
    region = np.asarray(orig.crop((x0, y0, x1, y1)), dtype=np.float32).copy()
    colors = {
        "sleeve_R": "#ffdc7b", "arm_R": "#ff9161", "cuff_R": "#e84b39", "hand_R": "#ed79aa",
        "sleeve_L": "#b0e7ed", "arm_L": "#3bbcb1", "cuff_L": "#16a6fd", "hand_L": "#b093ff",
    }
    for name, col in colors.items():
        found = mask == ids["ids"].index(name)
        region[found] = .40 * region[found] + .60 * np.array(ImageColor.getrgb(col))
    tinted = orig.copy()
    tinted.paste(Image.fromarray(np.rint(region).astype(np.uint8)), (x0, y0))
    box = (309, 333, 436, 434)
    panels = [(orig.crop(box), "Original MP4 crop"),
              (tinted.crop(box), "Same crop • visible ID colors")]
    grid(f"Cast f{f}  |  What owns each visible arm surface?",
         "Color at nearest evaluated triangle per gameplay pixel; continuous surface IDs, not a re-light or isolation.",
         panels, 2, (508, 404), f"matched-f{f}-visibility.png")
    target = OUT / f"matched-f{f}-visibility.png"
    old = load(target)
    plate = Image.new("RGB", (old.width, old.height+47), BG)
    plate.paste(old)
    d = ImageDraw.Draw(plate)
    for i, (name, col) in enumerate(colors.items()):
        x, y = 15 + (i % 4)*252, old.height-4 + (i//4)*23
        d.rectangle((x, y+4, x+14, y+16), fill=col)
        caption(plate, (x+21, y), f"{name[-1]} {name[:-2].replace('arm', 'bare arm')}", 15)
    plate.save(target, optimize=True)
    # Establish playback equivalence for the reopened exact camera by comparing
    # with the decoded frame, independent of the JPEG registration.
    e = np.asarray(orig.convert("L"), dtype=float) - np.asarray(render.convert("L"), dtype=float)
    body = e[217:546, 219:565]
    stats = lambda z: {"mae_luma_8bit": float(np.abs(z).mean()), "rmse_luma_8bit": float(np.sqrt(np.square(z).mean()))}
    (OUT / "render-equivalence.json").write_text(json.dumps({
        "scene_frame": f, "comparison": "reopened frozen source Workbench, 704x572, same neutral review override; vs original GStreamer RGB decode",
        "body_roi_decoded_pixels": [219, 217, 565, 546],
        "full": stats(e), "body": stats(body),
    }, indent=2) + "\n")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
