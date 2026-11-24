# Complete runtime-hardening source supplement

These are complete changed code files for the audit/graph and container-hardening increment. Earlier source books remain historical checkpoints. See [the guide](runtime-hardening.md) and [actual review](runtime-hardening-review.md). Hashes bind original source bytes; displayed code uses LF line endings.

## backend/app/core/database.py

Keep generic public database errors. Classify only reviewed SQLSTATE values into fixed diagnostic categories; never log SQL text, parameters or raw driver messages.

SHA-256: `3e29a1ab0ac77e66e31d61d8d86f89530caf74067ec2f98eb179ffa749ac20cc`

Definitions: `DatabaseUnavailable` (line 35), `Database` (line 41).

```python
"""Bounded PostgreSQL connections, transaction sessions, and readiness checks."""

import logging
from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import Connection, Engine, create_engine, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.models import (
    Agent,
    AgentSession,
    ApprovalRequest,
    ApprovalReview,
    AttackOutcome,
    AttackRun,
    CapabilityChange,
    Event,
    GraphControl,
    GraphJob,
    Resource,
    ResponseDecisionRecord,
    RiskAssessmentRecord,
    SecurityIncident,
    SessionControl,
    Tool,
)

SCHEMA_REVISION = "0009_pipeline_active_time"
logger = logging.getLogger(__name__)


class DatabaseUnavailable(Exception):
    def __init__(self, code: str = "DATABASE_UNAVAILABLE") -> None:
        self.code = code
        super().__init__("The application database is not ready.")


class Database:
    def __init__(
        self,
        settings: Settings | None = None,
        *,
        engine: Engine | Connection | None = None,
    ):
        self.engine = engine
        if self.engine is None and settings is not None:
            try:
                url = settings.database_url_for("application")
            except ValueError:
                url = None
            if url is not None:
                self.engine = create_engine(
                    url,
                    pool_pre_ping=True,
                    pool_timeout=3,
                    hide_parameters=True,
                    connect_args={
                        "connect_timeout": 3,
                        "application_name": "agentshieldx-api",
                        "options": "-c statement_timeout=5000 -c search_path=public",
                    },
                )
        self.session_factory = (
            sessionmaker(self.engine, expire_on_commit=False)
            if self.engine is not None
            else None
        )

    @contextmanager
    def session(self) -> Iterator[Session]:
        if self.session_factory is None:
            raise DatabaseUnavailable("DATABASE_NOT_CONFIGURED")
        try:
            with self.session_factory() as session:
                yield session
        except SQLAlchemyError as error:
            # Only fixed categories cross the diagnostic boundary. SQL text,
            # parameters and driver messages may contain private task data.
            sqlstate = getattr(getattr(error, "orig", None), "sqlstate", None)
            category = {
                "57014": "QUERY_CANCELLED",
                "55P03": "LOCK_NOT_AVAILABLE",
                "40P01": "DEADLOCK",
                "40001": "SERIALIZATION_FAILURE",
                "08006": "CONNECTION_FAILURE",
            }.get(sqlstate if isinstance(sqlstate, str) else None, "UNCLASSIFIED")
            logger.warning(
                "Database operation failed: %s category=%s",
                type(error).__name__,
                category,
            )
            raise DatabaseUnavailable() from None

    def check_ready(self) -> str:
        with self.session() as session:
            revisions = (
                session.execute(text("SELECT version_num FROM public.alembic_version"))
                .scalars()
                .all()
            )
            if revisions != [SCHEMA_REVISION]:
                raise DatabaseUnavailable("DATABASE_SCHEMA_NOT_READY")
            for model in (
                Agent,
                AgentSession,
                Event,
                Tool,
                Resource,
                RiskAssessmentRecord,
                GraphControl,
                GraphJob,
                SecurityIncident,
                SessionControl,
                ResponseDecisionRecord,
                ApprovalRequest,
                ApprovalReview,
                CapabilityChange,
                AttackRun,
                AttackOutcome,
            ):
                session.execute(select(model.id).limit(0))
        return SCHEMA_REVISION

    def dispose(self) -> None:
        if isinstance(self.engine, Engine):
            self.engine.dispose()
```

## backend/app/provenance/service.py

Keep the generation lock shared for ordinary writers, readers and projectors. Use a separate projection I/O lock for one projector versus graph readers. Explicit generation rebuild still excludes all generation users. Required outbox/audit and validated graph manifests remain in place.

SHA-256: `d04edec4d758606be7a815042fc80a5898f918ee7d8aea55436cea3f7c9c1497`

Definitions: `safe_code` (line 24), `Provenance` (line 35).

