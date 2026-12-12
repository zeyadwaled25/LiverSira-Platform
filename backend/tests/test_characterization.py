"""Characterization tests: today's behaviour, locked before the audit plan's slices change the code.

``snapshots/`` holds the Case review documents of the MVP-1 design cases and the list of API routes,
as the code returned them at commit 4114e6d (before any slice). Later slices may only *add* to a
case (new keys) or to the routes; every value that was there must stay the same. To refresh a
snapshot on purpose: ``LIVERSIRA_UPDATE_SNAPSHOTS=1 pytest tests/test_characterization.py``.
"""

import json
import os
from pathlib import Path

import pytest

pytest.importorskip("fastapi")

from test_cases import C1, C2, C4, C6, UNCLEAR, FakeModels, post_case, client_for  # noqa: E402

from liversira_api.config import Settings  # noqa: E402
from liversira_api.main import create_app  # noqa: E402

SNAPSHOTS = Path(__file__).parent / "snapshots"
UPDATE = os.environ.get("LIVERSIRA_UPDATE_SNAPSHOTS") == "1"
SECRET = "test-secret-" + "0" * 32

DESIGN_CASES = {
    "c1_hcc_single_lesion": (dict(decision="HCC"), C1, True),
    "c2_multiple_lesions": (dict(decision="Hemangioma"), C2, True),
    "c4_report_no_lesion": (dict(decision="HCC", p1=False), C4, True),
    "c4_not_same_exam": (dict(decision="HCC", p1=False), C4, False),
    "c5_doppler_no_report": (dict(status="rejected"), None, True),
    "c6_not_mentioned": (dict(decision="Hemangioma", p1=False, c3_count="0"), C6, True),
    "unclear_wording": (dict(p1=True), UNCLEAR, True),
}


def contains(expected, actual, path="case") -> None:
    """Every key and value of ``expected`` is in ``actual`` (dicts may gain keys; lists must match)."""
    if isinstance(expected, dict):
        assert isinstance(actual, dict), f"{path}: was an object"
        for key, value in expected.items():
            assert key in actual, f"{path}.{key}: removed"
            contains(value, actual[key], f"{path}.{key}")
    elif isinstance(expected, list):
        assert isinstance(actual, list) and len(actual) == len(expected), f"{path}: list changed"
        for i, (e, a) in enumerate(zip(expected, actual)):
            contains(e, a, f"{path}[{i}]")
    else:
        assert actual == expected, f"{path}: {expected!r} became {actual!r}"


def check_snapshot(name: str, value) -> None:
    file = SNAPSHOTS / f"{name}.json"
    if UPDATE or not file.exists():
        file.write_text(json.dumps(value, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
        if not UPDATE:
            pytest.fail(f"{file.name} did not exist and was written: check it in")
    contains(json.loads(file.read_text(encoding="utf-8")), value)


@pytest.mark.parametrize("name", sorted(DESIGN_CASES))
def test_design_case_review_documents_keep_their_values(name):
    fake, report, same_exam = DESIGN_CASES[name]
    r = post_case(client_for(FakeModels(**fake)), report, same_exam)
    assert r.status_code == 201, r.text
    case = r.json()
    case.pop("id"), case.pop("created_at")
    check_snapshot(f"case_{name}", case)


def test_api_routes_are_kept():
    app = create_app(Settings(database_url="sqlite://", jwt_secret=SECRET), models=FakeModels())
    routes = sorted(f"{method.upper()} {path}" for path, ops in app.openapi()["paths"].items() for method in ops)
    file = SNAPSHOTS / "routes.json"
    if UPDATE or not file.exists():
        file.write_text(json.dumps(routes, indent=2) + "\n", encoding="utf-8")
    missing = set(json.loads(file.read_text(encoding="utf-8"))) - set(routes)
    assert not missing, f"routes removed: {sorted(missing)}"
