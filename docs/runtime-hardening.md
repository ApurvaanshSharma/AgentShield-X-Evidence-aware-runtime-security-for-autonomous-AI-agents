# Audit independence and container hardening

This increment improves the existing runtime boundary after the student reviewed the real-model report demonstration. It introduces no new agent application, tool adapter, public API selector or dashboard page. Phase 22 remains deferred.

## The audit-write failure

The retained comparison run e5ecac9b-a606-4169-a451-7450cb1d7249 contains an incomplete scripted clean task and an UNKNOWN dispatch. Its original PostgreSQL log records a statement timeout at 16:39:41 UTC on 18 November 2026 while acquiring the shared graph-generation advisory lock. The source code held that same lock exclusively throughout graph projection, including external Neo4j work.

A regression using independent real PostgreSQL transactions reproduced the mechanism: pause the derived graph write, attempt a new authoritative audit write and observe the database-enforced timeout. This establishes an actual locking defect. The original log does not identify the historical lock holder, so the regression does not prove which exact process held it during that earlier failure.

The projector now shares the generation lock with event writers and uses a separate exclusive lock for graph I/O. Graph readers share that separate lock, preserving their comparison against a stable projection. Generation changes still exclude writers/readers/projectors; concurrent projectors do not process the same batch. A slow graph projection or graph read does not exclude ordinary audit writers from their shared generation lock.

The required outbox row still commits atomically with its authoritative event. PostgreSQL audit failure still prevents execution; backlog admission still applies. This repair does not bypass audit, relax the five-second database statement timeout, extend model/task budgets or automatically replay tools. Retrying an idempotent derived graph projection after a missing acknowledgement remains distinct from replaying an uncertain tool effect.

The new concurrency regression also checks that graph reads exclude projection mutation, rebuild is refused during projection, and each concurrently created session retains its required PENDING outbox row. Existing real-Neo4j tests check interrupted acknowledgement, idempotent re-projection, integrity failures, generation rebuild and evidence availability during outage.

## Scoped graph reads

The existing read query filtered by namespace, owner, generation and session, but only the unique event-key index existed. An actual EXPLAIN plan used `NodeByLabelScan`. Bootstrap now creates node/relationship range indexes on those four scope fields and waits for them within a bounded setup operation. The checked native query now uses `NodeIndexSeek`.

Only schema indexes are added. Namespace ownership, evidence identities, node/edge content and graph generations retain their existing rules. This query-plan check is not a new end-to-end latency benchmark; the frozen study's measurements are unchanged. Integrity validation remains mandatory and active sessions can leave projection work pending for a later pass.

Database diagnostics now log fixed error categories such as QUERY_CANCELLED or LOCK_NOT_AVAILABLE. They continue returning the same generic public error. SQL text, query parameters, private task data and raw driver messages are excluded from these diagnostics.

The deployment's policy-outage verifier now rejects the current `TOOL_EXECUTION_STARTED` event as well as successful and legacy dispatch events. Previously, its set omitted the current start event. The regression supplies a retained 503 response together with each dispatch witness and requires rejection without replay. A failed tool after dispatch is not a zero-dispatch outage result.

The real graph recovery test also now requires the exact injected `GRAPH_ACK_INTERRUPTED` error and nonempty, committed Neo4j evidence before re-projection. It no longer accepts an unrelated connection failure as the intended commit-before-ack fault. Its bounded readiness retries cover only idempotent derived graph operations, matching the existing asynchronous worker contract; sessions and tool effects are not rerun. The incomplete-report integration check explicitly selects the already-supported 60-second task budget so its content assertion is not a test of the default 30-second limit. Production budget limits, deadline regressions and experiment fixture budgets are unchanged.

## Image findings

The fresh baseline scan reproduced 53 HIGH findings and zero CRITICAL findings. The API already used a digest-pinned slim Python/Trixie base. The original base-image tags still resolve to the pinned vendor digests, so changing a tag to the same release would not patch it.

The derived API image explicitly installs Debian's fixed `zlib1g` version `1:1.3.dfsg+really1.3.1-1+deb13u1` for CVE-2026-85091. The package manager checks the repository's signed metadata; the selected package version is fixed in the Dockerfile. If that exact version becomes unavailable, the build fails and requires review of a replacement. Dependency wheel hashes and the pinned base remain enforced.

No scanner ignore, severity reduction, target exclusion or `ignore-unfixed` setting is added. The existing OPA release remains the vendor's published latest at the time checked, while its flagged x/net version remains in that image. Neo4j's top-level Jackson jars are already 2.22.3; the four retained Jackson findings refer specifically to the bundled `parquet-jackson-1.18.1.jar`, whose scanner-visible embedded dependencies are 2.22.2. The vendor changelog's fix statement alone is insufficient evidence to suppress those findings. No library is removed or replaced with an unverified jar.

The [actual review and validation](runtime-hardening-review.md) records the final candidate scan. It does not convert a passing functional check into security-release approval. The pre-existing port-3300 appliance and its old image evidence remain separate from this isolated candidate.

## Reproduce the checks

Use [the existing native startup guide](local-startup.md) for services/accounts. The focused regressions use only the explicitly guarded test database and graph namespace:

```powershell
cd C:\Agent-ShieldX\backend
..\.venv\Scripts\python.exe -m pytest tests/test_database_diagnostics.py tests/test_projection_concurrency.py tests/test_provenance_execution.py tests/test_provenance_unit.py -q --database --opa --lab-services --neo4j
```

The separate local CI deployment follows the existing [deployment guide](phase-19-guide.md), using `scripts\deploy.py --ci build`, `--ci up`, `--ci checks` and `scripts\security_scan.py --ci`. These commands retain owned volumes and use different ports/accounts from the native workspace. They are local execution of the checks, not a hosted GitHub CI run. A findings exit code from the scanner is a failed security gate, not a broken functional deployment and not permission to ignore the findings.

See the [complete changed source supplement](runtime-hardening-source.md). Old source books, accepted reports, study results, model returns, failed runs, accounts and keys remain retained.

## Primary references checked

- [PostgreSQL locking documentation](https://www.postgresql.org/docs/current/explicit-locking.html#ADVISORY-LOCKS) explains shared/exclusive advisory locks and transaction scope.
- [Debian's CVE-2026-85091 tracker](https://security-tracker.debian.org/tracker/CVE-2026-85091) identifies the fixed Trixie security-package version.
- [Official Python image definition](https://github.com/docker-library/python/blob/master/3.14/slim-trixie/Dockerfile) describes the upstream base; actual image digests are recorded separately.
- [OPA release history](https://github.com/open-policy-agent/opa/releases) and [Neo4j's 5.26 changelog](https://github.com/neo4j/neo4j/wiki/Neo4j-5.26-changelog) supply vendor release context. Actual scanned package contents remain the evidence for retained findings.
