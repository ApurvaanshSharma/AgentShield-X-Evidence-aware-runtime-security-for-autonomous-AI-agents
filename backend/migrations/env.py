"""Run reviewed migrations using the migration role or the isolated test role."""

from alembic import context
from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool

from app.core.config import get_settings
from app.models import Base

config = context.config
target_metadata = Base.metadata


def run_on_connection(connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
        compare_server_default=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations() -> None:
    supplied = config.attributes.get("connection")
    if supplied is not None:
        run_on_connection(supplied)
        return
    target = context.get_x_argument(as_dictionary=True).get("database", "migration")
    if target not in {"migration", "test"}:
        raise ValueError(
            "Migrations require the migration role or isolated test target."
        )
    url = get_settings().database_url_for(target)
    if context.is_offline_mode():
        context.configure(
            url=url,
            target_metadata=target_metadata,
            literal_binds=True,
            dialect_opts={"paramstyle": "named"},
        )
        with context.begin_transaction():
            context.run_migrations()
        return
    engine = create_engine(
        url,
        poolclass=NullPool,
        hide_parameters=True,
        connect_args={"connect_timeout": 3, "options": "-c search_path=public"},
    )
    try:
        with engine.connect() as connection:
            run_on_connection(connection)
    finally:
        engine.dispose()


run_migrations()
