# Angler locomotion — rough 01

**For independent check and rough approval only.** Use [`angler-locomotion-rough.blend`](angler-locomotion-rough.blend) and [`angler-locomotion-rough.glb`](angler-locomotion-rough.glb), not a Blender re-export; the exact GLB replaces only the assigned animation tracks on the accepted runtime asset.

- GLB SHA-256: `9485979dc7ff4356b282561756d71e045f4bf55fa4a78fa3861788c9980c083b`
- Staged Blender SHA-256: `d8b68782c43014a8b7ff5b6e6676303b5613b5b450fdc87fa49c43cda4cf4421`

## Changes and side-by-side evidence

- [**Idle**](idle-ab.jpg): 3.0 s (f1–73, duplicate endpoint). A shallow, balanced knee bend and staggered toe-out stand on two level soles; light chest, neck and hand motion, with no hip or boot drift. This is a new pose, not the held Walk posture.
- [**Walk hands**](walk-hand-ab.jpg) and [**fast-gait hands**](fast-hand-ab.jpg): biased the forearm and wrist path outward past the outfit, with small upper-arm offsets where required. Run/Sprint get 3°/4° shoulder pitch emphasis through counter-drive. Kept the accepted hips, stride phases, fingers and duration. Walk's legs are untouched, including the projection-only f13/f17 poses.
- [**Feet**](foot-ab.jpg): restored rolling contact between the accepted support keys in Run f1–5/f9–13 and Sprint f1–4/f7–10. Kept the original key times, original leg rotations at whole-frame GLB keys, and existing swing curves outside each respective support bracket. The target is nominal z=0, not the demo's raised inset at z=0.006.

## Measured on the rough GLB

Quarter-frame triangle crossing and inside-vertex tests of posed hand/arm, both cases, cuffs, shorts, exposed thigh and belt trim: no hits in **Idle, Run or Sprint**. In Walk, R f10.25/f23.75 and L f27.50 are clear. L f11.25 is improved, not fully clear: maximum sampled inside depth drops from **0.108 to 0.010** at that frame. The remaining Walk contacts are L gauntlet/case flap (6 samples, peak **0.01483** at f10.75), and R gauntlet/buckle (3 samples, peak **0.00139** at f26.25); no shorts/cuff/thigh hits. Retained this local improvement rather than spreading the elbows farther on the first rough.

| Clip | Loaded sole envelope z at 32 samples per frame | Longitudinal support, same schedule |
|---|---|---|
| Walk | Unchanged; min **−0.00153 L / −0.00272 R**, 545/545 samples per side in ±0.003 | Unchanged; keyed max **0.000121** per side at 1.782 units/s |
| Run | Worst depth **−0.00669 → −0.000090**, 129/129 per side in band. Target f1.5/f9.5 within **0.000001** of zero | Keyed max remains ~**0.000080**; fine sum ~**0.0223 → 0.00261** per side at 4.2 units/s |
| Sprint | **[−0.01950,+0.04126] → [−0.000343,+0.000001]**, 97/97 per side in band. Sink and lift targets f1.5/f7.5 and f2.25/f8.25 within **0.000001** of zero | Keyed max remains ~**0.002128**; fine sum ~**0.0245 → 0.00363** per side at 8.478 units/s |
| Idle | Floor error < **0.000001** and stationary sole vertices across 1,153 samples per side; Blender source also within **0.000001** of stationary/grounded | No translation |

The exact export retains all original non-animation JSON data (except append-only binary bookkeeping) and the entire original binary prefix, including mesh, texture, skin weights, and inverse binds. There are 93 channels per take. Existing durations remain Walk 32/24 s, Run 16/24 s, Sprint 12/24 s. Loop channel endpoints agree within **4.77e−7**, Idle exactly (endpoint closure is not a playback review).

## Held-out risks and review

- **Idle → Cast:** Minnow model/action, grip, release cue and swap code untouched. Same-origin/facing joint-position proxy to Cast f1 improves both feet (L **0.697 → 0.283**, R **0.801 → 0.250**), hips and R wrist, but **L wrist increases 0.618 → 1.072–1.084** because the resting arm no longer leads as it did in the held stride. This is a risk, not a live verdict. Check idle and sideways-movement entry in the gameplay camera; do not promote if the snap worsens. No fishing transition change is proposed here.
- Check the arm silhouette (especially the Walk L case pass) and stops/starts, gait blends, Sprint takeoff/recovery and the Idle seam at 1×, with boots and hands visible. These isolated poses do not establish actual-input contact, occlusion, or world drift. The Walk passing/second-landing readability concern is intentionally unchanged.

## Reproduce

```sh
D=assets/characters/angler-locomotion/review/rough-01/candidate
OPENBLAS_NUM_THREADS=1 blender -b --factory-startup -t 4 --python-exit-code 1 --python "$D/build.py"
OPENBLAS_NUM_THREADS=1 blender -b --factory-startup -t 4 --python-exit-code 1 --python "$D/check.py" -- --stills
sha256sum "$D"/angler-locomotion-rough.{blend,glb}
```

Blender 4.5.16. Stills also need system Python with Pillow and DejaVu Sans. [`measurements.json`](measurements.json) includes contact, clip, joint snap proxy and exact-frame pairs. Scripts read the [baseline geometry helper](../geometry/audit.py) without writing there. Stills use exact GLB surfaces for hands/outfit/legs and the corresponding Blender pose for head/torso context. No source, accepted asset or demo was replaced.
