"""Deployment pieces: the database migrations and serving the built web app from the API."""

import os
from pathlib import Path

import pytest

pytest.importorskip("alembic")

from alembic import command  # noqa: E402
from alembic.autogenerate import compare_metadata  # noqa: E402
from alembic.config import Config  # noqa: E402
from alembic.migration import MigrationContext  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from alembic.script import ScriptDirectory  # noqa: E402
from sqlalchemy import inspect, text  # noqa: E402

from liversira_api import migrate, models  # noqa: E402, F401
from liversira_api.config import Settings, load_settings  # noqa: E402
from liversira_api.db import Base, make_engine  # noqa: E402
from liversira_api.main import create_app  # noqa: E402

BACKEND = Path(__file__).resolve().parents[1]
SECRET = "test-secret-" + "0" * 32


@pytest.fixture
def database_url(tmp_path):
    # CI also runs this against PostgreSQL (LIVERSIRA_TEST_DATABASE_URL); locally a temporary SQLite file.
    return os.environ.get("LIVERSIRA_TEST_DATABASE_URL") or f"sqlite:///{tmp_path / 'migrations.db'}"


def alembic_config(url: str) -> Config:
    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", url)
    config.attributes["configured_logging"] = True
    return config


def test_migrations_create_the_tables_the_models_describe(database_url):
    config = alembic_config(database_url)
    command.upgrade(config, "head")
    engine = make_engine(database_url)
    try:
        with engine.connect() as connection:
            diff = compare_metadata(MigrationContext.configure(connection, opts={"compare_type": True}),
                                    Base.metadata)
        assert diff == [], "models.py changed without a migration: alembic revision --autogenerate -m '...'"
        assert {"users", "cases", "predictions"} <= set(inspect(engine).get_table_names())
    finally:
        engine.dispose()
        command.downgrade(config, "base")


def test_the_api_starts_on_a_migrated_database(database_url):
    config = alembic_config(database_url)
    command.upgrade(config, "head")
    try:
        app = create_app(Settings(database_url=database_url, jwt_secret=SECRET), models=object())
        with TestClient(app) as client:
            r = client.post("/api/auth/register",
                            json={"email": "deploy@example.com", "full_name": "D", "password": "secret123"})
            assert r.status_code == 201, r.text
        app.state.database.engine.dispose()
    finally:
        command.downgrade(config, "base")


def test_every_migration_upgrades_downgrades_and_upgrades_again(database_url):
    # Each revision, one at a time: its downgrade undoes it cleanly, and it can be applied again.
    config = alembic_config(database_url)
    revisions = list(reversed(list(ScriptDirectory.from_config(config).walk_revisions())))
    try:
        for revision in revisions:
            command.upgrade(config, revision.revision)
            command.downgrade(config, revision.down_revision or "base")
            command.upgrade(config, revision.revision)
    finally:
        command.downgrade(config, "base")


def test_the_baseline_matches_the_first_migration(database_url):
    # migrate.BASELINE_TABLES must describe exactly what 0001 creates, or adopting would be wrong.
    config = alembic_config(database_url)
    command.upgrade(config, migrate.BASELINE)
    engine = make_engine(database_url)
    try:
        found = {name: {c["name"] for c in inspect(engine).get_columns(name)} for name in migrate.BASELINE_TABLES}
        assert found == migrate.BASELINE_TABLES
    finally:
        engine.dispose()
        command.downgrade(config, "base")


def version_of(url: str) -> str | None:
    engine = make_engine(url)
    try:
        with engine.connect() as connection:
            return migrate.current_revision(connection)
    finally:
        engine.dispose()


def test_upgrade_database_creates_an_empty_database_and_is_idempotent(database_url):
    try:
        assert migrate.upgrade_database(database_url) == migrate.head_revision()
        assert migrate.upgrade_database(database_url) == migrate.head_revision()  # nothing to do the 2nd time
        migrate.check_database_is_current(database_url)
    finally:
        command.downgrade(alembic_config(database_url), "base")


def test_upgrade_database_keeps_the_data_of_a_database_at_an_older_revision(database_url):
    # The deployed database: migrated before, with users and cases. A new deploy keeps every row.
    config = alembic_config(database_url)
    command.upgrade(config, migrate.BASELINE)
    engine = make_engine(database_url)
    try:
        with engine.begin() as connection:
            connection.execute(text("INSERT INTO users (email, full_name, password_hash, created_at) "
                                    "VALUES ('kept@example.com', 'K', 'x', CURRENT_TIMESTAMP)"))
        migrate.upgrade_database(database_url)
        assert version_of(database_url) == migrate.head_revision()
        with engine.connect() as connection:
            assert connection.execute(text("SELECT email FROM users")).scalars().all() == ["kept@example.com"]
    finally:
        engine.dispose()
        command.downgrade(config, "base")


