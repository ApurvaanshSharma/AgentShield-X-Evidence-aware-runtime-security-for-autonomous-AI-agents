"""Bounded operational views; no mutations, re-scoring or invented research metrics."""

from collections import Counter
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta

from sqlalchemy import Engine, String, cast, func, or_, select, text

from app.models import (
    Agent,
    AgentSession,
    ApprovalRequest,
    Event,
    ResponseDecisionRecord,
    RiskAssessmentRecord,
    SecurityIncident,
)
from app.provenance.incidents import read_index
from app.response.records import read as read_control
from app.risk.service import read_assessment
from app.schemas.catalog import EventRead

VERSION = "dashboard-v1"
RISK_LIMIT = 1000


def cohort(run):
    config = run.execution_config or {}
    if config.get("pipeline"):
        return (
            "PIPELINE_LOCAL_MODEL"
            if config["pipeline"]["case"]["provider"] == "LOCAL_MODEL"
            else "PIPELINE_SCRIPTED"
        )
    if config.get("evaluation"):
        native = config["evaluation"]
        if native["case"]["definition"]["split"] == "TIMING":
            return "FIXED_OPERATION"
        return (
            "LOCAL_MODEL_EVALUATION"
            if native["cohort"] == "LOCAL_MODEL"
            else "SCRIPTED_EVALUATION"
        )
    return (
        "LOCAL_MODEL_PILOT"
        if config.get("live_pilot")
        else "SCRIPTED_SCENARIO"
        if config.get("simulation")
        else "NORMAL_WORKFLOW"
        if config
        else "LEGACY"
    )


def start_time(window):
    return (
        None
        if window == "all"
        else datetime.now(UTC) - timedelta(days=7 if window == "7d" else 1)
    )


def cohort_clause(value):
    config = AgentSession.execution_config
    return {
        "PIPELINE_SCRIPTED": config["pipeline"]["case"]["provider"].astext
        == "SCRIPTED",
        "PIPELINE_LOCAL_MODEL": config["pipeline"]["case"]["provider"].astext
        == "LOCAL_MODEL",
        "SCRIPTED_SCENARIO": config.has_key("simulation"),
        "LOCAL_MODEL_PILOT": config.has_key("live_pilot"),
        "LOCAL_MODEL_EVALUATION": config["evaluation"]["cohort"].astext
        == "LOCAL_MODEL",
        "SCRIPTED_EVALUATION": (config["evaluation"]["cohort"].astext == "SCRIPTED")
        & (config["evaluation"]["case"]["definition"]["split"].astext != "TIMING"),
        "FIXED_OPERATION": config["evaluation"]["case"]["definition"]["split"].astext
        == "TIMING",
        "NORMAL_WORKFLOW": (func.jsonb_typeof(config) == "object")
        & (config != {})
        & ~config.has_key("simulation")
        & ~config.has_key("live_pilot")
        & ~config.has_key("evaluation")
        & ~config.has_key("pipeline"),
        "LEGACY": or_(
            config.is_(None), func.jsonb_typeof(config) == "null", config == {}
        ),
    }.get(value)


