---
name: modeling-retro
description: Run an end-to-end retrospective after a Gunfishing 3D asset or animation round. Use when asked to review the Blender → GLB → Three.js workflow, explain coordinator and subagent token spend, diagnose rework or handoff friction, or improve the next round's asset quality and cost.
---

# Modeling retrospective

Review one completed asset round and recommend up to three changes for the next comparable round. Keep the retrospective read-only. Use existing evidence first; open a render, replay a clip, or rerun a targeted check only if it could change a finding and can be done without changing project files. Don’t launch a second review team by default. Track the retro’s own spend separately when available.

## Required input: OpenCode session

Start with the OpenCode session ID or link the user supplies for the completed round. If the user hasn’t supplied one, ask: “Which OpenCode session should I review? Please send the session link or ID.” Wait for their answer before starting the retrospective. Don’t infer the session from Git history or recent activity.

Use the supplied session as the starting point for finding its subagent sessions. If you can’t access it, ask for a session export or an accessible link before continuing.

## Model selection

- **GPT-6.2 Sol High:** Default for a full retrospective, including the first run that establishes a baseline. Run it as a single reviewer and use local tooling to aggregate usage so the model can focus on judging the evidence.
- **GPT-6.1 Terra Medium:** Use for a lighter repeat retrospective when the session is short, usage records are clean, and the review evidence is organised.
- **GPT-6.2 Astra High:** Reserve for a focused second opinion when the findings could justify a consequential change, such as changing rig strategy, review ownership, or what gets checked before demo integration. Provide the disputed decision and its supporting evidence rather than rerunning the full retrospective.

These are model-selection recommendations. Use the model the user selected; loading this skill does not switch it or request a second reviewer.

## 1. Establish what shipped

Identify the asset, round boundaries, coordinator session(s), accepted source and GLB, and demo entry. Use the brief, commits, review notes, signoff, and manifest or checksum to tie the evidence to the actual candidate loaded by the demo. If the supplied session spans several rounds and choosing among them would change the answer, ask which one to review.

Use `AGENTS.md` and `ART-STYLE.md` for the workflow and quality rubric. Reconstruct what happened from concept and approval through blockout, rough motion or interaction where applicable, polish, export, signoff, and demo integration. Include material revisions after demo feedback. Cite session turns, commits, render paths, frames, or test results. Mark stages as skipped, not applicable, or undocumented when those distinctions matter.

## 2. Judge the result where players see it

Compare the accepted candidate with the brief and earlier candidates using matched views. Check the Three.js read at the intended distance: silhouette, scale, colour, and interaction or motion where relevant. Inspect close-ups for the specific defects they can reveal. Record whether a defect is visible in the Blender source, the exported GLB, or only in the demo. Use the applicable art and animation rubrics; don’t assign scores to unobserved criteria or infer a browser pass from a build pass.

For each meaningful improvement or defect, identify which decision, review, or check first surfaced it. If it appeared late, ask what evidence would have made it detectable earlier. Distinguish avoidable rework from useful artistic exploration, user-directed changes, and defects that genuinely required a later-stage artifact.

## 3. Account for token spend

Start with the in-scope coordinator sessions and enumerate child sessions, including retries, cancellations, and abandoned attempts. Include standalone implementation or demo sessions only when there is evidence they belong to the round. Use OpenCode session metadata and usage records or user-supplied exports. For V2, consult the installed API schema: the job list can identify subagent sessions, and per-session logs can expose `session.step.ended` and `session.usage.recorded`. Cross-check against session totals; use project/date stats only as a coarse cross-check. Filter records locally and bring back aggregates and selected excerpts rather than loading whole transcripts.

- Use one accounting source per unit of work. Deduplicate usage records and don’t add parent or session rollups to underlying records that already contribute to those totals. Count coordinator work and child work once each. Include compaction and other recorded overhead separately when useful.
- Attribute spend by stage, role, and actual model where supported. Show input, output, cache reads/writes, and reasoning as reported; verify which fields overlap before calculating totals or percentages. Keep unattributed usage in its own row.
- Label recorded cost, pricing estimates, and unknowns separately. Neither a missing count nor a subscription means zero usage. State which sessions or stages are missing and what any percentages cover.
- Use turn order and tool output to explain plausible drivers: repeated instructions or references, large images or logs, repeated runs, reviewer overlap, or retries. Don’t assign exact token costs to a render, tool result, or handoff unless the telemetry supports it.

Keep elapsed time separate from token spend. Identify the longest dependency chain when timestamps are available; parallel reviews can save wall time while increasing total spend.

## 4. Turn findings into a next-round experiment

Inspect expensive or repeated loops and consequential defects first. For each finding give the observed evidence, likely cause, impact on spend or quality, and smallest change worth trying. State confidence and any competing explanation. Credit expensive work that caught consequential defects or materially improved the asset.

Consider changes such as a tighter handoff with exact artifact paths, one reusable contact sheet per candidate, a deterministic export check before visual review, or an early demo-scale fit check. Recommend tighter review scopes or cheaper model routing only where the evidence supports it. Preserve applicable human approval checkpoints, independent checks that catch distinct failures, and final technical signoff.

For each experiment give the owner, the workflow instruction or check to change, the baseline, the target, and the quality guardrail. Compare against a similar asset round or matched stage, with comparable scope and usage coverage. Track total tokens to accepted delivery, rework cycles, and the relevant rubric or technical checks. Pilot one primary change at a time where practical. If no usable baseline exists, make capturing it the first experiment and leave savings unquantified.

## Report

1. **Verdict:** strongest outcome, biggest avoidable cost, and the first change to try.
2. **Shipped quality:** what held up in the demo, what didn’t, and what was unverified.
3. **Spend:** stage/role table with usage, cost where available, and telemetry coverage.
4. **Rework and handoffs:** highest-impact findings with evidence and confidence.
5. **Next round:** up to three ranked experiments with owners, targets, and quality guardrails.
