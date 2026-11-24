# Audit independence and container hardening: actual review

Work began on 18 November 2026 and the final checks closed on 24 November 2026. This increment repairs the runtime boundary measured by the earlier report-metadata run. It adds no agent application, adapter, dashboard page or research trial. Read the [behavior guide](runtime-hardening.md), the [complete changed sources](runtime-hardening-source.md) and the [validation record](artifacts/runtime-hardening-v1.json). Phase 22 remains deferred.

## What changed

- **Audit writes no longer wait for graph I/O.** The graph projector now takes the generation lock in shared mode, like ordinary audit writers, and uses a separate exclusive lock for Neo4j work. This removes the locking mechanism behind the retained `DATABASE_UNAVAILABLE` failure in session bdd55df5-bc44-4517-9196-76f9cce93ec3. A new regression using independent real PostgreSQL transactions failed against the previous code and passes now.
- **Scoped graph reads use indexes.** Neo4j's node read plan changed from `NodeByLabelScan` to `NodeIndexSeek` after four range indexes were added on the existing scope fields. Only schema indexes were added.
- **Database diagnostics name the failure category.** Logs record fixed categories such as `QUERY_CANCELLED` or `LOCK_NOT_AVAILABLE`, never SQL text, parameters or driver messages. Public errors are unchanged.
- **The API image installs fixed zlib.** `zlib1g 1:1.3.dfsg+really1.3.1-1+deb13u1` addresses CVE-2026-85091. No scanner ignore or severity change was added.
- **The outage verifier recognizes the current dispatch event.** `TOOL_EXECUTION_STARTED` is now treated as a dispatch witness, so a failed tool after dispatch cannot count as a zero-dispatch outage.

The original exact lock holder during the 18 November failure was not recorded. The regression reproduces the mechanism; it does not prove which process held the lock at that moment.

## Actual checks

| Check | Result |
| --- | --- |
| Full Linux suite on the isolated CI candidate (owned PostgreSQL, OPA, lab services and test graph) | **631 passed** in 709.64 s |
| Native focused regressions | 20 passed in 105.05 s |
| Deployment unit tests | 29 passed, 1 Windows symlink skip |
| Ruff check and format | passed, 235 files |
| Fresh candidate functional check (24 Nov) | PASS: document report and public share both COMPLETED; public share receipt verified |
| Fresh policy outage (24 Nov) | 503 `POLICY_UNAVAILABLE`, zero tool dispatches, session left CREATED |
| Published host checks | anonymous 401, viewer 403, bad Host 400, no redirect or retry |
| Fresh native clean pair fd2a32cb-b374-4108-976b-9cae1197b1b7 | both scripted CLEAN trials completed, zero model calls, zero UNKNOWN |
| Preservation | 1,143 earlier file hashes unchanged; all five paired packages verify with zero re-executed actions |

Earlier failed attempts are retained, not relabelled. The first full Linux pass recorded 624 passed, 3 failed and 1 setup error. An intermediate targeted rerun recorded 36 passed and 1 graph failure. That failure led to the stricter graph test, which now requires the exact injected `GRAPH_ACK_INTERRUPTED` fault and committed graph evidence before re-projection. Its bounded retries cover only idempotent graph operations, never sessions or tools.

## Image scan result: the gate still fails

The final scan of the six runtime images found **65 HIGH/CRITICAL findings (61 HIGH, 4 CRITICAL)** and zero source findings across 625 public files. The security release gate remains **FAILED**.

That number is not comparable with the earlier 53 by itself. The baseline used the 18 November advisory database; the final scan used the 24 November database. To attribute the change fairly, the unchanged Phase 19 API image was rescanned with exactly the same final database bytes:

- Unchanged API image under the final database: 54 findings.
- Hardened API candidate under the same database: 53 findings.
- Removed: `zlib1g` CVE-2026-85091. Added by this change: none.

The remaining 12 findings appeared because new advisories were published after the baseline, not because of this change:

| Image | Findings | Fixed version available? |
| --- | --- | --- |
| api | OpenSSL CVE-2026-107494 and CVE-2026-124709 across `libssl3t64`, `openssl`, `openssl-provider-legacy` (6 HIGH) | No fix published yet |
| nginx (ingress) | 4 CRITICAL, 2 HIGH in `nginx 1.30.6-r1` | Yes, `1.30.7-r0` |
| postgres | `libxml2` CVE-2026-86144 (1 HIGH) | Yes, `2.13.9-r3` |

The previously retained OPA (`x/net`) and Neo4j (`parquet-jackson`) findings are unchanged. All 53 remaining API findings currently have no fixed Debian package. The nginx and postgres fixes are available and are the obvious next remediation, but they are not part of this increment.

## Closeout helper issues

Two helper problems occurred during the 24 November closeout and are recorded in the validation artifact:

1. The first scan attempt stopped when Trivy's Java advisory download exceeded the existing 20-minute command limit. The database was then fetched on its own with the same pinned scanner image and cache.
2. The second attempt completed the scan, but its equality check also hashed Trivy's layer cache (`fanal.db`), which legitimately changes when a new image is analysed. The check now covers only the two advisory databases, `db/trivy.db` and `java-db/trivy-java.db`.

Neither change touched the scanner configuration, severities, targets or findings.

## What this does not establish

This is availability and supply-chain hardening, not an efficacy result. It makes no new model call, adds no research trial and does not change policy, grants, risk scoring or budgets. The earlier retained failure stays FAILED / RUN_INTERRUPTED / UNKNOWN and was not replayed. The checks ran on an isolated local CI deployment, not hosted CI. The port-3300 appliance keeps its old images and data. FULL-defense superiority, the human investigation study and Phase 22 remain unestablished, untested and deferred respectively.
