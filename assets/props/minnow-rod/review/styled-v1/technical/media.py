from pathlib import Path
from PIL import Image,ImageStat,ImageChops
import hashlib,json,subprocess,sys,struct
p=Path('assets/props/minnow-rod'); q=p/'review/styled-v1'; s=Path(sys.argv[1]); raster=json.loads((q/'raster-checks.json').read_text()); video=json.loads((q/'playback-checks.json').read_text()); out={'masks':{},'still_sample_count':0,'media':{}}
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
for name,ref in raster['alpha_tests'].items():
    f=s/'masks'/name; a=Image.open(f).getchannel('A'); h=a.histogram()
    actual={'size':list(a.size),'bbox_top_left_right_bottom':list(a.getbbox()) if a.getbbox() else None,'clear':h[0],'partial_coverage':sum(h[1:255]),'opaque':h[255],'alpha_min_max':list(a.getextrema()),'source_mask_sha256':sha(f)}
    out['masks'][name]={**actual,'different_from_pinned_report':{k:ref[k] for k,v in actual.items() if v!=ref[k]}}
assert out['masks']['gameplay-local-hang-f030.png']['partial_coverage']+out['masks']['gameplay-local-hang-f030.png']['opaque']>0
assert out['masks']['gameplay-local-hang-f031.png']['alpha_min_max']==[0,0]
assert out['masks']['gameplay-filament-f031.png']['partial_coverage']+out['masks']['gameplay-filament-f031.png']['opaque']>0
for name,ref in raster['full_colour_still_samples'].items():
    im=Image.open(q/(name+'.png')).convert('RGBA')
    for label,d in ref.items():
        assert list(im.getpixel(tuple(d['xy'])))==d['rgba'],(name,label)
        out['still_sample_count']+=1

def mp4_boxes(data):
    i=0
    while i<len(data):
        span,tag=struct.unpack_from('>I4s',data,i); h=8
        if span==1: span=struct.unpack_from('>Q',data,i+8)[0]; h=16
        if span==0: span=len(data)-i
        assert span>=h
        yield tag,data[i+h:i+span]; i+=span
    assert i==len(data)
def get(data,keys):
    for k in keys: data=next(v for t,v in mp4_boxes(data) if t==k)
    return data
for name,d in video.items():
    f=(p/'preview/styled-v1'/f'{name}-24fps.mp4').resolve(); assert sha(f)==d['sha256']; a,b=d['sample_frames_inclusive']; width=704 if name=='cast' else 1408; height=640
    md=get(f.read_bytes(),(b'moov',b'trak',b'mdia')); mdhd=get(md,(b'mdhd',)); scale=struct.unpack_from('>I',mdhd,20 if mdhd[0]==1 else 12)[0]; stts=get(md,(b'minf',b'stbl',b'stts')); entries=list(struct.iter_unpack('>II',stts[8:])); assert len(entries)==struct.unpack_from('>I',stts,4)[0]; assert set(delta*24 for count,delta in entries)=={scale} and scale==d['mp4_media_timescale'] and sum(n for n,t in entries)==b-a+1==d['verified_mp4_video_samples']
    seams=((115,116),(116,117),(117,118),(152,153),(188,189),(224,81),(81,82)) if name=='reel' else ()
    keep={int(x) for x in d['decoded_colour_proof']}|{x for seam in seams for x in seam}; frames={}; stats={}; size=width*height*3
    with subprocess.Popen(['gst-launch-1.0','-q','filesrc',f'location={f}','!','qtdemux','!','h264parse','!','avdec_h264','!','videoconvert','!','video/x-raw,format=RGB','!','fdsink','fd=1'],stdout=subprocess.PIPE) as proc:
        for x in range(a,b+1):
            raw=proc.stdout.read(size); assert len(raw)==size,(name,x,len(raw))
            if x in keep: frames[x]=Image.frombytes('RGB',(width,height),raw)
        assert not proc.stdout.read(1) and proc.wait()==0
    for x,rows in d['decoded_colour_proof'].items():
        stats[x]=[]
        for r in rows:
            cell=frames[int(x)].crop(tuple(r['panel'])); pixels=sum(max(px)-min(px)>55 for px in cell.get_flattened_data())
            assert pixels==r['strong_chroma_pixels'] and pixels>900; stats[x].append(pixels)
    rs={}
    for x,y in seams:
        rs[f'{x}->{y}']=[]
        for box in ((8,45,698,605),(712,45,1402,605)):
            diff=ImageChops.difference(frames[x].crop(box),frames[y].crop(box)); rs[f'{x}->{y}'].append([round(c,4) for c in ImageStat.Stat(diff).rms])
    out['media'][name]={'h264_decoded_frames':b-a+1,'stts':entries,'timescale':scale,'fps':24,'decoded_strong_chroma':stats,'seams_decoded_crop_rgb_rms':rs}
(s/'media.json').write_text(json.dumps(out,indent=2)+'\n'); print('PASS: 8 mask rerenders,',out['still_sample_count'],'pinned still RGBAs, 264 decoded MP4 frames at 24 fps and pinned decoded colour counts')
