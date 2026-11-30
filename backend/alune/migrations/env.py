"""Alembic environment: the engine of alune/db.py, the metadata of alune/models.py."""

from alembic import context

from alune import models  # noqa: F401  (registers the tables on Base.metadata)
from alune.db import Base, get_engine

target_metadata = Base.metadata


def run() -> None:
    engine = context.config.attributes.get("connection_engine") or get_engine()
    with engine.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            render_as_batch=connection.dialect.name == "sqlite",  # ALTER TABLE on SQLite
            compare_type=True,
        )
        with context.begin_transaction():
            context.run_migrations()


run()