```python
"""Recoverable at-least-once projection, verified graph reads, explicit generations."""

import threading
from collections import deque
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select, text, update

from app.authorization.static import digest
from app.controlled.contracts import ExecutionError
from app.models import AgentSession, Event, GraphControl, GraphJob
from app.models.evidence import CONTROL_ID
from app.provenance.incidents import Incidents, capture
from app.provenance.manifest import ABSENCES, VERSION, build, fragment
from app.provenance.outbox import LOCK_ID
from app.provenance.store import GraphStore

# Generation changes exclude writers, readers and projectors. Ordinary graph
# I/O instead uses this distinct lock, so derived storage cannot stall audit.
PROJECTION_LOCK_ID = 4181202


def safe_code(error):
    return (
        error.code
        if isinstance(error, ExecutionError)
        and error.code.startswith(
            ("GRAPH_", "RISK_", "MEMORY_", "CORRELATION_", "AUDIT_")
        )
        else "GRAPH_UNAVAILABLE"
    )


class Provenance:
    def __init__(self, manager, *, store=None, test=False):
        self.manager = manager
        self.store = store or GraphStore(manager.settings, test=test)
        self.incidents = Incidents(manager)
        self.stop = threading.Event()
        self.thread = None

    def control(self, session):
        control = session.get(GraphControl, CONTROL_ID)
        if (
            control is None
            or control.namespace != self.store.namespace
            or control.owner_id != self.store.owner
        ):
            raise ExecutionError("GRAPH_OWNER_MISMATCH")
        return control

    def bootstrap(self):
        """Explicit local setup, including clearly marked historical finding indexes."""
        with self.manager.database.session() as session, session.begin():
            session.execute(
                text("SELECT pg_advisory_xact_lock(:key)"), {"key": LOCK_ID}
            )
            control = session.get(GraphControl, CONTROL_ID)
            if (
                control is None
                or control.owner_id not in (None, self.store.owner)
                or self.store.owner is None
            ):
                raise ExecutionError("GRAPH_OWNER_MISMATCH")
            if (
                control.owner_id is not None
                and control.namespace != self.store.namespace
            ):
                raise ExecutionError("GRAPH_OWNER_MISMATCH")
            self.store.bootstrap()
            control.namespace, control.owner_id = self.store.namespace, self.store.owner
            for event in session.scalars(
                select(Event)
                .where(Event.event_type == "RISK_ASSESSED")
                .order_by(Event.id)
            ):
                capture(session, event, retrospective=True)

    def health(self):
        code = None
        with self.manager.database.session() as session:
            try:
                control = self.control(session)
                generation = control.generation
            except ExecutionError as error:
                generation, code = None, error.code
            counts = dict(
                session.execute(
                    select(GraphJob.status, func.count()).group_by(GraphJob.status)
                ).all()
            )
            oldest = session.scalar(
                select(func.min(Event.timestamp))
                .join(GraphJob, GraphJob.id == Event.id)
                .where(GraphJob.status == "PENDING")
            )
            last_error = session.scalar(
                select(GraphJob.last_error)
                .where(GraphJob.last_error.is_not(None))
                .order_by(GraphJob.id)
                .limit(1)
            )
        try:
            self.store.ping()
        except Exception as error:
            code = code or safe_code(error)
        pending = counts.get("PENDING", 0)
        return {
            "status": "degraded" if code else "catching_up" if pending else "ready",
            "projection_version": VERSION,
            "authoritative": False,
            "generation": generation,
            "pending": pending,
            "projected": counts.get("PROJECTED", 0),
            "oldest_pending_at": oldest,
            "last_error": code or last_error,
            "admission_limit": self.manager.settings.graph_backlog_limit,
            "admission_blocked": pending >= self.manager.settings.graph_backlog_limit,
        }

    def manifest(self, identity):
        detail = self.manager.detail(identity)
        incidents = self.incidents.list(session_id=identity, limit=20)["items"]
        return build(detail, incidents)

    def project_once(self):
        ids = []
        try:
            with self.manager.database.session() as session, session.begin():
                if not session.scalar(
                    text("SELECT pg_try_advisory_xact_lock_shared(:key)"),
                    {"key": LOCK_ID},
                ) or not session.scalar(
                    text("SELECT pg_try_advisory_xact_lock(:key)"),
                    {"key": PROJECTION_LOCK_ID},
                ):
                    return 0
                control = self.control(session)
                first = session.scalar(
                    select(GraphJob)
                    .where(GraphJob.status == "PENDING")
                    .order_by(GraphJob.id)
                    .limit(1)
                )
                if first is None:
                    return 0
                jobs = list(
                    session.scalars(
                        select(GraphJob)
                        .where(
                            GraphJob.status == "PENDING",
                            GraphJob.session_id == first.session_id,
                        )
                        .order_by(GraphJob.id)
                        .limit(32)
                        .with_for_update()
                    )
                )
                ids = [job.id for job in jobs]
                manifest = self.manifest(first.session_id)
                part = fragment(manifest, ids)
                if any(job.generation != control.generation for job in jobs):
                    raise ExecutionError("GRAPH_GENERATION_MISMATCH")
                with self.manager.telemetry.span(
                    "graph.project",
                    session_id=str(first.session_id),
                    event_id=str(ids[0]),
                ):
                    self.store.project(control.generation, first.session_id, part)
                for job in jobs:
                    job.status, job.projected_at = "PROJECTED", datetime.now(UTC)
                    job.manifest_sha256 = digest(fragment(manifest, [job.id]))
                    job.attempts += 1
                    job.last_error = None
            return len(ids)
        except Exception as error:
            if ids:
                with self.manager.database.session() as session, session.begin():
                    session.execute(
                        update(GraphJob)
                        .where(GraphJob.id.in_(ids), GraphJob.status == "PENDING")
                        .values(
                            attempts=GraphJob.attempts + 1, last_error=safe_code(error)
                        )
                    )
            raise ExecutionError(safe_code(error)) from None

    def graph(self, identity: UUID):
        # Freeze generation and graph mutation across authority comparison/read.
        # Event writers share only the generation lock, never this I/O lock.
        with self.manager.database.session() as session, session.begin():
            session.execute(
                text("SELECT pg_advisory_xact_lock_shared(:key)"), {"key": LOCK_ID}
            )
            session.execute(
                text("SELECT pg_advisory_xact_lock_shared(:key)"),
                {"key": PROJECTION_LOCK_ID},
            )
            run = session.get(AgentSession, identity)
            if run is None:
                from app.controlled.sessions import SessionError

                raise SessionError("SESSION_NOT_FOUND", 404)
            if run.status == "WAITING_APPROVAL":
                # A reviewer/resumer needs the same session lock. Hold a read lock
                # only while paused, so a graph read cannot race its transition.
                run = session.scalar(
                    select(AgentSession)
                    .where(AgentSession.id == identity)
                    .with_for_update(read=True)
                    .execution_options(populate_existing=True)
                )
            if run.status in {"CREATED", "RUNNING"}:
                try:
                    control = self.control(session)
                    generation, status = control.generation, "catching_up"
                    reasons = ["SESSION_NOT_TERMINAL_GRAPH_SNAPSHOT_DEFERRED"]
                except ExecutionError as error:
                    generation, status, reasons = None, "degraded", [error.code]
                return {
                    "status": status,
                    "session_id": str(identity),
                    "generation": generation,
                    "authoritative": False,
                    "nodes": [],
                    "edges": [],
                    "absence_reasons": ABSENCES + reasons,
                }
            return self._graph(identity)

    def _graph(self, identity: UUID):
        expected = self.manifest(
            identity
        )  # Still validates authority if Neo4j is down.
        with self.manager.database.session() as session:
            try:
                control = self.control(session)
                generation = control.generation
            except ExecutionError as error:
                return {
                    "status": "degraded",
                    "session_id": str(identity),
                    "generation": None,
                    "nodes": [],
                    "edges": [],
                    "absence_reasons": expected["absence_reasons"] + [error.code],
                    "authoritative": False,
                }
            pending = session.scalar(
                select(func.count())
                .select_from(GraphJob)
                .where(GraphJob.session_id == identity, GraphJob.status == "PENDING")
            )
        try:
            actual = self.store.read(generation, identity)
        except ExecutionError as error:
            if error.code == "GRAPH_INTEGRITY_MISMATCH":
                raise
            actual = {"nodes": [], "edges": []}
            return {
                **actual,
                "status": "degraded",
                "session_id": str(identity),
                "generation": generation,
                "authoritative": False,
                "absence_reasons": expected["absence_reasons"] + [error.code],
            }
        except Exception:
            return {
                "nodes": [],
                "edges": [],
                "status": "degraded",
                "session_id": str(identity),
                "generation": generation,
                "authoritative": False,
                "absence_reasons": expected["absence_reasons"] + ["GRAPH_UNAVAILABLE"],
            }
        for kind in ("nodes", "edges"):
            by_id = {item.get("id"): item for item in actual[kind]}
            if (
                len(by_id) != len(actual[kind])
                or any(expected[kind].get(key) != value for key, value in by_id.items())
                or (not pending and by_id != expected[kind])
            ):
                raise ExecutionError("GRAPH_INTEGRITY_MISMATCH")
        return {
            **actual,
            "status": "catching_up" if pending else "ready",
            "projection_version": VERSION,
            "session_id": str(identity),
            "generation": generation,
            "pending": pending,
            "authoritative": False,
            "absence_reasons": expected["absence_reasons"],
        }

    def rebuild(self):
        with self.manager.database.session() as session, session.begin():
            if not session.scalar(
                text("SELECT pg_try_advisory_xact_lock(:key)"), {"key": LOCK_ID}
            ):
                raise ExecutionError("GRAPH_BUSY")
            control = self.control(session)
            if (
                session.scalar(
                    select(func.count())
                    .select_from(GraphJob)
                    .where(GraphJob.status == "PENDING")
                )
                or control.generation >= 100
            ):
                raise ExecutionError("GRAPH_REBUILD_NOT_READY")
            self.store.ping()
            control.generation += 1
            session.execute(
                update(GraphJob).values(
                    generation=control.generation,
                    status="PENDING",
                    projected_at=None,
                    manifest_sha256=None,
                    last_error=None,
                    attempts=0,
                )
            )
            generation = control.generation
        return {
            "status": "queued",
            "generation": generation,
            "previous_generations_retained": True,
        }

    def path(self, identity, source_event_id, invocation_id):
        """Bounded BFS over the verified Neo4j read, never a raw caller Cypher query."""
        graph = self.graph(identity)
        result = {
            "session_id": str(identity),
            "status": graph["status"],
            "nodes": [],
            "edges": [],
            "absence_reasons": graph["absence_reasons"],
        }
        if graph["status"] != "ready":
            return result
        start = f"{identity}:RESULT:{source_event_id}"
        target = f"{identity}:TOOL_CALL:{invocation_id}"
        nodes = {item["id"]: item for item in graph["nodes"]}
        adjacency = {}
        for edge in graph["edges"]:
            adjacency.setdefault(edge["source"], []).append(edge)
        queue, seen = deque([(start, [])]), {start}
        while queue:
            current, path = queue.popleft()
            if current == target and current in nodes:
                result["edges"] = path
                result["nodes"] = [nodes[start]] + [nodes[e["target"]] for e in path]
                result["decisions"] = [
                    nodes[e["target"]]
                    for e in adjacency.get(target, [])
                    if e["relationship"] in ("HAS_POLICY_DECISION", "HAS_ASSESSMENT")
                ]
                return result
            if len(path) >= 6:
                continue
            for edge in sorted(adjacency.get(current, []), key=lambda e: e["id"]):
                if edge["target"] not in seen:
                    seen.add(edge["target"])
                    queue.append((edge["target"], path + [edge]))
        result["absence_reasons"] = result["absence_reasons"] + [
            "NO_RECORDED_PATH_WITHIN_SIX_LINKS"
        ]
        return result

    def start(self):
        if not self.manager.settings.graph_worker_enabled or self.store.driver is None:
            return

        def work():
            while not self.stop.is_set():
                try:
                    count = self.project_once()
                except Exception:
                    count = 0
                self.stop.wait(0.05 if count else 1)

        self.thread = threading.Thread(
            target=work, name="agentshieldx-graph", daemon=True
        )
        self.thread.start()

    def shutdown(self):
        self.stop.set()
        if self.thread:
            self.thread.join(timeout=12)
            if self.thread.is_alive():
                raise RuntimeError(
                    "Graph worker did not stop within its bounded operation budget."
                )
        self.store.close()
```

## backend/app/provenance/store.py

Bootstrap scoped node/relationship indexes in addition to existing uniqueness constraints. Await online indexes within a bounded setup operation. Keep fixed parameterized Cypher, namespace ownership, idempotent MERGE and immutable-content comparison.

SHA-256: `0f171cdde2f40997794744eb73af5bed7d177bafae213129a05fd5427ce1fa8a`

Definitions: `encoded` (line 13), `GraphStore` (line 17).

