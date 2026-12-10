"""The Hugging Face Space's Dockerfile, generated from the repository's Dockerfile."""

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("make_space", ROOT / "deploy" / "huggingface" / "make_space.py")
make_space = importlib.util.module_from_spec(spec)
spec.loader.exec_module(make_space)


def test_space_dockerfile_clones_the_commit_and_keeps_the_rest(tmp_path):
    make_space.build(tmp_path, "zeyadwaled25/LiverSira-Platform", "0123abcd")
    original = (ROOT / "Dockerfile").read_text()
    space = (tmp_path / "Dockerfile").read_text()
    assert "COPY . /src" not in space
    assert "ARG REF=0123abcd" in space and "id=GITHUB_TOKEN" in space and "lfs pull" in space
    # Everything after the source stage is the repository's own Dockerfile, unchanged.
    tail = original.split("# ---- end source ----\n", 1)[1]
    assert space.endswith(tail)
    readme = (tmp_path / "README.md").read_text()
    assert readme.startswith("---\n") and "sdk: docker" in readme and "app_port: 7860" in readme


@pytest.mark.parametrize("repo,ref", [("a/b; rm -rf /", "main"), ("a/b", "main && curl x"), ("a/b", "$(id)")])
def test_space_dockerfile_refuses_odd_values(repo, ref):
    with pytest.raises(ValueError):
        make_space.space_dockerfile((ROOT / "Dockerfile").read_text(), repo, ref)
