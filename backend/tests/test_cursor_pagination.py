"""Cursor (keyset) pagination of GET /api/cases (Phase 5): the same cases in the same order as offset
pages, a place that holds when cases are added, and offset still working."""

import os

import pytest

pytest.importorskip("fastapi")

from sqlalchemy import create_engine, text  # noqa: E402

from liversira_api.db import normalize_url  # noqa: E402

from test_cases import C1, C2, C3_ONLY, C4, FakeModels, client_for, post_case  # noqa: E402

REPORTS = (C1, C3_ONLY, C2, C4)  # no flag, C3 count, review flag, critical flag


def empty_postgres(url: str) -> None:
    engine = create_engine(normalize_url(url))
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
    engine.dispose()


@pytest.fixture(scope="module")
def client():
    # CI also runs this on PostgreSQL (LIVERSIRA_TEST_DATABASE_URL), where the row-value comparison and
    # time zones differ from SQLite; locally an in-memory SQLite database.
    url = os.environ.get("LIVERSIRA_TEST_DATABASE_URL")
    if url:
        empty_postgres(url)
    client = client_for(FakeModels(p1=True, c3_count="1"), **({"database_url": url} if url else {}))
    for i in range(23):
        assert post_case(client, REPORTS[i % 4], same_exam=False, name=f"scan-{i}.png").status_code == 201
    # Ties on created_at: the id decides, in both directions of the walk.
    with client.app.state.database.engine.begin() as conn:
        conn.execute(text("UPDATE cases SET created_at = (SELECT created_at FROM cases WHERE id = 5) "
                          "WHERE id IN (5, 6, 7, 8, 9)"))
    yield client
    if url:
        client.app.state.database.engine.dispose()
        empty_postgres(url)


def walk(client, query: str, limit: int) -> list[int]:
    ids, cursor, pages = [], None, 0
    while True:
        page = client.get(f"/api/cases?{query}&limit={limit}" + (f"&cursor={cursor}" if cursor else "")).json()
        ids += [c["id"] for c in page["items"]]
        pages += 1
        cursor = page["next_cursor"]
        if cursor is None:
            return ids
        assert pages < 50


@pytest.mark.parametrize("query", ["sort=newest", "sort=priority", "sort=priority&flagged=true", "flagged=false",
                                   "q=scan-1"])
@pytest.mark.parametrize("limit", [1, 4, 10, 100])
def test_cursor_pages_hold_the_same_cases_in_the_same_order_as_one_page(client, query, limit):
    everything = client.get(f"/api/cases?{query}&limit=100").json()
    assert everything["next_cursor"] is None
    assert walk(client, query, limit) == [c["id"] for c in everything["items"]]


def test_the_cursor_keeps_its_place_when_a_case_is_added(client):
    first = client.get("/api/cases?limit=5").json()
    offset_next = [c["id"] for c in client.get("/api/cases?limit=5&offset=5").json()["items"]]
    new = post_case(client, C1, same_exam=False, name="new.png").json()["id"]
    try:
        by_cursor = client.get(f"/api/cases?limit=5&cursor={first['next_cursor']}").json()["items"]
        by_offset = client.get("/api/cases?limit=5&offset=5").json()["items"]
        assert [c["id"] for c in by_cursor] == offset_next  # the same next page as before
        assert by_offset[0]["id"] == first["items"][-1]["id"]  # offset repeats a case
    finally:
        assert client.delete(f"/api/cases/{new}").status_code == 204


def test_offset_still_works_and_also_gives_a_cursor(client):
    page = client.get("/api/cases?limit=10&offset=10").json()
    assert page["offset"] == 10 and len(page["items"]) == 10 and page["total"] == 23
    rest = client.get(f"/api/cases?limit=100&cursor={page['next_cursor']}").json()
    assert len(rest["items"]) == 3 and rest["next_cursor"] is None
    last = client.get("/api/cases?limit=10&offset=20").json()
    assert len(last["items"]) == 3 and last["next_cursor"] is None


@pytest.mark.parametrize("cursor", ["nonsense", "W10", "WyJuZXdlc3QiXQ", "eyJhIjogMX0"])
def test_a_cursor_that_is_not_one_is_422(client, cursor):
    r = client.get(f"/api/cases?cursor={cursor}")
    assert r.status_code == 422, r.text


def test_a_cursor_of_another_sort_or_with_an_offset_is_422(client):
    cursor = client.get("/api/cases?limit=2").json()["next_cursor"]
    assert client.get(f"/api/cases?sort=priority&cursor={cursor}").status_code == 422
    assert client.get(f"/api/cases?offset=2&cursor={cursor}").status_code == 422


def test_a_cursor_never_shows_another_doctors_cases(client):
    cursor = client.get("/api/cases?limit=2").json()["next_cursor"]
    r = client.post("/api/auth/register", json={"email": "other@example.com", "full_name": "Other",
                                                "password": "secret123"})
    headers = {"Authorization": f"Bearer {r.json()['access_token']}"}
    page = client.get(f"/api/cases?cursor={cursor}", headers=headers).json()
    assert page["items"] == [] and page["total"] == 0 and page["next_cursor"] is None
