"""Rebuild Pull v3b. Only the Pull left hand/arm is authored.
The rod, body motion, shared rig, crank release and re-docking are frozen.
Use a fresh output path. Driver evaluation and Blender 4.5 are required."""
import json, math, sys
from pathlib import Path
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'rough-pull-v3'))
import build_whole_pull as a
from apply_wrap import V,Q,zero_slope,mtx,Y,ARM,world,hermite
w=a.w
w.ROLL=48.0
w.RING,w.RING_FRACTION=6,6.10-6
path={float(t):v for t,v in json.loads((HERE/'transit-offsets.json').read_text()).items()}
def clearance(f):
    lo=math.floor(f*8)/8
    t=(f-lo)*8
    return [x+(y-x)*t for x,y in zip(path.get(lo,[0]*6),path.get(lo+.125,[0]*6))]
def hermite(f,keys):
    # v3a's reach/badge clearance remains in force in the outer solve wrapper.
    return w.hermite(f,keys)
def solve_clearance(self, f):
    b = self.bones
    old_u, old_e, old_h = [b[n].matrix.copy() for n in ARM]
    sh = old_u.translation
    hold = self.hold(f)
    mix = hermite(f, ((250,0), (251,.10), (252,.48), (253,.81), (254,.985),
                      (255,1), (287,1), (288,.985), (289,.80), (291,.40),
                      (292.5,.10), (294,0)))
    # Leave room for the open fan, then set the palm into the blank.
    # On release, back the open digits away from the blank and reel.
    side = hermite(f, ((250,0),(251,.044),(252,.130),(252.65,.140),(253.2,.126),
                       (253.75,.059),(254.5,.003),(255,0),(287,0),(288,.015),
                       (288.5,.048),(289.25,.146),(290,.143),(291,.133),
                       (291.6,.085),(292.5,.034),(294,0)))
    front = hermite(f, ((250,0),(252,0),(253,.005),(253.75,.012),(254.75,0),
                        (287,0),(287.8,-.003),(288.45,.016),
                        (289,.039),(290,.025),(291,0),(294,0)))
    advance = hermite(f, ((250,0),(252,0),(252.5,.013),(253,0),(254,-.011),(255,0),
                          (287,0),(288,-.005),(289,.010),(291,.018),(292.5,0),(294,0)))
    front += 0.04*(math.exp(-((f-253.73)/.59)**2)+math.exp(-((f-288.33)/.70)**2))
    advance += 0.11*(math.exp(-((f-253.73)/.7)**2)+math.exp(-((f-288.33)/.84)**2))
    outward = (self.rig.matrix_world.inverted()@world(self.rod)).to_quaternion()@V((front,side,advance))
    wrist = old_h.translation.lerp(hold.translation, mix)+outward
    qh = old_h.to_quaternion().slerp(hold.to_quaternion(), mix)
    u=clearance(f);cv=V(u[3:]);rq=(self.rig.matrix_world.inverted()@world(self.rod)).to_quaternion()
    wrist+=rq@V(u[:3])
    if cv.length>1.e-9: qh=rq@Q(cv.normalized(),cv.length/.32)@rq.inverted()@qh
    a,c = self.lengths
    aim = (wrist-sh).normalized()
    d = (wrist-sh).length
    k = (a*a+d*d-c*c)/(2*d)
    if not k*k < a*a:
        raise ValueError(f"Unreachable wrap wrist f{f:.3f}: {d:.6f} BU / {a+c:.6f}")
    bend = lambda p: (p-aim*p.dot(aim)).normalized()
    pole = bend(old_e.translation-sh)
    hv = qh@Y
    toward = bend(-hv)
    angle = math.atan2(aim.dot(pole.cross(toward)), pole.dot(toward))
    elbow = sh+k*aim+(a*a-k*k)**.5*(Q(aim, (angle*.72+math.radians(-32.0)*zero_slope(f,256,263)*(1-zero_slope(f,283,287)))*mix)@pole)
    u,v = (elbow-sh).normalized(), (wrist-elbow).normalized()
    qu,qe = old_u.to_quaternion(), old_e.to_quaternion()
    qu = (qu@Y).rotation_difference(u)@qu
    qe = (qe@Y).rotation_difference(v)@qe
    # Transport hand roll on the forearm with a pure longitudinal twist.
    carry = qh @ old_h.to_quaternion().inverted() @ old_e.to_quaternion()
    carry = (carry@Y).rotation_difference(v)@carry
    qe = qe.slerp(carry,.83*mix)
    parent = b[ARM[0]].parent.matrix.copy()
    ret = {}
    for n,new in zip(ARM,(mtx(qu,sh),mtx(qe,elbow),mtx(qh,wrist))):
        basis = (parent@self.local[n]).inverted()@new
        assert basis.translation.length < .00006, (f, n, basis.translation)
        ret[n] = basis.to_quaternion()
        parent = new
    return ret
a._base=solve_clearance
stock_thumb=w.thumb_profile
def thumb(root,opened):
    vs=stock_thumb(root,opened)
    for i,v in enumerate(vs[1:],1):
        v.y-=.021*min(i/2,1)
        if opened:
            v.x-=.065*(1 if i<3 else .6);v.y-=.025
    return vs
w.thumb_profile=thumb
if __name__=='__main__':
    source=HERE.parent/'rough-pull-v3/pull-transitions-only.blend'
    assert w.digest(source)=='017a9c53a6fd32677986034ecfe79d2a9ffbd792a9c0f85cf8081522ae41911d'
    w.main(source,Path(sys.argv[sys.argv.index('--')+1]).resolve())