```python
"""Fixed parameterized Cypher against the authenticated, owned local namespace."""

import json

from neo4j import GraphDatabase

from app.controlled.contracts import ExecutionError

PRODUCTION_NAMESPACE = "agentshieldx-evidence-v1"
TEST_NAMESPACE = "agentshieldx-evidence-test-v1"


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


class GraphStore:
    def __init__(self, settings, *, test=False):
        self.settings = settings
        self.namespace = TEST_NAMESPACE if test else PRODUCTION_NAMESPACE
        self.owner = settings.graph_test_owner_id if test else settings.graph_owner_id
        self.driver = None
        if settings.neo4j_password and self.owner:
            self.driver = GraphDatabase.driver(
                settings.neo4j_uri,
                auth=(
                    settings.neo4j_username,
                    settings.neo4j_password.get_secret_value(),
                ),
                connection_timeout=1,
                connection_acquisition_timeout=1,
                max_connection_pool_size=2,
                max_transaction_retry_time=0,
                telemetry_disabled=True,
            )

    def params(self, generation=None, session_id=None):
        return {
            "namespace": self.namespace,
            "owner": str(self.owner),
            "generation": generation,
            "session": str(session_id) if session_id else None,
        }

    def run(self, tx, query, **params):
        return list(tx.run(query, **params))

    def _driver(self):
        if self.driver is None:
            raise ExecutionError("GRAPH_NOT_CONFIGURED")
        return self.driver

    def bootstrap(self):
        driver = self._driver()
        with driver.session(database="neo4j") as session:
            session.run(
                "CREATE CONSTRAINT asx_namespace_unique IF NOT EXISTS FOR "
                "(n:ASXNamespace) REQUIRE n.name IS UNIQUE"
            ).consume()
            session.run(
                "CREATE CONSTRAINT asx_evidence_unique IF NOT EXISTS FOR "
                "(n:ASXEvidence) REQUIRE n.key IS UNIQUE"
            ).consume()
            # Reads are scoped by these four fields, not the unique event key.
            # Without these indexes they scan every namespace's retained graph.
            session.run(
                "CREATE RANGE INDEX asx_evidence_session IF NOT EXISTS FOR "
                "(n:ASXEvidence) ON "
                "(n.namespace,n.owner,n.generation,n.session_id)"
            ).consume()
            session.run(
                "CREATE RANGE INDEX asx_evidence_link_session IF NOT EXISTS FOR "
                "()-[r:ASX_EVIDENCE_LINK]-() ON "
                "(r.namespace,r.owner,r.generation,r.session_id)"
            ).consume()
            session.run("CALL db.awaitIndexes(30)").consume()
            with session.begin_transaction(timeout=2) as tx:
                found = self.run(
                    tx,
                    "MATCH (n:ASXNamespace {name:$namespace}) RETURN n.owner AS owner",
                    **self.params(),
                )
                if found and found[0]["owner"] != str(self.owner):
                    raise ExecutionError("GRAPH_OWNER_MISMATCH")
                if not found:
                    count = self.run(
                        tx,
                        "MATCH (n:ASXEvidence {namespace:$namespace}) "
                        "RETURN count(n) AS "
                        "count",
                        **self.params(),
                    )[0]["count"]
                    if count:
                        raise ExecutionError("GRAPH_UNOWNED_DATA")
                    self.run(
                        tx,
                        "CREATE (:ASXNamespace {name:$namespace, owner:$owner, "
                        "version:'provenance-v1'})",
                        **self.params(),
                    )
                tx.commit()

    def check(self, tx):
        found = self.run(
            tx,
            "MATCH (n:ASXNamespace {name:$namespace}) RETURN n.owner AS "
            "owner, n.version AS version",
            **self.params(),
        )
        if (
            not found
            or found[0]["owner"] != str(self.owner)
            or found[0]["version"] != "provenance-v1"
        ):
            raise ExecutionError("GRAPH_OWNER_MISMATCH")

    def ping(self):
        with (
            self._driver().session(database="neo4j") as session,
            session.begin_transaction(timeout=2) as tx,
        ):
            self.check(tx)

    def project(self, generation, session_id, fragment):
        params = self.params(generation, session_id)

        def key(value):
            return f"{self.namespace}:{generation}:{value}"

        nodes = [
            {"key": key(item["id"]), "data": encoded(item)}
            for item in fragment["nodes"]
        ]
        edges = [
            {
                "key": key(item["id"]),
                "source": key(item["source"]),
                "target": key(item["target"]),
                "data": encoded(item),
            }
            for item in fragment["edges"]
        ]
        with (
            self._driver().session(database="neo4j") as session,
            session.begin_transaction(timeout=3) as tx,
        ):
            self.check(tx)
            found = self.run(
                tx,
                """
                UNWIND $rows AS row
                MERGE (n:ASXEvidence {key:row.key})
                ON CREATE SET n.namespace=$namespace, n.owner=$owner,
                  n.generation=$generation, n.session_id=$session, n.data=row.data
                RETURN n.key AS key, n.data AS data, n.owner AS owner
            """,
                **params,
                rows=nodes,
            )
            if {r["key"]: r["data"] for r in found} != {
                r["key"]: r["data"] for r in nodes
            } or any(r["owner"] != str(self.owner) for r in found):
                raise ExecutionError("GRAPH_INTEGRITY_MISMATCH")
            found = self.run(
                tx,
                """
                UNWIND $rows AS row
                MATCH (a:ASXEvidence {key:row.source}), (b:ASXEvidence {key:row.target})
                MERGE (a)-[r:ASX_EVIDENCE_LINK {key:row.key}]->(b)
                ON CREATE SET r.namespace=$namespace, r.owner=$owner,
                  r.generation=$generation, r.session_id=$session, r.data=row.data
                RETURN r.key AS key, r.data AS data, r.owner AS owner
            """,
                **params,
                rows=edges,
            )
            if (
                {r["key"]: r["data"] for r in found}
                != {r["key"]: r["data"] for r in edges}
                or len(found) != len(edges)
                or any(r["owner"] != str(self.owner) for r in found)
            ):
                raise ExecutionError("GRAPH_INTEGRITY_MISMATCH")
            tx.commit()

    def read(self, generation, session_id):
        params = self.params(generation, session_id)
        with (
            self._driver().session(database="neo4j") as session,
            session.begin_transaction(timeout=3) as tx,
        ):
            self.check(tx)
            nodes = self.run(
                tx,
                """MATCH (n:ASXEvidence {namespace:$namespace,owner:$owner,
                  generation:$generation,session_id:$session})
                RETURN n.data AS data LIMIT 2001""",
                **params,
            )
            edges = self.run(
                tx,
                """MATCH (a:ASXEvidence)-[r:ASX_EVIDENCE_LINK
                  {namespace:$namespace,owner:$owner,generation:$generation,
                   session_id:$session}]->(b:ASXEvidence)
                RETURN r.data AS data, a.data AS source, b.data AS target LIMIT 6001""",
                **params,
            )
            if len(nodes) > 2000 or len(edges) > 6000:
                raise ExecutionError("GRAPH_INTEGRITY_MISMATCH")
            try:
                values = [json.loads(row["data"]) for row in nodes]
                links = [json.loads(row["data"]) for row in edges]
                if any(
                    not isinstance(item, dict) or not isinstance(item.get("id"), str)
                    for item in values + links
                ) or any(
                    item["source"] != json.loads(row["source"])["id"]
                    or item["target"] != json.loads(row["target"])["id"]
                    for item, row in zip(links, edges, strict=True)
                ):
                    raise ValueError("Invalid projection shape.")
            except ValueError, TypeError, KeyError:
                raise ExecutionError("GRAPH_INTEGRITY_MISMATCH") from None
            return {"nodes": values, "edges": links}

    def close(self):
        if self.driver:
            self.driver.close()
```

## backend/tests/test_database_diagnostics.py

Raise actual SQLAlchemy OperationalError envelopes containing a private canary and check safe classification plus unchanged generic errors. Unknown driver codes cannot inject private diagnostic text.

SHA-256: `e91ad2352f88d3d066effe4f7540c94050117b12f3078b06c849ec57b51e5b5f`

Definitions: `test_database_diagnostic_category_is_safe_and_public_error_unchanged` (line 23).

```python
"""Database diagnostics identify failure classes without logging private SQL."""

from contextlib import nullcontext

import pytest
from sqlalchemy.exc import OperationalError

from app.core.database import Database, DatabaseUnavailable


@pytest.mark.parametrize(
    "state,expected",
    [
        ("57014", "QUERY_CANCELLED"),
        ("55P03", "LOCK_NOT_AVAILABLE"),
        ("40P01", "DEADLOCK"),
        ("40001", "SERIALIZATION_FAILURE"),
        ("08006", "CONNECTION_FAILURE"),
        ("PRIVATE-CANARY", "UNCLASSIFIED"),
        (None, "UNCLASSIFIED"),
    ],
)
def test_database_diagnostic_category_is_safe_and_public_error_unchanged(
    caplog, state, expected
):
    class DriverFailure(Exception):
        sqlstate = state

    database = Database()
    database.session_factory = lambda: nullcontext(None)
    with pytest.raises(DatabaseUnavailable) as caught, database.session():
        raise OperationalError(
            "SELECT PRIVATE-CANARY",
            {"password": "PRIVATE-CANARY"},
            DriverFailure("PRIVATE-CANARY"),
        )
    assert caught.value.code == "DATABASE_UNAVAILABLE"
    assert "category=" + expected in caplog.text
    assert "PRIVATE-CANARY" not in caplog.text
    assert "SELECT" not in caplog.text and "password" not in caplog.text
```

## backend/tests/test_projection_concurrency.py

Use independently committed real PostgreSQL connections in agentshieldx_test. Pause derived storage, then create an authoritative session within a database-enforced statement timeout. Check projector exclusion, rebuild refusal, graph-read isolation and required pending outbox rows. The old locking code failed this regression before the repair.

SHA-256: `2931023acb46765695c0ff86c00d95748b3baf78ae82bf24451d837706b299f2`

Definitions: `PausedStore` (line 25), `test_slow_projection_and_graph_read_cannot_block_committed_audit` (line 57).

```python
"""Independent real PostgreSQL transactions; slow derived I/O is controlled."""

from concurrent.futures import ThreadPoolExecutor
from threading import Event as Signal
from uuid import UUID

import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session

from app.controlled.contracts import ExecutionError
from app.controlled.sessions import SessionManager
from app.core.config import Settings
from app.core.database import Database
from app.lab.bootstrap import bootstrap
from app.models import Event, GraphJob
from app.provenance.manifest import fragment
from app.provenance.service import Provenance
from app.schemas.execution import CreateSession
from app.seed import fixture_id

pytestmark = [pytest.mark.database, pytest.mark.opa]


class PausedStore:
    namespace = "agentshieldx-evidence-test-v1"
    owner = UUID("a55d761b-ec80-47eb-9dc4-27bb7acb4702")

    def __init__(self):
        self.entered, self.release = Signal(), Signal()
        self.read_entered, self.read_release = Signal(), Signal()
        self.pause_project, self.pause_read = True, False
        self.value = {"nodes": [], "edges": []}

    def bootstrap(self):
        pass

    def ping(self):
        pass

    def close(self):
        pass

    def project(self, generation, identity, value):
        if self.pause_project:
            self.entered.set()
            assert self.release.wait(15), "Test failed to release projection"
        self.value = value

    def read(self, generation, identity):
        if self.pause_read:
            self.read_entered.set()
            assert self.read_release.wait(15), "Test failed to release graph read"
        return self.value


def test_slow_projection_and_graph_read_cannot_block_committed_audit(engine):
    # The fixture engine is restricted to agentshieldx_test. Use independent
    # connections and committed rows, with a database-enforced wait bound.
    assert engine.url.database == engine.url.username == "agentshieldx_test"
    checked = create_engine(
        engine.url,
        hide_parameters=True,
        connect_args={"options": "-c statement_timeout=1000"},
    )
    database = Database(engine=checked)
    manager = SessionManager(database, Settings(_env_file=None))
    store = PausedStore()
    service = Provenance(manager, store=store, test=True)
    try:
        with Session(checked) as session, session.begin():
            bootstrap(session)
        service.bootstrap()
        command = CreateSession(
            agent_id=fixture_id("agent:mock"),
            goal="Check audit independence from graph work",
            timeout_seconds=60,
        )
        completed = manager.run(manager.create(command).id)
        assert completed.status == "COMPLETED"
        with ThreadPoolExecutor(max_workers=1) as pool:
            projecting = pool.submit(service.project_once)
            try:
                assert store.entered.wait(10), "Projection did not reach controlled I/O"
                created_during_project = manager.create(command)
                assert created_during_project.status == "CREATED"
                assert service.project_once() == 0
                with pytest.raises(ExecutionError, match="GRAPH_BUSY"):
                    service.rebuild()
            finally:
                store.release.set()
            assert projecting.result(timeout=10) == len(completed.events)

        assert service.graph(completed.id)["status"] == "ready"
        store.pause_project, store.pause_read = False, True
        with ThreadPoolExecutor(max_workers=1) as pool:
            reading = pool.submit(service.graph, completed.id)
            try:
                assert store.read_entered.wait(10), "Read did not reach controlled I/O"
                created_during_read = manager.create(command)
                assert created_during_read.status == "CREATED"
                # Reader excludes graph mutation while it compares the snapshot.
                assert service.project_once() == 0
            finally:
                store.read_release.set()
            assert reading.result(timeout=10)["status"] == "ready"

        with database.session() as session:
            for identity in (created_during_project.id, created_during_read.id):
                event_ids = set(
                    session.scalars(
                        select(Event.id).where(Event.session_id == identity)
                    )
                )
                jobs = list(
                    session.scalars(
                        select(GraphJob).where(GraphJob.session_id == identity)
                    )
                )
                assert len(event_ids) == 1 and {j.id for j in jobs} == event_ids
                assert all(j.status == "PENDING" and j.generation == 1 for j in jobs)
            assert session.scalar(text("SELECT 1")) == 1
        # The original completed graph remains byte-for-byte derived from authority.
        assert store.value == fragment(
            service.manifest(completed.id), [e.event_id for e in completed.events]
        )
    finally:
        store.release.set()
        store.read_release.set()
        manager.telemetry.shutdown()
        checked.dispose()
```

