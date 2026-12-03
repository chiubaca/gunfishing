"""Make matched Blender clay panels and assemble the registered evidence."""
import importlib.util
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.dont_write_bytecode=True
sys.path.insert(0,str(HERE))
from trace import CONCEPT, VIEWS, TOE, HEEL, FLOOR, model, scale


def render_panels(dst):
    from math import pi
    import bpy
    from mathutils import Vector
    from build import BASE, OUT, LOCK, SOLE, digest, open_blend

    old=HERE.parent/"blockout"
    sys.path.insert(0,str(old))
    spec=importlib.util.spec_from_file_location("design01_review",old/"review.py")
    view=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(view)
    assert digest(BASE)==LOCK
    open_blend(BASE)
    centres=view.control_centres()
    for label,source in (("sole_02",BASE),("sole_03",OUT)):
        open_blend(source)
        s,cam=view.setup()
        view.pose("Walk",18)
        view.render(s,cam,dst/f"{label}-walk.png",(0,0,1.96),(9.7,6,6.8-1.96),810,630)
        for a,f,side in view.EXTRA:
            view.pose(a,f)
            sign=1 if side=="L" else -1
            direction=(7*sign,-1.9,.85) if a=="Run" else (7*sign,3,.9)
            view.render(s,cam,dst/f"{label}-{a}{f}.png",centres[a,f],direction,370,355,1.56)
        bpy.data.objects[view.RIG].data.pose_position="REST"
        bpy.context.view_layer.update()
        sd=s.display.shading
        sd.show_cavity=False
        sd.show_shadows=False
        for o in s.objects:
            if o.type=="MESH" and not (o.name.endswith(".L") or o.name=="Sock • short cream rib.001"):
                o.hide_render=True
        for name,sign in (("outer",1),("inner",-1)):
            view.render(s,cam,dst/f"{label}-{name}.png",(.53,-.0495,.333),(sign*7,0,0),680,362,1.35)
        for o in s.objects:
            if o.type=="MESH":
                o.hide_render=not o.name.startswith(SOLE)
        s.render.engine="CYCLES"
        s.cycles.device="CPU"
        s.cycles.samples=32
        s.cycles.use_denoising=True
        s.cycles.max_bounces=4
        s.view_settings.view_transform="AgX"
        s.world=bpy.data.worlds.new("Review ambient")
        s.world.use_nodes=True
        bg=s.world.node_tree.nodes.get("Background")
        bg.inputs["Color"].default_value=(.25,.25,.25,1)
        bg.inputs["Strength"].default_value=.46
        mat=bpy.data.materials.new("Review floor-up clay")
        mat.use_nodes=True
        bsdf=mat.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Base Color"].default_value=(.54,.54,.54,1)
        bsdf.inputs["Roughness"].default_value=.83
        bpy.context.view_layer.material_override=mat
        for o in s.objects:
            if o.type=="LIGHT":
                o.hide_render=True
        for n,p,e,r in (("Rake",(1.55,-1.65,-1.),158,.80),("Fill",(-1.55,.90,-1.18),30,1.9)):
            d=bpy.data.lights.new(n,"AREA")
            d.energy,d.shape,d.size=e,"DISK",r
            o=bpy.data.objects.new(n,d)
            s.collection.objects.link(o)
            o.location=p
            o.rotation_euler=(-Vector(p)).to_track_quat("-Z","Y").to_euler()
        cam.location=(0,-.0495,-4)
        cam.rotation_euler=(pi,0,0)
        cam.data.ortho_scale=1.82
        s.render.resolution_x,s.render.resolution_y=680,510
        s.render.filepath=str(dst/f"{label}-floor.png")
        bpy.ops.render.render(write_still=True)


