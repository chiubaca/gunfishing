"""Read-only independent decode and manifest hash check of the coordinator's unstyled media."""
import hashlib,json,subprocess
from pathlib import Path
D=Path(__file__).resolve().parent
A=D.parents[2]
P=A/'preview/rough-cast-elbow-local'
M=D.parent/'media'
x=json.loads((P/'playback.json').read_text())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
r={'blends':{},'stills':{},'clips':{},'reference':{}}
for k,v in x['source_files'].items():
    h=sha(A/v['asset_relative_path']); r['blends'][k]=h
    assert all(v[k]==h for k in v if k.startswith('sha256_'))
ref=A.parents[2]/'concept art/minnow-rod/angler-minnow-cast-disjointed-arm-gameplay.jpg'
r['reference']['sha256']=sha(ref); assert r['reference']['sha256']==x['screenshot_registration']['jpeg_sha256']
for n,v in x['stills'].items():
    r['stills'][n]=sha(M/n); assert r['stills'][n]==v['sha256']
for n,v in x['clips'].items():
    p=P/n; w,h=v['size_px']; hv=sha(p); assert hv==v['sha256']
    args=['gst-launch-1.0','-q','filesrc',f'location={p}','!','qtdemux','!','h264parse','!','avdec_h264','!','videoconvert','!',f'video/x-raw,format=RGB,width={w},height={h},framerate=24/1','!','fdsink','fd=1']
    proc=subprocess.Popen(args,stdout=subprocess.PIPE)
    count=sum(len(chunk) for chunk in iter(lambda:proc.stdout.read(1024*1024),b''))
    rc=proc.wait(); assert rc==0
    nframes,trail=divmod(count,((3*w+3)//4*4)*h); assert nframes==61 and trail==0
    l=subprocess.run(['gst-discoverer-1.0',str(p)],check=True,capture_output=True,text=True).stdout
    r['clips'][n]={'sha256':hv,'decoded_frames':nframes,'decode_exit':rc,'decoded_RGB_bytes':count,'size_px':[w,h],'fps':24,'gst_discoverer':l}
r['manifest_only_not_independent_raw_render_claim']={'exact_exterior_frames':x['identical_source_candidate_gameplay_rgb_scene_frames']}
(D/'media.json').write_text(json.dumps(r,indent=2)+'\n')
print('Verified both clips, all 8 plates, reference JPEG and pinned source hashes.')
