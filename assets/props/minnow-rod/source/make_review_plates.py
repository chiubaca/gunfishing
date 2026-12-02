"""Internal review compositor; call via build_blockout.py (system Python/Pillow)."""

from pathlib import Path
import sys

from PIL import Image, ImageDraw, ImageFont


SOURCE = Path(__file__).absolute().parent
OUT = SOURCE.parent / "review/blockout-v1"
PAPER, CARD, INK, SUB, RULE = "#dededb", "#ecece9", "#242626", "#4e5352", "#babeba"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans"
LABELS = {
    "side": ("01   SIDE / ORTHOGRAPHIC", "Butt at left · four open guides · free-hanging lure proxy"),
    "top": ("02   TOP / ORTHOGRAPHIC", "Aligned to side · same pixels per Blender unit"),
    "front-reel": ("03   FRONT REEL / ORTHOGRAPHIC", "From the tip side · near-clipped ahead of reel"),
    "hero-3q": ("04   HERO / 3/4", "Unstyled assembly"),
    "free-hand-reel": ("05   FREE-HAND SIDE / REEL DETAIL", "External bail, stepped spool and single knob"),
    "equipped-gameplay": ("06   EQUIPPED / GAMEPLAY DISTANCE", "Angler V4 at native scale · static gravity drop"),
    "equipped-grip": ("07   EQUIPPED / GRIP DETAIL", "Right palm grips cork · left index hovers by crank knob"),
}


def type_at(im, xy, text, size, heading=False):
    face = ImageFont.truetype(FONT + ("-Bold" if heading else "") + ".ttf", size)
    ImageDraw.Draw(im).text(xy, text, font=face, fill=INK if heading else SUB)


def safe_save(im, name):
    path = OUT / (name + ".png")
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise RuntimeError(f"Not writing via symlink: {path}")
    im.save(path, optimize=True)


def panel(image, name, size=None):
    if size:
        image = image.copy()
        image.thumbnail(size, Image.Resampling.LANCZOS)
    w, h = image.size
    image_w, image_h = size or (w, h)
    card = Image.new("RGB", (image_w, image_h+58), CARD)
    card.paste(image, ((image_w-w)//2, (image_h-h)//2))
    ImageDraw.Draw(card).line((14,image_h,card.width-14,image_h), fill=RULE)
    title, sub = LABELS[name]
    type_at(card, (14,image_h+8), title, 16, True)
    type_at(card, (14,image_h+31), sub, 14)
    return card


def sheet(title, subtitle, rows):
    gutter, top = 18, 96
    w = max(sum(im.width for im in row) + (len(row)-1)*gutter for row in rows)
    h = sum(max(im.height for im in row) for row in rows) + len(rows)*gutter
    board = Image.new("RGB", (w+gutter*2, h+top), PAPER)
    type_at(board, (gutter, 18), title, 34, True)
    type_at(board, (gutter, 62), subtitle, 17)
    y = top
    for row in rows:
        x = gutter
        for im in row:
            board.paste(im, (x, y))
            x += im.width+gutter
        y += max(im.height for im in row)+gutter
    return board


def composite(raw):
    images = {}
    for name in LABELS:
        with Image.open(raw / (name + ".png")) as png:
            fg = png.convert("RGBA")
            bg = Image.new("RGBA", fg.size, CARD)
            images[name] = Image.alpha_composite(bg, fg).convert("RGB")
        safe_save(panel(images[name], name), name)

    def p(name, w, h):
        return panel(images[name], name, (w, h))

    shapes = sheet("MINNOW / FORM STUDY", "Blockout v1   ·   3.55 BU butt to tip   ·   neutral clay",
                   [[p("side",1344,440)], [p("top",1344,440)],
                    [p("front-reel",357,317), p("hero-3q",568,317),
                     p("free-hand-reel",383,317)]])
    fit = sheet("MINNOW / FIT STUDY", "Blockout v1   ·   actual Angler V4 right-hand socket   ·   no animation",
                [[p("equipped-gameplay",734,551), p("equipped-grip",592,551)]])
    safe_save(shapes, "contact-sheet-form")
    safe_save(fit, "contact-sheet-fit")


if __name__ == "__main__":
    composite(Path(sys.argv[1]))
