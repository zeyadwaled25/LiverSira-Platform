"""Entry point of the LiverSira Hugging Face Space (Gradio SDK, which runs ``python app.py``).

The Space is public, so it holds only this file, ``space.json`` and the pinned requirements. At
start it downloads the code, the image model and the built web app from a *private* Hugging Face
repository (``space.json``: repository and the exact revision this deploy uploaded), using the Space
secret ``LIVERSIRA_BUNDLE_TOKEN``, brings the database up to date and runs the API, which also
serves the web app, on port 7860. Gradio itself is not used: the SDK only provides the machine, and
``spaces.zero.ZeroGPUMiddleware`` does for this app what Gradio does for its own on ZeroGPU hardware.

Space secrets: LIVERSIRA_BUNDLE_TOKEN (read access to the bundle), LIVERSIRA_DATABASE_URL (Neon),
LIVERSIRA_JWT_SECRET (48 random characters). Generated and uploaded by make_space.py. Optional, set by
hand: LIVERSIRA_BOOTSTRAP_ADMIN_EMAIL and LIVERSIRA_BOOTSTRAP_ADMIN_PASSWORD create the first admin;
the variable LIVERSIRA_DEMO_VERIFIED_DOCTORS (e-mails) marks those doctors verified for the demo.
"""

import json
import os
import sys
from pathlib import Path

# ZeroGPU: `spaces` must be imported before torch. It makes torch report a CUDA device that only
# exists inside @spaces.GPU functions, so the models are told to use the CPU explicitly: the image
# model is small, and visitors' GPU quota stays untouched.
try:
    import spaces
except ImportError:  # not on Hugging Face
    spaces = None

os.environ.setdefault("LIVERSIRA_IMAGE_DEVICE", "cpu")
os.environ.setdefault("LIVERSIRA_NLP_DEVICE", "cpu")

HERE = Path(__file__).resolve().parent

if spaces is not None:
    @spaces.GPU
    def gpu_placeholder() -> None:
        """ZeroGPU starts only Spaces that declare a @spaces.GPU function. Never called."""


def fetch_bundle() -> Path:
    if os.environ.get("LIVERSIRA_BUNDLE_DIR"):  # a local copy, for testing this file
        return Path(os.environ["LIVERSIRA_BUNDLE_DIR"])
    from huggingface_hub import snapshot_download

    info = json.loads((HERE / "space.json").read_text(encoding="utf-8"))
    token = os.environ.get("LIVERSIRA_BUNDLE_TOKEN")
    if not token:
        sys.exit("The Space secret LIVERSIRA_BUNDLE_TOKEN is missing: a Hugging Face token that can read "
                 f"{info['bundle']} (Settings, Variables and secrets, New secret).")
    print(f"Downloading {info['bundle']} at {info['revision']}", flush=True)
    path = snapshot_download(info["bundle"], revision=info["revision"], token=token,
                             local_dir=Path(os.environ.get("TMPDIR", "/tmp")) / "liversira")
    return Path(path)


def main() -> None:
    bundle = fetch_bundle()
    sys.path[:0] = [str(bundle / "backend" / "src"), str(bundle / "ml" / "src")]
    os.environ.setdefault("LIVERSIRA_ENV", "production")
    # This Space is the graduation demo (test patients only), so it runs the patient features: the
    # full doctor-patient flow. A Space variable LIVERSIRA_PHASE2_REGISTRY=false turns them off. Any
    # other production deploy keeps them off unless it sets the variable itself.
    os.environ.setdefault("LIVERSIRA_PHASE2_REGISTRY", "true")
    os.environ["LIVERSIRA_ML_ROOT"] = str(bundle / "ml")
    os.environ["LIVERSIRA_STATIC_DIR"] = str(bundle / "web")
    if not os.environ.get("LIVERSIRA_DATABASE_URL"):
        os.environ["LIVERSIRA_DATABASE_URL"] = "sqlite:////tmp/liversira.db"
        print("WARNING: LIVERSIRA_DATABASE_URL is not set. Using SQLite inside the Space: accounts and cases "
              "are lost when it restarts.", file=sys.stderr, flush=True)

    # One transaction under a lock; adopts a database made before migrations (liversira_api.migrate).
    from liversira_api.migrate import upgrade_database

    upgrade_database(os.environ["LIVERSIRA_DATABASE_URL"])

    # The first admin, from two Space secrets: created once if missing, never changed afterwards.
    admin_email = os.environ.get("LIVERSIRA_BOOTSTRAP_ADMIN_EMAIL")
    admin_password = os.environ.get("LIVERSIRA_BOOTSTRAP_ADMIN_PASSWORD")
    if admin_email and admin_password:
        from liversira_api.identity.provision_admin import ensure_admin

        result = ensure_admin(os.environ["LIVERSIRA_DATABASE_URL"], admin_email,
                              os.environ.get("LIVERSIRA_BOOTSTRAP_ADMIN_NAME", "admin"), admin_password)
        print(f"Admin bootstrap: {result}", flush=True)

    # Demo only: doctors to mark as verified without a licence (Space variable, comma-separated e-mails).
    demo_doctors = os.environ.get("LIVERSIRA_DEMO_VERIFIED_DOCTORS")
    if demo_doctors:
        from liversira_api.identity.demo_verify import demo_verify_all

        for line in demo_verify_all(os.environ["LIVERSIRA_DATABASE_URL"], demo_doctors):
            print(f"Demo verification: {line}", flush=True)

    import uvicorn
    from liversira_api.main import create_app

    app = create_app()
    if spaces is not None:
        # Reports the app's start-up to ZeroGPU, as Gradio does for its own apps; without the report
        # the Space stops with "No @spaces.GPU function detected during startup".
        from spaces.zero import ZeroGPUMiddleware

        app = ZeroGPUMiddleware(app)
    # One worker: each worker would load its own copy of the models.
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "7860")),
                proxy_headers=True, forwarded_allow_ips=os.environ.get("LIVERSIRA_FORWARDED_ALLOW_IPS", "*"))


if __name__ == "__main__":
    main()