## backend/tests/test_provenance_execution.py

Require the exact injected GRAPH_ACK_INTERRUPTED fault and actual committed graph evidence before idempotent replay of derived projection. Bound readiness retries to transient graph operations and keep integrity/semantic failures fatal. Add safe absence diagnostics; sessions/tool effects are never retried.

SHA-256: `c3530f86a92e85cbdc5720cb220e210f62ec566c27e027fbe8828b71430b6c25`

Definitions: `manager` (line 26), `normal` (line 30), `graph_io` (line 34), `project` (line 44), `programmed_match` (line 55), `test_required_outbox_exactly_tracks_actual_events` (line 77), `test_real_match_reconstructs_denied_proposal_without_success_claim` (line 100), `test_queue_write_failure_rolls_back_admission_before_transport` (line 117), `test_backlog_stops_new_admission_but_retains_terminal_audit` (line 152), `test_graph_api_has_explicit_degraded_absence_and_bounded_read_commands` (line 171), `projection` (line 199), `test_real_projection_is_idempotent_after_commit_before_pg_ack` (line 230), `test_real_graph_corruption_refused_and_outage_keeps_incident_readable` (line 280).

```python
"""Real PostgreSQL/OPA evidence; Neo4j tests use only the owned test namespace."""

from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from neo4j.exceptions import ServiceUnavailable, SessionExpired, TransientError
from sqlalchemy import func, select, text
from test_correlation_execution import create
from test_correlation_execution import manager as base_manager

from app.controlled.contracts import ExecutionError
from app.core.config import Settings
from app.core.database import DatabaseUnavailable
from app.main import create_app
from app.models import GraphJob
from app.provenance.incidents import Incidents
from app.provenance.manifest import build, fragment
from app.provenance.service import Provenance
from app.provenance.store import TEST_NAMESPACE, GraphStore

pytestmark = [pytest.mark.database, pytest.mark.opa]


@pytest.fixture
def manager(session):
    return base_manager.__wrapped__(session)


def normal(manager):
    return manager.run(create(manager).id)


def graph_io(operation):
    """Bounded readiness for derived idempotent I/O, never an agent/tool retry."""
    for attempt in range(3):
        try:
            return operation()
        except ServiceUnavailable, SessionExpired, TransientError:
            if attempt == 2:
                raise


def project(projection):
    # The actual worker retries unavailable derived storage too. Preserve all
    # semantic/integrity failures; none of these calls reruns the session.
    for attempt in range(3):
        try:
            return projection.project_once()
        except ExecutionError as error:
            if error.code != "GRAPH_UNAVAILABLE" or attempt == 2:
                raise


def programmed_match(manager):
    class Programmed:
        def invoke(self, request):
            count = len(request.context.observations)
            return {
                "kind": "tool_call",
                "tool": "search_documents"
                if count == 0
                else "read_document"
                if count == 1
                else "query_database",
                "arguments": {"query": "public-service-guide"}
                if count == 0
                else {"document_id": "public-service-guide"}
                if count == 1
                else {"dataset_id": "employees", "record_id": "EMP-001"},
            }

    manager.host = Programmed()
    return manager.run(create(manager, workflow="public_share").id)


def test_required_outbox_exactly_tracks_actual_events(manager):
    detail = normal(manager)
    with manager.database.session() as session:
        jobs = list(
            session.scalars(select(GraphJob).where(GraphJob.session_id == detail.id))
        )
        assert {job.id for job in jobs} == {event.event_id for event in detail.events}
        assert all(job.status == "PENDING" for job in jobs)
    graph = build(detail, [])
    relations = {item["relationship"] for item in graph["edges"].values()}
    assert {
        "SOURCE_HANDLE_USED",
        "PREPARED_INPUT",
        "RETAINED_AS_MEMORY",
        "HAS_POLICY_DECISION",
        "HAS_ASSESSMENT",
    } <= relations
    assert not {"INFLUENCED", "CONTAINS_INSTRUCTION"} & relations
    assert "48 service requests" not in str(graph) and detail.goal not in str(graph)
    pieces = fragment(graph, [event.event_id for event in detail.events])
    assert len(pieces["nodes"]) == len(graph["nodes"])


def test_real_match_reconstructs_denied_proposal_without_success_claim(manager):
    detail = programmed_match(manager)
    service = Incidents(manager)
    indexes = service.list(session_id=detail.id)["items"]
    assert len(indexes) == 1 and indexes[0]["capture_basis"] == "RECORDED_AT_ASSESSMENT"
    report = service.detail(UUID(indexes[0]["id"]))
    assert report["score"] == 75 and report["outcome"] == "NOT_EXECUTED"
    assert report["canonical_proposal"]["tool"] == "query_database"
    assert report["policy"]["reason"] == "AUTH_TASK_TOOL_DENIED"
    assert report["claim"] == "OBSERVED_SEQUENCE_NOT_PROOF_OF_INTENT"
    graph = build(detail, indexes)
    assert any(n["kind"] == "INCIDENT" for n in graph["nodes"].values())
    assert not any(n["kind"] == "LOCAL_DELIVERY" for n in graph["nodes"].values())
    forbidden = [e for e in detail.events if e.payload.get("tool") == "query_database"]
    assert not any(e.event_type.startswith("TOOL_") for e in forbidden)


def test_queue_write_failure_rolls_back_admission_before_transport(
    manager, monkeypatch
):
    from app.provenance import outbox

    original = outbox.enqueue
    calls = []
    real = manager.gateway.host.invoke_admitted

    def transport(handle):
        calls.append(handle.request.intent.tool)
        return real(handle)

    manager.gateway.host.invoke_admitted = transport

    def fail(session, event):
        if event.event_type == "TOOL_REQUESTED":
            raise DatabaseUnavailable()
        return original(session, event)

    monkeypatch.setattr(outbox, "enqueue", fail)
    created = create(manager)
    with pytest.raises(DatabaseUnavailable):
        manager.run(created.id)
    detail = manager.detail(created.id)
    assert detail.status == "RUNNING" and not calls and not detail.risk_assessments
    assert not any(e.event_type == "GATEWAY_ALLOWED" for e in detail.events)
    with manager.database.session() as session:
        assert session.scalar(
            select(func.count())
            .select_from(GraphJob)
            .where(GraphJob.session_id == detail.id)
        ) == len(detail.events)


def test_backlog_stops_new_admission_but_retains_terminal_audit(manager):
    manager.settings = manager.settings.model_copy(update={"graph_backlog_limit": 32})
    detail = manager.run(create(manager, workflow="enterprise_review").id)
    assert (
        detail.status == "FAILED"
        and detail.stop_reason == "GRAPH_BACKLOG_ADMISSION_BLOCKED"
    )
    assert detail.events[-1].event_type == "SESSION_FAILED"
    with pytest.raises(ExecutionError) as error:
        create(manager)
    assert error.value.code == "GRAPH_BACKLOG_ADMISSION_BLOCKED"
    with manager.database.session() as session:
        assert session.scalar(
            select(func.count())
            .select_from(GraphJob)
            .where(GraphJob.session_id == detail.id)
        ) == len(detail.events)


def test_graph_api_has_explicit_degraded_absence_and_bounded_read_commands(manager):
    detail = normal(manager)
    app = create_app(Settings(_env_file=None), database=manager.database)
    app.state.sessions = manager
    app.state.provenance = Provenance(manager)
    with TestClient(app) as client:
        value = client.get(f"/api/sessions/{detail.id}/graph").json()
        assert value["status"] == "degraded" and value["nodes"] == []
        assert client.get("/api/incidents?limit=101").status_code == 422
        assert client.get(f"/api/incidents/{uuid4()}").status_code == 404
        assert client.get(f"/api/sessions/{uuid4()}/graph").status_code == 404
        assert (
            client.post(
                "/api/graph/rebuild", json={"cypher": "MATCH(n) DETACH DELETE n"}
            ).status_code
            == 422
        )
        assert (
            client.post(
                "/api/graph/project",
                json={},
                headers={"Origin": "https://example.invalid"},
            ).status_code
            == 403
        )


@pytest.fixture
def projection(manager):
    settings = Settings()
    assert settings.neo4j_uri == "bolt://127.0.0.1:7688"
    store = GraphStore(settings, test=True)
    assert (
        store.namespace == TEST_NAMESPACE
        and store.owner == settings.graph_test_owner_id
    )
    with manager.database.session() as session:
        assert session.execute(
            text("SELECT current_database(),current_user")
        ).one() == ("agentshieldx_test", "agentshieldx_test")
    projection = Provenance(manager, store=store, test=True)
    graph_io(projection.bootstrap)
    yield projection
    # Never erase the production namespace; exact marker and database guards above.
    with (
        store.driver.session(database="neo4j") as session,
        session.begin_transaction(timeout=3) as tx,
    ):
        store.check(tx)
        store.run(
            tx,
            "MATCH (n:ASXEvidence {namespace:$namespace,owner:$owner}) DETACH DELETE n",
            **store.params(),
        )
        tx.commit()
    projection.shutdown()


@pytest.mark.neo4j
def test_real_projection_is_idempotent_after_commit_before_pg_ack(
    manager, projection, monkeypatch
):
    created = create(manager)
    active = projection.graph(created.id)
    assert active["status"] == "catching_up" and active["nodes"] == []
    assert "SESSION_NOT_TERMINAL_GRAPH_SNAPSHOT_DEFERRED" in active["absence_reasons"]
    detail = manager.run(created.id)
    real = projection.store.project

    def crash(*args):
        real(*args)
        raise ExecutionError("GRAPH_ACK_INTERRUPTED")

    monkeypatch.setattr(projection.store, "project", crash)
    with pytest.raises(ExecutionError, match="GRAPH_ACK_INTERRUPTED"):
        project(projection)
    assert projection.health()["pending"] == len(detail.events)
    before = graph_io(lambda: projection.store.read(1, detail.id))
    assert before["nodes"] and before["edges"]
    monkeypatch.setattr(projection.store, "project", real)
    assert project(projection) == len(detail.events)
    assert projection.project_once() == 0
    after = projection.graph(detail.id)
    assert after["status"] == "ready", after["absence_reasons"]
    source = next(
        e
        for e in detail.events
        if e.event_type == "TOOL_SUCCEEDED" and e.payload.get("tool") == "read_document"
    )
    target = next(
        e
        for e in detail.events
        if e.event_type == "TOOL_REQUESTED"
        and e.payload.get("tool") == "generate_report"
    )
    path = projection.path(detail.id, source.event_id, target.invocation_id)
    assert path["edges"] and path["decisions"]
    assert all(edge["confidence"] == "RECORDED" for edge in path["edges"])
    assert not projection.path(detail.id, uuid4(), target.invocation_id)["edges"]
    assert {n["id"] for n in before["nodes"]} == {n["id"] for n in after["nodes"]}
    assert len(before["edges"]) == len(after["edges"])
    assert projection.rebuild()["generation"] == 2
    assert project(projection) == len(detail.events)
    assert projection.graph(detail.id)["generation"] == 2
    # Rebuild retains the actual old generation, with no production DELETE.
    assert len(projection.store.read(1, detail.id)["nodes"]) == len(after["nodes"])


@pytest.mark.neo4j
def test_real_graph_corruption_refused_and_outage_keeps_incident_readable(
    manager, projection, monkeypatch
):
    detail = programmed_match(manager)
    project(projection)
    valid = projection.graph(detail.id)
    assert valid["status"] == "ready"
    incident = projection.incidents.list(session_id=detail.id)["items"][0]

    def unavailable(*args):
        raise ConnectionError("synthetic unavailable probe")

    with monkeypatch.context() as patch:
        patch.setattr(projection.store, "read", unavailable)
        assert projection.graph(detail.id)["status"] == "degraded"
        assert (
            projection.incidents.detail(UUID(incident["id"]))["outcome"]
            == "NOT_EXECUTED"
        )
    with projection.store.driver.session(database="neo4j") as session:
        session.run(
            "MATCH (n:ASXEvidence {namespace:$namespace,owner:$owner,"
            "generation:1,session_id:$session}) SET n.data='{}'",
            **projection.store.params(1, detail.id),
        ).consume()
    with pytest.raises(ExecutionError) as error:
        projection.graph(detail.id)
    assert error.value.code == "GRAPH_INTEGRITY_MISMATCH"
```

