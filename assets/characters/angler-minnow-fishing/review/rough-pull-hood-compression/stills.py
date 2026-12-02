"""Render matched proof PNGs to scratch; pack neutral before/after sheets."""
import argparse
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
VIEWS = {
    "shoulder": ("Prior rod-space shoulder", "Pull review | shoulder context", (900,650),
                 (248,250,259.75,268.46875,280,287,294,296)),
    "oblique": ("Saved full-figure oblique", "Rough | full figure oblique", (704,572),
                (250,254.28125,259.75,264.34375,287,294)),
    "gameplay": ("V3 Gameplay", "V3 • Gameplay", (704,572),
                 (250,254.28125,259.75,264.34375,287,294)),
    "front": ("V3 Front — residual seam angle", "V3 • Front", (704,572),
              (250,259.75,268.46875,285.5,287,294)),
}


def raw(root, version, view, f):
    return root / version / view / f"{f:g}.png"


def render(root, version):
    import bpy
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from measure import CAMERAS, OFFSET, SCENE, set_frame, view_setup
    from render_wrap import PALM, SLEEVE, TIP

    s = bpy.data.scenes[SCENE]
    bpy.context.window.scene = s
    set_frame(s,1)
    shoulder = view_setup(s)
    s.render.engine = "BLENDER_WORKBENCH"
    s.render.film_transparent = True
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGBA"
    s.render.resolution_percentage = 100
    s.display.render_aa = "8"
    shade = s.display.shading
    shade.color_type, shade.show_cavity, shade.background_type = "OBJECT", True, "WORLD"
    rod_children = set(s.objects[OFFSET].children_recursive)
    for obj in s.objects:
        if obj.type not in {"MESH", "CURVE"}:
            continue
        value = .65
        if obj in rod_children:
            value = .18 if obj.name.startswith(("Blank", "Line", "Single winding knob")) else .31
        if obj.name in (*SLEEVE, PALM):
            value = .37
        if obj.name in TIP:
            value = .81
        obj.color = (value,value,value,1)
    # Render only: the registration floor is not part of the character
    # silhouette. No other visibility changes. Nothing is saved to the blend.
    s.objects["Rough | ground registration"].hide_render = True
    for view, (_, name, size, frames) in VIEWS.items():
        s.camera = shoulder if name == CAMERAS[-1] else s.objects[name]
        s.render.resolution_x, s.render.resolution_y = size
        for f in frames:
            set_frame(s,f)
            out = raw(root,version,view,f)
            out.parent.mkdir(parents=True, exist_ok=True)
            s.render.filepath = str(out)
            bpy.ops.render.render(write_still=True)


def pack(root, review):
    from PIL import Image, ImageChops, ImageDraw, ImageFont

    fonts = Path("/usr/share/fonts")
    regular = next(fonts.rglob("DejaVuSans.ttf"))
    bold = next(fonts.rglob("DejaVuSans-Bold.ttf"))
    font = lambda size, heavy=False: ImageFont.truetype(str(bold if heavy else regular),size)
    report = {}
    for view,(title, _, size, frames) in VIEWS.items():
        cols = 4 if len(frames)==8 else 3
        tw = 427 if view=="shoulder" else 396
        th = round(tw*size[1]/size[0])
        margin, gutter, top, label_w = 12, 7, 69, 109
        row_pitch = 2*th+35
        width = label_w+cols*(tw+gutter)+margin
        height = top+(len(frames)//cols)*row_pitch+margin
        page=Image.new("RGB",(width,height),"#172029")
        d=ImageDraw.Draw(page)
        d.text((margin,10),f"Pull-local rolled throat | {title}",fill="#f6f8f9",font=font(24,True))
        d.text((margin,41),"Matched neutral Workbench • no character or gear hidden • only the hood corrective changes",
               fill="#c4d0da",font=font(15))
        report[view]={}
        for i,f in enumerate(frames):
            pg,col=divmod(i,cols)
            x,y=label_w+col*(tw+gutter),top+pg*row_pitch
            d.text((x,y),f"f{f}",fill="#bbc9d3",font=font(16))
            ms=[]
            rgba=[]
            for j,tag in enumerate(("base","compression")):
                yy=y+23+j*(th+gutter)
                if col==0:
                    label="v3c\nBaseline" if j==0 else "Hood\nStudy"
                    d.multiline_text((margin,yy+9),label,fill="#f6f8f9",font=font(16,True),spacing=2)
                with Image.open(raw(root,tag,view,f)) as src:
                    im=src.convert("RGBA")
                rgba.append(im.tobytes())
                ms.append(im.getchannel("A").point([0]*128+[255]*128))
                im.thumbnail((tw,th),Image.Resampling.LANCZOS)
                plate=Image.new("RGBA",im.size,"#3e3e3e")
                plate.alpha_composite(im)
                page.paste(plate.convert("RGB"),(x,yy))
            mask=ImageChops.difference(*ms)
            count=mask.histogram()[255]
            report[view][str(f)] = dict(silhouette_xor_px=count, baseline_coverage_px=ms[0].histogram()[255],
                                        full_resolution_px=size, xor_bbox_xyxy=mask.getbbox(),
                                        identical_RGBA=(rgba[0]==rgba[1]))
        page.save(review/f"matched-{view}.png",compress_level=7)
    (review/"still-silhouettes.json").write_text(json.dumps(report,indent=2)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    p.add_argument("--render",choices=("base","compression"))
    p.add_argument("--pack",type=Path)
    args=p.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else None)
    if bool(args.render)==bool(args.pack):
        p.error("Choose exactly one of --render or --pack.")
    if args.render:
        render(args.root.resolve(),args.render)
    else:
        pack(args.root.resolve(),args.pack.resolve())
