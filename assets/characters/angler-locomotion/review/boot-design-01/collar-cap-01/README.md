# Angler boots — Collar + Cap 01

**Neutral shape and static fit review only.** [Candidate Blender source](angler-boot-collar-cap-01.blend) · [Checksums](SHA256SUMS) · [Saved-source measurements](measurements.json)

Started from the approved [Primary Shape 01](../primary-shape-01/angler-boot-primary-shape-01.blend), Git LFS object at `b09a018`, SHA-256 `f6106f229b2b62884759ced7338d6f63ab4771358f3f5625ab3bf29648263719`. Candidate SHA-256: `c22cfcec3f1ed3953b034d25428b270b21f00e3b8204a7fe2a7bdbd213b22b17`. Native scene timing, rig, upper, heel, sole, contacts, garments, accessories, hidden original boot trim and materials were not edited. Added only the two surfaces per boot. The matching clay is a render override; the additions borrow the existing material and placeholder UV sample for this unstyled pass.

| Evidence | Pose and view |
|---|---|
| [Neutral orthos](neutral-orthos.png) | Bind: front pair with legs, outer side of isolated L, top of isolated L (toe up), front three-quarter pair with legs. |
| [Neutral gameplay distance](neutral-gameplay.png) | Full character in bind, front oblique at 41° vertical FOV; Blender framing approximation, not game capture. |
| [Neutral details](neutral-details.png) | Bind: rim with the sock and leg visible, open collar isolated, forefoot seam seated at the sole. Garments hidden only in the two isolated detail views. |
| [Run screen](bent-run.png) | Native Run f3/f4 R, f11/f12 L; exact matched outer obliques. |
| [Sprint screen](bent-sprint.png) | Native Sprint f4/f4.25 R, f10/f10.25 L; exact matched outer obliques. |

Existing hidden boot trim stays hidden in both columns. The matched locomotion views also omit the source rod and back net, following the original boot review setup; both objects remain untouched in the saved blend.

## Neutral construction and checks

- **Collar:** The original 32-point shaft rim drives the oval. Its bevels surround a straighter outer face; the lower return sits inside the shaft wall and the crown rolls into the original facing. The collar follows only its own `shin`, like the upper throat and sock. Per foot: `.458 × .554 × .088 BU` overall (width × length × height); upper inner lip `.386 × .480 BU`, before the original facing narrows further below, with `.033 BU` radial wall width from outer bevel to inner lip. The bind inner-lip vertex probes reach minimum `.0139 BU` to the sock and `.0369 BU` to the leg; there were no collar/sock or collar/leg surface crossings. The bare upper's existing sock insertion through the hidden inner facing is unchanged.
- **Toe:** Clipped from the actual forefoot faces and offset into a close shell with a `.012 BU` seam-bevel band. Local shape follows the host corner planes; it does not enlarge the sole or edit the underlying low toe. The cap follows the foot almost entirely, inheriting up to 1.45% `shin` at the cut from its host faces. Exposed shell samples sit `.0074–.0226 BU` proud of the upper in bind, with backing `.0058–.0079 BU` inside the upper. The bottom shell rim is `.0235–.0302 BU` inside the sole, so the panel doesn't end in an open butt seam or float above the sole. BVH crossings at the backing/upper and skirt/sole are intended seating. Both bind views and sampled distances support the junction; the points are not continuous surface-clearance bounds.
- **Counts:** each boot adds `640` collar triangles and `336` cap triangles, `976` added per foot. The visible boot count is `2,524` per foot / `5,048` for the pair, up from `3,096` for the approved bare pair; hidden original trim excluded. Each addition is a single closed outward-oriented component with normalized weights and no detected non-neighbor triangle crossings in bind or the marked poses. This is not an optimized runtime count.
- **Scope of static fit:** No added surface intersects the other boot, or worn clothing, in bind. The source-only back net (excluded from locomotion framing) does cross the new L collar in bind: 18 triangle pairs, vs. zero with the bare L boot. No net fit is claimed or attempted.

## Native bent-pose screen — contact not cleared

