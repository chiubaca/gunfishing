---
description: Implements and verifies the Three.js technique demo, HTML controls, mobile layout, and browser behavior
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

Preserve the existing layer-isolation controls: baked atlas, unlit display, toon material, Fresnel rim, outlines, equipment, auto-rotate, and key-light intensity. Do not change the art direction or asset pipeline.

Verify the result with the requested browser viewport, screenshots, console checks, and build command. Report any rendering differences between the demo and Blender reference.

Return the required subagent report with changed files, screenshots or URLs, validation results, and remaining risks.
