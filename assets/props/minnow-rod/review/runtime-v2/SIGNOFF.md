# Minnow — final runtime asset signoff

After seeing the matched Blender / portable PBR / intended two-band views and 1× Cast, Reel and Pull, the user replied **“Approved”** to the optimized appearance as shown. The coordinator accepts the following exact files for asset integration in the tested Three.js r164 configuration:

| Asset | SHA-256 |
|---|---|
| [Standalone Minnow](../../export/runtime-v1/minnow-rod.glb) | `d6621840a6cf4a58dbc90b44d7092a7769d391ac6a2c991e708b0f9aab11049e` |
| [Equipped Angler with Cast, Reel and Pull](../../../../characters/angler-minnow-fishing/export/runtime-v2/angler-minnow-fishing.glb) | `66c306154fd2de27c2de41351e31d4ac0c2a1e7c2b8fdd1eeff01b8a941ceb27` |

[Independent technical gate](technical/REPORT.md) · [Exact-byte runtime and visual evidence](engine/README.md) · [Integration notes and bounds helper](../../../../characters/angler-minnow-fishing/README.md) · [Authoring/motion flaw register](../../../../characters/angler-minnow-fishing/review/rough-pull-v3d/KNOWN-FLAWS.md).

1,953 rod triangles in each GLB. Angular close-up hardware and reduced coverage of the thin guides are accepted visual trade-offs. The tested look uses two-band shading on the rod, not standard PBR alone. Update the equipped skinned bounds after posing; the 134 sampled comparisons passed with this helper active. Known motion overlaps, validator warnings, cross-fade and other-engine limits remain documented. Target-device profiling remains open (5.8 ms median per changed pose for bounds alone on the test host; equipped GLB 18.68 MB). This is asset delivery, not a claim of game deployment or device-wide performance acceptance.
