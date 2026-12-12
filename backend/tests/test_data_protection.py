"""Slice 2: metadata stripping, the data attestation, retention, account export and deletion."""

import io
import zipfile
from datetime import datetime, timedelta, timezone

import pytest

pytest.importorskip("fastapi")

from PIL import Image  # noqa: E402
from sqlalchemy import select  # noqa: E402
from test_cases import C1, FakeModels, client_for, post_case, scan_bytes  # noqa: E402

from liversira_api.models import AIInference, Case, ImageAsset, User  # noqa: E402
from liversira_api.retention import RetentionWorker, backfill_expiry, purge_expired  # noqa: E402
from liversira_api.storage import strip_metadata  # noqa: E402

PASSWORD = "secret123"


def jpeg_with_exif() -> bytes:
    image = Image.open(io.BytesIO(scan_bytes())).convert("RGB")
    exif = Image.Exif()
    exif[0x010E] = "Patient: Zakaria Fathy"  # ImageDescription
    exif[0x0112] = 6  # Orientation: rotate 90
    buf = io.BytesIO()
    image.save(buf, format="JPEG", exif=exif, quality=95)
    return buf.getvalue()


def png_with_text() -> bytes:
    from PIL.PngImagePlugin import PngInfo

    info = PngInfo()
    info.add_text("Comment", "MRN 99812")
    buf = io.BytesIO()
    Image.open(io.BytesIO(scan_bytes())).save(buf, format="PNG", pnginfo=info)
    return buf.getvalue()


def db_of(client):
    return client.app.state.database.sessions()


def test_strip_metadata_removes_exif_and_applies_the_orientation():
    original = Image.open(io.BytesIO(jpeg_with_exif()))
    stored, width, height = strip_metadata(original)
    clean = Image.open(io.BytesIO(stored))
    assert not clean.getexif() and "exif" not in clean.info
    assert (width, height) == (original.height, original.width) == clean.size  # rotated upright
    assert b"Zakaria" not in stored


def test_png_text_chunks_are_removed_and_pixels_kept():
    data = png_with_text()
    stored, _, _ = strip_metadata(Image.open(io.BytesIO(data)))
    assert b"MRN 99812" in data and b"MRN 99812" not in stored
    assert Image.open(io.BytesIO(stored)).tobytes() == Image.open(io.BytesIO(data)).tobytes()


def test_stored_image_has_no_metadata_and_keeps_the_original_hash():
    import hashlib

    client = client_for()
    data = png_with_text()
    r = client.post("/api/cases", files={"image": ("a.png", data, "image/png")},
                    data={"liver_confirmed": "true", "deidentified_confirmed": "true"})
    assert r.status_code == 201, r.text
    image = client.get(f"/api/cases/{r.json()['id']}/image").content
    assert b"MRN 99812" not in image
    with db_of(client) as db:
        asset = db.scalar(select(ImageAsset))
        case = db.scalar(select(Case))
        assert asset.original_sha256 == hashlib.sha256(data).hexdigest() == case.image_sha256
        assert asset.stored_sha256 == hashlib.sha256(image).hexdigest() and asset.metadata_stripped
        assert asset.uploaded_by_id == case.user_id and case.image_data is None
        assert case.data_attestation == "synthetic_or_deidentified:v1"


def test_identifiers_are_removed_from_the_report_automatically():
    client = client_for()
    report = ("Patient Name: Zakaria Fathy\nMRN: 99812345\nDOB: 12/03/1965\n" + C1 +
              "\nCall Mr. Omar Saleh on +20 100 123 4567.")
    r = post_case(client, report, deidentified=False)
    assert r.status_code == 201, r.text
    case = r.json()
    assert case["data_attestation"] == "report_rules_only:deid_rules_v2"
    assert case["deidentification"]["image_burned_in_text"] == "not_checked"
    assert case["same_exam_basis"] == {"same_exam": True, "source": "uploader_statement", "verified_by_system": False}
    assert case["deidentification"]["removed"] == {"name": 2, "id": 1, "date": 1, "phone": 1}
    with db_of(client) as db:
        stored = db.get(Case, case["id"]).report_text
    for secret in ("Zakaria", "Fathy", "99812345", "1965", "Omar", "123 4567"):
        assert secret not in stored
    assert "[NAME]" in stored and C1.splitlines()[0] in stored  # the findings are untouched
    # The findings read the same as without the identifiers.
    plain = post_case(client, C1).json()
    for field in ("lesion_mentioned", "lesion_count"):
        assert {k: v for k, v in case["report"][field].items() if k != "quote"} == \
            {k: v for k, v in plain["report"][field].items() if k != "quote"}
        quotes = [(r["report"][field]["quote"] or {}).get("text") for r in (case, plain)]
        assert quotes[0] == quotes[1]


