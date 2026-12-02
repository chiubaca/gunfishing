"""Coordinator clearance pass; evaluated-shaft grip from the wrap study.
Solve only the left support-arm path. Do not touch rod, head or garment geometry.
Build on the independently checked crank departure and return."""
from pathlib import Path
import sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'rough-pull-wrap-study'))
import apply_wrap as w
w.ROLL=38.0
w.RING=5
_base=w.Wrap.solve_arm
_hermite=w.hermite
def solve(self,f):
    offsets=(
        (251.15,.05,1.0),
        (253.67,-.05,0.83),
        (288.4,-.06,1.18),
    )
    def edited(g,keys):
        v=_hermite(g,keys)
        # Rod-space approach offsets on the existing wrist path; smoothly
        # disappear at full seating. Local X is away from the chase line.
        if keys[1] == (252,0) and keys[2] == (253,.005):
            for t,mag,r in offsets:
                k=max(0.,1.-abs(g-t)/r);v+=mag*k*k*(3-2*k)
        return v
    try:
        w.hermite=edited
        return _base(self,f)
    finally: w.hermite=_hermite
w.Wrap.solve_arm=solve
if __name__=="__main__":
    w.main(HERE/"pull-transitions-only.blend",Path(sys.argv[sys.argv.index("--")+1]).resolve())
