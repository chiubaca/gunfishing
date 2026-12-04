# Angler boots — Shaft Band 01

**Stopped after one diagnostic. Not for integration.** The thin shaft panel cleared the placed tackle case/flap and socks at every sampled pose. In deep Run, the already-collapsing lower upper crossed the new panel face on each swing boot. No shape, placement, weight, or motion retry was made. Retain the bare shaft + approved cap as the control.

- [Saved Blender diagnostic](angler-boot-shaft-band-01.blend): `89657963fb4f25dffcab9fa611a0335f9cd4df14a0896259ca2075e210cd76cb`
- [Pinned Collar + Cap 02](../collar-cap-02/angler-boot-collar-cap-02.blend): `2bf0fcafaae0390251b6a4f1bc91ae0a3040828d8056264bb35b3c3ff0a609cb`. Both rejected 02 collars are render- and viewport-hidden in the diagnostic and both comparison columns; neither approved cap was modified.
- [Measurements](measurements.json) · [Recipe](stage.py) · [Checksums](SHA256SUMS)

| Matched bare shaft + cap / panel + cap | Evidence |
|---|---|
| Bind front, front three-quarter, left shaft and opening with sock | [Neutral orthos](neutral-orthos.png) |
| Whole-character bind, 41° perspective approximation | [Neutral context](neutral-context.png) |
| Sprint f9.75/f10/f10.25 L; f3.75/f4/f4.25 R | [Sprint stress](stress-sprint.png) |
| Run f3/f4 R; f11/f12 L | [Run stress](stress-run.png) |

## Diagnosis and single construction

02's protruding collar is rigid on the shin and leaves the host's rim as a separate visible line. The bind comparison depicts that double edge; the left Sprint f10 case/flap contacts in 02 are actual triangle crossings, not just screen overlap. The bare upper already intersects the case/flap behind the shaft in Sprint. Deep Run is a separate defect: the locked foot-led lower last folds through its own foot-to-shin blend, rather than the entire boot or opening drifting. The sole and existing toe reinforcement, blend rows, and shin-led throat were all frozen.

The sole trial is a flat-faced, front-to-outer patch on each boot, not a full wrap. It clips the saved exterior shaft triangles between zero-based rows 7 and 8 and takes the skin field directly from those faces (1.0 same-side shin at every source corner). The panel follows that wall; it does not bridge into the opening or span the ankle blend. Existing rear contact sectors are left bare. Height is `0.03960–0.04031 BU`; the top edge is at least `0.00770 BU` below the corresponding outer rim row in shaft space. The main face extends `0.00350 BU` horizontally from the sampled host, bevelled to `0.00085 BU` at the edge, with a `0.00120 BU` buried backing. In bind the only panel/host crossings are the intended short returns into row 7; there are no coincident face surfaces in the sampled local fit. The inner opening row's bind XY size remains `0.361913 × 0.456769 BU` and all opening rows remain point-identical.

The strip is legible in the close neutral shaft view without a raised lip at the opening. At whole-character distance it reads, at most, as a slight seam in unstyled clay, not the broad contrasting cuff in the concept. The close posed sheets show how much the opening and front panel are obscured by the bent boot and nearby garments; use the measurements rather than the sheets to distinguish actual crossings.

## Native fit results

Both boots were measured at every mark, including bind with socks in place and both Sprint quarter-frame neighbors of each marked swing pose. The tackle case and flap are the visible, placed, armature-evaluated meshes under `06 • Shorts and utility belt`; their evaluated world hashes/bounds are recorded at every frame. The visible right utility sheath was checked too. Hidden detachable net/rod were not used as contact targets.

**No added panel crossings** with either sock, leg, shorts cuff, denim, tackle case/flap, right utility sheath, or any other visible garment/accessory in the sampled poses. Existing host contacts were measured separately and were not fixed. At bind, for example, the bare upper/sock insertion had 65 R and 68 L pairs; both panels had zero. Across both boots and all marks, minimum sampled unsigned panel distances were `0.021713 BU` to sock, `0.045495` to leg, `0.001171` to shorts cuff, and `0.016530` to denim. Case body and flap reached minimum sampled distances of `0.087213` and `0.072818 BU` respectively, both at Sprint f10.25 L.

| Sprint swing mark | Placed hardware | Bare shaft assembly pairs: body / flap or lid (upper / sole / cap) | Added panel body / flap or lid |
|---|---|---|---|
| f9.75 L | tackle case | `193 / 73 / 0` · `100 / 0 / 0` | `0 / 0` |
| f10 L | tackle case | `209 / 64 / 0` · `159 / 0 / 0` | `0 / 0` |
| f10.25 L | tackle case | `206 / 49 / 0` · `120 / 0 / 0` | `0 / 0` |
| f3.75 R | utility sheath | `66 / 54 / 0` · `38 / 0 / 0` | `0 / 0` |
| f4 R | utility sheath | `117 / 56 / 0` · `89 / 0 / 0` | `0 / 0` |
| f4.25 R | utility sheath | `149 / 42 / 0` · `117 / 0 / 0` | `0 / 0` |

**Blocker:** The local face-to-shaft positive offset remained intact, but unrelated lower upper faces (rows 2–4) folded into the panel. This contact with the exposed face is separate from the intentional buried edge return and from the inherited upper self-crossings. The panel itself had no non-neighbor self-crossings.

| Deep Run swing mark | Inherited upper self-crossing pairs | Added exposed-panel/lower-upper pairs |
|---|---:|---:|
| f3 R | 105 | 17 |
| f4 R | 112 | 39 |
| f11 L | 105 | 21 |
| f12 L | 112 | 38 |

## Lock verification and reproduction

On reopen in Blender 4.5.16 LTS, both protected uppers/soles matched the approved Primary Shape 01 mesh snapshots. The caps and protected objects, mesh data, UV/material assignments, rig/rest, action keys/NLA, sockets, packed atlas and scene settings matched the 02 snapshot, aside from the intentional rejected-collar visibility change and the separate new objects. Bone matrices and all visible protected evaluated world mesh vertices matched bit-for-bit between control and diagnostic at bind and all ten native marks. No demo files, export files, or runtime integrations changed. Pair counts are BVH triangle-pair witnesses, not penetration depth, visibility, or continuous collision bounds; stills are not playback. No other construction, full-cycle playback, GLB, or browser check was performed.

From the repository root, to render the exact saved diagnostic without modifying it:

```sh
B=assets/characters/angler-locomotion/review/boot-design-01/shaft-band-01
(cd "$B" && sha256sum -c SHA256SUMS)
P=$(mktemp -d /tmp/opencode/shaft-band-01.XXXXXX)
blender -b -t 7 --python-exit-code 1 --python "$B/stage.py" -- render "$P"
python3 "$B/stage.py" sheets "$P"
```

The one construction is reproducible with `blender -b -t 6 --python-exit-code 1 --python "$B/stage.py" -- stage`. Back up the saved diagnostic and measurements first: this mode writes both files, and the binary container hash may change. Inspect `fit_failures` in `measurements.json`; successful script execution does not imply fit acceptance.
