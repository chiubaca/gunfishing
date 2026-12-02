"""Matched neutral figures at unchanged cameras; compare silhouette masks at render resolution."""
import argparse
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
FRAMES = (250, 254, 259, 270, 280, 287, 294)
VIEWS = {
    "front": ("V3 Front", "V3 • Front"),
    "oblique": ("Saved full-figure oblique", "Rough | full figure oblique"),
    "06-gameplay": ("06 Gameplay scale", "06 • Gameplay scale"),
    "v3-gameplay": ("V3 Gameplay", "V3 • Gameplay"),
}
ROLES = ("wrist_base", "sleeve_pressure", "hood_only_study")
LABELS = ("Verified\nwrist base", "Sleeve + roll\npressure", "Earlier hood-\nonly study¹")
SIZE = (704, 572)


def raw(root, role, view, frame):
    return root / role / view / f"{frame:g}.png"


def render(root, role, frames):
    import bpy
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from measure_pressure import FLOOR
    from measure import OFFSET, SCENE, set_frame
    from render_wrap import PALM, SLEEVE, TIP

    scene = bpy.data.scenes[SCENE]
    bpy.context.window.scene = scene
    set_frame(scene,1)
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.resolution_x, scene.render.resolution_y = SIZE
    scene.render.resolution_percentage = 100
    scene.display.render_aa = "8"
    shade = scene.display.shading
    shade.color_type, shade.show_cavity, shade.background_type = "OBJECT", True, "WORLD"
    rod_children = set(scene.objects[OFFSET].children_recursive)
    for ob in scene.objects:
        if ob.type not in {"MESH","CURVE"}:
            continue
        v = .65
        if ob in rod_children:
            v = .18 if ob.name.startswith(("Blank","Line","Single winding knob")) else .31
        if ob.name in (*SLEEVE,PALM):
            v = .37
        if ob.name in TIP:
            v = .81
        ob.color = (v,v,v,1)
    # The registration plane is not part of the silhouette. Nothing else is
    # hidden, transformed, changed or saved. Matched legacy clay settings.
    scene.objects[FLOOR].hide_render = True
    for view,(_,camera) in VIEWS.items():
        scene.camera = scene.objects[camera]
        for f in frames:
            set_frame(scene,f)
            out = raw(root,role,view,f)
            out.parent.mkdir(parents=True,exist_ok=True)
            scene.render.filepath = str(out)
            bpy.ops.render.render(write_still=True)


def pack(root, output, frames, prefix):
    from PIL import Image, ImageChops, ImageDraw, ImageFont
    def font(size, bold=False):
        return ImageFont.truetype("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf",size)
    stats = {}
    for view,(title,_) in VIEWS.items():
        tw, th = 375, round(375*SIZE[1]/SIZE[0])
        label, gutter = 129, 8
        cols = min(4,len(frames))
        header = 91
        group = 27 + len(ROLES)*(th+gutter)
        width = label+cols*(tw+gutter)+7
        height = header + ((len(frames)+cols-1)//cols)*group+8
        page = Image.new("RGB",(width,height),"#172029")
        draw = ImageDraw.Draw(page)
        draw.text((12,9),f"Pull | {title}",font=font(25,True),fill="#f6f8f9")
        draw.text((12,42),"Fixed cameras · same neutral render settings · no character or gear hidden",
                  font=font(15),fill="#c4d0da")
        draw.text((12,63),"¹ Hood-only is the published comparison on v3c, not on the verified wrist base.",
                  font=font(14),fill="#c4d0da")
        stats[view] = {}
        for i,f in enumerate(frames):
            y = header+(i//cols)*group
            x = label+(i%cols)*(tw+gutter)
            draw.text((x,y),f"f{f:.10g}",font=font(16,True),fill="#bbc9d3")
            masks, rgba = {}, {}
            for j,(role,caption) in enumerate(zip(ROLES,LABELS,strict=True)):
                top = y + 22+j*(th+gutter)
                if i%cols==0:
                    draw.multiline_text((11,top+5),caption,font=font(15,True),fill="#f6f8f9",spacing=2)
                with Image.open(raw(root,role,view,f)) as src:
                    im = src.convert("RGBA")
                assert im.size == SIZE
                masks[role] = im.getchannel("A").point([0]*128+[255]*128)
                rgba[role] = im.tobytes()
                im.thumbnail((tw,th),Image.Resampling.LANCZOS)
                plate = Image.new("RGBA",im.size,"#3e3e3e")
                plate.alpha_composite(im)
                page.paste(plate.convert("RGB"),(x,top))
            def comparison(ref):
                a,b = masks[ref],masks["sleeve_pressure"]
                xor = ImageChops.difference(a,b)
                return dict(xor_px=xor.histogram()[255],reference_coverage_px=a.histogram()[255],
                            added_px=ImageChops.subtract(b,a).histogram()[255],
                            removed_px=ImageChops.subtract(a,b).histogram()[255],
                            xor_bbox_xyxy=xor.getbbox(),identical_RGBA=rgba[ref]==rgba["sleeve_pressure"])
            stats[view][f] = {n:comparison(n) for n in ("wrist_base","hood_only_study")}
        page.save(output/f"{prefix}matched-{view}.png",compress_level=7)
    (output/f"{prefix}still-silhouettes.json").write_text(
        json.dumps(dict(resolution=SIZE,alpha_threshold=128,views=stats),indent=2)+"\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("raw",type=Path)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--render",choices=ROLES)
    g.add_argument("--pack",type=Path)
    p.add_argument("--frames",type=float,nargs="+",default=FRAMES)
    p.add_argument("--prefix",default="")
    a = p.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else None)
    if a.render:
        render(a.raw.resolve(),a.render,a.frames)
    else:
        pack(a.raw.resolve(),a.pack.resolve(),a.frames,a.prefix)
