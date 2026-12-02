from pathlib import Path
import sys
sys.dont_write_bytecode = True
DIR = Path(__file__).resolve().parent
A = DIR.parents[2]
sys.path.insert(0, str(A/'review/rough-cast-arms-v2'))
from audit import (BASE, RIG, channels, coordinates, open_scene, sha, set_frame, SOLES,
                   protected_scope, action_hash)
from evaluate import PARTS, DIGITS, OBLIQUE, TORSO, W, H
from measure_pressure import ACTIONS, JUMPS, GATE
import bpy, numpy as np, hashlib, json, gzip
CAND = A/'source/rough-cast-elbow-local/cast-elbow-local.blend'
STUDY = A/'source/rough-cast-arms-v2/angler-minnow-rough-cast-arms-v2.blend'
PINS = {BASE:'815f2e4c7fa07bca14bb5fea0f34ac54a20d50eb8988559ffd9558fcd0f0b11e', CAND:'8e2a7844c56bea2c6652283d7dfa7016c888b090846b2cc88baa632d16017032', STUDY:'4cfc88f6637f5fa76328b3714e577250c819483348f1c1f66fcbe7c03d889a85'}
ARM, SL, CU, PAL = (PARTS[k] for k in ('arm','sleeve','cuff','palm'))
LEFT = {n+'.001' for n in (*PARTS.values(), *DIGITS)}
RIGHT = set(PARTS.values()) | set(DIGITS)
SHAPES = {ARM:'Right elbow — round follow-through', SL:'Right sleeve hem — follow elbow'}
LROT = {f'pose.bones["{n}.L"].rotation_quaternion' for n in ('upper_arm','forearm','hand')}
FRAMES = lambda a,b,d: [i/d for i in range(round(a*d),round(b*d)+1)]
def pins():
    vals={str(p.relative_to(A)):sha(p) for p in PINS}
    assert list(vals.values())==list(PINS.values()), vals
    return vals

def write(name, obj):
    if name.endswith('.gz'):
        (DIR/name).write_bytes(gzip.compress(json.dumps(obj,ensure_ascii=False,separators=(',',':')).encode(),mtime=0))
    else:
        (DIR/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n')
