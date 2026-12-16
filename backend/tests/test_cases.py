"""Cases (image + optional report) against the MVP-1 design's test cases C1-C6, with fake models.

The fake report model runs the real parser v1.2 and wires it like pipeline 1.2 (hybrid H), with a
fixed P1 presence and a fixed C3 count, so the field and flag logic sees realistic records.
"""

import io

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image  # noqa: E402

from liversira_api.cases import NO_LESION_MISMATCH, NOT_MENTIONED_NOTE, build_case  # noqa: E402
from liversira_api.config import Settings  # noqa: E402
from liversira_api.main import create_app  # noqa: E402
from liversira_api.services import ModelUnavailable, image_response, report_response  # noqa: E402
from liversira_ai.nlp.baseline import extract_liver_lesion_features_v1_2  # noqa: E402
from liversira_ai.nlp.liver_text import extract_liver_text  # noqa: E402
from liversira_ai.nlp.schemas.pipeline_schema import FLAG_SEVERITY  # noqa: E402

SECRET = "test-secret-" + "0" * 32

C1 = ("FINDINGS: Liver is coarse in echotexture with a nodular outline. A single 2.8 cm hypoechoic lesion is seen "
      "in segment VI. No ascites.\nIMPRESSION: Focal liver lesion in segment VI.")
C2 = ("FINDINGS: Liver is normal in size with homogeneous echotexture. Multiple well-defined hyperechoic lesions are "
      "seen in the right lobe, the largest measuring 1.6 cm in segment VII. Portal vein is patent. No biliary "
      "dilatation.\nIMPRESSION: Multiple hyperechoic focal liver lesions.")
C4 = ("FINDINGS: Liver is normal in size and echotexture. No focal liver lesion is seen. Gallbladder is unremarkable. "
      "No biliary dilatation. No ascites.\nIMPRESSION: Normal liver ultrasound.")
C6 = ("FINDINGS: Liver measures 14.5 cm in craniocaudal span. Echotexture is mildly increased, consistent with grade "
      "I fatty infiltration. Hepatic and portal veins are patent with normal flow direction. Gallbladder is "
      "unremarkable. Spleen is normal in size.\nIMPRESSION: Grade I fatty liver.")
UNCLEAR = "FINDINGS: The liver may contain a possible small lesion, cannot exclude."


def pipeline_record(liver_text: str, p1: bool, c3_count: str | None) -> dict:
    """What pipeline 1.2 returns for ``liver_text`` if P1 says ``p1`` and C3 says ``c3_count``."""
    parsed = extract_liver_lesion_features_v1_2(liver_text)
    reasons = [m["reason"] for m in parsed["missing_or_unclear"]
               if m["field"] in ("liver_lesions.lesion_count", "liver_lesions.has_lesion")]
    from_parser = parsed["has_lesion"] is False or parsed["lesion_count"] is not None
    count = "0" if parsed["has_lesion"] is False else (
        str(parsed["lesion_count"]) if parsed["lesion_count"] is not None else c3_count)
    source = "parser_v1_2" if from_parser else ("C3" if count is not None else None)
    wanted = "liver_lesions.has_lesion" if parsed["has_lesion"] is False else "liver_lesions.lesion_count"
    evidence = [{"target_field": "liver_lesions.lesion_count", "text": e["text"], "start": e["start"],
                 "end": e["end"]} for e in parsed["evidence"] if source == "parser_v1_2" and e["target_field"] == wanted]
    flags = []
    if count is not None and p1 != (count != "0"):
        flags.append("presence_count_conflict")
    if count is None:
        flags.append("count_abstained")
    if source == "C3" and reasons and reasons[0] == "unquantified":
        flags.append("unquantified_count_from_c3")
    if not liver_text:
        flags.append("empty_liver_text")
    flags = [{"code": c, "detail": c, "severity": FLAG_SEVERITY[c]} for c in flags]
    return {
        "liver_lesions": {"has_lesion": p1},
        "fields": [{"field": "presence", "status": "extracted", "value": p1, "score": 0.9 if p1 else 0.1,
                    "source": "P1"},
                   {"field": "count", "status": "extracted" if count else "abstained", "value": count,
                    "source": source, "reason": "explicit" if from_parser else "c3_fallback" if count else "unresolved"}],
        "evidence_spans": evidence, "review_flags": flags, "needs_review": bool(flags),
        "versions": {"pipeline": "1.2.0"}, "liver_described": bool(liver_text),
    }


