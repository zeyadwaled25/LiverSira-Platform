"""Build (and optionally upload) the files of the Hugging Face Space that runs LiverSira.

The Space holds only a Dockerfile and a README: the code stays in the private GitHub repository.
Its Dockerfile is the repository's own ``Dockerfile`` with the "source" stage swapped for a
git clone of one commit, authenticated with the Space secret ``GITHUB_TOKEN`` (a read-only token).

    python deploy/huggingface/make_space.py --ref <commit> --out space/
    python deploy/huggingface/make_space.py --ref <commit> --out space/ --upload <user>/<space>   # needs HF_TOKEN

The deploy workflow (.github/workflows/deploy.yml) runs the second line after CI passes on main.
"""

import argparse
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE_STAGE = re.compile(r"# ---- source ----\n.*?# ---- end source ----\n", re.S)

CLONE_STAGE = """# ---- source ----
# The code is cloned from GitHub at one commit. GITHUB_TOKEN is a Space secret: a fine-grained,
# read-only token for the repository. It is used only in this stage and is not in the final image.
FROM debian:bookworm-slim AS source
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates git git-lfs \\
    && rm -rf /var/lib/apt/lists/*
ARG REPO={repo}
ARG REF={ref}
RUN --mount=type=secret,id=GITHUB_TOKEN,mode=0444,required=true \\
    auth="$(printf 'x-access-token:%s' "$(cat /run/secrets/GITHUB_TOKEN)" | base64 -w0)" \\
    && git init -q /src && cd /src \\
    && git remote add origin "https://github.com/$REPO.git" \\
    && git -c http.https://github.com/.extraheader="AUTHORIZATION: basic $auth" fetch -q --depth 1 origin "$REF" \\
    && git checkout -q FETCH_HEAD \\
    && git submodule update --init \\
    && git -C ml lfs pull \\
    && rm -rf .git ml/.git ml/notebooks
# ---- end source ----
"""

README = """---
title: LiverSira AI
emoji: 🩺
colorFrom: blue
colorTo: indigo
sdk: docker
app_port: 7860
pinned: false
short_description: Liver ultrasound and report analysis (research prototype)
---

# LiverSira AI

Liver ultrasound image classification (HCC vs hemangioma) and radiology report analysis, with
accounts and case history. Graduation project.

**Research prototype. Not a medical device; not for diagnosis or treatment.**

This Space is deployed from GitHub (`{repo}` at `{ref}`); its files here are generated, so edit
the repository instead. Space secrets: `GITHUB_TOKEN`, `LIVERSIRA_JWT_SECRET`, `LIVERSIRA_DATABASE_URL`.
"""


def space_dockerfile(dockerfile: str, repo: str, ref: str) -> str:
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo) or not re.fullmatch(r"[\w./-]+", ref):
        raise ValueError(f"unexpected repository or ref: {repo!r} {ref!r}")
    if len(SOURCE_STAGE.findall(dockerfile)) != 1:
        raise ValueError("Dockerfile needs exactly one '# ---- source ----' ... '# ---- end source ----' block")
    stage = CLONE_STAGE.format(repo=repo, ref=ref)
    return SOURCE_STAGE.sub(lambda _: stage, dockerfile)


def build(out: Path, repo: str, ref: str) -> None:
    out.mkdir(parents=True, exist_ok=True)
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    (out / "Dockerfile").write_text(space_dockerfile(dockerfile, repo, ref), encoding="utf-8")
    (out / "README.md").write_text(README.format(repo=repo, ref=ref), encoding="utf-8")


def upload(out: Path, space: str, ref: str) -> None:
    from huggingface_hub import HfApi

    api = HfApi(token=os.environ["HF_TOKEN"])
    api.create_repo(space, repo_type="space", space_sdk="docker", exist_ok=True)
    api.upload_folder(repo_id=space, repo_type="space", folder_path=out, commit_message=f"Deploy {ref}",
                      delete_patterns=["*"])  # the Space holds only these generated files
    print(f"Uploaded; the Space rebuilds now: https://huggingface.co/spaces/{space}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", default="zeyadwaled25/LiverSira-Platform", help="GitHub repository to clone")
    parser.add_argument("--ref", default="main", help="commit SHA (or branch) to deploy")
    parser.add_argument("--out", type=Path, default=Path("space"))
    parser.add_argument("--upload", metavar="SPACE", help="Hugging Face Space id, e.g. user/liversira")
    args = parser.parse_args()
    build(args.out, args.repo, args.ref)
    print(f"Wrote {args.out}/Dockerfile and {args.out}/README.md for {args.repo}@{args.ref}")
    if args.upload:
        upload(args.out, args.upload, args.ref)


if __name__ == "__main__":
    main()
