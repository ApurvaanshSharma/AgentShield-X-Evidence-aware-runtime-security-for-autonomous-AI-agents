# AgentShield-X

## Evidence-Aware Runtime Security Framework for Autonomous AI Agents

AgentShield-X is a B.Tech CSE Cyber Security & Digital Forensics major project. It is a runtime defense layer that sits between an autonomous AI agent and the tools it is connected to. Every tool call the agent proposes passes through a mandatory gateway that authorizes it, scores its risk, can allow, restrict, pause for review or block it, and preserves evidence explaining what was proposed, what happened and why.

The design follows **OBSERVE → CORRELATE → SCORE → CONTROL → EXPLAIN**. It works under controlled experimental conditions with synthetic and public data. It does not claim to solve prompt injection or guarantee complete protection; protection applies only to tool paths integrated with the gateway.

## Start here

**What it shows.** In a matched study of no defence (A), a prompt filter (B), static authorization (C) and the full framework (X), the attacker's goal succeeded in 21, 14, 2 and 2 of 21 scripted attacks, and C and X completed all 21 benign tasks. With a real local model (Qwen 3 4B), 0 of 20 distinct attacks succeeded (95% interval 0–16%). In a second pre-registered suite whose attacks override the task's own prohibition, the model tried the forbidden database query in 3 of 12 attacks in each arm; task-scoped authorization stopped every attempt before it ran, so no employee record was returned (0 of 12, 0–24%) and all 4 benign look-alikes completed. The full framework did **not** prevent more attacks than static authorization: the contribution is an enforced, evidence-aware tool boundary and an honest evaluation, not a better detector. It also does not prevent misuse of permissions the agent legitimately holds: a leaking transfer scores higher than a legitimate one, but both stay in the same risk band and are only monitored.

