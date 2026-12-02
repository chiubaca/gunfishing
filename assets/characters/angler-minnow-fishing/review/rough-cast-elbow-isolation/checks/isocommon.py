import sys
from pathlib import Path
sys.dont_write_bytecode=True
OUT=Path(__file__).resolve().parent
sys.path.insert(0,str(OUT.parents[1]/'rough-cast-elbow-local/validation'))
from common import *
ISO=A/'source/rough-cast-elbow-isolation'
PATHS={'stock':BASE,'left-only':ISO/'left-only.blend','skin-only':ISO/'skin-only.blend','sleeve-only':ISO/'sleeve-only.blend','both':CAND,'study':STUDY}
PINS.update({PATHS['left-only']:'55f0740ea79b96f42c3ed86fa47d2d81dc758efebf6f5dbf5610149b41df6374',PATHS['skin-only']:'20ad15aed327f84eae22340e60dd86e34d4c35299b414a61a5460622c2d086a8',PATHS['sleeve-only']:'6efd80f1f650f0917da0aeeaf34a1b1cc4f92c202aa8296e400ae6812a9e848b'})
FOCUS=[36,41,42,42.625,43,46.25,48,49.75,49.84375,49.875,51.65625]
KEEP={'stock':set(),'left-only':set(),'skin-only':{ARM},'sleeve-only':{SL},'both':{ARM,SL}}
def save(n,obj):
    if n.endswith('.gz'):(OUT/n).write_bytes(gzip.compress(json.dumps(obj,ensure_ascii=False,separators=(',',':')).encode(),mtime=0))
    else:(OUT/n).write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n')