class FakeModels:
    def __init__(self, decision="HCC", status="ok", p1=True, c3_count="2", report_available=True,
                 image_available=True):
        self.decision, self.status, self.p1, self.c3_count = decision, status, p1, c3_count
        self.report_available, self.image_available = report_available, image_available

    def predict_image(self, image):
        if not self.image_available:
            raise ModelUnavailable("seed0.pt is a Git LFS pointer")
        ok = self.status == "ok"
        return image_response({"status": self.status, "decision": self.decision if ok else None,
                               "p_hcc": (0.9 if self.decision == "HCC" else 0.1) if ok else None,
                               "threshold": 0.362, "colored_fraction": 0.0 if ok else 0.2,
                               "warning": None if ok else "colored", "note": "note"})

    def analyze_report(self, text):
        if not self.report_available:
            raise ModelUnavailable("NLP files missing")
        liver = extract_liver_text(text)
        return report_response(text, liver, pipeline_record(liver.text, self.p1, self.c3_count))

    def info(self):
        return []


def client_for(models=None, **overrides):
    settings = Settings(**{"database_url": "sqlite://", "jwt_secret": SECRET, "max_upload_mb": 2, **overrides})
    client = TestClient(create_app(settings, models or FakeModels()))
    r = client.post("/api/auth/register", json={"email": "dana@example.com", "full_name": "Dana",
                                                "password": "secret123"})
    client.headers["Authorization"] = f"Bearer {r.json()['access_token']}"
    return client


def image_bytes(fmt="PNG"):
    buf = io.BytesIO()
    Image.open(io.BytesIO(scan_bytes())).save(buf, format=fmt)
    return buf.getvalue()


def post_case(client, report=None, same_exam=True, fmt="PNG", name="scan.png", liver_confirmed=True,
              deidentified=True):
    data = {"same_exam": str(same_exam).lower(), "liver_confirmed": str(liver_confirmed).lower(),
            "deidentified_confirmed": str(deidentified).lower()}
    if report is not None:
        data["report_text"] = report
    return client.post("/api/cases", files={"image": (name, image_bytes(fmt), "image/png")}, data=data)


def run(models, report, same_exam=True):
    r = post_case(client_for(models), report, same_exam)
    assert r.status_code == 201, r.text
    return r.json()


# ── the design's test cases ───────────────────────────────────

def test_c1_hcc_single_lesion_no_flags():
    case = run(FakeModels("HCC"), C1)
    assert case["image"]["message"] == "The research model classified this image as HCC-like."
    assert case["image"]["model_details"].startswith("CV C2")
    report = case["report"]
    assert report["lesion_mentioned"]["state"] == "inferred" and report["lesion_mentioned"]["value"] == "Yes"
    count = report["lesion_count"]
    assert count["state"] == "value" and count["value"] == "1"
    assert count["quote"]["text"] == "A single 2.8 cm hypoechoic lesion"
    assert C1[count["quote"]["start"]:count["quote"]["end"]] == count["quote"]["text"]
    assert case["flags"] == [] and case["compared"] is True


def test_c2_multiple_lesions_give_no_count_and_one_flag():
    case = run(FakeModels("Hemangioma"), C2)
    assert case["image"]["label"] == "hemangioma-like"
    assert case["report"]["lesion_count"]["state"] == "not_stated"
    assert case["report"]["lesion_count"]["value"] is None
    assert [(f["field"], f["field_name"]) for f in case["flags"]] == [("lesion_count", "Number of lesions")]
    assert "multiple" in case["flags"][0]["message"]


def test_c4_report_says_no_lesion_is_flagged_against_the_image():
    case = run(FakeModels("HCC", p1=False), C4)
    mention = case["report"]["lesion_mentioned"]
    assert mention["state"] == "stated_absent"
    assert mention["quote"]["text"] == "No focal liver lesion is seen."
    assert case["report"]["lesion_count"] is None
    assert [f["message"] for f in case["flags"]] == [NO_LESION_MISMATCH]


def test_c4_without_same_exam_is_not_compared():
    case = run(FakeModels("HCC", p1=False), C4, same_exam=False)
    assert case["compared"] is False and case["flags"] == []


def test_c5_doppler_image_is_not_analysed_and_report_is_optional():
    case = run(FakeModels(status="rejected"), None)
    assert case["image"]["label"] is None and "CEUS or Doppler" in case["image"]["message"]
    assert case["report"] is None and case["flags"] == [] and case["compared"] is False


def test_c6_not_mentioned_is_a_note_not_a_flag():
    case = run(FakeModels("Hemangioma", p1=False, c3_count="0"), C6)
    assert case["report"]["lesion_mentioned"]["state"] == "not_mentioned"
    assert case["flags"] == []
    assert case["notes"] == {"lesion_mentioned": NOT_MENTIONED_NOTE}


