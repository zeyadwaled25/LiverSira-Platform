"""Phase 5: the start-up log names the kind of database endpoint and the round trip to it."""

import pytest

from liversira_api.db import describe, make_engine, round_trip_ms
from liversira_api.migrate import upgrade_database


@pytest.mark.parametrize("url, expected", [
    ("postgresql://u:secret@ep-cool-1234-pooler.eu-central-1.aws.neon.tech/neondb?sslmode=require",
     "PostgreSQL, Neon pooled endpoint"),
    ("postgres://u:secret@ep-cool-1234.eu-central-1.aws.neon.tech/neondb",
     "PostgreSQL, Neon direct endpoint (the pooled one has -pooler in its host)"),
    ("postgresql://u:secret@localhost:5432/liversira", "PostgreSQL"),
    ("sqlite:///tmp/x.db", "sqlite"),
])
def test_describe_names_the_endpoint_and_never_the_password(url, expected):
    assert describe(url) == expected
    assert "secret" not in describe(url)


def test_round_trip_is_a_small_positive_number():
    engine = make_engine("sqlite://")
    with engine.connect() as connection:
        assert 0 <= round_trip_ms(connection) < 1000


def test_the_migration_prints_the_endpoint_and_the_round_trip(tmp_path, capsys):
    upgrade_database(f"sqlite:///{tmp_path / 'db.sqlite'}")
    out = capsys.readouterr().out
    assert "Database: sqlite; round trip" in out and "ms (median of 5 SELECT 1)" in out