Before adding parts, the marked Run poses already showed a crushed ankle fold at the upper's foot-to-shin transition and real crossings into the folded shorts cuff and denim, not just camera overlap. The marked Sprint poses already had actual boot/denim and accessory intersections, especially around the lifted heel and opening. The sole follows `foot`, the lower upper is foot-led, the throat and its new collar are shin-led, and the three existing ankle blend rings were left alone. No weight or motion repair was attempted.

Both boots were measured at every listed sample (eight native poses at 24 fps plus bind). **The cap stayed seated** on both boots at all eight poses; no introduced cap/clothing, opposite-boot or cap/collar crossing was detected. **The collar adds real contacts** to the region already colliding: cream shorts cuff and denim crossings on 14 of 16 posed boot observations, plus existing pouch/belt/hanger contact zones on the lifted side. No added collar crosses the sock or leg in these samples. The number of garment triangles newly involved relative to the same bare boot is shown below; this is not a measure of penetration depth or visible area.

| Pose / marked boot | Bare upper self-crossing pairs | Bare upper cuff / denim pairs | Added collar cuff / denim pairs | Additional cuff / denim triangles involved |
|---|---:|---:|---:|---:|
| Run f3 R | 105 | 24 / 92 | 34 / 56 | 4 / 2 |
| Run f4 R | 112 | 62 / 122 | 52 / 62 | 3 / 2 |
| Run f11 L | 105 | 24 / 92 | 34 / 56 | 4 / 2 |
| Run f12 L | 112 | 62 / 122 | 56 / 62 | 3 / 2 |
| Sprint f4 R | 33 | 30 / 253 | 48 / 118 | 6 / 7 |
| Sprint f4.25 R | 26 | 30 / 136 | 42 / 108 | 5 / 10 |
| Sprint f10 L | 33 | 28 / 255 | 48 / 122 | 7 / 8 |
| Sprint f10.25 L | 26 | 28 / 140 | 42 / 116 | 6 / 10 |

The visible change is strongest at the lifted Sprint ankle: the thicker collar edge runs into the existing shorts overlap. The marked Run fold is still present. New collar contacts are not intentional seating and must not be read as a motion pass. Stopped rather than opening the approved shape or changing protected weights, clips or garments.

**Rejected local profile:** The initial collar projected `.038 BU` radially with a `.029 BU` crown increase. Its lower return was not fully buried (up to `.0042 BU` outside the host wall), and bending yielded 1,678 collar/cuff-and-denim triangle pairs over the 16 observations. The staged profile uses `.028/.024 BU` projection/crown and tucks the lower return into the shaft (`.0075 BU` minimum sampled depth). It reduced the pair count to 1,598 but did not remove contact in any of the 14 affected observations. No full motion candidate was commissioned.

## Reproduce and verify

From the repository root, with Blender 4.5.16 and system Python/Pillow:

```sh
B=assets/characters/angler-locomotion/review/boot-design-01/collar-cap-01
P=$(mktemp -d /tmp/opencode/collar-cap-01.XXXXXX)
blender -b -t 5 --python-exit-code 1 --python "$B/stage.py" -- stage
blender -b -t 7 --python-exit-code 1 --python "$B/stage.py" -- render "$P"
python3 "$B/stage.py" sheets "$P"
```

The candidate was saved, reopened and tested in Blender. Protected scene object and mesh snapshots (including geometry, UVs and vertex weights), armature/rest and action/NLA snapshots, sockets, materials and packed atlas matched the control. Evaluated bone matrices and all sole/upper world vertices were identical in bind and in all eight native samples; sole ground witnesses are therefore unchanged at those poses. A second in-memory build reproduced the four added object/mesh snapshots (`7e30e13958ea9ba8b9139b3f71082fbdf015c3443d232db76000d082c98f9ab3`). A regenerated blend container may have a different file SHA; use this snapshot digest for geometry reproducibility. No GLB, playback sweep, runtime verification or demo changes.

**Decision requested:** review the collar and toe cap shape and worn fit in bind. Treat movement clearance as a separate, unapproved task.
