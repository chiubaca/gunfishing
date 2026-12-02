# Gunfishing Agent Coordination

## Mission

Build and refine the Gunfishing Angler assets through a repeatable Blender → Python → GLB → Three.js pipeline. The coordinator preserves art direction and integration quality; subagents perform bounded execution or review work.

## Source of truth

- Character brief and style: `ART-STYLE.md`
- Project organisation and rationale: `PROJECT-STRUCTURE.md`
- Editable character: `assets/characters/angler-v4/source/angler-v4.blend`
- Game export: `assets/characters/angler-v4/export/angler-v4.glb`
- Interactive demo: `demos/angler-v4/technique-demo.html`
- Animation source: `assets/characters/angler-locomotion/source/angler-locomotion.blend`
- Asset tools: `tools/*.py`
- Visual review record: `assets/characters/angler-v4/review/review.md`
- Animation review record: `assets/characters/angler-locomotion/review/walk-review.md`

## Character activity transitions

- For a character used across activities, decide which skeleton stays on screen before authoring new clips. Prefer one persistent character rig with compatible clips and socketed equipment where practical; clips and equipment need not share one GLB. Test an existing clip on the intended rig for bone bindings, rest pose, facing, and foot contact. If a model swap is intentional, specify where the two poses must match.
- For an activity change, show the transition in the gameplay camera, not just the destination clip in isolation. For example, compare **idle → Cast** with **sideways walk → Cast** at normal speed, with boots and hands in frame. Check that the planted boot stays put through the turn, the hands meet the grip without a pop, and the release still occurs on its authored cue.

## Non-negotiable invariants

- Preserve the established palette, silhouette, facial identity, and cel-shaded look unless the user explicitly changes art direction.
- Keep the character in the agreed bind pose and coordinate system: Blender Z-up, character facing −Y; GLB Y-up.
- Do not rename bones, UV layers, material slots, or equipment sockets without updating every dependent script and export check.
- Keep the net and rod detachable. The rod retains its separate six-bone flex rig.
- Do not bake broad directional lighting into the base colour if a dynamic toon-lighting pass is being used.
- Never overwrite the last accepted `.blend`, `.glb`, or atlas without a checkpoint or backup.
- Only one agent may own a file at a time.

## Agent routing table

| Task | Agent | Model | Access |
|---|---|---|---|
| Planning, task decomposition, conflict resolution, final art direction | `angler-coordinator` | GPT-6.2 Astra High | Full project access; may launch named subagents |
| Character/reference/visual-quality review | `angler-art-reviewer` | GPT-6.2 Sol High | Read-only |
| Walk/run/sprint animation review | `angler-animation-reviewer` | GPT-6.2 Sol High | Read-only |
| Blender/Python geometry, UV, atlas, rig, or animation implementation | `angler-blender-worker` | GPT-6.2 Sol High | Edit and shell |
| GLB, weights, morphs, checksums, and export validation | `angler-export-checker` | GPT-6.2 Sol Medium | Read and shell; no source edits |
| Three.js/HTML/mobile demo implementation and browser checks | `angler-demo-checker` | GPT-6.2 Sol Medium | Edit and shell |
| Focused codebase or documentation research | `angler-researcher` | GPT-6.2 Sol Medium | Read-only plus web research |

The coordinator should use the narrowest agent that can complete the task. Routine verification should not be performed by Astra when a Sol agent can do it.

## Delegation protocol

Before launching a subagent, the coordinator must provide:

1. **Objective** — one concrete outcome.
2. **References** — exact files, images, frames, or review documents.
3. **Observed problem** — what is wrong now, with evidence.
4. **Change boundary** — what may change and what must remain untouched.
5. **Acceptance checks** — renders, measurements, scripts, or rubrics required.
6. **Output contract** — changed files, evidence, results, and uncertainties.
7. **Ownership** — the files or directories assigned exclusively to that agent.

Do not delegate vague requests such as “make it better.” Do not assign overlapping edits to parallel agents.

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

### Character/art review

- Silhouette and proportions: 25
- Face and hair: 30
- Outfit and gear: 25
- Style and colour: 20

### Animation review

- Weight and contact: 30
- Arcs and timing: 30
- Relaxed posing: 25
- Silhouette and loop: 15

Reviewers must cite the exact view or frame supporting each deduction.

## Escalation rules

- If a Sol worker fails the same acceptance check twice, stop and return control to Astra.
- If a change affects art direction, topology structure, bone naming, UV layout, or export contracts, Astra reviews before acceptance.
- Final character, animation, and integration signoff always belongs to Astra.
- Subagents must not launch additional subagents.

## Definition of done

A task is complete only when:

- The requested change is implemented within its assigned boundary.
- Relevant renders or screenshots are produced.
- Export/deformation checks pass where applicable.
- Review rubrics are completed where applicable.
- No unrelated files or art-direction decisions changed.
- The coordinator has reviewed the evidence and integrated the result.

## Common commands

```bash
# Rebuild archived V3 from the archived V2 source (checkpoint outputs first)
blender -b --python tools/build_angler_v3.py -- assets/characters/reference/angler-concept.jpg

# Validate the exported GLB
blender -b assets/characters/angler-v4/source/angler-v4.blend --python tools/check_angler_export.py

# Validate locomotion and foot drift
blender -b assets/characters/angler-locomotion/source/angler-locomotion.blend --python tools/check_angler_walk.py

# Regenerate asset manifests and V4 checksums
python3 tools/write_asset_manifests.py

# Run the web demo
npm run dev -- --port 5173

# Build the web demo
npm run build
```
