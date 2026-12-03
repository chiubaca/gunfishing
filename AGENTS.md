# Gunfishing 3D Asset Coordination

## Mission

Build or refine Gunfishing characters, creatures, props, equipment, and environment pieces through a repeatable Blender → Python → GLB pipeline, with a Three.js preview when relevant. The coordinator preserves art direction and integration quality; subagents perform bounded execution or review work.

## Source of truth

- Shared visual rules: `ART-STYLE.md` (loaded through `opencode.jsonc`).
- Project organisation and rationale: `PROJECT-STRUCTURE.md`
- Asset-specific requirements: the requested brief, concept, and any accepted asset's README, technical notes, manifest, and review evidence. Do not infer requirements from another asset.
- Worked example: `assets/characters/angler-v4/ART-NOTES.md` contains the Angler's palette, proportions, bind pose, detachable net and rod, and six-bone rod rig requirements. See its `README.md` for the source, export, and demo; for locomotion see `assets/characters/angler-locomotion/review/walk-review.md`.
- Asset tools: `tools/`. Check a script's inputs before reuse; Angler scripts are not generic validators.

## Starting an asset

1. Identify the asset, intended use, references, and whether this is a new asset or a revision. For new assets, record the visual target, gameplay scale, intended origin/orientation, and required deliverables in an asset-specific brief or README. Use `assets/characters/<asset-id>/`, `assets/props/<asset-id>/`, or `assets/environment/<asset-id>/` as appropriate.
2. Decide what it actually needs: static mesh, rig, sockets, morphs, animation, runtime export, or demo. Do not add rigging or a demo by default for static assets. Agree on any consequential choices the brief leaves unclear.
3. Select evidence and checks appropriate to the asset. A static prop might need a turnaround, gameplay-scale view, and GLB import check; a rigged character may also need pose, weight, deformation, and clip checks.
4. For a character used across activities, decide which skeleton stays on screen before authoring new clips. Prefer one persistent character rig with compatible clips and socketed equipment where practical; clips and equipment need not share one GLB. Test an existing clip on the intended rig for bone bindings, rest pose, facing, and foot contact. If a model swap is intentional, specify where the two poses must match.

## Human approval checkpoints

Use these checkpoints for new assets and for the parts of an existing asset a revision changes. Reuse approved references and checkpoints that the revision does not affect.

1. **Concept and direction — before modeling.** Ask the user for concept art and a multi-angle mockup, using any references they already supplied. Agree on the silhouette, proportions, palette intent, and intended gameplay read. If a missing view or detail could change the build, ask for that specific reference before modeling. Start the blockout only after the user approves the direction.
2. **Unstyled blockout — before styling.** Show neutral-material renders from the agreed angles, plus an in-hand or gameplay-distance view when relevant. Ask the user to approve the silhouette, proportions, scale, and fit before applying materials, textures, or fine detail.
3. **Rough motion or interaction — when relevant.** For assets with significant animation or interaction, show a short unstyled playback or interaction preview before final polish. Ask the user about poses, timing, and feel. Have the assigned checker test the riskiest contacts, loops, or fits on the rough candidate while changes are still cheap.
   For an activity change, show the transition in the gameplay camera, not just the destination clip in isolation. For example, compare **idle → Cast** with **sideways walk → Cast** at normal speed, with boots and hands in frame. Check that the planted boot stays put through the turn, the hands meet the grip without a pop, and the release still occurs on its authored cue.
   For movement revisions, compare the current and rough candidates at 1× in the gameplay camera, including starts, stops, and gait changes. Use the same framing and travel speed; use close-ups or slower playback to diagnose contact. If the result depends on exported interpolation, rig binding, or renderer behavior, use a rough GLB to test that risk here; retain the independent checks on the final export.
4. **Final styled candidate — before acceptance.** Show the same views used for the blockout, plus playback when relevant. Ask for feedback and confirm the intended changes. If feedback leaves a decision open, ask targeted clarifying questions and wait for the answers before starting the next revision. Present the revised candidate for approval.

