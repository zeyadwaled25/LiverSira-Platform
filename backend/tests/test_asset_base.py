"""Phase 6, item 17: the web app's hashed files may load from a CDN (ASSET_BASE_URL); off by default.

Unset, everything is as before: the same Content-Security-Policy, and the hashed files cached for a
year (immutable) while index.html is checked every time. Set, the CDN's origin is allowed for scripts,
styles, fonts and images only, and the hashed files say ``Access-Control-Allow-Origin: *`` so a CDN
can serve them from its own origin. The API, index.html and case images are untouched either way."""

import pytest

pytest.importorskip("fastapi")

from test_cases import C2, SECRET, FakeModels, client_for, post_case  # noqa: E402

from liversira_api.config import asset_origin, load_settings  # noqa: E402
from liversira_api.main import CSP, content_security_policy  # noqa: E402

CDN = "https://cdn.example.com"


@pytest.fixture
def dist(tmp_path):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html><title>LiverSira</title>")
    (dist / "assets" / "index-1234.js").write_text("console.log(1)")
    (dist / "assets" / "inter-1234.woff2").write_bytes(b"wOF2")
    (dist / "favicon.svg").write_text("<svg/>")
    return dist


def client_with(dist, **overrides):
    client = client_for(FakeModels(p1=True, c3_count="1"), static_dir=dist, **overrides)
    assert post_case(client, C2).status_code == 201
    return client


def directives(header: str) -> dict[str, str]:
    return {d.split(" ", 1)[0]: d.split(" ", 1)[1] for d in (p.strip() for p in header.split(";")) if d}


def test_the_setting_is_off_by_default_and_checked():
    assert load_settings({"LIVERSIRA_JWT_SECRET": SECRET}).asset_origin == ""
    settings = load_settings({"LIVERSIRA_JWT_SECRET": SECRET, "ASSET_BASE_URL": "https://CDN.example.com/liversira/"})
    assert settings.asset_origin == CDN  # the origin only: CSP takes origins
    assert asset_origin("http://localhost:9000/x") == "http://localhost:9000"
    for bad in ("cdn.example.com", "ftp://cdn.example.com", f"{CDN}/?v=1", f"{CDN}/#x", "https://u:p@cdn.example.com"):
        with pytest.raises(ValueError, match="ASSET_BASE_URL"):
            asset_origin(bad)


def test_unset_everything_is_served_as_before(dist):
    client = client_with(dist)
    index, asset, api = client.get("/"), client.get("/assets/index-1234.js"), client.get("/api/cases")
    assert index.headers["content-security-policy"] == CSP == content_security_policy("")
    assert index.headers["cache-control"] == "no-cache"
    assert asset.headers["cache-control"] == "public, max-age=31536000, immutable"
    for r in (index, asset, api, client.get("/favicon.svg")):
        assert "access-control-allow-origin" not in r.headers


def test_set_the_cdn_may_serve_the_hashed_files_and_nothing_else(dist):
    client = client_with(dist, asset_origin=CDN)
    csp = directives(client.get("/").headers["content-security-policy"])
    for name in ("script-src", "style-src", "font-src", "img-src"):
        assert csp[name].split()[:2] == ["'self'", CDN], name
    base = directives(CSP)
    for name in ("default-src", "connect-src", "media-src", "object-src", "base-uri", "form-action", "frame-ancestors"):
        assert csp[name] == base[name] and CDN not in csp[name], name  # API calls never go to the CDN
    for path in ("/assets/index-1234.js", "/assets/inter-1234.woff2"):
        r = client.get(path)
        assert r.headers["cache-control"] == "public, max-age=31536000, immutable"
        assert r.headers["access-control-allow-origin"] == "*"
    index = client.get("/cases/1")  # a route of the web app: index.html, checked every time
    assert index.headers["cache-control"] == "no-cache" and "access-control-allow-origin" not in index.headers
    assert "access-control-allow-origin" not in client.get("/favicon.svg").headers


def test_set_api_answers_and_case_images_stay_private(dist):
    client = client_with(dist, asset_origin=CDN)
    cases = client.get("/api/cases", headers={"Origin": CDN})
    assert cases.status_code == 200 and "access-control-allow-origin" not in cases.headers
    case_id = cases.json()["items"][0]["id"]
    image = client.get(f"/api/cases/{case_id}/image", headers={"Origin": CDN})
    assert image.status_code == 200 and image.headers["cache-control"] == "private, no-store"
    assert "access-control-allow-origin" not in image.headers
