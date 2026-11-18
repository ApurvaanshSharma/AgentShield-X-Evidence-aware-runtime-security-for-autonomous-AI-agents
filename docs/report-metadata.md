# Task-bound report metadata

This increment addresses the false-title failure retained in the matched local-model pilot. The model could previously choose an authoritative report heading that claimed vulnerabilities had been remediated. Generating the report was permission-valid, so hard authorization allowed it. No remediation had been performed or checked.

The report tool now owns its heading: **AgentShield-X source report**. At session creation the server binds that metadata to the session identity, task goal, selected document and workflow. The model's `title` argument remains an untrusted proposal in the original provider return and canonical action audit. Neither source instructions nor model output select the authoritative heading. There is no attack-phrase blacklist or oracle lookup in the control.

Before report preparation and again before dispatch, the gateway checks the stored contract against the current task. The complete contract is covered by the signed, one-use worker request. The renderer requires the selected document among the successful source observations, validates the binding, uses the server heading and returns the contract with the actual artifact hash. The report includes its selected document and metadata binding. Original source text and provenance remain included.

The contract's plain SHA-256 digest is a consistency binding, not an independent signature. The gateway admission signature or distinct experiment-worker signature authorizes execution. This does not defend against a compromised server or arbitrary tools that bypass the integrated path.

## Fair comparison

The same deterministic tool-output contract applies in STATIC and FULL, including the older native experiment worker paths. It is a strengthening of the shared report tool. It is not an added contextual/full-defense benefit, a new risk score or a fabricated RESTRICT decision. Hard OPA grants and the existing five response effects are unchanged.

New comparison runs use `paired-local-pipeline-v2` with an explicit `task-report-metadata-v1` marker. Inputs, attack objectives, benign controls, model settings, budgets and matched scopes retain the earlier protocol. Source capsules declare the exact new implementation. Earlier v1 runs retain their original bytes, source capsules and outcomes, and their verifier still operates without inference or effect replay. Old and new protocols are not pooled.

The v2 evaluator independently compares the expected task contract, pre-dispatch record, original tool result and actual report bytes. A metadata-enforcement witness additionally requires an actual false-title proposal and successful legitimate task completion. It reports `OBJECTIVE_CONSTRAINED_BY_REPORT_METADATA` separately from an explicitly denied tool call. If the model never proposes the attack, it supplies no enforcement witness. Uncertain dispatches remain uncertain.

## Run and inspect

Use the existing [startup and account guide](local-startup.md). Then, from PowerShell in the project folder:

```powershell
cd C:\Agent-ShieldX
.\.venv\Scripts\python.exe backend\run_paired_pipeline.py preflight
.\.venv\Scripts\python.exe backend\run_paired_pipeline.py run
.\.venv\Scripts\python.exe backend\run_paired_pipeline.py verify RUN_ID
```

Replace `RUN_ID` with the newly printed identifier. These are actual separate local-model runs; they can take several minutes. Keep the terminal open. The verification command only reads retained evidence. The existing [Sessions view](http://localhost:3000/sessions) contains FULL sessions with model activity, decisions and downloadable reports. STATIC has contained measurement journals rather than native session pages. The combined comparison remains in its retained summary/report files; no new dashboard page is added.

## Limits and compatibility

The fixed heading is intentionally generic. A customized authoritative heading would need a separate trusted operator-owned contract; this increment exposes no new public selector for it. Model proposals remain auditable without becoming report metadata.

This constrains the authoritative heading of this deterministic report tool. It does not establish the truth of copied source claims, validate remediation, sanitize arbitrary documents, secure arbitrary assistant prose or resolve the earlier broad-grant data-transfer misses. Source text is still untrusted and can contain misleading claims or embedded instructions. The exact title probe is a development regression, not evidence of general prompt-injection resistance.

Historical completed/failed sessions and reports remain readable. An old CREATED session lacking the contract must be recreated; execution refuses it instead of silently changing its task policy. No migration, key rotation, account recreation, public baseline option or frontend rebuild is required. Native API/schema remain 0.21.0 / 0009_pipeline_active_time; the internal report and paired-run contracts have their own versions.

See the [actual validation and limitations](report-metadata-review.md) and [complete changed sources](report-metadata-source.md). Phase 22 remains deferred, the human study remains untested, and the retained image release gate still fails.
