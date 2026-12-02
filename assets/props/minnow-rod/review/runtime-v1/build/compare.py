"""Stage matched camera plates and opaque-mask diagnostics; requires Pillow."""
import json
from pathlib import Path
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFont


def compare(source, engine, report):
    rows=json.loads((engine/"anchors.json").read_text())
    paper=(234,227,214,255)
    font=ImageFont.truetype("DejaVuSans.ttf",15)
    rgb=[]
    for r in rows:
        name=r["name"]
        a,b=(Image.open(p).convert("RGBA") for p in
             (source/f"{name}-source.png",engine/f"{name}-three.png"))
        assert a.size==b.size==tuple(r["size"])
        aa,bb=(x.getchannel("A").point(lambda p:255 if p>=128 else 0) for x in (a,b))
        union=ImageChops.lighter(aa,bb)
        inter=ImageChops.darker(aa,bb)
        mask=lambda x:x.histogram()[255]
        ma,mb=mask(aa),mask(bb)
        assert ma>0 and mb>0, (name,ma,mb)
        rgb.append({"name":name,"source_pixels":ma,"runtime_pixels":mb,
                    "mask_IoU_at_half_alpha":mask(inter)/mask(union)})
        images=[Image.alpha_composite(Image.new("RGBA",x.size,paper),x).convert("RGB") for x in (a,b)]
        width,height=a.size
        # Wide shots can be pixel-inspected without rescaling either side.
        stack=width>=1250
        layout=(width,2*(height+27)) if stack else (width*2,height+27)
        sheet=Image.new("RGB",layout,paper[:3])
        draw=ImageDraw.Draw(sheet)
        for i,(label,img) in enumerate(zip(("Approved styled / Eevee","Exported GLB / Three.js"),images)):
            x,y=(0,i*(height+27)) if stack else (i*width,0)
            draw.text((x+10,y+5),f"{label}   |   {name}",fill=(60,48,40),font=font)
            sheet.paste(img,(x,y+27))
        sheet.save(report/f"{name}-matched.png",optimize=True)
    (report/"raster.json").write_text(json.dumps(rgb,indent=2)+"\n")
    for n in ("anchors.json","engine.json"):
        (report/n).write_bytes((engine/n).read_bytes())


if __name__=="__main__":
    compare(*map(Path,sys.argv[1:]))