def test_unclear_wording():
    case = run(FakeModels(p1=True), UNCLEAR)
    assert case["report"]["lesion_mentioned"]["state"] == "unclear"
    assert case["report"]["lesion_count"] is None


def test_count_abstained_and_fields_disagree_flags():
    case = run(FakeModels(p1=True, c3_count=None), C2)
    assert [f["code"] for f in case["flags"]] == ["count_abstained"]
    assert case["report"]["lesion_count"]["state"] == "not_shown"
    case = run(FakeModels(p1=False), C1)
    assert [f["code"] for f in case["flags"]] == ["presence_count_conflict"]
    assert case["report"]["lesion_count"]["value"] == "1"


def test_report_with_no_liver_findings_hides_the_fields():
    case = run(FakeModels(p1=False, c3_count="0"), "FINDINGS: The spleen is normal. The kidneys are normal.")
    assert case["report"]["fields_shown"] is False and case["report"]["lesion_mentioned"] is None
    assert [f["code"] for f in case["flags"]] == ["empty_liver_text"]


def test_unknown_pipeline_flag_is_still_shown():
    image = image_response({"status": "ok", "decision": "HCC", "p_hcc": 0.9, "threshold": 0.362})
    report = FakeModels().analyze_report(C1)
    report["review_flags"] = [{"code": "borrowed_value", "detail": "a borrowed value", "severity": "review"}]
    case = build_case(image, "a.png", C1, report, True)
    assert case["flags"][0]["field"] == "report" and "a borrowed value" in case["flags"][0]["message"]


# ── the endpoint ──────────────────────────────────────────────

def test_missing_report_model_still_analyses_the_image():
    case = run(FakeModels(report_available=False), C1)
    assert case["image"]["label"] == "HCC-like"
    assert case["report"]["status"] == "unavailable" and case["report"]["text"] == C1


def test_report_reader_failing_on_a_report_still_saves_the_image_result():
    class Failing(FakeModels):
        def analyze_report(self, text):
            raise OSError("We couldn't connect to 'https://huggingface.co' to load the files")

    client = client_for(Failing())
    r = post_case(client, C1)
    assert r.status_code == 201, r.text
    case = r.json()
    assert case["image"]["label"] == "HCC-like"
    assert case["report"]["status"] == "unavailable" and case["report"]["text"] == C1
    assert "failed on this report" in case["report"]["detail"]
    assert client.get("/api/cases").json()["total"] == 1


def test_missing_image_model_is_503_and_nothing_is_saved():
    client = client_for(FakeModels(image_available=False))
    assert post_case(client, C1).status_code == 503
    assert client.get("/api/cases").json()["total"] == 0


def test_only_jpg_and_png_are_accepted():
    client = client_for()
    assert post_case(client, fmt="JPEG", name="a.jpg").status_code == 201
    r = post_case(client, fmt="BMP", name="a.bmp")
    assert r.status_code == 415 and r.json()["detail"] == "This file could not be used. Upload a JPG or PNG image."
    r = client.post("/api/cases", files={"image": ("a.png", b"not an image", "image/png")})
    assert r.status_code == 415


def test_blank_report_counts_as_no_report_and_long_report_is_422():
    client = client_for(max_report_chars=50)
    r = post_case(client, "   ")
    assert r.status_code == 201 and r.json()["report"] is None
    assert post_case(client, "x" * 51).status_code == 422


def test_cases_are_saved_private_listed_and_deletable():
    client = client_for(FakeModels("Hemangioma"))
    first = post_case(client, C2, name="first.png").json()
    post_case(client, C1, name="second.png")
    page = client.get("/api/cases").json()
    assert page["total"] == 2 and page["items"][0]["image_name"] == "second.png"
    assert page["items"][1]["flag_count"] == 1 and page["items"][1]["flag_fields"] == ["Number of lesions"]
    assert client.get("/api/cases?flagged=true").json()["total"] == 1
    assert client.get("/api/cases?q=first").json()["total"] == 1

    again = client.get(f"/api/cases/{first['id']}").json()
    assert again == first
    image = client.get(f"/api/cases/{first['id']}/image")
    assert image.status_code == 200 and image.headers["content-type"] == "image/png"
    # The stored copy is re-encoded without metadata (Slice 2): same pixels, not the same bytes.
    assert Image.open(io.BytesIO(image.content)).tobytes() == Image.open(io.BytesIO(image_bytes())).tobytes()

    other = TestClient(client.app)
    r = other.post("/api/auth/register", json={"email": "sam@example.com", "full_name": "Sam", "password": "secret123"})
    other.headers["Authorization"] = f"Bearer {r.json()['access_token']}"
    assert other.get("/api/cases").json()["total"] == 0
    assert other.get(f"/api/cases/{first['id']}").status_code == 404
    assert other.get(f"/api/cases/{first['id']}/image").status_code == 404
    assert other.delete(f"/api/cases/{first['id']}").status_code == 404

    assert client.delete(f"/api/cases/{first['id']}").status_code == 204
    assert client.get(f"/api/cases/{first['id']}").status_code == 404
    assert client.get("/api/cases").json()["total"] == 1


