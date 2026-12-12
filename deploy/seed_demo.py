"""Fill a demo account with the presentation's sample cases, and warm the models up before a demo.

    python deploy/seed_demo.py https://<user>-liversira.hf.space --email demo@example.com --images demo-images
    python deploy/seed_demo.py https://<user>-liversira.hf.space --email demo@example.com --warm-only

The password is read from LIVERSIRA_DEMO_PASSWORD, or asked for (it is never printed). With
--create the account is made if it does not exist yet. Only that account is touched: --reset
deletes that account's own cases first, after asking.

--images is a folder with four B-mode images from the SMC-LUD test split whose class the model gets
right, named by class (any of .png .jpg .jpeg):

    hcc-1     hcc-2     hemangioma-1     hemangioma-2

Each is uploaded under a neutral name (demo-case-1.png, ...) so the history does not give the
answer away. The reports are the MVP-1 design's test cases, in deploy/demo/reports/:

    1  hcc-1 + a single 2.8 cm lesion            no review flags
    2  hemangioma-1 + "multiple" lesions        1 flag: number of lesions not stated
    3  hcc-2 + "no focal liver lesion"          1 flag: the report and the image disagree
    4  hemangioma-2 + fatty liver, no lesion    a note: the report does not mention a lesion

Before seeding (and alone with --warm-only), one report with no stated count is analysed and
deleted. That loads the image model, the report pipeline and ClinicalBERT (C3), which the
Space downloads again after every restart, so the first case of the presentation is not slow.
"""

import argparse
import getpass
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from smoke_test import Client, wait_for  # noqa: E402

REPORTS = Path(__file__).resolve().parent / "demo" / "reports"
EXTENSIONS = (".png", ".jpg", ".jpeg")

# (image key, report file, same examination, expected image label, expected flags, what it shows)
CASES = [
    ("hcc-1", "1-single-lesion.txt", True, "HCC-like", 0, "clean case: one lesion, no review flags"),
    ("hemangioma-1", "2-multiple-lesions.txt", True, "hemangioma-like", 1, "flag: number of lesions not stated"),
    ("hcc-2", "3-no-lesion.txt", True, "HCC-like", 1, "flag: report says no lesion, image analysed as one"),
    ("hemangioma-2", "4-fatty-liver.txt", True, "hemangioma-like", 0, "note: report does not mention a lesion"),
]


def find_image(folder: Path, key: str) -> Path:
    for ext in EXTENSIONS:
        for name in (key + ext, key + ext.upper()):
            if (folder / name).is_file():
                return folder / name
    sys.exit(f"missing image: {folder / key}.png (or .jpg)")


def sign_in(c: Client, email: str, password: str, create: bool, name: str) -> None:
    status, body, _ = c.json("POST", "/api/auth/login", {"email": email, "password": password})
    if status == 401 and create:
        status, body, _ = c.json("POST", "/api/auth/register", {"email": email, "full_name": name,
                                                                "password": password})
        if status == 201:
            print(f"Created the account {email}.")
    if status not in (200, 201):
        hint = " (add --create to make the account)" if status == 401 and not create else ""
        sys.exit(f"Could not sign in as {email}: {status} {body}{hint}")
    c.token = body["access_token"]


def warm_up(c: Client) -> None:
    text = (REPORTS / "2-multiple-lesions.txt").read_text(encoding="utf-8")
    print("Warming up the report reader (the first time after a restart can take a minute)...", flush=True)
    start = time.monotonic()
    status, body, _ = c.request("POST", "/api/predictions/report", json.dumps({"text": text}).encode(),
                                "application/json", timeout=600)
    took = time.monotonic() - start
    if status != 201:
        print(f"  WARNING: the report reader answered {status} after {took:.0f} s: {body}")
        print("  Report analysis may be unavailable in the demo. Check the Space's Logs tab.")
        return
    c.request("DELETE", f"/api/predictions/{body['id']}")
    print(f"  ready ({took:.1f} s): {body['summary']}")


