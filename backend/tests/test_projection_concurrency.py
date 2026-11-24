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