def test_retention_sets_an_expiry_and_deletes_only_expired_cases():
    client = client_for(demo_retention_days=7)
    case = post_case(client, C1).json()
    expires = datetime.fromisoformat(case["expires_at"])
    created = datetime.fromisoformat(case["created_at"])
    assert timedelta(days=6, hours=23) < expires - created <= timedelta(days=7, seconds=1)
    assert client.get("/api/cases").json()["items"][0]["expires_at"]
    keep_id = post_case(client, None).json()["id"]
    with db_of(client) as db:
        db.get(Case, case["id"]).expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()
        assert purge_expired(db) == 1
        assert db.get(Case, case["id"]) is None and db.get(Case, keep_id) is not None
        assert db.scalars(select(AIInference).where(AIInference.case_id == case["id"])).all() == []
        assert db.scalars(select(ImageAsset).where(ImageAsset.case_id == case["id"])).all() == []


def test_no_retention_by_default_and_backfill():
    client = client_for()
    case = post_case(client, None).json()
    assert case["expires_at"] is None
    with db_of(client) as db:
        assert purge_expired(db) == 0
        assert backfill_expiry(db, 0) == 0
        assert backfill_expiry(db, 3) == 1
        assert db.get(Case, case["id"]).expires_at is not None


def test_the_worker_runs_once():
    client = client_for()
    post_case(client, None)
    worker = RetentionWorker(client.app.state.database)
    assert worker.run_once() == 0


def test_export_contains_only_the_users_own_data():
    client = client_for()
    case_id = post_case(client, C1).json()["id"]
    other = client_for()
    post_case(other, None)
    r = client.get("/api/auth/me/export")
    assert r.status_code == 200 and r.headers["content-type"] == "application/zip"
    z = zipfile.ZipFile(io.BytesIO(r.content))
    names = set(z.namelist())
    assert {"account.json", f"cases/{case_id}/case.json", f"cases/{case_id}/image.png", "predictions.json"} <= names
    assert len([n for n in names if n.endswith("case.json")]) == 1
    assert b"dana@example.com" in z.read("account.json")
    assert client.get("/api/auth/me/export", headers={"Authorization": ""}).status_code == 401


def test_account_deletion_needs_the_password_and_removes_everything():
    client = client_for()
    post_case(client, C1)
    r = client.request("DELETE", "/api/auth/me", json={"password": "wrong-one-1"})
    assert r.status_code == 401
    r = client.request("DELETE", "/api/auth/me", json={"password": PASSWORD})
    assert r.status_code == 204
    with db_of(client) as db:
        assert db.scalars(select(User)).all() == []
        assert db.scalars(select(Case)).all() == [] and db.scalars(select(ImageAsset)).all() == []
        assert db.scalars(select(AIInference)).all() == []
    assert client.get("/api/auth/me").status_code == 401


def test_closed_registration():
    client = client_for()
    from fastapi.testclient import TestClient

    from liversira_api.config import Settings
    from liversira_api.main import create_app

    closed = TestClient(create_app(Settings(database_url="sqlite://", jwt_secret="s" * 40,
                                            registration_open=False), FakeModels()))
    r = closed.post("/api/auth/register", json={"email": "x@example.com", "full_name": "X", "password": PASSWORD})
    assert r.status_code == 403
    assert client.get("/api/auth/me").status_code == 200


def test_migration_0003_copies_images_and_downgrade_restores_them(tmp_path):
    import os
    from pathlib import Path

    from alembic import command
    from alembic.config import Config
    from sqlalchemy import text

    from liversira_api.db import make_engine

    url = os.environ.get("LIVERSIRA_TEST_DATABASE_URL") or f"sqlite:///{tmp_path / 'assets.db'}"
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", url)
    config.attributes["configured_logging"] = True
    command.upgrade(config, "0002")
    import hashlib

    data = scan_bytes()
    engine = make_engine(url)
    try:
        with engine.begin() as c:
            c.execute(text("INSERT INTO users (id, email, full_name, password_hash, created_at) "
                           "VALUES (1, 'a@b.co', 'A', 'x', CURRENT_TIMESTAMP)"))
            c.execute(text("INSERT INTO cases (id, user_id, image_name, image_type, image_sha256, image_data, "
                           "same_exam, image_status, flag_count, flag_fields, content, created_at) VALUES "
                           "(1, 1, 'a.png', 'image/png', :sha, :data, false, 'ok', 0, '[]', '{}', CURRENT_TIMESTAMP)"),
                      {"sha": hashlib.sha256(data).hexdigest(), "data": data})
        command.upgrade(config, "0003")
        with engine.connect() as c:
            row = c.execute(text("SELECT data, original_sha256, metadata_stripped, uploaded_by_id "
                                 "FROM image_assets")).one()
        assert bytes(row[0]) == data and row[1] == hashlib.sha256(data).hexdigest() and not row[2] and row[3] == 1
        command.downgrade(config, "0002")
        with engine.connect() as c:
            assert bytes(c.execute(text("SELECT image_data FROM cases")).scalar_one()) == data
    finally:
        engine.dispose()
        command.downgrade(config, "base")
