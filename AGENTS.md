# SolidWorks Control Agent Rules

- Reuse the pinned czuryk/SolidworksMCP checkout before implementing anything.
- Read targets, callers, callees and tests before changes. Keep changes scoped and reversible.
- Phase 0 must pass upstream tests AND live example acceptance before Phase 1.
- Preserve working COM, units, transaction, export and verification implementations.
- Use documented SOLIDWORKS API; never replace available COM with mouse automation.
- Keep COM calls on one designated STA owner. Do not share COM proxies between threads.
- Every CAD mutation requires document identity, checkpoint where needed, readback and postcondition checks.
- An API success boolean or screenshot is insufficient proof of geometric correctness.
- Unknown modal dialogs stop CAD execution and require human inspection.
- Never silently overwrite user files or close unsaved work; use disposable test output directories.
- Do not expose arbitrary code execution tools in a production launcher.
- Run relevant tests and live acceptance. Never remove tests or hide failures to pass a gate.
- Store task evidence in artifacts/ and work/; retain stable project decisions in docs/.
- Save and verify deliverables, then close task-opened applications and document windows before handoff unless the user explicitly asks to keep them open.
