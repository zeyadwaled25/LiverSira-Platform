"""Response compression (main.py): Brotli, gzip as the fallback, and never for compressed bodies."""

import gzip

import brotli
import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient  # noqa: E402
from test_cases import C1, C2, FakeModels, SECRET, client_for, post_case  # noqa: E402

from liversira_api.config import Settings  # noqa: E402
from liversira_api.main import create_app  # noqa: E402
from liversira_api.models import ImageAsset  # noqa: E402

BR, GZIP = {"Accept-Encoding": "br"}, {"Accept-Encoding": "gzip"}


def raw(client, url, headers):
    """The body as sent (not decoded), and the response."""
    with client.stream("GET", url, headers=headers) as r:
        return b"".join(r.iter_raw()), r


@pytest.fixture(scope="module")
def client():
    c = client_for()
    for i in range(6):
        assert post_case(c, C1 if i % 2 else C2, name=f"scan-{i}.png").status_code == 201
    return c


def test_large_json_is_brotli_when_accepted_and_the_same_after_decoding(client):
    plain, r = raw(client, "/api/cases", {"Accept-Encoding": "identity"})
    assert "content-encoding" not in r.headers and len(plain) > 1000
    body, r = raw(client, "/api/cases", BR)
    assert r.headers["content-encoding"] == "br" and "Accept-Encoding" in r.headers["vary"]
    assert brotli.decompress(body) == plain and len(body) < len(plain) / 2
    assert int(r.headers["content-length"]) == len(body)
    # The security headers are still there on a compressed answer.
    assert r.headers["x-content-type-options"] == "nosniff" and "content-security-policy" in r.headers


def test_gzip_is_the_fallback(client):
    plain, _ = raw(client, "/api/cases", {"Accept-Encoding": "identity"})
    body, r = raw(client, "/api/cases", GZIP)
    assert r.headers["content-encoding"] == "gzip" and gzip.decompress(body) == plain
    _, r = raw(client, "/api/cases", {"Accept-Encoding": "gzip, deflate, br"})
    assert r.headers["content-encoding"] == "br"  # Brotli wins when both are offered


def test_small_answers_are_not_compressed(client):
    body, r = raw(client, "/api/health", BR)
    assert "content-encoding" not in r.headers and body == b'{"status":"ok"}'


def test_case_images_are_never_compressed_and_stay_private(client):
    case_id = client.get("/api/cases").json()["items"][0]["id"]
    with client.app.state.database.sessions() as db:
        stored = db.query(ImageAsset).filter_by(case_id=case_id).one().data
    for headers in (BR, GZIP, {"Accept-Encoding": "gzip, br"}):
        body, r = raw(client, f"/api/cases/{case_id}/image", headers)
        assert "content-encoding" not in r.headers and body == stored  # byte for byte, not double-compressed
        assert r.headers["cache-control"] == "private, no-store"


def test_the_data_export_zip_is_not_compressed_again(client):
    body, r = raw(client, "/api/auth/me/export", BR)
    assert r.status_code == 200 and "content-encoding" not in r.headers and body[:2] == b"PK"


def test_web_app_text_is_compressed_and_its_images_and_fonts_are_not(tmp_path):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html><title>LiverSira</title>")
    script = "console.log('LiverSira');\n" * 200
    (dist / "assets" / "app-1234.js").write_text(script)
    (dist / "assets" / "inter-1234.woff2").write_bytes(b"wOF2" + bytes(range(256)) * 8)
    (dist / "assets" / "logo-1234.png").write_bytes(b"\x89PNG" + bytes(range(256)) * 8)
    web = TestClient(create_app(Settings(database_url="sqlite://", jwt_secret=SECRET, static_dir=dist),
                                FakeModels()))
    body, r = raw(web, "/assets/app-1234.js", BR)
    assert r.headers["content-encoding"] == "br" and brotli.decompress(body).decode() == script
    assert "immutable" in r.headers["cache-control"]
    for name in ("inter-1234.woff2", "logo-1234.png"):
        body, r = raw(web, f"/assets/{name}", BR)
        assert "content-encoding" not in r.headers and body == (dist / "assets" / name).read_bytes()