def reset(c: Client, email: str, assume_yes: bool) -> None:
    status, page, _ = c.request("GET", "/api/cases?limit=100")
    ids = [item["id"] for item in page["items"]]
    if not ids:
        return
    if not assume_yes:
        answer = input(f"Delete the {len(ids)} case(s) of {email}? This cannot be undone. [y/N] ")
        if answer.strip().lower() != "y":
            sys.exit("Nothing deleted.")
    for case_id in ids:
        c.request("DELETE", f"/api/cases/{case_id}")
    print(f"Deleted {len(ids)} case(s) of {email}.")


def seed(c: Client, folder: Path) -> bool:
    images = {key: find_image(folder, key) for key, *_ in CASES}
    all_as_expected = True
    # Uploaded last to first, so the history (newest first) lists them in presentation order.
    for number, (key, report_file, same, label, flags, what) in reversed(list(enumerate(CASES, start=1))):
        path = images[key]
        upload = path.with_name(f"demo-case-{number}{path.suffix.lower()}")
        report = (REPORTS / report_file).read_text(encoding="utf-8")
        status, case, _ = c.multipart("/api/cases", {"report_text": report, "same_exam": str(same).lower(),
                                                         "liver_confirmed": "true",
                                       "deidentified_confirmed": "true"},
                                      "image", path, upload_name=upload.name)
        if status != 201:
            print(f"  case {number} ({path.name}): FAILED {status} {case}")
            all_as_expected = False
            continue
        got_label = case["image"].get("label")
        got_flags = len(case["flags"])
        report_status = (case.get("report") or {}).get("status")
        ok = got_label == label and got_flags == flags and report_status == "ok"
        all_as_expected &= ok
        mark = "ok  " if ok else "WARN"
        print(f"  {mark} case {number}: {what}")
        print(f"       image {path.name} -> {got_label} (expected {label}); report {report_status}; "
              f"{got_flags} flag(s) (expected {flags})")
        for flag in case["flags"]:
            print(f"       flag on {flag['field_name']}: {flag['message']}")
        if got_label != label:
            print(f"       the image model got {path.name} wrong: pick another {key.split('-')[0]} image")
        elif not ok:
            print(f"       the image is fine; the report part differed ({report_file})")
    return all_as_expected


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("url")
    parser.add_argument("--email", required=True, help="the demo account")
    parser.add_argument("--name", default="Demo Doctor", help="full name, with --create")
    parser.add_argument("--images", type=Path, help="folder with hcc-1, hcc-2, hemangioma-1, hemangioma-2")
    parser.add_argument("--create", action="store_true", help="create the account if it does not exist")
    parser.add_argument("--reset", action="store_true", help="delete this account's cases first")
    parser.add_argument("--yes", action="store_true", help="do not ask before --reset")
    parser.add_argument("--warm-only", action="store_true", help="only wake the Space and load the models")
    parser.add_argument("--wait", type=float, default=300, help="seconds to wait for a sleeping Space")
    args = parser.parse_args()
    if not args.warm_only and not args.images:
        parser.error("--images is required (or use --warm-only)")

    password = os.environ.get("LIVERSIRA_DEMO_PASSWORD") or getpass.getpass(f"Password for {args.email}: ")
    c = Client(args.url)
    print("Waiting for the server (a sleeping Space takes a minute or two)...", flush=True)
    wait_for(c, args.wait)
    sign_in(c, args.email, password, args.create, args.name)
    warm_up(c)
    if args.warm_only:
        return
    if args.reset:
        reset(c, args.email, args.yes)
    print(f"Adding {len(CASES)} demo cases to {args.email}:")
    if seed(c, args.images):
        print("Done: every case came out as planned.")
    else:
        print("Done, but a case did not come out as planned (WARN above). Fix what it names, "
              "then run again with --reset.")


if __name__ == "__main__":
    main()
