# Angler boots — fastening fit 01

**Stopped after one fit.** The shallow raised hoops read at stance, but the fitted boots fail Run clearance and buckle-to-strap seating. Keep Five-pad Tread 01 bare; this saved Blender file is a diagnostic, not an approved fastening or ankle repair. No alternate placement or correction was made.

[Neutral comparison](neutral-context.png) · [Run right](run-r.png) · [Run left](run-l.png) · [Blender diagnostic](angler-boot-fastening-fit-01.blend) · [Measurements](measurements.json) · [Checksums](SHA256SUMS)

## What was fitted

- Control: [Five-pad Tread 01](../five-pad-tread-01/angler-boot-five-pad-tread-01.blend), checkpoint `5d1323f`, SHA-256 `d1da64b8f0bb0f93417d45975c98352fa366e431ddc2e6ce15bc631ccb543687`.
- Appearance lock: [previous neutral sheet, **center column A — Shallow Raised**](../fastening-trials/neutral-context.png) and [its pinned recipe](../fastening-trials/trials.py), not the legacy hardware or inset B. Front, 45°, and Buckle & Strap on the supplied concept sheet guide the center-front hoop and diagonal wrap.
- The new strap follows radial rays over the rebuilt instep, dropping and narrowing at the side ends. It is a closed shell with a deliberately buried underside. The instep is foot-led; the wing samples follow the existing upper's own barycentrically interpolated foot/shin mix. The closed buckle is rigid to its foot. The old A shape is regenerated on the pinned Sole 03 host and its original snapshot verified before transfer. The only transfer transform is a rotation into the strap's local plane and translation into its shallow seat; no rescale, reshaping, pin, or material work.
- The bare host already crosses the sock and, in deep Run, the shin/leg, denim and turned shorts cuff. Host contact is tracked separately from the two new surfaces. The tapered cap, sole/stance, upper, clothing, rig, clips, and everything hidden in the source remain untouched.

## Stance and shape lock

Both hoops face forward and up their new insteps, centered in the front view with mirrored strap wings. The change from A is a rigid rotation of `9.27°` and a translation per side. Original outer X span is `.19600 BU`; the rotation-invariant largest pair span on the outer ring is `.24587 BU` and the opening's vector area is `.01262311 BU²` before and after transfer. Ordered face topology matches A; every pairwise distance matches within `5.6e-8 BU` per boot. The rise and pose change the projection, not the hole itself: `.00669 BU²` frontal inner-rim projection on each boot versus `.00489 BU²` on A. The visible opening is leather-backed (117/224 front rays first hit the strap on each boot). The close-ups show the raised rim and strap; at Walk f18 the strap is a small cue and the hoop is not clearly readable at full-character distance in clay.

Both straps and hoops are single closed, consistently oriented meshes. In bind, each strap seats against its host and each hoop intersects its leather seat (102 triangle pairs per side); no accessory crosses wardrobe. There is also a **hidden buckle-to-upper** crossing under the leather on both boots (10 triangle pairs per side, about `.00110 BU` peak sampled depth within the hoop). That is separate from designed buckle-to-strap and strap-to-upper seating; the bind contact is not clean just because the hoop reads well.

## Run — observed separately

Counts are **distinct intersected wardrobe meshes** at the stressed boot, not triangle pairs, and all listed contacts have actual surface crossings. Both R and L have the same mesh-count pattern. The sheets mark exposed intersection locations: cyan = protected host, yellow = strap, pink = buckle.

| Right / left native marks and neighbors | Bare host (unchanged in fit) | New strap | New buckle |
|---|---:|---:|---:|
| f2.75–3.25 R / f10.75–11.25 L | 4 | 0 | 4 |
| f3.5–4 R / f11.5–12 L | 3 | 2 | 4 |
| f4.25 R / f12.25 L | 3 | 0 | 4 |

