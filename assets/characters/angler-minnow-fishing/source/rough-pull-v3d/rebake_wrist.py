"""Coordinator resolution of Blender 4.5's FCurve.update() merge tolerance.
Grid >=1/64 frame: distinct key coordinates, including the splice anchors.
Preserve the approved solve, profile and protected channel records exactly.
"""
from pathlib import Path
import sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'rough-pull-wrist-rebake'))
import bake

def times(bag,bones,profile):
    src=bake.bake_times_original(bag,bones,profile)
    grid=[f for f in src if f*64==int(f*64)]
    assert len(grid)==len(set(grid)) and min(b-a for a,b in zip(grid,grid[1:]))>=1/64
    return grid
bake.bake_times_original=bake.bake_times
bake.bake_times=times
if __name__=='__main__':
    bake.main(*(Path(p).resolve() for p in sys.argv[sys.argv.index('--')+1:]))
