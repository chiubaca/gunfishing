"""Matched clay evidence. Blender renders into scratch; system Python assembles sheets."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / "blockout"


def render_panels(panel_dir):
    import math
    import bpy
    from mathutils import Vector

    sys.dont_write_bytecode = True
    sys.path.insert(0,str(HERE))
    from build import BASE, OUT, GLB, LOCK, SOLE, digest
    sys.path.insert(0,str(OLD))
    from review import EXTRA, RIG, control_centres, pose, render, setup

    assert tuple(map(digest,(BASE,GLB))) == LOCK
    bpy.ops.wm.open_mainfile(filepath=str(BASE),load_ui=False)
    centres = control_centres()
    panel_dir.mkdir(parents=True,exist_ok=True)
    for label,source in (("old",BASE),("new",OUT)):
        bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False)
        s, cam = setup()
        pose("Walk",18)
        # Same approximation to Riverside's gameplay camera as Design 01.
        render(s,cam,panel_dir/f"{label}-walk.png", (0,0,1.96),(9.7,6,6.8-1.96),810,630)
        for action,frame,side in EXTRA:
            pose(action,frame)
            sign = -1 if side=="R" else 1
            direction = (7*sign,-1.9,.85) if action=="Run" else (7*sign,3,.9)
            render(s,cam,panel_dir/f"{label}-{action}{frame}.png",centres[action,frame],
                   direction,370,355,1.56)

        # Fully geometric shadows for the design panel; no cavity effect,
        # texture, ortho floor card, painted tread or on-mesh annotation.
        rig=bpy.data.objects[RIG]
        rig.data.pose_position="REST"
        bpy.context.view_layer.update()
        for o in list(s.objects):
            if o.type=="LIGHT":
                o.hide_render=True
        s.render.engine="CYCLES"
        s.cycles.device="CPU"
        s.cycles.samples=32
        s.cycles.use_denoising=True
        s.cycles.max_bounces=4
        s.view_settings.view_transform = "AgX"
        s.world=bpy.data.worlds.new("Review ambient")
        s.world.use_nodes=True
        bg = s.world.node_tree.nodes.get("Background")
        bg.inputs["Color"].default_value=(.25,.25,.25,1)
        bg.inputs["Strength"].default_value=.46
        mat=bpy.data.materials.new("Review clay")
        mat.use_nodes=True
        bsdf=mat.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Base Color"].default_value=(.54,.54,.54,1)
        bsdf.inputs["Roughness"].default_value=.83
        bsdf.inputs["Specular IOR Level"].default_value=.20
        bpy.context.view_layer.material_override=mat
        # In grazing Cycles light the smooth long Boolean n-gons in
        # Design 01 create triangular shadow terminators unrelated to
        # groove width. Use actual face normals on both soles for the
        # close-up only. Staged Walk and bent poses keep saved shading.
        for o in s.objects:
            if o.name.startswith(SOLE):
                for face in o.data.polygons:
                    face.use_smooth=False

        def light(name, location, target, energy, size):
            d=bpy.data.lights.new(name,"AREA")
            d.energy,d.shape,d.size=energy,"DISK",size
            o=bpy.data.objects.new(name,d)
            s.collection.objects.link(o)
            o.location=location
            o.rotation_euler=(Vector(target)-o.location).to_track_quat("-Z","Y").to_euler()
            return o

        key = light("Clay rake", (2.7,-3.3,2.55),(0,0,.3),480,1.5)
        fill = light("Clay fill",(-2,2,1.3),(0,0,.4),100,2.7)
        rim = light("Clay rim",(1.3,1.6,2.5),(0,0,.4),90,1.5)
        render(s,cam,panel_dir/f"{label}-side.png",(.53,-.05,.385),(7,0,0),680,425,1.31)
        key.location.x *= -1
        key.rotation_euler=(Vector((0,0,.3))-key.location).to_track_quat("-Z","Y").to_euler()
        render(s,cam,panel_dir/f"{label}-threeq.png",(0,-.07,.379),(-4.2,-7,2.35),680,425,2.04)

        for o in s.objects:
            if o.type=="MESH" and not o.name.startswith(SOLE):
                o.hide_render=True
        key.location = (1.55,-1.65,-1.00)
        key.rotation_euler=(-key.location).to_track_quat("-Z","Y").to_euler()
        key.data.energy,key.data.size = 158,.80
        fill.location = (-1.55,.90,-1.18)
        fill.rotation_euler=(-fill.location).to_track_quat("-Z","Y").to_euler()
        fill.data.energy,fill.data.size = 30,1.9
        rim.hide_render=True
        s.render.resolution_x,s.render.resolution_y = 680,530
        cam.location=(0,-.0495,-4)
        cam.rotation_euler=(math.pi,0,0) # floor-up orthographic, toes up on the page
        cam.data.ortho_scale=1.76
        s.render.filepath=str(panel_dir/f"{label}-underside.png")
        bpy.ops.render.render(write_still=True)


def sheets(panel_dir):
    from PIL import Image, ImageDraw, ImageFont

    froot=Path("/usr/share/fonts/truetype/dejavu")
    normal=lambda n:ImageFont.truetype(str(froot/"DejaVuSans.ttf"),n)
    bold=lambda n:ImageFont.truetype(str(froot/"DejaVuSans-Bold.ttf"),n)
    ink, dim, bg = "#f1f1ea", "#b8c8c8", "#20282a"

    def start(title,subtitle,width,height,first_col,second_col):
        page=Image.new("RGB",(width,height),bg)
        draw=ImageDraw.Draw(page)
        draw.text((22,14),title,font=bold(28),fill=ink)
        draw.text((23,50),subtitle,font=normal(16),fill=dim)
        draw.line((22,80,width-22,80),fill="#586b6c")
        draw.text((first_col,92),"DESIGN 01",font=bold(15),fill=dim)
        draw.text((second_col,92),"SOLE 02",font=bold(15),fill=dim)
        return page,draw

    def paste(page,name,label,x,y,max_size=None):
        with Image.open(panel_dir/f"{label}-{name}.png") as source:
            im=source.convert("RGB")
            if max_size:
                im.thumbnail(max_size,Image.Resampling.LANCZOS)
            page.paste(im,(x,y))

    page,d = start("Angler / outsole construction","Bind stance · matched orthographic cameras · neutral clay",
                   1418,1666,22,716)
    for name,title,y in (("side","LEFT BOOT · OUTER SIDE",121),
                         ("threeq","FRONT THREE-QUARTER",581),
                         ("underside","FLOOR-UP · TOES UP · RAKING LIGHT",1041)):
        d.text((22,y),title,font=bold(14),fill=ink)
        for x,label in ((22,"old"),(716,"new")):
            paste(page,name,label,x,y+24)
    d.text((22,1609),"Underside is isolated to show recesses and bearing pads. No change to upper or hardware.",
           font=normal(15),fill=dim)
    page.save(HERE/"shape.png",optimize=True)

    page,d = start("Angler / Walk f18","Matched gameplay distance · Riverside home-facing camera approximation, rendered in Blender",
                   1418,682,22,716)
    paste(page,"walk","old",22,122,(680,530))
    paste(page,"walk","new",716,122,(680,530))
    page.save(HERE/"gameplay.png",optimize=True)

    page,d = start("Angler / marked bent poses","Scope: outsole versus clothing only · overlaps retained at deep Sprint · 24 fps",
                   796,1684,22,404)
    for i,(name,title) in enumerate((("Run4","RUN f4 · RIGHT"),("Run12","RUN f12 · LEFT"),
                                     ("Sprint4.25","SPRINT f4.25 · RIGHT"),
                                     ("Sprint10.25","SPRINT f10.25 · LEFT"))):
        y=121+i*386
        d.text((22,y),title,font=bold(14),fill=ink)
        for x,label in ((22,"old"),(404,"new")):
            paste(page,name,label,x,y+24)
    page.save(HERE/"clearance.png",optimize=True)


if __name__=="__main__":
    if "--" in sys.argv:
        render_panels(Path(sys.argv[sys.argv.index("--")+1]).resolve())
    else:
        sheets(Path(sys.argv[1]).resolve())
