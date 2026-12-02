"""Plot only the ray-verified hood/cotton seam over the unchanged neutral f43 plates."""
from pathlib import Path
from PIL import Image, ImageDraw
import gzip, json, math
D=Path(__file__).resolve().parent
im=Image.open(D.parent/'media/gameplay-f43-crop.png').convert('RGB')
panel=im.width//2; header=im.height-153*3
p=json.load(gzip.open(D/'matched-seam.json.gz'))['rows']['43.0']['Sleeve • folded cotton × Hood • rolled throat -1']
b,c=p['base_samples_px'],p['candidate_samples_px']
out=Image.new('RGB',(im.width,im.height+25),(15,21,26));out.paste(im,(0,0));dr=ImageDraw.Draw(out)
for j,pts in enumerate((b,c)):
    for x,y,arc,moved in pts:
        pos=((x-269)*3+j*panel,(y-303)*3+header)
        sep=min(math.hypot(x-r[0],y-r[1]) for r in b) if j and b else 0.
        color=(255,124,51) if moved and sep>1 else (46,231,245)
        xx,yy=pos
        if j*panel<=xx<(j+1)*panel and header<=yy<im.height:
            dr.ellipse((xx-1,yy-1,xx+1,yy+1),fill=color)
dr.text((10,im.height+7),'Cyan: ray-verified cotton / hood boundary. Orange: edited sleeve support, more than 1 native pixel from any visible stock segment.',fill=(220,229,231))
out.save(D/'f43-verified-seam-overlay.png')
