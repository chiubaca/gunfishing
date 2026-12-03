"""Compose labeled matched clay PNG sheets. Requires Pillow and DejaVu Sans."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
PANELS = HERE/"_panels"
FONT = Path("/usr/share/fonts/truetype/dejavu")
BG, INK, SUB, LINE = "#20282c", "#f4f2ec", "#c0cbcb", "#4d5b60"


def compose(filename, title, sub, rows, size=None):
    margin, gutter, row_label, header = 22, 8, 28, 124
    widths, heights = size or Image.open(PANELS/f"control-{rows[0][1][0]}.png").size
    columns = 2*len(rows[0][1])
    w = margin*2+widths*columns+gutter*(columns-1)
    h = header+len(rows)*(heights+row_label+gutter)+margin
    out = Image.new("RGB",(w,h),BG)
    d = ImageDraw.Draw(out)

    def text(x,y,msg,px,bold=False,color=INK):
        font = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
        d.text((x,y),msg,font=ImageFont.truetype(str(FONT/font),px),fill=color)

    text(margin,18,title,28,True)
    text(margin,55,sub,16,color=SUB)
    d.line((margin,82,w-margin,82),fill=LINE)
    for j in range(columns):
        x = margin+j*(widths+gutter)
        text(x+6,95,("BOOT FLEX 02  /  CONTROL" if j%2==0 else "BOOT DESIGN 01  /  BLOCKOUT"),
             14,True, SUB if j%2==0 else INK)
    for ri,(label,cells) in enumerate(rows):
        y = header+ri*(heights+row_label+gutter)
        for ci,suffix in enumerate(cells):
            x = margin+(2*ci)*(widths+gutter)
            text(x+6,y+2,label[ci] if isinstance(label,tuple) else label,16)
            for j,tag in enumerate(("control","candidate")):
                panel = Image.open(PANELS/f"{tag}-{suffix}.png").convert("RGB")
                if panel.size != (widths, heights):
                    panel = panel.resize((widths, heights),Image.Resampling.LANCZOS)
                out.paste(panel,(x+j*(widths+gutter),y+row_label))
    out.save(HERE/filename,optimize=True)


compose("stance.png","Angler boots  /  neutral construction",
        "Bind stance · matched orthographic scale · both feet on the original sole plane",
        [("Front",("front",)),("Character right side",("side",)),
         ("Rear",("rear",)),("Front three-quarter",("three-quarter",))])
compose("gameplay.png","Angler boots  /  gameplay distance",
        "Walk f18 standing sampler · 41° Riverside desktop camera, outside the bank view · Blender clay, not live replay",
        [("Full character",("gameplay",))],size=(720,560))
compose("bent-fit.png","Angler boots  /  ankle fit at native gait frames",
        "Authored Blender frames at 24 fps · same pose and crop within each pair · target foot not isolated",
        [(("Run f3 · right, outer","Run f11 · left, outer"),("Run3-outer","Run11-outer")),
         (("Run f3 · right, heel","Run f11 · left, heel"),("Run3-heel","Run11-heel")),
         (("Sprint f4 · right, outer","Sprint f10 · left, outer"),("Sprint4-outer","Sprint10-outer")),
         (("Sprint f4 · right, heel","Sprint f10 · left, heel"),("Sprint4-heel","Sprint10-heel"))],
        size=(365,374))
compose("clearance.png","Angler boots  /  unresolved accessory clearance",
        "Nearby samples with largest clothing overlap · Blender geometry diagnostic · control and candidate at identical poses",
        [(("Run f4 · right, strap/cuff","Run f12 · left, strap/cuff"),("Run4-clearance","Run12-clearance")),
         (("Sprint f4.25 · right, loop/shorts","Sprint f10.25 · left, loop/shorts"),
          ("Sprint4.25-clearance","Sprint10.25-clearance"))],
        size=(365,374))
