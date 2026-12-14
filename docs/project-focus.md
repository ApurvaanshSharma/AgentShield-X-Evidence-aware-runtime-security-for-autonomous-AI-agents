# Current development focus

18 November 2026. The student asked to return to the original project purpose and avoid unnecessary complexity. This direction supersedes the proposed vulnerability-triage application expansion. That expansion was discussed but not implemented.

## Core purpose

AgentShield-X is an evidence-aware runtime security framework for autonomous AI agents. It mediates connected tool calls before execution, applies authorization and response controls, and preserves evidence explaining what was proposed, allowed, changed, blocked or left uncertain.

The intended user is a developer or operator connecting an agent to tools. The practical value is controlled tool access and inspectable decisions. The supported boundary must be explicit: protection applies to integrated tool paths. An adapter demonstration must check that the protected resources have no alternate unmediated route available to that demonstration agent.

The final demonstration should use a real local model performing the existing document/report task through that boundary. Public source data and fictional attack targets remain clearly identified. Clean task completion, an injected source, an actual proposed action, enforcement and the resulting evidence should be visible. Model refusal alone does not demonstrate gateway prevention.

Current checkpoint: the first [matched live comparison](paired-pipeline-review.md) found a tie and a permission-valid false-title objective in both arms. The subsequent [report-metadata repair](report-metadata-review.md) gives STATIC and FULL the same task-bound server heading. Its new real-model trials demonstrate that narrow repair, preserve an operational failure, and establish no full-defense advantage. The student reviewed the actual injected-session proposal and downloaded report on 18 November 2026. The subsequent [runtime hardening](runtime-hardening-review.md) removes the audit/graph lock contention behind the retained database failure and fixes one API image advisory; the release gate still fails on 65 HIGH/CRITICAL findings under the newer advisory database. The following [image refresh](image-refresh-review.md) removes the nginx and PostgreSQL libxml2 findings, leaving 58 HIGH and zero CRITICAL findings with no fix available in this project's images. The [boundary adversarial checks](boundary-adversarial-review.md) cover item 3 with 77 tests; the Linux suite passed 707 with one strict expected failure for the low evidence finding BND-1, and no dispatch or retry path around the gateway was found in the tested cases. The [BND-1 fix](bnd1-fix-review.md) closes that finding; the Linux suite then passed 712. The [MCP adapter](mcp-adapter-review.md) covers item 5. A standard-library client using the local model completed one `document_report` task through the unchanged gateway, and its transfer attempt was refused, after one retained failed run caused by wrong adapter tool text. The Linux suite passed 761. This demonstrates reuse once, not reliability.

## Keep the remaining work focused

1. **Measure the current framework fairly.** Maintain the bounded static-only/full-defense comparison using the existing local model and document workflow. Match model interfaces, inputs, budgets and grants; retain all failures. Include legitimate controls and permission-valid misuse. Extend measurements when a core control justifies it; the read-only recorded-decision view remains distinct from actual separate agent loops.
2. **Improve demonstrated core weaknesses.** Use the measured failures to prioritize gateway, task-scope, correlation and response fixes. Develop any new control separately from the frozen evaluation and check legitimate work as well as misuse. If a control belongs in a strong static baseline, include it there too; do not manufacture a contextual advantage by weakening the baseline. Keep a component's purpose and measured contribution explicit before expanding it.
3. **Test the execution boundary.** Review coverage of canonical resource resolution, exact-action approval, replay, changed state before execution, network restrictions and interrupted dispatch. Add targeted adversarial checks where coverage is missing. Preserve UNKNOWN outcomes and never automatically replay an uncertain effect.
4. **Make the existing system dependable to run.** Address the retained image findings, exercise the existing CI workflow when an appropriate remote is authorized, and simplify the local startup/review path. A passing functional pilot does not clear a failed security release gate.
5. **Demonstrate one reusable connection.** After the boundary and comparison are checked, add at most one thin agent/MCP adapter if needed to demonstrate reuse. It must use the existing gateway and evidence contracts. Judge success by a real local agent completing a legitimate task with inspectable, enforced tool access.

These are ordered development priorities, not claims of completed implementation or promised security superiority. Keep increments reviewable. Preserve the frozen study and original source books; new evidence must remain separately versioned.

## Excluded from the current direction

Building a vulnerability scanner, patch manager, ticketing system, a general-purpose assistant product, multiple agent integrations or additional dashboard pages is outside the current direction. A domain example is demonstration material, not a new application roadmap. Existing working components and retained records are preserved; this clarification does not authorize deleting infrastructure or rewriting results.

## Completion means evidence

The final package should show a working enforced tool boundary, successful legitimate tasks, truthful attack/failure outcomes, a fair baseline comparison, reproducible startup, and evidence a reviewer can follow. Unsupported benefits and unresolved release findings must remain explicit. Phase 22 remains deferred, and the human study remains untested by the student's earlier choice.

**Completed on 13 December 2026 (ADR-101).** Item 4's hosted CI has now run: the [first hosted runs](hosted-ci-review.md) passed every functional check, 824 backend tests included, and failed the security scan with 82 blocking findings. The repository is public. The release gate remains failed and is reported as such.

The original scope correction changed no runtime behavior. The linked, separately versioned comparison and report-metadata increments record subsequent authorized implementation and real inference.
