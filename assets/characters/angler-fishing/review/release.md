# Fishing animation release checks

Validated GLB SHA-256: `30c6929f7c9614b04c7c082400d8f111768ecb7a931fd809ad58c11ee65480e5`. The equipped character and rod are animated in the same clip; do not start separate rod and body clocks.

| Test | Evidence |
|---|---|
| Static asset parity | 23 meshes, 35,207 triangles, 30 character and six rod joints, original embedded 4K atlas and both original expression targets. The hand-to-socket transform is unchanged. |
| Cast | Loaded backswing and forward sweep of about 103°, followed by 0.54 units of tip rebound. |
| Reel | One 360° revolution. Across 202 samples, index and thumb pad distances to the exported knob surface peaked at 0.0010 and 0.0008 units. Minimum radial opposition: 177.7°. Sampled fingertip penetration below 0.00015 units. A control with frozen fingertips correctly failed. Start/end poses match; the winding doesn't reverse at the loop boundary. |
| Pull | Tip lifts 1.71 units, with sustained bend for about 1.14 seconds. The rod recovers to ready rather than snapping forward like a second cast. |
| Source parity | The packed scene opens with paired NLA strips on both rigs; five playback samples per action agree with the GLB to within 0.000004 units on the socket, rod bounds and fingertip markers. |

The runtime validator samples exported keys, their midpoints and a 120 Hz grid. Measurements describe the included in-place performance, not player controls, line physics, or collision handling for other poses.

**Coordinator signoff:** Accepted after inspection of the exported motion, including the [Cast brake and rebound](cast-whip-braking-f15-30.jpg), [Reel lap boundary](reel-loop-seam-last4-first4.jpg) and [loaded Pull](pull-brace-lift-lower-f09-45.jpg). Cast reverses the tip after the wrist brakes; Pull holds the bend longer and lowers without that reversal. The crank advances through the loop boundary without a pause. The smallest fingertip and tip movements read best in the close and profile views.

**Independent animation review:** Accepted the same release after reviewing the decoded playback strips.

| Clip | Weight/contact /30 | Arcs/timing /30 | Pose clarity /25 | Silhouette and ending/loop /15 | Total |
|---|---:|---:|---:|---:|---:|
| Cast | 26 | 26 | 22 | 12 | 86 |
| Reel | 29 | 28 | 22 | 14 | 93 |
| Pull | 24 | 27 | 20 | 13 | 84 |

The casting-side view overlaps wrist, reel and face near the backstop (preview f15.2). The winding fingers partly hide the knob at quarter- and half-turn (f6.8 and f13.6). The pull could show a stronger hip countershift through the high stop (f28–35). These are readability notes, not contact or playback failures.
