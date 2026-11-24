# Pinned image refresh: actual review

Done on 24 November 2026, directly after the [runtime hardening](runtime-hardening-review.md) closeout. This increment changes only two container images. It adds no application code, agent behaviour, adapter, dashboard page or research trial. The [validation record](artifacts/image-refresh-v1.json) holds the exact pins, image IDs, advisory database metadata and every remaining finding. Phase 22 remains deferred.

## What changed

- **nginx (ingress and frontend proxy).** The pin in `infra/deployment/images.json` and both `infra/deployment/compose.yaml` services moves from `sha256:e2355aa9…` to the current `nginx:stable-alpine-slim` index `sha256:8e907ab5…`. The image's `nginx` package goes from 1.30.6-r1 to 1.30.8-r1, beyond the 1.30.7-r0 fix. Alpine stays 3.24.4. The nginx configuration files are unchanged.
- **PostgreSQL.** The current upstream `postgres:18-alpine` tag still ships `libxml2 2.13.9-r2`, so re-pinning would not fix anything. The base pin stays the same, and `infra/deployment/postgres.Dockerfile` now installs `libxml2=2.13.9-r3` explicitly, the same way the API image selects fixed zlib. PostgreSQL stays at 18.7, so the existing data volume is compatible.

No scanner ignore, severity change, target change or `ignore-unfixed` setting was added.

## Actual checks

| Check | Result |
| --- | --- |
| Deployment unit tests | 29 passed, 1 Windows symlink skip |
| CI candidate build and start (3301/18001) | both succeeded |
| Candidate verify | verified: 2 tasks, anonymous 401, viewer 403, bad Host 400, records retained, zero model inference, zero research trials |
| Policy outage probe | `POLICY_UNAVAILABLE`, zero tool dispatches, zero retries |
| Source scan | zero findings across 628 public files |

The full Linux suite was not rerun for this increment, because no application code changed. The last full run is the 631-pass run in the runtime hardening review.

## Image scan result: the gate still fails

Both scans used exactly the same advisory databases (vulnerability database updated 2026-11-24T01:05Z; Java database updated 2026-11-24T00:59Z), so the difference comes only from the image changes.

| Image | Before | After |
| --- | --- | --- |
| api | 53 HIGH | 53 HIGH |
| frontend | 0 | 0 |
| postgres | 1 HIGH | **0** |
| opa | 1 HIGH | 1 HIGH |
| neo4j | 4 HIGH | 4 HIGH |
| nginx | 4 CRITICAL, 2 HIGH | **0** |
| **Total** | **65** | **58 (all HIGH)** |

Removed: nginx CVE-2026-113425, CVE-2026-118899, CVE-2026-121810, CVE-2026-123007, CVE-2026-123633 and CVE-2026-123634, and libxml2 CVE-2026-86144. Added: none.

The security release gate remains **FAILED** with 58 HIGH findings. None of them can be fixed in this project's images today:

- **api (53).** Debian 13 base packages (util-linux family, OpenSSL, SQLite, ncurses, systemd libraries, perl-base, libacl1). None has a fixed Debian package published yet.
- **neo4j (4).** Jackson `jackson-core` and `jackson-databind` 2.22.2 bundled inside the vendor image. They are fixed in 2.22.3, which needs a Neo4j release that ships it.
- **opa (1).** `golang.org/x/net` v0.60.0 compiled into the OPA binary. It is fixed in 0.62.0, which needs an OPA release built with it.

These are scanner findings, not demonstrated exploitation. They should be rechecked when Debian, Neo4j or OPA publish fixes.

## What this does not establish

It does not show that the remaining findings are unexploitable, it does not make the deployment production-ready, and it does not change any study, report or retained run. The human study remains untested.