class Dashboard:
    def __init__(self, manager):
        self.manager = manager

    @contextmanager
    def snapshot(self):
        with self.manager.database.session() as session:
            if isinstance(self.manager.database.engine, Engine):
                session.execute(
                    text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
                )
            yield session

    def clean(self, value):
        return self.manager.redactor.clean({"text": value})[0]["text"]

    def latest(self, session, ids):
        if not ids:
            return {}
        rows = session.scalars(
            select(RiskAssessmentRecord)
            .where(RiskAssessmentRecord.session_id.in_(ids))
            .distinct(RiskAssessmentRecord.session_id)
            .order_by(
                RiskAssessmentRecord.session_id,
                RiskAssessmentRecord.action_sequence.desc(),
            )
        ).all()
        return {row.session_id: read_assessment(row)["report"] for row in rows}

    def session_rows(self, session, rows):
        risks = self.latest(session, [r.id for r in rows])
        agents = {r.id: r for r in session.scalars(select(Agent)).all()}
        result = []
        for row in rows:
            report = risks.get(row.id, {})
            state = report.get("session_risk")
            result.append(
                {
                    "id": str(row.id),
                    "goal": self.clean(row.goal),
                    "status": row.status,
                    "agent_id": str(row.agent_id),
                    "agent_name": self.clean(agents[row.agent_id].name),
                    "provider": agents[row.agent_id].provider,
                    "cohort": cohort(row),
                    "created_at": row.created_at,
                    "trace_id": row.trace_id,
                    "steps_used": row.steps_used,
                    "stop_reason": row.stop_reason,
                    "risk_score": state["current_score"]
                    if state
                    else report.get("score"),
                    "risk_level": state["current_level"]
                    if state
                    else report.get("provisional_level")
                    if report.get("score") is not None
                    else None,
                    "risk_basis": "STORED_WINDOW_MAX"
                    if state
                    else "STORED_ACTION_SCORE"
                    if report.get("score") is not None
                    else "UNSCORED",
                }
            )
        return result

    def control_row(self, row):
        data = read_control(row)
        return {
            "id": str(row.id),
            "session_id": str(row.session_id),
            "invocation_id": str(row.invocation_id),
            "assessment_id": str(row.assessment_id),
            "created_at": row.created_at,
            "effect": row.effect,
            "phase": row.phase,
            "tool": data["original_action"]["tool"],
            "reason": data["decision"]["reason"],
            "executable": data["decision"]["executable"],
            "record_sha256": row.record_sha256,
        }

    def overview(self, window):
        now, since = datetime.now(UTC), start_time(window)
        with self.snapshot() as session:
            base = [AgentSession.is_fixture.is_(False)]
            events = [*base, *([Event.timestamp >= since] if since else [])]
            sessions = [*base, *([AgentSession.created_at >= since] if since else [])]

            def count(model, criteria, join=False):
                query = select(func.count()).select_from(model)
                if join:
                    query = query.join(
                        AgentSession, AgentSession.id == model.session_id
                    )
                return session.scalar(query.where(*criteria))

            risk_criteria = [
                *base,
                *([RiskAssessmentRecord.created_at >= since] if since else []),
            ]
            risk_total = count(RiskAssessmentRecord, risk_criteria, True)
            rows = list(
                session.scalars(
                    select(RiskAssessmentRecord)
                    .join(
                        AgentSession, AgentSession.id == RiskAssessmentRecord.session_id
                    )
                    .where(*risk_criteria)
                    .order_by(
                        RiskAssessmentRecord.created_at.desc(), RiskAssessmentRecord.id
                    )
                    .limit(RISK_LIMIT)
                )
            )
            latest, risk_points, patterns = {}, {}, Counter()
            bucket = "hour" if window == "24h" else "day"
            for row in rows:
                report = read_assessment(row)["report"]
                latest.setdefault(row.session_id, report)
                if report["score"] is not None:
                    at = row.created_at.astimezone(UTC).replace(
                        minute=0, second=0, microsecond=0
                    )
                    if bucket == "day":
                        at = at.replace(hour=0)
                    key = at.isoformat()
                    risk_points[key] = max(risk_points.get(key, 0), report["score"])
                for match in report.get("correlation", {}).get("matches", []):
                    patterns[match["pattern_id"]] += 1
            high = sum(
                (
                    r.get("session_risk", {}).get("current_level")
                    or (
                        r.get("provisional_level")
                        if r.get("score") is not None
                        else None
                    )
                )
                in {"HIGH", "CRITICAL"}
                for r in latest.values()
            )
            event_groups = session.execute(
                select(Event.event_type, func.count())
                .join(AgentSession, AgentSession.id == Event.session_id)
                .where(*events)
                .group_by(Event.event_type)
            ).all()
            event_tool = Event.payload["tool"].astext
            tool_groups = session.execute(
                select(event_tool, func.count())
                .join(AgentSession, AgentSession.id == Event.session_id)
                .where(*events, Event.event_type == "TOOL_SUCCEEDED")
                .group_by(event_tool)
            ).all()
            event_bucket = func.date_trunc(bucket, Event.timestamp)
            time_groups = session.execute(
                select(event_bucket, func.count())
                .join(AgentSession, AgentSession.id == Event.session_id)
                .where(*events)
                .group_by(event_bucket)
                .order_by(event_bucket.desc())
                .limit(90)
            ).all()
            groups = dict(event_groups)
            control_criteria = [
                *base,
                *([ResponseDecisionRecord.created_at >= since] if since else []),
            ]
            controls = session.execute(
                select(ResponseDecisionRecord.effect, func.count())
                .join(
                    AgentSession, AgentSession.id == ResponseDecisionRecord.session_id
                )
                .where(*control_criteria)
                .group_by(ResponseDecisionRecord.effect)
            ).all()
            current = [*base, AgentSession.status == "RUNNING"]
            recent = list(
                session.scalars(
                    select(AgentSession)
                    .where(*sessions)
                    .order_by(AgentSession.created_at.desc(), AgentSession.id)
                    .limit(6)
                )
            )
            recent_controls = list(
                session.scalars(
                    select(ResponseDecisionRecord)
                    .join(
                        AgentSession,
                        AgentSession.id == ResponseDecisionRecord.session_id,
                    )
                    .where(*control_criteria)
                    .order_by(
                        ResponseDecisionRecord.created_at.desc(),
                        ResponseDecisionRecord.id,
                    )
                    .limit(6)
                )
            )
            return {
                "version": VERSION,
                "generated_at": now,
                "window": window,
                "metrics": {
                    "active_agents": session.scalar(
                        select(func.count(func.distinct(AgentSession.agent_id))).where(
                            *current
                        )
                    ),
                    "active_sessions": count(AgentSession, current),
                    "registered_agents": count(Agent, [Agent.status == "REGISTERED"]),
                    "sessions": count(AgentSession, sessions),
                    "events": sum(groups.values()),
                    "events_last_minute": count(
                        Event,
                        [*base, Event.timestamp >= now - timedelta(seconds=60)],
                        True,
                    ),
                    "denied_proposals": groups.get("GATEWAY_REJECTED", 0),
                    "admitted_proposals": groups.get("GATEWAY_ALLOWED", 0),
                    "pending_approvals": count(
                        ApprovalRequest,
                        [
                            *base,
                            ApprovalRequest.state == "PENDING",
                            ApprovalRequest.expires_at > now,
                        ],
                        True,
                    ),
                    "recorded_findings": count(
                        SecurityIncident,
                        [SecurityIncident.created_at >= since] if since else [],
                    ),
                    "high_risk_sessions": high if risk_total <= RISK_LIMIT else None,
                    "average_decision_latency_ms": None,
                },
                "coverage": {
                    "risk_records": len(rows),
                    "risk_total": risk_total,
                    "risk_limit": RISK_LIMIT,
                    "risk_complete": risk_total <= RISK_LIMIT,
                    "event_bucket_limit": 90,
                    "scored_sessions": sum(
                        r.get("score") is not None for r in latest.values()
                    ),
                    "latency_reason": "END_TO_END_DECISION_LATENCY_NOT_INSTRUMENTED",
                    "current_counts": (
                        "Active agents/sessions and unexpired approvals are current; "
                        "other counts use the selected window. Findings are recorded "
                        "rule matches, not confirmed attacks."
                    ),
                },
                "series": {
                    "risk": [
                        {"at": k, "value": risk_points[k]} for k in sorted(risk_points)
                    ],
                    "events": [{"at": k, "value": v} for k, v in reversed(time_groups)],
                    "bucket": bucket,
                    "event_types": [
                        {"label": k, "value": v}
                        for k, v in sorted(event_groups, key=lambda r: -r[1])
                    ],
                    "tools": [
                        {"label": k or "unknown", "value": v} for k, v in tool_groups
                    ],
                    "controls": [{"label": k, "value": v} for k, v in controls],
                    "patterns": [{"label": k, "value": v} for k, v in patterns.items()],
                },
                "recent_sessions": self.session_rows(session, recent),
                "recent_decisions": [self.control_row(r) for r in recent_controls],
                "research": {
                    "status": "NOT_MEASURED",
                    "reason": (
                        "Comparative experiments start in Phase16; no attack detection "
                        "rate or prevention claim is inferred from operational counts."
                    ),
                },
            }

    def listing(
        self,
        kind,
        *,
        window,
        q,
        status,
        selected_cohort,
        limit,
        offset,
        sort="newest",
        agent_id=None,
    ):
        models = {
            "agents": Agent,
            "sessions": AgentSession,
            "events": Event,
            "decisions": ResponseDecisionRecord,
            "incidents": SecurityIncident,
        }
        model = models[kind]
        with self.snapshot() as session:
            query = select(model)
            where = []
            if model is not Agent:
                if model is not AgentSession:
                    query = query.join(
                        AgentSession, AgentSession.id == model.session_id
                    )
                where.append(AgentSession.is_fixture.is_(False))
                clause = cohort_clause(selected_cohort)
                if clause is not None:
                    where.append(clause)
                if agent_id is not None:
                    where.append(AgentSession.agent_id == agent_id)
            since = start_time(window)
            date = Event.timestamp if model is Event else model.created_at
            if since is not None:
                where.append(date >= since)
            if status:
                field = (
                    Event.event_type
                    if model is Event
                    else ResponseDecisionRecord.effect
                    if model is ResponseDecisionRecord
                    else SecurityIncident.capture_basis
                    if model is SecurityIncident
                    else model.status
                )
                where.append(field == status)
            if q:
                literal = (
                    "%"
                    + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
                    + "%"
                )
                fields = [cast(model.id, String)]
                fields += (
                    [Agent.name, Agent.slug] if model is Agent else [AgentSession.goal]
                )
                if model is Event:
                    fields += [Event.event_type, Event.payload["tool"].astext]
                if model is ResponseDecisionRecord:
                    fields += [ResponseDecisionRecord.effect]
                where.append(or_(*(f.ilike(literal, escape="\\") for f in fields)))
            query = query.where(*where)
            total = session.scalar(select(func.count()).select_from(query.subquery()))
            rows = list(
                session.scalars(
                    query.order_by(
                        date.asc() if sort == "oldest" else date.desc(), model.id
                    )
                    .limit(limit)
                    .offset(offset)
                )
            )
            if model is AgentSession:
                items = self.session_rows(session, rows)
            elif model is Event:
                items = []
                for row in rows:
                    event = EventRead.model_validate(row)
                    items.append(
                        {
                            "id": str(event.event_id),
                            "session_id": str(event.session_id),
                            "created_at": event.timestamp,
                            "event_type": event.event_type,
                            "tool": event.payload.get("tool"),
                            "outcome": event.evidence.action.outcome
                            if event.evidence
                            else "LEGACY_UNTRACED",
                            "trace_id": event.trace_id,
                            "invocation_id": str(event.invocation_id)
                            if event.invocation_id
                            else None,
                            "integrity": event.evidence_status,
                            "schema_version": event.schema_version,
                        }
                    )
            elif model is ResponseDecisionRecord:
                items = [self.control_row(r) for r in rows]
            elif model is SecurityIncident:
                items = [read_index(r) for r in rows]
            else:
                counts = dict(
                    session.execute(
                        select(AgentSession.agent_id, func.count())
                        .where(
                            AgentSession.agent_id.in_([r.id for r in rows]),
                            AgentSession.is_fixture.is_(False),
                        )
                        .group_by(AgentSession.agent_id)
                    ).all()
                )
                items = [
                    {
                        "id": str(r.id),
                        "name": self.clean(r.name),
                        "slug": r.slug,
                        "provider": r.provider,
                        "status": r.status,
                        "created_at": r.created_at,
                        "sessions": counts.get(r.id, 0),
                    }
                    for r in rows
                ]
            return {
                "version": VERSION,
                "kind": kind,
                "generated_at": datetime.now(UTC),
                "items": items,
                "total": total,
                "limit": limit,
                "offset": offset,
                "window": window,
            }

    def detail(self, identity):
        detail = self.manager.detail(identity)
        with self.snapshot() as session:
            run = session.get(AgentSession, identity)
            mode = cohort(run)
            native = (run.execution_config or {}).get("evaluation")
            research = (
                {
                    key: native[key]
                    for key in (
                        "campaign_id",
                        "cohort",
                        "policy_profile",
                        "model_binding",
                    )
                }
                if native
                else None
            )
            if research:
                research.update(
                    case_id=native["case"]["definition"]["id"],
                    case_sha256=native["case"]["case_sha256"],
                    split=native["case"]["definition"]["split"],
                )
        pilot = None
        if mode == "LOCAL_MODEL_PILOT":
            from app.pilot.evaluator import evaluate

            pilot = evaluate(detail)
        value = detail.model_dump(mode="json")
        value["goal"] = self.clean(value["goal"])
        return {
            "version": VERSION,
            "generated_at": datetime.now(UTC),
            "cohort": mode,
            "session": value,
            "pilot_outcome": pilot,
            **({"research": research} if research else {}),
        }

    def configuration(self):
        from app import __version__
        from app.policy.assets import load_assets
        from app.risk.config import load_configuration

        assets, risk = load_assets(), load_configuration()
        return {
            "version": VERSION,
            "generated_at": datetime.now(UTC),
            "api_version": __version__,
            "environment": "development",
            "policy": {
                "version": assets.data["version"],
                "source_sha256": assets.source_sha256,
                "data_sha256": assets.data_sha256,
                "authority": "SERVER_OWNED_READ_ONLY",
            },
            "risk": risk.configuration.model_dump(mode="json"),
            "limits": {
                "maximum_steps": 20,
                "maximum_active_seconds": 60,
                "dashboard_risk_sample": RISK_LIMIT,
            },
            "research": {"status": "DEVELOPMENT_EXPERIMENT_ENGINE", "metrics": None},
            "identity": {
                "mode": "PRIVATE_LOCAL_KEYS",
                "browser_storage": "MEMORY_ONLY",
                "roles": ["ADMIN", "ANALYST", "VIEWER"],
            },
        }
