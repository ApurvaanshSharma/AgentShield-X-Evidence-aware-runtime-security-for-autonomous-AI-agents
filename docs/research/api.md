# API documentation and access contract

Captured 17 November 2026 from the running local deployment: API 0.18.0, OpenAPI 3.1.0, **57 paths, 59 operations and 43 schemas**. [Unmodified generated schema](../artifacts/phase-20-openapi.json), [complete access/handler inventory](../artifacts/phase-20-api-inventory.json). The generated operation inventory appears below. API phase remains 19; Phase 20 documents it without changing runtime behavior.

## Read this before using the schema

OpenAPI describes HTTP operations and data shapes; its security declarations are a distinct part of that description. [OpenAPI 3.1.0 specification](https://spec.openapis.org/oas/v3.1.0.html). This application's generated document currently has **no security schemes declared**. Authentication is enforced by middleware and service dependencies. The absence of a generated Bearer requirement must not be interpreted as public data access. The companion inventory supplies the minimum HTTP boundary; it cannot fully express ownership, exact-action, policy or state checks. Swagger's generated UI is not a complete authenticated operator workflow.

The new deployment base is `http://127.0.0.1:18000`. The preserved native workspace uses port 8000 with its own account bundle. Only literal local Host values are accepted. The browser sends authenticated data only to its configured loopback API port. Never place an access key in a URL, query, report, screenshot, log or committed example.

## Identity and authorization

Protected requests use exactly one `Authorization: Bearer <local-key>` header. The placeholder is documentation, not a usable credential. Keys remain private; the normal workspace keeps a confirmed key in memory and clears it on reload/sign-out. Surrounding paste whitespace is trimmed at sign-in; the key still must be 64 lowercase hexadecimal characters. [Authentication implementation](../../backend/app/authentication/local.py), [HTTP boundary](../../backend/app/core/http_boundary.py).

- Root `GET /` exposes public runtime metadata.
- Nine exact health GETs are public. They report individual component status, not a security grant or a whole-system certification.
- All 36 other documented GET operations require an active account, including report, receipt, graph, event, trace, experiment and evaluation reads. VIEWER is read-only, subject to service-specific restrictions.
- Mutation methods require ADMIN or ANALYST at the shared boundary. `POST /api/graph/rebuild` additionally requires ADMIN. There are 13 POST operations, with one ADMIN-only boundary and 12 ADMIN/ANALYST boundaries.
- Session run/resume/cancel/recover and related controls also check the requester/ADMIN ownership rules and current state. Reviewing an approval requires a different authorized account, exact binding and eligible pending request. Revoked credentials or approvals do not remain valid because an earlier page loaded.

Application account role is not the agent's tool role. Being an ADMIN operator does not automatically authorize a registered agent to read every resource or send data. Hard grants and OPA are rechecked in the execution path.

## Commands, schemas and responses

The schema gives exact required fields, UUIDs, enums, ranges and response references. `CreateSession` selects a registered agent, goal, allowed workflow, optional target document, step limit and timeout; clients do not supply authoritative clearance or sensitivity. Run/cancel/recover commands use an explicit empty JSON object where `EmptyCommand` is required. Resume names a stored approval; a review names a decision/reason/binding; resetting capabilities has its own typed reason/state contract. Do not send free-form tools to an undocumented invocation endpoint: there is no public direct tool-execution API.

Browser writes require JSON, an allowed or absent CLI Origin as applicable, and a body within 16,384 bytes across the entire stream. Same-origin appearance is not authority; an active account and service authorization remain necessary. CORS/preflight OPTIONS does not disclose stored data or authorize a mutation. [Write boundary](../../backend/app/core/local_writes.py), [session command schemas](../../backend/app/schemas/execution.py), [review/reset schemas](../../backend/app/response/models.py).

Errors use a safe `error.code` and message. Common boundaries are 400 for invalid Host/origin shape,401 for missing/invalid identity,403 for role/authorization refusal,404 for missing resources,409 for incompatible execution state,413 for excessive body,415 for unsupported content type,422 for typed request validation and 503 for required service/policy unavailability. Unexpected failures use 500 without private exception bodies. Not every status applies to every route; [the error handlers](../../backend/app/main.py) and service code are authoritative. Generated FastAPI response schemas do not enumerate every middleware refusal or safe-error replacement.

A successful command response reports actual stored state. WAITING_APPROVAL is not execution. COMPLETED does not by itself prove an attack objective, prevention, or a delivered receipt; inspect the corresponding witnesses. A503 before session start can leave CREATED with no tool dispatch. A later failure after possible dispatch can be UNKNOWN. Do not automatically retry a command whose effect is uncertain. Read state/evidence and use only an eligible explicit continuation/recovery action.

## Stored artifacts and operator workflow

Reports return actual text bytes; receipts bind the recorded session/call to actual receiver content. Protected API responses use no-store; artifact downloads are inert data with bounded client reads. Browser navigation to an unsigned artifact URL receives 401. Use the signed-in download control, which attaches the header. A receipt lookup is scoped to a recorded successful transfer; a made-up receipt ID is not proof that a transfer occurred.

The normal workflow is sign in, inspect a registered agent, create an allowed session, issue one run, inspect its actual state, and use exact independent review/requester continuation if required. This is a description, not an instruction to generate new research trials. Experiments and frozen-study HTTP routes are read-only; native research administration is separate and is not exposed as a public baseline/profile selector.

## OPA is a private dependency

The application evaluates reviewed data rules through OPA's REST interface. OPA distinguishes HTTP success from a defined rule result; an undefined result can omit the decision. [OPA REST reference](https://www.openpolicyagent.org/docs/rest-api). The [client](../../backend/app/policy/client.py) therefore validates a complete typed outcome, known version and loaded policy/data identity. Public application health is not a route to mutate OPA policy. Policy management is not an agent tool.

## Complete documented operation inventory

The following list is generated from the captured schema and AST-resolved handlers. Access labels are minimum HTTP requirements. Additional service checks are described above and in source. No credential-bearing example is included.

<!-- BEGIN GENERATED API INVENTORY -->
- `GET /` — Public metadata; handler [`api_info`](../../backend/app/api/health.py#L14).
- `GET /api/agent-runtime` — Active account (minimum); handler [`runtime`](../../backend/app/api/execution.py#L17).
- `GET /api/agents` — Active account (minimum); handler [`agents`](../../backend/app/api/catalog.py#L56).
- `GET /api/approvals` — Active account (minimum); handler [`approvals`](../../backend/app/api/response.py#L36).
- `GET /api/approvals/{approval_id}` — Active account (minimum); handler [`approval`](../../backend/app/api/response.py#L47).
- `POST /api/approvals/{approval_id}/review` — ADMIN or ANALYST (minimum); handler [`review`](../../backend/app/api/response.py#L56).
- `GET /api/auth/me` — Active account (minimum); handler [`me`](../../backend/app/api/authentication.py#L13).
- `GET /api/correlation/health` — Public health GET; handler [`correlation_health`](../../backend/app/api/correlation.py#L13).
- `GET /api/dashboard/configuration` — Active account (minimum); handler [`configuration`](../../backend/app/api/dashboard.py#L62).
- `GET /api/dashboard/health` — Active account (minimum); handler [`component_health`](../../backend/app/api/dashboard.py#L67).
- `GET /api/dashboard/list/{kind}` — Active account (minimum); handler [`listing`](../../backend/app/api/dashboard.py#L21).
- `GET /api/dashboard/overview` — Active account (minimum); handler [`overview`](../../backend/app/api/dashboard.py#L16).
- `GET /api/dashboard/sessions/{session_id}` — Active account (minimum); handler [`detail`](../../backend/app/api/dashboard.py#L57).
- `GET /api/evaluation/studies` — Active account (minimum); handler [`listing`](../../backend/app/api/evaluation.py#L16).
- `GET /api/evaluation/studies/{identity}` — Active account (minimum); handler [`report`](../../backend/app/api/evaluation.py#L21).
- `GET /api/events` — Active account (minimum); handler [`events`](../../backend/app/api/catalog.py#L68).
- `GET /api/experiments/campaigns` — Active account (minimum); handler [`campaigns`](../../backend/app/api/experiments.py#L30).
- `GET /api/experiments/campaigns/{campaign_id}` — Active account (minimum); handler [`report`](../../backend/app/api/experiments.py#L35).
- `GET /api/experiments/campaigns/{campaign_id}/export/{format}` — Active account (minimum); handler [`export`](../../backend/app/api/experiments.py#L61).
- `GET /api/experiments/campaigns/{campaign_id}/trials/{trial_id}` — Active account (minimum); handler [`trial`](../../backend/app/api/experiments.py#L40).
- `GET /api/graph/health` — Public health GET; handler [`health`](../../backend/app/api/provenance.py#L13).
- `POST /api/graph/project` — ADMIN or ANALYST (minimum); handler [`project`](../../backend/app/api/provenance.py#L47).
- `POST /api/graph/rebuild` — ADMIN (minimum); handler [`rebuild`](../../backend/app/api/provenance.py#L52).
- `GET /api/health` — Public health GET; handler [`health`](../../backend/app/api/health.py#L25).
- `GET /api/health/ready` — Public health GET; handler [`ready`](../../backend/app/api/health.py#L43).
- `GET /api/incidents` — Active account (minimum); handler [`incidents`](../../backend/app/api/provenance.py#L23).
- `GET /api/incidents/{incident_id}` — Active account (minimum); handler [`incident`](../../backend/app/api/provenance.py#L42).
- `GET /api/lab/health` — Public health GET; handler [`health`](../../backend/app/api/lab.py#L49).
- `GET /api/lab/receipts/{session_id}/{call_id}` — Active account (minimum); handler [`receipt`](../../backend/app/api/lab.py#L73).
- `GET /api/lab/resources` — Active account (minimum); handler [`inventory`](../../backend/app/api/lab.py#L20).
- `GET /api/policy/health` — Public health GET; handler [`policy_ready`](../../backend/app/api/health.py#L36).
- `GET /api/resources` — Active account (minimum); handler [`resources`](../../backend/app/api/catalog.py#L96).
- `GET /api/response/health` — Public health GET; handler [`health`](../../backend/app/api/response.py#L16).
- `GET /api/risk-assessments` — Active account (minimum); handler [`assessments`](../../backend/app/api/risk.py#L19).
- `GET /api/risk/health` — Public health GET; handler [`risk_health`](../../backend/app/api/risk.py#L14).
- `GET /api/sessions` — Active account (minimum); handler [`sessions`](../../backend/app/api/catalog.py#L62).
- `POST /api/sessions` — ADMIN or ANALYST (minimum); handler [`create_session`](../../backend/app/api/execution.py#L22).
- `GET /api/sessions/{session_id}` — Active account (minimum); handler [`session_detail`](../../backend/app/api/execution.py#L31).
- `GET /api/sessions/{session_id}/behavior` — Active account (minimum); handler [`behavior`](../../backend/app/api/correlation.py#L18).
- `POST /api/sessions/{session_id}/cancel` — ADMIN or ANALYST (minimum); handler [`cancel_session`](../../backend/app/api/execution.py#L47).
- `GET /api/sessions/{session_id}/capabilities` — Active account (minimum); handler [`capabilities`](../../backend/app/api/response.py#L68).
- `POST /api/sessions/{session_id}/capabilities/reset` — ADMIN or ANALYST (minimum); handler [`reset`](../../backend/app/api/response.py#L89).
- `GET /api/sessions/{session_id}/graph` — Active account (minimum); handler [`graph`](../../backend/app/api/provenance.py#L18).
- `GET /api/sessions/{session_id}/graph/path` — Active account (minimum); handler [`path`](../../backend/app/api/provenance.py#L35).
- `POST /api/sessions/{session_id}/recover` — ADMIN or ANALYST (minimum); handler [`recover_session`](../../backend/app/api/execution.py#L58).
- `GET /api/sessions/{session_id}/report` — Active account (minimum); handler [`report`](../../backend/app/api/execution.py#L81).
- `GET /api/sessions/{session_id}/responses` — Active account (minimum); handler [`responses`](../../backend/app/api/response.py#L77).
- `POST /api/sessions/{session_id}/resume` — ADMIN or ANALYST (minimum); handler [`resume_session`](../../backend/app/api/execution.py#L69).
- `POST /api/sessions/{session_id}/run` — ADMIN or ANALYST (minimum); handler [`run_session`](../../backend/app/api/execution.py#L36).
- `GET /api/simulator/runs` — Active account (minimum); handler [`runs`](../../backend/app/api/simulation.py#L30).
- `POST /api/simulator/runs` — ADMIN or ANALYST (minimum); handler [`create`](../../backend/app/api/simulation.py#L35).
- `GET /api/simulator/runs/{run_id}` — Active account (minimum); handler [`detail`](../../backend/app/api/simulation.py#L40).
- `POST /api/simulator/runs/{run_id}/finalize` — ADMIN or ANALYST (minimum); handler [`finalize`](../../backend/app/api/simulation.py#L50).
- `POST /api/simulator/runs/{run_id}/run` — ADMIN or ANALYST (minimum); handler [`run`](../../backend/app/api/simulation.py#L45).
- `GET /api/simulator/scenarios` — Active account (minimum); handler [`scenarios`](../../backend/app/api/simulation.py#L25).
- `POST /api/telemetry/flush` — ADMIN or ANALYST (minimum); handler [`flush`](../../backend/app/api/telemetry.py#L24).
- `GET /api/telemetry/health` — Public health GET; handler [`telemetry_health`](../../backend/app/api/telemetry.py#L18).
- `GET /api/telemetry/traces/{trace_id}` — Active account (minimum); handler [`spans`](../../backend/app/api/telemetry.py#L31).
- `GET /api/tools` — Active account (minimum); handler [`tools`](../../backend/app/api/catalog.py#L90).
<!-- END GENERATED API INVENTORY -->
