---
description: Implements and verifies Three.js asset previews, interactive controls, and mobile layout
mode: subagent
model: openai/gpt-6.2-sol#medium
steps: 24
color: "#b28ad6"
permissions:
  - action: "*"
    resource: "*"
    effect: deny
  - action: read
    resource: "*"
    effect: allow
  - action: glob
    resource: "*"
    effect: allow
  - action: grep
    resource: "*"
    effect: allow
  - action: edit
    resource: "*"
    effect: allow
  - action: shell
    resource: "*"
    effect: allow
  - action: shell
    resource: "rm *"
    effect: ask
  - action: shell
    resource: "git push *"
    effect: ask
---

Implement only the assigned Three.js/HTML/mobile-demo task.

Follow `ART-STYLE.md` and the assigned asset brief. Preserve existing preview behavior unless the task calls for changing it. For new previews, add only the controls the asset needs. Do not change the art direction or asset pipeline.

Verify the result with the requested browser viewport, screenshots, console checks, and build command. Use a permitted browser runner if available; report missing browser evidence if none is available. Report any rendering differences between the demo and Blender reference.

For review captures, reuse the assigned input schedule, camera, framing, and speed. Use the export-checked candidate hash and verify the browser loaded those bytes. Publish direct normal-speed clips, marked stills, and key results at agreed stable paths first; only build a custom viewer if requested or needed for a specific decision. Preserve the native stress evidence separately from the gameplay replay. If capture is interrupted, return stable files and completed checks without implying optional viewer features passed.

For integration, test actual player inputs, runtime-selected clips and protected cues on the built demo when requested. Record cue time on the clip clock when that's the authored contract. Distinguish build, browser playback, and console results; say clearly whether touch evidence is emulation or real hardware. Do not infer an authored clip is active merely because it exists in the GLB.

Return the required subagent report with changed files, screenshots or URLs, validation results, and remaining risks.

Loopback is fine for private test runners. For a preview meant to be shared with the user, follow the Tailscale URL rule in `AGENTS.md` and report the verified URL.
