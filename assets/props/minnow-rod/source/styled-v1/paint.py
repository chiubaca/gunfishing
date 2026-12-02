"""Paint a small opaque sRGB base-colour atlas; no lighting, photos, or random noise."""
from pathlib import Path

PALETTE = {
    "rosewood": "#81513B", "wood-oxblood": "#704232", "wood-tan": "#926447",
    "wood-end": "#52332A", "cork-edge": "#B5753C", "cork-gold": "#DDA45E",
    "cap": "#342828", "cap-edge": "#4F3931", "cap-bevel": "#62493E",
    "seat": "#363B45", "seat-recess": "#292C35", "seat-edge": "#616977",
    "seat-face": "#4F5864", "brass": "#DA9C42", "brass-lip": "#F4BE62",
    "brass-step": "#A9702D", "brass-dark": "#855622",
    "spool-navy": "#144A73", "spool-blue": "#1873AB", "spool-glint": "#64C3DB",
    "fin-blue": "#236FA3", "fin-edge": "#3894B7", "fin-dark": "#165279",
    "eye-base": "#EFD7A1", "eye-ink": "#122B3E", "cream": "#F3DFB0",
}
GRAPHITE = "#484852"
BAIL = "#E5A344"
LINE = "#A4937E"
TILES = {
    **{name: (i % 8 * 40, i // 8 * 40, 40, 40) for i, name in enumerate(PALETTE)},
    "cork": (16, 192, 448, 176),
    "knob-cork": (512, 192, 448, 176),
    "winding": (16, 400, 448, 144),
    "flange": (512, 400, 448, 144),
    "fish-body": (16, 576, 448, 224),
    "emblem": (512, 576, 192, 192),
    "eye": (768, 576, 192, 192),
}
SIZE = (1024, 832)
PAD = 8


def generate(path):
    from PIL import Image, ImageDraw

    # Supersampling gives deliberate, repeatable antialiasing at painted edges.
    scale = 3
    image = Image.new("RGB", tuple(v * scale for v in SIZE), "#503B2E")
    canvas = ImageDraw.Draw(image)

    def painter(name, bg):
        x, y, w, h = TILES[name]
        canvas.rectangle((x*scale, y*scale, (x+w)*scale-1, (y+h)*scale-1), fill=bg)

        def points(coords):
            return [(round((x+PAD+u*(w-2*PAD))*scale),
                     round((y+PAD+v*(h-2*PAD))*scale)) for u, v in coords]

        def poly(coords, color):
            canvas.polygon(points(coords), fill=color)

        def box(u1, v1, u2, v2, color):
            canvas.rectangle(points(((u1, v1), (u2, v2))), fill=color)

        def oval(cx, cy, rx, ry, color):
            canvas.ellipse(points(((cx-rx, cy-ry), (cx+rx, cy+ry))), fill=color)

        return poly, box, oval

    for name, colour in PALETTE.items():
        painter(name, colour)

    # Circumference runs horizontally. Paint only intentional turned bands
    # and a few hand-cut cork marks; no directional light is stored here.
    p, b, _ = painter("cork", "#D29A57")
    for row in (.21, .43, .66, .87):
        b(-.015, row, 1.015, row+.013, "#A6713D")
        b(-.015, row+.014, 1.015, row+.020, "#E6AE65")
    for u, v, w in ((.08, .33, .018), (.26, .73, .026), (.37, .11, .020),
                    (.49,.56,.016), (.60,.29,.028), (.79,.78,.019),
                    (.88,.49,.021), (.93,.15,.015), (.13,.92,.024)):
        p(((u, v), (u+w, v-.012), (u+w*.83, v+.014), (u+.004, v+.019)), "#AB733D")

    p, b, _ = painter("knob-cork", "#DE9D54")
    b(-.015,-.02,1.015,.047,"#855532")
    b(-.015,.048,1.015,.11,"#BA7C3D")
    b(-.015,.93,1.015,1.02,"#C18B4D")
    for u, v, w in ((.11,.40,.025),(.31,.68,.03),(.48,.56,.020),(.73,.26,.02),(.9,.7,.026)):
        p(((u,v),(u+w,v-.022),(u+w*.8,v+.024),(u,v+.035)), "#B4773F")

    _, b, _ = painter("winding", "#258DBF")
    b(-.015,-.02,1.015,.082,"#1B6C9A")
    b(-.015,.93,1.015,1.02,"#1D719E")
    for r in range(7):
        t = .105 + r*.115
        b(-.015,t,1.015,t+.024,"#206FA2")
        b(-.015,t+.024,1.015,t+.045,"#46ADCF")

    p, b, _ = painter("flange", "#DA9C42")
    b(-.015,.86,1.015,1.02,"#CE8B38")
    for i in range(8):
        u = (i+.5)/8
        p(((u-.011,.31),(u+.009,.31),(u+.014,.45),(u+.008,.61),
           (u-.010,.61),(u-.014,.46)), "#785627")

    # Fish skin: cream counter-coloured belly with a broken-edge gill shape;
    # the two existing modeled eyes receive painted pupils.
    p, _, _ = painter("fish-body", "#2586B8")
    p(((-.015,-.02),(.10,-.02),(.11,.31),(.14,.54),(.09,.85),
       (.085,1.02),(-.015,1.02)), "#226694")
    p(((.95,-.02),(1.015,-.02),(1.015,1.02),(.91,1.02),(.88,.76),(.925,.42)), "#226694")
    p(((.42,-.02),(.96,-.02),(.94,.15),(.90,.27),(.925,.43),
       (.865,.57),(.82,.73),(.75,.82),(.65,.70),(.615,.55),
       (.582,.40),(.62,.25),(.50,.15)), "#F1DEB2")
    p(((.61,.28),(.69,.36),(.75,.40),(.87,.39),(.91,.33),
       (.88,.42),(.74,.45),(.66,.39)), "#C59D68")
    for u in (.15, .36):
        p(((u,.39),(u+.047,.45),(u+.055,.53),(u+.030,.52)), "#50A7C7")

    p, _, o = painter("emblem", "#342828")
    p(((.255,.50),(.325,.398),(.456,.374),(.511,.304),(.574,.392),
       (.643,.429),(.744,.353),(.735,.498),(.744,.644),(.627,.566),
       (.55,.616),(.489,.649),(.371,.625),(.292,.571)), "#E1C797")
    o(.354,.479,.020,.020,"#4F3931")

    _, _, o = painter("eye", "#EFD7A1")
    o(.48,.50,.357,.347,"#F5E4B8")
    o(.455,.51,.278,.283,"#14283A")
    o(.373,.404,.091,.085,"#FFF2CD")

    image.resize(SIZE, Image.Resampling.LANCZOS).save(path, compress_level=9)


if __name__ == "__main__":
    generate(Path(__file__).resolve().with_name("minnow-pigments.png"))