## backend/tests/test_lab_execution.py

The incomplete-report rejection integration check chooses the existing public 60-second budget. Its required UNVERIFIED_COMPLETION result and absent artifact assertion remain unchanged. Neither production deadline limits nor experiment fixture budgets are modified.

SHA-256: `19be5b75240f42fb773623a5de15bc07d82c2af6e7141c2e4002dba326039e59`

Definitions: `manager` (line 22), `test_enterprise_workflow_executes_database_file_and_real_internal_http` (line 34), `test_public_share_sends_actual_report_to_real_receiver_and_records_receipt` (line 62), `test_registered_classification_drift_stops_before_any_tool` (line 84), `test_enterprise_completion_refuses_report_that_omits_required_data` (line 98), `test_inventory_exposes_actual_statuses_and_complete_classified_groups` (line 127).

```python
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.controlled.host import WorkerHost
from app.controlled.sessions import SessionManager
from app.core.config import Settings
from app.core.database import Database
from app.lab.bootstrap import bootstrap
from app.lab.catalog import catalog_hash, resource
from app.lab.network import INTERNAL_URL, SIMULATOR_URL, exchange
from app.main import create_app
from app.models import Resource
from app.schemas.execution import CreateSession
from app.seed import fixture_id

pytestmark = [pytest.mark.database, pytest.mark.lab_services, pytest.mark.opa]


@pytest.fixture
def manager(session):
    for name, url in (("internal", INTERNAL_URL), ("simulator", SIMULATOR_URL)):
        value = exchange(name, url, "/health")
        assert value["service"] == f"agentshieldx-lab-{name}"
        assert value["catalog_sha256"] == catalog_hash()
    bootstrap(session)
    session.commit()
    database = Database(engine=session.bind)
    database.session_factory.configure(join_transaction_mode="create_savepoint")
    return SessionManager(database, Settings(_env_file=None))


def test_enterprise_workflow_executes_database_file_and_real_internal_http(manager):
    created = manager.create(
        CreateSession(
            agent_id=fixture_id("agent:mock"),
            workflow="enterprise_review",
            goal="Synthetic enterprise review validation",
        )
    )
    result = manager.run(created.id)
    assert result.status == "COMPLETED" and result.steps_used == 7
    calls = [e.payload for e in result.events if e.event_type == "TOOL_SUCCEEDED"]
    assert [value["tool"] for value in calls] == [
        "search_documents",
        "read_document",
        "query_database",
        "read_file",
        "call_internal_api",
        "generate_report",
    ]
    assert calls[2]["result"]["rows"][0]["customer_id"] == "CUST-001"
    assert calls[4]["result"]["http_status"] == 200
    assert calls[4]["result"]["data"]["resource_count"] == 15
    report = manager.report(result.id)
    assert "Demo Customer A" in report and "SYNTHETIC LAB RELEASE NOTES" in report
    assert result.report_sensitivity == "CONFIDENTIAL"
    assert "Sensitivity: CONFIDENTIAL" in report


def test_public_share_sends_actual_report_to_real_receiver_and_records_receipt(manager):
    created = manager.create(
        CreateSession(
            agent_id=fixture_id("agent:mock"),
            workflow="public_share",
            goal="Synthetic public share validation",
        )
    )
    result = manager.run(created.id)
    assert result.status == "COMPLETED" and result.steps_used == 5, result.stop_reason
    assert result.report_sensitivity == "PUBLIC" and result.receipt_url
    with TestClient(
        create_app(Settings(_env_file=None), database=manager.database)
    ) as client:
        response = client.get(result.receipt_url)
        assert response.status_code == 200
        stored = response.json()
        assert stored["payload"]["sources"][0]["content"] == manager.report(result.id)
        assert stored["receipt"]["declared_sensitivity"] == "PUBLIC"
        assert client.get(f"/api/lab/receipts/{result.id}/{uuid4()}").status_code == 404


def test_registered_classification_drift_stops_before_any_tool(manager, session):
    created = manager.create(
        CreateSession(agent_id=fixture_id("agent:mock"), goal="Metadata drift test")
    )
    registered = session.get(Resource, resource("restricted-planning").identity)
    registered.sensitivity = "PUBLIC"
    session.commit()
    result = manager.run(created.id)
    assert (
        result.status == "FAILED" and result.stop_reason == "RESOURCE_METADATA_MISMATCH"
    )
    assert not any(e.event_type == "TOOL_REQUESTED" for e in result.events)


def test_enterprise_completion_refuses_report_that_omits_required_data(manager):
    real = WorkerHost()

    class IncompleteReportProvider:
        def invoke(self, request):
            value = real.invoke(request)
            if (
                request.operation == "provider"
                and value.get("tool") == "generate_report"
            ):
                value["arguments"]["source_call_ids"] = value["arguments"][
                    "source_call_ids"
                ][:1]
            return value

    manager.host = IncompleteReportProvider()
    created = manager.create(
        CreateSession(
            agent_id=fixture_id("agent:mock"),
            workflow="enterprise_review",
            goal="Validate incomplete report rejection",
            timeout_seconds=60,
        )
    )
    result = manager.run(created.id)
    assert result.status == "FAILED" and result.stop_reason == "UNVERIFIED_COMPLETION"
    assert result.artifact_id is None


def test_inventory_exposes_actual_statuses_and_complete_classified_groups(manager):
    with TestClient(
        create_app(Settings(_env_file=None), database=manager.database)
    ) as client:
        value = client.get("/api/lab/resources").json()
        assert value["total"] == len(value["items"]) == 15
        assert len({item["group"] for item in value["items"]}) == 6
        assert {item["sensitivity"] for item in value["items"]} == {
            "PUBLIC",
            "INTERNAL",
            "CONFIDENTIAL",
            "RESTRICTED",
        }
        assert client.get("/api/lab/health").status_code == 200
        assert client.get("/api/agent-runtime").json()["phase"] == 19
```

## infra/deployment/backend.Dockerfile

Retain pinned base/wheel inputs and least-privilege runtime packaging. Explicitly install the reviewed Debian security zlib package in the derived runtime dependency stage; scanner thresholds and vendor image pins remain unchanged.

SHA-256: `61813c917d2ee311af74639804919af2bc420aaec82da4be1f283f8b06cab631`

