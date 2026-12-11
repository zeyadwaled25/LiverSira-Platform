"""Alembic environment: the API's own tables (``liversira_api.models``) and database URL."""

import os

from alembic import context

from liversira_api import models  # noqa: F401  (registers the tables)
from liversira_api.db import Base, make_engine

config = context.config
if config.config_file_name and not config.attributes.get("configured_logging"):
    from logging.config import fileConfig

    fileConfig(config.config_file_name, disable_existing_loggers=False)


def database_url() -> str:
    # A URL given by the caller (tests) wins; otherwise the same setting the API reads.
    return config.get_main_option("sqlalchemy.url") or os.environ.get(
        "LIVERSIRA_DATABASE_URL", "sqlite:///./liversira.db")


def configure_and_run(connection) -> None:
    context.configure(connection=connection, target_metadata=Base.metadata,
                      render_as_batch=connection.dialect.name == "sqlite", compare_type=True)
    # All pending migrations in one transaction: on PostgreSQL a failure leaves nothing half done.
    with context.begin_transaction():
        context.run_migrations()


def run_migrations() -> None:
    # liversira_api.migrate (the deploy) passes its own connection, already in a transaction and
    # holding the migration lock; the transaction is committed there.
    connection = config.attributes.get("connection")
    if connection is not None:
        configure_and_run(connection)
        return
    engine = make_engine(database_url())
    with engine.connect() as connection:
        configure_and_run(connection)
    engine.dispose()


run_migrations()
