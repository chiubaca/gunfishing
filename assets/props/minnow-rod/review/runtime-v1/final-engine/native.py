"""Render extra exact-angle review stills and isolated masks from the pinned pose source."""
import sys
from pathlib import Path

import bpy

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "source/styled-v1"))
from render import EQUIPPED, FULL, OFFSET, OUT, PAD, SOLO, SOLO_VIEWS, evidence_cam, masked_render, render, select, sha

PIN = "6da13c1cf60c28376510a844a83730c082b86d24bb0802609c4c6c9a1e31aa72"
assert sha(OUT) == PIN
bpy.ops.wm.open_mainfile(filepath=str(OUT), load_ui=False)
dst = Path(sys.argv[sys.argv.index("--") + 1])
dst.mkdir(exist_ok=False)
solo, eq = (bpy.data.scenes[n] for n in (SOLO, EQUIPPED))
for scene in (solo, eq):
    scene.eevee.taa_render_samples = 12
    scene.render.use_persistent_data = True
select(solo)
profile = solo.objects[SOLO_VIEWS["profile"]]
for key, prefix in (("filament", "Line |"), ("guides", "Guide ")):
    masked_render(dst / f"profile-{key}", solo, profile, (1344, 440), 1,
                  lambda o: o.name.startswith(prefix))
select(eq)
full, pad = eq.objects[FULL], eq.objects[PAD]
floor = eq.objects["Rough | ground registration"]
floor.hide_render = False
for f in (30, 42, 255, 270, 287):
    render(dst / (f"cast-{f}" if f < 61 else f"pull-gameplay-{f}"), eq, full, (960, 780), f)
floor.hide_render = True
for f in (81, 117):
    render(dst / f"reel-{f}", eq, pad, (880, 714), f)
transfer = evidence_cam(eq, "Review | matched Pull dorsal", (-.01, .21, .657),
                        (1, .72, .12), 1.39, eq.objects[OFFSET])
for f in (255, 270, 287, 299.53515625, 300.94921875, 300.95703125, 302.32421875, 302.33203125, 303):
    render(dst / f"pull-{str(f).replace('.', '_')}", eq, transfer, (704, 540), f)
for f in (30, 31, 42):
    # Resolve driven hide states for the intended frame before overriding the
    # mask. Otherwise stepping into f30 from Pull can re-show the hanging set.
    eq.frame_set(f)
    overrides = [
        (o, d, d.mute) for o in eq.objects if o.animation_data
        for d in o.animation_data.drivers if d.data_path == "hide_render"
    ]
    visibility = {o: o.hide_render for o, _, _ in overrides}
    try:
        for o, d, _ in overrides:
            d.mute = True
            o.hide_render = visibility[o]
        for key, prefixes in (("feed", ("Line | spool",)), ("hang", ("Line | static drop", "Lure |"))):
            masked_render(dst / f"cast-{f}-{key}", eq, full, (960, 780), f,
                          lambda o: o.name.startswith(prefixes))
    finally:
        for o, d, mute in overrides:
            d.mute = mute
assert sha(OUT) == PIN
