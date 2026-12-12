"""Check a running LiverSira deployment end to end, with the standard library only.

    python deploy/smoke_test.py http://localhost:8000
    python deploy/smoke_test.py https://<user>-<space>.hf.space --image scan.png   # also analyses one image

It waits for the server, checks the web app and its routes, signs up a throwaway user, signs in,
lists the models and the (empty) history and, with --image, runs one case and deletes it. The
throwaway account stays in the database (there is no endpoint to delete an account).
"""

import argparse
import json
import secrets
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path


class Client:
    def __init__(self, base: str):
        self.base = base.rstrip("/")
        self.token: str | None = None

    def request(self, method: str, path: str, body: bytes | None = None, content_type: str | None = None,
                timeout: float = 120) -> tuple[int, dict | str, dict]:
        headers = {"Accept": "application/json, text/html"}
        if content_type:
            headers["Content-Type"] = content_type
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        req = urllib.request.Request(self.base + path, data=body, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                status, raw, head = r.status, r.read(), dict(r.headers)
        except urllib.error.HTTPError as e:
            status, raw, head = e.code, e.read(), dict(e.headers)
        text = raw.decode("utf-8", "replace")
        try:
            return status, json.loads(text), head
        except ValueError:
            return status, text, head

    def json(self, method: str, path: str, payload: dict) -> tuple[int, dict | str, dict]:
        return self.request(method, path, json.dumps(payload).encode(), "application/json")

    def multipart(self, path: str, fields: dict[str, str], file_field: str, file: Path,
                  upload_name: str | None = None):
        boundary = uuid.uuid4().hex
        parts = [f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
                 for k, v in fields.items()]
        kind = "image/png" if file.suffix.lower() == ".png" else "image/jpeg"
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{file_field}"; '
                     f'filename="{upload_name or file.name}"\r\nContent-Type: {kind}\r\n\r\n'.encode()
                     + file.read_bytes() + b"\r\n")
        body = b"".join(parts) + f"--{boundary}--\r\n".encode()
        return self.request("POST", path, body, f"multipart/form-data; boundary={boundary}")


def check(ok: bool, what: str, detail: object = "") -> None:
    print(("ok    " if ok else "FAIL  ") + what + ("" if ok else f": {detail}"))
    if not ok:
        sys.exit(1)


def wait_for(client: Client, seconds: float) -> None:
    deadline = time.monotonic() + seconds
    while True:
        try:
            status, body, _ = client.request("GET", "/api/health", timeout=10)
            if status == 200:
                return
        except OSError as exc:
            body = exc
        if time.monotonic() > deadline:
            check(False, "server answers /api/health", body)
        time.sleep(3)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("url")
    parser.add_argument("--image", type=Path, help="a B-mode ultrasound image (JPG or PNG) to analyse")
    parser.add_argument("--wait", type=float, default=180, help="seconds to wait for the server to start")
    args = parser.parse_args()
    c = Client(args.url)

    wait_for(c, args.wait)
    check(True, "server answers /api/health")
    for path in ("/", "/history"):
        status, body, _ = c.request("GET", path)
        check(status == 200 and 'id="root"' in str(body), f"web app at {path}", status)
    # The phone app's web version, added to an iPhone's home screen (mobile/, `npm run build:web`).
    for path in ("/app/", "/app/doctor/history"):
        status, body, _ = c.request("GET", path)
        check(status == 200 and "/app/manifest.webmanifest" in str(body), f"phone app at {path}", status)

    email = f"smoke-{secrets.token_hex(4)}@example.com"
    password = "Smoke" + secrets.token_hex(6) + "1"
    status, body, _ = c.json("POST", "/api/auth/register", {"email": email, "full_name": "Smoke Test",
                                                            "password": password})
    check(status == 201, "sign up", body)
    status, body, _ = c.json("POST", "/api/auth/login", {"email": email, "password": password})
    check(status == 200 and "access_token" in body, "sign in", body)
    c.token = body["access_token"]
    status, body, _ = c.request("GET", "/api/auth/me")
    check(status == 200 and body["email"] == email, "signed-in user", body)

    status, models, _ = c.request("GET", "/api/models")
    check(status == 200, "models", models)
    for m in models:
        print(f"      model: {m['name']}  available={m['available']}  {m.get('detail') or ''}")
    status, body, _ = c.request("GET", "/api/cases")
    check(status == 200 and body["total"] == 0, "empty history", body)

    if args.image:
        status, body, _ = c.multipart("/api/cases/validate", {}, "image", args.image)
        check(status == 200, "image checks", body)
        print("      checks: " + ", ".join(f"{x['id']}={x['status']}" for x in body["checks"]))
        status, case, _ = c.multipart("/api/cases", {"same_exam": "false", "liver_confirmed": "true",
                                       "deidentified_confirmed": "true"}, "image",
                                      args.image)
        check(status == 201, "case analysed", case)
        print(f"      image: {case['image']['status']} {case['image'].get('label')}")
        status, body, _ = c.request("GET", f"/api/cases/{case['id']}/image")
        check(status == 200, "stored image")
        status, body, _ = c.request("GET", "/api/cases")
        check(body["total"] == 1, "case in history", body)
        status, body, _ = c.request("DELETE", f"/api/cases/{case['id']}")
        check(status == 204, "case deleted", body)
    print("All checks passed.")


if __name__ == "__main__":
    main()