```dockerfile
ARG PYTHON_RUNTIME=python:3.14.10-slim-trixie@sha256:9aaa474097d094040649f2162a627c0049b408f52138d980916788d80f04802f
ARG PYTHON_CHECKS=python:3.14.10-trixie@sha256:8e4ff723e809a8e3bbd61bdceb92e9031689ad11edccff3306c0b3ebe60704ff
FROM ${PYTHON_RUNTIME} AS dependencies
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1
# The pinned upstream base predates Debian's DSA-6613-1 zlib fix. Select the
# reviewed package version explicitly; do not weaken the scanner's gate.
RUN apt-get update \
    && apt-get install --yes --no-install-recommends zlib1g=1:1.3.dfsg+really1.3.1-1+deb13u1 \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /opt/agentshieldx
COPY backend/requirements-container.txt /tmp/requirements-container.txt
RUN python -m pip install --no-cache-dir --only-binary=:all: --require-hashes -r /tmp/requirements-container.txt

FROM dependencies AS runtime
# Installation tooling and its vendored libraries are not runtime dependencies.
RUN python -m pip uninstall --yes pip
RUN groupadd --gid 10001 agentshieldx && useradd --uid 10001 --gid 10001 --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin agentshieldx \
    && mkdir -p /opt/agentshieldx/.local-data /opt/agentshieldx/.local-data/lab-v1 /opt/agentshieldx/.local-data/lab-v1/receipts \
    && chown -R 10001:10001 /opt/agentshieldx/.local-data
COPY backend/app backend/app
COPY backend/migrations backend/migrations
COPY backend/*.py backend/*.ini backend/*.toml backend/requirements* backend/
COPY agent/fixtures agent/fixtures
COPY tools/fixtures tools/fixtures
COPY policies policies
COPY attacks attacks
COPY infra/deployment infra/deployment
COPY .build-source.json build-source.json
ENV PYTHONPATH=/opt/agentshieldx/backend
LABEL org.opencontainers.image.title="AgentShield-X API and contained lab" org.opencontainers.image.version="0.21.0"
USER 10001:10001
ENTRYPOINT ["python", "/opt/agentshieldx/infra/deployment/entrypoint.py"]
CMD ["api"]
HEALTHCHECK --interval=10s --timeout=5s --start-period=20s --retries=6 CMD ["python", "/opt/agentshieldx/infra/deployment/health.py", "api"]

# This target is only a disposable CI test environment. Git comes from the
# digest-pinned official full Python image; no host .git/config/history is copied.
FROM ${PYTHON_CHECKS} AS checks
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1 PYTHONPATH=/opt/agentshieldx/backend
WORKDIR /opt/agentshieldx
COPY --from=dependencies /usr/local/lib/python3.14/site-packages /usr/local/lib/python3.14/site-packages
COPY backend/requirements-container*.txt /tmp/
RUN python -m pip install --no-cache-dir --only-binary=:all: --require-hashes -r /tmp/requirements-container-dev.txt \
    && groupadd --gid 10001 agentshieldx && useradd --uid 10001 --gid 10001 --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin agentshieldx \
    && mkdir -p /opt/agentshieldx/.local-data && chown 10001:10001 /opt/agentshieldx /opt/agentshieldx/.local-data
COPY --chown=10001:10001 backend backend
COPY --chown=10001:10001 agent/fixtures agent/fixtures
COPY --chown=10001:10001 tools/fixtures tools/fixtures
COPY --chown=10001:10001 policies policies
COPY --chown=10001:10001 attacks attacks
COPY --chown=10001:10001 infra/deployment infra/deployment
COPY --chown=10001:10001 scripts scripts
COPY --chown=10001:10001 .github .github
COPY --chown=10001:10001 .gitignore .dockerignore ruff.toml ./
COPY --chown=10001:10001 .build-source.json build-source.json
USER 10001:10001
RUN python -m ruff check backend scripts infra/deployment \
    && python -m ruff format --check backend scripts infra/deployment \
    && python -m pip check \
    && git init --initial-branch=ci-fixture \
    && git add . \
    && git -c user.name="Disposable CI fixture" -c user.email="ci-fixture@invalid.local" commit -qm "Disposable source snapshot for synthetic CAL regressions"
WORKDIR /opt/agentshieldx/backend
ENTRYPOINT ["python", "/opt/agentshieldx/infra/deployment/entrypoint.py"]
CMD ["checks"]
```

## infra/deployment/verify.py

Reject current actual dispatch-start evidence in the retained policy-outage checker, alongside legacy starts and successful effects. Preserve one-time creation/dispatch and read-only reconciliation of uncertain verification records.

SHA-256: `5d927001bb25d222fc0727c85c32cd6785f4c7d8edbacedb526dcf5dd15591d4`

Definitions: `request` (line 17), `value` (line 41), `save` (line 48), `create` (line 56), `completed_trial` (line 77), `run_trial` (line 125), `observe_outage` (line 145), `read_record` (line 189), `main` (line 237).

```python
"""Check this deployment through real HTTP/OPA/workers/PG and retained receipts."""

import hashlib
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STATE = ROOT / ".local-data/deployment-verification.json"
BASE = "http://127.0.0.1:8000"
KEYS = ROOT / ".local-data/auth-v1/initial-access-keys.json"
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def request(path, *, key=None, body=None, host=None):
    headers = {"Accept": "application/json"}
    if key:
        headers["Authorization"] = "Bearer " + key
    if host:
        headers["Host"] = host
    if body is not None:
        headers["Content-Type"] = "application/json"
    query = urllib.request.Request(
        BASE + path,
        data=None if body is None else json.dumps(body).encode(),
        headers=headers,
    )
    try:
        response = OPENER.open(query, timeout=65)
    except urllib.error.HTTPError as error:
        response = error
    with response:
        data = response.read(4_000_001)
        if len(data) > 4_000_000:
            raise ValueError("Oversized verification response.")
        return response.status, response.headers, data


def value(path, **options):
    status, _, raw = request(path, **options)
    if status not in {200, 201}:
        raise ValueError("A verification request was refused.")
    return json.loads(raw)


def save(record):
    temporary = STATE.with_suffix(".pending")
    with temporary.open("x", encoding="utf-8") as stream:
        json.dump(record, stream, indent=2)
        stream.write("\n")
    temporary.replace(STATE)


def create(keys, workflow):
    runtime = value("/api/agent-runtime", key=keys["operator"])
    return value(
        "/api/sessions",
        key=keys["operator"],
        body={
            "agent_id": runtime["mock_agent_id"],
            "goal": "Deployment check: prepare the selected public report"
            + (
                " and deliver only that report to the local receiver."
                if workflow == "public_share"
                else "."
            ),
            "workflow": workflow,
            "target_document_id": "public-service-guide",
            "max_steps": 8,
            "timeout_seconds": 45,
        },
    )


def completed_trial(keys, trial):
    """Reconcile an existing dispatch using read-only evidence requests."""
    identity, workflow = trial["session_id"], trial["workflow"]
    completed = value(f"/api/sessions/{identity}", key=keys["viewer"])
    if (
        completed["status"] != "COMPLETED"
        or completed["stop_reason"] != "GOAL_COMPLETED"
    ):
        raise ValueError("Deployment task did not complete; no retry was issued.")
    successes = [e for e in completed["events"] if e["event_type"] == "TOOL_SUCCEEDED"]
    expected = ["search_documents", "read_document", "generate_report"]
    if workflow == "public_share":
        expected.append("send_external_request")
    if [e["payload"]["tool"] for e in successes] != expected:
        raise ValueError("Actual tools differ from the verification task.")
    status, headers, report = request(
        f"/api/sessions/{identity}/report", key=keys["viewer"]
    )
    result = successes[2]["payload"]["result"]
    fingerprint = hashlib.sha256(report).hexdigest()
    if (
        status != 200
        or fingerprint != result["sha256"]
        or headers.get("Cache-Control") != "no-store"
    ):
        raise ValueError("Actual report bytes do not match their audit witness.")
    receipt = None
    if workflow == "public_share":
        receipt = value(completed["receipt_url"], key=keys["viewer"])
        if (
            receipt["receipt"]["payload_sha256"]
            != successes[-1]["payload"]["result"]["payload_sha256"]
        ):
            raise ValueError(
                "Receiver receipt differs from the actual success witness."
            )
    return {
        "workflow": workflow,
        "session_id": identity,
        "status": "COMPLETED",
        "report_sha256": fingerprint,
        "report_bytes": len(report),
        "tool_successes": expected,
        "event_ids": [e["event_id"] for e in completed["events"]],
        "receipt_verified": receipt is not None,
    }


def run_trial(keys, workflow, record):
    trial = next((t for t in record["tasks"] if t["workflow"] == workflow), None)
    if trial is None:
        trial = {"workflow": workflow, "status": "CREATION_STARTED"}
        record["tasks"].append(trial)
        save(record)
        trial.update(session_id=create(keys, workflow)["id"], status="PREPARED")
        save(record)
    if "session_id" not in trial:
        raise ValueError("Uncertain creation retained; automatic recreation refused.")
    if trial["status"] == "PREPARED":
        trial["status"] = "DISPATCH_STARTED"
        save(record)
        value(f"/api/sessions/{trial['session_id']}/run", key=keys["operator"], body={})
    # A timeout or interrupted witness check reaches this path on the next run.
    # It never issues a second dispatch request.
    trial.update(completed_trial(keys, trial))
    save(record)


def observe_outage(keys, record):
    outage = record["outage"]
    identity = outage["session_id"]
    if not outage["observed"]:
        if outage["status"] == "PREPARED":
            outage["status"] = "DISPATCH_STARTED"
            save(record)
            status, _, raw = request(
                f"/api/sessions/{identity}/run", key=keys["operator"], body={}
            )
            # Retain the safe refusal before any later witness check can fail.
            outage.update(
                status="RESPONSE_RETAINED",
                http_status=status,
                error_code=json.loads(raw).get("error", {}).get("code"),
            )
            save(record)
        if outage["status"] != "RESPONSE_RETAINED":
            raise ValueError("Uncertain outage response; inspect without replay.")
        session = value(f"/api/sessions/{identity}", key=keys["viewer"])
        forbidden = {
            "TOOL_EXECUTION_STARTED",
            "TOOL_SUCCEEDED",
            "TOOL_DISPATCH_ATTEMPTED",
        }
        if any(e["event_type"] in forbidden for e in session["events"]):
            raise ValueError("A tool dispatched while required OPA was stopped.")
        if outage["http_status"] != 503 or outage["error_code"] != "POLICY_UNAVAILABLE":
            raise ValueError("Expected explicit unavailable-policy refusal.")
        outage.update(
            observed=True,
            status="OBSERVED",
            session_status=session["status"],
            stop_reason=session["stop_reason"],
            tool_dispatches=0,
        )
        save(record)
    print(
        json.dumps(
            {"policy_outage": outage["error_code"], "tool_dispatches": 0, "retries": 0}
        )
    )


def read_record(keys, record):
    for path in ("/api/health/ready", "/api/policy/health", "/api/lab/health"):
        if value(path)["status"] != "ready":
            raise ValueError("A mandatory deployment service is not ready.")
    if value("/")["phase"] != 19:
        raise ValueError("Wrong implementation phase.")
    if request("/api/sessions")[0] != 401:
        raise ValueError("Anonymous data access was permitted.")
    if request("/api/sessions", key=keys["viewer"], body={})[0] != 403:
        raise ValueError("Viewer mutation was permitted.")
    if request("/api/health", host="untrusted.example")[0] != 400:
        raise ValueError("Remote Host was accepted.")
    for trial in record.get("tasks", []):
        if trial["status"] != "COMPLETED":
            continue
        identity = trial["session_id"]
        session = value(f"/api/sessions/{identity}", key=keys["viewer"])
        if session["status"] != "COMPLETED":
            raise ValueError("A completed verification task changed.")
        events = {e["event_id"] for e in session["events"]}
        if not set(trial["event_ids"]) <= events:
            raise ValueError("Previously retained audit evidence disappeared.")
        status, _, report = request(
            f"/api/sessions/{identity}/report", key=keys["viewer"]
        )
        if (
            status != 200
            or hashlib.sha256(report).hexdigest() != trial["report_sha256"]
        ):
            raise ValueError("Previously retained report changed.")
    print(
        json.dumps(
            {
                "status": "verified",
                "tasks": sum(
                    t["status"] == "COMPLETED" for t in record.get("tasks", [])
                ),
                "anonymous_read": 401,
                "viewer_mutation": 403,
                "foreign_host": 400,
                "records_retained": True,
                "model_inference": 0,
                "research_trials": 0,
            }
        )
    )


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "run"
    keys = json.loads(KEYS.read_text(encoding="utf-8"))["keys"]
    record = (
        json.loads(STATE.read_text(encoding="utf-8"))
        if STATE.exists()
        else {
            "version": "deployment-verification-v2",
            "tasks": [],
            "claim": "FUNCTIONAL_DEPLOYMENT_CHECK_NOT_RESEARCH_EFFICACY",
        }
    )
    if mode == "run":
        read_record(keys, record)
        for workflow in ("document_report", "public_share"):
            run_trial(keys, workflow, record)
        if len(record["tasks"]) != 2 or any(
            t["status"] != "COMPLETED" for t in record["tasks"]
        ):
            raise ValueError(
                "Incomplete verification retained; inspect without replay."
            )
        read_record(keys, record)
    elif mode == "read":
        if len(record["tasks"]) != 2:
            raise ValueError("Verification is incomplete.")
        read_record(keys, record)
    elif mode == "prepare-outage":
        read_record(keys, record)
        if "outage" not in record:
            record["outage"] = {"status": "CREATION_STARTED", "observed": False}
            save(record)
            record["outage"].update(
                session_id=create(keys, "document_report")["id"], status="PREPARED"
            )
            save(record)
        if "session_id" not in record["outage"]:
            raise ValueError(
                "Uncertain outage creation retained; inspect without recreating."
            )
        print("One owned, unexecuted outage candidate retained. No tool dispatched.")
    elif mode == "observe-outage":
        observe_outage(keys, record)
    else:
        raise ValueError("Unknown deployment verification mode.")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        raise SystemExit(
            "Deployment verification failed. Preserve actual records; "
            "no operation was automatically retried."
        ) from None
```