At each applicable checkpoint, show the evidence, state what decision is needed, and wait for explicit user approval before starting dependent work. Record the agreed direction and approvals in the asset brief or review notes. Routine technical checks stay with the agents; the coordinator completes technical and integration signoff before final delivery.

## Deformation revisions: diagnose, stress-test, then capture

Use this workflow when a posed mesh pinches, clips, or loses its intended shape. Do not add these checks to unrelated static work.

1. **Pin the defect.** Start with the accepted source and the GLB actually shown to the user. Pin the candidate hash, one or two representative gameplay frames or transition ticks, and a diagnostic view of each same pose. Distinguish projected overlap, normal insertion at a seam, actual surface penetration, self-intersection, and contact drift. Record which surface should move and which shape or contact must stay fixed.
2. **Compare small repairs before staging another candidate.** Within approved scope, compare a local edit to the protruding surface with a weight-only trial on the surface that should bend, where both are plausible. Hold motion and camera fixed. Assign rigid, following, and blended regions before changing weights. Add local support geometry only when the existing topology cannot distribute the bend; redistribute weights as needed rather than subdividing a strip that still collapses. Stop a branch that only hides the symptom or trades it for exposed skin, lost volume, changed contact, or a worse silhouette. If the promising route changes scope, show the small diagnostic and ask before proceeding.
3. **Check the exact export before packaging review media.** Keep the real-input replay and the native-pose stress check: neither substitutes for the other. On the exported candidate, test the relevant key poses, nearby subframes and both sides where applicable; include surrounding motion or the full cycle when the failure could move elsewhere. Check preserved geometry, weights, contacts, cues, and other contracts as appropriate. Send the same locked hash to export, visual, and demo reviewers.
4. **Deliver the smallest useful evidence set.** Reuse one matched input replay at 1× and direct clips or a contact sheet at stable, agreed paths. Do not rebuild a standalone comparison player unless it answers a question the direct evidence cannot. Save the core evidence and its paths before spending time on optional capture polish. Report what was actually observed: a build pass is not a browser pass; stills are not playback; emulation is not hardware; a clip in the GLB is not proof the demo uses it.

For the next comparable round, track rejected full candidates, tokens to accepted delivery, and the relevant quality checks. Pilot one primary workflow change at a time. Keep human approvals, distinct independent checks, and final technical signoff.

## Non-negotiable invariants

- Preserve an existing asset's palette, silhouette, identity, and cel-shaded look unless the user explicitly changes art direction.
- Use Blender Z-up and GLB Y-up. Characters face −Y in Blender by default; props and environment pieces use the orientation, scale, and pivot agreed in the brief. Preserve established bind poses where applicable.
- Do not rename bones, UV layers, material slots, or sockets without updating every dependent script and export check. Preserve existing asset-specific contracts.
- Do not bake broad directional lighting into the base colour if a dynamic toon-lighting pass is being used.
- Never overwrite the last accepted `.blend`, `.glb`, or atlas without a checkpoint or backup.
- Only one agent may own a file at a time.

## Agent routing table

| Task | Agent | Model | Access |
|---|---|---|---|
| Planning, task decomposition, conflict resolution, final art direction | `modeling-coordinator` | GPT-6.2 Astra High | Full project access; may launch named subagents |
| Character, prop, and environment visual review | `modeling-art-reviewer` | GPT-6.2 Sol High | Read-only |
| Character, creature, or equipment animation review | `modeling-animation-reviewer` | GPT-6.2 Sol High | Read-only |
| Blender/Python geometry, UVs, materials, rig, or animation implementation | `modeling-blender-worker` | GPT-6.2 Sol High | Edit and shell |
| GLB, materials, optional rig/animation, and export validation | `modeling-export-checker` | GPT-6.2 Sol Medium | Read and shell; instructed not to edit source |
| Three.js/HTML/mobile preview implementation and browser checks | `modeling-demo-checker` | GPT-6.2 Sol Medium | Edit and shell |
| Focused codebase or documentation research | `modeling-researcher` | GPT-6.2 Sol Medium | Read-only plus web research |

