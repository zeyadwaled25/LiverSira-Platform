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


def run_migrations() -> None:
    engine = make_engine(database_url())
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=Base.metadata,
                          render_as_batch=connection.dialect.name == "sqlite", compare_type=True)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


run_migrations()