- **Host:** Upper crosses sock, leg, denim and the turned shorts cuff at f3/f11; leg clears the host by f3.5/f11.5. At f4/f12 the bare upper/cuff and upper/denim cuts are visible at the front of the compressed ankle opening. Within this test, cap and sole did not cross wardrobe. The new parts can obscure some bare-host cuts, not remove them.
- **Strap:** At f3/f11 the overlap with clothing is projection only. At f3.5–4 and f11.5–12 the turned shorts cuff breaks the rear strap edge beside the hoop, with additional hidden sock crossings. At f4 R / f12 L the cuff has 51 / 45 exposed cut probes; peak sampled depth `.01303 BU`, cuff f4 R. No detected strap crossings with denim or leg, the cap or sole, or the opposite boot. No non-neighbor self-crossing pairs. The sampled underside stays buried against the tracked host through all poses, but portions of the top sink below their paired upper witness by `.00848 BU` at f3/f11. Minimum local triangle area ratio is `.331` of bind at f4/f12; this is compression, not rigid carry and not a proof of no flips.
- **Buckle:** Crosses the turned shorts cuff, denim, leg and sock at every marked-side Run sample; none of these cuts is exposed in the marked outer camera through f3.25/f11.25. The cuff breaks through the heelward rim from f3.5/f11.5 onward (31 / 28 exposed cuff probes at f4/f12); at f4/f12 there are also 7 / 8 exposed sock probes. Denim and leg cuts remain hidden in this view. Peak sampled depth `.01644 BU`, turned cuff at f3.25 R. No cap, sole, opposite boot, or self-crossing detected. Early Run also retains some hidden direct buckle/upper contact. The hoop follows the foot rigidly (largest vertex deviation from the expected foot transform `2.42e-7 BU`; pair distances change by at most `9.27e-7 BU`), **but the strap-to-hoop seat is lost**: no shell intersection or sampled interior engagement at either boot at any measured Run sample, or at Walk f18 L. Rigidity is not proof of attachment to the deforming strap.

## Saved-file protection

The diagnostic SHA-256 is `fb0d9f9ba4b51d6e3d4b106b3191f91a23aa4d818bbcc8b173a6e2ffe807f649`; added mesh snapshot SHA-256 is `a05a727c433c96be89b8e83dd34b63c5e824ad92d60bc3c2ba2d674e128d8e4f`. The source hash was checked again after staging and render. On reopening, original object and mesh snapshots (including the six visible host meshes and hidden trim), material/UV identities, packed atlas, sockets, armature, action keys and inspected scene state matched. Protected evaluated mesh world XYZ and bone matrices matched byte-for-byte in all 16 poses. Legacy cuff, rejected collar, cap, strap, hoop and heel-loop objects remain hidden; the rebuilt **tapered cap** is still visible and unchanged.

Per boot: host `2,040` triangles (`1,024` upper / `336` cap / `680` sole), new strap `294` vertices / `584` triangles, new buckle `48` / `96`; `2,720` visible boot triangles after fit, `5,440` across both boots. These are diagnostic counts, not a runtime budget acceptance. No `.glb` was written or tested.

## Method and limits

24 fps, both boots in bind, Walk f18, and Run f2.75–4.25 / f10.75–12.25 at exact `.25`-frame intervals. Run sheets show the stressed boot; both boots are measured at every sample in the JSON. Views match between files. Bind/front and 3Q use the prior fastening camera directions. Full-character Walk f18 uses the Blender Riverside camera approximation, not runtime. Run markers flag representative exposed cuts in the single marked outer view, not all 3D collisions. Host cut counts use evaluated triangle overlap; accessories use the prior diagnostic’s crossing test plus the 12-subdivision triangle lattice on the other surface to probe for points within the closed accessory. No socks or clothing are treated as solid volumes. Hidden intersections and shared image rays without 3D contact are distinct results. Counts and sampled depth are not severity or required clearance; visibility is view-dependent. No continuous-motion proof, Sprint fit, GLB, runtime playback, export or broad motion approval.

## Reproduce

From the repository root using Blender 4.5.16 LTS and system Python/Pillow. Save a copy of the delivered artifacts before restaging the one diagnostic; the Blender container hash can change even with matching geometry.

```sh
B=assets/characters/angler-locomotion/review/boot-design-01/fastening-fit-01
P=$(mktemp -d /tmp/opencode/fastening-fit-01.XXXXXX)
(cd "$B" && sha256sum -c SHA256SUMS)
blender -b -t 8 --python-exit-code 1 --python "$B/fit.py" -- stage
blender -b -t 8 --python-exit-code 1 --python "$B/fit.py" -- render "$P"
python3 "$B/fit.py" sheets "$P"
```