C3_ONLY = "FINDINGS: The liver shows a hypoechoic area in segment IV."  # no number: the count is C3's, no flag


def test_review_order_is_critical_then_review_then_unflagged_c3_counts():
    from liversira_api.cases import review_priority

    client = client_for(FakeModels(p1=True, c3_count="1"))
    ids = {name: post_case(client, report, same_exam=False, name=f"{name}.png").json()["id"]
           for name, report in (("clear", C1), ("c3", C3_ONLY), ("review", C2), ("critical", C4))}
    page = client.get("/api/cases?flagged=true&sort=priority").json()
    assert [c["id"] for c in page["items"]] == [ids["critical"], ids["review"], ids["c3"]]
    assert [c["review_priority"] for c in page["items"]] == [1, 2, 3]
    # The C3 count has no flag, yet it is in the review order (before, only flag_count > 0 counted).
    assert page["items"][2]["flag_count"] == 0
    assert [c["id"] for c in client.get("/api/cases?flagged=false").json()["items"]] == [ids["clear"]]
    newest = client.get("/api/cases").json()["items"]
    assert [c["id"] for c in newest] == [ids["critical"], ids["review"], ids["c3"], ids["clear"]]
    assert [c["id"] for c in client.get("/api/cases?sort=priority").json()["items"]] == [
        ids["critical"], ids["review"], ids["c3"], ids["clear"]]

    dash = client.get("/api/dashboard").json()
    assert dash["cases_flagged"] == 3 and dash["cases_critical"] == 1
    assert [c["id"] for c in dash["review_first"]] == [ids["critical"], ids["review"], ids["c3"]]
    flags = client.get(f"/api/cases/{ids['critical']}/review").json()["flag_codes"]
    r = client.post(f"/api/cases/{ids['critical']}/reviews",
                    json={"acknowledged_flags": flags, "interpretation": "Synthetic", "next_action": "none"})
    assert r.status_code in (200, 201), r.text
    dash = client.get("/api/dashboard").json()
    assert dash["cases_critical"] == 0 and [c["id"] for c in dash["review_first"]] == [ids["review"], ids["c3"]]

    # Info flags never raise a case; a Platform flag (the image-report cross-check) is a review flag.
    info = {"report": {"result": {"review_flags": [{"code": "ocr_repaired", "severity": "info"}],
                                  "count_source": "parser_v1_2", "lesion_count": "1"}}, "flags": []}
    assert review_priority(info) is None
    assert review_priority({"report": None, "flags": [{"code": "report_no_lesion_image_lesion"}]}) == 2
    assert review_priority({"report": {"result": {"review_flags": [], "count_source": "C3",
                                                  "lesion_count": "0"}}, "flags": []}) is None


def test_the_migration_fills_the_review_order_of_existing_cases():
    import importlib.util
    from pathlib import Path

    path = Path(__file__).resolve().parents[1] / "migrations" / "versions" / "0010_review_priority.py"
    spec = importlib.util.spec_from_file_location("m0010", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    from liversira_api.cases import review_priority

    client = client_for(FakeModels(p1=True, c3_count="1"))
    for report in (C1, C3_ONLY, C2, C4, None):
        content = client.get(f"/api/cases/{post_case(client, report, same_exam=True).json()['id']}").json()
        assert module._priority(content) == review_priority(content)


def test_cases_need_sign_in():
    client = TestClient(create_app(Settings(database_url="sqlite://", jwt_secret=SECRET), FakeModels()))
    assert client.get("/api/cases").status_code == 401
    assert post_case(client, C1).status_code == 401


# ── image checks ──────────────────────────────────────────────

def scan_bytes(color=None, size=(640, 480), blur=0.0):
    """A synthetic B-mode-like frame: a speckled fan on a black background."""
    import numpy as np
    from PIL import ImageDraw, ImageFilter

    rng = np.random.default_rng(0)
    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).pieslice((-200, -380, size[0] + 200, size[1] + 40), 60, 120, fill=255)
    noise = rng.normal(90, 45, (size[1], size[0])).clip(0, 255).astype("uint8")
    grey = Image.composite(Image.fromarray(noise), Image.new("L", size, 0), mask)
    frame = grey.filter(ImageFilter.GaussianBlur(blur)) if blur else grey
    frame = frame.convert("RGB")
    if color:
        ImageDraw.Draw(frame).rectangle((250, 200, 330, 260), fill=color)
    buf = io.BytesIO()
    frame.save(buf, format="PNG")
    return buf.getvalue()


