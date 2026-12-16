"""Database engine and sessions. SQLite for local development, PostgreSQL in production."""

from collections.abc import Iterator

import statistics
import time

from sqlalchemy import create_engine, make_url, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


class Base(DeclarativeBase):
    pass


def normalize_url(url: str) -> str:
    """Hosts such as Render and Heroku give ``postgres://`` URLs; SQLAlchemy wants ``postgresql+psycopg://``."""
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


def make_engine(url: str) -> Engine:
    url = normalize_url(url)
    kwargs = {"pool_pre_ping": True}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
        if url in ("sqlite://", "sqlite:///:memory:"):
            from sqlalchemy.pool import StaticPool

            kwargs["poolclass"] = StaticPool
    return create_engine(url, **kwargs)


def describe(url: str) -> str:
    """What the URL points at, without any secret: for the start-up log. Neon's pooled endpoints (PgBouncer)
    have ``-pooler`` in the host name; a direct endpoint opens one Postgres connection per pooled one."""
    parsed = make_url(normalize_url(url))
    if parsed.get_backend_name() != "postgresql":
        return parsed.get_backend_name()
    host = parsed.host or ""
    if host.endswith(".neon.tech"):
        return "PostgreSQL, Neon " + ("pooled endpoint" if "-pooler" in host.split(".")[0]
                                      else "direct endpoint (the pooled one has -pooler in its host)")
    return "PostgreSQL"


def round_trip_ms(connection, times: int = 5) -> float:
    """The median time of ``SELECT 1``: the network between this server and the database."""
    samples = []
    for _ in range(times):
        start = time.perf_counter()
        connection.execute(text("SELECT 1"))
        samples.append((time.perf_counter() - start) * 1000)
    return statistics.median(samples)


class Database:
    def __init__(self, url: str):
        self.engine = make_engine(url)
        self.sessions = sessionmaker(bind=self.engine, autoflush=False, expire_on_commit=False)

    def create_tables(self) -> None:
        from liversira_api import models  # noqa: F401  (registers the tables)

        Base.metadata.create_all(self.engine)

    def session(self) -> Iterator[Session]:
        with self.sessions() as session:
            yield session