def sheets(dst):
    from PIL import Image,ImageDraw,ImageFont

    fontroot=Path("/usr/share/fonts/truetype/dejavu")
    font=lambda n,b=False:ImageFont.truetype(str(fontroot/("DejaVuSans-Bold.ttf" if b else "DejaVuSans.ttf")),n)
    ink,dim,bg="#f4f1e9","#b7c4c5","#20282a"

    def start(w,h,title,sub):
        p=Image.new("RGB",(w,h),bg)
        d=ImageDraw.Draw(p)
        d.text((20,13),title,font=font(28,True),fill=ink)
        d.text((21,52),sub,font=font(16),fill=dim)
        d.line((20,81,w-20,81),fill="#5b6c6d")
        return p,d

    def render(name,label,w=None,flip=False):
        img=Image.open(dst/f"{label}-{name}.png").convert("RGB")
        if flip:
            img=img.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        if w:
            img=img.resize((w,round(w*img.height/img.width)),Image.Resampling.LANCZOS)
        return img

    def cols(d,w):
        for x,n in ((20,"SOLE 02 · LOCKED CONTROL"),(w+34,"SOLE 03 · CANDIDATE")):
            d.text((x,92),n,font=font(15,True),fill=dim)

    p,d=start(1394,914,"Angler / plain profiles","Left boot in bind stance · orthographic X views · toe left on both rows · matched framing")
    cols(d,670)
    for y,name in ((119,"outer"),(513,"inner")):
        d.text((20,y),VIEWS[name]["name"],font=font(15,True),fill=ink)
        for x,l in ((20,"sole_02"),(704,"sole_03")):
            p.paste(render(name,l,670,name=="inner"),(x,y+24))
    p.save(HERE/"profiles.png",optimize=True)

    p,d=start(1394,643,"Angler / floor-up","Bind stance · actual grooves and bearing pads · toes up · identical raking clay")
    cols(d,670)
    for x,l in ((20,"sole_02"),(704,"sole_03")):
        p.paste(render("floor",l,670),(x,120))
    p.save(HERE/"floor-up.png",optimize=True)
    p,d=start(1394,661,"Angler / Walk f18","Gameplay-distance approximation in Blender · 24 fps · matched cameras; not a runtime capture")
    cols(d,670)
    for x,l in ((20,"sole_02"),(704,"sole_03")):
        p.paste(render("walk",l,670),(x,120))
    p.save(HERE/"gameplay.png",optimize=True)
    p,d=start(794,1673,"Angler / bent pose screen","Blender · sampled sole/clothing comparison only · deep Sprint overlaps pre-existing")
    cols(d,370)
    for i,(n,label) in enumerate((("Run4","Run f4 · R"),("Run12","Run f12 · L"),
                                  ("Sprint4.25","Sprint f4.25 · R"),("Sprint10.25","Sprint f10.25 · L"))):
        y=119+i*383
        d.text((20,y),label,font=font(15,True),fill=ink)
        for x,l in ((20,"sole_02"),(404,"sole_03")):
            p.paste(render(n,l),(x,y+23))
    p.save(HERE/"marked-poses.png",optimize=True)

    traces=json.loads((dst/"traces.json").read_text())
    concept=Image.open(CONCEPT).convert("RGB")
    # Same model scale in both rows. The concept crop is resized uniformly
    # to that scale, not stretched to the outer/inner pixel dimensions.
    w,h=1220,1110
    page,d=start(w,h,"Angler / registered outsole profiles",
                 "Intake Side and Inner Side · uniform XY scale per plate · heel, toe and bearing floor registered")
    orange,blue,purple="#bc5200","#00b0d5","#713996"
    for x,text,color in ((22,"Intake trace",orange),(217,"Sole 02 control",purple),(442,"Sole 03",blue),
                         (602,"Dashed orange = uncertain projection / shade",orange)):
        if x in (217,602):
            for i in range(0,34,12):
                d.line((x+i,107,x+i+7,107),width=4,fill=color)
        else:
            d.line((x,107,x+34,107),width=4,fill=color)
        d.text((x+42,97),text,font=font(14,True),fill=ink)
    k=1000
    for i,(name,v) in enumerate(VIEWS.items()):
        y0=147+i*460
        d.text((20,y0),v["name"]+f"   ·   {scale(v):.6f} BU / px",font=font(17,True),fill=dim)
        xfloor,yfloor=65,y0+375
        coord=lambda y,z:(xfloor+(y-TOE)*k,yfloor-(z-FLOOR)*k)
        crop=concept.crop(v["crop"])
        if name=="inner":
            crop=crop.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        alpha=.32
        crop=Image.blend(Image.new("RGB",crop.size,(244,235,228)),crop,alpha)
        # Model-registered crop with square pixels; only view above sole
        # clipped by the panel border, never the contour itself.
        k_img=scale(v)*k
        span=(0,208,crop.width,278)
        crop=crop.crop((span[0],span[1]-v["crop"][1],span[2],span[3]-v["crop"][1]))
        crop=crop.resize((round(crop.width*k_img),round(crop.height*k_img)),Image.Resampling.LANCZOS)
        at=coord(*model(v,span[0],span[1]))
        page.paste(crop,tuple(map(round,at)))
        d.line((*coord(TOE,FLOOR),*coord(HEEL,FLOOR)),fill="#647877",width=2)
        for y,n in ((TOE,"TOE"),(HEEL,"HEEL")):
            x,yp=coord(y,FLOOR)
            d.line((x,yp-294,x,yp+9),fill="#6e7270",width=1)
            d.text((x-19,yp+52),n,font=font(13,True),fill=dim)
        def stroke(a,b,color,dash):
            if not dash:
                d.line((a,b),fill=color,width=4)
                return
            length=((b[0]-a[0])**2+(b[1]-a[1])**2)**.5
            for l in range(0,round(length),12):
                p,q=l/length,min(1,(l+7)/length)
                d.line(tuple((a[0]+t*(b[0]-a[0]),a[1]+t*(b[1]-a[1])) for t in (p,q)),fill=color,width=4)
        for points in (v["upper"],v["lower"]):
            for a,b in zip(points,points[1:]):
                mid=(a[0]+b[0])/2
                stroke(coord(*model(v,*a)),coord(*model(v,*b)),orange,
                       any(lo<=mid<=hi for lo,hi in v["weak"]))
        for tool,c in (("sole_02",purple),("sole_03",blue)):
            for idx in (2,1):
                pts=traces[tool][name]
                for a,b in zip(pts,pts[1:]):
                    if b[0]-a[0]>.001:
                        continue
                    aa,bb=coord(a[0],a[idx]),coord(b[0],b[idx])
                    if tool=="sole_02":
                        # Preserve both curves on coincident floor spans;
                        # always draw the sides of the narrow groove.
                        if abs(a[idx]-b[idx])>.002 or int((a[0]-TOE)*k)//8%2==0:
                            stroke(aa,bb,c,False)
                    else:
                        d.line((aa,bb),fill=c,width=2)
        d.text((465,yfloor+53),"Bearing plane  Z = .004   ·   Actual mesh section ≈5% in from facing wall",font=font(13),fill=dim)
    page.save(HERE/"profile-overlays.png",optimize=True)


if __name__=="__main__":
    if "--" in sys.argv:
        render_panels(Path(sys.argv[sys.argv.index("--")+1]).resolve())
    else:
        sheets(Path(sys.argv[1]).resolve())