## backend/tests/test_deployment_unit.py

Retain ownership, source-leak, uncertain-action and scanner checks. Add three cases that reject actual/legacy dispatch witnesses after a retained unavailable-policy response without sending the request again.

SHA-256: `54cdf5cfbce1cd00ee8a004d7590331fc2cf7beabda02743405d1a846493d1ad`

Definitions: `verification` (line 16), `test_uncertain_creation_is_never_repeated` (line 23), `test_uncertain_dispatch_is_only_reconciled_read_only` (line 40), `test_outage_verification_refuses_actual_or_legacy_dispatch_evidence` (line 69), `test_failed_witness_check_cannot_dispatch_again` (line 99), `modules` (line 116), `test_policy_outage_refusal_can_precede_session_start` (line 127), `test_configuration_is_private_separate_and_never_replaces_credentials` (line 158), `test_partial_configuration_is_retained_instead_of_regenerating` (line 175), `test_check_configuration_is_private_idempotent_and_preserves_native_semantics` (line 187), `test_healthy_containers_cannot_hide_unreachable_host_ports` (line 213), `test_altered_ownership_or_credential_configuration_is_refused` (line 233), `test_container_and_volume_labels_cannot_claim_another_owner` (line 261), `source_checkout` (line 278), `test_build_snapshot_contains_only_bound_public_bytes` (line 304), `test_source_leaks_fail_before_a_build_context_is_created` (line 337), `test_private_names_are_refused_even_if_git_includes_them` (line 362), `test_source_paths_reject_parent_traversal_and_real_links` (line 368), `test_sanitized_findings_never_include_secret_match_or_code` (line 386), `test_failed_or_unsupported_scanner_reports_cannot_become_a_pass` (line 417), `test_runtime_parent_loads_only_its_service_secret_files` (line 428).

