"""Entry point of the LiverSira Hugging Face Space (Gradio SDK, which runs ``python app.py``).

The Space is public, so it holds only this file, ``space.json`` and the pinned requirements. At
start it downloads the code, the image model and the built web app from a *private* Hugging Face
repository (``space.json``: repository and the exact revision this deploy uploaded), using the Space
secret ``LIVERSIRA_BUNDLE_TOKEN``, brings the database up to date and runs the API, which also
serves the web app, on port 7860. Gradio itself is not used: the SDK only provides the machine.

Space secrets: LIVERSIRA_BUNDLE_TOKEN (read access to the bundle), LIVERSIRA_DATABASE_URL (Neon),
LIVERSIRA_JWT_SECRET (48 random characters). Generated and uploaded by make_space.py.
"""

import json
import os
import sys
from pathlib import Path

# CPU only: the image model is small, and this keeps ZeroGPU's CUDA emulation away from it.
os.environ.setdefault("CUDA_VISIBLE_DEVICES", "")

HERE = Path(__file__).resolve().parent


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
    os.environ["LIVERSIRA_ML_ROOT"] = str(bundle / "ml")
    os.environ["LIVERSIRA_STATIC_DIR"] = str(bundle / "web")
    if not os.environ.get("LIVERSIRA_DATABASE_URL"):
        os.environ["LIVERSIRA_DATABASE_URL"] = "sqlite:////tmp/liversira.db"
        print("WARNING: LIVERSIRA_DATABASE_URL is not set. Using SQLite inside the Space: accounts and cases "
              "are lost when it restarts.", file=sys.stderr, flush=True)

    from alembic import command
    from alembic.config import Config

    command.upgrade(Config(str(bundle / "backend" / "alembic.ini")), "head")

    import uvicorn
    from liversira_api.main import create_app

    # One worker: each worker would load its own copy of the models.
    uvicorn.run(create_app(), host="0.0.0.0", port=int(os.environ.get("PORT", "7860")),
                proxy_headers=True, forwarded_allow_ips="*")


if __name__ == "__main__":
    main()
