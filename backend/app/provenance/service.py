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