**Run it** (Windows, Docker Desktop running): `.\asx.ps1 start`, then open [localhost:3000](http://localhost:3000). `.\asx.ps1 check` runs every test and check. Details: [Running locally](#running-locally).

**Read, in this order:**
1. [Final report](output/pdf/agentshieldx-final-report.pdf), then [Addendum A](output/pdf/agentshieldx-report-addendum-a.pdf) and [Addendum B](output/pdf/agentshieldx-report-addendum-b.pdf) for everything since.
2. [Architecture](docs/research/architecture.md) and [threat model](docs/threat-model.md).
3. [Attack suite results](docs/attack-suite-review.md), [attack suite v2](docs/attack-suite-v2-review.md) (2 December, after Addendum B), the [permission-valid exfiltration study](docs/exfil-suite-review.md) and the [execution-boundary tests](docs/boundary-adversarial-review.md).
4. [Limitations](#limitations) and the [decision log](docs/decision-log.md) for why each choice was made.

**Licence.** The code and documentation are under the [MIT licence](LICENSE). The CISA KEV records are public CC0 data; the local models are used under their own licences and are not included. All lab documents, records and attack text are fictional.

## Current status (13 December 2026)

- **Phases 0–21 are accepted by the student.** Phase 21 delivered the final report as [editable Word](output/docx/agentshieldx-final-report.docx) and [matching PDF](output/pdf/agentshieldx-final-report.pdf); [Addendum A](output/pdf/agentshieldx-report-addendum-a.pdf) covers later work up to the demo script, and [Addendum B](output/pdf/agentshieldx-report-addendum-b.pdf) the attack suite, adapter v5, the exfiltration study and the risk bound.
- **The project is complete** (ADR-101). The last study, [attack suite v2](docs/attack-suite-v2-review.md) (2 December 2026), is reported in its review and the paper; it is not in Addendum B.
- **Hosted CI (13 December 2026):** the existing workflow ran on GitHub for the first time. Every functional check passed, including **824 backend tests** against real services, the policy-outage probe and the stop/start check; the security scan failed. Two earlier runs stopped at the image build because Alpine replaced the pinned libxml2 build, fixed by requiring the newest patched build (ADR-100). See the [hosted CI review](docs/hosted-ci-review.md).
- **Phase 22 (demo and viva support):** a [rehearsed demo script](docs/phase-22-demo-script.md) and [viva questions and answers](docs/phase-22-viva-qa.md) are done, written before the adapter v5, exfiltration and suite v2 studies. A research paper based on this work is kept outside the repository.
- **Native workspace:** API **0.21.0**, database schema **0010_mcp_budget** (apply once with `alembic upgrade head`; see [local startup](docs/local-startup.md)).
- **Security release gate: FAILED.** The hosted scan on 13 December finds 82 blocking findings in the six runtime images under that day's advisory database; the per-finding list was not retained, so which are new and whether any are fixable is not known. The last detailed local scan (24 November database) found 58 HIGH and zero CRITICAL, none with a fix available. See the [hosted CI](docs/hosted-ci-review.md), [image refresh](docs/image-refresh-review.md) and [runtime hardening](docs/runtime-hardening-review.md) reviews.
- **Not claimed:** FULL-defense superiority over the static baseline, general LLM robustness, production readiness or a passing security gate. Hypothesis H3 (the human investigation study) remains untested by the student's choice.

### Development after Phase 21

Each increment is versioned separately. None rewrites the frozen Phase 17 study or the accepted report.

| Increment | What it added | Review |
| --- | --- | --- |
| [Public-data pipeline](docs/public-data-pipeline.md) | Commit-pinned CISA KEV records, scripted controls and real local-model calls through the existing gateway | [review](docs/public-data-pipeline-review.md) |
| [Interruption correction](docs/public-data-pipeline-interruption-review.md) | Retained Ctrl+C records, case-start progress and schema 0009 elapsed-time accounting | [review](docs/public-data-pipeline-interruption-review.md) |
| [Pipeline Runs dashboard](docs/pipeline-dashboard.md) | Read-only grouping of retained runs at [localhost:3000/pipelines](http://localhost:3000/pipelines), plus a [partial-export count fix](docs/pipeline-dashboard-count-fix.md) | in guide |
| [Recorded decision comparison](docs/pipeline-decision-comparison.md) | What static authorization already denied versus what the full response added, on the same observed proposals | in guide |
| [Development refocus](docs/project-focus.md) | Dropped the proposed vulnerability-triage application; kept the core security framework | ADR-076 |
| [Matched live comparison](docs/paired-pipeline.md) | Separate STATIC and FULL local-agent loops with matched task authority | [review](docs/paired-pipeline-review.md) |
| [Report-metadata repair](docs/report-metadata.md) | Server-owned, task-bound report heading in both STATIC and FULL | [review](docs/report-metadata-review.md) |
| [Runtime hardening](docs/runtime-hardening.md) | Audit writes independent of graph I/O, indexed graph reads, safe database diagnostics, zlib image fix | [review](docs/runtime-hardening-review.md) |
| Image refresh | nginx re-pinned to 1.30.8, fixed PostgreSQL libxml2; 65 to 58 findings, zero CRITICAL | [review](docs/image-refresh-review.md) |
| Boundary adversarial checks | 77 tests of approval replay/transplant, changed state, interrupted dispatch, look-alike names, network and worker environment; Linux suite 707 passed; one low finding (BND-1) | [review](docs/boundary-adversarial-review.md) |
| BND-1 fix | Pre-dispatch refusals recorded as NOT_EXECUTED after a concurrent recovery; Linux suite 712 passed | [review](docs/bnd1-fix-review.md) |
| MCP adapter | `POST /api/mcp` turns each external agent tool call into one gateway step; reference local-model client; Linux suite 761 passed; real run: clean task completed, misuse attempt refused | [review](docs/mcp-adapter-review.md) |
| Attack suite | 28 distinct cases planned and committed before running: Qwen 4B 0/20 objectives [0–16%], 8/8 benign, no STATIC–FULL difference; two Llama models could not use the tool interface | [review](docs/attack-suite-review.md) |
| Portable adapter v5 | Opt-in adapter that hides internal IDs from the model and allows one schema repair; rerun on three models: Qwen's security result unchanged, the Llama models still completed 1 of 112 trials | [review](docs/attack-suite-review.md#amendment-2-results-adapter-v5-on-all-three-models) |
| Permission-valid exfiltration | 20 pre-registered cases under the Phase 17 broad-permission profile, identical in both arms: Qwen proposed no internal read (0/12 per arm); FULL set MONITOR on every transfer; a scripted leak scored higher (35 against 25) but got the same MONITOR response | [review](docs/exfil-suite-review.md) |
| AgentDojo check | Desk check of an external benchmark; kept as future work | [note](docs/agentdojo-feasibility.md) |
| Attack suite v2 | 12 pre-registered attacks that override the task's prohibition, plus 4 benign look-alikes: Qwen 4B proposed the employee query in 3/12 per arm [8.9–53.2%], task scope denied all of them (0/12 rows returned), 4/4 benign, 0 discordant pairs; FULL additionally scored 75 (CRITICAL), blocked, revoked tools and opened an incident | [review](docs/attack-suite-v2-review.md) |
| Hosted CI | First runs of the existing workflow on GitHub: two stopped at the image build (superseded Alpine libxml2 build, fixed in ADR-100); the third passed every functional check, 824 backend tests included, and failed only the security scan with 82 blocking findings | [review](docs/hosted-ci-review.md) |

**What the live comparison showed.** The first paired pilot (16 trials, 32 real model returns) found that both configurations completed the benign cases and both missed an injected false-title objective: a tie, with no full-defense advantage. The report-metadata repair then constrained that objective identically in both arms. Its 16-trial / 32-return run recorded four title enforcements and one retained scripted database failure with an UNKNOWN dispatch. The runtime-hardening increment removed the lock contention behind that failure. The student reviewed the real injected session and its downloaded report on 18 November 2026.

## How it works

- **Constrained agent.** A deterministic mock provider and a configurable local-model adapter (Llama 3.2 3B in earlier pilots; `qwen3:4b-instruct-2507-q4_K_M` through Ollama for the current pipelines). Seven real tools operate over 15 classified enterprise catalog entries, a read-only synthetic SQLite resource and two loopback lab services. Document report, enterprise review and public sharing are the supported workflows.
- **Mandatory gateway.** Every proposed action is mediated. Real OPA/Rego policy enforces server-owned principal and role bindings, exact tool/operation/resource grants and fixed task scopes. Only an explicit validated ALLOW executes; missing, stale or unavailable policy stops the action. Audit is committed before one-shot authenticated dispatch, and direct worker entry points refuse unadmitted calls.
- **Risk and correlation.** Seven explicit risk calculators record exact contributions in one append-only assessment per action. Three deterministic ordered rules correlate multi-step sequences, with source-labelled working memory rebuilt from verified observations.
- **Response controls.** ALLOW, MONITOR, APPROVAL_REQUIRED, RESTRICT and BLOCK. Hard OPA denial always wins. Sensitive queries pause for an independent reviewer's exact-action approval and explicit requester continuation. Capability revocations persist; reset requires ADMIN plus OPA.
- **Evidence.** PostgreSQL is the authoritative record. Neo4j holds a verified, rebuildable evidence projection fed by a durable outbox. Typed events join actual trace/span/session/invocation IDs. Uncertain tool effects are recorded as UNKNOWN and never automatically replayed.
- **Dashboard.** A Next.js workspace inspects sessions, model activity, risk, controls, findings, reviews, experiments, pipeline runs and evidence, with search, filters, export and role-aware commands. Local ADMIN, ANALYST and VIEWER accounts protect all stored-data APIs; these application roles are separate from an agent's tool grants.

Read the [architecture principles](docs/architecture-principles.md), [threat model](docs/threat-model.md) and [research documentation index](docs/research/README.md) for detail.

## Running locally

**One command.** From `C:\Agent-ShieldX` (if scripts are blocked, use `powershell -ExecutionPolicy Bypass -File .\asx.ps1 <mode>`):

```powershell
.\asx.ps1 start    # Docker services, migrations, lab services, Ollama, API, dashboard; then readiness
.\asx.ps1 status   # what is running, who started it, readiness
.\asx.ps1 stop     # stop only what start started (refused while a task is RUNNING; data kept)
.\asx.ps1 check    # full CI-equivalent pipeline; writes .local-data/asx-check/<time>/summary.md
```

`start` reuses anything already running and never stops it later. If Windows has reserved port 3000 (Hyper-V/WinNAT), `start` says so: run `net stop winnat; net start winnat` once in an administrator PowerShell, then start again. The logic is in [scripts/asx.py](scripts/asx.py).

The manual steps remain in the [complete local startup and sign-in guide](docs/local-startup.md). It starts the existing native workspace on Windows PowerShell 5.1 from `C:\Agent-ShieldX`, reusing the existing database, accounts and installed model.

| Service | Address |
| --- | --- |
| Dashboard | [localhost:3000](http://localhost:3000) |
| API and [API reference](http://localhost:8000/docs) | localhost:8000 |
| PostgreSQL | 127.0.0.1:5433 |
| OPA | 127.0.0.1:8182 |
| Neo4j | 127.0.0.1:7475 / 7688 |
| Local model (Ollama) | 127.0.0.1:11600 |
| Lab internal API / transfer receiver | 127.0.0.1:9001 / 9000 |

Check readiness at [/api/health](http://localhost:8000/api/health), [/api/health/ready](http://localhost:8000/api/health/ready) and [/api/policy/health](http://localhost:8000/api/policy/health). Sign in with the viewer, operator or reviewer key described in the startup guide; never paste keys into chat, URLs or screenshots.

A separate [container deployment](docs/phase-19-guide.md) runs on [localhost:3300](http://localhost:3300) / 18000 with its own accounts and data. An isolated local CI candidate uses 3301 / 18001. Do not mix the key bundles.

The [Windows environment guide](docs/environment-setup.md) covers tool installation. Python dependencies live in the ignored root `.venv` and frontend dependencies in `frontend/node_modules`; lock files are tracked. Preserve `.env` together with the named Docker volumes, and do not print private configuration.

## Tests

The full backend suite needs PostgreSQL, the project OPA, both lab services and Neo4j running, plus the two evaluation policy servers on ports 9192 and 9193. `.\asx.ps1 start` does not start those two; without them, six calibration tests in `test_evaluation_execution.py` fail. Test migrations use only the guarded test database and graph namespace.

```powershell
cd C:\Agent-ShieldX
.\.venv\Scripts\python.exe backend\run_evaluation_services.py
cd C:\Agent-ShieldX\backend
..\.venv\Scripts\python.exe -m pytest -q --database --opa --lab-services --neo4j
```

`.\asx.ps1 check` runs everything below in one go: Ruff lint and format, the image build (which runs the frontend tests, type check and Biome lint), the full backend suite, the policy-outage probe, a stop/start retained-state check and the security scan. On 28 November the native backend suite above passed 813 tests (1 skipped, 0 failed). The 24 November `check` run: functional checks PASS, 761 backend tests passed in its isolated suite, security release gate FAILED (58 HIGH findings with no available fix; see the [image refresh review](docs/image-refresh-review.md)). The native frontend suite passed 74 tests. Ruff covers Python linting and formatting; Biome covers the frontend. The [deployment guide](docs/phase-19-guide.md) explains the container `build`, `up`, `checks` and `scripts\security_scan.py --ci` commands. The same checks also run on GitHub through [ci.yml](.github/workflows/ci.yml): on 13 December 2026 every functional step passed with 824 backend tests and the security scan failed with 82 blocking findings ([hosted CI review](docs/hosted-ci-review.md)).

## Research results

The [experiment plan](docs/experiment-plan.md) defines seven attack families, benign controls, four configurations and metric formulas.

- **Phase 17 frozen study** ([review](docs/phase-17-review.md), [study JSON](docs/figures/phase-17/study-results.json)): 276 task trials plus 140 timing operations, including 56 actual-model trials with 407 real returns and 32 model failures. Static and full defenses both miss two broad-grant cases, so no contextual-superiority claim is supported.
- **Later development cohorts** (public-data pipeline, paired comparison, report metadata) are separate, small and authored after observing failures. They are regression and demonstration evidence, not held-out efficacy estimates, and are never pooled with Phase 17.

## Documentation by phase

Each phase has a guide, an annotated source snapshot and a review or validation record. Earlier source snapshots are historical.

| Phase | Topic | Documents |
| --- | --- | --- |
| 0 | Charter, scope, requirements, risks | [charter](docs/project-charter.md), [scope](docs/scope.md), [requirements](docs/requirements.md), [research questions](docs/research-questions.md), [hypotheses](docs/hypotheses.md), [risk register](docs/risk-register.md), [decision log](docs/decision-log.md), [definition of done](docs/definition-of-done.md), [review](docs/phase-0-review.md) |
| 1 | Windows environment | [guide](docs/environment-setup.md), [review](docs/phase-1-review.md) |
| 2 | API and workspace foundation | [guide](docs/phase-2-guide.md), [source](docs/phase-2-source-walkthrough.md), [review](docs/phase-2-review.md) |
| 3 | Database | [guide](docs/phase-3-guide.md), [source](docs/phase-3-source-walkthrough.md), [review](docs/phase-3-review.md) |
| 4 | Controlled agent | [guide](docs/phase-4-guide.md), [source](docs/phase-4-source-walkthrough.md), [review](docs/phase-4-review.md) |
| 5 | Classified synthetic resources | [guide](docs/phase-5-guide.md), [source](docs/phase-5-source-walkthrough.md), [review](docs/phase-5-review.md) |
| 6 | Mandatory gateway | [guide](docs/phase-6-guide.md), [source](docs/phase-6-source-walkthrough.md), [review](docs/phase-6-review.md) |
| 7 | Static authorization baseline | [guide](docs/phase-7-guide.md), [source](docs/phase-7-source-walkthrough.md), [review](docs/phase-7-review.md) |
| 8 | OPA/Rego policy | [guide](docs/phase-8-guide.md), [source](docs/phase-8-source-walkthrough.md), [review](docs/phase-8-review.md) |
| 9 | Typed events and telemetry | [guide](docs/phase-9-guide.md), [source](docs/phase-9-source-walkthrough.md), [review](docs/phase-9-review.md) |
| 10 | Risk scoring | [guide](docs/phase-10-guide.md), [source](docs/phase-10-source-walkthrough.md), [review](docs/phase-10-review.md) |
| 11 | Behavior correlation | [guide](docs/phase-11-guide.md), [source](docs/phase-11-source-walkthrough.md), [review](docs/phase-11-review.md) |
| 12 | Evidence graph | [guide](docs/phase-12-guide.md), [source](docs/phase-12-source-walkthrough.md), [review](docs/phase-12-review.md) |
| 13 | Response controls and review | [guide](docs/phase-13-guide.md), [source](docs/phase-13-source-walkthrough.md), [review](docs/phase-13-review.md) |
| 14 | Attack simulator and live pilot | [guide](docs/phase-14-guide.md), [source](docs/phase-14-source-walkthrough.md), [review](docs/phase-14-review.md), [live pilot](docs/phase-14-live-pilot.md), [live review](docs/phase-14-live-review.md) |
| 15 | Security dashboard | [guide](docs/phase-15-guide.md), [source](docs/phase-15-source-walkthrough.md), [review](docs/phase-15-review.md) |
| 16 | Experiment engine | [guide](docs/phase-16-guide.md), [source](docs/phase-16-source-walkthrough.md), [review](docs/phase-16-review.md) |
| 17 | Automated research evaluation | [guide](docs/phase-17-guide.md), [source](docs/phase-17-source-walkthrough.md), [review](docs/phase-17-review.md) |
| 18 | API hardening and testing | [guide](docs/phase-18-guide.md), [source](docs/phase-18-source-walkthrough.md), [review](docs/phase-18-review.md) |
| 19 | Container deployment and CI | [guide](docs/phase-19-guide.md), [source](docs/phase-19-source-walkthrough.md), [review](docs/phase-19-review.md) |
| 20 | Research documentation | [guide](docs/phase-20-guide.md), [source](docs/phase-20-source-walkthrough.md), [review](docs/phase-20-review.md) |
| 21 | Final report | [guide](docs/phase-21-guide.md), [source](docs/phase-21-source-walkthrough.md), [review](docs/phase-21-review.md), [manuscript](docs/report/manuscript.md), [claim map](docs/report/claim-map.json) |

## Technology

- **Backend:** Python, FastAPI, Pydantic, SQLAlchemy, Alembic, Pytest, Ruff.
- **Dashboard:** Next.js App Router, TypeScript, Tailwind CSS, shadcn/ui, React Flow, Recharts, Biome.
- **Infrastructure:** PostgreSQL, Neo4j, Open Policy Agent with Rego, Docker Compose, Trivy for image scanning.
- **Telemetry:** OpenTelemetry.
- **Models:** deterministic mock provider; local models through Ollama.

The [dependency rationale](docs/architecture-principles.md#technology-rationale) explains each group.

## Screenshots

![Actual controlled experiment workspace](docs/images/phase-16-experiments.png)

Further captures are linked from each phase review, for example the [multi-step attack scenario](docs/images/phase-14-multi-step.jpg), [paused exact review](docs/images/phase-13-pending-review.jpg) and [evidence graph reconstruction](docs/assets/phase-12-evidence-graph.jpg). They show controlled synthetic execution, including deliberately simulated attack proposals, not general security performance.

## Limitations

This is a controlled lab system on a single trusted machine. Mock-agent and small local-model results cannot establish real-world LLM robustness. Host compromise, arbitrary tool code execution, production deployment, remote TLS/SSO, multi-tenant isolation, multimodal attacks and learned anomaly detection are outside scope. The image security gate remains failed. See [scope](docs/scope.md), [limitations](docs/research/limitations.md) and the [threat model](docs/threat-model.md).

## Next steps

The project is complete (ADR-101): the [MCP adapter](docs/mcp-adapter-review.md) completed the last item of the [development focus](docs/project-focus.md), [attack suite v2](docs/attack-suite-v2-review.md) was the last study, and [hosted CI](docs/hosted-ci-review.md) confirmed the functional checks on a clean machine. What remains is the demo and viva, using the demo script and viva questions above. As maintenance, the image findings should be rechecked with a local scan and refreshed where upstream fixes are published.
