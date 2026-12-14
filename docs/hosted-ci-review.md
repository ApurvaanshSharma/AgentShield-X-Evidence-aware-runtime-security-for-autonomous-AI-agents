# Hosted CI: first runs

Done on 13 December 2026, after the student approved hosted CI and published the repository. This is the first time the existing workflow ([ci.yml](../.github/workflows/ci.yml), unchanged since Phase 19) ran on GitHub's machines rather than as a local CI candidate. The [record](artifacts/hosted-ci-v1.json) holds every run, step and number below. GitHub Actions is limited to GitHub-made actions.

## Runs

| Run | Commit | Result | Where it stopped |
| --- | --- | --- | --- |
| 49143877956 (previous private repository) | `e9b6d43`, same tree as `070d09e` | failure | image build: `libxml2=2.13.9-r3` no longer published |
| 49144674114 | `f76a500` | failure | image build: same cause |
| 49150859237 | `fc521e8` | failure | security scan only |

The first two runs found a real reproducibility fault, not a test failure. The PostgreSQL image required exactly `libxml2 2.13.9-r3`; Alpine published r4 and r5 on 26 November 2026 with twelve further libxml2 fixes and keeps only the newest build, so the exact pin could no longer be installed. [ADR-100](decision-log.md#adr-100-require-the-newest-patched-libxml2-build-instead-of-an-exact-alpine-pin) changed it to require at least `2.13.9-r5`, which still carries the CVE-2026-86144 fix and can never select an older build. Both failed runs are kept.

## Run 49150859237

| Step | Result |
| --- | --- |
| Checkout without retained credentials, Compose validation without secrets | passed |
| Image build with source and frontend checks | passed (Ruff lint and format, Biome on 61 files) |
| Isolated stack start and readiness | passed, all services healthy |
| Backend tests with real disposable services | **824 passed**, 0 failed, 8 min 24 s |
| Reports, receipts and policy outage | passed: 2 tasks, anonymous 401, viewer 403, foreign host 400, records retained; outage `POLICY_UNAVAILABLE` with 0 dispatches and 0 retries |
| Retained state through stop and start | passed, two exact reports |
| Security scan | **failed: 82 blocking findings** in 6 runtime images, 683 source files |

## What this shows

Every functional check of the contained deployment passes on a clean hosted machine, independently of the student's computer. The security release gate still fails. On 24 November it failed with 58 HIGH findings; on 13 December it fails with 82 under a newer advisory database. The two counts come from different databases, so they are not a same-database comparison, and the workflow keeps the per-finding list only on the disposable runner. Which findings are new, and whether any now have a fix, is therefore unknown and is not claimed. No scanner ignore, severity change or target change was added.

The gate is reported as failed, as before. Rechecking the findings with a local scan, and refreshing any image whose findings have a published fix, is left as future maintenance.
