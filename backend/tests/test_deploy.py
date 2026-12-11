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
from sqlalchemy import inspect  # noqa: E402

from liversira_api import models  # noqa: E402, F401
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


@pytest.fixture
def web_client(tmp_path):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html><title>LiverSira</title>")
    (dist / "assets" / "app-1234.js").write_text("console.log(1)")
    (dist / "favicon.svg").write_text("<svg/>")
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