def test_upgrade_database_adopts_tables_made_before_migrations(database_url):
    # Tables made by create_all (no alembic_version), as the first migration made them, with a user.
    config = alembic_config(database_url)
    command.upgrade(config, migrate.BASELINE)
    engine = make_engine(database_url)
    try:
        with engine.begin() as connection:
            connection.execute(text("DROP TABLE alembic_version"))
            connection.execute(text("INSERT INTO users (email, full_name, password_hash, created_at) "
                                    "VALUES ('old@example.com', 'O', 'x', CURRENT_TIMESTAMP)"))
        assert version_of(database_url) is None
        migrate.upgrade_database(database_url)
        assert version_of(database_url) == migrate.head_revision()
        with engine.connect() as connection:
            assert connection.execute(text("SELECT email FROM users")).scalars().all() == ["old@example.com"]
    finally:
        engine.dispose()
        command.downgrade(config, "base")


def test_upgrade_database_refuses_an_unknown_unversioned_schema(database_url):
    engine = make_engine(database_url)
    try:
        with engine.begin() as connection:
            connection.execute(text("CREATE TABLE users (id INTEGER PRIMARY KEY, name VARCHAR(10))"))
        with pytest.raises(RuntimeError, match="no migration history"):
            migrate.upgrade_database(database_url)
        assert {c["name"] for c in inspect(engine).get_columns("users")} == {"id", "name"}  # untouched
        assert not {"cases", "predictions"} & set(inspect(engine).get_table_names())
    finally:
        with engine.begin() as connection:
            connection.execute(text("DROP TABLE users"))
        engine.dispose()


def test_production_refuses_to_start_on_a_database_that_is_not_migrated(database_url):
    settings = Settings(environment="production", database_url=database_url, jwt_secret=SECRET)
    with pytest.raises(RuntimeError, match="liversira_api.migrate"):
        create_app(settings, models=object())
    assert "users" not in inspect(make_engine(database_url)).get_table_names()  # no create_all in production
    migrate.upgrade_database(database_url)
    try:
        app = create_app(settings, models=object())
        with TestClient(app) as client:
            assert client.get("/api/health").json() == {"status": "ok"}
        app.state.database.engine.dispose()
    finally:
        command.downgrade(alembic_config(database_url), "base")


@pytest.fixture
def web_client(tmp_path):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html><title>LiverSira</title>")
    (dist / "assets" / "app-1234.js").write_text("console.log(1)")
    (dist / "favicon.svg").write_text("<svg/>")
    (dist / "app" / "_expo" / "static" / "js").mkdir(parents=True)
    (dist / "app" / "index.html").write_text("<!doctype html><title>Phone app</title>")
    (dist / "app" / "_expo" / "static" / "js" / "entry-ab12.js").write_text("console.log(2)")
    (dist / "app" / "manifest.webmanifest").write_text('{"name": "LiverSira AI"}')
    (tmp_path / "secret.txt").write_text("outside")
    settings = Settings(database_url="sqlite://", jwt_secret=SECRET, static_dir=dist)
    return TestClient(create_app(settings, models=object()))


def test_web_app_is_served_next_to_the_api(web_client):
    assert web_client.get("/api/health").json() == {"status": "ok"}
    index = web_client.get("/")
    assert "LiverSira" in index.text and index.headers["cache-control"] == "no-cache"
    asset = web_client.get("/assets/app-1234.js")
    assert asset.text == "console.log(1)" and "immutable" in asset.headers["cache-control"]
    assert web_client.get("/favicon.svg").text == "<svg/>"


def test_web_app_routes_get_index_html(web_client):
    # React Router's own paths, opened directly or reloaded.
    for path in ("/history", "/cases/12", "/about"):
        r = web_client.get(path)
        assert r.status_code == 200 and "LiverSira" in r.text


def test_phone_app_is_served_under_app_with_its_own_routes(web_client):
    # The phone app's web version, added to an iPhone's home screen from Safari.
    for path in ("/app", "/app/", "/app/doctor/history", "/app/case/12"):
        r = web_client.get(path)
        assert r.status_code == 200 and "Phone app" in r.text and r.headers["cache-control"] == "no-cache"
    bundle = web_client.get("/app/_expo/static/js/entry-ab12.js")
    assert bundle.text == "console.log(2)" and "immutable" in bundle.headers["cache-control"]
    assert web_client.get("/app/manifest.webmanifest").json() == {"name": "LiverSira AI"}
    assert "LiverSira</title>" in web_client.get("/application").text  # only the /app folder, not a prefix


def test_unknown_api_paths_stay_404_and_files_outside_dist_are_not_served(web_client):
    r = web_client.get("/api/nope")
    assert r.status_code == 404 and r.headers["content-type"].startswith("application/json")
    assert "outside" not in web_client.get("/../secret.txt").text
    assert "outside" not in web_client.get("/%2e%2e/secret.txt").text
    assert web_client.get("/docs").status_code == 200  # FastAPI's docs still win


def test_image_device_setting():
    # The Hugging Face Space sets "cpu": on ZeroGPU torch reports a CUDA device it cannot use outside @spaces.GPU.
    assert load_settings({}).image_device is None
    assert load_settings({"LIVERSIRA_IMAGE_DEVICE": "cpu"}).image_device == "cpu"


def test_static_dir_setting():
    assert load_settings({}).static_dir is None
    assert load_settings({"LIVERSIRA_STATIC_DIR": "/app/web"}).static_dir == Path("/app/web")


def test_missing_build_fails_at_start(tmp_path):
    with pytest.raises(RuntimeError, match="index.html"):
        create_app(Settings(database_url="sqlite://", jwt_secret=SECRET, static_dir=tmp_path), models=object())