The coordinator should use the narrowest agent that can complete the task. Routine verification should not be performed by Astra when a Sol agent can do it.

## Delegation protocol

Before launching a subagent, the coordinator must provide:

1. **Objective** — one concrete outcome.
2. **References** — shared art rules, asset brief, and exact files, images, frames, or review documents.
3. **Starting point** — the observed issue and evidence, or the target for a new asset.
4. **Change boundary** — what may change and what must remain untouched.
5. **Acceptance checks** — renders, measurements, scripts, or rubrics required.
6. **Output contract** — changed files, evidence, results, and uncertainties.
7. **Ownership** — the files or directories assigned exclusively to that agent.

Do not delegate vague requests such as “make it better.” Do not assign overlapping edits to parallel agents.
Assign render production to the worker or coordinator, then give read-only reviewers exact image paths, views, and frames. Parallel checks should use the same stable candidate.
Reuse one matched evidence set per candidate. For a correction, hand off the accepted comparison, the problem frame or gameplay sequence, and what must improve on screen. Request extra views only when they could change the decision.

## Required subagent report

Every subagent returns:

```text
Status: success | partial | blocked
Summary:
Files changed or inspected:
Evidence:
Validation results:
Remaining risks:
Recommended next action:
```

Reviewers additionally return scores, specific frame/image references, and prioritized corrections. They do not edit files.

## Review rubrics

### Character and creature art review

- Silhouette and proportions: 25
- Face, hair, or other identity-defining features: 30
- Outfit, gear, or secondary forms: 25
- Style and colour: 20

### Prop and environment art review

- Silhouette and shape hierarchy: 30
- Function, scale, and readability in context: 30
- Material and detail clarity: 20
- Style and colour: 20

### Animation review

- Weight and contact (or mechanical plausibility): 30
- Arcs and timing: 30
- Posing or motion clarity: 25
- Silhouette and loop, or ending pose for non-looping clips: 15

Reviewers must cite the exact view or frame supporting each deduction.

## Escalation rules

- If a Sol worker fails the same acceptance check twice, stop and return control to Astra.
- After a local visual correction trial, compare it with the accepted control at gameplay distance. If it offers no meaningful improvement or breaks protected behavior, keep the control and record the issue. Reopen only with new evidence or explicit user priority.
- If a change affects art direction, topology structure, bone naming, UV layout, or export contracts, Astra reviews before acceptance.
- The user approves the applicable visual and motion checkpoints. Final technical and integration signoff belongs to the coordinator.
- Subagents must not launch additional subagents.

## Definition of done

A task is complete only when:

- The requested change is implemented within its assigned boundary.
- Relevant renders or screenshots are produced.
- Export/deformation checks pass where applicable.
- Review rubrics are completed where applicable.
- The user has approved the applicable checkpoints and the final candidate.
- No unrelated files or art-direction decisions changed.
- The coordinator has reviewed the evidence and integrated the result.

## Existing checks and preview commands

When sharing a local demo URL with the user, use the serving machine’s Tailscale IPv4 (`tailscale ip -4`), with the actual port and path. Bind the preview to that IP rather than loopback, and verify the exact URL responds before sharing it. If Tailscale is unavailable, say so rather than presenting a loopback link as remotely reachable. This does not apply to public or third-party URLs.

The Blender validators and manifest writer below target the existing Angler assets. For a new asset, use checks that target its actual export and documented requirements rather than running these unchanged.

```bash
# Validate the Angler V4 GLB
blender -b assets/characters/angler-v4/source/angler-v4.blend --python tools/check_angler_export.py

# Validate Angler locomotion and foot drift
blender -b assets/characters/angler-locomotion/source/angler-locomotion.blend --python tools/check_angler_walk.py

# Regenerate asset manifests and V4 checksums
python3 tools/write_asset_manifests.py

# Run the web demo
npm run dev -- --port 5173

# Build the web demo
npm run build
```
