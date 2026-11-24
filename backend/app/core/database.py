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