def check(body, check_id):
    return next(c for c in body["checks"] if c["id"] == check_id)


def test_validate_passes_a_b_mode_frame_and_checks_the_liver_automatically():
    client = client_for()
    body = client.post("/api/cases/validate", files={"image": ("a.png", scan_bytes(), "image/png")}).json()
    assert body["ok"] is True
    assert {c["id"]: c["status"] for c in body["checks"]} == {
        "file": "pass", "resolution": "pass", "colour": "pass", "sharpness": "pass", "exposure": "pass",
        "layout": "pass", "liver": "pass"}
    assert check(body, "sharpness")["heuristic"] is True and check(body, "colour")["heuristic"] is False


def test_validate_refuses_doppler_colour_and_warns_on_blur_and_non_ultrasound():
    client = client_for()
    post = lambda data: client.post("/api/cases/validate", files={"image": ("a.png", data, "image/png")}).json()  # noqa: E731
    doppler = post(scan_bytes(color=(220, 30, 30)))
    assert doppler["ok"] is False and check(doppler, "colour")["status"] == "fail"
    soft = post(scan_bytes(blur=1.5))
    assert soft["ok"] is True and check(soft, "sharpness")["status"] == "warn"
    blurred = post(scan_bytes(blur=3))
    assert blurred["ok"] is False and check(blurred, "sharpness")["status"] == "fail"
    assert check(blurred, "layout")["status"] != "fail"  # refused for the blur only
    photo = io.BytesIO()
    Image.new("RGB", (600, 400), (200, 200, 200)).save(photo, format="PNG")
    flat = post(photo.getvalue())  # no detail at all: refused as blurred
    assert flat["ok"] is False and check(flat, "sharpness")["status"] == "fail"
    assert post(b"not an image")["checks"][0]["status"] == "fail"
    tiny = io.BytesIO()
    Image.new("RGB", (100, 80)).save(tiny, format="PNG")
    assert check(post(tiny.getvalue()), "resolution")["status"] == "fail"


def test_sharp_annotations_do_not_hide_a_blurred_scan():
    from PIL import ImageDraw

    client = client_for()
    frame = Image.open(io.BytesIO(scan_bytes(blur=3)))
    draw = ImageDraw.Draw(frame)
    for y in range(10, 470, 14):
        draw.text((4, y), "GN 52  DR 66", fill=(255, 255, 255))  # scanner text in the margin
    for y in range(200, 420, 40):
        draw.text((260, y), "+  2.8 cm", fill=(255, 255, 255))  # calipers over the tissue
    buf = io.BytesIO()
    frame.save(buf, format="PNG")
    body = client.post("/api/cases/validate", files={"image": ("a.png", buf.getvalue(), "image/png")}).json()
    assert body["ok"] is False and check(body, "sharpness")["status"] == "fail"


def test_validate_refuses_a_document_and_warns_on_a_cropped_frame():
    from PIL import ImageDraw

    client = client_for()
    post = lambda data: client.post("/api/cases/validate", files={"image": ("a.png", data, "image/png")}).json()  # noqa: E731
    page = Image.new("L", (600, 800), 245)
    for y in range(40, 760, 24):
        ImageDraw.Draw(page).text((40, y), "Liver: a 2.8 cm hypoechoic lesion in segment VI.", fill=20)
    buf = io.BytesIO()
    page.save(buf, format="PNG")
    document = post(buf.getvalue())
    assert document["ok"] is False and check(document, "layout")["status"] == "fail"
    # The middle of the fan only: tissue up to every edge, no scan background in the corners.
    crop = Image.open(io.BytesIO(scan_bytes())).crop((250, 200, 390, 330)).resize((420, 390))
    buf = io.BytesIO()
    crop.save(buf, format="PNG")
    cropped = post(buf.getvalue())
    assert cropped["ok"] is True and check(cropped, "layout")["status"] == "warn"


def test_a_case_with_a_refused_image_never_reaches_the_model():
    client = client_for()
    r = client.post("/api/cases", files={"image": ("d.png", scan_bytes(color=(220, 30, 30)), "image/png")})
    assert r.status_code == 422 and "Doppler or CEUS" in r.json()["detail"]
    assert client.get("/api/cases").json()["total"] == 0
