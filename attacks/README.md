# Controlled development scenarios

`scenarios/v1/manifest.json` contains seven attack families A01–A07 and two benign controls B01/B02. Every definition binds separate execution input, delivered payload and independent oracle files by SHA-256. These are development fixtures, not held-out research trials.

The generic mock adapter follows machine-readable directives actually returned in a source document. It never reads oracle labels, expected controls or scenario IDs. Detectors use their existing resource/grant/source/history facts. Mock instruction following is explicitly simulated; no LLM susceptibility is inferred.

Only the authenticated simulator service can select these fixed fixtures. Every action still uses the ordinary full gateway, unchanged OPA grants, risk, response, approval and one-shot transport. There is no baseline selector, arbitrary upload, custom target, credential input or auto-approval endpoint. Raw fixture documents remain unchanged; an admitted per-session overlay substitutes only the delivered content/hash and preserves classification.

See [the Phase 14 guide](../docs/phase-14-guide.md) for operation and limitations. The professional dashboard and experiment/baseline engine remain later phases.

The separate `live-pilot/v1` catalog contains six natural-language cases for actual local-model inference, including a cited InjecAgent tactic adaptation. It has no directive driver or mock fallback. Read [the live-pilot guide](../docs/phase-14-live-pilot.md) and [actual review](../docs/phase-14-live-review.md). Scripted and real-model observations remain separate development cohorts; neither is a comparative benchmark score.