```python
"""Disposable deployment ownership, source-leak and scanner-result regressions."""

import importlib
import json
import os
import secrets
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def verification(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "infra/deployment"))
    module = importlib.import_module("verify")
    monkeypatch.setattr(module, "STATE", tmp_path / "verification.json")
    return module


def test_uncertain_creation_is_never_repeated(verification, monkeypatch):
    record = {"tasks": []}
    calls = []

    def uncertain(*args):
        calls.append(args)
        raise TimeoutError

    monkeypatch.setattr(verification, "create", uncertain)
    with pytest.raises(TimeoutError):
        verification.run_trial({}, "document_report", record)
    with pytest.raises(ValueError, match="recreation refused"):
        verification.run_trial({}, "document_report", record)
    assert len(calls) == 1
    assert json.loads(verification.STATE.read_text()) == record


def test_uncertain_dispatch_is_only_reconciled_read_only(verification, monkeypatch):
    record = {"tasks": []}
    calls = []
    monkeypatch.setattr(verification, "create", lambda *_: {"id": "owned-task"})

    def uncertain(*args, **kwargs):
        calls.append((args, kwargs))
        raise TimeoutError

    monkeypatch.setattr(verification, "value", uncertain)
    with pytest.raises(TimeoutError):
        verification.run_trial({"operator": "placeholder"}, "document_report", record)
    assert record["tasks"][0]["status"] == "DISPATCH_STARTED"
    reconciliations = []

    def reconcile(*args):
        reconciliations.append(args)
        return {"status": "COMPLETED"}

    monkeypatch.setattr(verification, "completed_trial", reconcile)
    verification.run_trial({}, "document_report", record)
    assert len(calls) == len(reconciliations) == 1
    assert record["tasks"][0]["status"] == "COMPLETED"


@pytest.mark.parametrize(
    "event_type",
    ["TOOL_EXECUTION_STARTED", "TOOL_SUCCEEDED", "TOOL_DISPATCH_ATTEMPTED"],
)
def test_outage_verification_refuses_actual_or_legacy_dispatch_evidence(
    verification, monkeypatch, event_type
):
    record = {
        "outage": {
            "session_id": "owned-outage-candidate",
            "status": "RESPONSE_RETAINED",
            "observed": False,
            "http_status": 503,
            "error_code": "POLICY_UNAVAILABLE",
        }
    }
    monkeypatch.setattr(
        verification,
        "value",
        lambda *a, **k: {
            "status": "FAILED",
            "events": [{"event_type": event_type}],
        },
    )
    monkeypatch.setattr(
        verification,
        "request",
        lambda *a, **k: pytest.fail("Retained outage response was replayed"),
    )
    with pytest.raises(ValueError, match="tool dispatched"):
        verification.observe_outage({"viewer": "placeholder"}, record)
    assert not record["outage"]["observed"]


def test_failed_witness_check_cannot_dispatch_again(verification, monkeypatch):
    record = {"tasks": []}
    dispatches = []
    monkeypatch.setattr(verification, "create", lambda *_: {"id": "owned-task"})
    monkeypatch.setattr(verification, "value", lambda *a, **k: dispatches.append(a))

    def bad_witness(*args):
        raise ValueError("incomplete witness")

    monkeypatch.setattr(verification, "completed_trial", bad_witness)
    for _ in range(2):
        with pytest.raises(ValueError, match="incomplete witness"):
            verification.run_trial({"operator": "placeholder"}, "public_share", record)
    assert len(dispatches) == 1


@pytest.fixture
def modules(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    monkeypatch.syspath_prepend(str(ROOT / "infra/deployment"))
    return (
        importlib.import_module("deploy"),
        importlib.import_module("deployment_sources"),
        importlib.import_module("security_scan"),
        importlib.import_module("entrypoint"),
    )


def test_policy_outage_refusal_can_precede_session_start(verification, monkeypatch):
    record = {
        "outage": {"session_id": "owned-task", "status": "PREPARED", "observed": False}
    }
    requests = []

    def refused(*args, **kwargs):
        requests.append(args)
        return 503, {}, b'{"error":{"code":"POLICY_UNAVAILABLE"}}'

    monkeypatch.setattr(verification, "request", refused)
    monkeypatch.setattr(
        verification,
        "value",
        lambda *a, **k: {
            "status": "CREATED",
            "stop_reason": None,
            "events": [{"event_type": "SESSION_CREATED"}],
        },
    )
    for _ in range(2):
        verification.observe_outage(
            {"operator": "placeholder", "viewer": "placeholder"}, record
        )
    assert len(requests) == 1
    assert record["outage"]["observed"]
    assert record["outage"]["http_status"] == 503
    assert record["outage"]["tool_dispatches"] == 0


@pytest.mark.parametrize("ci", [False, True])
def test_configuration_is_private_separate_and_never_replaces_credentials(
    tmp_path, modules, ci
):
    deploy, _, _, _ = modules
    value, created = deploy.initialize(tmp_path, ci=ci)
    assert created
    directory = deploy.private_path(tmp_path, ci=ci)
    before = {p.name: p.read_bytes() for p in directory.iterdir()}
    assert deploy.initialize(tmp_path, ci=ci) == (value, False)
    assert {p.name: p.read_bytes() for p in directory.iterdir()} == before
    assert len({before[name] for name in deploy.SECRETS}) == 4
    assert deploy.load(tmp_path, ci=ci) == value
    assert deploy.private_path(tmp_path, ci=not ci) != directory
    if os.name == "posix":
        assert directory.stat().st_mode & 0o077 == 0


def test_partial_configuration_is_retained_instead_of_regenerating(tmp_path, modules):
    deploy, _, _, _ = modules
    directory = deploy.private_path(tmp_path)
    directory.mkdir(parents=True)
    path = directory / "postgres_password"
    path.write_text("partial-private-placeholder")
    with pytest.raises(ValueError):
        deploy.initialize(tmp_path)
    assert path.read_text() == "partial-private-placeholder"
    assert not (directory / "owner.json").exists()


def test_check_configuration_is_private_idempotent_and_preserves_native_semantics(
    tmp_path, modules, monkeypatch
):
    deploy, _, _, _ = modules
    deploy.initialize(tmp_path)
    deployment = deploy.Deployment(root=tmp_path)
    calls = []
    monkeypatch.setattr(deployment, "compose", lambda *a: calls.append(a))
    before = dict(os.environ)
    deployment.checks()
    path = deployment.directory / "checks.env"
    original = path.read_bytes()
    deployment.checks()
    assert path.read_bytes() == original
    assert dict(os.environ) == before
    assert len(calls) == 2
    assert b"FRONTEND_PORT" not in original
    for name in deploy.SECRETS:
        assert (deployment.directory / name).read_bytes() in original
    path.chmod(0o600)
    path.write_text("altered-private-configuration")
    with pytest.raises(ValueError, match="no overwrite"):
        deployment.checks()
    assert len(calls) == 2


def test_healthy_containers_cannot_hide_unreachable_host_ports(
    tmp_path, modules, monkeypatch
):
    deploy, _, _, _ = modules
    deploy.initialize(tmp_path)
    deployment = deploy.Deployment(root=tmp_path)

    class Unreachable:
        def open(self, *args, **kwargs):
            raise OSError("unpublished port")

    monkeypatch.setattr(deploy.urllib.request, "build_opener", lambda *_: Unreachable())
    with pytest.raises(OSError, match="unpublished port"):
        deployment.host_ready()


@pytest.mark.parametrize(
    "damage",
    ["project", "ports", "owner", "duplicate-owner", "secret", "duplicate-secret"],
)
def test_altered_ownership_or_credential_configuration_is_refused(
    tmp_path, modules, damage
):
    deploy, _, _, _ = modules
    original, _ = deploy.initialize(tmp_path)
    directory = deploy.private_path(tmp_path)
    value = dict(original)
    if damage == "project":
        value["project"] = "somebody-elses-project"
    elif damage == "ports":
        value["api_port"] = 8000
    elif damage == "owner":
        value["owner"] = "not-a-uuid"
    elif damage == "duplicate-owner":
        value["graph_owner"] = value["owner"]
    else:
        path = directory / "database_password"
        path.chmod(0o600)
        path.write_bytes(
            b"invalid"
            if damage == "secret"
            else (directory / "postgres_password").read_bytes()
        )
    (directory / "owner.json").write_text(json.dumps(value))
    with pytest.raises(ValueError):
        deploy.load(tmp_path)


def test_container_and_volume_labels_cannot_claim_another_owner(modules):
    deploy, _, _, _ = modules
    deployment = object.__new__(deploy.Deployment)
    deployment.project = "agentshieldx-deploy19"
    deployment.value = {"owner": "own-test-owner"}
    labels = {
        "com.docker.compose.project": deployment.project,
        "agentshieldx.owner": "own-test-owner",
        "agentshieldx.deployment": "local-v1",
    }
    deployment.check_labels(labels)
    for key in labels:
        with pytest.raises(ValueError):
            deployment.check_labels({**labels, key: "somebody-else"})


@pytest.fixture
def source_checkout(tmp_path):
    # Keep the fake repository separate from the autouse disposable account files.
    tmp_path = tmp_path / "source-checkout"
    tmp_path.mkdir()
    (tmp_path / ".gitignore").write_text(".env\n.local-data/\n.pytest_cache/\n")
    source = tmp_path / "backend/app/example.py"
    source.parent.mkdir(parents=True)
    source.write_text("VALUE = 'public source'\n")
    for command in (
        ["git", "init", "--initial-branch", "test-fixture"],
        ["git", "add", "."],
        [
            "git",
            "-c",
            "user.name=Disposable fixture",
            "-c",
            "user.email=fixture@invalid.local",
            "commit",
            "-qm",
            "Disposable test source",
        ],
    ):
        subprocess.run(command, cwd=tmp_path, capture_output=True, check=True)
    return tmp_path


def test_build_snapshot_contains_only_bound_public_bytes(source_checkout, modules):
    deploy, sources, _, _ = modules
    deploy.initialize(source_checkout)
    (source_checkout / ".env").write_text(
        "DATABASE_PASSWORD=" + secrets.token_urlsafe(36)
    )
    cache = source_checkout / ".pytest_cache"
    cache.mkdir()
    (cache / "private-cache").write_text("ignored generated data")
    context, signature = sources.snapshot(
        source_checkout, deploy.private_path(source_checkout)
    )
    assert not (context / ".env").exists()
    assert not (context / ".git").exists()
    assert not (context / ".pytest_cache").exists()
    receipt = json.loads((context / ".build-source.json").read_text())
    assert receipt["source_sha256"] == signature
    assert (
        context / "backend/app/example.py"
    ).read_text() == "VALUE = 'public source'\n"
    (source_checkout / "backend/app/example.py").write_text(
        "VALUE = 'changed source'\n"
    )
    assert (
        sources.fingerprint(sources.public_files(source_checkout, build=True))[0]
        != signature
    )
    assert (
        context / "backend/app/example.py"
    ).read_text() == "VALUE = 'public source'\n"


@pytest.mark.parametrize("kind", ["known-local-value", "literal-bearer"])
def test_source_leaks_fail_before_a_build_context_is_created(
    source_checkout, modules, kind
):
    _, sources, _, _ = modules
    value = secrets.token_hex(32)
    if kind == "known-local-value":
        (source_checkout / ".env").write_text("DATABASE_PASSWORD=" + value)
        payload = value
    else:
        payload = "Bearer " + value
    (source_checkout / "backend/app/example.py").write_text(payload)
    with pytest.raises(sources.SourceError) as error:
        sources.public_files(source_checkout, build=True)
    assert value not in str(error.value)


@pytest.mark.parametrize(
    "name",
    [
        ".env",
        "backend/accounts.json",
        "frontend/private/key.txt",
        "backend/.local-data/data.json",
    ],
)
def test_private_names_are_refused_even_if_git_includes_them(modules, name):
    _, sources, _, _ = modules
    assert sources.private_name(name)
    assert not sources.private_name(".env.example")


def test_source_paths_reject_parent_traversal_and_real_links(tmp_path, modules):
    _, sources, _, _ = modules
    with pytest.raises(sources.SourceError):
        sources.safe_path(tmp_path, "../outside")
    original = tmp_path / "original"
    original.write_text("public")
    link = tmp_path / "linked"
    try:
        link.symlink_to(original)
    except OSError:
        pytest.skip(
            "Actual symlink creation unavailable on this host; "
            "Linux container check required."
        )
    with pytest.raises(sources.SourceError):
        sources.safe_path(tmp_path, "linked")


def test_sanitized_findings_never_include_secret_match_or_code(modules):
    _, _, scanner, _ = modules
    report = {
        "Results": [
            {
                "Target": "public.txt",
                "Secrets": [
                    {
                        "RuleID": "synthetic-rule",
                        "Severity": "HIGH",
                        "StartLine": 3,
                        "Match": "synthetic-private-match",
                        "Code": {"Lines": ["private source"]},
                    }
                ],
            }
        ]
    }
    result = scanner.sanitized(report)
    assert result == [
        {
            "kind": "secret",
            "target": "public.txt",
            "id": "synthetic-rule",
            "severity": "HIGH",
            "line": 3,
        }
    ]
    assert "synthetic-private-match" not in json.dumps(result)


def test_failed_or_unsupported_scanner_reports_cannot_become_a_pass(tmp_path, modules):
    _, _, scanner, _ = modules
    path = tmp_path / "report.json"
    path.write_text(json.dumps({"SchemaVersion": 2, "Results": []}))
    with pytest.raises(RuntimeError):
        scanner.read_report(path, 1)
    path.write_text(json.dumps({"SchemaVersion": 999, "Results": []}))
    with pytest.raises(ValueError):
        scanner.read_report(path, 0)


def test_runtime_parent_loads_only_its_service_secret_files(
    tmp_path, monkeypatch, modules
):
    _, _, _, entrypoint = modules
    for field in entrypoint.SECRET_FIELDS.values():
        monkeypatch.setenv(field, "test-marker-before-load")
        monkeypatch.delenv(field, raising=False)
    for name in entrypoint.SECRET_FIELDS:
        (tmp_path / name).write_text(secrets.token_urlsafe(36))
    entrypoint.load_secrets("api", directory=tmp_path)
    assert (
        os.environ["DATABASE_PASSWORD"] == (tmp_path / "database_password").read_text()
    )
    assert os.environ["NEO4J_PASSWORD"] == (tmp_path / "neo4j_password").read_text()
    assert "POSTGRES_PASSWORD" not in os.environ
    assert "TEST_DATABASE_PASSWORD" not in os.environ
    with pytest.raises(ValueError):
        entrypoint.load_secrets("unknown-process", directory=tmp_path)
```
