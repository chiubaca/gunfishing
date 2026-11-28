"""Compose equal-height source / render comparisons; no retouching of model views."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import numpy as np,sys
root=Path(__file__).resolve().parents[1]/'assets/characters'
version=sys.argv[1] if len(sys.argv)>1 else 'angler-v3'
if version not in ('angler-v2','angler-v3','angler-v4'):sys.exit('Expected angler-v2, angler-v3, or angler-v4')
d=(root if version=='angler-v4' else root/'archive')/version/'review'
views=[('front','FRONT',(14,13,420,467)),('portrait','FRONT QUARTER',(427,13,686,467)),('side-study','PROFILE STUDY',(712,13,911,467)),('rear-quarter','REAR QUARTER',(916,13,1162,467)),('back','BACK',(1168,13,1468,467))]
font=lambda size,bold=False:ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans'+('-Bold' if bold else '')+'.ttf',size)
bg=(46,50,64);paper='#f5dfbe';slate='#9ab9c7'
def cut(im):
 im=im.convert('RGB');a=np.asarray(im).astype(float);b=np.median(a[0],axis=0)
 return Image.fromarray(np.uint8(np.clip((np.abs(a-b).max(-1)-1)/7,0,1)*255))
def render_tile(name):
 im=Image.open(d/(name+'.png')).convert('RGB');m=cut(im);box=m.getbbox();im=im.crop(box);m=m.crop(box)
 sz=(round(im.width/im.height*444),444)
 return im.resize(sz,Image.Resampling.LANCZOS),m.resize(sz,Image.Resampling.LANCZOS)
w=422
if version!='angler-v2':  # V2 has no profile and rear-quarter studies for the comparison.
 r=Image.open(root/'reference/angler-concept.jpg').convert('RGB')
 sheet=Image.new('RGB',(w*5,1044),bg);draw=ImageDraw.Draw(sheet)
 draw.text((21,15),'THE ANGLER   /   REFERENCE & MODEL',font=font(22,True),fill=paper)
 draw.text((w*5-367,19),'MATCHED STANDING HEIGHT   •   01—05',font=font(15),fill=slate)
 for i,(name,label,box) in enumerate(views):
  src=r.crop(box);m=cut(src);cx=i*w+w//2
  sheet.paste(src,(cx-src.width//2,67),m)
  im,m=render_tile(name);sheet.paste(im,(cx-im.width//2,559),m)
  draw.text((i*w+19,1012),f'0{i+1}   /   {label}',font=font(14,True),fill=slate)
 draw.text((21,50),'CONCEPT',font=font(12,True),fill=slate);draw.line((20,523,w*5-20,523),fill='#697383')
 draw.text((21,535),'BLENDER RENDERS',font=font(12,True),fill=slate)
 sheet.save(d/'comparison.jpg',quality=95,subsampling=0)
sheet=Image.new('RGB',(3*w,535),bg);draw=ImageDraw.Draw(sheet)
draw.text((20,12),'THE ANGLER    /    ORTHOGRAPHIC TURNAROUND',fill=paper,font=font(17,True))
for i,name in enumerate(['front','side','back']):
 im,m=render_tile(name);sheet.paste(im,(i*w+(w-im.width)//2,49),m);draw.text((i*w+20,508),name.upper(),font=font(13,True),fill=slate)
sheet.save(d/'turnaround.png',optimize=True)
