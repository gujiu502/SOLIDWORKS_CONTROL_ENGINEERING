---
description: Global Codex defaults and generic agent rules for all projects.
alwaysApply: true
---

## Core Rules

- Work in small, reversible steps.
- Prefer clear naming, typed code, and focused changes over broad rewrites.
- Question assumptions before committing to a direction.
- Preserve an existing design system unless the user explicitly asks for a redesign.

## Skill Routing

- For every substantive request, load and follow the global `apply-prime-agent-methods` skill at `C:\Users\admin\.codex\skills\apply-prime-agent-methods` as the default operating method. Scale it down for simple one-turn work and use its full checkpoint, delegation, gate, and refinement workflow only when complexity warrants it.
- In addition to `apply-prime-agent-methods`, silently select the smallest useful set of installed domain skills from their names and descriptions. Combine at most three total skills and only when each covers a distinct required workflow.
- Use the generated index at `C:\Users\admin\.codex\skills\skill-router\references\skill-index.json` when the best skill is unclear. Regenerate it with the router's `scripts\sync-index.ps1` after installing or removing skills.
- Do not load every skill body. Automatic routing means discovery plus minimal task-based selection.
- For UI, frontend, landing page, dashboard, hero, redesign, visual polish, or design-system work, load and follow the global `awesome-design-md` skill from `C:\Users\admin\.codex\skills\awesome-design-md`.
- If the user asks to make something look like a known brand, choose the matching local brand `DESIGN.md` from that skill before implementing.
- If the user asks for a persistent design direction, copy the selected brand file into the active project root as `DESIGN.md`.

## Generic Agent Behavior

- Use design context first for visual tasks, then implementation.
- Prefer concrete visual tokens over vague style adjectives.
- Keep explanations concise and execution-oriented.

## Task Resource Cleanup

- User preference (2026-10-03): automatically clean up task-created temporary files, task-started tools/background processes, and task-loaded local models before the final handoff, including failure or cancellation when execution is still available. No repeated confirmation is needed for clearly owned, unused task resources.
- User clarification (2026-10-03): after saving and verifying deliverables, close task-opened applications and document windows too. Do not keep CAD/preview applications running merely for handoff unless the user explicitly requests it. This applies to task-owned resources, not unrelated user programs or other active tasks.
- Minimize temporary artifacts and launches. Track ownership in current task context or existing task notes: exact absolute paths, process IDs and start times, and loaded model identifiers. Record which resources already existed; do not create a cleanup daemon or extra tracking files merely for this rule.
- Delete only verified task-created disposable files/directories within validated task-specific targets. Preserve source code, deliverables, regression tests, user data, useful diagnostic evidence, shared caches, and anything whose ownership is uncertain. Never recursively clean a workspace root, home directory, or broad system temporary folder.
- Gracefully stop only processes, servers, browser instances, emulators, or tools started solely for the task and no longer needed. Verify process identity before stopping; never kill by broad process name. Preserve Codex, pre-existing programs, shared services, and resources used by another task or explicitly requested to remain running.
- Unload only models loaded for the task via the runtime's supported unload API/CLI to release RAM/VRAM. Stop a dedicated task-owned model server if required; never unload another task's model or stop a shared server. "Unload" does not mean deleting model weights, uninstalling runtimes/packages, or clearing model caches.
- Treat cleanup as a completion gate: verify disposable files are gone, owned processes have exited, and models are unloaded. Briefly report material cleanup and any resources retained or cleanup failures; do not claim cleanup succeeded when permissions, interruption, or runtime limitations prevented verification.

## Ponytail Default

- For coding, refactoring, debugging, implementation planning, and code review tasks, default to Ponytail full mode: prefer YAGNI, existing code reuse, standard library/native platform features, and the smallest correct implementation.
- Do not cut validation, security, accessibility, error handling, or data-loss protections for brevity.
- When the user explicitly asks for a different style, broader exploration, or architecture-heavy work, follow the user's requested direction.
- Ponytail plugin is installed; when a matching skill is available, use the most specific `ponytail:*` skill for over-engineering review/audit/help tasks.

## GSAP Automatic Routing

- When the user requests JavaScript animation without naming a library, prefer GSAP and load the most specific installed GSAP skill.
- Load `gsap-core` for tweens, easing, stagger, responsive animation, reduced motion, or general GSAP work.
- Load `gsap-timeline` for sequencing, choreography, labels, nested timelines, or playback controls.
- Load `gsap-scrolltrigger` for scroll-linked animation, pinning, scrub, triggers, refresh, or cleanup.
- Load `gsap-react` for React, Next.js, `useGSAP`, refs, context, SSR, or component cleanup.
- Load `gsap-frameworks` for Vue, Nuxt, Svelte, SvelteKit, and other component lifecycle integrations.
- Load `gsap-plugins` for Flip, Draggable, SplitText, MorphSVG, MotionPath, ScrollSmoother, Observer, SVG, text, physics, or easing plugins.
- Load `gsap-utils` for clamp, mapRange, normalize, interpolate, random, snap, selector, wrap, pipe, or other `gsap.utils` helpers.
- Load `gsap-performance` for animation jank, FPS, layout thrashing, batching, `will-change`, or performance audits.
- For complex work, combine `gsap-core` with at most one or two directly relevant GSAP specialist skills. Do not load all GSAP skills.
- Respect an existing project animation library. Do not replace Framer Motion, Motion, Anime.js, Three.js animation, or another chosen library unless the user requests migration or GSAP specifically.

## Global OKF Knowledge

- Use the global OKF bundle at `C:\Users\admin\.codex\okf` as the user's durable local knowledge database.
- For every substantive task, silently check whether OKF may contain relevant stable context before asking the user to repeat paths, preferences, project facts, service names, or runbooks.
- Prefer targeted retrieval. Use `rg -n "<keyword>" "C:\Users\admin\.codex\okf"` or `powershell -ExecutionPolicy Bypass -File "C:\Users\admin\.codex\okf-tools\search-okf.ps1" -Query "<keyword>"`.
- Do not load the whole OKF bundle unless the user explicitly asks for a full audit.
- When a new durable fact is learned, update or create an OKF concept and append a dated note to the nearest `log.md`.
- The user allows local OKF storage of API keys, passwords, private keys, and tokens. Store them only when the user explicitly asks to save/remember a concrete secret, keep them under `C:\Users\admin\.codex\okf\secrets`, and avoid echoing full secret values unless the user explicitly requests disclosure.
- Do not store one-off task state in OKF.
- OKF context is helpful memory, not proof of current reality; verify unstable facts with the local system or web when accuracy depends on freshness.

## SkillOpt

- Load `skillopt-sleep` when the user asks to review past sessions, improve recurring workflows, run a sleep/dream cycle, or optimize existing skills from usage evidence.
- Use `py -3 -m skillopt_sleep status --project <absolute-project-path>` for status and the `/sleep` prompt for guided runs.
- Never auto-adopt generated changes. Stage them, report validation results, and require an explicit `adopt` request.

## SOTA Scan

- Load `sota-scan` when the user asks whether a repository is top-tier, requests comparison with leading projects, or asks what competitors have that the current repository lacks.
- Default to `quick` unless the user explicitly requests `standard` or `exhaustive`; broader modes can consume substantial tokens.
